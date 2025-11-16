from datetime import datetime, date, timedelta, time
from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_user, logout_user, login_required, current_user
from . import db
from .models import User, Patient, Doctor, Department, Appointment, Treatment, DoctorAvailability

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    if current_user.is_authenticated:
        if current_user.role == "admin":
            return redirect(url_for("main.admin_dashboard"))
        if current_user.role == "doctor":
            return redirect(url_for("main.doctor_dashboard"))
        if current_user.role == "patient":
            return redirect(url_for("main.patient_dashboard"))
    return render_template("index.html")


@main_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        full_name = request.form.get("full_name", "")
        phone = request.form.get("phone", "")
        if not email or not password or not full_name:
            flash("All required fields must be filled.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("Email already registered.", "danger")
        else:
            user = User(email=email, role="patient")
            user.set_password(password)
            db.session.add(user)
            db.session.flush()
            patient = Patient(user_id=user.id, full_name=full_name, phone=phone)
            db.session.add(patient)
            db.session.commit()
            flash("Registration successful. Please log in.", "success")
            return redirect(url_for("main.login"))
    return render_template("register.html")

def require_admin_role(user):
    return user.role == "admin"
def require_doctor_role(user):
    return user.role == "doctor"
def require_patient_role(user):
    return user.role == "patient"
def get_current_date():
    return date.today()


@main_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid credentials.", "danger")
        elif not user.is_active_flag:
            flash("Account is inactive.", "danger")
        else:
            login_user(user)
            flash("Logged in successfully.", "success")
            return redirect(url_for("main.index"))
    return render_template("login.html")


@main_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out.", "info")
    return redirect(url_for("main.index"))


@main_bp.route("/admin/dashboard")
@login_required
def admin_dashboard():
    if not require_admin_role(current_user):
        return redirect(url_for("main.index"))
    total_doctors = Doctor.query.count()
    total_patients = Patient.query.count()
    total_appointments = Appointment.query.count()
    upcoming = (
        Appointment.query.filter(Appointment.date >= get_current_date())
        .order_by(Appointment.date, Appointment.time)
        .limit(10)
        .all()
    )
    return render_template(
        "admin_dashboard.html",
        total_doctors=total_doctors,
        total_patients=total_patients,
        total_appointments=total_appointments,
        upcoming=upcoming,
    )


@main_bp.route("/admin/doctors", methods=["GET", "POST"])
@login_required
def admin_doctors():
    if not require_admin_role(current_user):
        return redirect(url_for("main.index"))
    if request.method == "POST":
        full_name = request.form.get("full_name", "")
        email = request.form.get("email", "").strip().lower()
        specialization = request.form.get("specialization", "")
        department_name = request.form.get("department", "")
        password = request.form.get("password", "")
        if not full_name or not email or not specialization or not password:
            flash("All required fields must be filled.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("Email already exists.", "danger")
        else:
            department = None
            if department_name:
                department = Department.query.filter_by(name=department_name).first()
                if not department:
                    department = Department(name=department_name)
                    db.session.add(department)
                    db.session.flush()
            user = User(email=email, role="doctor")
            user.set_password(password)
            db.session.add(user)
            db.session.flush()
            doctor = Doctor(
                user_id=user.id,
                full_name=full_name,
                specialization=specialization,
                department_id=department.id if department else None,
            )
            db.session.add(doctor)
            db.session.commit()
            flash("Doctor added.", "success")
    query = request.args.get("q", "").strip()
    special = request.args.get("specialization", "").strip()
    doctors_query = Doctor.query
    if query:
        doctors_query = doctors_query.filter(Doctor.full_name.ilike(f"%{query}%"))
    if special:
        doctors_query = doctors_query.filter(Doctor.specialization.ilike(f"%{special}%"))
    doctors = doctors_query.order_by(Doctor.full_name).all()
    return render_template("admin_doctors.html", doctors=doctors, search=query, specialization_filter=special)


@main_bp.route("/admin/doctors/<int:doctor_id>/toggle")
@login_required
def admin_toggle_doctor(doctor_id):
    if not require_admin_role(current_user):
        return redirect(url_for("main.index"))
    doctor = Doctor.query.get_or_404(doctor_id)
    doctor.is_active = not doctor.is_active
    if doctor.user:
        doctor.user.is_active_flag = doctor.is_active
    db.session.commit()
    flash("Doctor status updated.", "info")
    return redirect(url_for("main.admin_doctors"))


@main_bp.route("/admin/patients")
@login_required
def admin_patients():
    if not require_admin_role(current_user):
        return redirect(url_for("main.index"))
    query = request.args.get("q", "").strip()
    patients_query = Patient.query.join(User)
    if query:
        like = f"%{query}%"
        patients_query = patients_query.filter(
            db.or_(
                Patient.full_name.ilike(like),
                Patient.phone.ilike(like),
                User.email.ilike(like),
            )
        )
    patients = patients_query.order_by(Patient.full_name).all()
    return render_template("admin_patients.html", patients=patients, search=query)


@main_bp.route("/admin/patients/<int:patient_id>/toggle")
@login_required
def admin_toggle_patient(patient_id):
    if not require_admin_role(current_user):
        return redirect(url_for("main.index"))
    patient = Patient.query.get_or_404(patient_id)
    patient.is_active = not patient.is_active
    if patient.user:
        patient.user.is_active_flag = patient.is_active
    db.session.commit()
    flash("Patient status updated.", "info")
    return redirect(url_for("main.admin_patients"))


@main_bp.route("/admin/appointments")
@login_required
def admin_appointments():
    if not require_admin_role(current_user):
        return redirect(url_for("main.index"))
    appointments = (
        Appointment.query.order_by(Appointment.date.desc(), Appointment.time.desc())
        .limit(50)
        .all()
    )
    return render_template("admin_appointments.html", appointments=appointments)


@main_bp.route("/doctor/dashboard")
@login_required
def doctor_dashboard():
    if current_user.role != "doctor":
        return redirect(url_for("main.index"))
    doctor = current_user.doctor
    today = get_current_date()
    week_end = today + timedelta(days=7)
    upcoming = (
        Appointment.query.filter(
            Appointment.doctor_id == doctor.id,
            Appointment.date >= today,
            Appointment.date <= week_end,
        )
        .order_by(Appointment.date, Appointment.time)
        .all()
    )
    patients = (
        Patient.query.join(Appointment)
        .filter(Appointment.doctor_id == doctor.id)
        .distinct()
        .all()
    )
    return render_template("doctor_dashboard.html", upcoming=upcoming, patients=patients)


@main_bp.route("/doctor/appointments/<int:appointment_id>/status", methods=["POST"])
@login_required
def doctor_update_appointment_status(appointment_id):
    if current_user.role != "doctor":
        return redirect(url_for("main.index"))
    appointment = Appointment.query.get_or_404(appointment_id)
    if appointment.doctor.user_id != current_user.id:
        return redirect(url_for("index"))
    status = request.form.get("status")
    if status in {"Booked", "Completed", "Cancelled"}:
        appointment.status = status
        db.session.commit()
    return redirect(url_for("main.doctor_dashboard"))


@main_bp.route("/doctor/appointments/<int:appointment_id>/treatment", methods=["GET", "POST"])
@login_required
def doctor_treatment(appointment_id):
    if current_user.role != "doctor":
        return redirect(url_for("main.index"))
    appointment = Appointment.query.get_or_404(appointment_id)
    if appointment.doctor.user_id != current_user.id:
        return redirect(url_for("index"))
    if request.method == "POST":
        diagnosis = request.form.get("diagnosis", "")
        prescription = request.form.get("prescription", "")
        notes = request.form.get("notes", "")
        if appointment.treatment:
            appointment.treatment.diagnosis = diagnosis
            appointment.treatment.prescription = prescription
            appointment.treatment.notes = notes
        else:
            treatment = Treatment(
                appointment_id=appointment.id,
                diagnosis=diagnosis,
                prescription=prescription,
                notes=notes,
            )
            db.session.add(treatment)
        appointment.status = "Completed"
        db.session.commit()
        flash("Treatment saved.", "success")
        return redirect(url_for("main.doctor_dashboard"))
    return render_template("doctor_treatment.html", appointment=appointment)


@main_bp.route("/doctor/availability", methods=["GET", "POST"])
@login_required
def doctor_availability():
    if not require_doctor_role(current_user):
        return redirect(url_for("main.index"))
    doctor = current_user.doctor
    if request.method == "POST":
        day_str = request.form.get("day")
        start_str = request.form.get("start_time")
        end_str = request.form.get("end_time")
        try:
            day = datetime.strptime(day_str, "%Y-%m-%d").date()
            start_time = datetime.strptime(start_str, "%H:%M").time()
            end_time = datetime.strptime(end_str, "%H:%M").time()
        except (ValueError, TypeError):
            flash("Invalid date or time.", "danger")
        else:
            if end_time <= start_time:
                flash("End time must be after start time.", "danger")
            else:
                availability = DoctorAvailability(
                    doctor_id=doctor.id,
                    day=day,
                    start_time=start_time,
                    end_time=end_time,
                )
                db.session.add(availability)
                db.session.commit()
                flash("Availability added.", "success")
    today = get_current_date()
    week_end = today + timedelta(days=7)
    slots = (
        DoctorAvailability.query.filter(
            DoctorAvailability.doctor_id == doctor.id,
            DoctorAvailability.day >= today,
            DoctorAvailability.day <= week_end,
        )
        .order_by(DoctorAvailability.day, DoctorAvailability.start_time)
        .all()
    )
    return render_template("doctor_availability.html", slots=slots)


@main_bp.route("/patient/dashboard")
@login_required
def patient_dashboard():
    if not require_patient_role(current_user):
        return redirect(url_for("main.index"))
    patient = current_user.patient
    departments = Department.query.order_by(Department.name).all()
    today = get_current_date()
    upcoming = (
        Appointment.query.filter(
            Appointment.patient_id == patient.id,
            Appointment.date >= today,
        )
        .order_by(Appointment.date, Appointment.time)
        .all()
    )
    past = (
        Appointment.query.filter(
            Appointment.patient_id == patient.id,
            Appointment.date < today,
        )
        .order_by(Appointment.date.desc(), Appointment.time.desc())
        .all()
    )
    return render_template(
        "patient_dashboard.html",
        departments=departments,
        upcoming=upcoming,
        past=past,
    )


@main_bp.route("/patient/profile", methods=["GET", "POST"])
@login_required
def patient_profile():
    if not require_patient_role(current_user):
        return redirect(url_for("main.index"))
    patient = current_user.patient
    if request.method == "POST":
        full_name = request.form.get("full_name", "")
        phone = request.form.get("phone", "")
        address = request.form.get("address", "")
        if full_name:
            patient.full_name = full_name
        patient.phone = phone
        patient.address = address
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("main.patient_profile"))
    return render_template("patient_profile.html", patient=patient)


@main_bp.route("/patient/doctors")
@login_required
def patient_doctors():
    if not require_patient_role(current_user):
        return redirect(url_for("main.index"))
    specialization = request.args.get("specialization", "").strip()
    name_query = request.args.get("q", "").strip()
    doctors_query = Doctor.query.join(User).filter(Doctor.is_active.is_(True), User.is_active_flag.is_(True))
    if specialization:
        doctors_query = doctors_query.filter(Doctor.specialization.ilike(f"%{specialization}%"))
    if name_query:
        doctors_query = doctors_query.filter(Doctor.full_name.ilike(f"%{name_query}%"))
    doctors = doctors_query.order_by(Doctor.full_name).all()
    return render_template("patient_doctors.html", doctors=doctors, specialization=specialization, search=name_query)


def appointment_conflict_exists(doctor_id, day, slot_time):
    conflict = Appointment.query.filter_by(
        doctor_id=doctor_id,
        date=day,
        time=slot_time,
    ).filter(Appointment.status != "Cancelled").first()
    return conflict is not None


@main_bp.route("/patient/book/<int:doctor_id>", methods=["GET", "POST"])
@login_required
def patient_book(doctor_id):
    if not require_patient_role(current_user):
        return redirect(url_for("main.index"))
    patient = current_user.patient
    doctor = Doctor.query.get_or_404(doctor_id)
    today = get_current_date()
    week_end = today + timedelta(days=7)
    availabilities = (
        DoctorAvailability.query.filter(
            DoctorAvailability.doctor_id == doctor.id,
            DoctorAvailability.day >= today,
            DoctorAvailability.day <= week_end,
        )
        .order_by(DoctorAvailability.day, DoctorAvailability.start_time)
        .all()
    )
    if request.method == "POST":
        day_str = request.form.get("day")
        time_str = request.form.get("time")
        try:
            day = datetime.strptime(day_str, "%Y-%m-%d").date()
            slot_time = datetime.strptime(time_str, "%H:%M").time()
        except (ValueError, TypeError):
            flash("Invalid date or time.", "danger")
        else:
            if appointment_conflict_exists(doctor.id, day, slot_time):
                flash("This slot is already booked.", "danger")
            else:
                appointment = Appointment(
                    patient_id=patient.id,
                    doctor_id=doctor.id,
                    date=day,
                    time=slot_time,
                    status="Booked",
                )
                db.session.add(appointment)
                db.session.commit()
                flash("Appointment booked.", "success")
                return redirect(url_for("main.patient_dashboard"))
    return render_template("patient_book.html", doctor=doctor, availabilities=availabilities)


@main_bp.route("/patient/appointments/<int:appointment_id>/cancel")
@login_required
def patient_cancel_appointment(appointment_id):
    if not require_patient_role(current_user):
        return redirect(url_for("main.index"))
    appointment = Appointment.query.get_or_404(appointment_id)
    if appointment.patient.user_id != current_user.id:
        return redirect(url_for("index"))
    if appointment.status == "Booked":
        appointment.status = "Cancelled"
        db.session.commit()
        flash("Appointment cancelled.", "info")
    return redirect(url_for("main.patient_dashboard"))


