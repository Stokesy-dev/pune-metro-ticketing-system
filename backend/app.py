import os
import secrets
from datetime import datetime, timedelta

from flask import Flask, jsonify, request
from flask_cors import CORS
from sqlalchemy import create_engine, text

app = Flask(__name__)
CORS(app)

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///metro_demo.db")
engine = create_engine(DATABASE_URL, future=True)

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

def init_db():
    with engine.begin() as connection:
        connection.execute(text("""
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                booking_code VARCHAR(16) NOT NULL UNIQUE,
                source VARCHAR(80) NOT NULL,
                destination VARCHAR(80) NOT NULL,
                passengers INTEGER NOT NULL,
                ticket_type VARCHAR(20) NOT NULL,
                fare INTEGER NOT NULL,
                travel_date VARCHAR(20) NOT NULL,
                status VARCHAR(20) NOT NULL DEFAULT 'CONFIRMED',
                created_at VARCHAR(40) NOT NULL
            )
        """))

def calculate_fare(source, destination, passengers, ticket_type):
    source_index = next((i for i, station in enumerate(STATIONS) if station["id"] == source), 0)
    destination_index = next((i for i, station in enumerate(STATIONS) if station["id"] == destination), 0)
    distance = abs(destination_index - source_index)
    base = 10 + min(distance, 6) * 5
    multiplier = 2 if ticket_type == "return" else 1
    return base * multiplier * passengers

@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "service": "pune-metro-api"})

@app.get("/api/stations")
def stations():
    return jsonify(STATIONS)

@app.get("/api/bookings")
def bookings():
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT * FROM bookings ORDER BY id DESC LIMIT 20")).mappings().all()
    return jsonify([dict(row) for row in rows])

@app.post("/api/bookings")
def create_booking():
    payload = request.get_json(silent=True) or {}
    required = ["source", "destination", "passengers", "ticket_type", "travel_date"]
    if any(not payload.get(field) for field in required):
        return jsonify({"error": "Please complete every booking field."}), 400
    if payload["source"] == payload["destination"]:
        return jsonify({"error": "Source and destination must be different."}), 400

    passengers = max(1, min(int(payload["passengers"]), 8))
    fare = calculate_fare(payload["source"], payload["destination"], passengers, payload["ticket_type"])
    booking_code = f"PM-{secrets.token_hex(3).upper()}"
    now = datetime.utcnow().isoformat()
    with engine.begin() as connection:
        connection.execute(text("""
            INSERT INTO bookings (booking_code, source, destination, passengers, ticket_type, fare, travel_date, status, created_at)
            VALUES (:booking_code, :source, :destination, :passengers, :ticket_type, :fare, :travel_date, 'CONFIRMED', :created_at)
        """), {"booking_code": booking_code, "source": payload["source"], "destination": payload["destination"],
               "passengers": passengers, "ticket_type": payload["ticket_type"], "fare": fare,
               "travel_date": payload["travel_date"], "created_at": now})
    return jsonify({"booking_code": booking_code, "fare": fare, "status": "CONFIRMED", "travel_date": payload["travel_date"]}), 201

if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)

