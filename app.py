import os
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "Waste2Worth.db")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-for-deployment")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('supplier','buyer','both')),
            business TEXT NOT NULL,
            location TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS listings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            quantity REAL NOT NULL,
            unit TEXT NOT NULL,
            quality TEXT NOT NULL,
            location TEXT NOT NULL,
            price REAL DEFAULT 0,
            status TEXT DEFAULT 'Available',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(supplier_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS material_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            listing_id INTEGER NOT NULL,
            buyer_id INTEGER NOT NULL,
            requested_quantity REAL NOT NULL,
            message TEXT DEFAULT '',
            status TEXT DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(listing_id) REFERENCES listings(id),
            FOREIGN KEY(buyer_id) REFERENCES users(id)
        );
        """)
        count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count == 0:
            demo_hash = generate_password_hash("demo123")
            db.execute("INSERT INTO users(name,email,password_hash,role,business,location) VALUES(?,?,?,?,?,?)",
                       ("Demo Supplier", "supplier@Waste2Worth.demo", demo_hash, "supplier", "Green Textiles Ltd.", "Visakhapatnam"))
            db.execute("INSERT INTO users(name,email,password_hash,role,business,location) VALUES(?,?,?,?,?,?)",
                       ("Demo Buyer", "buyer@Waste2Worth.demo", demo_hash, "buyer", "Circular Furniture Co.", "Visakhapatnam"))
            supplier_id = db.execute("SELECT id FROM users WHERE email=?", ("supplier@Waste2Worth.demo",)).fetchone()[0]
            db.execute("""INSERT INTO listings(supplier_id,title,category,description,quantity,unit,quality,location,price)
                          VALUES(?,?,?,?,?,?,?,?,?)""",
                       (supplier_id, "Cotton fabric offcuts", "Textile", "Clean cotton fabric offcuts suitable for upholstery, cushions and craft production.", 500, "kg", "Clean, dry; mixed sizes", "Visakhapatnam", 35))
            db.execute("""INSERT INTO listings(supplier_id,title,category,description,quantity,unit,quality,location,price)
                          VALUES(?,?,?,?,?,?,?,?,?)""",
                       (supplier_id, "Reusable HDPE plastic scraps", "Plastic", "Sorted HDPE production scraps. Buyer should confirm grade before collection.", 250, "kg", "Sorted; dry; grade to be verified", "Anakapalle", 22))

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def current_user():
    if "user_id" not in session:
        return None
    with get_db() as db:
        return db.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()

@app.context_processor
def inject_user():
    return {"current_user": current_user()}

@app.route("/")
def index():
    with get_db() as db:
        listings = db.execute("""SELECT l.*, u.business FROM listings l JOIN users u ON u.id=l.supplier_id
                                 WHERE l.status='Available' ORDER BY l.created_at DESC LIMIT 3""").fetchall()
        stats = db.execute("""SELECT COUNT(*) AS listing_count, COALESCE(SUM(quantity),0) AS quantity
                              FROM listings WHERE status='Available'""").fetchone()
        completed = db.execute("""SELECT COALESCE(SUM(mr.requested_quantity),0) FROM material_requests mr
                                  WHERE mr.status='Completed'""").fetchone()[0]
    return render_template("index.html", listings=listings, stats=stats, completed=completed)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "")
        business = request.form.get("business", "").strip()
        location = request.form.get("location", "").strip()
        if not all([name, email, password, role, business, location]):
            flash("Please complete every field.", "danger")
            return render_template("register.html")
        if len(password) < 6:
            flash("Password must contain at least 6 characters.", "danger")
            return render_template("register.html")
        if role not in ("supplier", "buyer", "both"):
            abort(400)
        try:
            with get_db() as db:
                cur = db.execute("""INSERT INTO users(name,email,password_hash,role,business,location)
                                    VALUES(?,?,?,?,?,?)""",
                                 (name, email, generate_password_hash(password), role, business, location))
                session["user_id"] = cur.lastrowid
            flash("Your account has been created.", "success")
            return redirect(url_for("dashboard"))
        except sqlite3.IntegrityError:
            flash("That email is already registered. Please log in.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with get_db() as db:
            user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash("Welcome back!", "success")
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    with get_db() as db:
        if user["role"] in ("supplier", "both"):
            listings = db.execute("SELECT * FROM listings WHERE supplier_id=? ORDER BY created_at DESC", (user["id"],)).fetchall()
            incoming = db.execute("""SELECT mr.*, l.title, u.business AS buyer_business
                                     FROM material_requests mr JOIN listings l ON l.id=mr.listing_id
                                     JOIN users u ON u.id=mr.buyer_id WHERE l.supplier_id=?
                                     ORDER BY mr.created_at DESC""", (user["id"],)).fetchall()
        else:
            listings, incoming = [], []
        outgoing = db.execute("""SELECT mr.*, l.title, l.location, u.business AS supplier_business
                                 FROM material_requests mr JOIN listings l ON l.id=mr.listing_id
                                 JOIN users u ON u.id=l.supplier_id WHERE mr.buyer_id=?
                                 ORDER BY mr.created_at DESC""", (user["id"],)).fetchall()
    return render_template("dashboard.html", user=user, listings=listings, incoming=incoming, outgoing=outgoing)

@app.route("/marketplace")
def marketplace():
    category = request.args.get("category", "").strip()
    q = request.args.get("q", "").strip()
    with get_db() as db:
        sql = """SELECT l.*, u.business, u.name AS contact_name FROM listings l
                 JOIN users u ON u.id=l.supplier_id WHERE l.status='Available'"""
        params = []
        if category:
            sql += " AND l.category=?"
            params.append(category)
        if q:
            sql += " AND (l.title LIKE ? OR l.description LIKE ? OR l.location LIKE ?)"
            params.extend([f"%{q}%"] * 3)
        sql += " ORDER BY l.created_at DESC"
        listings = db.execute(sql, params).fetchall()
        categories = db.execute("SELECT DISTINCT category FROM listings ORDER BY category").fetchall()
    return render_template("marketplace.html", listings=listings, categories=categories, selected=category, q=q)

@app.route("/listing/new", methods=["GET", "POST"])
@login_required
def new_listing():
    user = current_user()
    if user["role"] not in ("supplier", "both"):
        flash("A supplier or both-role account is required to publish materials.", "warning")
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        fields = [request.form.get(k, "").strip() for k in
                  ("title", "category", "description", "quantity", "unit", "quality", "location", "price")]
        title, category, description, quantity, unit, quality, location, price = fields
        try:
            qty = float(quantity)
            cost = float(price or 0)
            if qty <= 0 or cost < 0:
                raise ValueError
        except ValueError:
            flash("Enter a valid positive quantity and a price of zero or more.", "danger")
            return render_template("new_listing.html")
        if not all([title, category, description, unit, quality, location]):
            flash("Please complete all required fields.", "danger")
            return render_template("new_listing.html")
        with get_db() as db:
            db.execute("""INSERT INTO listings(supplier_id,title,category,description,quantity,unit,quality,location,price)
                          VALUES(?,?,?,?,?,?,?,?,?)""",
                       (user["id"], title, category, description, qty, unit, quality, location, cost))
        flash("Material listing published successfully.", "success")
        return redirect(url_for("marketplace"))
    return render_template("new_listing.html")

@app.route("/listing/<int:listing_id>")
def listing_detail(listing_id):
    with get_db() as db:
        listing = db.execute("""SELECT l.*, u.business, u.location AS business_location
                                FROM listings l JOIN users u ON u.id=l.supplier_id WHERE l.id=?""",
                             (listing_id,)).fetchone()
    if not listing:
        abort(404)
    return render_template("listing_detail.html", listing=listing)

@app.route("/listing/<int:listing_id>/request", methods=["POST"])
@login_required
def request_material(listing_id):
    user = current_user()
    if user["role"] not in ("buyer", "both"):
        flash("A buyer or both-role account is required to request materials.", "warning")
        return redirect(url_for("listing_detail", listing_id=listing_id))
    try:
        qty = float(request.form.get("quantity", "0"))
    except ValueError:
        qty = 0
    message = request.form.get("message", "").strip()
    with get_db() as db:
        listing = db.execute("SELECT * FROM listings WHERE id=? AND status='Available'", (listing_id,)).fetchone()
        if not listing:
            abort(404)
        if qty <= 0 or qty > listing["quantity"]:
            flash(f"Enter a quantity greater than zero and no more than {listing['quantity']} {listing['unit']}.", "danger")
            return redirect(url_for("listing_detail", listing_id=listing_id))
        if listing["supplier_id"] == user["id"]:
            flash("You cannot request your own listing.", "warning")
            return redirect(url_for("listing_detail", listing_id=listing_id))
        db.execute("""INSERT INTO material_requests(listing_id,buyer_id,requested_quantity,message)
                      VALUES(?,?,?,?)""", (listing_id, user["id"], qty, message))
    flash("Your request has been sent to the supplier.", "success")
    return redirect(url_for("dashboard"))

@app.route("/request/<int:request_id>/<action>", methods=["POST"])
@login_required
def update_request(request_id, action):
    user = current_user()
    allowed = {"accept": "Accepted", "reject": "Rejected", "complete": "Completed"}
    if action not in allowed:
        abort(400)
    with get_db() as db:
        row = db.execute("""SELECT mr.*, l.supplier_id FROM material_requests mr
                            JOIN listings l ON l.id=mr.listing_id WHERE mr.id=?""", (request_id,)).fetchone()
        if not row:
            abort(404)
        is_supplier = row["supplier_id"] == user["id"]
        is_buyer = row["buyer_id"] == user["id"]
        if action in ("accept", "reject") and not is_supplier:
            abort(403)
        if action == "complete" and not (is_supplier or is_buyer):
            abort(403)
        if action == "complete" and row["status"] != "Accepted":
            flash("Only accepted requests can be marked completed.", "warning")
            return redirect(url_for("dashboard"))
        db.execute("UPDATE material_requests SET status=? WHERE id=?", (allowed[action], request_id))
        if action == "complete":
            db.execute("UPDATE listings SET quantity=MAX(0, quantity-?) WHERE id=?",
                       (row["requested_quantity"], row["listing_id"]))
            db.execute("UPDATE listings SET status='Unavailable' WHERE id=? AND quantity<=0",
                       (row["listing_id"],))
    flash(f"Request marked {allowed[action].lower()}.", "success")
    return redirect(url_for("dashboard"))

@app.route("/impact")
def impact():
    with get_db() as db:
        completed = db.execute("""SELECT COALESCE(SUM(requested_quantity),0) AS total,
                                  COUNT(*) AS exchanges FROM material_requests WHERE status='Completed'""").fetchone()
        categories = db.execute("""SELECT l.category, SUM(mr.requested_quantity) AS amount
                                   FROM material_requests mr JOIN listings l ON l.id=mr.listing_id
                                   WHERE mr.status='Completed' GROUP BY l.category ORDER BY amount DESC""").fetchall()
    return render_template("impact.html", completed=completed, categories=categories)

@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", code=404, message="We couldn't find that page."), 404

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
