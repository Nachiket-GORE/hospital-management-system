import os
import secrets

import click
from flask import Flask
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.schema import CreateTable

from models import Appointment, User, db
from routes import main, retired_password


def migrate_slots():
    # SQLite table constraints cannot be dropped in place. Keep treatment
    # references intact by copying the original primary keys in one transaction.
    with db.engine.connect() as conn:
        run = conn.exec_driver_sql
        run('BEGIN IMMEDIATE')
        schema = run("SELECT sql FROM sqlite_master WHERE name='appointment'").scalar_one()
        if 'unique_appointment_slot' in schema:
            if run('PRAGMA foreign_keys').scalar():
                raise RuntimeError('Migration requires a connection with foreign keys off')
            table = Appointment.__table__
            ddl = str(CreateTable(table).compile(db.engine))
            run(ddl.replace('CREATE TABLE appointment ', 'CREATE TABLE appointment_new ', 1))
            columns = ', '.join(table.columns.keys())
            run(f'INSERT INTO appointment_new ({columns}) SELECT {columns} FROM appointment')
            run('DROP TABLE appointment')
            run('ALTER TABLE appointment_new RENAME TO appointment')
            for index in table.indexes:
                index.create(conn)
            if run('PRAGMA foreign_key_check').first():
                raise RuntimeError('Foreign key check failed. Migration rolled back.')
        conn.commit()


app = Flask(__name__, template_folder='Templates')
app.config.update(
    SECRET_KEY=os.environ.get('SECRET_KEY') or secrets.token_hex(32),
    SQLALCHEMY_DATABASE_URI=os.environ.get('HOSPITAL_DATABASE_URI', 'sqlite:///hospital.db'),
    SESSION_COOKIE_SAMESITE='Lax',
)
db.init_app(app)
CSRFProtect(app)
app.register_blueprint(main)

with app.app_context():
    db.create_all()
    migrate_slots()


@app.cli.command('set-admin')
@click.password_option()
def set_admin(password):
    """Create the local administrator or change its password."""
    if len(password) < 12 or retired_password(password):
        raise click.ClickException('Use a new password of at least 12 characters.')
    admin = User.query.filter_by(role='admin').one_or_none()
    if admin is None:
        admin = User(username='admin', email='admin@hospital.com', role='admin')
        db.session.add(admin)
    admin.set_password(password)
    db.session.commit()
    click.echo(f'Password set for {admin.email}')


if __name__ == '__main__':
    app.run()
