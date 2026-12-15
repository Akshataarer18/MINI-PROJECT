# SYNCGUARD BACKEND GUIDE
# Flask routes, database helpers, authentication, document permissions,
# templates, activity history, session management, presence and chat are handled here.
# Read the FUNCTION GUIDE comments above each function before changing its logic.

import os, sqlite3, secrets
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, jsonify
from flask_socketio import SocketIO, join_room, emit  # pyright: ignore[reportMissingImports]
from werkzeug.security import generate_password_hash, check_password_hash
import bleach
from zoneinfo import ZoneInfo

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "syncguard.db")
SESSION_MINUTES = int(os.environ.get("SESSION_MINUTES", "15"))
app = Flask(__name__)
# Real-time collaboration server
socketio = SocketIO(
    app,
    cors_allowed_origins=None,
    async_mode="threading"
)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
                  PERMANENT_SESSION_LIFETIME=timedelta(minutes=SESSION_MINUTES))

ALLOWED_TAGS = set(bleach.sanitizer.ALLOWED_TAGS) | {
    "p","div","span","br","hr","h1","h2","h3","h4","ul","ol","li",
    "strong","em","u","s","blockquote","pre","code","table","thead",
    "tbody","tr","th","td","a","img","font","sub","sup"
}
ALLOWED_ATTRIBUTES = {
    "*": ["style","class"],
    "a": ["href","title","target","rel"],
    "img": ["src","alt","width","height"],
    "td": ["colspan","rowspan"],
    "th": ["colspan","rowspan"]
}
ALLOWED_PROTOCOLS = ["http","https","mailto","data"]

# FUNCTION GUIDE: Sanitize editor HTML before it is stored, reducing the risk of unsafe markup.
def clean_html(value):
    return bleach.clean(value or "", tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES,
                        protocols=ALLOWED_PROTOCOLS, strip=True)

