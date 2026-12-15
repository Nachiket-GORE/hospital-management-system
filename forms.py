from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, SelectField, TextAreaField, DateField, TimeField, IntegerField
from wtforms.validators import DataRequired, Email, Length, EqualTo
from models import Department

# Forms used by the application. Keep form definitions concise with validators.

class LoginForm(FlaskForm):
    # Login form expects an email and password (we authenticate by email only).
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class RegisterForm(FlaskForm):
    # Registration form: username (display name), email and password fields.
    username = StringField('Username', validators=[DataRequired(), Length(min=4, max=150)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Register')

class DepartmentForm(FlaskForm):
    name = StringField('Department Name', validators=[DataRequired()])
    description = TextAreaField('Description')
    submit = SubmitField('Add Department')

class DoctorForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired()])
    specialization_id = SelectField('Specialization/Department', coerce=int, validators=[DataRequired()])
    experience_years = IntegerField('Experience (Years)', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    contact = StringField('Contact')
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    submit = SubmitField('Add Doctor')

    def __init__(self, *args, **kwargs):
        super(DoctorForm, self).__init__(*args, **kwargs)
        self.specialization_id.choices = [(d.id, d.name) for d in Department.query.all()]

class EditDoctorProfileForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    specialization_id = SelectField('Specialization/Department', coerce=int, validators=[DataRequired()])
    experience_years = IntegerField('Experience (Years)', validators=[DataRequired()])
    contact = StringField('Contact')
    password = PasswordField('New Password (leave blank to keep current)')
    submit = SubmitField('Update Profile')

    def __init__(self, *args, **kwargs):
        super(EditDoctorProfileForm, self).__init__(*args, **kwargs)
        self.specialization_id.choices = [(d.id, d.name) for d in Department.query.all()]

class EditPatientProfileForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    contact = StringField('Contact')
    address = TextAreaField('Address')
    date_of_birth = DateField('Date of Birth')
    gender = SelectField('Gender', choices=[('', 'Select Gender'), ('Male', 'Male'), ('Female', 'Female'), ('Other', 'Other')])
    password = PasswordField('New Password (leave blank to keep current)')
    submit = SubmitField('Update Profile')

class AvailabilityForm(FlaskForm):
    date = DateField('Date', validators=[DataRequired()])
    submit = SubmitField('Add Availability')

class AdminEditDoctorForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    specialization_id = SelectField('Specialization/Department', coerce=int, validators=[DataRequired()])
    experience_years = IntegerField('Experience (Years)', validators=[DataRequired()])
    contact = StringField('Contact')
    submit = SubmitField('Update Doctor')

    def __init__(self, *args, **kwargs):
        super(AdminEditDoctorForm, self).__init__(*args, **kwargs)
        self.specialization_id.choices = [(d.id, d.name) for d in Department.query.all()]
