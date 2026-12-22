"""IRAP Transport Services website. Run:  python app.py"""
import csv
import io
import math
import os
import re
import secrets
import sqlite3
import time
from datetime import date, datetime, timedelta, timezone
from functools import wraps
from pathlib import Path
from urllib.parse import quote

from flask import (Flask, Response, abort, flash, g, jsonify, redirect,
                   render_template, request, session, url_for)

import config

BASE = Path(__file__).resolve().parent
INSTANCE = BASE / "instance"          # private data: bookings and passwords
INSTANCE.mkdir(exist_ok=True)
PNG_TIME = timezone(timedelta(hours=10))
STATUSES = ["New", "Confirmed", "Completed", "Cancelled"]
CLOSED = ("Completed", "Cancelled")


def stored_secret(filename, env_name, length):
    """Use the environment variable if set, else create a random value once."""
    if os.environ.get(env_name):
        return os.environ[env_name]
    path = INSTANCE / filename
    if not path.exists():
        path.write_text(secrets.token_urlsafe(length), encoding="utf-8")
    return path.read_text(encoding="utf-8").strip()


app = Flask(__name__)
app.config.update(
    SECRET_KEY=stored_secret("secret_key.txt", "IRAP_SECRET_KEY", 48),
    DATABASE=str(INSTANCE / "bookings.db"),
    ADMIN_PASSWORD=stored_secret("admin_password.txt", "IRAP_ADMIN_PASSWORD", 9),
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=64 * 1024,
)


def today():
    return datetime.now(PNG_TIME).date()


# Columns added after the first version; older databases are upgraded in place
NEW_COLUMNS = {
    "service": "TEXT DEFAULT 'Transfer'", "end_date": "TEXT", "customer_type": "TEXT",
    "lat": "REAL", "lng": "REAL", "accuracy": "REAL", "located_at": "TEXT",
}


def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("""CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT, name TEXT,
            phone TEXT, email TEXT, route TEXT, travel_date TEXT,
            travel_time TEXT, passengers INTEGER, pickup TEXT, flight TEXT,
            notes TEXT, total INTEGER, status TEXT DEFAULT 'New')""")
        have = {r["name"] for r in g.db.execute("PRAGMA table_info(bookings)")}
        for column, kind in NEW_COLUMNS.items():
            if column not in have:
                g.db.execute(f"ALTER TABLE bookings ADD COLUMN {column} {kind}")
        g.db.commit()
    return g.db


def now_text():
    return datetime.now(PNG_TIME).strftime("%Y-%m-%d %H:%M")


def read_location(form):
    """Location fields from the customer's phone, or {} if absent or invalid."""
    try:
        lat, lng, acc = (float(form.get(k, "")) for k in ("lat", "lng", "accuracy"))
    except ValueError:
        return {}
    if not (-90 <= lat <= 90 and -180 <= lng <= 180 and math.isfinite(acc) and acc >= 0):
        return {}
    return {"lat": lat, "lng": lng, "accuracy": round(acc), "located_at": now_text()}


def wa_link(number, message):
    """WhatsApp click-to-chat link. Local PNG numbers get the 675 code."""
    digits = re.sub(r"\D", "", number or "")
    if len(digits) in (7, 8):
        digits = "675" + digits
    return f"https://wa.me/{digits}?text={quote(message)}"


def reference(booking_id):
    return f"IRAP-{booking_id:04d}"


def save_booking(row):
    cur = db().execute(
        f"INSERT INTO bookings ({','.join(row)}) "
        f"VALUES ({','.join('?' * len(row))})", list(row.values()))
    db().commit()
    session["last_booking"] = cur.lastrowid
    return redirect(url_for("booked"))


@app.teardown_appcontext
def close_db(_error):
    conn = g.pop("db", None)
    if conn:
        conn.close()


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


@app.before_request
def check_csrf():
    if request.method == "POST":
        sent = request.form.get("csrf", "")
        if not secrets.compare_digest(sent.encode(), session.get("csrf", "").encode()) or not sent:
            abort(400, "Your form expired. Go back, refresh the page and try again.")


@app.context_processor
def shared():
    return {"biz": config, "csrf_token": csrf_token, "year": today().year,
            "wa_link": wa_link, "reference": reference,
            "chat_url": wa_link(config.WHATSAPP_NUMBER,
                                "Hello IRAP Transport, I would like to ask about your services.")}


# ---------- Public pages ----------
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/services")
def services():
    return render_template("services.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact")
def contact():
    return render_template("contact.html")