# Built-in document templates. The HTML is intentionally simple so users can
# freely edit, remove, or add sections in the existing Quill editor.
DOCUMENT_TEMPLATES = {
    "blank": {
        "name": "Blank document",
        "description": "A clean page with no predefined sections.",
        "category": "Basic",
        "content": "<h1></h1><p></p>",
        "sections": ["Free-form page"],
    },
    "meeting": {
        "name": "Meeting minutes",
        "description": "Record attendees, discussion points, decisions and actions.",
        "category": "Business",
        "content": "<h1>Meeting Minutes</h1><p><strong>Date:</strong> Add date</p><p><strong>Time:</strong> Add time</p><p><strong>Meeting owner:</strong> Add name</p><h2>Attendees</h2><ul><li>Add attendee name</li></ul><h2>Agenda</h2><ol><li>Add agenda item</li></ol><h2>Discussion Notes</h2><p>Write the key points discussed...</p><h2>Decisions Made</h2><ul><li>Add decision</li></ul><h2>Action Items</h2><table><tbody><tr><th>Task</th><th>Assigned to</th><th>Due date</th></tr><tr><td>Add task</td><td>Name</td><td>Date</td></tr></tbody></table>",
        "sections": ["Meeting details", "Attendees", "Agenda", "Discussion notes", "Decisions", "Action items"],
    },
    "project": {
        "name": "Project report",
        "description": "A structured report for academic or software projects.",
        "category": "Academic",
        "content": "<h1>Project Report</h1><p><strong>Project name:</strong> Add project name</p><p><strong>Prepared by:</strong> Add name</p><p><strong>Date:</strong> Add date</p><h2>1. Abstract</h2><p>Summarize the project in a few sentences...</p><h2>2. Introduction</h2><p>Introduce the problem and background...</p><h2>3. Objectives</h2><ul><li>Add objective</li></ul><h2>4. Methodology</h2><p>Describe the approach and tools used...</p><h2>5. Implementation</h2><p>Explain the implementation...</p><h2>6. Results and Discussion</h2><p>Present the results and explain them...</p><h2>7. Conclusion</h2><p>Summarize the outcome...</p><h2>8. References</h2><ol><li>Add reference</li></ol>",
        "sections": ["Abstract", "Introduction", "Objectives", "Methodology", "Implementation", "Results", "Conclusion", "References"],
    },
    "research": {
        "name": "Research paper",
        "description": "Organize a research paper with standard academic sections.",
        "category": "Academic",
        "content": "<h1>Research Paper Title</h1><p><strong>Author(s):</strong> Add names</p><p><strong>Affiliation:</strong> Add institution</p><h2>Abstract</h2><p>Write a concise summary of the research...</p><h2>Keywords</h2><p>Add 3–6 keywords...</p><h2>1. Introduction</h2><p>Introduce the research problem...</p><h2>2. Related Work</h2><p>Summarize relevant previous work...</p><h2>3. Materials and Methods</h2><p>Describe the data, tools and methods...</p><h2>4. Results</h2><p>Present the findings...</p><h2>5. Discussion</h2><p>Interpret the findings and limitations...</p><h2>6. Conclusion</h2><p>Summarize the contribution and future work...</p><h2>References</h2><ol><li>Add citation</li></ol>",
        "sections": ["Abstract", "Keywords", "Introduction", "Related work", "Methods", "Results", "Discussion", "Conclusion", "References"],
    },
    "proposal": {
        "name": "Project proposal",
        "description": "Plan a new idea, its scope, timeline and resources.",
        "category": "Business",
        "content": "<h1>Project Proposal</h1><p><strong>Prepared for:</strong> Add recipient</p><p><strong>Prepared by:</strong> Add name</p><p><strong>Date:</strong> Add date</p><h2>1. Executive Summary</h2><p>Briefly describe the proposal...</p><h2>2. Problem Statement</h2><p>What problem will this project solve?</p><h2>3. Proposed Solution</h2><p>Describe the proposed solution...</p><h2>4. Scope and Deliverables</h2><ul><li>Add deliverable</li></ul><h2>5. Timeline</h2><table><tbody><tr><th>Phase</th><th>Target date</th><th>Output</th></tr><tr><td>Planning</td><td>Date</td><td>Plan</td></tr></tbody></table><h2>6. Resources and Budget</h2><p>List required resources...</p><h2>7. Risks</h2><p>Identify possible risks and responses...</p><h2>8. Expected Outcome</h2><p>Describe the expected result...</p>",
        "sections": ["Summary", "Problem", "Solution", "Scope", "Timeline", "Resources", "Risks", "Expected outcome"],
    },
    "weekly": {
        "name": "Weekly status report",
        "description": "Share progress, completed work, blockers and next steps.",
        "category": "Business",
        "content": "<h1>Weekly Status Report</h1><p><strong>Week:</strong> Add date range</p><p><strong>Owner:</strong> Add name</p><h2>Overall Status</h2><p>On track / At risk / Delayed — add a short explanation.</p><h2>Completed This Week</h2><ul><li>Add completed task</li></ul><h2>In Progress</h2><ul><li>Add ongoing task</li></ul><h2>Blockers and Risks</h2><ul><li>Add blocker or write None</li></ul><h2>Plan for Next Week</h2><ul><li>Add next task</li></ul><h2>Support Needed</h2><p>Describe any help required...</p>",
        "sections": ["Overall status", "Completed", "In progress", "Blockers", "Next week", "Support needed"],
    },
}

# FUNCTION GUIDE: Return the current UTC timestamp.
def now_utc(): return datetime.now(timezone.utc)
# FUNCTION GUIDE: Format a datetime value as the application's timestamp string.
def stamp(dt=None): return (dt or now_utc()).isoformat(timespec="seconds")
# FUNCTION GUIDE: Convert a stored timestamp string back into a datetime value.
def parse_stamp(value):
    try: return datetime.fromisoformat(value)
    except (TypeError, ValueError): return None

# FUNCTION GUIDE: Open a SQLite database connection for the current Flask request.
def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

