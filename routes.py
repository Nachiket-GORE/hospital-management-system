import hashlib
from sqlalchemy.exc import IntegrityError
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from models import db, User, Department, Doctor, Patient, Availability, Appointment, Treatment
from forms import LoginForm, RegisterForm, DepartmentForm, DoctorForm, EditDoctorProfileForm, EditPatientProfileForm, AvailabilityForm, AdminEditDoctorForm
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime

# Main blueprint for application routes: handles authentication, admin, doctor, and patient views.
main = Blueprint('main', __name__)

def retired_password(password):
    # Block the old public bootstrap credential even in existing databases.
    return hashlib.sha256(password.encode()).hexdigest() == (
        '240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9'
    )


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Decorator to ensure a user is logged in (session must contain 'user_id').
        user = db.session.get(User, session['user_id']) if 'user_id' in session else None
        if not user or not user.is_active or user.role != session.get('role'):
            session.clear()
            return redirect(url_for('main.login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(role):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Decorator to ensure the logged-in user has the required role.
            if 'user_id' not in session or session.get('role') != role:
                flash('Access denied.', 'danger')
                return redirect(url_for('main.login'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

@main.route('/')
def index():
    # Root route: redirect visitors to the login page
    return redirect(url_for('main.login'))


# Route: Login
# Handles GET (render login form) and POST (validate credentials by email, set session and redirect
# user to their dashboard based on role). Uses `LoginForm` which validates email/password.
@main.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        # Authenticate user by email and password. Sets session on success.
        user = User.query.filter_by(email=form.email.data).first()
        if user and user.check_password(form.password.data) and user.is_active:
            if user.role == 'admin' and retired_password(form.password.data):
                flash('Administrator password reset required. Run flask set-admin locally.', 'danger')
                return redirect(url_for('main.login'))
            session.clear()
            session['user_id'] = user.id
            session['role'] = user.role
            if user.role == 'admin':
                return redirect(url_for('main.admin_dashboard'))
            elif user.role == 'doctor':
                return redirect(url_for('main.doctor_dashboard'))
            elif user.role == 'patient':
                return redirect(url_for('main.patient_dashboard'))
        flash('Invalid email or password', 'danger')
    return render_template('login.html', form=form)


# Route: Register
# Handles new patient registration. Creates a User and corresponding Patient profile
# and redirects the user to the login page on success.
@main.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        # Prevent duplicate username/email and create user + patient
        existing_user = User.query.filter((User.username == form.username.data) | (User.email == form.email.data)).first()
        if existing_user:
            flash('Username or email already exists.', 'danger')
        else:
            user = User(username=form.username.data, email=form.email.data, role='patient')
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.commit()
            # Get contact and gender from form data and create patient profile
            contact = request.form.get('contact')
            gender = request.form.get('gender')
            patient = Patient(
                user_id=user.id,
                name=form.username.data,
                contact=contact,
                gender=gender
            )
            db.session.add(patient)
            db.session.commit()
            flash('Registration successful. Please log in.', 'success')
            return redirect(url_for('main.login'))
    return render_template('register.html', form=form)


# Route: Logout
# Clears session to log the user out and redirects to login.
@main.route('/logout')
@login_required
def logout():
    session.clear()
    return redirect(url_for('main.login'))

# Route: Admin dashboard
# Shows high-level counts (doctors, patients, appointments) and department list for admins.
@main.route('/admin')
@login_required
@role_required('admin')
def admin_dashboard():
    total_doctors = Doctor.query.count()
    total_patients = Patient.query.count()
    total_appointments = Appointment.query.count()
    departments = Department.query.all()
    return render_template('admin.html', total_doctors=total_doctors, total_patients=total_patients, total_appointments=total_appointments, departments=departments)

# Route: Add department (admin)
# Handles POST to create a new Department record.
@main.route('/admin/add_department', methods=['POST'])
@login_required
@role_required('admin')
def add_department():
    name = request.form.get('name')
    description = request.form.get('description')
    if name:
        department = Department(name=name, description=description)
        db.session.add(department)
        db.session.commit()
        flash('Department added successfully.', 'success')
    else:
        flash('Department name is required.', 'danger')
    return redirect(url_for('main.admin_dashboard'))

# Route: Add doctor (admin)
# Creates a User with role 'doctor' and associated Doctor profile after validation.
@main.route('/admin/add_doctor', methods=['POST'])
@login_required
@role_required('admin')
def add_doctor():
    name = request.form.get('name')
    specialization_id = request.form.get('specialization_id')
    experience_years = request.form.get('experience_years')
    email = request.form.get('email')
    contact = request.form.get('contact')
    password = request.form.get('password')

    if not all([name, specialization_id, experience_years, email, password]):
        flash('All fields are required.', 'danger')
        return redirect(url_for('main.all_doctors'))

    existing_user = User.query.filter_by(email=email).first()
    if existing_user:
        flash('Email already exists.', 'danger')
        return redirect(url_for('main.all_doctors'))

    user = User(username=name, email=email, role='doctor')
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    doctor = Doctor(user_id=user.id, name=name, specialization_id=int(specialization_id), experience_years=int(experience_years), contact=contact)
    db.session.add(doctor)
    db.session.commit()

    flash('Doctor added successfully.', 'success')
    return redirect(url_for('main.all_doctors'))

# Route: List all doctors (admin)
# Returns a page listing doctors and departments for admin management.
@main.route('/admin/all_doctors')
@login_required
@role_required('admin')
def all_doctors():
    doctors = Doctor.query.all()
    departments = Department.query.all()
    return render_template('all_doctors.html', doctors=doctors, departments=departments)

# Route: Admin create availability for a doctor
# GET: show existing availabilities; POST: create new availability slots for the doctor.
@main.route('/admin/create_availability/<int:doctor_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_create_availability(doctor_id):
    doctor = db.get_or_404(Doctor, doctor_id)

    # Admin can create availability slots for a given doctor and date.
    if request.method == 'POST':
        date = request.form.get('date')
        start_times = request.form.getlist('start_time[]')
        end_times = request.form.getlist('end_time[]')

        if not date:
            flash('Date is required.', 'danger')
            return redirect(url_for('main.admin_create_availability', doctor_id=doctor_id))

        if not start_times or not end_times or len(start_times) != len(end_times):
            flash('Please provide valid time slots.', 'danger')
            return redirect(url_for('main.admin_create_availability', doctor_id=doctor_id))

        # Convert provided start/end times into JSON slots
        slots = validated_slots(start_times, end_times)
        if not slots:
            flash('Enter valid, non-overlapping time slots with the end after the start.', 'danger')
            return redirect(url_for('main.admin_create_availability', doctor_id=doctor_id))

        try:
            # Parse the selected date string into a date object
            availability_date = datetime.strptime(date, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date format.', 'danger')
            return redirect(url_for('main.admin_create_availability', doctor_id=doctor_id))

        # Check if availability for this date already exists
        existing_availability = Availability.query.filter_by(doctor_id=doctor.id, date=availability_date).first()
        if existing_availability:
            flash('Availability for this date already exists.', 'danger')
            return redirect(url_for('main.admin_create_availability', doctor_id=doctor_id))

        availability = Availability(
            doctor_id=doctor.id,
            date=availability_date,
            slots=slots
        )
        db.session.add(availability)
        db.session.commit()
        flash('Availability added successfully.', 'success')
        return redirect(url_for('main.admin_create_availability', doctor_id=doctor_id))

    availabilities = Availability.query.filter_by(doctor_id=doctor.id).order_by(Availability.date).all()
    return render_template('admin_create_availability.html', doctor=doctor, availabilities=availabilities)

# Route: Admin edit availability
# Edit slots for an existing availability record.
@main.route('/admin/edit_availability/<int:availability_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin_edit_availability(availability_id):
    availability = db.get_or_404(Availability, availability_id)

    if request.method == 'POST':
        start_times = request.form.getlist('start_time[]')
        end_times = request.form.getlist('end_time[]')

        if not start_times or not end_times or len(start_times) != len(end_times):
            flash('Please provide valid time slots.', 'danger')
            return redirect(request.path)

        # Convert to JSON format
        slots = validated_slots(start_times, end_times)
        if not slots:
            flash('Enter valid, non-overlapping time slots with the end after the start.', 'danger')
            return redirect(request.path)

        availability.slots = slots
        db.session.commit()
        flash('Availability updated successfully.', 'success')
        return redirect(url_for('main.admin_create_availability', doctor_id=availability.doctor_id))

    return render_template('edit_availability.html', availability=availability)

# Route: Admin delete availability
# Deletes an availability only if there are no booked appointments for that date.
@main.route('/admin/delete_availability/<int:availability_id>', methods=['POST'])
@login_required
@role_required('admin')
def admin_delete_availability(availability_id):
    availability = db.get_or_404(Availability, availability_id)

    # Check if there are any booked appointments for this availability
    booked_appointments = Appointment.query.filter_by(
        doctor_id=availability.doctor_id,
        date=availability.date,
        status='Booked'
    ).all()

    # Prevent deletion when booked appointments exist for the availability date
    if booked_appointments:
        flash('Cannot delete availability with booked appointments.', 'danger')
        return redirect(url_for('main.admin_create_availability', doctor_id=availability.doctor_id))

    db.session.delete(availability)
    db.session.commit()
    flash('Availability deleted successfully.', 'success')
    return redirect(url_for('main.admin_create_availability', doctor_id=availability.doctor_id))

# Route: Admin list users
# Shows all users (currently filtered to patients); used to manage users.
@main.route('/admin/all_users')
@login_required
@role_required('admin')
def all_users():
    users = User.query.filter_by(role='patient').all()
    return render_template('all_users.html', users=users)

# Route: Admin edit user
# GET: show edit form; POST: update user and associated patient/doctor profile fields.
@main.route('/admin/edit_user/<int:user_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def edit_user(user_id):
    user = db.get_or_404(User, user_id)
    departments = Department.query.all()

    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')

        if not name or not email:
            flash('Name and email are required.', 'danger')
            return redirect(url_for('main.edit_user', user_id=user_id))

        # Check if email is already taken by another user
        existing_user = User.query.filter(User.email == email, User.id != user_id).first()
        if existing_user:
            flash('Email already exists.', 'danger')
            return redirect(url_for('main.edit_user', user_id=user_id))

        # Update user fields
        user.email = email
        # Do NOT overwrite `username` here — keep the username the user originally provided.
        # Previously `user.username` was set to the email which caused the username
        # in the DB to become the email. We preserve username unless explicitly changed.

        if user.role == 'patient':
            patient = user.patient
            if patient:
                patient.name = name
                patient.contact = request.form.get('contact')
                patient.address = request.form.get('address')
                date_of_birth_str = request.form.get('date_of_birth')
                if date_of_birth_str:
                    patient.date_of_birth = datetime.strptime(date_of_birth_str, '%Y-%m-%d').date()
                else:
                    patient.date_of_birth = None
                patient.gender = request.form.get('gender')
        elif user.role == 'doctor':
            doctor = user.doctor
            if doctor:
                doctor.name = name
                doctor.specialization_id = int(request.form.get('specialization_id'))
                doctor.experience_years = int(request.form.get('experience_years'))
                doctor.contact = request.form.get('contact')

        db.session.commit()
        flash('User updated successfully.', 'success')
        return redirect(url_for('main.all_users'))

    return render_template('edit_user.html', user=user, departments=departments)

# Route: Toggle user active status (admin)
# Soft-activates or deactivates a user account.
@main.route('/admin/toggle_user_status/<int:user_id>', methods=['POST'])
@login_required
@role_required('admin')
def toggle_user_status(user_id):
    user = db.get_or_404(User, user_id)
    user.is_active = not user.is_active
    db.session.commit()
    status = 'activated' if user.is_active else 'deactivated'
    flash(f'User {status} successfully.', 'success')
    return redirect(url_for('main.all_users'))

# Route: Admin view patient history
# Aggregates completed treatments for a patient grouped by doctor.
@main.route('/admin/user_history/<int:user_id>')
@login_required
@role_required('admin')
def admin_user_history(user_id):
    user = db.get_or_404(User, user_id)
    if user.role != 'patient':
        flash('Only patient histories can be viewed.', 'danger')
        return redirect(url_for('main.all_users'))

    patient = user.patient
    if not patient:
        flash('Patient profile not found.', 'danger')
        return redirect(url_for('main.all_users'))

    # Get all treatments for this patient, grouped by doctor
    treatments_by_doctor = {}
    treatments = Treatment.query.join(Appointment).filter(
        Appointment.patient_id == patient.id,
        Appointment.status == 'Completed'
    ).order_by(Appointment.date.desc()).all()

    for treatment in treatments:
        doctor_id = treatment.appointment.doctor_id
        if doctor_id not in treatments_by_doctor:
            treatments_by_doctor[doctor_id] = {
                'doctor': treatment.appointment.doctor,
                'treatments': []
            }
        treatments_by_doctor[doctor_id]['treatments'].append(treatment)

    # Convert to list and sort by most recent treatment date
    doctor_history = []
    for doctor_id, data in treatments_by_doctor.items():
        # Sort treatments by date descending (newest first)
        data['treatments'].sort(key=lambda t: t.appointment.date, reverse=True)
        # Add visit count
        data['visit_count'] = len(data['treatments'])
        doctor_history.append(data)

    # Sort doctors by most recent treatment date
    doctor_history.sort(key=lambda d: d['treatments'][0].appointment.date if d['treatments'] else db.func.current_date(), reverse=True)

    return render_template('admin_user_history.html', doctor_history=doctor_history)

# Route: Admin edit doctor profile
# Allows admins to update doctor and linked user record.
@main.route('/admin/edit_doctor/<int:doctor_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def edit_doctor(doctor_id):
    doctor = db.get_or_404(Doctor, doctor_id)
    departments = Department.query.all()

    if request.method == 'POST':
        name = request.form.get('name')
        specialization_id = request.form.get('specialization_id')
        experience_years = request.form.get('experience_years')
        email = request.form.get('email')
        contact = request.form.get('contact')
        password = request.form.get('password')

        if not all([name, specialization_id, experience_years, email]):
            flash('Name, specialization, experience, and email are required.', 'danger')
            return redirect(url_for('main.edit_doctor', doctor_id=doctor_id))

        # Check if email is already taken by another user
        existing_user = User.query.filter(User.email == email, User.id != doctor.user_id).first()
        if existing_user:
            flash('Email already exists.', 'danger')
            return redirect(url_for('main.edit_doctor', doctor_id=doctor_id))

        # Update doctor fields
        doctor.name = name
        doctor.specialization_id = int(specialization_id)
        doctor.experience_years = int(experience_years)
        doctor.contact = contact

        # Update user fields
        doctor.user.email = email
        # Keep doctor's username unchanged instead of forcing it to match email.
        if password:
            doctor.user.set_password(password)

        db.session.commit()
        flash('Doctor updated successfully.', 'success')
        return redirect(url_for('main.all_doctors'))

    return render_template('edit_doctor.html', doctor=doctor, departments=departments)

# Route: Toggle doctor account status (admin)
@main.route('/admin/toggle_doctor_status/<int:doctor_id>', methods=['POST'])
@login_required
@role_required('admin')
def toggle_doctor_status(doctor_id):
    doctor = db.get_or_404(Doctor, doctor_id)
    doctor.user.is_active = not doctor.user.is_active
    db.session.commit()
    status = 'activated' if doctor.user.is_active else 'deactivated'
    flash(f'Doctor {status} successfully.', 'success')
    return redirect(url_for('main.all_doctors'))

# Route: Admin view all appointments
# Splits appointments into upcoming/booked, completed, and cancelled lists.
@main.route('/admin/all_appointments')
@login_required
@role_required('admin')
def all_appointments():
    # Get upcoming appointments (Booked status, future dates)
    upcoming_appointments = Appointment.query.filter(
        Appointment.status == 'Booked',
        Appointment.date >= db.func.current_date()
    ).order_by(Appointment.date, Appointment.start_time).all()

    # Get completed appointments
    completed_appointments = Appointment.query.filter(
        Appointment.status == 'Completed'
    ).order_by(Appointment.date.desc(), Appointment.start_time.desc()).all()

    # Get cancelled appointments
    cancelled_appointments = Appointment.query.filter(
        Appointment.status == 'Cancelled'
    ).order_by(Appointment.date.desc(), Appointment.start_time.desc()).all()

    return render_template('all_appointments.html',
                         upcoming_appointments=upcoming_appointments,
                         completed_appointments=completed_appointments,
                         cancelled_appointments=cancelled_appointments)

# Route: Admin appointment profile
# Displays a single appointment and the patient's treatment history with this doctor.
@main.route('/appointment_profile/<int:appointment_id>')
@login_required
@role_required('admin')
def appointment_profile(appointment_id):
    appointment = db.get_or_404(Appointment, appointment_id)

    # Get patient history with this doctor
    patient_history = Treatment.query.join(Appointment).filter(
        Appointment.patient_id == appointment.patient_id,
        Appointment.doctor_id == appointment.doctor_id,
        Appointment.status == 'Completed'
    ).order_by(Appointment.date.desc()).all()

    return render_template('appointment_profile.html',
                         appointment=appointment,
                         patient_history=patient_history)

# Route: Doctor dashboard
# Shows counts (total/completed) and upcoming appointments for the logged-in doctor.
@main.route('/doctor')
@login_required
@role_required('doctor')
def doctor_dashboard():
    doctor = Doctor.query.filter_by(user_id=session['user_id']).first()
    if not doctor:
        flash('Doctor profile not found.', 'danger')
        return redirect(url_for('main.login'))

    total_appointments = Appointment.query.filter_by(doctor_id=doctor.id).count()
    completed_appointments = Appointment.query.filter_by(doctor_id=doctor.id, status='Completed').count()
    upcoming_appointments = Appointment.query.filter(
        Appointment.doctor_id == doctor.id,
        Appointment.status.in_(['Booked']),
        Appointment.date >= db.func.current_date()
    ).order_by(Appointment.date, Appointment.start_time).all()

    return render_template('doctor.html', doctor=doctor, total_appointments=total_appointments,
                         completed_appointments=completed_appointments, upcoming_appointments=upcoming_appointments)

# Route: Doctor edit own profile
# Allows doctors to update their profile and linked user email/password.
@main.route('/doctor/edit_profile', methods=['GET', 'POST'])
@login_required
@role_required('doctor')
def edit_doctor_profile():
    doctor = Doctor.query.filter_by(user_id=session['user_id']).first()
    if not doctor:
        flash('Doctor profile not found.', 'danger')
        return redirect(url_for('main.login'))

    form = EditDoctorProfileForm()
    if form.validate_on_submit():
        # Check if email is already taken by another user
        existing_user = User.query.filter(User.email == form.email.data, User.id != doctor.user_id).first()
        if existing_user:
            flash('Email already exists.', 'danger')
            return redirect(url_for('main.edit_doctor_profile'))

        # Update doctor fields
        doctor.name = form.name.data
        doctor.specialization_id = form.specialization_id.data
        doctor.experience_years = form.experience_years.data
        doctor.contact = form.contact.data

        # Update user fields
        doctor.user.email = form.email.data
        doctor.user.username = form.email.data  # Update username to match email
        if form.password.data:
            doctor.user.set_password(form.password.data)

        db.session.commit()
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('main.doctor_dashboard'))

    # Pre-populate form with current data
    form.name.data = doctor.name
    form.email.data = doctor.user.email
    form.specialization_id.data = doctor.specialization_id
    form.experience_years.data = doctor.experience_years
    form.contact.data = doctor.contact

    return render_template('edit_doctor_profile.html', form=form)

# Route: Patient dashboard
# Shows patient-specific counts and appointment lists (upcoming/completed/cancelled).
@main.route('/patient')
@login_required
@role_required('patient')
def patient_dashboard():
    patient = Patient.query.filter_by(user_id=session['user_id']).first()
    if not patient:
        flash('Patient profile not found.', 'danger')
        return redirect(url_for('main.login'))

    total_appointments = Appointment.query.filter_by(patient_id=patient.id).count()
    completed_appointments_count = Appointment.query.filter_by(patient_id=patient.id, status='Completed').count()
    completed_appointments_list = Appointment.query.filter_by(patient_id=patient.id, status='Completed').order_by(Appointment.date.desc(), Appointment.start_time.desc()).all()
    upcoming_appointments = Appointment.query.filter(
        Appointment.patient_id == patient.id,
        Appointment.status.in_(['Booked']),
        Appointment.date >= db.func.current_date()
    ).order_by(Appointment.date, Appointment.start_time).all()
    cancelled_appointments = Appointment.query.filter_by(patient_id=patient.id, status='Cancelled').order_by(Appointment.date.desc(), Appointment.start_time.desc()).all()

    departments = Department.query.all()

    return render_template('user.html', patient=patient, total_appointments=total_appointments,
                         completed_appointments_count=completed_appointments_count,
                         completed_appointments=completed_appointments_list,
                         upcoming_appointments=upcoming_appointments,
                         cancelled_appointments=cancelled_appointments,
                         departments=departments)


# Route: Patient-facing list of available doctors
@main.route('/patient/doctors')
@login_required
@role_required('patient')
def user_doctor():
    """Patient-facing page listing all active doctors and their info."""
    # Query active doctors (doctors whose user.is_active is True)
    doctors = Doctor.query.filter(Doctor.user.has(is_active=True)).all()
    return render_template('user_doctor.html', doctors=doctors)

# Route: Patient edit own profile
# Allows patients to update personal details and linked user email/password.
@main.route('/patient/edit_profile', methods=['GET', 'POST'])
@login_required
@role_required('patient')
def edit_patient_profile():
    patient = Patient.query.filter_by(user_id=session['user_id']).first()
    if not patient:
        flash('Patient profile not found.', 'danger')
        return redirect(url_for('main.login'))

    form = EditPatientProfileForm()
    if form.validate_on_submit():
        # Check if email is already taken by another user
        existing_user = User.query.filter(User.email == form.email.data, User.id != patient.user_id).first()
        if existing_user:
            flash('Email already exists.', 'danger')
            return redirect(url_for('main.edit_patient_profile'))

        # Update patient fields
        patient.name = form.name.data
        patient.contact = form.contact.data
        patient.address = form.address.data
        patient.date_of_birth = form.date_of_birth.data
        patient.gender = form.gender.data

        # Update user fields
        patient.user.email = form.email.data
        # Preserve the patient's username; do not overwrite with email.
        if form.password.data:
            patient.user.set_password(form.password.data)

        db.session.commit()
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('main.patient_dashboard'))

    # Pre-populate form with current data
    form.name.data = patient.name
    form.email.data = patient.user.email
    form.contact.data = patient.contact
    form.address.data = patient.address
    form.date_of_birth.data = patient.date_of_birth
    form.gender.data = patient.gender

    return render_template('edit_user_profile.html', form=form)

# Route: Patient appointments list
# Shows the patient's appointments categorized into upcoming, completed, and cancelled.
@main.route('/appointments')
@login_required
@role_required('patient')
def appointments():
    patient = Patient.query.filter_by(user_id=session['user_id']).first()
    if not patient:
        flash('Patient profile not found.', 'danger')
        return redirect(url_for('main.login'))

    total_appointments = Appointment.query.filter_by(patient_id=patient.id).count()
    completed_appointments_count = Appointment.query.filter_by(patient_id=patient.id, status='Completed').count()
    completed_appointments_list = Appointment.query.filter_by(patient_id=patient.id, status='Completed').order_by(Appointment.date.desc(), Appointment.start_time.desc()).all()
    upcoming_appointments = Appointment.query.filter(
        Appointment.patient_id == patient.id,
        Appointment.status.in_(['Booked']),
        Appointment.date >= db.func.current_date()
    ).order_by(Appointment.date, Appointment.start_time).all()
    cancelled_appointments = Appointment.query.filter_by(patient_id=patient.id, status='Cancelled').order_by(Appointment.date.desc(), Appointment.start_time.desc()).all()

    return render_template('appointments.html', patient=patient, total_appointments=total_appointments,
                         completed_appointments_count=completed_appointments_count,
                         completed_appointments=completed_appointments_list,
                         upcoming_appointments=upcoming_appointments,
                         cancelled_appointments=cancelled_appointments)

# Route: Patient history
# Aggregates completed treatments for the patient grouped by doctor for display.
@main.route('/patient/history')
@login_required
@role_required('patient')
def patient_history():
    patient = Patient.query.filter_by(user_id=session['user_id']).first()
    if not patient:
        flash('Patient profile not found.', 'danger')
        return redirect(url_for('main.login'))

    # Get all treatments for this patient, grouped by doctor
    treatments_by_doctor = {}
    treatments = Treatment.query.join(Appointment).filter(
        Appointment.patient_id == patient.id,
        Appointment.status == 'Completed'
    ).order_by(Appointment.date.desc()).all()

    for treatment in treatments:
        doctor_id = treatment.appointment.doctor_id
        if doctor_id not in treatments_by_doctor:
            treatments_by_doctor[doctor_id] = {
                'doctor': treatment.appointment.doctor,
                'treatments': []
            }
        treatments_by_doctor[doctor_id]['treatments'].append(treatment)

    # Convert to list and sort by most recent treatment date
    doctor_history = []
    for doctor_id, data in treatments_by_doctor.items():
        # Sort treatments by date descending (newest first)
        data['treatments'].sort(key=lambda t: t.appointment.date, reverse=True)
        # Add visit count
        data['visit_count'] = len(data['treatments'])
        doctor_history.append(data)

    # Sort doctors by most recent treatment date
    doctor_history.sort(key=lambda d: d['treatments'][0].appointment.date if d['treatments'] else db.func.current_date(), reverse=True)

    return render_template('user_history.html', doctor_history=doctor_history)

# Route: Department info (patient-facing)
# Lists doctors in the given specialization department who are active.
@main.route('/department/<int:department_id>')
@login_required
@role_required('patient')
def department_info(department_id):
    department = db.get_or_404(Department, department_id)
    doctors = Doctor.query.filter_by(specialization_id=department_id).filter(Doctor.user.has(is_active=True)).all()
    return render_template('department_info.html', department=department, doctors=doctors)

# Route: Availability schedule for a doctor (patient-facing)
# Filters out past dates and, for today's date, removes past time slots so patients cannot book them.
def validated_slots(starts, ends):
    slots = []
    for start, end in sorted(zip(starts, ends)):
        try:
            for value in (start, end):
                if datetime.strptime(value, '%H:%M').strftime('%H:%M') != value:
                    return []
        except ValueError:
            return []
        if start >= end or (slots and slots[-1]['end_time'] > start):
            return []
        slots.append(dict(start_time=start, end_time=end))
    return slots


def schedule(doctor, exclude=None):
    if not doctor.user.is_active:
        return []
    now = datetime.now()
    days = Availability.query.filter_by(doctor_id=doctor.id, is_available=True).filter(
        Availability.date >= now.date()
    ).order_by(Availability.date)
    visits = Appointment.query.filter(
        Appointment.doctor_id == doctor.id, Appointment.date >= now.date(),
        Appointment.status != 'Cancelled', Appointment.id != exclude
    ).all()
    result = []
    for day in days:
        slots = []
        booked = set()
        for slot in day.slots:
            start, end = slot['start_time'], slot['end_time']
            if not validated_slots([start], [end]):
                continue
            if day.date == now.date() and start <= now.strftime('%H:%M'):
                continue
            slots.append(slot)
            if any(v.date == day.date and v.start_time.strftime('%H:%M') < end
                   and v.end_time.strftime('%H:%M') > start for v in visits):
                booked.add(f'{start}-{end}')
        if slots:
            result.append(dict(date=day.date, slots=slots, booked_slots=booked))
    return result


@main.route('/doctor/<int:doctor_id>/availability')
@login_required
@role_required('patient')
def availability_schedule(doctor_id):
    doctor = db.get_or_404(Doctor, doctor_id)
    availabilities = schedule(doctor)
    return render_template('availability_schedule.html', doctor=doctor, availabilities=availabilities)

def slot_taken(doctor_id, day, start, end, exclude=None):
    return Appointment.query.filter(
        Appointment.doctor_id == doctor_id, Appointment.date == day,
        Appointment.status != 'Cancelled', Appointment.id != exclude,
        Appointment.start_time < end, Appointment.end_time > start
    ).first() is not None


def save_slot():
    try:
        db.session.commit()
        return True
    except IntegrityError as error:
        db.session.rollback()
        if 'UNIQUE constraint failed: appointment.doctor_id' not in str(error.orig):
            raise
        flash('This time slot is already booked.', 'danger')
        return False


@main.route('/book_appointment/<int:doctor_id>/<date>/<start_time>/<end_time>', methods=['GET', 'POST'])
@login_required
@role_required('patient')
def book_appointment(doctor_id, date, start_time, end_time):
    doctor = db.get_or_404(Doctor, doctor_id)
    patient = Patient.query.filter_by(user_id=session['user_id']).first()
    if not patient:
        flash('Patient profile not found.', 'danger')
        return redirect(url_for('main.patient_dashboard'))

    try:
        appointment_date = datetime.strptime(date, '%Y-%m-%d').date()
        appointment_start_time = datetime.strptime(start_time, '%H:%M').time()
        appointment_end_time = datetime.strptime(end_time, '%H:%M').time()
    except ValueError:
        flash('Invalid date or time format.', 'danger')
        return redirect(url_for('main.availability_schedule', doctor_id=doctor_id))

    # Check if slot is still available
    availability = Availability.query.filter_by(doctor_id=doctor_id, date=appointment_date).first()
    if not availability or not availability.is_available or not doctor.user.is_active or datetime.combine(appointment_date, appointment_start_time) <= datetime.now():
        flash('This time slot is no longer available.', 'danger')
        return redirect(url_for('main.availability_schedule', doctor_id=doctor_id))

    slot_exists = any(slot['start_time'] == start_time and slot['end_time'] == end_time for slot in availability.slots)
    if not slot_exists:
        flash('This time slot is no longer available.', 'danger')
        return redirect(url_for('main.availability_schedule', doctor_id=doctor_id))

    if slot_taken(doctor_id, appointment_date, appointment_start_time, appointment_end_time):
        flash('This time slot is already booked.', 'danger')
        return redirect(url_for('main.availability_schedule', doctor_id=doctor_id))

    if request.method == 'POST':
        db.session.add(Appointment(
            patient_id=patient.id, doctor_id=doctor_id, date=appointment_date,
            start_time=appointment_start_time, end_time=appointment_end_time, status='Booked'
        ))
        if not save_slot():
            return redirect(url_for('main.availability_schedule', doctor_id=doctor_id))
        flash('Appointment booked successfully!', 'success')
        return redirect(url_for('main.patient_dashboard'))

    return render_template('book_appointment.html', doctor=doctor, date=date, start_time=start_time, end_time=end_time)

# Route: Update an existing appointment (patient)
# Validates ownership and status, checks availability for new slot and updates appointment.
@main.route('/update_appointment/<int:appointment_id>', methods=['GET', 'POST'])
@login_required
@role_required('patient')
def update_appointment(appointment_id):
    appointment = db.get_or_404(Appointment, appointment_id)
    patient = Patient.query.filter_by(user_id=session['user_id']).first()

    # Ensure the patient owns this appointment
    if appointment.patient_id != patient.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('main.appointments'))

    # Only allow updating booked appointments
    if appointment.status != 'Booked':
        flash('Only booked appointments can be updated.', 'danger')
        return redirect(url_for('main.appointments'))

    doctor = appointment.doctor

    if request.method == 'POST':
        new_slot = request.form.get('new_slot')
        if not new_slot:
            flash('Please select a new time slot.', 'danger')
            return redirect(url_for('main.update_appointment', appointment_id=appointment_id))

        try:
            date_str, start_time_str, end_time_str = new_slot.split('|')
            new_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            new_start_time = datetime.strptime(start_time_str, '%H:%M').time()
            new_end_time = datetime.strptime(end_time_str, '%H:%M').time()
        except ValueError:
            flash('Invalid time slot format.', 'danger')
            return redirect(url_for('main.update_appointment', appointment_id=appointment_id))

        # Check if the new slot is still available
        availability = Availability.query.filter_by(doctor_id=doctor.id, date=new_date).first()
        if not availability or not availability.is_available or not doctor.user.is_active or datetime.combine(new_date, new_start_time) <= datetime.now():
            flash('This time slot is no longer available.', 'danger')
            return redirect(url_for('main.update_appointment', appointment_id=appointment_id))

        slot_exists = any(slot['start_time'] == start_time_str and slot['end_time'] == end_time_str for slot in availability.slots)
        if not slot_exists:
            flash('This time slot is no longer available.', 'danger')
            return redirect(url_for('main.update_appointment', appointment_id=appointment_id))

        if slot_taken(doctor.id, new_date, new_start_time, new_end_time, appointment.id):
            flash('This time slot is already booked.', 'danger')
            return redirect(url_for('main.update_appointment', appointment_id=appointment_id))

        # Update the appointment
        appointment.date = new_date
        appointment.start_time = new_start_time
        appointment.end_time = new_end_time
        appointment.updated_at = db.func.current_timestamp()
        if not save_slot():
            return redirect(url_for('main.update_appointment', appointment_id=appointment.id))

        flash('Appointment updated successfully!', 'success')
        return redirect(url_for('main.appointments'))

    availabilities = schedule(doctor, appointment.id)
    return render_template('update_appointment.html', appointment=appointment, availabilities=availabilities)

# Route: Doctor updates patient history for an appointment
# Allows doctors to add or update Treatment records associated with an appointment.
@main.route('/update_patient_history/<int:appointment_id>', methods=['GET', 'POST'])
@login_required
@role_required('doctor')
def update_patient_history(appointment_id):
    appointment = db.get_or_404(Appointment, appointment_id)
    doctor = Doctor.query.filter_by(user_id=session['user_id']).first()

    # Ensure the doctor owns this appointment
    if appointment.doctor_id != doctor.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('main.doctor_dashboard'))

    if appointment.status == 'Cancelled':
        flash('Cancelled visits cannot be edited.', 'danger')
        return redirect(url_for('main.doctor_dashboard'))

    # Get all previous treatments for this patient
    previous_treatments = Treatment.query.join(Appointment).filter(
        Appointment.patient_id == appointment.patient_id,
        Appointment.doctor_id == doctor.id
    ).order_by(Appointment.date.desc()).all()

    if request.method == 'POST':
        visit_type = request.form.get('visit_type')
        test_done = request.form.get('test_done')
        diagnosis = request.form.get('diagnosis')
        prescription = request.form.get('prescription')
        medicine = request.form.get('medicine')

        # Create or update treatment record
        treatment = Treatment.query.filter_by(appointment_id=appointment_id).first()
        if not treatment:
            treatment = Treatment(appointment_id=appointment_id)

        treatment.diagnosis = diagnosis
        treatment.prescription = prescription
        treatment.visit_type = visit_type
        treatment.test_done = test_done
        treatment.medicine = medicine

        db.session.add(treatment)
        db.session.commit()

        flash('Patient history updated successfully!', 'success')
        return redirect(url_for('main.doctor_dashboard'))

    return render_template('update_patient_history.html', appointment=appointment, previous_treatments=previous_treatments)

# Route: Mark appointment complete (doctor)
@main.route('/mark_complete/<int:appointment_id>', methods=['POST'])
@login_required
@role_required('doctor')
def mark_complete(appointment_id):
    appointment = db.get_or_404(Appointment, appointment_id)
    doctor = Doctor.query.filter_by(user_id=session['user_id']).first()

    # Ensure the doctor owns this appointment
    if appointment.doctor_id != doctor.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('main.doctor_dashboard'))

    changed = Appointment.query.filter_by(id=appointment_id, status='Booked').update(
        {Appointment.status: 'Completed'}
    )
    if not changed:
        db.session.rollback()
        flash('Only booked appointments can change status.', 'danger')
        return redirect(url_for('main.doctor_dashboard'))
    db.session.commit()
    flash('Appointment marked as completed!', 'success')
    return redirect(url_for('main.doctor_dashboard'))

# Route: Cancel appointment
# Allows doctor, admin, or patient to cancel an appointment depending on ownership/role.
@main.route('/cancel_appointment/<int:appointment_id>', methods=['POST'])
@login_required
def cancel_appointment(appointment_id):
    appointment = db.get_or_404(Appointment, appointment_id)

    # Allow doctors to cancel their own appointments, admins to cancel any, or patients to cancel their own
    if session.get('role') == 'doctor':
        doctor = Doctor.query.filter_by(user_id=session['user_id']).first()
        if appointment.doctor_id != doctor.id:
            flash('Access denied.', 'danger')
            return redirect(url_for('main.doctor_dashboard'))
        redirect_url = url_for('main.doctor_dashboard')
    elif session.get('role') == 'admin':
        redirect_url = url_for('main.all_appointments')
    elif session.get('role') == 'patient':
        patient = Patient.query.filter_by(user_id=session['user_id']).first()
        if appointment.patient_id != patient.id:
            flash('Access denied.', 'danger')
            return redirect(url_for('main.patient_dashboard'))
        redirect_url = url_for('main.appointments')
    else:
        flash('Access denied.', 'danger')
        return redirect(url_for('main.login'))

    changed = Appointment.query.filter_by(id=appointment_id, status='Booked').update(
        {Appointment.status: 'Cancelled'}
    )
    if not changed:
        db.session.rollback()
        flash('Only booked appointments can change status.', 'danger')
        return redirect(redirect_url)
    db.session.commit()
    flash('Appointment cancelled!', 'warning')
    return redirect(redirect_url)

# Route: Doctor creates availability (self-service)
# Similar to admin create_availability but for the logged-in doctor.
@main.route('/doctor/create_availability', methods=['GET', 'POST'])
@login_required
@role_required('doctor')
def create_availability():
    doctor = Doctor.query.filter_by(user_id=session['user_id']).first()
    if not doctor:
        flash('Doctor profile not found.', 'danger')
        return redirect(url_for('main.login'))

    form = AvailabilityForm()
    if request.method == 'POST':
        date = request.form.get('date')
        start_times = request.form.getlist('start_time[]')
        end_times = request.form.getlist('end_time[]')

        if not date:
            flash('Date is required.', 'danger')
            return redirect(url_for('main.create_availability'))

        if not start_times or not end_times or len(start_times) != len(end_times):
            flash('Please provide valid time slots.', 'danger')
            return redirect(url_for('main.create_availability'))

        # Convert to JSON format
        slots = validated_slots(start_times, end_times)
        if not slots:
            flash('Enter valid, non-overlapping time slots with the end after the start.', 'danger')
            return redirect(url_for('main.create_availability'))

        try:
            availability_date = datetime.strptime(date, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date format.', 'danger')
            return redirect(url_for('main.create_availability'))

        # Check if availability for this date already exists
        existing_availability = Availability.query.filter_by(doctor_id=doctor.id, date=availability_date).first()
        if existing_availability:
            flash('Availability for this date already exists.', 'danger')
            return redirect(url_for('main.create_availability'))

        availability = Availability(
            doctor_id=doctor.id,
            date=availability_date,
            slots=slots
        )
        db.session.add(availability)
        db.session.commit()
        flash('Availability added successfully.', 'success')
        return redirect(url_for('main.create_availability'))

    availabilities = Availability.query.filter_by(doctor_id=doctor.id).order_by(Availability.date).all()
    return render_template('create_availability.html', form=form, availabilities=availabilities)

# Route: Doctor edit own availability
@main.route('/doctor/edit_availability/<int:availability_id>', methods=['GET', 'POST'])
@login_required
@role_required('doctor')
def doctor_edit_availability(availability_id):
    doctor = Doctor.query.filter_by(user_id=session['user_id']).first()
    if not doctor:
        flash('Doctor profile not found.', 'danger')
        return redirect(url_for('main.login'))

    availability = db.get_or_404(Availability, availability_id)
    if availability.doctor_id != doctor.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('main.create_availability'))

    if request.method == 'POST':
        start_times = request.form.getlist('start_time[]')
        end_times = request.form.getlist('end_time[]')

        if not start_times or not end_times or len(start_times) != len(end_times):
            flash('Please provide valid time slots.', 'danger')
            return redirect(request.path)

        # Convert to JSON format
        slots = validated_slots(start_times, end_times)
        if not slots:
            flash('Enter valid, non-overlapping time slots with the end after the start.', 'danger')
            return redirect(request.path)

        availability.slots = slots
        db.session.commit()
        flash('Availability updated successfully.', 'success')
        return redirect(url_for('main.create_availability'))

    return render_template('edit_availability.html', availability=availability)

# Route: Doctor delete own availability
@main.route('/doctor/delete_availability/<int:availability_id>', methods=['POST'])
@login_required
@role_required('doctor')
def doctor_delete_availability(availability_id):
    doctor = Doctor.query.filter_by(user_id=session['user_id']).first()
    if not doctor:
        flash('Doctor profile not found.', 'danger')
        return redirect(url_for('main.login'))

    availability = db.get_or_404(Availability, availability_id)
    if availability.doctor_id != doctor.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('main.create_availability'))

    # Check if there are any booked appointments for this availability
    booked_appointments = Appointment.query.filter_by(
        doctor_id=doctor.id,
        date=availability.date,
        status='Booked'
    ).all()

    if booked_appointments:
        flash('Cannot delete availability with booked appointments.', 'danger')
        return redirect(url_for('main.create_availability'))

    db.session.delete(availability)
    db.session.commit()
    flash('Availability deleted successfully.', 'success')
    return redirect(url_for('main.create_availability'))

# Route: Doctor history
# Aggregates completed treatments grouped by patient for the doctor to review.
@main.route('/doctor/history')
@login_required
@role_required('doctor')
def doctor_history():
    doctor = Doctor.query.filter_by(user_id=session['user_id']).first()
    if not doctor:
        flash('Doctor profile not found.', 'danger')
        return redirect(url_for('main.login'))

    # Get all treatments for this doctor, grouped by patient
    treatments_by_patient = {}
    treatments = Treatment.query.join(Appointment).filter(
        Appointment.doctor_id == doctor.id,
        Appointment.status == 'Completed'
    ).order_by(Appointment.date.desc()).all()

    for treatment in treatments:
        patient_id = treatment.appointment.patient_id
        if patient_id not in treatments_by_patient:
            treatments_by_patient[patient_id] = {
                'patient': treatment.appointment.patient,
                'treatments': []
            }
        treatments_by_patient[patient_id]['treatments'].append(treatment)

    # Convert to list and sort by most recent treatment date
    patient_history = []
    for patient_id, data in treatments_by_patient.items():
        # Sort treatments by date descending (newest first)
        data['treatments'].sort(key=lambda t: t.appointment.date, reverse=True)
        # Add visit count
        data['visit_count'] = len(data['treatments'])
        patient_history.append(data)

    # Sort patients by most recent treatment date
    patient_history.sort(key=lambda p: p['treatments'][0].appointment.date if p['treatments'] else db.func.current_date(), reverse=True)

    return render_template('doctor_history.html', patient_history=patient_history)
