from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from functools import wraps
from datetime import datetime, timedelta

app = Flask(__name__)

# Secret key for login sessions
app.secret_key = "smart-study-planner-secret-key"

DATABASE = "tasks.db"


# ---------------------------------------------------
# DATABASE CONNECTION
# ---------------------------------------------------

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# ---------------------------------------------------
# CREATE DATABASE TABLES
# ---------------------------------------------------

def create_database():

    conn = get_db_connection()

    # Users table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    # Tasks table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            task TEXT NOT NULL,
            subject TEXT NOT NULL,
            datetime TEXT NOT NULL,
            priority TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    conn.close()


# ---------------------------------------------------
# LOGIN REQUIRED DECORATOR
# ---------------------------------------------------

def login_required(function):

    @wraps(function)
    def decorated_function(*args, **kwargs):

        if "user_id" not in session:
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return decorated_function


# ---------------------------------------------------
# HOME
# ---------------------------------------------------

@app.route("/")
def home():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


# ---------------------------------------------------
# SIGNUP
# ---------------------------------------------------

@app.route("/signup", methods=["GET", "POST"])
def signup():

    if request.method == "POST":

        name = request.form["name"].strip()
        email = request.form["email"].strip()
        password = request.form["password"]

        if not name or not email or not password:

            flash("Please fill all fields.")

            return redirect(url_for("signup"))

        conn = get_db_connection()

        try:

            conn.execute(
                "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                (name, email, password)
            )

            conn.commit()

            flash("Account created successfully. Please login.")

            return redirect(url_for("login"))

        except sqlite3.IntegrityError:

            flash("Email already registered. Please use another email.")

            return redirect(url_for("signup"))

        finally:

            conn.close()

    return render_template("signup.html")


# ---------------------------------------------------
# LOGIN
# ---------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"].strip()
        password = request.form["password"]

        conn = get_db_connection()

        user = conn.execute(
            "SELECT * FROM users WHERE email = ? AND password = ?",
            (email, password)
        ).fetchone()

        conn.close()

        if user:

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]

            return redirect(url_for("dashboard"))

        else:

            flash("Invalid email or password.")

            return redirect(url_for("login"))

    return render_template("login.html")


# ---------------------------------------------------
# LOGOUT
# ---------------------------------------------------

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# ---------------------------------------------------
# DASHBOARD
# ---------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():

    user_id = session["user_id"]

    conn = get_db_connection()

    # All tasks of current user
    tasks = conn.execute(
        """
        SELECT * FROM tasks
        WHERE user_id = ?
        ORDER BY datetime
        """,
        (user_id,)
    ).fetchall()

    # Total tasks
    total = conn.execute(
        """
        SELECT COUNT(*) FROM tasks
        WHERE user_id = ?
        """,
        (user_id,)
    ).fetchone()[0]

    # Completed
    completed = conn.execute(
        """
        SELECT COUNT(*) FROM tasks
        WHERE user_id = ? AND status = 'Completed'
        """,
        (user_id,)
    ).fetchone()[0]

    # Pending
    pending = conn.execute(
        """
        SELECT COUNT(*) FROM tasks
        WHERE user_id = ? AND status = 'Pending'
        """,
        (user_id,)
    ).fetchone()[0]

    # In progress
    in_progress = conn.execute(
        """
        SELECT COUNT(*) FROM tasks
        WHERE user_id = ? AND status = 'In Progress'
        """,
        (user_id,)
    ).fetchone()[0]

        # Today's date
    today = datetime.now().strftime("%Y-%m-%d")

    today_tasks = conn.execute(
        """
        SELECT * FROM tasks
        WHERE user_id = ?
        AND substr(datetime, 1, 10) = ?
        ORDER BY datetime
        """,
        (user_id, today)
    ).fetchall()

    conn.close()

    # Calculate progress
    if total > 0:
        progress = round((completed / total) * 100)
    else:
        progress = 0

    reminder_now = datetime.now()
    today = reminder_now.date()

    pending_reminders = []
    upcoming_reminders = []
    overdue_reminders = []

    for task in tasks:

        if task["status"] == "Completed":
            continue

        try:
            due_date = datetime.fromisoformat(task["datetime"])
        except (ValueError, TypeError):
            continue

        if due_date.date() < today:
            overdue_reminders.append(task)

        elif due_date.date() > today:
            upcoming_reminders.append(task)

        else:
            pending_reminders.append(task)
            # Calculate progress
    if total > 0:
        progress = round((completed / total) * 100)
    else:
        progress = 0

    # Reminder section
    reminder_now = datetime.now()
    today = reminder_now.date()

    pending_reminders = []
    upcoming_reminders = []
    overdue_reminders = []

    for task in tasks:
        if task["status"] == "Completed":
            continue

        try:
            due_date = datetime.fromisoformat(task["datetime"])
        except (ValueError, TypeError):
            continue

        if due_date.date() < today:
            overdue_reminders.append(task)
        elif due_date.date() > today:
            upcoming_reminders.append(task)
        else:
            pending_reminders.append(task)
    return render_template(
        "dashboard.html",
        tasks=tasks,
        today_tasks=today_tasks,
        total=total,
        completed=completed,
        pending=pending,
        in_progress=in_progress,
        progress=progress,
        user_name=session["user_name"],
        upcoming_reminders=upcoming_reminders,
overdue_reminders=overdue_reminders,
pending_reminders=pending_reminders

    
    )


