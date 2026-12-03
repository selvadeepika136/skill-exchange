from werkzeug.security import generate_password_hash
from database import get_db_connection, init_db

init_db()
conn = get_db_connection()

sample_users = [
    ("Ananya S.", "ananya@college.edu", generate_password_hash("1234"), "CSE - 3rd Year", "Passionate about UI/UX and graphic design.", 4.8),
    ("Karthik R.", "karthik@college.edu", generate_password_hash("1234"), "IT - 2nd Year", "Full-stack web developer & competitive coder.", 4.9),
    ("Meera K.", "meera@college.edu", generate_password_hash("1234"), "ECE - 3rd Year", "Love photography, video editing, and public speaking.", 4.7),
    ("Arjun V.", "arjun@college.edu", generate_password_hash("1234"), "AI & DS - 2nd Year", "Building ML models and teaching data visualization.", 5.0),
]

for u in sample_users:
    try:
        conn.execute(
            "INSERT INTO users (name, email, password, department, bio, avg_rating) VALUES (?, ?, ?, ?, ?, ?)",
            u
        )
    except Exception:
        pass

conn.commit()

# Fetch user IDs to attach skills
users = {row["email"]: row["id"] for row in conn.execute("SELECT id, email FROM users").fetchall()}

sample_skills = [
    (users["ananya@college.edu"], "Adobe Photoshop & Poster Design", "Design", "Advanced", "Learn layers, masking, color grading, and event poster design."),
    (users["ananya@college.edu"], "Figma UI/UX Prototyping", "Design", "Intermediate", "Wireframing and designing modern mobile app interfaces."),
    (users["karthik@college.edu"], "Data Structures in C++ & Java", "Programming", "Advanced", "Arrays, linked lists, trees, and interview problem-solving."),
    (users["meera@college.edu"], "Public Speaking & Presentation Skills", "Academics", "Advanced", "Overcome stage fear and deliver confident seminar talks."),
    (users["arjun@college.edu"], "Python for Data Science", "Programming", "Intermediate", "NumPy, Pandas, and plotting graphs for mini-projects."),
]

for s in sample_skills:
    conn.execute(
        "INSERT INTO skills (user_id, skill_name, category, proficiency, description) VALUES (?, ?, ?, ?, ?)",
        s
    )

conn.commit()
conn.close()
print("✅ Sample students and skills added successfully!")
