# IRAP Transport Services Website

## Run it in VS Code
You need Python 3.9+ (python.org; tick "Add Python to PATH") and the VS Code Python extension.
You need internet the first time only, to install Flask.

1. Unzip the file, then in VS Code choose File > Open Folder and pick `irap_transport`.
2. Open Terminal > New Terminal and type:

       py -m venv .venv
       .venv\Scripts\python -m pip install -r requirements.txt
       .venv\Scripts\python app.py

   On Mac or Linux use `python3 -m venv .venv` and `.venv/bin/python` instead.
3. Open http://127.0.0.1:5000 in your browser. Press Ctrl+C in the terminal to stop.

Shortcut on Windows: double-click `run_windows.bat`.

## See your bookings
Go to http://127.0.0.1:5000/admin. The password is created on first run and saved in
`instance/admin_password.txt`. You can edit that file, then restart the website.

Bookings are stored in `instance/bookings.db`. Back this file up. The website does not
send email or SMS, so check the admin page regularly and phone each new customer.

## WhatsApp
The website opens WhatsApp chats to the number in `WHATSAPP_NUMBER` in `config.py`.
Make sure that number is registered on WhatsApp. Customers press Send themselves.

## Customer location
Customers can tap "Use my current location" when booking, or afterwards. It appears as a pin
on your dashboard map. It is a one-time position, not live tracking, and it is deleted when you
mark the booking Completed or Cancelled. The map needs internet.

Phones only allow location on a secure `https://` website (or on the same computer at
127.0.0.1). So it will work for customers once the site is hosted with HTTPS.

## Change your details
Phone numbers, email, fare and routes are in `config.py`.
Page text is in `templates/`, colours in `static/css/style.css`, pictures in `static/img/`.
For sharper pictures, replace `logo.png` and `vehicles.jpg` with your original files.

## Putting it online
Running it on your computer is only visible to you. Customers can use it once it is on a
web host that runs Python (for example PythonAnywhere or Render), with your own domain if
you want one. On the host:
- run it with the host's Python web server setup, not `python app.py`
- set IRAP_SECRET_KEY and IRAP_ADMIN_PASSWORD to long private values
- use HTTPS and set SESSION_COOKIE_SECURE=True in app.py
- make sure the `instance` folder is kept between restarts, or bookings will be lost

## GitHub Pages version
`docs/` is a copy of the website that GitHub can publish free. Its forms send requests to
WhatsApp, with a map link if the customer shares their location. It has no dashboard and
saves no bookings. After changing `config.py` or a page, run `python build_static.py`.
To publish: repository Settings > Pages > Deploy from a branch > `main`, folder `/docs`.