# ---------------------------------------------------
# ADD TASK
# ---------------------------------------------------

@app.route("/add-task", methods=["GET", "POST"])
@login_required
def add_task():

    if request.method == "POST":

        task = request.form["task"].strip()
        subject = request.form["subject"].strip()
        task_datetime = request.form["datetime"]
        priority = request.form["priority"]
        status = request.form["status"]

        if not task or not subject or not task_datetime:

            flash("Please fill all required fields.")

            return redirect(url_for("add_task"))

        conn = get_db_connection()

        conn.execute(
            """
            INSERT INTO tasks
            (user_id, task, subject, datetime, priority, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                session["user_id"],
                task,
                subject,
                task_datetime,
                priority,
                status
            )
        )

        conn.commit()
        conn.close()

        flash("Task added successfully.")

        return redirect(url_for("dashboard"))

    return render_template("add_task.html")


# ---------------------------------------------------
# EDIT TASK
# ---------------------------------------------------

@app.route("/edit-task/<int:task_id>", methods=["GET", "POST"])
@login_required
def edit_task(task_id):

    conn = get_db_connection()

    task = conn.execute(
        """
        SELECT * FROM tasks
        WHERE id = ? AND user_id = ?
        """,
        (task_id, session["user_id"])
    ).fetchone()

    if task is None:

        conn.close()

        return redirect(url_for("dashboard"))

    if request.method == "POST":

        task_name = request.form["task"].strip()
        subject = request.form["subject"].strip()
        task_datetime = request.form["datetime"]
        priority = request.form["priority"]
        status = request.form["status"]

        conn.execute(
            """
            UPDATE tasks
            SET task = ?,
                subject = ?,
                datetime = ?,
                priority = ?,
                status = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                task_name,
                subject,
                task_datetime,
                priority,
                status,
                task_id,
                session["user_id"]
            )
        )

        conn.commit()
        conn.close()

        flash("Task updated successfully.")

        return redirect(url_for("dashboard"))

    conn.close()

    return render_template("edit_task.html", task=task)


# ---------------------------------------------------
# MARK TASK COMPLETED
# ---------------------------------------------------

@app.route("/complete-task/<int:task_id>")
@login_required
def complete_task(task_id):

    conn = get_db_connection()

    conn.execute(
        """
        UPDATE tasks
        SET status = 'Completed'
        WHERE id = ? AND user_id = ?
        """,
        (task_id, session["user_id"])
    )

    conn.commit()
    conn.close()

    return redirect(url_for("dashboard"))


# ---------------------------------------------------
# DELETE TASK
# ---------------------------------------------------

@app.route("/delete-task/<int:task_id>")
@login_required
def delete_task(task_id):

    conn = get_db_connection()

    conn.execute(
        """
        DELETE FROM tasks
        WHERE id = ? AND user_id = ?
        """,
        (task_id, session["user_id"])
    )

    conn.commit()
    conn.close()

    flash("Task deleted.")

    return redirect(url_for("dashboard"))


# ---------------------------------------------------
# RUN APPLICATION
# ---------------------------------------------------

if __name__ == "__main__":

    create_database()

    app.run(debug=True)