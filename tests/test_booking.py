import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from backend.app import PUNE_TIME, create_app


class BookingTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app = create_app(Path(folder.name) / "test.db")
        self.client = self.app.test_client()
        self.headers = {"X-Demo-Session": str(uuid4()), "Idempotency-Key": str(uuid4())}
        self.form = {
            "source": "vanaz", "destination": "civil-court", "passengers": 2,
            "ticket_type": "return", "travel_date": datetime.now(PUNE_TIME).date().isoformat(),
        }

    def test_quote_and_book_use_same_server_fare(self):
        quoted = self.client.post("/api/fare", json=self.form)
        self.assertEqual(quoted.json, {"currency": "INR", "fare": 120, "payment": "simulated"})
        booking = self.client.post("/api/bookings", json={**self.form, "fare": 1}, headers=self.headers)
        self.assertEqual(booking.status_code, 201)
        self.assertEqual(booking.json["fare"], quoted.json["fare"])
        view = self.client.get(f"/api/bookings/{booking.json['booking_code']}", headers=self.headers)
        self.assertEqual(view.json, booking.json)

    def test_invalid_booking_fields_and_headers(self):
        yesterday = datetime.now(PUNE_TIME).date() - timedelta(days=1)
        for change in ({"source": "unknown"}, {"destination": "vanaz"}, {"source": ["vanaz"]},
                       {"passengers": "2"}, {"passengers": 0}, {"passengers": True},
                       {"passengers": 9}, {"ticket_type": "weekly"},
                       {"travel_date": "2026-02-30"}, {"travel_date": yesterday.isoformat()}):
            with self.subTest(change=change):
                form = {**self.form, **change}
                self.assertEqual(self.client.post("/api/fare", json=form).status_code, 400)
                self.assertEqual(self.client.post("/api/bookings", json=form, headers=self.headers).status_code, 400)
        self.assertEqual(self.client.post("/api/bookings", json=self.form).status_code, 400)
        self.assertEqual(self.client.get("/api/bookings", headers=self.headers).json, [])

    def test_concurrent_duplicate_requests_create_one_booking(self):
        def submit(_):
            with self.app.test_client() as client:
                return client.post("/api/bookings", json=self.form, headers=self.headers)
        with ThreadPoolExecutor(max_workers=4) as executor:
            responses = list(executor.map(submit, range(4)))
        self.assertEqual(sorted(response.status_code for response in responses), [200, 200, 200, 201])
        self.assertEqual(len({response.json["booking_code"] for response in responses}), 1)
        self.assertEqual(len(self.client.get("/api/bookings", headers=self.headers).json), 1)
        different = {**self.form, "passengers": 1}
        self.assertEqual(self.client.post("/api/bookings", json=different, headers=self.headers).status_code, 409)

    def test_ticket_is_session_scoped_and_cancellation_is_idempotent(self):
        ticket = self.client.post("/api/bookings", json=self.form, headers=self.headers).json
        path = f"/api/bookings/{ticket['booking_code']}"
        other = {"X-Demo-Session": str(uuid4())}
        self.assertEqual(self.client.get(path, headers=other).status_code, 404)
        self.assertEqual(self.client.post(path + "/cancel", headers=other).status_code, 404)
        for _ in range(2):
            response = self.client.post(path + "/cancel", headers=self.headers)
            self.assertEqual((response.status_code, response.json["status"]), (200, "CANCELLED"))
        self.assertEqual(self.client.get(path, headers=self.headers).json["status"], "CANCELLED")
        self.assertEqual(self.client.get("/api/bookings", headers=self.headers).json[0]["status"], "CANCELLED")
