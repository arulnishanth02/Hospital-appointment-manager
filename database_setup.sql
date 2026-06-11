/* Create a new database (optional, but good practice) */
CREATE DATABASE hospital_db;
USE hospital_db;

/* --- Users Table --- */
/* Stores login details for BOTH patients and doctors */
CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    /* This 'role' column is the key to your project */
    role ENUM('patient', 'doctor') NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

/* --- Appointments Table --- */
/* Links patients and doctors together */
CREATE TABLE appointments (
    appointment_id INT AUTO_INCREMENT PRIMARY KEY,
    
    patient_id INT NOT NULL,  /* Foreign key to users table */
    doctor_id INT NOT NULL,   /* Foreign key to users table */
    
    appointment_time DATETIME NOT NULL,
    reason_for_visit TEXT,
    
    /* This status is managed by both patient ('Cancelled') and doctor ('Completed') */
    status ENUM('Pending', 'Completed', 'Cancelled') NOT NULL DEFAULT 'Pending',
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (patient_id) REFERENCES users(user_id),
    FOREIGN KEY (doctor_id) REFERENCES users(user_id),
    
    /* This constraint automatically handles your availability alert! */
    /* A doctor cannot be booked twice at the same time. */
    UNIQUE KEY (doctor_id, appointment_time)
);

/* --- Optional: Add a few dummy doctors to test with --- */
INSERT INTO users (full_name, email, password_hash, role) 
VALUES 
    ('Dr. Alice Smith', 'alice@hospital.com', '$2b$12$YOUR_HASHED_PASSWORD_HERE', 'doctor'),
    ('Dr. Bob Johnson', 'bob@hospital.com', '$2b$12$YOUR_HASHED_PASSWORD_HERE', 'doctor');