def read_fields(form, names):
    return {f: form.get(f, "").strip()[:500] for f in names}


def check_contact(data):
    errors = {}
    if len(data["name"]) < 2:
        errors["name"] = "Please enter your full name."
    if not re.fullmatch(r"\+?[\d ()-]{7,20}", data["phone"]):
        errors["phone"] = "Please enter a valid phone number."
    if data["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", data["email"]):
        errors["email"] = "Please check the email address, or leave it empty."
    return errors


def check_date(data, errors, key):
    try:
        if date.fromisoformat(data[key]) < today():
            errors[key] = "The date cannot be in the past."
    except ValueError:
        errors[key] = "Please choose a date."


def validate(form):
    data = read_fields(form, ["name", "phone", "email", "route", "travel_date",
                              "travel_time", "passengers", "pickup", "flight", "notes"])
    errors = check_contact(data)
    if data["route"] not in config.ROUTES:
        errors["route"] = "Please choose a route."
    check_date(data, errors, "travel_date")
    try:
        datetime.strptime(data["travel_time"], "%H:%M")
    except ValueError:
        errors["travel_time"] = "Please choose a pick-up or flight time."
    try:
        data["passengers"] = int(data["passengers"])
        if not 1 <= data["passengers"] <= config.MAX_PASSENGERS:
            raise ValueError
    except ValueError:
        errors["passengers"] = f"Enter 1 to {config.MAX_PASSENGERS} passengers."
    if len(data["pickup"]) < 3:
        errors["pickup"] = "Please tell us where to pick you up or drop you off."
    return data, errors


def validate_hire(form):
    data = read_fields(form, ["name", "phone", "email", "customer_type", "route",
                              "travel_date", "end_date", "travel_time", "passengers",
                              "pickup", "notes", "licence"])
    errors = check_contact(data)
    if data["customer_type"] not in config.HIRE_CUSTOMERS:
        errors["customer_type"] = "Please choose private or corporate."
    if data["route"] not in config.HIRE_TYPES:
        errors["route"] = "Please choose a hire type."
    elif data["route"] == config.HIRE_TYPES[1] and not data["licence"]:
        errors["licence"] = "Self-drive hire needs a valid driver's licence."
    check_date(data, errors, "travel_date")
    check_date(data, errors, "end_date")
    if not errors.get("travel_date") and not errors.get("end_date"):
        if data["end_date"] < data["travel_date"]:
            errors["end_date"] = "The return date is before the start date."
    try:
        datetime.strptime(data["travel_time"], "%H:%M")
    except ValueError:
        errors["travel_time"] = "Please choose a pick-up time."
    try:
        data["passengers"] = int(data["passengers"])
        if not 1 <= data["passengers"] <= config.HIRE_SEATS:
            raise ValueError
    except ValueError:
        errors["passengers"] = f"Enter 1 to {config.HIRE_SEATS} passengers."
    if len(data["pickup"]) < 3:
        errors["pickup"] = "Please tell us where to meet you."
    return data, errors


@app.route("/book", methods=["GET", "POST"])
def book():
    data, errors = {"passengers": 1, "route": request.args.get("route", "")}, {}
    if request.method == "POST":
        if request.form.get("website"):        # hidden field only spam bots fill
            return redirect(url_for("home"))
        data, errors = validate(request.form)
        location = read_location(request.form)
        if not errors:
            total = data["passengers"] * config.FARE_PER_HEAD
            return save_booking(dict(data, total=total, service="Transfer",
                                     created=now_text(), **location))
        data.update({k: request.form.get(k, "") for k in ("lat", "lng", "accuracy")})
    return render_template("book.html", data=data, errors=errors,
                           min_date=today().isoformat())


@app.route("/hire", methods=["GET", "POST"])
def hire():
    data, errors = {"passengers": 1}, {}
    if request.method == "POST":
        if request.form.get("website"):
            return redirect(url_for("home"))
        data, errors = validate_hire(request.form)
        location = read_location(request.form)
        if not errors:
            data.pop("licence")
            return save_booking(dict(data, service="Hire", created=now_text(), **location))
        data.update({k: request.form.get(k, "") for k in ("lat", "lng", "accuracy")})
    return render_template("hire.html", data=data, errors=errors,
                           min_date=today().isoformat())


def last_booking():
    return db().execute("SELECT * FROM bookings WHERE id = ?",
                        (session.get("last_booking"),)).fetchone()


