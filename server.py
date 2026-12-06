import html
import sqlite3
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

DB_NAME = "hotel_reservation.db"


def get_db():
    db = sqlite3.connect(DB_NAME)
    db.row_factory = sqlite3.Row
    return db


def initialize_database():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS hotels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            city TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hotel_id INTEGER NOT NULL,
            room_type TEXT NOT NULL,
            capacity INTEGER NOT NULL,
            price REAL NOT NULL,
            FOREIGN KEY (hotel_id) REFERENCES hotels(id)
        );
        CREATE TABLE IF NOT EXISTS reservations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id INTEGER NOT NULL,
            guest_name TEXT NOT NULL,
            email TEXT NOT NULL,
            check_in TEXT NOT NULL,
            check_out TEXT NOT NULL,
            guests INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (room_id) REFERENCES rooms(id)
        );
        """
    )
    count = db.execute("SELECT COUNT(*) AS total FROM hotels").fetchone()["total"]
    if count == 0:
        db.execute("INSERT INTO hotels (name, city) VALUES (?, ?)", ("Palestine Grand Hotel", "Gaza"))
        db.execute("INSERT INTO hotels (name, city) VALUES (?, ?)", ("Sea View Hotel", "Gaza"))
        db.execute("INSERT INTO hotels (name, city) VALUES (?, ?)", ("Jerusalem Comfort Hotel", "Jerusalem"))
        hotels = db.execute("SELECT id, name FROM hotels").fetchall()
        room_data = [
            (hotels[0]["id"], "Single Room", 1, 35),
            (hotels[0]["id"], "Double Room", 2, 55),
            (hotels[1]["id"], "Family Room", 4, 90),
            (hotels[1]["id"], "Double Room", 2, 65),
            (hotels[2]["id"], "Single Room", 1, 45),
        ]
        db.executemany("INSERT INTO rooms (hotel_id, room_type, capacity, price) VALUES (?, ?, ?, ?)", room_data)
    db.commit()
    db.close()


def page(title, body):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
body{{font-family:Arial,sans-serif;background:#f2f6fa;margin:0;color:#203040}}
header{{background:#126782;color:white;padding:24px;text-align:center}}
main{{max-width:950px;margin:25px auto;padding:0 18px}}
.card{{background:white;border-radius:10px;padding:22px;margin:18px 0;box-shadow:0 2px 10px #ccd6dd}}
label{{display:block;font-weight:bold;margin-top:10px}} input,select{{width:100%;padding:10px;margin-top:5px;border:1px solid #b9c6cf;border-radius:5px;box-sizing:border-box}}
button,.button{{background:#126782;color:white;border:0;border-radius:5px;padding:11px 18px;margin-top:16px;cursor:pointer;text-decoration:none;display:inline-block}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}}
.room{{border:1px solid #d4e0e7;border-radius:8px;padding:15px}}
.success{{background:#e4f7e9;border-left:5px solid #27934b;padding:14px}}
.error{{background:#ffe8e8;border-left:5px solid #bd3333;padding:14px}}
small{{color:#607482}}
</style></head><body><header><h1>Hotel Reservation System</h1><p>Search rooms and create a reservation</p></header><main>{body}</main></body></html>"""


def home_page(message=""):
    notice = f'<div class="success">{html.escape(message)}</div>' if message else ""
    body = f"""{notice}<div class="card"><h2>Search Available Rooms</h2>
<form method="post" action="/search">
<label>City</label><input name="city" placeholder="Gaza" required>
<label>Check-in Date</label><input type="date" name="check_in" required>
<label>Check-out Date</label><input type="date" name="check_out" required>
<label>Number of Guests</label><input type="number" name="guests" min="1" value="1" required>
<button type="submit">Search Rooms</button></form></div>
<div class="card"><a class="button" href="/reservations">View Reservations</a></div>"""
    return page("Hotel Reservation System", body)


