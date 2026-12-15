# Hospital appointment manager

This Flask and SQLite application connects doctors' schedules, patient bookings
and treatment records. Each user signs in to a dashboard tailored to their role.

## Features

### Patients

- **Find a doctor.** Search the directory and compare departments, years of
  experience and contact details before choosing a doctor.
- **Manage appointments.** View a doctor's schedule, choose an open time and
  confirm the booking. Reschedule an upcoming visit or cancel it from the
  appointments page.
- **Review treatment history.** Browse completed visits grouped by doctor.
  Each entry shows the visit date, tests, diagnosis, prescription and medicines
  recorded by the doctor.
- **Update a profile.** Edit contact information, address, date of birth and
  password.

### Doctors

- **Publish availability.** Add multiple time slots for a day and edit the
  schedule as availability changes. The app rejects overlapping slots.
- **Manage consultations.** Review upcoming appointments, cancel a booking
  when needed and mark a visit complete after the consultation.
- **Record treatment.** Review earlier visits with the same patient, then add
  or update the visit type, tests performed, diagnosis, prescription and medicines.

### Administrators

- **Organize departments and staff.** Create departments, register doctors,
  assign specializations and manage schedules on a doctor's behalf.
- **Manage accounts.** Search for users, edit profiles and deactivate or
  reactivate accounts while retaining their records.
- **Monitor appointments.** Review upcoming, completed and cancelled visits,
  open appointment details and look up patient histories.

### What happens when a booking changes?

If a patient moves a 9:00 appointment to 10:00, the app checks that the new
slot is still open before releasing the original one. If another patient books
a cancelled slot, they receive a separate appointment record. The original
patient's treatment stays linked to their visit. Completed visits cannot be
cancelled or rescheduled.

## Local setup

For an existing installation, stop the app and back up `instance/hospital.db`
before running Flask. The first Flask command can migrate the database.

Run these commands from the project folder using Python 3.13.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m flask --app app set-admin
python app.py
```

The administrator command prompts twice for a password of at least 12 characters.
It prints the login email and keeps the existing administrator account.
The old shipped password is blocked. Open http://127.0.0.1:5000/ after starting the app.

On macOS or Linux, create the environment with `python3 -m venv .venv` and
activate it with `source .venv/bin/activate`. Then follow the same installation
and startup commands beginning with `python -m pip install -r requirements.txt`.

## Data and configuration

Use synthetic data for demos and tests. Keep patient information, database
exports, credentials and screenshots of real records out of commits and issues.
The default database is created automatically in the ignored `instance/` directory.

The first startup or Flask command automatically migrates the SQLite appointment
table in a transaction. Cancelled appointments keep their original IDs, patient
links and treatments. Review historical records separately if patients had
already been reassigned by older versions.

Set SECRET_KEY to a private random value shared by all workers for persistent
sessions. Without it each process generates a new key and restarts sign users out.
Use the local Flask server for development only.

## Tests

Run `python -m unittest -v` for isolated in-memory tests. GitHub Actions runs
the same command on pushes and pull requests using Python 3.13 on Ubuntu.
