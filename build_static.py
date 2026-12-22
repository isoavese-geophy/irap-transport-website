"""Builds the GitHub Pages version of the website into docs/. Run: python build_static.py

GitHub Pages cannot run Python, so here the forms open WhatsApp instead of saving
bookings, and there is no dashboard. Run this again after changing config.py or a page.
"""
import re
import shutil
from pathlib import Path
from urllib.parse import quote

import config
from app import app

BASE = Path(__file__).resolve().parent
OUT = BASE / "docs"
PAGES = {"/": "index.html", "/services": "services.html", "/hire": "hire.html",
         "/about": "about.html", "/contact": "contact.html", "/book": "book.html"}


def link(match):
    attr, path, query = match.group(1), match.group(2), match.group(3) or ""
    return f'{attr}="{PAGES[path]}{query}"' if path in PAGES else match.group(0)


def must_replace(html, old, new):
    if old not in html:
        raise SystemExit(f"Page text changed, update build_static.py: {old[:60]}")
    return html.replace(old, new)


def convert(path, html):
    html = html.replace('="/static/', '="static/')
    html = re.sub(r'(href|action)="(/[a-z]*)([?#][^"]*)?"', link, html)
    if path in ("/book", "/hire"):
        html = re.sub(r'\s*<input type="hidden" name="csrf"[^>]*>', "", html)
        html = re.sub(r'\s*<input class="trap"[^>]*>', "", html)
        html = re.sub(r'<form method="post"[^>]*>',
                      f'<form class="panel" data-whatsapp="{config.WHATSAPP_NUMBER}">', html)
        for name in ("name", "phone", "travel_date", "end_date", "travel_time",
                     "passengers", "pickup"):
            html = re.sub(rf'(<input id="{name}" [^>]*?)(\s*)>',
                          lambda m: m[1] + ("" if "required" in m[1] else " required") + ">", html)
        html = must_replace(html, "Your location is sent with this request, only our team can see it, "
                            "and it is removed when the trip is completed or cancelled.",
                            "A map link is added to your WhatsApp message, which you can check before sending.")
        html = re.sub(r">Send (booking|hire) request<", ">Send on WhatsApp<", html)
        html = must_replace(html, '<script src="static/js/main.js"></script>',
                            '<script src="static/js/main.js"></script>\n<script src="static/js/pages.js"></script>')
    if path == "/book":
        html = must_replace(html, "Send your request and we will phone you to confirm.",
                            "Send your request on WhatsApp and we will contact you to confirm.")
    return html


shutil.rmtree(OUT, ignore_errors=True)
shutil.copytree(BASE / "static", OUT / "static", ignore=shutil.ignore_patterns("vendor", "admin.js"))
client = app.test_client()
for path, filename in PAGES.items():
    reply = client.get(path)
    assert reply.status_code == 200, path
    (OUT / filename).write_text(convert(path, reply.get_data(as_text=True)), encoding="utf-8")
(OUT / ".nojekyll").write_text("")
print("Built", OUT)
