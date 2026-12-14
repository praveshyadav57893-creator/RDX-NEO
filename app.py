import os, re, shlex, sqlite3, zipfile, subprocess, signal, shutil, psutil, time, datetime, warnings
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_file
from werkzeug.utils import secure_filename
from flask_socketio import SocketIO

warnings.filterwarnings("ignore", category=DeprecationWarning)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
running_procs = {}
start_times = {}
ADMIN_TELEGRAM_URL = "https://t.me/itzrdxking"

BLOCKED_CMD_PATTERNS = [
    r"(^|\s)(cat|head|tail|less|more|nl|tac|base64|xxd|od|strings|cp|mv|rm|chmod|chown|ln|tar|zip|unzip|curl|wget|nc|ncat|socat|ssh|scp|sftp|perl|php|ruby|node|env|printenv|export|set|id|whoami|uname|ps|kill|pkill|killall|mount|umount|dd|mkfs|fdisk|iptables|ufw)(\s|$)",
    r"\.\./",
    r"/app(/|$)",
    r"nehost\.db",
    r"/etc/",
    r"/proc/",
    r"/root/",
    r"/var/",
    r"[;&|`$><]",
]

socketio = SocketIO(cors_allowed_origins="*", async_mode="threading")


def get_db():
    db_path = os.path.join(BASE_DIR, "storage", "nehost.db")
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(os.path.join(BASE_DIR, "storage"), exist_ok=True)
    db = get_db()
    db.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fname TEXT, lname TEXT, username TEXT, email TEXT, password TEXT,
        pfp TEXT DEFAULT 'default.png',
        role TEXT DEFAULT 'free',
        status TEXT DEFAULT 'active',
        server_limit INTEGER DEFAULT 1,
        notifications TEXT DEFAULT ''
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS servers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, name TEXT, folder TEXT,
        status TEXT, startup TEXT, pid INTEGER,
        server_status TEXT DEFAULT 'active'
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, subject TEXT, message TEXT,
        status TEXT DEFAULT 'open', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS admin_settings (
        id INTEGER PRIMARY KEY,
        username TEXT, password TEXT,
        popup_title TEXT, popup_msg TEXT, popup_img TEXT,
        show_popup INTEGER DEFAULT 0,
        maintenance_mode INTEGER DEFAULT 0
    )""")

    cols = [c["name"] for c in db.execute("PRAGMA table_info(admin_settings)").fetchall()]
    if "maintenance_mode" not in cols:
        db.execute("ALTER TABLE admin_settings ADD COLUMN maintenance_mode INTEGER DEFAULT 0")

    if not db.execute("SELECT * FROM admin_settings WHERE id=1").fetchone():
        db.execute(
            'INSERT INTO admin_settings (id, username, password, maintenance_mode) VALUES (1, "neverexits", "1100", 0)'
        )
    db.commit()
    db.close()


def is_safe_path(base_root, target_path):
    real_root = os.path.realpath(base_root)
    real_target = os.path.realpath(target_path)
    return real_target == real_root or real_target.startswith(real_root + os.sep)


def is_blocked_command(cmd):
    low = cmd.strip().lower()
    if not low:
        return True
    for pat in BLOCKED_CMD_PATTERNS:
        if re.search(pat, low):
            return True
    return False


def create_app():
    app = Flask(
        __name__,
        template_folder=os.path.join(BASE_DIR, "templates"),
        static_folder=os.path.join(BASE_DIR, "static"),
    )
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "rdx_king_host_secure_key_9921")
    app.config["BASE_STORAGE"] = os.path.join(BASE_DIR, "storage", "instances")
    app.config["UPLOAD_FOLDER"] = os.path.join(BASE_DIR, "static", "uploads")
    app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

    os.makedirs(app.config["BASE_STORAGE"], exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    init_db()
    socketio.init_app(app)

    def render_page(template_name, **ctx):
        try:
            return render_template(template_name, **ctx)
        except Exception:
            target_base = os.path.basename(template_name)
            for root_dir, _, files in os.walk(BASE_DIR):
                if target_base in files:
                    full_file = os.path.join(root_dir, target_base)
                    with open(full_file, "r", encoding="utf-8", errors="ignore") as f:
                        return app.jinja_env.from_string(f.read()).render(**ctx)

            zip_path = os.path.join(BASE_DIR, "nehost.zip")
            if os.path.exists(zip_path) and zipfile.is_zipfile(zip_path):
                with zipfile.ZipFile(zip_path, "r") as zf:
                    for member in zf.namelist():
                        if member.endswith("/" + target_base) or member == target_base:
                            content = zf.read(member).decode("utf-8", errors="ignore")
                            return app.jinja_env.from_string(content).render(**ctx)
            raise

    def can_access_folder(folder):
        if session.get("admin_logged"):
            return True
        uid = session.get("user_id")
        if not uid:
            return False
        db = get_db()
        row = db.execute("SELECT id FROM servers WHERE folder=? AND user_id=?", (folder, uid)).fetchone()
        db.close()
        return bool(row)

    def get_precise_uptime(start_timestamp):
        if not start_timestamp:
            return "Offline"
        diff = int(time.time() - start_timestamp)
        months, rem = divmod(diff, 2592000)
        days, rem = divmod(rem, 84600)
        hours, rem = divmod(rem, 3600)
        minutes, _ = divmod(rem, 60)
        parts = []
        if months > 0:
            parts.append(f"{months}mo")
        if days > 0:
            parts.append(f"{days}d")
        if hours > 0:
            parts.append(f"{hours}h")
        parts.append(f"{minutes}m")
        return " ".join(parts)

    def is_server_online(folder, saved_pid):
        if folder in running_procs and running_procs[folder].poll() is None:
            return True
        if saved_pid and psutil.pid_exists(saved_pid):
            try:
                p = psutil.Process(saved_pid)
                if p.is_running() and p.status() != psutil.STATUS_ZOMBIE:
                    return True
            except Exception:
                pass
        return False

    def is_maintenance_on():
        db = get_db()
        row = db.execute("SELECT maintenance_mode FROM admin_settings WHERE id=1").fetchone()
        db.close()
        return bool(row and row["maintenance_mode"] == 1)

    @app.before_request
    def check_maintenance():
        if session.get("admin_logged"):
            return None
        if not is_maintenance_on():
            return None

        if request.path == "/signup":
            msg = "Abhi RDX KING maintenance mode chal raha hai. Naya account create karna band hai."
            if request.method == "POST":
                return jsonify({
                    "status": "maintenance",
                    "msg": msg,
                    "contact_url": ADMIN_TELEGRAM_URL,
                }), 503
            return render_page(
                "web/signup.html",
                maintenance_mode=True,
                maintenance_msg=msg,
                contact_url=ADMIN_TELEGRAM_URL,
            ), 503

        if request.path == "/login":
            msg = "Abhi RDX KING maintenance mode chal raha hai. Login abhi band hai."
            if request.method == "POST":
                return jsonify({
                    "status": "maintenance",
                    "msg": msg,
                    "contact_url": ADMIN_TELEGRAM_URL,
                }), 503
            return render_page(
                "web/login.html",
                maintenance_mode=True,
                maintenance_msg=msg,
                contact_url=ADMIN_TELEGRAM_URL,
            ), 503

        return None

    @app.route("/")
    def home():
        tpl_path = os.path.join(BASE_DIR, "templates", "index.html")
        if os.path.exists(tpl_path):
            return render_template("index.html")
        root_index = os.path.join(BASE_DIR, "index.html")
        if os.path.exists(root_index):
            with open(root_index, "r", encoding="utf-8", errors="ignore") as f:
                return f.read(), 200
        return "RDX KING HOST is running", 200

    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        if not session.get("admin_logged") and is_maintenance_on():
            msg = "Abhi RDX KING maintenance mode chal raha hai. Naya account create karna band hai."
            if request.method == "POST":
                return jsonify({
                    "status": "maintenance",
                    "msg": msg,
                    "contact_url": ADMIN_TELEGRAM_URL,
                }), 503
            return render_page(
                "web/signup.html",
                maintenance_mode=True,
                maintenance_msg=msg,
                contact_url=ADMIN_TELEGRAM_URL,
            ), 503

        if request.method == "POST":
            fname = (request.form.get("fname") or "").strip()
            lname = (request.form.get("lname") or "").strip()
            username = (request.form.get("username") or "").strip()
            email = (request.form.get("email") or "").strip().lower()
            pwd = request.form.get("password") or ""
            cpwd = request.form.get("confirm_password") or ""
            pfp = request.files.get("pfp")

            if pwd != cpwd:
                return jsonify({"status": "error", "msg": "Passwords do not match!"}), 400

            db = get_db()
            existing_user = db.execute(
                "SELECT id FROM users WHERE LOWER(email)=? OR LOWER(username)=?",
                (email, username.lower()),
            ).fetchone()
            if existing_user:
                db.close()
                return jsonify({"status": "error", "msg": "Email or Username already taken!"}), 400

            pfp_name = "default.png"
            if pfp and pfp.filename:
                pfp_name = secure_filename(pfp.filename) or "default.png"
                pfp.save(os.path.join(app.config["UPLOAD_FOLDER"], pfp_name))

            db.execute(
                """INSERT INTO users
                (fname, lname, username, email, password, pfp, server_limit, role, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (fname, lname, username, email, pwd, pfp_name, 1, "free", "active"),
            )
            db.commit()
            db.close()
            return jsonify({"status": "success", "url": url_for("login")})

        return render_page(
            "web/signup.html",
            maintenance_mode=False,
            maintenance_msg="",
            contact_url=ADMIN_TELEGRAM_URL,
        )

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if not session.get("admin_logged") and is_maintenance_on():
            msg = "Abhi RDX KING maintenance mode chal raha hai. Login abhi band hai."
            if request.method == "POST":
                return jsonify({
                    "status": "maintenance",
                    "msg": msg,
                    "contact_url": ADMIN_TELEGRAM_URL,
                }), 503
            return render_page(
                "web/login.html",
                maintenance_mode=True,
                maintenance_msg=msg,
                contact_url=ADMIN_TELEGRAM_URL,
            ), 503

        if request.method == "POST":
            data = request.get_json(silent=True) or {}
            identifier = (
                request.form.get("email")
                or request.form.get("username")
                or data.get("email")
                or data.get("username")
                or ""
            ).strip().lower()
            pwd = request.form.get("password") or data.get("password") or ""

            db = get_db()
            user = db.execute(
                "SELECT * FROM users WHERE (LOWER(email)=? OR LOWER(username)=?) AND password=?",
                (identifier, identifier, pwd),
            ).fetchone()
            db.close()

            if user:
                if user["status"] == "banned":
                    return jsonify({
                        "status": "banned",
                        "msg": "Your account is suspended!",
                        "contact_url": ADMIN_TELEGRAM_URL,
                    }), 403
                session["user_id"] = user["id"]
                return jsonify({"status": "success", "url": url_for("dashboard")}), 200
            return jsonify({"status": "error", "msg": "Invalid credentials!"}), 401

        return render_page(
            "web/login.html",
            maintenance_mode=False,
            maintenance_msg="",
            contact_url=ADMIN_TELEGRAM_URL,
        )

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/dashboard")
    def dashboard():
        if "user_id" not in session:
            return redirect(url_for("login"))
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
        db.close()
        if not user or user["status"] != "active":
            session.clear()
            return redirect(url_for("login"))
        return render_page("web/dashboard.html", user=user)

    @app.route("/ticket/create", methods=["POST"])
    def create_ticket():
        if "user_id" not in session:
            return jsonify({"status": "error"}), 401
        d = request.json or {}
        db = get_db()
        db.execute(
            "INSERT INTO tickets (user_id, subject, message) VALUES (?,?,?)",
            (session["user_id"], d.get("subject", ""), d.get("message", "")),
        )
        db.commit()
        db.close()
        return jsonify({"status": "success"})

    @app.route("/api/announcement")
    def get_announcement():
        db = get_db()
        conf = db.execute(
            "SELECT popup_title, popup_msg, popup_img, show_popup, maintenance_mode FROM admin_settings WHERE id=1"
        ).fetchone()
        db.close()
        return jsonify(dict(conf) if conf else {})

    @app.route("/admin-login", methods=["GET", "POST"])
    def admin_login():
        if request.method == "POST":
            user = (request.form.get("username") or "").strip()
            pwd = request.form.get("password") or ""
            db = get_db()
            admin = db.execute(
                "SELECT * FROM admin_settings WHERE username=? AND password=?", (user, pwd)
            ).fetchone()
            db.close()
            if admin:
                session["admin_logged"] = True
                return redirect(url_for("admin_panel"))
            return render_page("web/admin_login.html", error=True)
        return render_page("web/admin_login.html")

    @app.route("/admin/panel")
    def admin_panel():
        if not session.get("admin_logged"):
            return redirect(url_for("admin_login"))
        return render_page("web/admin_panel.html")

    @app.route("/admin/change-credentials", methods=["POST"])
    def admin_change_credentials():
        if not session.get("admin_logged"):
            return jsonify({"status": "error", "msg": "Unauthorized"}), 401
        d = request.json or {}
        new_user = (d.get("username") or "").strip()
        new_pass = d.get("password") or ""
        if not new_user or not new_pass:
            return jsonify({"status": "error", "msg": "Username aur Password dono zaroori hain!"}), 400
        db = get_db()
        db.execute("UPDATE admin_settings SET username=?, password=? WHERE id=1", (new_user, new_pass))
        db.commit()
        db.close()
        return jsonify({"status": "success", "msg": "RDX KING Admin username aur password update ho gaye!"})

    @app.route("/admin/stats")
    def admin_stats():
        if not session.get("admin_logged"):
            return jsonify({}), 401
        db = get_db()
        users = db.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
        maint_row = db.execute("SELECT maintenance_mode FROM admin_settings WHERE id=1").fetchone()
        user_list = []
        total_cpu = psutil.cpu_percent()
        total_ram = psutil.virtual_memory().percent
        total_servers = 0
        active_nodes = 0

        for u in users:
            srvs = db.execute("SELECT * FROM servers WHERE user_id=?", (u["id"],)).fetchall()
            active_srvs = sum(1 for s in srvs if is_server_online(s["folder"], s["pid"]))
            total_servers += len(srvs)
            active_nodes += active_srvs
            user_list.append({
                "id": u["id"],
                "fname": u["fname"],
                "lname": u["lname"],
                "username": u["username"],
                "email": u["email"],
                "password": u["password"],
                "srv_count": len(srvs),
                "active_srvs": active_srvs,
                "status": u["status"],
                "role": u["role"],
                "server_limit": u["server_limit"],
                "notifications": u["notifications"] or "",
            })
        db.close()
        return jsonify({
            "users": user_list,
            "total_servers": total_servers,
            "active_nodes": active_nodes,
            "maintenance_mode": bool(maint_row and maint_row["maintenance_mode"] == 1),
            "sys_cpu": f"{total_cpu}%",
            "sys_ram": f"{total_ram}%",
        })

    @app.route("/admin/all-servers")
    def admin_all_servers():
        if not session.get("admin_logged"):
            return jsonify({"servers": []}), 401
        db = get_db()
        rows = db.execute("""
            SELECT
                s.id AS server_id,
                s.user_id,
                s.name AS server_name,
                s.folder,
                s.status AS db_status,
                s.startup,
                s.pid,
                s.server_status,
                u.fname,
                u.lname,
                u.username,
                u.email,
                u.password,
                u.role AS user_role,
                u.status AS user_status,
                u.server_limit
            FROM servers s
            LEFT JOIN users u ON s.user_id = u.id
            ORDER BY s.id DESC
        """).fetchall()
        db.close()

        result = []
        for r in rows:
            folder = r["folder"]
            pid = r["pid"]
            online = is_server_online(folder, pid)
            uptime = (
                get_precise_uptime(start_times.get(folder))
                if online and folder in start_times
                else ("Online" if online else "Offline")
            )
            cpu, ram = "0%", "0MB"
            if online:
                try:
                    p_pid = running_procs[folder].pid if folder in running_procs else pid
                    proc = psutil.Process(p_pid)
                    cpu = f"{proc.cpu_percent(interval=None)}%"
                    ram = f"{proc.memory_info().rss / (1024 * 1024):.1f}MB"
                except Exception:
                    pass

            owner_name = f"{r['fname'] or ''} {r['lname'] or ''}".strip() or "Unknown User"
            result.append({
                "server_id": r["server_id"],
                "user_id": r["user_id"],
                "name": r["server_name"],
                "folder": folder,
                "startup": r["startup"] or "main.py",
                "pid": pid,
                "status": r["server_status"] or "active",
                "online": online,
                "uptime": uptime,
                "cpu": cpu,
                "ram": ram,
                "owner_name": owner_name,
                "username": r["username"] or "-",
                "email": r["email"] or "-",
                "password": r["password"] or "-",
                "user_role": r["user_role"] or "free",
                "user_status": r["user_status"] or "active",
                "server_limit": r["server_limit"] if r["server_limit"] is not None else 1,
            })
        return jsonify({"servers": result})

    @app.route("/admin/user/update", methods=["POST"])
    def update_user():
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        d = request.json or {}
        db = get_db()
        email = (d.get("email") or "").strip().lower()
        uid = d.get("user_id")

        if email:
            existing = db.execute("SELECT id, role, status, server_limit FROM users WHERE LOWER(email)=?", (email,)).fetchone()
        else:
            existing = db.execute("SELECT id, role, status, server_limit FROM users WHERE id=?", (uid,)).fetchone()

        if not existing:
            db.close()
            return jsonify({"status": "error", "msg": "User not found!"}), 404

        new_limit = (
            int(d["limit"])
            if "limit" in d and d["limit"] is not None and str(d["limit"]).strip() != ""
            else existing["server_limit"]
        )
        new_role = d.get("role", existing["role"])
        new_status = d.get("status", existing["status"])

        db.execute(
            "UPDATE users SET role=?, status=?, server_limit=? WHERE id=?",
            (new_role, new_status, new_limit, existing["id"]),
        )
        db.commit()
        db.close()
        return jsonify({"status": "success", "msg": f"Updated limit to {new_limit}"})

    @app.route("/admin/maintenance", methods=["POST"])
    def toggle_maintenance():
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        d = request.json or {}
        enabled = 1 if d.get("enabled") else 0
        db = get_db()
        db.execute("UPDATE admin_settings SET maintenance_mode=? WHERE id=1", (enabled,))
        db.commit()
        db.close()
        return jsonify({"status": "success", "maintenance_mode": bool(enabled)})

    @app.route("/admin/set-popup", methods=["POST"])
    def set_popup():
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        title, msg, show = request.form.get("title"), request.form.get("msg"), request.form.get("show")
        img = request.files.get("image")
        db = get_db()
        old_data = db.execute("SELECT popup_img FROM admin_settings WHERE id=1").fetchone()
        img_name = old_data["popup_img"] if old_data else None
        if img and img.filename:
            img_name = secure_filename(img.filename)
            img.save(os.path.join(app.config["UPLOAD_FOLDER"], img_name))
        db.execute(
            "UPDATE admin_settings SET popup_title=?, popup_msg=?, popup_img=?, show_popup=? WHERE id=1",
            (title, msg, img_name, 1 if show == "true" else 0),
        )
        db.commit()
        db.close()
        return jsonify({"status": "success"})

    @app.route("/admin/send-warning", methods=["POST"])
    def send_warning():
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        d = request.json or {}
        db = get_db()
        db.execute("UPDATE users SET notifications=? WHERE id=?", (d.get("message", ""), d.get("user_id")))
        db.commit()
        db.close()
        return jsonify({"status": "success"})

    @app.route("/admin/login-as/<int:uid>")
    def login_as(uid):
        if not session.get("admin_logged"):
            return redirect(url_for("admin_login"))
        session["user_id"] = uid
        return redirect(url_for("dashboard"))

    @app.route("/admin/manage-user/<int:uid>")
    def admin_manage_user_servers(uid):
        if not session.get("admin_logged"):
            return redirect(url_for("admin_login"))
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        rows = db.execute("SELECT * FROM servers WHERE user_id=?", (uid,)).fetchall()
        db.close()
        servers = [
            {
                "id": r["id"],
                "name": r["name"],
                "folder": r["folder"],
                "online": is_server_online(r["folder"], r["pid"]),
                "status": r["server_status"],
            }
            for r in rows
        ]
        return render_page("web/admin_manage_user.html", user=user, servers=servers)

    @app.route("/admin/suspend-server/<int:sid>", methods=["POST"])
    def admin_suspend_server(sid):
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        status = (request.json or {}).get("status")
        db = get_db()
        db.execute("UPDATE servers SET server_status=? WHERE id=?", (status, sid))
        db.commit()
        db.close()
        return jsonify({"status": "success"})

    @app.route("/admin/delete-server/<int:sid>", methods=["POST"])
    def admin_delete_server(sid):
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        db = get_db()
        srv = db.execute("SELECT folder FROM servers WHERE id=?", (sid,)).fetchone()
        if srv:
            folder = srv["folder"]
            if folder in running_procs:
                try:
                    os.killpg(os.getpgid(running_procs[folder].pid), signal.SIGKILL)
                except Exception:
                    pass
                del running_procs[folder]
            db.execute("DELETE FROM servers WHERE id=?", (sid,))
            db.commit()
            path = os.path.join(app.config["BASE_STORAGE"], folder)
            if is_safe_path(app.config["BASE_STORAGE"], path) and os.path.exists(path):
                shutil.rmtree(path)
            db.close()
            return jsonify({"status": "deleted"})
        db.close()
        return jsonify({"status": "error", "msg": "Server not found"})

    @app.route("/admin/create-user", methods=["POST"])
    def admin_create_user():
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        d = request.json or {}
        email = (d.get("email") or "").strip().lower()
        username = (d.get("username") or (email.split("@")[0] if "@" in email else email)).strip()
        db = get_db()
        db.execute(
            "INSERT INTO users (fname, username, email, password, server_limit, role, status) VALUES (?,?,?,?,?,?,?)",
            (d.get("name", "User"), username, email, d.get("pass", "123456"), int(d.get("limit", 1)), d.get("role", "free"), "active"),
        )
        db.commit()
        db.close()
        return jsonify({"status": "success"})

    @app.route("/admin/delete-user/<int:uid>", methods=["POST"])
    def delete_user(uid):
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        db = get_db()
        srvs = db.execute("SELECT folder FROM servers WHERE user_id=?", (uid,)).fetchall()
        for s in srvs:
            if s["folder"] in running_procs:
                try:
                    os.killpg(os.getpgid(running_procs[s["folder"]].pid), signal.SIGKILL)
                except Exception:
                    pass
                del running_procs[s["folder"]]
            path = os.path.join(app.config["BASE_STORAGE"], s["folder"])
            if is_safe_path(app.config["BASE_STORAGE"], path) and os.path.exists(path):
                shutil.rmtree(path)
        db.execute("DELETE FROM servers WHERE user_id=?", (uid,))
        db.execute("DELETE FROM users WHERE id=?", (uid,))
        db.commit()
        db.close()
        return jsonify({"status": "deleted"})

    @app.route("/admin/tickets")
    def admin_tickets():
        if not session.get("admin_logged"):
            return jsonify({"tickets": []}), 401
        db = get_db()
        rows = db.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()
        db.close()
        return jsonify({"tickets": [dict(r) for r in rows]})

    @app.route("/admin/files/<folder>")
    def admin_browse_files(folder):
        if not session.get("admin_logged"):
            return redirect(url_for("admin_login"))
        return render_page("web/dashboard.html", user={"fname": "Admin"}, is_admin_view=True, admin_folder=folder)

    @app.route("/files/list/<folder>")
    def flist(folder):
        if not can_access_folder(folder):
            return jsonify([]), 403
        sub_path = request.args.get("path", "")
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        full_path = os.path.join(inst_root, sub_path)
        if not is_safe_path(inst_root, full_path) or not os.path.exists(full_path):
            return jsonify([])
        return jsonify([
            {
                "name": f,
                "is_dir": os.path.isdir(os.path.join(full_path, f)),
                "is_zip": f.lower().endswith(".zip"),
                "rel_path": os.path.join(sub_path, f),
            }
            for f in sorted(os.listdir(full_path))
            if f != "console.log"
        ])

    @app.route("/files/read/<folder>")
    @app.route("/files/content/<folder>/<name>")
    def fcontent(folder, name=None):
        if not can_access_folder(folder):
            return jsonify({"content": "Access Denied"}), 403
        file_name = name or request.args.get("name", "")
        sub_path = request.args.get("path", "")
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        p = os.path.join(inst_root, sub_path, file_name)
        if not is_safe_path(inst_root, p) or not os.path.isfile(p):
            return jsonify({"content": "Access Denied"}), 403
        try:
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                return jsonify({"content": f.read()})
        except Exception:
            return jsonify({"content": "Error reading file"})

    @app.route("/files/save/<folder>", methods=["POST"])
    @app.route("/files/save/<folder>/<name>", methods=["POST"])
    def fsave(folder, name=None):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        d = request.json or {}
        file_name = name or d.get("name", "")
        sub_path = d.get("path", request.args.get("path", ""))
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        p = os.path.join(inst_root, sub_path, file_name)
        if not is_safe_path(inst_root, p) or os.path.basename(p) == "console.log":
            return jsonify({"status": "error"}), 403
        try:
            with open(p, "w", encoding="utf-8") as f:
                f.write(d.get("content", ""))
            return jsonify({"status": "saved"})
        except Exception:
            return jsonify({"status": "error"})

    @app.route("/files/delete-bulk/<folder>", methods=["POST"])
    def delete_bulk(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        d = request.json or {}
        sub_path, names = d.get("path", ""), d.get("names", [])
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        base = os.path.join(inst_root, sub_path)
        if not is_safe_path(inst_root, base):
            return jsonify({"status": "error"}), 403
        if not names and os.path.exists(base):
            names = [f for f in os.listdir(base) if f != "console.log"]
        for name in names:
            if not name or name == "console.log":
                continue
            p = os.path.join(base, name)
            if not is_safe_path(inst_root, p) or os.path.realpath(p) == os.path.realpath(inst_root):
                continue
            try:
                if os.path.isdir(p):
                    shutil.rmtree(p)
                elif os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass
        return jsonify({"status": "ok"})

    @app.route("/files/create-file/<folder>", methods=["POST"])
    def create_file(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        d = request.json or {}
        clean_name = secure_filename(d.get("name") or "")
        if not clean_name:
            return jsonify({"status": "error"}), 400
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        p = os.path.join(inst_root, d.get("path", ""), clean_name)
        if not is_safe_path(inst_root, p):
            return jsonify({"status": "error"}), 403
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write("")
        return jsonify({"status": "success"})

    @app.route("/files/create-folder/<folder>", methods=["POST"])
    def create_folder(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        d = request.json or {}
        clean_name = secure_filename(d.get("name") or "")
        if not clean_name:
            return jsonify({"status": "error"}), 400
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        p = os.path.join(inst_root, d.get("path", ""), clean_name)
        if not is_safe_path(inst_root, p):
            return jsonify({"status": "error"}), 403
        os.makedirs(p, exist_ok=True)
        return jsonify({"status": "success"})

    @app.route("/files/upload/<folder>", methods=["POST"])
    def upload_file(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        sub_path = request.form.get("path", "")
        file = request.files.get("file")
        if not file or not file.filename:
            return jsonify({"status": "error"}), 400
        clean_name = secure_filename(file.filename)
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        dest = os.path.join(inst_root, sub_path)
        target = os.path.join(dest, clean_name)
        if not is_safe_path(inst_root, target):
            return jsonify({"status": "error"}), 403
        os.makedirs(dest, exist_ok=True)
        file.save(target)
        return jsonify({"status": "success"})

    @app.route("/files/rename/<folder>", methods=["POST"])
    def rename_file(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        d = request.json or {}
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        base = os.path.join(inst_root, d.get("path", ""))
        old_p = os.path.join(base, secure_filename(d.get("old") or ""))
        new_p = os.path.join(base, secure_filename(d.get("new") or ""))
        if not is_safe_path(inst_root, old_p) or not is_safe_path(inst_root, new_p):
            return jsonify({"status": "error"}), 403
        if os.path.exists(old_p):
            os.rename(old_p, new_p)
        return jsonify({"status": "success"})

    @app.route("/files/download/<folder>/<name>")
    def download_file(folder, name):
        if not can_access_folder(folder):
            return "Access Denied", 403
        sub_path = request.args.get("path", "")
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        p = os.path.join(inst_root, sub_path, secure_filename(name))
        if not is_safe_path(inst_root, p) or not os.path.isfile(p):
            return "Access Denied", 403
        return send_file(p, as_attachment=True)

    @app.route("/files/unzip/<folder>", methods=["POST"])
    def unzip_file(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        d = request.json or {}
        zip_name = secure_filename(d.get("name") or "")
        sub_path = d.get("path", "")
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        base = os.path.join(inst_root, sub_path)
        zip_path = os.path.join(base, zip_name)
        if not is_safe_path(inst_root, zip_path) or not os.path.exists(zip_path) or not zipfile.is_zipfile(zip_path):
            return jsonify({"status": "error", "msg": "Invalid zip file"})
        try:
            with zipfile.ZipFile(zip_path, "r") as z:
                for member in z.namelist():
                    out_p = os.path.join(base, member)
                    if not is_safe_path(inst_root, out_p):
                        return jsonify({"status": "error", "msg": "Unsafe zip path blocked"})
                z.extractall(base)
            return jsonify({"status": "success"})
        except Exception as e:
            return jsonify({"status": "error", "msg": str(e)})

    @app.route("/server/command/<folder>", methods=["POST"])
    def server_command(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error", "msg": "Unauthorized"}), 403
        d = request.json or {}
        cmd = (d.get("command") or "").strip()
        path = os.path.join(app.config["BASE_STORAGE"], folder)
        os.makedirs(path, exist_ok=True)
        log_file_path = os.path.join(path, "console.log")
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if is_blocked_command(cmd):
            with open(log_file_path, "a") as f_log:
                f_log.write(f"\n[{now}] 🛡️ Blocked unsafe command: {cmd}\n")
            return jsonify({"status": "blocked", "msg": "Command blocked for security"})

        try:
            args = shlex.split(cmd)
        except Exception:
            return jsonify({"status": "error", "msg": "Invalid command syntax"})

        if not args or args[0] not in ("pip", "ls", "pwd", "echo", "python3"):
            with open(log_file_path, "a") as f_log:
                f_log.write(f"\n[{now}] 🛡️ Command not allowed: {cmd}\n")
            return jsonify({"status": "blocked", "msg": "Only safe commands (pip, ls, pwd, echo, python3) allowed"})

        if any(a.startswith("/") or ".." in a for a in args[1:]):
            return jsonify({"status": "blocked", "msg": "Unsafe path argument blocked"})

        with open(log_file_path, "a") as f_log:
            f_log.write(f"\n[{now}] $ {cmd}\n")
            f_log.flush()
            subprocess.Popen(args, cwd=path, stdout=f_log, stderr=f_log)
        return jsonify({"status": "ok"})

    @app.route("/server/action/<folder>/<act>", methods=["POST"])
    def server_action(folder, act):
        if not can_access_folder(folder):
            return jsonify({"status": "error", "msg": "Unauthorized"}), 403
        db = get_db()
        srv_data = db.execute("SELECT server_status, pid, startup FROM servers WHERE folder=?", (folder,)).fetchone()
        if srv_data and srv_data["server_status"] == "suspended" and not session.get("admin_logged"):
            db.close()
            return jsonify({"status": "error", "msg": "This server is suspended by Admin."})

        path = os.path.join(app.config["BASE_STORAGE"], folder)
        os.makedirs(path, exist_ok=True)
        log_file_path = os.path.join(path, "console.log")
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if act in ["start", "restart"]:
            old_pid = srv_data["pid"] if srv_data else None
            if folder in running_procs or (old_pid and psutil.pid_exists(old_pid)):
                try:
                    t_pid = running_procs[folder].pid if folder in running_procs else old_pid
                    os.killpg(os.getpgid(t_pid), signal.SIGKILL)
                except Exception:
                    pass
            startup_file = secure_filename(srv_data["startup"] if srv_data and srv_data["startup"] else "main.py") or "main.py"
            with open(log_file_path, "a") as f_log:
                f_log.write(f"\n[{now}] 🚀 Instance {act.upper()}ED Successfully\n")
                f_log.flush()
                proc = subprocess.Popen(
                    ["python3", startup_file], cwd=path, stdout=f_log, stderr=f_log, preexec_fn=os.setsid
                )
            running_procs[folder], start_times[folder] = proc, time.time()
            db.execute("UPDATE servers SET pid=? WHERE folder=?", (proc.pid, folder))
            db.commit()
            db.close()
            return jsonify({"status": "started"})

        if act == "stop":
            t_pid = running_procs[folder].pid if folder in running_procs else (srv_data["pid"] if srv_data else None)
            if t_pid:
                try:
                    os.killpg(os.getpgid(t_pid), signal.SIGKILL)
                except Exception:
                    pass
            if folder in running_procs:
                del running_procs[folder]
            db.execute("UPDATE servers SET pid=NULL WHERE folder=?", (folder,))
            db.commit()
            db.close()
            with open(log_file_path, "a") as f:
                f.write(f"\n[{now}] 🛑 Instance STOPPED\n")
            return jsonify({"status": "stopped"})

        db.close()
        return jsonify({"status": "ok"})

    @app.route("/server/log/<folder>")
    def server_log(folder):
        if not can_access_folder(folder):
            return jsonify({"log": "Access denied", "online": False, "uptime": "Offline"}), 403
        db = get_db()
        row = db.execute("SELECT pid FROM servers WHERE folder=?", (folder,)).fetchone()
        db.close()
        saved_pid = row["pid"] if row else None
        online = is_server_online(folder, saved_pid)
        uptime = (
            get_precise_uptime(start_times.get(folder))
            if online and folder in start_times
            else ("Online" if online else "Offline")
        )
        path = os.path.join(app.config["BASE_STORAGE"], folder, "console.log")
        log_text = "Waiting for logs..."
        if os.path.exists(path):
            with open(path, "r", errors="ignore") as f:
                log_text = f.read()[-5000:]
        return jsonify({"log": log_text, "online": online, "uptime": uptime})

    @app.route("/server/delete/<folder>", methods=["POST"])
    def delete_server(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error", "msg": "Unauthorized"}), 403
        db = get_db()
        srv_data = db.execute("SELECT server_status, pid FROM servers WHERE folder=?", (folder,)).fetchone()
        if not srv_data:
            db.close()
            return jsonify({"status": "error", "msg": "Server not found"}), 404
        if srv_data["server_status"] == "suspended" and not session.get("admin_logged"):
            db.close()
            return jsonify({"status": "error", "msg": "Suspended servers cannot be deleted!"})

        t_pid = running_procs[folder].pid if folder in running_procs else srv_data["pid"]
        if t_pid:
            try:
                os.killpg(os.getpgid(t_pid), signal.SIGKILL)
            except Exception:
                pass
        if folder in running_procs:
            del running_procs[folder]
        db.execute("DELETE FROM servers WHERE folder=?", (folder,))
        db.commit()
        db.close()

        path = os.path.join(app.config["BASE_STORAGE"], folder)
        if is_safe_path(app.config["BASE_STORAGE"], path) and os.path.exists(path):
            shutil.rmtree(path)
        return jsonify({"status": "deleted"})

    @app.route("/servers")
    def list_servers():
        if "user_id" not in session:
            return jsonify({"servers": [], "server_limit": 1})
        db = get_db()
        user = db.execute("SELECT server_limit FROM users WHERE id=?", (session["user_id"],)).fetchone()
        rows = db.execute("SELECT * FROM servers WHERE user_id=?", (session["user_id"],)).fetchall()
        db.close()
        srvs = []
        for r in rows:
            f, saved_pid = r["folder"], r["pid"]
            online = is_server_online(f, saved_pid)
            uptime = (
                get_precise_uptime(start_times.get(f))
                if online and f in start_times
                else ("Online" if online else "Offline")
            )
            cpu, ram = "0%", "0MB"
            if online:
                try:
                    p_pid = running_procs[f].pid if f in running_procs else saved_pid
                    process = psutil.Process(p_pid)
                    cpu, ram = (
                        f"{process.cpu_percent(interval=None)}%",
                        f"{process.memory_info().rss / (1024 * 1024):.1f}MB",
                    )
                except Exception:
                    pass
            srvs.append({
                "name": r["name"],
                "folder": f,
                "online": online,
                "startup": r["startup"],
                "uptime": uptime,
                "cpu": cpu,
                "ram": ram,
                "status": r["server_status"],
            })
        return jsonify({"servers": srvs, "server_limit": user["server_limit"] if user else 1})

    @app.route("/add", methods=["POST"])
    def add_srv():
        if "user_id" not in session:
            return jsonify({"status": "error", "msg": "Please login first"}), 401
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
        count = db.execute("SELECT COUNT(*) as count FROM servers WHERE user_id=?", (session["user_id"],)).fetchone()["count"]
        if count >= user["server_limit"]:
            db.close()
            return jsonify({"status": "error", "msg": f"Limit Reached ({count}/{user['server_limit']}). Ask RDX KING admin to increase via Gmail."})
        name = (request.json or {}).get("name") or "server"
        safe_base = secure_filename(name).lower() or "srv"
        folder = safe_base + "_" + str(int(time.time()))
        db.execute(
            "INSERT INTO servers (user_id, name, folder, status, startup) VALUES (?,?,?,?,?)",
            (session["user_id"], name, folder, "Offline", "main.py"),
        )
        db.commit()
        db.close()
        os.makedirs(os.path.join(app.config["BASE_STORAGE"], folder), exist_ok=True)
        return jsonify({"status": "success"})

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 3000))
    socketio.run(app, host="0.0.0.0", port=port, allow_unsafe_werkzeug=True)
