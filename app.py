from __future__ import annotations

import os
import sqlite3
from functools import wraps
from pathlib import Path
from uuid import uuid4
from xml.sax.saxutils import escape

from flask import Flask, Response, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


ROOT = Path(__file__).parent
DB_PATH = ROOT / "family_tree.sqlite3"

app = Flask(__name__, template_folder="app/templates", static_folder="app/static")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-family-tree-secret")


def db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_: object) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query_one(sql: str, args: tuple = ()) -> sqlite3.Row | None:
    return db().execute(sql, args).fetchone()


def query_all(sql: str, args: tuple = ()) -> list[sqlite3.Row]:
    return db().execute(sql, args).fetchall()


def init_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS persons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            family_code TEXT NOT NULL,
            name TEXT NOT NULL,
            mobile TEXT UNIQUE,
            password_hash TEXT,
            father_name TEXT NOT NULL,
            mother_name TEXT,
            dob TEXT NOT NULL,
            gender TEXT NOT NULL,
            life_status TEXT NOT NULL DEFAULT 'living',
            city TEXT,
            address TEXT,
            education TEXT,
            occupation TEXT,
            social_link TEXT,
            other_link TEXT,
            photo_url TEXT,
            is_account INTEGER NOT NULL DEFAULT 0,
            is_admin INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS relationships (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            family_code TEXT NOT NULL,
            person_id INTEGER NOT NULL,
            related_person_id INTEGER NOT NULL,
            relation TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'approved',
            requested_by INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(person_id, related_person_id, relation)
        );

        CREATE TABLE IF NOT EXISTS duplicate_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reporter_id INTEGER NOT NULL,
            person_a_id INTEGER NOT NULL,
            person_b_id INTEGER NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS families (
            code TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS family_memberships (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            person_id INTEGER NOT NULL,
            family_code TEXT NOT NULL,
            anchor_person_id INTEGER,
            member_type TEXT NOT NULL CHECK(member_type IN ('primary', 'secondary')),
            status TEXT NOT NULL DEFAULT 'approved',
            approved_comment TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(person_id, family_code)
        );

        CREATE TABLE IF NOT EXISTS membership_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            person_id INTEGER NOT NULL,
            family_code TEXT NOT NULL,
            anchor_person_id INTEGER,
            member_type TEXT NOT NULL CHECK(member_type IN ('primary', 'secondary')),
            request_comment TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            admin_comment TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    conn.commit()
    migrate_columns(conn)

    count = conn.execute("SELECT COUNT(*) FROM persons").fetchone()[0]
    if count == 0:
        seed_demo(conn)
    ensure_seed_relationships(conn)
    ensure_map_demo(conn)
    ensure_family_membership_data(conn)
    conn.close()


def migrate_columns(conn: sqlite3.Connection) -> None:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(family_memberships)").fetchall()}
    if "anchor_person_id" not in columns:
        conn.execute("ALTER TABLE family_memberships ADD COLUMN anchor_person_id INTEGER")
        conn.commit()


def ensure_family_membership_data(conn: sqlite3.Connection) -> None:
    conn.execute("UPDATE persons SET is_admin = 0 WHERE mobile = '9999999999'")
    if not person_id_by_mobile(conn, "7777777777"):
        insert_person(
            conn,
            family_code="ADMIN",
            name="System Admin",
            mobile="7777777777",
            password="Admin@123",
            father_name="System",
            dob="1990-01-01",
            gender="other",
            city="Admin",
            is_account=1,
            is_admin=1,
        )
    family_rows = conn.execute("SELECT DISTINCT family_code FROM persons WHERE family_code != 'ADMIN'").fetchall()
    for row in family_rows:
        conn.execute(
            "INSERT OR IGNORE INTO families (code, name) VALUES (?, ?)",
            (row[0], f"{row[0]} Family"),
        )
    people = conn.execute("SELECT id, family_code FROM persons WHERE family_code != 'ADMIN'").fetchall()
    for person in people:
        conn.execute(
            """
            INSERT OR IGNORE INTO family_memberships (person_id, family_code, member_type, status)
            VALUES (?, ?, 'primary', 'approved')
            """,
            (person[0], person[1]),
        )
    conn.commit()


def ensure_seed_relationships(conn: sqlite3.Connection) -> None:
    suresh = conn.execute("SELECT id, family_code FROM persons WHERE mobile = '9999999999'").fetchone()
    meena = conn.execute("SELECT id FROM persons WHERE mobile = '9999999998'").fetchone()
    if not suresh or not meena:
        return
    conn.execute(
        """
        INSERT OR IGNORE INTO relationships (family_code, person_id, related_person_id, relation, status)
        VALUES (?, ?, ?, 'spouse', 'approved')
        """,
        (suresh[1], suresh[0], meena[0]),
    )
    conn.commit()


def seed_demo(conn: sqlite3.Connection) -> None:
    family_code = "KUMAR-1001"
    people = [
        ("Suresh Kumar", "9999999999", "Demo@123", "Late Hariram Kumar", "Shanti Devi", "1966-03-14", "male", "living", "Patna", "Boring Road, Patna", "M.A.", "Retired Teacher", 1, 1),
        ("Meena Kumar", "9999999998", "Demo@123", "Raghunath Prasad", "Kamla Devi", "1970-08-21", "female", "living", "Patna", "Boring Road, Patna", "B.A.", "Homemaker", 1, 0),
        ("Amit Kumar", "9999999997", "Demo@123", "Suresh Kumar", "Meena Kumar", "1993-11-02", "male", "living", "Bengaluru", "Indiranagar, Bengaluru", "B.Tech", "Software Engineer", 1, 0),
        ("Neha Singh", "9999999996", "Demo@123", "Suresh Kumar", "Meena Kumar", "1997-06-19", "female", "living", "Delhi", "Saket, Delhi", "MBA", "Product Manager", 1, 0),
        ("Late Hariram Kumar", None, None, "Unknown", None, "1934-01-10", "male", "deceased", "Patna", "Old City, Patna", None, "Farmer", 0, 0),
        ("Shanti Devi", None, None, "Unknown", None, "1940-04-01", "female", "deceased", "Patna", "Old City, Patna", None, None, 0, 0),
        ("Rohan Kumar", None, None, "Amit Kumar", "Priya Kumar", "2021-02-12", "male", "living", "Bengaluru", None, None, None, 0, 0),
    ]
    ids: dict[str, int] = {}
    for person in people:
        name, mobile, password, father_name, mother_name, dob, gender, status, city, address, education, occupation, account, admin = person
        photo = f"https://api.dicebear.com/9.x/initials/svg?seed={name.replace(' ', '%20')}"
        cur = conn.execute(
            """
            INSERT INTO persons (
                family_code, name, mobile, password_hash, father_name, mother_name, dob, gender,
                life_status, city, address, education, occupation, photo_url, is_account, is_admin
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                family_code,
                name,
                mobile,
                generate_password_hash(password) if password else None,
                father_name,
                mother_name,
                dob,
                gender,
                status,
                city,
                address,
                education,
                occupation,
                photo,
                account,
                admin,
            ),
        )
        ids[name] = cur.lastrowid

    rels = [
        ("Suresh Kumar", "Late Hariram Kumar", "father"),
        ("Suresh Kumar", "Shanti Devi", "mother"),
        ("Amit Kumar", "Suresh Kumar", "father"),
        ("Amit Kumar", "Meena Kumar", "mother"),
        ("Neha Singh", "Suresh Kumar", "father"),
        ("Neha Singh", "Meena Kumar", "mother"),
        ("Rohan Kumar", "Amit Kumar", "father"),
    ]
    for child, parent, relation in rels:
        conn.execute(
            "INSERT INTO relationships (family_code, person_id, related_person_id, relation) VALUES (?, ?, ?, ?)",
            (family_code, ids[child], ids[parent], relation),
        )
    conn.execute(
        "INSERT INTO relationships (family_code, person_id, related_person_id, relation) VALUES (?, ?, ?, 'spouse')",
        (family_code, ids["Suresh Kumar"], ids["Meena Kumar"]),
    )
    conn.commit()


def person_id_by_mobile(conn: sqlite3.Connection, mobile: str) -> int | None:
    row = conn.execute("SELECT id FROM persons WHERE mobile = ?", (mobile,)).fetchone()
    return row[0] if row else None


def insert_person(
    conn: sqlite3.Connection,
    *,
    family_code: str,
    name: str,
    mobile: str | None = None,
    password: str | None = None,
    father_name: str = "Unknown",
    mother_name: str | None = None,
    dob: str = "1980-01-01",
    gender: str = "male",
    life_status: str = "living",
    city: str = "Patna",
    address: str | None = None,
    education: str | None = None,
    occupation: str | None = None,
    is_account: int = 0,
    is_admin: int = 0,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO persons (
            family_code, name, mobile, password_hash, father_name, mother_name, dob, gender,
            life_status, city, address, education, occupation, photo_url, is_account, is_admin
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?)
        """,
        (
            family_code,
            name,
            mobile,
            generate_password_hash(password) if password else None,
            father_name,
            mother_name,
            dob,
            gender,
            life_status,
            city,
            address,
            education,
            occupation,
            is_account,
            is_admin,
        ),
    )
    return cur.lastrowid


def ensure_map_demo(conn: sqlite3.Connection) -> None:
    if person_id_by_mobile(conn, "8888888888"):
        return

    family_code = "MAP-DEMO-10"
    tester_id = insert_person(
        conn,
        family_code=family_code,
        name="Arjun Demo",
        mobile="8888888888",
        password="Demo@123",
        father_name="Vikram Demo",
        mother_name="Kavita Demo",
        dob="1992-05-11",
        gender="male",
        city="Bengaluru",
        address="Indiranagar, Bengaluru",
        education="B.Tech",
        occupation="Designer",
        is_account=1,
        is_admin=0,
    )
    mother_id = insert_person(
        conn,
        family_code=family_code,
        name="Kavita Demo",
        father_name="Mahesh Rao",
        dob="1969-08-14",
        gender="female",
        city="Bengaluru",
    )
    father_id = insert_person(
        conn,
        family_code=family_code,
        name="Vikram Demo",
        father_name="Ancestor 01 Demo",
        mother_name="Leela Demo",
        dob="1966-01-17",
        gender="male",
        city="Bengaluru",
    )
    conn.execute(
        "INSERT OR IGNORE INTO relationships (family_code, person_id, related_person_id, relation) VALUES (?, ?, ?, 'father')",
        (family_code, tester_id, father_id),
    )
    conn.execute(
        "INSERT OR IGNORE INTO relationships (family_code, person_id, related_person_id, relation) VALUES (?, ?, ?, 'mother')",
        (family_code, tester_id, mother_id),
    )
    conn.execute(
        "INSERT OR IGNORE INTO relationships (family_code, person_id, related_person_id, relation) VALUES (?, ?, ?, 'spouse')",
        (family_code, father_id, mother_id),
    )

    previous_child_id = father_id
    for level in range(1, 11):
        birth_year = 1966 - level * 25
        ancestor_name = f"Ancestor {level:02d} Demo"
        ancestor_id = insert_person(
            conn,
            family_code=family_code,
            name=ancestor_name,
            father_name=f"Ancestor {level + 1:02d} Demo" if level < 10 else "Unknown",
            dob=f"{birth_year}-01-01",
            gender="male",
            life_status="deceased" if level > 3 else "living",
            city="Patna",
            occupation="Family elder",
        )
        conn.execute(
            "INSERT OR IGNORE INTO relationships (family_code, person_id, related_person_id, relation) VALUES (?, ?, ?, 'father')",
            (family_code, previous_child_id, ancestor_id),
        )
        previous_child_id = ancestor_id

    for index in range(1, 11):
        sibling_name = f"Sibling {index:02d} Demo"
        sibling_id = insert_person(
            conn,
            family_code=family_code,
            name=sibling_name,
            father_name="Vikram Demo",
            mother_name="Kavita Demo",
            dob=f"199{index % 10}-09-{index + 1:02d}",
            gender="female" if index % 2 else "male",
            city="Bengaluru",
            occupation="Demo relative",
        )
        conn.execute(
            "INSERT OR IGNORE INTO relationships (family_code, person_id, related_person_id, relation) VALUES (?, ?, ?, 'father')",
            (family_code, sibling_id, father_id),
        )
        conn.execute(
            "INSERT OR IGNORE INTO relationships (family_code, person_id, related_person_id, relation) VALUES (?, ?, ?, 'mother')",
            (family_code, sibling_id, mother_id),
        )

    child_id = insert_person(
        conn,
        family_code=family_code,
        name="Aarav Demo",
        father_name="Arjun Demo",
        dob="2022-02-10",
        gender="male",
        city="Bengaluru",
    )
    conn.execute(
        "INSERT OR IGNORE INTO relationships (family_code, person_id, related_person_id, relation) VALUES (?, ?, ?, 'father')",
        (family_code, child_id, tester_id),
    )
    conn.commit()


def tree_layout(people: list[sqlite3.Row], relationships: list[sqlite3.Row], focal_id: int) -> dict:
    people_by_id = {person["id"]: person for person in people}
    generation = {focal_id: 0}
    changed = True
    while changed:
        changed = False
        for rel in relationships:
            person_id = rel["person_id"]
            relative_id = rel["related_person_id"]
            relation = rel["relation"]
            if relation in {"father", "mother"}:
                if person_id in generation and relative_id not in generation:
                    generation[relative_id] = generation[person_id] - 1
                    changed = True
                if relative_id in generation and person_id not in generation:
                    generation[person_id] = generation[relative_id] + 1
                    changed = True
            elif relation == "spouse":
                if person_id in generation and relative_id not in generation:
                    generation[relative_id] = generation[person_id]
                    changed = True
                if relative_id in generation and person_id not in generation:
                    generation[person_id] = generation[relative_id]
                    changed = True

    grouped: dict[int, list[sqlite3.Row]] = {}
    for person in people:
        if person["id"] not in generation and "anchor_person_id" in person.keys() and person["anchor_person_id"] in generation:
            generation[person["id"]] = generation[person["anchor_person_id"]]
        gen = generation.get(person["id"], 1)
        grouped.setdefault(gen, []).append(person)

    for members in grouped.values():
        members.sort(key=lambda item: (item["dob"], item["name"]))

    min_gen = min(grouped)
    max_gen = max(grouped)
    max_count = max(len(members) for members in grouped.values())
    col_gap = 170
    row_gap = 165
    node_width = 126
    node_height = 128
    margin_x = 90
    margin_y = 80
    canvas_width = max(1120, margin_x * 2 + max_count * col_gap)
    canvas_height = margin_y * 2 + (max_gen - min_gen + 1) * row_gap

    nodes = []
    node_lookup = {}
    for gen in range(min_gen, max_gen + 1):
        members = grouped.get(gen, [])
        row_width = max(0, (len(members) - 1) * col_gap)
        start_x = (canvas_width - row_width) / 2
        top = margin_y + (gen - min_gen) * row_gap
        for index, person in enumerate(members):
            left = start_x + index * col_gap - node_width / 2
            node = {
                "person": people_by_id[person["id"]],
                "generation": gen,
                "left": round(left),
                "top": round(top),
                "center_x": round(left + node_width / 2),
                "center_y": round(top + node_height / 2),
            }
            nodes.append(node)
            node_lookup[person["id"]] = node

    lines = []
    for rel in relationships:
        if rel["relation"] not in {"father", "mother", "spouse"}:
            continue
        start = node_lookup.get(rel["related_person_id"])
        end = node_lookup.get(rel["person_id"])
        if rel["relation"] == "spouse":
            start = node_lookup.get(rel["person_id"])
            end = node_lookup.get(rel["related_person_id"])
        if not start or not end:
            continue
        lines.append(
            {
                "x1": start["center_x"],
                "y1": start["center_y"],
                "x2": end["center_x"],
                "y2": end["center_y"],
                "kind": rel["relation"],
            }
        )

    bands = [
        {
            "generation": gen,
            "top": margin_y + (gen - min_gen) * row_gap - 24,
            "label": "You" if gen == 0 else f"{abs(gen)} level{'s' if abs(gen) != 1 else ''} {'up' if gen < 0 else 'down'}",
        }
        for gen in range(min_gen, max_gen + 1)
    ]

    return {
        "nodes": nodes,
        "lines": lines,
        "levels": [
            {
                "generation": gen,
                "label": "You" if gen == 0 else f"{abs(gen)} level{'s' if abs(gen) != 1 else ''} {'up' if gen < 0 else 'down'}",
                "people": grouped.get(gen, []),
            }
            for gen in range(min_gen, max_gen + 1)
        ],
        "bands": bands,
        "canvas_width": round(canvas_width),
        "canvas_height": round(canvas_height),
        "focus_x": node_lookup[focal_id]["center_x"],
        "focus_y": node_lookup[focal_id]["center_y"],
    }

def current_user() -> sqlite3.Row | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    return query_one("SELECT * FROM persons WHERE id = ?", (user_id,))


def user_memberships(person_id: int, approved_only: bool = True) -> list[sqlite3.Row]:
    status_clause = "AND status = 'approved'" if approved_only else ""
    return query_all(
        f"SELECT * FROM family_memberships WHERE person_id = ? {status_clause} ORDER BY member_type, family_code",
        (person_id,),
    )


def primary_family_code(person_id: int) -> str | None:
    row = query_one(
        "SELECT family_code FROM family_memberships WHERE person_id = ? AND member_type = 'primary' AND status = 'approved' LIMIT 1",
        (person_id,),
    )
    return row["family_code"] if row else None


def people_for_family(family_code: str) -> list[sqlite3.Row]:
    return query_all(
        """
        SELECT p.*, fm.member_type, fm.anchor_person_id
        FROM persons p
        JOIN family_memberships fm ON fm.person_id = p.id
        WHERE fm.family_code = ? AND fm.status = 'approved'
        ORDER BY p.dob, p.name
        """,
        (family_code,),
    )


def family_exists(family_code: str) -> sqlite3.Row | None:
    return query_one("SELECT * FROM families WHERE code = ? AND status = 'active'", (family_code,))


@app.context_processor
def inject_user() -> dict:
    user = current_user()
    return {"current_user": user, "current_memberships": user_memberships(user["id"]) if user else []}


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login"))
        return fn(*args, **kwargs)

    return wrapper


@app.route("/avatar.svg")
def avatar():
    name = request.args.get("name", "Family")
    initials = "".join(part[0] for part in name.split()[:2]).upper() or "FT"
    palette = ["#0f8b8d", "#c58b2f", "#b24b62", "#4776d0", "#738d60", "#d64c3f"]
    color = palette[sum(ord(ch) for ch in name) % len(palette)]
    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg" width="144" height="144" viewBox="0 0 144 144">
      <rect width="144" height="144" rx="72" fill="{color}"/>
      <text x="72" y="84" text-anchor="middle" font-family="Arial, sans-serif" font-size="44" font-weight="700" fill="white">{escape(initials)}</text>
    </svg>
    """
    return Response(svg, mimetype="image/svg+xml")


def visible_person(person_id: int) -> sqlite3.Row:
    person = query_one("SELECT * FROM persons WHERE id = ?", (person_id,))
    if person is None:
        abort(404)
    return person


def is_same_family(person: sqlite3.Row) -> bool:
    user = current_user()
    if not user:
        return False
    if user["is_admin"]:
        return True
    user_codes = {row["family_code"] for row in user_memberships(user["id"])}
    person_codes = {row["family_code"] for row in user_memberships(person["id"])}
    return bool(user_codes & person_codes)


@app.route("/")
def index():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    return redirect(url_for("admin") if user["is_admin"] else url_for("dashboard"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        mobile = request.form["mobile"].strip()
        password = request.form["password"]
        person = query_one("SELECT * FROM persons WHERE mobile = ? AND is_account = 1", (mobile,))
        if person and person["password_hash"] and check_password_hash(person["password_hash"], password):
            session["user_id"] = person["id"]
            flash("Welcome back. Your admin workspace is ready." if person["is_admin"] else "Welcome back. Your family dashboard is ready.", "success")
            return redirect(url_for("admin") if person["is_admin"] else url_for("dashboard"))
        flash("Invalid mobile number or password.", "error")
    return render_template("auth.html", mode="login")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        mobile = request.form["mobile"].strip()
        existing = query_one("SELECT id FROM persons WHERE mobile = ?", (mobile,))
        if existing:
            flash("This mobile number already has an account.", "error")
            return render_template("auth.html", mode="signup")
        family_code = request.form.get("family_code", "").strip().upper() or f"FAM-{uuid4().hex[:6].upper()}"
        conn = db()
        cur = conn.execute(
            """
            INSERT INTO persons (
                family_code, name, mobile, password_hash, father_name, mother_name, dob, gender,
                life_status, city, address, education, occupation, social_link, other_link, photo_url, is_account
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'living', ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                family_code,
                request.form["name"].strip(),
                mobile,
                generate_password_hash(request.form["password"]),
                request.form["father_name"].strip(),
                request.form.get("mother_name", "").strip(),
                request.form["dob"],
                request.form["gender"],
                request.form.get("city", "").strip(),
                request.form.get("address", "").strip(),
                request.form.get("education", "").strip(),
                request.form.get("occupation", "").strip(),
                request.form.get("social_link", "").strip(),
                request.form.get("other_link", "").strip(),
                f"https://api.dicebear.com/9.x/initials/svg?seed={request.form['name'].strip().replace(' ', '%20')}",
            ),
        )
        conn.commit()
        conn.execute("INSERT OR IGNORE INTO families (code, name) VALUES (?, ?)", (family_code, f"{family_code} Family"))
        conn.execute(
            "INSERT OR IGNORE INTO family_memberships (person_id, family_code, member_type, status) VALUES (?, ?, 'primary', 'approved')",
            (cur.lastrowid, family_code),
        )
        conn.commit()
        session["user_id"] = cur.lastrowid
        flash("Account created. Share your family code with relatives so they join the same tree.", "success")
        return redirect(url_for("dashboard"))
    return render_template("auth.html", mode="signup")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    if user["is_admin"]:
        return redirect(url_for("admin"))
    family_code = request.args.get("family_code") or primary_family_code(user["id"])
    if not family_code:
        flash("Search a family code to join an existing tree or create a new account family.", "error")
        return redirect(url_for("families"))
    people = people_for_family(family_code)
    relationships = query_all("SELECT * FROM relationships WHERE family_code = ? AND status = 'approved'", (family_code,))
    pending = []
    layout = tree_layout(people, relationships, user["id"])
    family = family_exists(family_code)
    return render_template("dashboard.html", layout=layout, relationships=relationships, pending=pending, family_code=family_code, family=family)


