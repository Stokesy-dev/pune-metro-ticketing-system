# Pune Metro Booking Demo

An unofficial, full-stack React and Flask demo originally built for a database lab at MIT World Peace University, Pune. Choose stations, receive a fare from the API, book with a simulated payment, and view or cancel the resulting demo ticket. The demo uses a limited sample station network. Its fares and tickets are for demonstration.

## Run locally

Use Node.js 24 or later and Python 3.11. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
METRO_DEMO_DB="/tmp/pune-metro-local-demo.db" python backend/app.py
```

Open [the local app](http://127.0.0.1:5000/). The default database is `pune_metro_booking_demo.db` in the working directory if you omit `METRO_DEMO_DB`. Use a fresh path for a clean demo. For frontend development, start `npm --prefix frontend run dev` alongside Flask. Vite proxies the API locally.

## Architecture

```text
Browser / React → Flask API → shared validation and fare calculation
                           └── SQLAlchemy → dedicated SQLite demo database
```

The API validates the sample station IDs, passenger count, ticket type and travel date. Booking uses the same calculation as quoting. A browser session scopes ticket access. Replaying a booking with the same request ID and details returns the original ticket. Cancellation is repeatable and keeps the ticket visible with its updated status. No payment gateway or payment information is involved.

`database/schema.sql` is the original MySQL lab schema with its procedure and trigger. The runnable demo uses SQLite and its own tables.

## Test

```bash
python -m unittest discover -s tests -v
npm --prefix frontend run build
```

The tests use fresh temporary SQLite databases and exercise fare/booking agreement, server-side validation, simultaneous duplicate requests, cross-session ticket access, and repeatable cancellation. For a browser smoke check, choose two stations, book, reopen the ticket from **My demo journeys**, cancel it, and reload to see the stored status. Select the same station twice to verify that quoting and booking are blocked.

### Public demo container

The root Dockerfile builds React and serves it with Flask and Gunicorn on `PORT` (default 10000). Deploy it as a free Docker web service. Its SQLite demo data lives in temporary storage, so a service restart may reset demo journeys. Payments stay simulated and no production database is required.
