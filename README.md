## Hospital Management System (Flask)

This is a role-based hospital management web application built with Flask, SQLite, Jinja2 templates, HTML, CSS, and Bootstrap. It follows the requirements of your course project: Admin, Doctor, and Patient roles with dashboards, appointments, availability, and treatment history.

### How to run

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Start the app:

```bash
python run.py
```

4. Open `http://127.0.0.1:5000` in the browser.

The database is created automatically on first run. A default admin user is also created:

- Email: `admin@hospital.local`
- Password: `admin123`

You can log in as admin and add doctors. Patients can register from the register page.