@app.route("/profile")
@login_required
def my_profile():
    return redirect(url_for("profile", person_id=current_user()["id"]))


@app.route("/profile/<int:person_id>")
@login_required
def profile(person_id: int):
    person = visible_person(person_id)
    full = is_same_family(person)
    return render_template("profile.html", person=person, full=full)


@app.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    user = current_user()
    if request.method == "POST":
        mobile = request.form["mobile"].strip()
        existing = query_one("SELECT id FROM persons WHERE mobile = ? AND id != ?", (mobile, user["id"]))
        if existing:
            flash("This mobile number is already used by another account.", "error")
            return render_template("edit_profile.html", person=user)
        db().execute(
            """
            UPDATE persons
            SET name = ?, mobile = ?, father_name = ?, mother_name = ?, dob = ?, gender = ?,
                life_status = ?, city = ?, address = ?, education = ?, occupation = ?,
                social_link = ?, other_link = ?
            WHERE id = ?
            """,
            (
                request.form["name"].strip(),
                mobile,
                request.form["father_name"].strip(),
                request.form.get("mother_name", "").strip(),
                request.form["dob"],
                request.form["gender"],
                request.form["life_status"],
                request.form.get("city", "").strip(),
                request.form.get("address", "").strip(),
                request.form.get("education", "").strip(),
                request.form.get("occupation", "").strip(),
                request.form.get("social_link", "").strip(),
                request.form.get("other_link", "").strip(),
                user["id"],
            ),
        )
        db().commit()
        flash("Profile updated.", "success")
        return redirect(url_for("my_profile"))
    return render_template("edit_profile.html", person=user)


