import os
import sqlite3
from flask import (
    Flask, request, redirect, url_for,
    session, flash, render_template_string
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get(
    "SECRET_KEY", "learning_path_secret_key_2026"
)

DATABASE = os.environ.get("DATABASE_PATH", "learning.db")

# KNOWLEDGE GRAPH
CONCEPTS = {
    "python": {
        "name": "Python Basics",
        "description": "Learn Python programming fundamentals.",
        "level": 1,
        "prerequisites": []
    },
    "statistics": {
        "name": "Probability and Statistics",
        "description": "Learn probability and statistical concepts.",
        "level": 2,
        "prerequisites": ["python"]
    },
    "pandas": {
        "name": "Pandas and Data Analysis",
        "description": "Learn data analysis using Pandas.",
        "level": 2,
        "prerequisites": ["python"]
    },
    "ml": {
        "name": "Machine Learning",
        "description": "Learn basic machine learning algorithms.",
        "level": 3,
        "prerequisites": ["statistics", "pandas"]
    },
    "kg": {
        "name": "Knowledge Graphs",
        "description": "Learn nodes, edges and graph relationships.",
        "level": 4,
        "prerequisites": ["ml"]
    }
}


# DATABASE CONNECTION
def get_db():
    folder = os.path.dirname(DATABASE)
    if folder:
        os.makedirs(folder, exist_ok=True)

    conn = sqlite3.connect(DATABASE, timeout=20)
    conn.row_factory = sqlite3.Row
    return conn


# CREATE DATABASE TABLES
def init_db():
    conn = get_db()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS progress (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                concept TEXT NOT NULL,
                score INTEGER DEFAULT 0,
                UNIQUE(user_id, concept),
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        conn.commit()
    finally:
        conn.close()


# IMPORTANT: Runs when Flask or Gunicorn imports this file.
init_db()


# CREATE PROGRESS RECORDS FOR NEW USERS
def create_progress(user_id):
    conn = get_db()
    try:
        for concept_id in CONCEPTS:
            conn.execute("""
                INSERT OR IGNORE INTO progress
                (user_id, concept, score)
                VALUES (?, ?, 0)
            """, (user_id, concept_id))
        conn.commit()
    finally:
        conn.close()


# GET USER
def get_user():
    user_id = session.get("user_id")
    if not user_id:
        return None

    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, username FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()
    finally:
        conn.close()


# GET STUDENT SCORES
def get_scores(user_id):
    conn = get_db()
    try:
        rows = conn.execute("""
            SELECT concept, score
            FROM progress
            WHERE user_id = ?
        """, (user_id,)).fetchall()

        scores = {key: 0 for key in CONCEPTS}
        for row in rows:
            scores[row["concept"]] = row["score"]
        return scores
    finally:
        conn.close()


# KNOWLEDGE GRAPH RECOMMENDATION
def recommend_learning_path(user_id):
    scores = get_scores(user_id)

    recommendations = []
    statuses = {}

    for concept_id, concept in CONCEPTS.items():

        if scores[concept_id] >= 70:
            statuses[concept_id] = "Completed"
            continue

        prerequisites = concept["prerequisites"]

        ready = all(
            scores.get(item, 0) >= 70
            for item in prerequisites
        )

        if ready:
            statuses[concept_id] = "Available"
            recommendations.append(concept_id)
        else:
            statuses[concept_id] = "Locked"

    recommendations.sort(
        key=lambda item: CONCEPTS[item]["level"]
    )

    return recommendations, statuses, scores


# HTML DESIGN
HTML = """
<!DOCTYPE html>
<html>
<head>
<title>AI Learning Path Recommender</title>
<meta name="viewport" content="width=device-width, initial-scale=1">

<style>
body {
    margin: 0;
    font-family: Arial, sans-serif;
    background: #f1f4fb;
    color: #222;
}
header {
    background: #263b80;
    color: white;
    text-align: center;
    padding: 22px 10px;
}
.container {
    max-width: 850px;
    margin: 25px auto;
    padding: 12px;
}
.card {
    background: white;
    padding: 22px;
    margin-bottom: 18px;
    border-radius: 12px;
    box-shadow: 0 3px 12px #00000012;
}
input {
    width: 100%;
    padding: 13px;
    margin: 9px 0;
    border: 1px solid #ccc;
    border-radius: 6px;
    box-sizing: border-box;
}
button, .btn {
    display: inline-block;
    background: #263b80;
    color: white;
    border: none;
    padding: 12px 20px;
    border-radius: 6px;
    text-decoration: none;
    cursor: pointer;
    margin: 5px 2px;
}
button:hover, .btn:hover {
    background: #4059ad;
}
.topic {
    background: #f8f9ff;
    padding: 15px;
    margin: 12px 0;
    border-left: 5px solid #263b80;
    border-radius: 7px;
}
.Completed { border-left-color: green; }
.Available { border-left-color: orange; }
.Locked { border-left-color: gray; }
.message {
    padding: 12px;
    background: #e5f5e8;
    border-radius: 6px;
    margin-bottom: 12px;
}
.error { background: #ffe8e8; }
.progress {
    height: 16px;
    background: #ddd;
    border-radius: 10px;
    overflow: hidden;
}
.bar {
    height: 16px;
    background: #263b80;
}
.graph {
    line-height: 2;
    background: #f8f9ff;
    padding: 15px;
    border-radius: 8px;
}
.small {
    color: #666;
    font-size: 14px;
}
footer {
    text-align: center;
    color: #777;
    padding: 20px;
}
</style>
</head>

<body>

<header>
<h1>AI Learning Path Recommender</h1>
<p>Using Knowledge Graphs</p>
</header>

<div class="container">

{% with messages = get_flashed_messages(with_categories=true) %}
{% for category, message in messages %}
<div class="message {{ category }}">{{ message }}</div>
{% endfor %}
{% endwith %}

{% if not user %}

<div class="card">
<h2>Student Login</h2>

<form method="POST" action="{{ url_for('login') }}">
<input name="username" placeholder="Enter Username" required>
<input name="password" type="password"
placeholder="Enter Password" required>

<button type="submit">Login</button>
</form>
</div>

<div class="card">
<h2>New Student Registration</h2>

<form method="POST" action="{{ url_for('register') }}">
<input name="username" placeholder="Create Username"
required minlength="3">

<input name="password" type="password"
placeholder="Create Password" required minlength="6">

<button type="submit">Register</button>
</form>
</div>

{% else %}

<div class="card">
<h2>Welcome, {{ user.username }}!</h2>
<p>Your personalized learning dashboard is ready.</p>

<a class="btn" href="{{ url_for('logout') }}">Logout</a>
</div>

<div class="card">
<h2>Learning Progress</h2>

<p>Overall Progress: <b>{{ overall }}%</b></p>

<div class="progress">
<div class="bar" style="width: {{ overall }}%"></div>
</div>
</div>

<div class="card">
<h2>Recommended Learning Path</h2>

{% if recommended %}
{% for key in recommended %}
<p>⭐ {{ concepts[key].name }}</p>
{% endfor %}
{% else %}
<p>Congratulations! All learning topics are completed.</p>
{% endif %}
</div>

<div class="card">
<h2>Knowledge Graph Relationships</h2>

<div class="graph">
Python Basics → Probability and Statistics<br>
Python Basics → Pandas and Data Analysis<br>
Probability and Statistics → Machine Learning<br>
Pandas and Data Analysis → Machine Learning<br>
Machine Learning → Knowledge Graphs
</div>

<p class="small">
Each arrow represents a prerequisite relationship.
</p>
</div>

<div class="card">
<h2>All Learning Topics</h2>

{% for key, topic in concepts.items() %}

<div class="topic {{ statuses[key] }}">

<h3>{{ topic.name }}</h3>

<p>{{ topic.description }}</p>

<p>Status: <b>{{ statuses[key] }}</b></p>

<p>Quiz Score: {{ scores[key] }}%</p>

{% if statuses[key] != "Locked" and statuses[key] != "Completed" %}

<form method="POST" action="{{ url_for('submit_score') }}">

<input type="hidden" name="concept" value="{{ key }}">

<label>Enter Quiz Score (0-100)</label>

<input type="number" name="score"
min="0" max="100" required>

<button type="submit">Submit Score</button>

</form>

{% elif statuses[key] == "Locked" %}

<p>Complete prerequisite topics to unlock this topic.</p>

{% else %}

<p>Topic successfully completed!</p>

{% endif %}

</div>

{% endfor %}
</div>

{% endif %}

</div>

<footer>
AI-Based Personalized Learning Path Recommender
</footer>

</body>
</html>
"""


# HOME PAGE
@app.route("/", methods=["GET"])
def home():
    user = get_user()

    if not user:
        return render_template_string(
            HTML,
            user=None
        )

    recommended, statuses, scores = (
        recommend_learning_path(user["id"])
    )

    overall = round(
        sum(scores.values()) / len(CONCEPTS)
    )

    return render_template_string(
        HTML,
        user=user,
        concepts=CONCEPTS,
        recommended=recommended,
        statuses=statuses,
        scores=scores,
        overall=overall
    )


# REGISTER BUTTON
@app.route("/register", methods=["POST"])
def register():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    if len(username) < 3 or len(password) < 6:
        flash(
            "Username needs 3 characters and password needs 6 characters.",
            "error"
        )
        return redirect(url_for("home"))

    hashed_password = generate_password_hash(password)

    conn = get_db()

    try:
        cursor = conn.execute("""
            INSERT INTO users (username, password)
            VALUES (?, ?)
        """, (username, hashed_password))

        user_id = cursor.lastrowid
        conn.commit()

    except sqlite3.IntegrityError:
        flash("Username already exists. Please login.", "error")
        return redirect(url_for("home"))

    finally:
        conn.close()

    create_progress(user_id)

    session.clear()
    session["user_id"] = user_id

    flash("Registration successful! Welcome to your dashboard.", "success")

    return redirect(url_for("home"))


# LOGIN BUTTON
@app.route("/login", methods=["POST"])
def login():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    conn = get_db()

    try:
        user = conn.execute("""
            SELECT * FROM users WHERE username = ?
        """, (username,)).fetchone()

    finally:
        conn.close()

    if user and check_password_hash(user["password"], password):

        create_progress(user["id"])

        session.clear()
        session["user_id"] = user["id"]

        flash("Login successful! Welcome back.", "success")

        return redirect(url_for("home"))

    flash("Invalid username or password.", "error")
    return redirect(url_for("home"))


# SUBMIT QUIZ SCORE
@app.route("/submit-score", methods=["POST"])
def submit_score():
    user = get_user()

    if not user:
        return redirect(url_for("home"))

    concept = request.form.get("concept")
    score_text = request.form.get("score", "")

    if concept not in CONCEPTS:
        flash("Invalid topic.", "error")
        return redirect(url_for("home"))

    try:
        score = int(score_text)
    except (ValueError, TypeError):
        flash("Enter a valid quiz score.", "error")
        return redirect(url_for("home"))

    if score < 0 or score > 100:
        flash("Score must be between 0 and 100.", "error")
        return redirect(url_for("home"))

    _, statuses, _ = recommend_learning_path(user["id"])

    if statuses[concept] == "Locked":
        flash("Complete prerequisite topics first.", "error")
        return redirect(url_for("home"))

    if statuses[concept] == "Completed":
        flash("This topic is already completed.", "error")
        return redirect(url_for("home"))

    conn = get_db()

    try:
        conn.execute("""
            UPDATE progress
            SET score = ?
            WHERE user_id = ? AND concept = ?
        """, (score, user["id"], concept))

        conn.commit()

    finally:
        conn.close()

    if score >= 70:
        flash("Great! Topic completed. New topics may be unlocked.", "success")
    else:
        flash("Score saved. Improve your score to 70 to unlock the next topics.", "success")

    return redirect(url_for("home"))


# LOGOUT BUTTON
@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out successfully.", "success")
    return redirect(url_for("home"))


# RUN APPLICATION
if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5003)),
        debug=False
    )