class HotelHandler(BaseHTTPRequestHandler):
    def send_html(self, content, status=200):
        data = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def read_form(self):
        length = int(self.headers.get("Content-Length", 0))
        return {key: values[0] for key, values in parse_qs(self.rfile.read(length).decode()).items()}

    def do_GET(self):
        route = urlparse(self.path).path
        if route == "/":
            self.send_html(home_page())
        elif route == "/reservations":
            db = get_db()
            rows = db.execute("""SELECT reservations.*, rooms.room_type, hotels.name AS hotel_name
                FROM reservations JOIN rooms ON rooms.id=reservations.room_id JOIN hotels ON hotels.id=rooms.hotel_id
                ORDER BY reservations.id DESC""").fetchall()
            db.close()
            items = "".join(f"<div class='room'><b>Reservation #{r['id']}</b><br>{html.escape(r['guest_name'])}<br>{html.escape(r['hotel_name'])} - {html.escape(r['room_type'])}<br>{r['check_in']} to {r['check_out']}<br>Guests: {r['guests']}<br><a class='button' href='/cancel?id={r['id']}'>Cancel</a></div>" for r in rows)
            body = "<div class='card'><h2>Reservations</h2>" + (f"<div class='grid'>{items}</div>" if items else "<p>No reservations yet.</p>") + "<a class='button' href='/'>Back to Search</a></div>"
            self.send_html(page("Reservations", body))
        elif route == "/cancel":
            reservation_id = parse_qs(urlparse(self.path).query).get("id", [""])[0]
            db = get_db(); db.execute("DELETE FROM reservations WHERE id=?", (reservation_id,)); db.commit(); db.close()
            self.send_html(home_page("Reservation cancelled successfully."))
        else:
            self.send_html(page("Not Found", "<div class='card'><h2>Page not found</h2><a class='button' href='/'>Home</a></div>"), 404)

    def do_POST(self):
        form = self.read_form()
        if self.path == "/search":
            city = form.get("city", "").strip(); check_in = form.get("check_in", ""); check_out = form.get("check_out", ""); guests = int(form.get("guests", "1"))
            db = get_db()
            rooms = db.execute("""SELECT rooms.*, hotels.name AS hotel_name, hotels.city FROM rooms JOIN hotels ON hotels.id=rooms.hotel_id
                WHERE lower(hotels.city)=lower(?) AND rooms.capacity>=?
                AND rooms.id NOT IN (SELECT room_id FROM reservations WHERE check_in < ? AND check_out > ?)""", (city, guests, check_out, check_in)).fetchall()
            db.close()
            cards = "".join(f"""<div class='room'><h3>{html.escape(r['hotel_name'])}</h3><p>{html.escape(r['room_type'])} | Capacity: {r['capacity']} | ${r['price']:.2f}/night</p>
<form method='post' action='/reserve'><input type='hidden' name='room_id' value='{r['id']}'><input type='hidden' name='check_in' value='{html.escape(check_in)}'><input type='hidden' name='check_out' value='{html.escape(check_out)}'><input type='hidden' name='guests' value='{guests}'><label>Your Name</label><input name='guest_name' required><label>Email</label><input type='email' name='email' required><button type='submit'>Reserve Room</button></form></div>""" for r in rooms)
            body = f"<div class='card'><h2>Available Rooms</h2><p>Search: {html.escape(city)}, {check_in} to {check_out}</p>" + (f"<div class='grid'>{cards}</div>" if cards else "<div class='error'>No available rooms found. Try another search.</div>") + "<a class='button' href='/'>New Search</a></div>"
            self.send_html(page("Available Rooms", body))
        elif self.path == "/reserve":
            db = get_db(); db.execute("INSERT INTO reservations (room_id,guest_name,email,check_in,check_out,guests,created_at) VALUES (?,?,?,?,?,?,?)", (form["room_id"], form["guest_name"].strip(), form["email"].strip(), form["check_in"], form["check_out"], form["guests"], datetime.now().isoformat(timespec="seconds"))); db.commit(); db.close()
            self.send_html(home_page("Reservation created successfully."))
        else:
            self.send_html(page("Not Found", "<h2>Page not found</h2>"), 404)


if __name__ == "__main__":
    initialize_database()
    print("Hotel Reservation System running at http://localhost:8000")
    HTTPServer(("localhost", 8000), HotelHandler).serve_forever()
