from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import event, UniqueConstraint, CheckConstraint, Enum as SQLEnum
from sqlalchemy.ext.hybrid import hybrid_property
from datetime import datetime, timezone
import enum

# Module-level: database instance used throughout the app
db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'user'
    # Represents an application user. role is one of: 'admin', 'doctor', 'patient'.
    # Fields: id, username (unique), password_hash, role, email, is_active, created_at
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(50), nullable=False)  # 'admin', 'doctor', 'patient'
    email = db.Column(db.String(150), unique=True, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)  # For soft delete
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    # Add check constraint for role
    __table_args__ = (
        CheckConstraint(role.in_(['admin', 'doctor', 'patient']), name='check_user_role'),
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Department(db.Model):
    __tablename__ = 'department'
    # Medical department or specialization. Holds doctors and a description.
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationship
    doctors = db.relationship('Doctor', backref='department', lazy=True)

    # Dynamic property to count doctors
    @hybrid_property
    def doctors_registered(self):
        return len([d for d in self.doctors if d.user.is_active])


class Doctor(db.Model):
    __tablename__ = 'doctor'
    # Doctor profile linked to a User. Contains contact info, specialization and availability.
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False, unique=True)
    name = db.Column(db.String(150), nullable=False)
    specialization_id = db.Column(db.Integer, db.ForeignKey('department.id', ondelete='SET NULL'))
    contact = db.Column(db.String(50))
    experience_years = db.Column(db.Integer)

    # Relationships with proper cascading
    user = db.relationship('User', backref=db.backref('doctor', uselist=False, cascade='all, delete'))
    availabilities = db.relationship('Availability', backref='doctor', lazy=True, cascade='all, delete-orphan')
    appointments = db.relationship('Appointment', backref='doctor', lazy=True, cascade='all, delete-orphan')


class Patient(db.Model):
    __tablename__ = 'patient'
    # Patient profile linked to a User. Stores personal details like contact, address and gender.
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False, unique=True)
    name = db.Column(db.String(150), nullable=False)
    contact = db.Column(db.String(50))
    address = db.Column(db.Text)
    date_of_birth = db.Column(db.Date)
    gender = db.Column(db.String(50), nullable=True)

    # Relationships with proper cascading
    user = db.relationship('User', backref=db.backref('patient', uselist=False, cascade='all, delete'))
    appointments = db.relationship('Appointment', backref='patient', lazy=True, cascade='all, delete-orphan')


class Availability(db.Model):
    __tablename__ = 'availability'
    # Availability records for doctors. 'slots' is a JSON array of time ranges.
    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id', ondelete='CASCADE'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    slots = db.Column(db.JSON, nullable=False)  # Store slots as JSON array: [{"start_time": "09:00", "end_time": "10:00"}, ...]
    is_available = db.Column(db.Boolean, default=True)

    # Unique constraint to prevent duplicate availability dates
    __table_args__ = (
        UniqueConstraint('doctor_id', 'date', name='unique_doctor_availability_date'),
    )


class Appointment(db.Model):
    __tablename__ = 'appointment'
    # Appointment booking between a patient and a doctor for a specific date/time.
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id', ondelete='CASCADE'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id', ondelete='CASCADE'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    status = db.Column(db.String(50), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    treatment = db.relationship('Treatment', backref='appointment', uselist=False, cascade='all, delete-orphan')

    # Unique constraint to prevent double-booking
    __table_args__ = (
        db.Index('active_appointment_slot', 'doctor_id', 'date', 'start_time',
                 unique=True, sqlite_where=status != 'Cancelled'),
    )


class Treatment(db.Model):
    __tablename__ = 'treatment'
    # Medical treatment record tied to an appointment (diagnosis, prescription, tests, etc.).
    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointment.id', ondelete='CASCADE'), nullable=False, unique=True)
    diagnosis = db.Column(db.Text)
    prescription = db.Column(db.Text)
    visit_type = db.Column(db.String(100))
    test_done = db.Column(db.Text)
    medicine = db.Column(db.Text)
    treated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
