# Hospital appointment manager

This Flask application uses SQLite to manage appointments and treatment records.

| Role | Main tasks |
| --- | --- |
| Administrator | Manage departments, doctors, users and schedules |
| Doctor | Publish availability, record treatments and complete visits |
| Patient | Register, find a doctor, book or reschedule visits and review history |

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
