"""Run with python -m unittest -v. Only uses in-memory SQLite."""
import os
import re
import unittest
from datetime import date, timedelta
from unittest.mock import patch

with patch.dict(os.environ, HOSPITAL_DATABASE_URI="sqlite://"):
    from app import app, db, migrate_slots
from models import Appointment, User
from routes import validated_slots


class HospitalTests(unittest.TestCase):
    def setUp(self):
        app.testing = True
        self.assertEqual(app.config["SQLALCHEMY_DATABASE_URI"], "sqlite://")
        with app.app_context():
            db.drop_all()
            db.create_all()
        self.day = str(date.today() + timedelta(days=2))
        self.slot = f"/book_appointment/1/{self.day}/09:00/09:30"
        self.other = f"/book_appointment/1/{self.day}/10:00/10:30"

    def post(self, client, url, **data):
        token = re.search(r'name="csrf_token"[^>]*value="([^"]+)', client.get("/login").text)
        response = client.post(url, data=dict(data, csrf_token=token[1]), follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        return response

    def login(self, name, dashboard):
        client = app.test_client()
        credentials = dict(email=name + "@example.com", password="ExamplePassword123")
        if dashboard == "/patient":
            self.post(client, "/register", username=name, confirm_password=credentials["password"],
                      gender="Other", contact="1234567890", **credentials)
        if name == "admin":
            credentials["email"] = "admin@hospital.com"
        self.assertEqual(self.post(client, "/login", **credentials).request.path, dashboard)
        return client

    def setup_visits(self):
        result = app.test_cli_runner().invoke(args=["set-admin", "--password", "ExamplePassword123"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.admin = self.login("admin", "/admin")
        self.post(self.admin, "/admin/add_department", name="General", description="Test")
        self.post(self.admin, "/admin/add_doctor", name="Doctor", specialization_id=1,
                  experience_years=2, email="doctor@example.com", password="ExamplePassword123",
                  contact="1234567890")
        self.doctor = self.login("doctor", "/doctor")
        self.post(self.doctor, "/doctor/create_availability", date=self.day,
                  **{"start_time[]": ["09:00", "10:00"], "end_time[]": ["09:30", "10:30"]})
        self.first = self.login("First", "/patient")
        self.second = self.login("Second", "/patient")
        self.assertIn(self.slot, self.first.get("/doctor/1/availability").text)
        self.post(self.first, self.slot)

    def test_rebooking_preserves_original_treatment(self):
        self.setup_visits()
        self.post(self.doctor, "/update_patient_history/1", diagnosis="Original", test_done="Sample",
                  visit_type="Consultation", prescription="Example", medicine="Example")
        self.assertIn("Original", self.doctor.get("/update_patient_history/1").text)
        self.post(self.doctor, "/update_patient_history/1", diagnosis="Revised")
        self.post(self.first, "/cancel_appointment/1")
        self.post(self.second, self.slot)
        self.post(self.doctor, "/mark_complete/1")
        self.post(self.doctor, "/mark_complete/2")
        self.post(self.second, "/cancel_appointment/2")
        self.post(self.first, self.slot)
        with app.app_context():
            old, new = Appointment.query.order_by(Appointment.id).all()
            self.assertEqual((old.status, old.patient_id, old.treatment.diagnosis),
                             ("Cancelled", 1, "Revised"))
            self.assertEqual((new.status, new.patient_id, new.treatment), ("Completed", 2, None))
        self.assertNotIn("Revised", self.second.get("/patient/history").text)

    def test_rescheduling_and_conflicts(self):
        self.setup_visits()
        self.post(self.second, self.slot)
        self.post(self.second, self.other)
        target = self.day + "|10:00|10:30"
        self.post(self.first, "/update_appointment/1", new_slot=target)
        with app.app_context():
            self.assertEqual(db.session.get(Appointment, 1).start_time.hour, 9)
        self.post(self.second, "/cancel_appointment/2")
        self.assertIn(target, self.first.get("/update_appointment/1").text)
        self.post(self.first, "/update_appointment/1", new_slot=target)
        with app.app_context():
            self.assertEqual(db.session.get(Appointment, 1).start_time.hour, 10)
            self.assertEqual(db.session.get(Appointment, 2).status, "Cancelled")

    def test_settings_and_validation(self):
        self.assertFalse(app.debug)
        self.assertEqual(app.test_client().post("/login").status_code, 400)
        self.assertFalse(validated_slots(["09:00", "09:15"], ["09:30", "10:00"]))
        self.assertFalse(validated_slots(["14:00"], ["10:00"]))
        with app.app_context():
            self.assertEqual(User.query.count(), 0)
            migrate_slots()
            for template in app.jinja_env.list_templates():
                app.jinja_env.get_template(template)
