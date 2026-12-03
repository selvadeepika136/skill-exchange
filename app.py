from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db_connection, init_db

app = Flask(__name__)
app.secret_key = "skillswap_super_secret_key"

init_db()

# --- HOME & SKILL MARKETPLACE (WITH SEARCH) ---
@app.route("/")
def home():
    search_query = request.args.get("q", "").strip()
    category_filter = request.args.get("category", "").strip()

    conn = get_db_connection()
    sql = """
        SELECT skills.*, users.name AS teacher_name, users.department, users.avg_rating
        FROM skills
        JOIN users ON skills.user_id = users.id
        WHERE 1=1
    """
    params = []

    if search_query:
        sql += " AND (skills.skill_name LIKE ? OR skills.description LIKE ?)"
        params.extend([f"%{search_query}%", f"%{search_query}%"])

    if category_filter:
        sql += " AND skills.category = ?"
        params.append(category_filter)

    sql += " ORDER BY skills.id DESC"
    all_skills = conn.execute(sql, params).fetchall()
    conn.close()

    return render_template(
        "index.html",
        skills=all_skills,
        search_query=search_query,
        category_filter=category_filter
    )

# --- SIGNUP ---
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        department = request.form["department"]
        bio = request.form["bio"]
        password = generate_password_hash(request.form["password"])

        conn = get_db_connection()
        try:
            conn.execute(
                "INSERT INTO users (name, email, password, department, bio) VALUES (?, ?, ?, ?, ?)",
                (name, email, password, department, bio)
            )
            conn.commit()
            flash("Account created successfully! Please log in.")
            return redirect(url_for("login"))
        except Exception:
            flash("That email is already registered.")
        finally:
            conn.close()

    return render_template("signup.html")

# --- LOGIN ---
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            flash(f"Welcome back, {user['name']}!")
            return redirect(url_for("profile"))
        else:
            flash("Invalid email or password.")

    return render_template("login.html")

# --- LOGOUT ---
@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("home"))

# --- PROFILE & ADD SKILL ---
@app.route("/profile", methods=["GET", "POST"])
def profile():
    if "user_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("login"))

    conn = get_db_connection()

    if request.method == "POST":
        skill_name = request.form["skill_name"]
        category = request.form["category"]
        proficiency = request.form["proficiency"]
        description = request.form["description"]

        conn.execute(
            "INSERT INTO skills (user_id, skill_name, category, proficiency, description) VALUES (?, ?, ?, ?, ?)",
            (session["user_id"], skill_name, category, proficiency, description)
        )
        conn.commit()
        flash(f"Added '{skill_name}' to your teachable skills!")
        return redirect(url_for("profile"))

    user = conn.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    skills = conn.execute("SELECT * FROM skills WHERE user_id = ?", (session["user_id"],)).fetchall()
    conn.close()

    return render_template("profile.html", user=user, skills=skills)