@app.route("/booked")
def booked():
    row = last_booking()
    if not row:
        return redirect(url_for("book"))
    when = f"{row['travel_date']} at {row['travel_time']}"
    if row["service"] == "Hire":
        when += f" to {row['end_date']}"
    message = (f"Hello IRAP, my request is {reference(row['id'])}.\n"
               f"Name: {row['name']}\n{row['route']}\n{when}\n"
               f"Passengers: {row['passengers']}\nMeet at: {row['pickup']}")
    return render_template("booked.html", b=row, when=when,
                           confirm_url=wa_link(config.WHATSAPP_NUMBER, message))


@app.route("/booked/location", methods=["POST"])
def booked_location():
    row, location = last_booking(), read_location(request.form)
    if not row or not location or row["status"] in CLOSED:
        abort(400)
    db().execute("UPDATE bookings SET lat=:lat, lng=:lng, accuracy=:accuracy, "
                 "located_at=:located_at WHERE id=:id", dict(location, id=row["id"]))
    db().commit()
    return jsonify(ok=True)


# ---------- Owner's private pages ----------
def admin_only(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


failed_logins = {}                     # address -> times of recent wrong passwords


@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        recent = [t for t in failed_logins.get(request.remote_addr, [])
                  if time.time() - t < 600]
        if len(recent) >= 5:
            flash("Too many attempts. Wait 10 minutes and try again.")
        elif secrets.compare_digest(request.form.get("password", "").encode(),
                                    app.config["ADMIN_PASSWORD"].encode()):
            failed_logins.pop(request.remote_addr, None)
            session["admin"] = True
            return redirect(url_for("admin"))
        else:
            failed_logins[request.remote_addr] = recent + [time.time()]
            flash("Wrong password.")
    return render_template("login.html")


@app.route("/admin/logout", methods=["POST"])
def logout():
    session.pop("admin", None)
    return redirect(url_for("home"))


def latest_change():
    """A value that changes when a booking arrives or a location is updated."""
    row = db().execute("SELECT COUNT(*), MAX(id), MAX(located_at) FROM bookings").fetchone()
    return "|".join(str(v) for v in row)


@app.route("/admin")
@admin_only
def admin():
    rows = [dict(r) for r in db().execute(
        "SELECT * FROM bookings ORDER BY id DESC")]
    for r in rows:
        r["wa"] = wa_link(r["phone"], f"Hello {r['name']}, this is IRAP Transport about "
                                      f"your request {reference(r['id'])} on {r['travel_date']}.")
    points = [{"ref": reference(r["id"]), "name": r["name"], "phone": r["phone"],
               "lat": r["lat"], "lng": r["lng"], "accuracy": r["accuracy"],
               "pickup": r["pickup"], "when": f"{r['travel_date']} {r['travel_time']}",
               "shared": r["located_at"]}
              for r in rows if r["lat"] is not None and r["status"] not in CLOSED]
    day = today().isoformat()
    stats = {
        "New requests": sum(r["status"] == "New" for r in rows),
        "Travelling today": sum(r["travel_date"] == day and r["status"] != "Cancelled" for r in rows),
        "Confirmed": sum(r["status"] == "Confirmed" for r in rows),
        "On the map": len(points),
    }
    return render_template("admin.html", rows=rows, statuses=STATUSES, stats=stats,
                           points=points, latest=latest_change())


@app.route("/admin/latest")
@admin_only
def latest():
    return jsonify(latest=latest_change())


@app.route("/admin/status/<int:booking_id>", methods=["POST"])
@admin_only
def set_status(booking_id):
    status = request.form.get("status")
    if status not in STATUSES:
        abort(400)
    db().execute("UPDATE bookings SET status = ? WHERE id = ?", (status, booking_id))
    if status in CLOSED:            # privacy: location is no longer needed
        db().execute("UPDATE bookings SET lat=NULL, lng=NULL, accuracy=NULL, "
                     "located_at=NULL WHERE id = ?", (booking_id,))
    db().commit()
    return redirect(url_for("admin"))


@app.route("/admin/export.csv")
@admin_only
def export_csv():
    cur = db().execute("SELECT * FROM bookings ORDER BY id")
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([c[0] for c in cur.description])
    for row in cur:
        # Stop spreadsheet programs treating customer text as a formula
        writer.writerow([f"'{v}" if str(v).startswith(("=", "+", "-", "@")) else v for v in row])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=bookings.csv"})


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


if __name__ == "__main__":
    print("\n  Website:        http://127.0.0.1:5000")
    print("  Bookings page:  http://127.0.0.1:5000/admin")
    print("  Admin password is in instance/admin_password.txt\n")
    app.run(host="127.0.0.1", port=5000, debug=False)
