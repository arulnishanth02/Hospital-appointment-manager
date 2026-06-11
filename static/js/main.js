// This runs when the page is fully loaded
document.addEventListener('DOMContentLoaded', () => {
    
    // Only run this code if we are on the dashboard page
    const dashboardContainer = document.querySelector('.dashboard-container');
    if (!dashboardContainer) {
        return;
    }

    // Get the HTML elements we need to manipulate
    const dashboardTitle = document.getElementById('dashboard-title');
    const patientView = document.getElementById('patient-view');
    const appointmentsListContainer = document.getElementById('appointments-list-container');
    const bookingForm = document.getElementById('book-appointment-form');
    const doctorSelect = document.getElementById('doctor-select');

    let currentUserRole = null;

    // --- Main Function ---
    // Fetches user info and then renders the correct dashboard
    async function loadDashboard() {
        try {
            // 1. Find out who the user is
            const userRes = await fetch('/api/user-info');
            const user = await userRes.json();
            currentUserRole = user.role;
            dashboardTitle.textContent = `Welcome, ${user.name} (${user.role})`;

            // 2. Fetch their appointments
            const apptRes = await fetch('/api/my-appointments');
            const appointments = await apptRes.json();

            // 3. Render the correct view
            if (user.role === 'patient') {
                renderPatientView(appointments);
                await loadDoctorList(); // Load doctors into the booking form
            } else if (user.role === 'doctor') {
                renderDoctorView(appointments);
            }

        } catch (error) {
            console.error('Error loading dashboard:', error);
            appointmentsListContainer.innerHTML = '<p class="alert alert-danger">Could not load dashboard data.</p>';
        }
    }

    // --- Scenario 1: Doctor ---
    function renderDoctorView(appointments) {
        patientView.style.display = 'none'; // Hide the booking form
        
        if (appointments.length === 0) {
            appointmentsListContainer.innerHTML = '<p>You have no pending appointments.</p>';
            return;
        }

        // Create a table for the appointments
        let tableHtml = `
            <table class="appointments-table">
                <thead>
                    <tr>
                        <th>Patient Name</th>
                        <th>Time</th>
                        <th>Reason</th>
                        <th>Status</th>
                        <th>Action</th>
                    </tr>
                </thead>
                <tbody>
        `;

        appointments.forEach(appt => {
            tableHtml += `
                <tr>
                    <td>${appt.patient_name}</td>
                    <td>${formatDate(appt.appointment_time)}</td>
                    <td>${appt.reason_for_visit || 'N/A'}</td>
                    <td><span class="status status-${appt.status}">${appt.status}</span></td>
                    <td>
                        ${appt.status === 'Pending' ? 
                          `<button class="btn btn-success btn-sm" data-action="complete" data-id="${appt.appointment_id}">Complete</button>` : 
                          '-'}
                    </td>
                </tr>
            `;
        });

        tableHtml += '</tbody></table>';
        appointmentsListContainer.innerHTML = tableHtml;
    }

    // --- Scenario 2: Patient ---
    function renderPatientView(appointments) {
        patientView.style.display = 'block'; // Show the booking form
        
        if (appointments.length === 0) {
            appointmentsListContainer.innerHTML = '<p>You have no appointments. Book one above!</p>';
            return;
        }

        // Create a table for the appointments
        let tableHtml = `
            <table class="appointments-table">
                <thead>
                    <tr>
                        <th>Doctor Name</th>
                        <th>Time</th>
                        <th>Reason</th>
                        <th>Status</th>
                        <th>Action</th>
                    </tr>
                </thead>
                <tbody>
        `;

        appointments.forEach(appt => {
            tableHtml += `
                <tr>
                    <td>${appt.doctor_name}</td>
                    <td>${formatDate(appt.appointment_time)}</td>
                    <td>${appt.reason_for_visit || 'N/A'}</td>
                    <td><span class="status status-${appt.status}">${appt.status}</span></td>
                    <td>
                        ${appt.status === 'Pending' ? 
                          `<button class="btn btn-danger btn-sm" data-action="cancel" data-id="${appt.appointment_id}">Cancel</button>` : 
                          '-'}
                    </td>
                </tr>
            `;
        });

        tableHtml += '</tbody></table>';
        appointmentsListContainer.innerHTML = tableHtml;
    }

    // (Patient) Fetches doctor list and populates the dropdown
    async function loadDoctorList() {
        try {
            const res = await fetch('/api/doctors');
            const doctors = await res.json();
            
            doctorSelect.innerHTML = '<option value="">Select a doctor...</option>'; // Placeholder
            doctors.forEach(doctor => {
                const option = document.createElement('option');
                option.value = doctor.user_id;
                option.textContent = doctor.full_name;
                doctorSelect.appendChild(option);
            });
        } catch (error) {
            console.error('Error loading doctors:', error);
        }
    }

    // --- Event Listeners ---

    // (Patient) Handle the booking form submission
    bookingForm.addEventListener('submit', async (e) => {
        e.preventDefault(); // Stop the form from refreshing the page
        
        const doctor_id = doctorSelect.value;
        const appointment_time = document.getElementById('appointment-time').value;
        const reason = document.getElementById('reason').value;

        try {
            const res = await fetch('/api/book-appointment', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ doctor_id, appointment_time, reason }),
            });

            const result = await res.json();

            if (res.ok) {
                showAlert('Appointment booked successfully!', 'success');
                bookingForm.reset();
                loadDashboard(); // Reload the dashboard to show the new appointment
            } else {
                // This catches the 409 Conflict (double booking)
                showAlert(result.error || 'Failed to book appointment.', 'danger');
            }
        } catch (error) {
            showAlert('An error occurred. Please try again.', 'danger');
        }
    });

    // (Doctor/Patient) Handle "Complete" or "Cancel" clicks
    appointmentsListContainer.addEventListener('click', async (e) => {
        const target = e.target;
        
        if (target.tagName !== 'BUTTON') return;

        const action = target.dataset.action; // 'complete' or 'cancel'
        const id = target.dataset.id;
        
        let newStatus = '';
        if (action === 'complete' && currentUserRole === 'doctor') {
            newStatus = 'Completed';
        } else if (action === 'cancel' && currentUserRole === 'patient') {
            newStatus = 'Cancelled';
        } else {
            return; // Not a valid action
        }

        if (!confirm(`Are you sure you want to mark this appointment as "${newStatus}"?`)) {
            return;
        }

        try {
            const res = await fetch(`/api/update-appointment-status/${id}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ status: newStatus }),
            });

            const result = await res.json();
            
            if (res.ok) {
                showAlert(result.message, 'success');
                loadDashboard(); // Reload the list
            } else {
                showAlert(result.error || 'Failed to update status.', 'danger');
            }
        } catch (error) {
            showAlert('An error occurred.', 'danger');
        }
    });


    // --- Utility Functions ---

    // Shows a temporary alert message
    function showAlert(message, category = 'info') {
        const alertContainer = document.getElementById('alert-container');
        const alert = document.createElement('div');
        alert.className = `alert alert-${category}`;
        alert.textContent = message;
        
        alertContainer.appendChild(alert);
        
        // Remove the alert after 5 seconds
        setTimeout(() => {
            alert.style.opacity = '0';
            setTimeout(() => alert.remove(), 300);
        }, 5000);
    }

    // Formats the ugly 2025-11-10T14:30:00 string
    function formatDate(dateTimeString) {
        const options = { 
            year: 'numeric', month: 'short', day: 'numeric', 
            hour: 'numeric', minute: '2-digit', hour12: true 
        };
        return new Date(dateTimeString).toLocaleString('en-US', options);
    }

    // --- Initial Load ---
    loadDashboard();
});