@app.route("/families", methods=["GET"])
@login_required
def families():
    user = current_user()
    if user["is_admin"]:
        return redirect(url_for("admin"))
    family_code = request.args.get("family_code", "").strip().upper()
    family = family_exists(family_code) if family_code else None
    layout = None
    relationships = []
    pending_request = None
    existing_membership = None
    if family:
        people = people_for_family(family_code)
        relationships = query_all("SELECT * FROM relationships WHERE family_code = ? AND status = 'approved'", (family_code,))
        focal_id = people[0]["id"] if people else user["id"]
        layout = tree_layout(people, relationships, focal_id)
        pending_request = query_one(
            "SELECT * FROM membership_requests WHERE person_id = ? AND family_code = ? AND status = 'pending'",
            (user["id"], family_code),
        )
        existing_membership = query_one(
            "SELECT * FROM family_memberships WHERE person_id = ? AND family_code = ? AND status = 'approved'",
            (user["id"], family_code),
        )
    elif family_code:
        flash("No active family found for this code.", "error")
    return render_template("families.html", family_code=family_code, family=family, layout=layout, relationships=relationships, pending_request=pending_request, existing_membership=existing_membership)


@app.route("/families/join", methods=["POST"])
@login_required
def join_family():
    user = current_user()
    if user["is_admin"]:
        abort(403)
    family_code = request.form["family_code"].strip().upper()
    if not family_exists(family_code):
        abort(404)
    member_type = request.form["member_type"]
    if member_type == "primary" and primary_family_code(user["id"]):
        flash("You already have a primary family. Join additional trees as secondary.", "error")
        return redirect(url_for("families", family_code=family_code))
    existing = query_one(
        "SELECT * FROM family_memberships WHERE person_id = ? AND family_code = ? AND status = 'approved'",
        (user["id"], family_code),
    )
    if existing:
        flash("You are already part of this family tree.", "success")
        return redirect(url_for("dashboard", family_code=family_code))
    pending = query_one(
        "SELECT * FROM membership_requests WHERE person_id = ? AND family_code = ? AND status = 'pending'",
        (user["id"], family_code),
    )
    if pending:
        flash("Your request is already pending approval.", "success")
        return redirect(url_for("families", family_code=family_code))
    db().execute(
        """
        INSERT INTO membership_requests (person_id, family_code, anchor_person_id, member_type, request_comment)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            user["id"],
            family_code,
            request.form.get("anchor_person_id"),
            member_type,
            request.form.get("request_comment", "").strip(),
        ),
    )
    db().commit()
    flash("Join request sent for approval.", "success")
    return redirect(url_for("families", family_code=family_code))


@app.route("/faq")
@login_required
def faq():
    return render_template("faq.html")


@app.route("/search", methods=["GET", "POST"])
@login_required
def search():
    results = []
    searched = False
    if request.method == "POST":
        searched = True
        search_type = request.form["search_type"]
        term = request.form["term"].strip()
        if search_type == "phone":
            if len(term) == 10 and term.isdigit():
                results = query_all("SELECT * FROM persons WHERE mobile = ? LIMIT 1", (term,))
            else:
                flash("Phone search needs a full 10 digit mobile number. Partial phone search is disabled.", "error")
        else:
            results = query_all("SELECT * FROM persons WHERE name LIKE ? ORDER BY name LIMIT 20", (f"%{term}%",))
    return render_template("search.html", results=results, searched=searched)


@app.route("/report-duplicate", methods=["POST"])
@login_required
def report_duplicate():
    conn = db()
    conn.execute(
        """
        INSERT INTO duplicate_reports (reporter_id, person_a_id, person_b_id, reason)
        VALUES (?, ?, ?, ?)
        """,
        (
            current_user()["id"],
            request.form["person_a_id"],
            request.form["person_b_id"],
            request.form.get("reason", "Looks like the same person"),
        ),
    )
    conn.commit()
    flash("Duplicate report sent to admin review.", "success")
    return redirect(url_for("search"))


@app.route("/admin", methods=["GET", "POST"])
@login_required
def admin():
    user = current_user()
    if not user["is_admin"]:
        abort(403)
    if request.method == "POST":
        action = request.form["action"]
        conn = db()
        comment = request.form.get("admin_comment", "").strip()
        if action == "approve_member":
            req = conn.execute("SELECT * FROM membership_requests WHERE id = ?", (request.form["request_id"],)).fetchone()
            if req and comment:
                if req["member_type"] == "primary":
                    existing_primary = conn.execute(
                        "SELECT id FROM family_memberships WHERE person_id = ? AND member_type = 'primary' AND status = 'approved'",
                        (req["person_id"],),
                    ).fetchone()
                    if existing_primary:
                        flash("Cannot approve as primary because this user already has a primary family.", "error")
                        return redirect(url_for("admin"))
                conn.execute(
                    """
                    INSERT OR REPLACE INTO family_memberships (person_id, family_code, anchor_person_id, member_type, status, approved_comment)
                    VALUES (?, ?, ?, ?, 'approved', ?)
                    """,
                    (req["person_id"], req["family_code"], req["anchor_person_id"], req["member_type"], comment),
                )
                conn.execute(
                    "UPDATE membership_requests SET status = 'approved', admin_comment = ? WHERE id = ?",
                    (comment, req["id"]),
                )
            else:
                flash("Approval comment is required.", "error")
                return redirect(url_for("admin"))
        elif action == "deny_member":
            if not comment:
                flash("Deny comment is required.", "error")
                return redirect(url_for("admin"))
            conn.execute(
                "UPDATE membership_requests SET status = 'denied', admin_comment = ? WHERE id = ?",
                (comment, request.form["request_id"]),
            )
        elif action == "create_family":
            code = request.form["family_code"].strip().upper()
            conn.execute("INSERT OR IGNORE INTO families (code, name) VALUES (?, ?)", (code, request.form["family_name"].strip()))
        elif action == "delete_family":
            code = request.form["family_code"].strip().upper()
            conn.execute("UPDATE families SET status = 'deleted' WHERE code = ?", (code,))
            conn.execute("UPDATE family_memberships SET status = 'deleted' WHERE family_code = ?", (code,))
        elif action == "delete_node":
            conn.execute("DELETE FROM persons WHERE id = ? AND is_admin = 0", (request.form["person_id"],))
            conn.execute("DELETE FROM family_memberships WHERE person_id = ?", (request.form["person_id"],))
            conn.execute("DELETE FROM relationships WHERE person_id = ? OR related_person_id = ?", (request.form["person_id"], request.form["person_id"]))
        elif action == "approve_relationship":
            conn.execute("UPDATE relationships SET status = 'approved' WHERE id = ?", (request.form["relationship_id"],))
        elif action == "close_duplicate":
            conn.execute("UPDATE duplicate_reports SET status = 'closed' WHERE id = ?", (request.form["report_id"],))
        conn.commit()
        flash("Admin action saved.", "success")
    pending_members = query_all(
        """
        SELECT mr.*, p.name, p.mobile, p.father_name, p.mother_name, p.dob, p.gender, p.city,
               anchor.name AS anchor_name
        FROM membership_requests mr
        JOIN persons p ON p.id = mr.person_id
        LEFT JOIN persons anchor ON anchor.id = mr.anchor_person_id
        WHERE mr.status = 'pending'
        ORDER BY mr.created_at DESC
        """
    )
    pending = query_all(
        """
        SELECT r.*, p.name AS person_name, rp.name AS relative_name
        FROM relationships r
        JOIN persons p ON p.id = r.person_id
        JOIN persons rp ON rp.id = r.related_person_id
        WHERE r.status = 'pending'
        ORDER BY r.created_at DESC
        """
    )
    families_list = query_all("SELECT * FROM families ORDER BY status, code")
    people = query_all("SELECT id, name, mobile, family_code FROM persons WHERE is_admin = 0 ORDER BY name LIMIT 50")
    reports = query_all(
        """
        SELECT d.*, a.name AS person_a, b.name AS person_b, reporter.name AS reporter
        FROM duplicate_reports d
        JOIN persons a ON a.id = d.person_a_id
        JOIN persons b ON b.id = d.person_b_id
        JOIN persons reporter ON reporter.id = d.reporter_id
        ORDER BY d.created_at DESC
        """
    )
    return render_template("admin.html", pending=pending, pending_members=pending_members, reports=reports, families=families_list, people=people)


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
