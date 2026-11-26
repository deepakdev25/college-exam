"""
College Examination Portal - Main Application
==============================================
A secure web-based examination system for colleges.
Beginner-friendly Flask application with SQLite database.
"""

from datetime import datetime, timedelta
from functools import wraps
import os
import secrets

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

# =============================================
# APP CONFIGURATION
# =============================================
app = Flask(__name__)


def _get_or_create_secret_key():
    """Use SECRET_KEY from env, or persist one in instance/.secret_key for local dev."""
    env_secret = os.environ.get("SECRET_KEY")
    if env_secret:
        return env_secret

    os.makedirs(app.instance_path, exist_ok=True)
    secret_file = os.path.join(app.instance_path, ".secret_key")
    if os.path.exists(secret_file):
        with open(secret_file, "r", encoding="utf-8") as f:
            key = f.read().strip()
            if key:
                return key

    key = secrets.token_hex(32)
    with open(secret_file, "w", encoding="utf-8") as f:
        f.write(key)
    return key


app.config["SECRET_KEY"] = _get_or_create_secret_key()

# Database location
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "sqlite:///exam_portal.db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Session security settings
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=30)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = (
    os.environ.get("FLASK_ENV") == "production"
    or os.environ.get("SESSION_COOKIE_SECURE") == "1"
)

# Initialize extensions
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access this page."
login_manager.login_message_category = "warning"


def current_time():
    """Return current local naive datetime to match HTML datetime-local inputs."""
    return datetime.now()


# =============================================
# DATABASE MODELS
# =============================================


