import os
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_mysqldb import MySQL
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from dotenv import load_dotenv
import os
# --- Configuration ---

app = Flask(__name__)

# Secret key is needed for sessions


load_dotenv()

app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
app.config['MYSQL_HOST'] = os.getenv('MYSQL_HOST')
app.config['MYSQL_USER'] = os.getenv('MYSQL_USER')
app.config['MYSQL_PASSWORD'] = os.getenv('MYSQL_PASSWORD')
app.config['MYSQL_DB'] = os.getenv('MYSQL_DB')
# Initialize extensions
mysql = MySQL(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login' # The page to redirect to if not logged in
login_manager.login_message_category = 'info'

# --- User Model (for Flask-Login) ---

class User(UserMixin):
    def __init__(self, user_id, email, full_name, role):
        self.id = user_id
        self.email = email
        self.full_name = full_name
        self.role = role

@login_manager.user_loader
def load_user(user_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT user_id, email, full_name, role FROM users WHERE user_id = %s", (user_id,))
    user_data = cur.fetchone()
    cur.close()
    if user_data:
        return User(user_data['user_id'], user_data['email'], user_data['full_name'], user_data['role'])
    return None

# --- Page Routes (Serving HTML) ---

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        cur = mysql.connection.cursor()
        cur.execute("SELECT user_id, email, password_hash, full_name, role FROM users WHERE email = %s", (email,))
        user_data = cur.fetchone()
        cur.close()
        
        if user_data and bcrypt.check_password_hash(user_data['password_hash'], password):
            user = User(user_data['user_id'], user_data['email'], user_data['full_name'], user_data['role'])
            login_user(user)
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Login failed. Check email and password.', 'danger')
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        full_name = request.form['full_name']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role'] # 'patient' or 'doctor'
        
        # Hash the password
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        
        try:
            cur = mysql.connection.cursor()
            cur.execute("INSERT INTO users (full_name, email, password_hash, role) VALUES (%s, %s, %s, %s)",
                        (full_name, email, hashed_password, role))
            mysql.connection.commit()
            cur.close()
            flash('Account created successfully! Please log in.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            flash(f'An error occurred: {e}', 'danger') # Handles duplicate email
            return redirect(url_for('register'))

    return render_template('register.html')

@app.route('/dashboard')
@login_required
def dashboard():
    # The dashboard.html file will be served. 
    # JavaScript will then fetch the specific data it needs.
    return render_template('dashboard.html', user_name=current_user.full_name)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

# --- API Routes (For JavaScript to Fetch Data) ---

@app.route('/api/user-info')
@login_required
def api_user_info():
    """Returns the current user's role and name."""
    return jsonify({
        'role': current_user.role,
        'name': current_user.full_name
    })

@app.route('/api/doctors')
@login_required
def api_get_doctors():
    """Returns a list of all doctors for the booking form."""
    cur = mysql.connection.cursor()
    cur.execute("SELECT user_id, full_name FROM users WHERE role = 'doctor'")
    doctors = cur.fetchall()
    cur.close()
    return jsonify(doctors)

@app.route('/api/my-appointments')
@login_required
def api_my_appointments():
    """
    Fetches appointments.
    - If user is a 'patient', fetch their appointments.
    - If user is a 'doctor', fetch appointments for them.
    """
    cur = mysql.connection.cursor()
    if current_user.role == 'patient':
        # Patient: Get their appointments, join with doctor's name
        query = """
            SELECT a.appointment_id, a.appointment_time, a.reason_for_visit, a.status, u.full_name AS doctor_name
            FROM appointments a
            JOIN users u ON a.doctor_id = u.user_id
            WHERE a.patient_id = %s
            ORDER BY a.appointment_time DESC
        """
        cur.execute(query, (current_user.id,))
        
    elif current_user.role == 'doctor':
        # Doctor: Get their appointments, join with patient's name
        query = """
            SELECT a.appointment_id, a.appointment_time, a.reason_for_visit, a.status, u.full_name AS patient_name
            FROM appointments a
            JOIN users u ON a.patient_id = u.user_id
            WHERE a.doctor_id = %s
            ORDER BY a.appointment_time ASC
        """
        cur.execute(query, (current_user.id,))
    
    appointments = cur.fetchall()
    cur.close()
    return jsonify(appointments)


@app.route('/api/book-appointment', methods=['POST'])
@login_required
def api_book_appointment():
    """(Patient) Books a new appointment."""
    if current_user.role != 'patient':
        return jsonify({'error': 'Only patients can book appointments.'}), 403

    data = request.get_json()
    doctor_id = data.get('doctor_id')
    appointment_time = data.get('appointment_time')
    reason = data.get('reason')
    
    if not all([doctor_id, appointment_time, reason]):
        return jsonify({'error': 'Missing data.'}), 400

    try:
        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO appointments (patient_id, doctor_id, appointment_time, reason_for_visit, status) VALUES (%s, %s, %s, %s, 'Pending')",
            (current_user.id, doctor_id, appointment_time, reason)
        )
        mysql.connection.commit()
        cur.close()
        return jsonify({'message': 'Appointment booked successfully!'}), 201
    
    except mysql.connection.IntegrityError as e:
        # This catches the UNIQUE constraint (doctor_id, appointment_time)
        # This is your "doctor is not available" alert!
        return jsonify({'error': 'That time slot is unavailable. Please choose another time.'}), 409
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/update-appointment-status/<int:appointment_id>', methods=['POST'])
@login_required
def api_update_appointment_status(appointment_id):
    """
    (Doctor) Updates status to 'Completed'.
    (Patient) Updates status to 'Cancelled'.
    """
    data = request.get_json()
    new_status = data.get('status') # Should be 'Completed' or 'Cancelled'

    cur = mysql.connection.cursor()
    
    # Security check: Ensure the user is allowed to modify this appointment
    cur.execute("SELECT patient_id, doctor_id FROM appointments WHERE appointment_id = %s", (appointment_id,))
    appt = cur.fetchone()
    if not appt:
        return jsonify({'error': 'Appointment not found.'}), 404

    if current_user.role == 'doctor' and new_status == 'Completed' and appt['doctor_id'] == current_user.id:
        # Doctor completes their own appointment
        cur.execute("UPDATE appointments SET status = 'Completed' WHERE appointment_id = %s", (appointment_id,))
    elif current_user.role == 'patient' and new_status == 'Cancelled' and appt['patient_id'] == current_user.id:
        # Patient cancels their own appointment
        cur.execute("UPDATE appointments SET status = 'Cancelled' WHERE appointment_id = %s", (appointment_id,))
    else:
        return jsonify({'error': 'Unauthorized action.'}), 403

    mysql.connection.commit()
    cur.close()
    return jsonify({'message': f'Appointment status updated to {new_status}.'}), 200


# --- Run the App ---
if __name__ == '__main__':
    app.run(debug=True) # Set debug=False in production