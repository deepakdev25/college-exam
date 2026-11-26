# 🎓 College Examination Portal

A complete, secure online examination system built with Python Flask.

---

## 📋 Features

| Feature | Details |
|---------|---------|
| 🔐 Secure Login | Student ID + Password with PBKDF2 hashing |
| 👨‍💼 Admin Panel | Full test and student management |
| 📝 MCQ Exams | Multiple choice with auto-timer |
| ⚡ Auto Evaluation | Scores calculated instantly on submission |
| 📊 Result Dashboard | Detailed review with grade and answer feedback |
| 📱 Responsive | Works on mobile, tablet, and desktop |
| 🛡️ Security | SQL injection protection, session management, role-based access |

---

## 🚀 How to Run

### Step 1: Install Python
Make sure Python 3.9 or higher is installed.

### Step 2: Install Requirements
Open a terminal in this folder and run:
```
pip install -r requirements.txt
```

### Step 3: Run the App
```
python app.py
```

### Step 4: Open Browser
Go to: **http://localhost:5000**

---

## 🔑 Default Login Credentials

| Role | Student ID | Password |
|------|-----------|----------|
| **Admin** | ADMIN001 | Admin@123 |
| **Student** | STU001 | Student@123 |

> ⚠️ Change these passwords after first login in a real deployment!

---

## 📁 Project Structure

```
college-exam-portal/
│
├── app.py                  ← Main application (all routes + database models)
├── requirements.txt        ← Python packages needed
├── README.md               ← This file
│
├── templates/              ← HTML pages
│   ├── base.html           ← Base template (navbar, footer)
│   ├── index.html          ← Landing/home page
│   ├── login.html          ← Login page
│   ├── student/
│   │   ├── dashboard.html  ← Student home page
│   │   ├── take_exam.html  ← Exam interface with timer
│   │   ├── results.html    ← All results list
│   │   └── result_detail.html ← Detailed result + answer review
│   ├── admin/
│   │   ├── dashboard.html  ← Admin overview
│   │   ├── students.html   ← Manage students
│   │   ├── add_student.html
│   │   ├── edit_student.html
│   │   ├── tests.html      ← Manage tests
│   │   ├── create_test.html
│   │   ├── edit_test.html
│   │   ├── questions.html  ← Manage MCQ questions
│   │   ├── add_question.html
│   │   ├── results.html    ← All student results
│   │   └── test_results.html ← Leaderboard for one test
│   └── errors/
│       ├── 403.html        ← Access denied
│       ├── 404.html        ← Not found
│       └── 500.html        ← Server error
│
└── static/
    ├── css/style.css       ← All styling
    └── js/main.js          ← JavaScript helpers
```

---

## 🛡️ Security Features Implemented

1. **Password Hashing** – PBKDF2-SHA256 with salt (not stored in plain text)
2. **SQL Injection Protection** – Uses SQLAlchemy ORM (parameterized queries)
3. **Role-Based Access Control** – Students cannot access admin routes (403 error)
4. **Session Isolation** – Students can only view their own results
5. **Auto-Logout** – Session expires after 30 minutes of inactivity
6. **HTTPONLY Cookies** – JavaScript cannot steal session cookies
7. **SameSite Cookies** – Protection against CSRF attacks
8. **Account Deactivation** – Admin can disable student accounts
9. **Result Integrity** – Students cannot modify their own scores (server-side only)

---

## 📊 Database Tables

| Table | Purpose |
|-------|---------|
| `users` | Stores all students and admin accounts |
| `tests` | Stores exam information (title, schedule, duration) |
| `questions` | Stores MCQ questions for each test |
| `test_attempts` | Records each time a student attempts a test |
| `student_answers` | Stores individual answers per attempt |

---

## 👨‍🏫 Admin Workflow

1. **Login** as Admin (ADMIN001 / Admin@123)
2. **Add Students** → Students → Add New Student
3. **Create Test** → Tests → Create New Test
4. **Add Questions** → Select test → Manage Questions → Add Question
5. **Publish Test** → Click "Publish" (students can now see it)
6. **View Results** → Results → View all submissions

## 🧑‍🎓 Student Workflow

1. **Login** with Student ID and password
2. **View Available Tests** on dashboard
3. **Click "Start Exam"** on an active test
4. **Answer MCQ questions** within the timer
5. **Submit** when done (or auto-submits when time runs out)
6. **View Result** immediately with grade and answer review