class User(UserMixin, db.Model):
    """Stores both students and admin/teacher accounts."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), unique=True, nullable=False)  # e.g. STU001
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="student")  # 'student' or 'admin'
    is_active_acc = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=current_time, nullable=False)

    # Relationships
    attempts = db.relationship(
        "TestAttempt",
        backref="student",
        lazy=True,
        foreign_keys="TestAttempt.student_id",
        cascade="all, delete-orphan",
    )

    @property
    def is_active(self):
        """Ensure Flask-Login respects account deactivation immediately."""
        return bool(self.is_active_acc)

    def set_password(self, password):
        """Hash and store the password securely using PBKDF2."""
        self.password_hash = generate_password_hash(
            password, method="pbkdf2:sha256", salt_length=16
        )

    def check_password(self, password):
        """Check if provided password matches the stored hash."""
        return check_password_hash(self.password_hash, password)

    def is_admin(self):
        return self.role == "admin"

    def __repr__(self):
        return f"<User {self.student_id} - {self.name}>"


class Test(db.Model):
    """Stores exam/test information created by admin."""

    __tablename__ = "tests"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    subject = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    duration_min = db.Column(db.Integer, nullable=False)
    total_marks = db.Column(db.Integer, default=0, nullable=False)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=current_time, nullable=False)
    is_published = db.Column(db.Boolean, default=False, nullable=False)

    # Relationships
    questions = db.relationship(
        "Question", backref="test", lazy=True, cascade="all, delete-orphan"
    )
    attempts = db.relationship(
        "TestAttempt", backref="test", lazy=True, cascade="all, delete-orphan"
    )
    creator = db.relationship("User", foreign_keys=[created_by])

    def is_active(self):
        """Check if test is currently available to attempt."""
        now = current_time()
        return self.is_published and self.start_time <= now <= self.end_time

    def status(self):
        now = current_time()
        if not self.is_published:
            return "Draft"
        if now < self.start_time:
            return "Upcoming"
        if self.start_time <= now <= self.end_time:
            return "Active"
        return "Ended"

    def __repr__(self):
        return f"<Test {self.title}>"


class Question(db.Model):
    """Stores MCQ questions for each test."""

    __tablename__ = "questions"

    id = db.Column(db.Integer, primary_key=True)
    test_id = db.Column(db.Integer, db.ForeignKey("tests.id"), nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(300), nullable=False)
    option_b = db.Column(db.String(300), nullable=False)
    option_c = db.Column(db.String(300), nullable=False)
    option_d = db.Column(db.String(300), nullable=False)
    correct_option = db.Column(db.String(1), nullable=False)  # 'A', 'B', 'C', or 'D'
    marks = db.Column(db.Integer, default=1, nullable=False)
    order_num = db.Column(db.Integer, default=0, nullable=False)

    def __repr__(self):
        return f"<Question {self.id} for Test {self.test_id}>"


class TestAttempt(db.Model):
    """Records each time a student attempts a test and stores answers/score."""

    __tablename__ = "test_attempts"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    test_id = db.Column(db.Integer, db.ForeignKey("tests.id"), nullable=False)
    score = db.Column(db.Integer, default=0, nullable=False)
    total_marks = db.Column(db.Integer, default=0, nullable=False)
    started_at = db.Column(db.DateTime, default=current_time, nullable=False)
    submitted_at = db.Column(db.DateTime)
    is_submitted = db.Column(db.Boolean, default=False, nullable=False)

    # Relationships
    answers = db.relationship(
        "StudentAnswer", backref="attempt", lazy=True, cascade="all, delete-orphan"
    )

    def percentage(self):
        if self.total_marks == 0:
            return 0
        return round((self.score / self.total_marks) * 100, 1)

    def grade(self):
        pct = self.percentage()
        if pct >= 90:
            return "A+"
        if pct >= 80:
            return "A"
        if pct >= 70:
            return "B"
        if pct >= 60:
            return "C"
        if pct >= 40:
            return "D"
        return "F"

    def __repr__(self):
        return f"<Attempt by Student {self.student_id} on Test {self.test_id}>"


class StudentAnswer(db.Model):
    """Stores individual answers for each question in an attempt."""

    __tablename__ = "student_answers"

    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("test_attempts.id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False)
    chosen_option = db.Column(db.String(1))  # 'A', 'B', 'C', 'D', or None if skipped
    is_correct = db.Column(db.Boolean, default=False, nullable=False)

    question = db.relationship("Question")

    def __repr__(self):
        return f"<Answer {self.chosen_option} for Q{self.question_id}>"


# =============================================
# HELPER: User Loader & Decorators
# =============================================


@login_manager.user_loader
def load_user(user_id):
    """Flask-Login uses this to reload the user from the database."""
    try:
        return db.session.get(User, int(user_id))
    except (ValueError, TypeError):
        return None


def admin_required(f):
    """Decorator: Only allow admin users to access a route."""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin():
            abort(403)
        return f(*args, **kwargs)

    return decorated_function


def student_required(f):
    """Decorator: Only allow student users to access a route."""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.is_admin():
            abort(403)
        return f(*args, **kwargs)

    return decorated_function


@app.before_request
def check_session_timeout():
    """Auto logout user if they have been inactive for 30 minutes."""
    if current_user.is_authenticated:
        last_activity = session.get("last_activity")
        if last_activity:
            try:
                last_time = datetime.fromisoformat(last_activity)
                if current_time() - last_time > timedelta(minutes=30):
                    logout_user()
                    session.clear()
                    flash("You were logged out due to inactivity.", "warning")
                    return redirect(url_for("login"))
            except ValueError:
                pass
        session["last_activity"] = current_time().isoformat()
        session.permanent = True


# =============================================
# ROUTES: Authentication
# =============================================


@app.route("/")
def index():
    """Home/Landing page."""
    if current_user.is_authenticated:
        if current_user.is_admin():
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("student_dashboard"))
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Login page for both students and admins."""
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        student_id = request.form.get("student_id", "").strip().upper()
        password = request.form.get("password", "")

        if not student_id or not password:
            flash("Please enter both Student ID and Password.", "danger")
            return render_template("login.html")

        user = User.query.filter_by(student_id=student_id).first()

        if user and user.check_password(password) and user.is_active_acc:
            login_user(user)
            session["last_activity"] = current_time().isoformat()
            flash(f"Welcome back, {user.name}!", "success")

            next_page = request.args.get("next")
            if next_page and next_page.startswith("/") and not next_page.startswith("//"):
                return redirect(next_page)
            if user.is_admin():
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("student_dashboard"))

        flash("Invalid Student ID or Password, or account is inactive.", "danger")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    """Log the user out and clear their session."""
    logout_user()
    session.clear()
    flash("You have been logged out successfully.", "info")
    return redirect(url_for("login"))


