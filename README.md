# Pune Metro Ticketing System

A full-stack Pune Metro ticket booking MVP built for the Database Management Lab at MIT World Peace University, Pune.

## Stack

- React + Vite frontend
- Flask + Python REST API
- MySQL schema with stored procedure, trigger, and transaction-safe booking flow
- SQLite demo fallback for zero-config local development

## Run locally

```bash
# Terminal 1: API
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py

# Terminal 2: web app
cd frontend
npm install
npm run dev
```

The UI runs at `http://localhost:5173`. The API runs at `http://localhost:5000`.

To use MySQL, set `DATABASE_URL` to a SQLAlchemy-compatible URL such as `mysql+pymysql://user:password@localhost/pune_metro` and run `database/schema.sql`.

## Features

- Route and station selection with fare calculation
- One-way and return ticket booking
- Transaction-safe API booking endpoint
- Booking history and generated QR-style ticket card
- Admin-ready route/station schema
- Responsive dashboard interface