# FUNCTION GUIDE: Create required database tables and indexes when the app starts.
def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          email TEXT NOT NULL UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL,
          created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS app_sessions(
          session_id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          status TEXT NOT NULL CHECK(status IN ('Active','Logged out','Expired')),
          created_at TEXT NOT NULL,last_seen TEXT NOT NULL,expires_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_sessions_user ON app_sessions(user_id);
        CREATE TABLE IF NOT EXISTS documents(
          id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,content TEXT NOT NULL DEFAULT '',
          owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS document_members(
          document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
          user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          role TEXT NOT NULL CHECK(role IN ('Owner','Editor','Viewer')),
          PRIMARY KEY(document_id,user_id));
        CREATE TABLE IF NOT EXISTS document_activity(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
          user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
          action TEXT NOT NULL, details TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS session_sequence(
          id INTEGER PRIMARY KEY CHECK(id=1), next_value INTEGER NOT NULL);
        INSERT OR IGNORE INTO session_sequence(id,next_value) VALUES(1,101);
        CREATE TABLE IF NOT EXISTS document_presence(
          document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
          user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          session_id TEXT NOT NULL,
          last_seen TEXT NOT NULL,
          PRIMARY KEY(document_id,user_id,session_id));
        CREATE INDEX IF NOT EXISTS idx_presence_seen ON document_presence(document_id,last_seen);
        CREATE TABLE IF NOT EXISTS document_chat(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
          user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          message TEXT NOT NULL,
          created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_chat_doc_id ON document_chat(document_id,id);
        """)
        # Safe migrations for databases created by earlier SyncGuard versions.
        doc_columns = {row[1] for row in con.execute("PRAGMA table_info(documents)")}
        if "last_edited_by" not in doc_columns:
            con.execute("ALTER TABLE documents ADD COLUMN last_edited_by INTEGER REFERENCES users(id) ON DELETE SET NULL")
        if "last_edited_at" not in doc_columns:
            con.execute("ALTER TABLE documents ADD COLUMN last_edited_at TEXT")
        if "template_key" not in doc_columns:
            con.execute("ALTER TABLE documents ADD COLUMN template_key TEXT NOT NULL DEFAULT 'blank'")
        # Keep numeric session IDs increasing even if the app is upgraded later.
        numeric = con.execute("SELECT MAX(CAST(session_id AS INTEGER)) FROM app_sessions WHERE session_id GLOB '[0-9]*'").fetchone()[0]
        if numeric is not None:
            con.execute("UPDATE session_sequence SET next_value=MAX(next_value,?) WHERE id=1", (int(numeric)+1,))
        con.commit()

# FUNCTION GUIDE: Create or return the CSRF token used by forms and AJAX requests.
def csrf_token():
    if not session.get("_csrf"): session["_csrf"] = secrets.token_urlsafe(24)
    return session["_csrf"]
app.jinja_env.globals["csrf_token"] = csrf_token

@app.before_request
# FUNCTION GUIDE: Check submitted form tokens to help prevent cross-site request forgery.
def csrf_protect():
    if request.method == "POST":
        sent, expected = request.form.get("_csrf",""), session.get("_csrf","")
        if not sent or not expected or not secrets.compare_digest(sent, expected):
            abort(400, description="Security token missing or expired. Refresh and try again.")

# FUNCTION GUIDE: Mark sessions as expired when their idle timeout has passed.
def expire_old_sessions(con):
    con.execute("UPDATE app_sessions SET status='Expired' WHERE status='Active' AND expires_at<=?", (stamp(),))

# FUNCTION GUIDE: Create a new signed-in session record for a user.
def create_app_session(user_id):
    now = now_utc()
    con = db()
    try:
        # BEGIN IMMEDIATE prevents two simultaneous registrations/logins receiving the same ID.
        con.execute("BEGIN IMMEDIATE")
        expire_old_sessions(con)
        row = con.execute("SELECT next_value FROM session_sequence WHERE id=1").fetchone()
        sid = str(row["next_value"] if row else 1001)
        con.execute("INSERT OR IGNORE INTO session_sequence(id,next_value) VALUES(1,101)")
        con.execute("UPDATE session_sequence SET next_value=? WHERE id=1", (int(sid)+1,))
        con.execute("INSERT INTO app_sessions VALUES(?,?,?,?,?,?)",
                    (sid,user_id,"Active",stamp(now),stamp(now),stamp(now+timedelta(minutes=SESSION_MINUTES))))
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    session.clear(); session["sid"]=sid; session["_csrf"]=secrets.token_urlsafe(24); session.permanent=True

# FUNCTION GUIDE: Load the current session record for the signed-in browser.
def current_session_row(touch=True):
    sid=session.get("sid")
    if not sid: return None
    with db() as con:
        expire_old_sessions(con)
        row=con.execute("""SELECT s.*,u.name,u.email FROM app_sessions s JOIN users u ON u.id=s.user_id
                           WHERE s.session_id=?""",(sid,)).fetchone()
        if not row or row["status"]!="Active" or (parse_stamp(row["expires_at"]) or now_utc())<=now_utc():
            return None
        if touch:
            con.execute("UPDATE app_sessions SET last_seen=?,expires_at=? WHERE session_id=? AND status='Active'",
                        (stamp(),stamp(now_utc()+timedelta(minutes=SESSION_MINUTES)),sid))
            row=con.execute("""SELECT s.*,u.name,u.email FROM app_sessions s JOIN users u ON u.id=s.user_id
                               WHERE s.session_id=?""",(sid,)).fetchone()
        return dict(row)

# FUNCTION GUIDE: Decorator that restricts a route to signed-in users.
def login_required(view):
    @wraps(view)
    def wrapped(*args,**kwargs):
        us=current_session_row(touch=request.endpoint!="session_status")
        if not us:
            session.clear(); flash("Please log in. Your session may have expired.","warning")
            return redirect(url_for("login"))
        return view(*args,**kwargs)
    return wrapped

# FUNCTION GUIDE: Find the current user's role for a particular document.
def document_role(document_id,user_id,con):
    r=con.execute("SELECT role FROM document_members WHERE document_id=? AND user_id=?",
                  (document_id,user_id)).fetchone()
    return r["role"] if r else None

# FUNCTION GUIDE: Decorator/helper that checks document access before a route runs.
def document_required(minimum="Viewer"):
    rank={"Viewer":1,"Editor":2,"Owner":3}
    def deco(view):
        @wraps(view)
        def wrapped(document_id,*args,**kwargs):
            us=current_session_row()
            if not us: session.clear(); return redirect(url_for("login"))
            with db() as con:
                doc=con.execute("SELECT * FROM documents WHERE id=?",(document_id,)).fetchone()
                role=document_role(document_id,us["user_id"],con)
            if not doc or not role or rank[role]<rank[minimum]:
                abort(403,description="You do not have permission to access this document.")
            return view(document_id,us,dict(doc),role,*args,**kwargs)
        return wrapped
    return deco

# FUNCTION GUIDE: Add an event to the document activity history.
def log_activity(con,doc_id,user_id,action,details=""):
    con.execute("INSERT INTO document_activity(document_id,user_id,action,details,created_at) VALUES(?,?,?,?,?)",
                (doc_id,user_id,action,details,stamp()))

@app.route("/")
# FUNCTION GUIDE: Send the root URL to the appropriate starting page.
def index():
    return redirect(url_for("home") if current_session_row() else url_for("login"))

@app.route("/register",methods=["GET","POST"])
# FUNCTION GUIDE: Handle account registration and show the registration page.
def register():
    if request.method=="POST":
        name=request.form.get("name","").strip()
        email=request.form.get("email","").strip().lower()
        password=request.form.get("password","")
        if not name or not email or len(password)<8:
            flash("Enter your name and email. Password must contain at least 8 characters.","error")
        else:
            try:
                with db() as con:
                    cur=con.execute("INSERT INTO users(name,email,password_hash,created_at) VALUES(?,?,?,?)",
                                    (name,email,generate_password_hash(password),stamp()))
                    uid=cur.lastrowid

               # SUCCESS ALERT: Displayed after a new account is created.
                flash("Account created successfully!","success")
                create_app_session(uid)

                return redirect(url_for("home"))
            except sqlite3.IntegrityError: flash("An account with that email already exists.","error")
    return render_template("register.html")

@app.route("/login",methods=["GET","POST"])
# FUNCTION GUIDE: Verify login credentials and create a session.
def login():
    if request.method=="POST":
        email=request.form.get("email","").strip().lower()
        with db() as con: user=con.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
        if not user or not check_password_hash(user["password_hash"],request.form.get("password","")):
            flash("Invalid email or password.","error")
        else:
            create_app_session(user["id"]); flash("Login successful.","success")
            return redirect(url_for("home"))
    return render_template("login.html")

@app.route("/logout",methods=["POST"])
@login_required
# FUNCTION GUIDE: End the current session and sign the user out.
def logout():
    with db() as con:
        con.execute("UPDATE app_sessions SET status='Logged out' WHERE session_id=? AND status='Active'",(session.get("sid"),))
    session.clear(); flash("You have been logged out.","success")
    return redirect(url_for("login"))

@app.route("/home")
@app.route("/dashboard")
@login_required
# FUNCTION GUIDE: Build the signed-in user's dashboard and recent-document list.
def home():
    us = current_session_row()

    with db() as con:
        docs = con.execute("""
            SELECT d.*, m.role
            FROM documents d
            JOIN document_members m ON m.document_id = d.id
            WHERE m.user_id = ?
            ORDER BY d.id DESC
            LIMIT 5
        """, (us["user_id"],)).fetchall()

    # Convert SQLite rows into dictionaries.
    docs = [dict(d) for d in docs]

    # Convert document creation dates into Indian Standard Time.
    for d in docs:
        if d.get("created_at"):
            created = datetime.fromisoformat(d["created_at"])

            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)

            created = created.astimezone(ZoneInfo("Asia/Kolkata"))

            d["created_display"] = created.strftime(
                "%d %b %Y · %I:%M %p IST"
            )

    return render_template(
        "home.html",
        user=us,
        docs=docs,
        timeout=SESSION_MINUTES
    )

# FUNCTION GUIDE: Show template choices and create a document from the selected template.
@app.route("/documents/create", methods=["GET", "POST"])
@login_required
def create_document():
    us=current_session_row()
    if request.method=="POST":
        title=request.form.get("title","").strip()
        template_key=request.form.get("template_key","blank").strip()
        selected_template=DOCUMENT_TEMPLATES.get(template_key)
        if not title:
            flash("Document title is required.","error")
        elif not selected_template:
            flash("Please choose a valid document template.","error")
        else:
            with db() as con:
                cur=con.execute("""INSERT INTO documents(title,content,owner_id,created_at,template_key)
                                    VALUES(?,?,?,?,?)""",
                                (title,selected_template["content"],us["user_id"],stamp(),template_key))
                did=cur.lastrowid
                con.execute("INSERT INTO document_members VALUES(?,?,?)",(did,us["user_id"],"Owner"))
                log_activity(con,did,us["user_id"],"Created document",f"{title} · {selected_template['name']}")
            flash(f"Document created using the {selected_template['name']} template. You can edit every section.","success")
            return redirect(url_for("open_document",document_id=did))
    return render_template("create_document.html",user=us,templates=DOCUMENT_TEMPLATES)

@app.route("/documents")
@login_required
# FUNCTION GUIDE: List documents available to the signed-in user.
def documents():
    us = current_session_row()

    with db() as con:
        docs = con.execute("""
            SELECT d.*, m.role
            FROM documents d
            JOIN document_members m ON m.document_id = d.id
            WHERE m.user_id = ?
            ORDER BY d.created_at DESC
        """, (us["user_id"],)).fetchall()

    # Convert database rows into dictionaries for display formatting.
    docs = [dict(d) for d in docs]

    # FORMAT CREATION DATE: Convert UTC timestamp into Indian Standard Time.
    for d in docs:
        try:
            created = datetime.fromisoformat(d["created_at"])

            # Treat timestamps without timezone information as UTC.
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)

            # Convert to Indian Standard Time.
            created = created.astimezone(ZoneInfo("Asia/Kolkata"))

            # Display date in a readable format.
            d["created_display"] = created.strftime("%d %b %Y · %I:%M %p IST")

        except (ValueError, TypeError):
            d["created_display"] = d["created_at"]

    return render_template("documents.html", user=us, docs=docs)

@app.route("/documents/<int:document_id>/delete", methods=["POST"])
@login_required
@document_required("Owner")
def delete_document(document_id, us, doc, _role):
    # Lock the document while deleting its data.
    with sync_lock_for(document_id):
        with db() as con:
            result = con.execute(
                "DELETE FROM documents WHERE id=? AND owner_id=?",
                (document_id, us["user_id"])
            )

            if result.rowcount == 0:
                abort(404)

    flash("Document deleted successfully.", "success")
    return redirect(url_for("documents"))

# FUNCTION GUIDE: Load a document workspace and its sharing, activity, presence and chat data.
@app.route("/documents/<int:document_id>")
@login_required
@document_required("Viewer")
def open_document(document_id,us,doc,role):
    with db() as con:
        members=con.execute("""SELECT u.name,u.email,m.role FROM document_members m JOIN users u ON u.id=m.user_id
                               WHERE m.document_id=? ORDER BY m.role DESC,u.email""",(document_id,)).fetchall()
        meta=con.execute("""SELECT d.created_at,owner.name AS creator,
                           editor.name AS last_editor,d.last_edited_at
                           FROM documents d JOIN users owner ON owner.id=d.owner_id
                           LEFT JOIN users editor ON editor.id=d.last_edited_by
                           WHERE d.id=?""",(document_id,)).fetchone()
    template_info = DOCUMENT_TEMPLATES.get(doc.get("template_key") or "blank", DOCUMENT_TEMPLATES["blank"])
    return render_template("document.html",user=us,doc=doc,role=role,members=members,meta=meta,template_info=template_info)

@app.route("/documents/<int:document_id>/save",methods=["POST"])
@login_required
@document_required("Editor")

# FUNCTION GUIDE: Save edited document content and update its last-editor metadata.
def save_document(document_id,us,doc,_role):
    content=clean_html(request.form.get("content",""))
    with db() as con:
        con.execute("UPDATE documents SET content=?,last_edited_by=?,last_edited_at=? WHERE id=?",
                    (content,us["user_id"],stamp(),document_id))
        log_activity(con,document_id,us["user_id"],"Edited document",doc["title"])
    flash("Document saved successfully.","success")
    return redirect(url_for("open_document",document_id=document_id))

@app.route("/documents/<int:document_id>/share",methods=["POST"])
@login_required
@document_required("Owner")
# FUNCTION GUIDE: Allow the document owner to grant a registered member Editor or Viewer access.
def share_document(document_id,us,_doc,_role):
    email=request.form.get("email","").strip().lower()
    target_role=request.form.get("role","")
    if target_role not in ("Editor","Viewer"):
        flash("Choose Editor or Viewer.","error")
    else:
        with db() as con:
            target=con.execute("SELECT id FROM users WHERE email=?",(email,)).fetchone()
            if not target: flash("No registered user found with that email.","error")
            elif target["id"]==us["user_id"]: flash("You are already the Owner.","error")
            else:
                con.execute("""INSERT INTO document_members VALUES(?,?,?)
                    ON CONFLICT(document_id,user_id) DO UPDATE SET role=excluded.role""",
                    (document_id,target["id"],target_role))
                log_activity(con,document_id,us["user_id"],"Shared document",f"{email} as {target_role}")
                flash(f"Access granted to {email} as {target_role}.","success")
    return redirect(url_for("open_document",document_id=document_id))

@app.route("/documents/<int:document_id>/presence", methods=["POST"])
@login_required
@document_required("Viewer")
# FUNCTION GUIDE: Record a presence heartbeat and return the users currently online in this document.
def document_presence_ping(document_id,us,_doc,_role):
    sid = session.get("sid", "")
    current = stamp()
    with db() as con:
        con.execute("""INSERT INTO document_presence(document_id,user_id,session_id,last_seen)
                       VALUES(?,?,?,?) ON CONFLICT(document_id,user_id,session_id)
                       DO UPDATE SET last_seen=excluded.last_seen""",
                    (document_id,us["user_id"],sid,current))
        cutoff = stamp(now_utc()-timedelta(seconds=60))
        con.execute("DELETE FROM document_presence WHERE last_seen<?",(cutoff,))
        rows=con.execute("""SELECT u.id,u.name,m.role,MAX(p.last_seen) AS last_seen
                            FROM document_presence p
                            JOIN users u ON u.id=p.user_id
                            JOIN document_members m ON m.document_id=p.document_id AND m.user_id=p.user_id
                            WHERE p.document_id=? AND p.last_seen>=?
                            GROUP BY u.id,u.name,m.role ORDER BY u.name COLLATE NOCASE""",
                         (document_id,stamp(now_utc()-timedelta(seconds=45)))).fetchall()
    return jsonify(users=[{"id":r["id"],"name":r["name"],"role":r["role"],"last_seen":r["last_seen"]} for r in rows])

@app.route("/documents/<int:document_id>/chat/messages")
@login_required
@document_required("Viewer")
# FUNCTION GUIDE: Return chat messages for the document after the supplied message ID.
def document_chat_messages(document_id,_us,_doc,_role):
    try: after_id=max(0,int(request.args.get("after",0)))
    except (TypeError,ValueError): after_id=0
    with db() as con:
        rows=con.execute("""SELECT c.id,c.message,c.created_at,u.name
                            FROM document_chat c JOIN users u ON u.id=c.user_id
                            WHERE c.document_id=? AND c.id>? ORDER BY c.id ASC LIMIT 100""",
                         (document_id,after_id)).fetchall()
    return jsonify(messages=[dict(r) for r in rows])

@app.route("/documents/<int:document_id>/chat/send",methods=["POST"])
@login_required
@document_required("Viewer")
# FUNCTION GUIDE: Validate and save a new document chat message.
def document_chat_send(document_id,us,_doc,_role):
    message=request.form.get("message","").strip()
    if not message:
        return jsonify(error="Please enter a message."),400
    if len(message)>2000:
        return jsonify(error="Messages must be 2,000 characters or fewer."),400
    with db() as con:
        cur=con.execute("INSERT INTO document_chat(document_id,user_id,message,created_at) VALUES(?,?,?,?)",
                        (document_id,us["user_id"],message,stamp()))
        message_id=cur.lastrowid
        log_activity(con,document_id,us["user_id"],"Sent chat message",message[:120])
    return jsonify(id=message_id,message=message,name=us["name"],created_at=stamp()),201

@app.route("/documents/<int:document_id>/activity")
@login_required
@document_required("Viewer")
# FUNCTION GUIDE: Show the activity log for a document.
def document_activity(document_id,us,doc,_role):
    with db() as con:
        events=con.execute("""SELECT a.*,u.name,u.email FROM document_activity a
            LEFT JOIN users u ON u.id=a.user_id WHERE a.document_id=? ORDER BY a.id DESC""",(document_id,)).fetchall()
    return render_template("activity.html",user=us,doc=doc,events=events)

@app.route("/sessions")
@login_required
# FUNCTION GUIDE: Show the current user's session history.
def sessions_page():
    us=current_session_row()
    with db() as con:
        expire_old_sessions(con)
        rows=con.execute("SELECT * FROM app_sessions WHERE user_id=? ORDER BY created_at DESC",(us["user_id"],)).fetchall()
    return render_template("sessions.html",user=us,sessions=rows,timeout=SESSION_MINUTES)

@app.route("/sessions/search",methods=["GET","POST"])
@login_required
# FUNCTION GUIDE: Search for a session ID belonging to the current user.
def search_session():
    us=current_session_row(); searched=(request.values.get("session_id") or "").strip(); result=None
    if searched:
        with db() as con:
            expire_old_sessions(con)
            row=con.execute("""SELECT s.*,u.name,u.email FROM app_sessions s JOIN users u ON u.id=s.user_id
                               WHERE s.session_id=? AND s.user_id=?""",(searched,us["user_id"])).fetchone()
            result=dict(row) if row else None
        if not result: flash("Session not found, or it does not belong to your account.","warning")
    return render_template("search_session.html",user=us,result=result,searched_id=searched)

@app.route("/sessions/status")
@login_required
# FUNCTION GUIDE: Determine whether a session is active, expired or logged out.
def session_status():
    us=current_session_row(touch=False)
    if not us: return {"logged_in":False,"status":"Expired"},401
    return {"logged_in":True,"session_id":us["session_id"],"status":us["status"],
            "last_seen":us["last_seen"],"expires_at":us["expires_at"],"timeout_minutes":SESSION_MINUTES}

@app.errorhandler(403)
# FUNCTION GUIDE: Render the page used for forbidden-access errors.
def forbidden(error):
    return render_template("error.html",code=403,message=getattr(error,"description","Access denied.")),403
@app.errorhandler(400)
# FUNCTION GUIDE: Render the page used for invalid-request errors.
def bad_request(error):
    return render_template("error.html",code=400,message=getattr(error,"description","Bad request.")),400

with app.app_context(): init_db()
if __name__=="__main__":
   socketio.run(
       app,
       host="0.0.0.0",
       port=5000,

    debug=os.environ.get("FLASK_DEBUG", "0") == "1",

       allow_unsafe_werkzeug=True
   )