# =============================================
# ROUTES: Student Dashboard & Results
# =============================================


@app.route("/student/dashboard")
@login_required
@student_required
def student_dashboard():
    """Student home page - shows available tests and recent results."""
    now = current_time()

    all_tests = (
        Test.query.filter_by(is_published=True).order_by(Test.start_time.desc()).all()
    )

    submitted_attempts = (
        TestAttempt.query.filter_by(student_id=current_user.id, is_submitted=True)
        .order_by(TestAttempt.submitted_at.desc())
        .all()
    )

    my_attempts = submitted_attempts[:5]
    attempted_test_ids = {a.test_id for a in submitted_attempts}

    return render_template(
        "student/dashboard.html",
        tests=all_tests,
        attempts=my_attempts,
        attempted_ids=attempted_test_ids,
        now=now,
    )


@app.route("/student/results")
@login_required
@student_required
def student_results():
    """Shows all test results for the logged-in student."""
    attempts = (
        TestAttempt.query.filter_by(student_id=current_user.id, is_submitted=True)
        .order_by(TestAttempt.submitted_at.desc())
        .all()
    )
    return render_template("student/results.html", attempts=attempts)


@app.route("/student/result/<int:attempt_id>")
@login_required
@student_required
def view_result(attempt_id):
    """Shows detailed result for a specific test attempt."""
    attempt = TestAttempt.query.get_or_404(attempt_id)

    if attempt.student_id != current_user.id:
        abort(403)

    answers = StudentAnswer.query.filter_by(attempt_id=attempt.id).all()
    return render_template(
        "student/result_detail.html", attempt=attempt, answers=answers
    )


# =============================================
# ROUTES: Exam Taking
# =============================================


@app.route("/exam/<int:test_id>/start")
@login_required
@student_required
def start_exam(test_id):
    """Start an exam after verifying availability and existing attempts."""
    test = Test.query.get_or_404(test_id)

    if not test.is_active():
        flash("This test is not currently available.", "warning")
        return redirect(url_for("student_dashboard"))

    existing = TestAttempt.query.filter_by(
        student_id=current_user.id, test_id=test_id, is_submitted=True
    ).first()
    if existing:
        flash("You have already submitted this test.", "info")
        return redirect(url_for("view_result", attempt_id=existing.id))

    in_progress = TestAttempt.query.filter_by(
        student_id=current_user.id, test_id=test_id, is_submitted=False
    ).first()

    if not in_progress:
        attempt = TestAttempt(
            student_id=current_user.id,
            test_id=test_id,
            total_marks=test.total_marks,
            started_at=current_time(),
        )
        db.session.add(attempt)
        db.session.commit()
        attempt_id = attempt.id
    else:
        attempt_id = in_progress.id

    return redirect(url_for("take_exam", test_id=test_id, attempt_id=attempt_id))


@app.route("/exam/<int:test_id>/take/<int:attempt_id>")
@login_required
@student_required
def take_exam(test_id, attempt_id):
    """The actual exam page with timer and MCQ questions."""
    test = Test.query.get_or_404(test_id)
    attempt = TestAttempt.query.get_or_404(attempt_id)

    if attempt.student_id != current_user.id or attempt.test_id != test.id:
        abort(403)

    if attempt.is_submitted:
        return redirect(url_for("view_result", attempt_id=attempt.id))

    if not test.is_active():
        flash("The test window has ended. Auto-submitting your answers.", "warning")
        return redirect(
            url_for("submit_exam", test_id=test_id, attempt_id=attempt_id)
        )

    elapsed = (current_time() - attempt.started_at).total_seconds()
    remaining = max(0, test.duration_min * 60 - elapsed)

    if remaining <= 0:
        flash("Your exam time has expired. Auto-submitting your answers.", "warning")
        return redirect(
            url_for("submit_exam", test_id=test_id, attempt_id=attempt_id)
        )

    questions = (
        Question.query.filter_by(test_id=test_id).order_by(Question.order_num).all()
    )

    return render_template(
        "student/take_exam.html",
        test=test,
        attempt=attempt,
        questions=questions,
        remaining_seconds=int(remaining),
    )