# --- DELETE SKILL ---
@app.route("/delete_skill/<int:skill_id>", methods=["POST"])
def delete_skill(skill_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    conn.execute("DELETE FROM skills WHERE id = ? AND user_id = ?", (skill_id, session["user_id"]))
    conn.commit()
    conn.close()
    flash("Skill removed.")
    return redirect(url_for("profile"))

# --- REQUEST LEARNING PARTNER ---
@app.route("/request_partner/<int:skill_id>", methods=["POST"])
def request_partner(skill_id):
    if "user_id" not in session:
        flash("Please log in to request a learning partner.")
        return redirect(url_for("login"))

    conn = get_db_connection()
    skill = conn.execute("SELECT * FROM skills WHERE id = ?", (skill_id,)).fetchone()

    if not skill or skill["user_id"] == session["user_id"]:
        conn.close()
        flash("Invalid request.")
        return redirect(url_for("home"))

    # Prevent duplicate pending/accepted requests for the same skill
    existing = conn.execute(
        "SELECT * FROM requests WHERE sender_id = ? AND skill_id = ? AND status IN ('pending', 'accepted')",
        (session["user_id"], skill_id)
    ).fetchone()

    if existing:
        flash("You already have an active request for this skill!")
    else:
        conn.execute(
            "INSERT INTO requests (sender_id, receiver_id, skill_id, status) VALUES (?, ?, ?, 'pending')",
            (session["user_id"], skill["user_id"], skill_id)
        )
        conn.commit()
        flash(f"Learning request sent for '{skill['skill_name']}'!")

    conn.close()
    return redirect(url_for("dashboard"))

# --- DASHBOARD (INCOMING & OUTGOING REQUESTS) ---
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        flash("Please log in to view your dashboard.")
        return redirect(url_for("login"))

    uid = session["user_id"]
    conn = get_db_connection()

    incoming = conn.execute("""
        SELECT requests.*, skills.skill_name, users.name AS sender_name, users.department
        FROM requests
        JOIN skills ON requests.skill_id = skills.id
        JOIN users ON requests.sender_id = users.id
        WHERE requests.receiver_id = ?
        ORDER BY requests.id DESC
    """, (uid,)).fetchall()

    outgoing = conn.execute("""
        SELECT requests.*, skills.skill_name, users.name AS receiver_name, users.department
        FROM requests
        JOIN skills ON requests.skill_id = skills.id
        JOIN users ON requests.receiver_id = users.id
        WHERE requests.sender_id = ?
        ORDER BY requests.id DESC
    """, (uid,)).fetchall()

    conn.close()
    return render_template("dashboard.html", incoming=incoming, outgoing=outgoing)

# --- ACCEPT OR DECLINE REQUEST ---
@app.route("/update_request/<int:request_id>/<action>", methods=["POST"])
def update_request(request_id, action):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if action in ["accepted", "declined"]:
        conn = get_db_connection()
        conn.execute(
            "UPDATE requests SET status = ? WHERE id = ? AND receiver_id = ?",
            (action, request_id, session["user_id"])
        )
        conn.commit()
        conn.close()
        flash(f"Request {action}!")

    return redirect(url_for("dashboard"))

# --- CHAT ROOM (SEND & VIEW MESSAGES) ---
@app.route("/chat/<int:request_id>", methods=["GET", "POST"])
def chat(request_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    uid = session["user_id"]
    conn = get_db_connection()

    req = conn.execute("""
        SELECT requests.*, skills.skill_name,
               s.name AS sender_name, r.name AS receiver_name
        FROM requests
        JOIN skills ON requests.skill_id = skills.id
        JOIN users s ON requests.sender_id = s.id
        JOIN users r ON requests.receiver_id = r.id
        WHERE requests.id = ? AND (requests.sender_id = ? OR requests.receiver_id = ?)
    """, (request_id, uid, uid)).fetchone()

    if not req or req["status"] not in ["accepted", "completed"]:
        conn.close()
        flash("Chat is only available for accepted requests.")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        content = request.form["content"].strip()
        if content:
            conn.execute(
                "INSERT INTO messages (request_id, sender_id, content) VALUES (?, ?, ?)",
                (request_id, uid, content)
            )
            conn.commit()
        conn.close()
        return redirect(url_for("chat", request_id=request_id))

    messages = conn.execute("""
        SELECT messages.*, users.name AS sender_name
        FROM messages
        JOIN users ON messages.sender_id = users.id
        WHERE messages.request_id = ?
        ORDER BY messages.id ASC
    """, (request_id,)).fetchall()

    conn.close()
    partner_name = req["receiver_name"] if req["sender_id"] == uid else req["sender_name"]
    return render_template("chat.html", req=req, messages=messages, partner_name=partner_name)

# --- JSON API FOR JAVASCRIPT LIVE CHAT POLLING ---
@app.route("/api/messages/<int:request_id>")
def api_messages(request_id):
    if "user_id" not in session:
        return jsonify([])

    conn = get_db_connection()
    msgs = conn.execute("""
        SELECT messages.sender_id, messages.content, messages.timestamp, users.name AS sender_name
        FROM messages
        JOIN users ON messages.sender_id = users.id
        WHERE messages.request_id = ?
        ORDER BY messages.id ASC
    """, (request_id,)).fetchall()
    conn.close()

    return jsonify([dict(m) for m in msgs])

if __name__ == "__main__":
    app.run(debug=True)
