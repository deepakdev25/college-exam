/**
 * College Exam Portal - Main JavaScript
 * Handles: sidebar toggle, live clock, toast auto-dismiss, form helpers
 */

function toggleSidebar() {
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('overlay');
    if (!sidebar) return;

    if (window.innerWidth <= 900) {
        sidebar.classList.toggle('open');
        if (overlay) overlay.classList.toggle('active');
    } else {
        document.body.classList.toggle('sidebar-collapsed');
    }
}

document.addEventListener('DOMContentLoaded', function () {

    // Live clock in topbar
    const clockEl = document.getElementById('topbarClock');
    if (clockEl) {
        const updateClock = () => {
            const now = new Date();
            clockEl.textContent = now.toLocaleTimeString([], {
                hour: '2-digit',
                minute: '2-digit'
            });
        };
        updateClock();
        setInterval(updateClock, 30000);
    }

    // Auto-remove toast / alert messages after 5 seconds
    const alerts = document.querySelectorAll('.toast, .alert');
    alerts.forEach(function (el) {
        setTimeout(function () {
            el.style.opacity = '0';
            el.style.transition = 'opacity 0.4s ease, transform 0.4s ease';
            el.style.transform = 'translateY(-8px)';
            setTimeout(function () { el.remove(); }, 400);
        }, 5000);
    });

    // Student ID: Auto-uppercase
    const studentIdInput = document.getElementById('student_id');
    if (studentIdInput) {
        studentIdInput.addEventListener('input', function () {
            const start = this.selectionStart;
            const end   = this.selectionEnd;
            this.value  = this.value.toUpperCase();
            this.setSelectionRange(start, end);
        });
    }

    // Password strength hint
    const passwordInput = document.getElementById('password');
    if (passwordInput) {
        passwordInput.addEventListener('input', function () {
            const val = this.value;
            let hint = this.parentElement.nextElementSibling;
            if (!hint || !hint.classList.contains('form-hint')) return;

            if (val.length === 0) {
                hint.textContent = '';
            } else if (val.length < 6) {
                hint.textContent = 'Too short (minimum 6 characters)';
                hint.style.color = '#dc2626';
            } else if (val.length >= 8 && /[A-Z]/.test(val) && /[0-9]/.test(val)) {
                hint.textContent = 'Strong password';
                hint.style.color = '#16a34a';
            } else {
                hint.textContent = 'Acceptable password';
                hint.style.color = '#d97706';
            }
        });
    }
});