@app.route("/exam/<int:test_id>/submit/<int:attempt_id>", methods=["GET", "POST"])
@login_required
@student_required
def submit_exam(test_id, attempt_id):
    """Save answers, calculate score, and mark attempt as submitted."""
    attempt = TestAttempt.query.get_or_404(attempt_id)

    if attempt.student_id != current_user.id or attempt.test_id != test_id:
        abort(403)

    if attempt.is_submitted:
        return redirect(url_for("view_result", attempt_id=attempt.id))

    questions = Question.query.filter_by(test_id=test_id).all()

    score = 0
    total = 0

    StudentAnswer.query.filter_by(attempt_id=attempt.id).delete()

    for question in questions:
        chosen = request.form.get(f"question_{question.id}", "").strip().upper()
        total += question.marks

        is_correct = False
        if chosen in ["A", "B", "C", "D"]:
            is_correct = chosen == question.correct_option.upper()
            if is_correct:
                score += question.marks

        answer = StudentAnswer(
            attempt_id=attempt.id,
            question_id=question.id,
            chosen_option=chosen if chosen in ["A", "B", "C", "D"] else None,
            is_correct=is_correct,
        )
        db.session.add(answer)

    attempt.score = score
    attempt.total_marks = total
    attempt.submitted_at = current_time()
    attempt.is_submitted = True

    db.session.commit()

    flash(f"Test submitted successfully! You scored {score}/{total}.", "success")
    return redirect(url_for("view_result", attempt_id=attempt.id))


# =============================================
# ROUTES: Admin Dashboard & Student Management
# =============================================


@app.route("/admin/dashboard")
@login_required
@admin_required
def admin_dashboard():
    """Admin home page with overview statistics."""
    total_students = User.query.filter_by(role="student").count()
    total_tests = Test.query.count()
    total_attempts = TestAttempt.query.filter_by(is_submitted=True).count()
    recent_tests = Test.query.order_by(Test.created_at.desc()).limit(5).all()
    recent_attempts = (
        TestAttempt.query.filter_by(is_submitted=True)
        .order_by(TestAttempt.submitted_at.desc())
        .limit(5)
        .all()
    )

    return render_template(
        "admin/dashboard.html",
        total_students=total_students,
        total_tests=total_tests,
        total_attempts=total_attempts,
        recent_tests=recent_tests,
        recent_attempts=recent_attempts,
    )


@app.route("/admin/students")
@login_required
@admin_required
def manage_students():
    """List all students."""
    students = (
        User.query.filter_by(role="student").order_by(User.created_at.desc()).all()
    )
    return render_template("admin/students.html", students=students)


@app.route("/admin/students/add", methods=["GET", "POST"])
@login_required
@admin_required
def add_student():
    """Add a new student account."""
    if request.method == "POST":
        student_id = request.form.get("student_id", "").strip().upper()
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        errors = []
        if not student_id:
            errors.append("Student ID is required.")
        if not name:
            errors.append("Name is required.")
        if not email:
            errors.append("Email is required.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters.")

        if User.query.filter_by(student_id=student_id).first():
            errors.append(f'Student ID "{student_id}" already exists.')
        if User.query.filter_by(email=email).first():
            errors.append(f'Email "{email}" is already registered.')

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("admin/add_student.html")

        new_student = User(
            student_id=student_id, name=name, email=email, role="student"
        )
        new_student.set_password(password)
        db.session.add(new_student)
        db.session.commit()

        flash(f"Student {name} ({student_id}) added successfully!", "success")
        return redirect(url_for("manage_students"))

    return render_template("admin/add_student.html")


