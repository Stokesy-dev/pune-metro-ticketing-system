import os
import secrets
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo

from flask import Flask, jsonify, request, send_from_directory
from sqlalchemy import URL, create_engine, text

STATIONS = [
    {"id": "vanaz", "name": "Vanaz", "line": "Aqua Line", "zone": "West"},
    {"id": "ideal-colony", "name": "Ideal Colony", "line": "Aqua Line", "zone": "West"},
    {"id": "nal-stop", "name": "Nal Stop", "line": "Aqua Line", "zone": "Central"},
    {"id": "deccan", "name": "Deccan Gymkhana", "line": "Aqua Line", "zone": "Central"},
    {"id": "civil-court", "name": "Civil Court", "line": "Aqua Line", "zone": "Central"},
    {"id": "ruby-hall", "name": "Ruby Hall Clinic", "line": "Purple Line", "zone": "East"},
    {"id": "bund-garden", "name": "Bund Garden", "line": "Purple Line", "zone": "East"},
    {"id": "kalyani-nagar", "name": "Kalyani Nagar", "line": "Purple Line", "zone": "East"},
    {"id": "ramwadi", "name": "Ramwadi", "line": "Purple Line", "zone": "East"},
]

STATION_INDEX = {station["id"]: index for index, station in enumerate(STATIONS)}
PUNE_TIME = ZoneInfo("Asia/Kolkata")
DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


def uuid_value(raw):
    if not isinstance(raw, str):
        raise ValueError("A valid demo session or request ID is required.")
    try:
        return str(UUID(raw))
    except ValueError:
        raise ValueError("A valid demo session or request ID is required.") from None


def booking_details(payload):
    if not isinstance(payload, dict):
        raise ValueError("Please complete the booking fields.")
    source, destination = payload.get("source"), payload.get("destination")
    if not all(isinstance(station, str) and station in STATION_INDEX
               for station in (source, destination)):
        raise ValueError("Select two stations from the demo route.")
    if source == destination:
        raise ValueError("Source and destination must be different.")
    passengers = payload.get("passengers")
    if type(passengers) is not int or not 1 <= passengers <= 8:
        raise ValueError("Choose between 1 and 8 passengers.")
    ticket_type = payload.get("ticket_type")
    if ticket_type not in ("one-way", "return"):
        raise ValueError("Choose a one-way or return ticket.")
    raw_date = payload.get("travel_date")
    try:
        travel_date = date.fromisoformat(raw_date)
    except (ValueError, TypeError):
        raise ValueError("Enter a valid travel date.") from None
    if travel_date.isoformat() != raw_date or travel_date < datetime.now(PUNE_TIME).date():
        raise ValueError("Choose today or a future date in Pune.")
    distance = abs(STATION_INDEX[destination] - STATION_INDEX[source])
    fare = (10 + min(distance, 6) * 5) * passengers * (2 if ticket_type == "return" else 1)
    return {"source": source, "destination": destination, "passengers": passengers,
            "ticket_type": ticket_type, "travel_date": raw_date, "fare": fare}


def create_app(demo_path=None):
    app = Flask(__name__)
    # Demo bookings are isolated from the coursework MySQL schema and DATABASE_URL.
    demo_path = demo_path or os.getenv("METRO_DEMO_DB", "pune_metro_booking_demo.db")
    database = create_engine(URL.create("sqlite", database=os.fspath(demo_path)))
    with database.begin() as connection:
        connection.execute(text("""
            CREATE TABLE IF NOT EXISTS demo_bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                request_id TEXT NOT NULL,
                booking_code TEXT NOT NULL UNIQUE,
                source TEXT NOT NULL,
                destination TEXT NOT NULL,
                passengers INTEGER NOT NULL,
                ticket_type TEXT NOT NULL,
                fare INTEGER NOT NULL,
                travel_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'CONFIRMED',
                created_at TEXT NOT NULL,
                UNIQUE (session_id, request_id)
            )
        """))

    columns = "booking_code, source, destination, passengers, ticket_type, fare, travel_date, status, created_at"

    @app.errorhandler(ValueError)
    def invalid_input(error):
        return jsonify({"error": str(error)}), 400

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "pune-metro-api", "demo": True})

    @app.get("/api/stations")
    def stations():
        return jsonify(STATIONS)

    @app.post("/api/fare")
    def fare():
        details = booking_details(request.get_json(silent=True))
        return jsonify({"fare": details["fare"], "currency": "INR", "payment": "simulated"})

    @app.get("/api/bookings")
    def bookings():
        session_id = uuid_value(request.headers.get("X-Demo-Session"))
        with database.connect() as connection:
            return jsonify([dict(row) for row in connection.execute(text(
                f"SELECT {columns} FROM demo_bookings WHERE session_id = :session_id ORDER BY id DESC LIMIT 20"
            ), {"session_id": session_id}).mappings()])

    @app.post("/api/bookings")
    def book():
        session_id = uuid_value(request.headers.get("X-Demo-Session"))
        request_id = uuid_value(request.headers.get("Idempotency-Key"))
        details = booking_details(request.get_json(silent=True))
        with database.begin() as connection:
            changes = connection.execute(text("""
                INSERT INTO demo_bookings
                    (session_id, request_id, booking_code, source, destination, passengers,
                     ticket_type, fare, travel_date, created_at)
                VALUES (:session_id, :request_id, :booking_code, :source, :destination, :passengers,
                        :ticket_type, :fare, :travel_date, :created_at)
                ON CONFLICT (session_id, request_id) DO NOTHING
            """), {**details, "session_id": session_id, "request_id": request_id,
                   "booking_code": f"PM-{secrets.token_hex(6).upper()}",
                   "created_at": datetime.now(timezone.utc).isoformat()})
            row = connection.execute(text(
                f"SELECT {columns} FROM demo_bookings WHERE session_id = :session_id AND request_id = :request_id"
            ), {"session_id": session_id, "request_id": request_id}).mappings().one()
            if any(row[field] != details[field] for field in details):
                return jsonify({"error": "This request ID already belongs to another booking."}), 409
            return jsonify(dict(row)), 201 if changes.rowcount else 200

    def find_ticket(connection, code, session_id):
        return connection.execute(text(
            f"SELECT {columns} FROM demo_bookings WHERE booking_code = :code AND session_id = :session_id"
        ), {"code": code, "session_id": session_id}).mappings().one_or_none()

    @app.get("/api/bookings/<code>")
    def ticket(code):
        session_id = uuid_value(request.headers.get("X-Demo-Session"))
        with database.connect() as connection:
            row = find_ticket(connection, code, session_id)
            return (jsonify(dict(row)) if row is not None
                    else (jsonify({"error": "Ticket was not found in this demo session."}), 404))

    @app.post("/api/bookings/<code>/cancel")
    def cancel(code):
        session_id = uuid_value(request.headers.get("X-Demo-Session"))
        with database.begin() as connection:
            connection.execute(text("""
                UPDATE demo_bookings SET status = 'CANCELLED'
                WHERE booking_code = :code AND session_id = :session_id AND status = 'CONFIRMED'
            """), {"code": code, "session_id": session_id})
            row = find_ticket(connection, code, session_id)
            return (jsonify(dict(row)) if row is not None
                    else (jsonify({"error": "Ticket was not found in this demo session."}), 404))

    @app.get("/")
    def web():
        return send_from_directory(DIST, "index.html")

    @app.get("/assets/<path:name>")
    def assets(name):
        return send_from_directory(DIST / "assets", name)

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")))
