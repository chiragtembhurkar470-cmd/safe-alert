from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
from pathlib import Path
import sqlite3
import os

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "safety.db"

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "safealert-dev-secret-change-me")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = db()
    conn.executescript("""
    PRAGMA foreign_keys = ON;

    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        phone TEXT DEFAULT '',
        password_hash TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS contacts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        phone TEXT NOT NULL,
        relation TEXT DEFAULT '',
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS alerts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        latitude REAL,
        longitude REAL,
        message TEXT NOT NULL,
        status TEXT DEFAULT 'ACTIVE',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS locations(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        alert_id INTEGER NOT NULL,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        accuracy REAL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(alert_id) REFERENCES alerts(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS incident_reports(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        category TEXT DEFAULT '',
        description TEXT NOT NULL,
        latitude REAL,
        longitude REAL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS notifications(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        alert_id INTEGER NOT NULL,
        contact_id INTEGER,
        phone TEXT NOT NULL,
        action TEXT NOT NULL,
        status TEXT DEFAULT 'PENDING',
        error TEXT DEFAULT '',
        attempts INTEGER DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(alert_id) REFERENCES alerts(id) ON DELETE CASCADE
    );
    """)
    conn.commit()
    conn.close()


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    conn = db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()
    return user


@app.context_processor
def inject_globals():
    return {
        "current_user": current_user(),
        "twilio_enabled": bool(
            os.environ.get("TWILIO_ACCOUNT_SID")
            and os.environ.get("TWILIO_AUTH_TOKEN")
            and os.environ.get("TWILIO_FROM_NUMBER")
        ),
    }