@app.route("/admin/students/edit/<int:student_id_int>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_student(student_id_int):
    """Edit a student's information."""
    student = User.query.get_or_404(student_id_int)
    if student.is_admin():
        abort(403)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        new_password = request.form.get("password", "")
        is_active_acc = request.form.get("is_active") == "on"

        errors = []
        if not name:
            errors.append("Full name is required.")
        if not email:
            errors.append("Email address is required.")
        existing_email = User.query.filter(
            User.email == email, User.id != student.id
        ).first()
        if existing_email:
            errors.append(f'Email "{email}" is already used by another account.')

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("admin/edit_student.html", student=student)

        student.name = name
        student.email = email
        student.is_active_acc = is_active_acc

        if new_password and len(new_password) >= 6:
            student.set_password(new_password)
        elif new_password:
            flash(
                "Password must be at least 6 characters. Other info saved.",
                "warning",
            )

        db.session.commit()
        flash(f"Student {student.name} updated successfully!", "success")
        return redirect(url_for("manage_students"))

    return render_template("admin/edit_student.html", student=student)


@app.route("/admin/students/toggle/<int:student_id_int>")
@login_required
@admin_required
def toggle_student(student_id_int):
    """Activate or deactivate a student account."""
    student = User.query.get_or_404(student_id_int)
    if student.is_admin():
        abort(403)

    student.is_active_acc = not student.is_active_acc
    db.session.commit()
    status = "activated" if student.is_active_acc else "deactivated"
    flash(f"Student {student.name} has been {status}.", "info")
    return redirect(url_for("manage_students"))


# =============================================
# ROUTES: Admin - Test & Question Management
# =============================================


@app.route("/admin/tests")
@login_required
@admin_required
def manage_tests():
    """List all tests created by admin."""
    tests = Test.query.order_by(Test.created_at.desc()).all()
    return render_template("admin/tests.html", tests=tests)


@app.route("/admin/tests/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_test():
    """Create a new test/exam."""
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        subject = request.form.get("subject", "").strip()
        description = request.form.get("description", "").strip()
        duration_raw = request.form.get("duration_min", "")
        start_time = request.form.get("start_time", "")
        end_time = request.form.get("end_time", "")

        errors = []
        duration_min = 0
        if not title:
            errors.append("Test title is required.")
        if not subject:
            errors.append("Subject is required.")
        try:
            duration_min = int(duration_raw)
            if duration_min < 1:
                errors.append("Duration must be at least 1 minute.")
        except (ValueError, TypeError):
            errors.append("Duration must be a valid whole number.")

        start_dt = end_dt = None
        try:
            start_dt = datetime.strptime(start_time, "%Y-%m-%dT%H:%M")
            end_dt = datetime.strptime(end_time, "%Y-%m-%dT%H:%M")
            if end_dt <= start_dt:
                errors.append("End time must be after start time.")
        except ValueError:
            errors.append("Invalid date or time format.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("admin/create_test.html")

        test = Test(
            title=title,
            subject=subject,
            description=description,
            duration_min=duration_min,
            start_time=start_dt,
            end_time=end_dt,
            created_by=current_user.id,
            is_published=False,
        )
        db.session.add(test)
        db.session.commit()

        flash(f'Test "{title}" created! Now add questions to it.', "success")
        return redirect(url_for("manage_questions", test_id=test.id))

    return render_template("admin/create_test.html")


@app.route("/admin/tests/edit/<int:test_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_test(test_id):
    """Edit an existing test."""
    test = Test.query.get_or_404(test_id)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        subject = request.form.get("subject", "").strip()
        description = request.form.get("description", "").strip()
        duration_raw = request.form.get("duration_min", str(test.duration_min))
        start_time = request.form.get("start_time", "")
        end_time = request.form.get("end_time", "")

        errors = []
        duration_min = test.duration_min
        if not title:
            errors.append("Test title is required.")
        if not subject:
            errors.append("Subject is required.")
        try:
            duration_min = int(duration_raw)
            if duration_min < 1:
                errors.append("Duration must be at least 1 minute.")
        except (ValueError, TypeError):
            errors.append("Duration must be a valid whole number.")

        start_dt = end_dt = None
        try:
            start_dt = datetime.strptime(start_time, "%Y-%m-%dT%H:%M")
            end_dt = datetime.strptime(end_time, "%Y-%m-%dT%H:%M")
            if end_dt <= start_dt:
                errors.append("End time must be after start time.")
        except ValueError:
            errors.append("Invalid date or time format.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("admin/edit_test.html", test=test)

        test.title = title
        test.subject = subject
        test.description = description
        test.duration_min = duration_min
        test.start_time = start_dt
        test.end_time = end_dt

        db.session.commit()
        flash(f'Test "{test.title}" updated successfully!', "success")
        return redirect(url_for("manage_tests"))

    return render_template("admin/edit_test.html", test=test)


@app.route("/admin/tests/publish/<int:test_id>")
@login_required
@admin_required
def publish_test(test_id):
    """Toggle publish/unpublish a test."""
    test = Test.query.get_or_404(test_id)

    if not test.questions:
        flash("Cannot publish a test with no questions!", "danger")
        return redirect(url_for("manage_tests"))

    test.is_published = not test.is_published
    db.session.commit()
    status = "published" if test.is_published else "unpublished"
    flash(f'Test "{test.title}" is now {status}.', "success")
    return redirect(url_for("manage_tests"))


@app.route("/admin/tests/delete/<int:test_id>")
@login_required
@admin_required
def delete_test(test_id):
    """Delete a test and all its questions/attempts."""
    test = Test.query.get_or_404(test_id)
    title = test.title
    db.session.delete(test)
    db.session.commit()
    flash(f'Test "{title}" has been deleted.', "info")
    return redirect(url_for("manage_tests"))


@app.route("/admin/tests/<int:test_id>/questions")
@login_required
@admin_required
def manage_questions(test_id):
    """View and manage questions for a specific test."""
    test = Test.query.get_or_404(test_id)
    questions = (
        Question.query.filter_by(test_id=test_id).order_by(Question.order_num).all()
    )
    return render_template("admin/questions.html", test=test, questions=questions)


@app.route("/admin/tests/<int:test_id>/questions/add", methods=["GET", "POST"])
@login_required
@admin_required
def add_question(test_id):
    """Add a new MCQ question to a test."""
    test = Test.query.get_or_404(test_id)

    if request.method == "POST":
        question_text = request.form.get("question_text", "").strip()
        option_a = request.form.get("option_a", "").strip()
        option_b = request.form.get("option_b", "").strip()
        option_c = request.form.get("option_c", "").strip()
        option_d = request.form.get("option_d", "").strip()
        correct_option = request.form.get("correct_option", "").strip().upper()
        marks_raw = request.form.get("marks", "1")

        errors = []
        marks = 1
        if not question_text:
            errors.append("Question text is required.")
        if not option_a:
            errors.append("Option A is required.")
        if not option_b:
            errors.append("Option B is required.")
        if not option_c:
            errors.append("Option C is required.")
        if not option_d:
            errors.append("Option D is required.")
        if correct_option not in ["A", "B", "C", "D"]:
            errors.append("Correct answer must be A, B, C, or D.")
        try:
            marks = int(marks_raw)
            if marks < 1:
                errors.append("Marks must be at least 1.")
        except (ValueError, TypeError):
            errors.append("Marks must be a valid whole number.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("admin/add_question.html", test=test)

        order = Question.query.filter_by(test_id=test_id).count() + 1

        question = Question(
            test_id=test_id,
            question_text=question_text,
            option_a=option_a,
            option_b=option_b,
            option_c=option_c,
            option_d=option_d,
            correct_option=correct_option,
            marks=marks,
            order_num=order,
        )
        db.session.add(question)
        db.session.flush()

        test.total_marks = (
            db.session.query(db.func.sum(Question.marks))
            .filter_by(test_id=test_id)
            .scalar()
            or 0
        )

        db.session.commit()
        flash("Question added successfully!", "success")

        if "add_more" in request.form:
            return redirect(url_for("add_question", test_id=test_id))
        return redirect(url_for("manage_questions", test_id=test_id))

    return render_template("admin/add_question.html", test=test)


@app.route("/admin/questions/delete/<int:question_id>")
@login_required
@admin_required
def delete_question(question_id):
    """Delete a question from a test."""
    question = Question.query.get_or_404(question_id)
    test_id = question.test_id
    test = Test.query.get_or_404(test_id)

    db.session.delete(question)
    db.session.flush()

    test.total_marks = (
        db.session.query(db.func.sum(Question.marks))
        .filter_by(test_id=test_id)
        .scalar()
        or 0
    )

    db.session.commit()
    flash("Question deleted.", "info")
    return redirect(url_for("manage_questions", test_id=test_id))


# =============================================
# ROUTES: Admin - Reports
# =============================================


@app.route("/admin/results")
@login_required
@admin_required
def admin_results():
    """View all test results across all students."""
    attempts = (
        TestAttempt.query.filter_by(is_submitted=True)
        .order_by(TestAttempt.submitted_at.desc())
        .all()
    )
    return render_template("admin/results.html", attempts=attempts)


@app.route("/admin/results/test/<int:test_id>")
@login_required
@admin_required
def test_results(test_id):
    """View all results for a specific test."""
    test = Test.query.get_or_404(test_id)
    attempts = (
        TestAttempt.query.filter_by(test_id=test_id, is_submitted=True)
        .order_by(TestAttempt.score.desc())
        .all()
    )
    return render_template(
        "admin/test_results.html", test=test, attempts=attempts
    )


# =============================================
# ERROR HANDLERS & SEEDING
# =============================================


@app.errorhandler(403)
def forbidden_error(error):
    return render_template("errors/403.html"), 403


@app.errorhandler(404)
def not_found_error(error):
    return render_template("errors/404.html"), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template("errors/500.html"), 500


def create_tables_and_seed():
    """Create database tables and seed default admin & demo student if none exist."""
    db.create_all()

    if not User.query.filter_by(role="admin").first():
        admin_id = os.environ.get("ADMIN_STUDENT_ID", "ADMIN001").strip().upper()
        admin_email = os.environ.get("ADMIN_EMAIL", "admin@college.edu").strip().lower()
        admin_pass = os.environ.get("ADMIN_PASSWORD", "Admin@123")

        admin = User(
            student_id=admin_id,
            name="Portal Administrator",
            email=admin_email,
            role="admin",
        )
        admin.set_password(admin_pass)
        db.session.add(admin)

        if not User.query.filter_by(student_id="STU001").first():
            student = User(
                student_id="STU001",
                name="Demo Student",
                email="student@college.edu",
                role="student",
            )
            student.set_password("Student@123")
            db.session.add(student)

        db.session.commit()
        print("[OK] Database initialized with default accounts!")
        print(f"     Admin Login  : ID = {admin_id} | Password = {admin_pass}")
        print("     Student Login: ID = STU001   | Password = Student@123")


@app.cli.command("init-admin")
def init_admin():
    """Create initial database tables and a default admin user if none exists."""
    create_tables_and_seed()


if __name__ == "__main__":
    with app.app_context():
        create_tables_and_seed()
    debug_mode = os.environ.get("FLASK_DEBUG", "0") == "1"
    port = int(os.environ.get("PORT", 5000))
    print(f"\n[RUNNING] College Exam Portal on http://0.0.0.0:{port}")
    app.run(debug=debug_mode, host="0.0.0.0", port=port)