@app.route("/")
def index():
    if current_user():
        return redirect(url_for("dashboard"))
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")

        if not name or not email or len(password) < 6:
            flash("Enter your name, email and a password of at least 6 characters.", "error")
            return redirect(url_for("register"))

        conn = db()
        try:
            conn.execute(
                "INSERT INTO users(name,email,phone,password_hash) VALUES(?,?,?,?)",
                (name, email, phone, generate_password_hash(password)),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            flash("That email is already registered. Please login.", "error")
            return redirect(url_for("login"))
        conn.close()

        flash("Account created successfully. Please login.", "success")
        return redirect(url_for("login"))

    return render_template("auth.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = db()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")

    return render_template("auth.html", mode="login")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/dashboard")
def dashboard():
    user = current_user()
    if not user:
        return redirect(url_for("login"))

    conn = db()
    contacts = conn.execute(
        "SELECT * FROM contacts WHERE user_id=? ORDER BY id DESC", (user["id"],)
    ).fetchall()
    alerts = conn.execute(
        "SELECT * FROM alerts WHERE user_id=? ORDER BY id DESC LIMIT 8", (user["id"],)
    ).fetchall()
    active = conn.execute(
        "SELECT COUNT(*) c FROM alerts WHERE user_id=? AND status='ACTIVE'",
        (user["id"],),
    ).fetchone()["c"]
    reports = conn.execute(
        "SELECT COUNT(*) c FROM incident_reports WHERE user_id=?", (user["id"],)
    ).fetchone()["c"]
    pending = conn.execute(
        """SELECT COUNT(*) c FROM notifications n
           JOIN alerts a ON a.id=n.alert_id
           WHERE a.user_id=? AND n.status='PENDING'""",
        (user["id"],),
    ).fetchone()["c"]
    conn.close()

    return render_template(
        "dashboard.html",
        user=user,
        contacts=contacts,
        alerts=alerts,
        active_alerts=active,
        report_count=reports,
        pending_notifications=pending,
    )


@app.route("/contacts/add", methods=["POST"])
def add_contact():
    user = current_user()
    if not user:
        return redirect(url_for("login"))

    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    relation = request.form.get("relation", "").strip()

    if not name or not phone:
        flash("Contact name and phone are required.", "error")
        return redirect(url_for("dashboard"))

    conn = db()
    conn.execute(
        "INSERT INTO contacts(user_id,name,phone,relation) VALUES(?,?,?,?)",
        (user["id"], name, phone, relation),
    )
    conn.commit()
    conn.close()
    flash("Emergency contact added.", "success")
    return redirect(url_for("dashboard"))


@app.route("/contacts/delete/<int:cid>", methods=["POST"])
def delete_contact(cid):
    user = current_user()
    if not user:
        return jsonify(ok=False), 401
    conn = db()
    conn.execute("DELETE FROM contacts WHERE id=? AND user_id=?", (cid, user["id"]))
    conn.commit()
    conn.close()
    return jsonify(ok=True)


@app.route("/api/sos", methods=["POST"])
def create_sos():
    user = current_user()
    if not user:
        return jsonify(ok=False, error="Login required"), 401

    data = request.get_json(silent=True) or {}
    lat = data.get("latitude")
    lon = data.get("longitude")
    message = (data.get("message") or "Emergency SOS alert").strip()

    conn = db()
    cur = conn.execute(
        "INSERT INTO alerts(user_id,latitude,longitude,message) VALUES(?,?,?,?)",
        (user["id"], lat, lon, message),
    )
    alert_id = cur.lastrowid

    contacts = conn.execute(
        "SELECT * FROM contacts WHERE user_id=?", (user["id"],)
    ).fetchall()

    for contact in contacts:
        conn.execute(
            """INSERT INTO notifications(alert_id,contact_id,phone,action,status,error)
               VALUES(?,?,?,?,?,?)""",
            (alert_id, contact["id"], contact["phone"], "SMS", "PENDING",
             "Notification provider not configured"),
        )

    if lat is not None and lon is not None:
        conn.execute(
            "INSERT INTO locations(alert_id,latitude,longitude,accuracy) VALUES(?,?,?,?)",
            (alert_id, lat, lon, data.get("accuracy")),
        )

    conn.commit()
    conn.close()

    return jsonify(
        ok=True,
        alert_id=alert_id,
        contacts=len(contacts),
        message="SOS recorded successfully. Notifications are queued for configured providers.",
    )


@app.route("/api/alert/<int:alert_id>/resolve", methods=["POST"])
def resolve_alert(alert_id):
    user = current_user()
    if not user:
        return jsonify(ok=False), 401

    conn = db()
    cur = conn.execute(
        "UPDATE alerts SET status='RESOLVED' WHERE id=? AND user_id=?",
        (alert_id, user["id"]),
    )
    conn.commit()
    conn.close()
    return jsonify(ok=cur.rowcount > 0)


@app.route("/api/location", methods=["POST"])
def add_location():
    user = current_user()
    if not user:
        return jsonify(ok=False, error="Login required"), 401

    data = request.get_json(silent=True) or {}
    alert_id = data.get("alert_id")
    lat = data.get("latitude")
    lon = data.get("longitude")

    if not alert_id or lat is None or lon is None:
        return jsonify(ok=False, error="Missing location data"), 400

    conn = db()
    owned = conn.execute(
        "SELECT id FROM alerts WHERE id=? AND user_id=?", (alert_id, user["id"])
    ).fetchone()
    if not owned:
        conn.close()
        return jsonify(ok=False, error="Alert not found"), 404

    conn.execute(
        "INSERT INTO locations(alert_id,latitude,longitude,accuracy) VALUES(?,?,?,?)",
        (alert_id, lat, lon, data.get("accuracy")),
    )
    conn.commit()
    conn.close()
    return jsonify(ok=True)


@app.route("/api/locations/<int:alert_id>")
def get_locations(alert_id):
    user = current_user()
    if not user:
        return jsonify(ok=False), 401

    conn = db()
    owned = conn.execute(
        "SELECT id FROM alerts WHERE id=? AND user_id=?", (alert_id, user["id"])
    ).fetchone()
    if not owned:
        conn.close()
        return jsonify(ok=False, error="Alert not found"), 404

    rows = conn.execute(
        """SELECT latitude,longitude,accuracy,created_at
           FROM locations WHERE alert_id=? ORDER BY id ASC""",
        (alert_id,),
    ).fetchall()
    conn.close()
    return jsonify(ok=True, locations=[dict(r) for r in rows])


@app.route("/api/report", methods=["POST"])
def incident_report():
    user = current_user()
    if not user:
        return jsonify(ok=False, error="Login required"), 401

    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    category = (data.get("category") or "General").strip()

    if not title or not description:
        return jsonify(ok=False, error="Title and description are required"), 400

    conn = db()
    conn.execute(
        """INSERT INTO incident_reports
           (user_id,title,category,description,latitude,longitude)
           VALUES(?,?,?,?,?,?)""",
        (
            user["id"], title, category, description,
            data.get("latitude"), data.get("longitude")
        ),
    )
    conn.commit()
    conn.close()
    return jsonify(ok=True, message="Incident report submitted.")


@app.route("/users")
def users():
    user = current_user()
    if not user:
        return redirect(url_for("login"))

    conn = db()
    rows = conn.execute(
        "SELECT id,name,email,phone,created_at FROM users ORDER BY id DESC"
    ).fetchall()
    conn.close()
    return render_template("users.html", users=rows)


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", "8000"))
    debug = os.environ.get("FLASK_DEBUG", "1").lower() in ("1", "true", "yes")
    print(f"\nSafeAlert is running at: http://127.0.0.1:{port}")
    print("Press CTRL+C to stop.\n")
    app.run(host="0.0.0.0", port=port, debug=debug)
