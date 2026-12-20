
from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3

app = Flask(__name__)
app.secret_key = "agricycle-ai-demo-secret"

DATABASE = "agricycle.db"


# Agricultural waste reuse suggestions
REUSE_GUIDE = {
    "Sugarcane Bagasse": [
        "Paper and cardboard production",
        "Biomass energy generation",
        "Compost and organic manure"
    ],
    "Cotton Stalk": [
        "Biomass fuel",
        "Particle board production",
        "Composting"
    ],
    "Rice Husk": [
        "Rice husk ash for construction materials",
        "Biomass energy",
        "Animal bedding"
    ],
    "Wheat Straw": [
        "Animal feed and bedding",
        "Composting",
        "Biofuel production"
    ],
    "Soybean Residue": [
        "Animal feed",
        "Composting",
        "Biomass energy"
    ],
    "Groundnut Shells": [
        "Biomass fuel",
        "Compost",
        "Particle board production"
    ],
    "Other": [
        "Composting, where suitable",
        "Explore local biomass or recycling uses"
    ]
}


# Connect to database
def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


# Create database tables
def initialize_database():
    connection = get_db()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS waste_listings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            farmer_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            waste_type TEXT NOT NULL,
            quantity REAL NOT NULL,
            location TEXT NOT NULL,
            availability TEXT NOT NULL
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS industry_demands (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            industry_name TEXT NOT NULL,
            contact TEXT NOT NULL,
            waste_type TEXT NOT NULL,
            required_quantity REAL NOT NULL,
            location TEXT NOT NULL,
            intended_use TEXT NOT NULL
        )
    """)

    connection.commit()
    connection.close()


initialize_database()


# Homepage
@app.route("/")
def home():
    return render_template("index.html")


# Farmer Portal
@app.route("/farmer")
def farmer():
    return render_template("farmer.html")


# Save farmer waste listing
@app.route("/submit-waste", methods=["POST"])
def submit_waste():
    farmer_name = request.form.get("farmer_name", "").strip()
    phone = request.form.get("phone", "").strip()
    waste_type = request.form.get("waste_type", "").strip()
    location = request.form.get("location", "").strip()
    availability = request.form.get("availability", "").strip()

    try:
        quantity = float(request.form.get("quantity", 0))
    except (ValueError, TypeError):
        quantity = 0

    if not all([farmer_name, phone, waste_type, location, availability]) or quantity <= 0:
        flash("Please enter valid information in every field.", "error")
        return redirect(url_for("farmer"))

    connection = get_db()
    connection.execute("""
        INSERT INTO waste_listings
        (farmer_name, phone, waste_type, quantity, location, availability)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (farmer_name, phone, waste_type, quantity, location, availability))

    connection.commit()
    connection.close()

    flash("Your agricultural waste listing has been saved successfully!", "success")
    return redirect(url_for("farmer"))


# Industry Portal
@app.route("/industry")
def industry():
    return render_template("industry.html")


# Save industry requirement
@app.route("/submit-demand", methods=["POST"])
def submit_demand():
    industry_name = request.form.get("industry_name", "").strip()
    contact = request.form.get("contact", "").strip()
    waste_type = request.form.get("waste_type", "").strip()
    location = request.form.get("location", "").strip()
    intended_use = request.form.get("intended_use", "").strip()

    try:
        required_quantity = float(request.form.get("required_quantity", 0))
    except (ValueError, TypeError):
        required_quantity = 0

    if not all([industry_name, contact, waste_type, location, intended_use]) or required_quantity <= 0:
        flash("Please enter valid information in every field.", "error")
        return redirect(url_for("industry"))

    connection = get_db()
    connection.execute("""
        INSERT INTO industry_demands
        (industry_name, contact, waste_type, required_quantity, location, intended_use)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (industry_name, contact, waste_type, required_quantity, location, intended_use))

    connection.commit()
    connection.close()

    flash("Your industry requirement has been saved successfully!", "success")
    return redirect(url_for("industry"))


# AI Recommendations
@app.route("/recommendations")
def recommendations():
    connection = get_db()
    listings = connection.execute("""
        SELECT * FROM waste_listings ORDER BY id DESC
    """).fetchall()
    connection.close()

    results = []

    for listing in listings:
        suggestions = REUSE_GUIDE.get(
            listing["waste_type"],
            REUSE_GUIDE["Other"]
        )

        results.append({
            "listing": listing,
            "suggestions": suggestions
        })

    return render_template("recommendations.html", results=results)


# Smart Matching
@app.route("/matching")
def matching():
    connection = get_db()

    listings = connection.execute(
        "SELECT * FROM waste_listings"
    ).fetchall()

    demands = connection.execute(
        "SELECT * FROM industry_demands"
    ).fetchall()

    connection.close()

    matches = []

    for listing in listings:
        for demand in demands:

            # 1. Check waste type
            if listing["waste_type"].strip().lower() != demand["waste_type"].strip().lower():
                continue

            available = float(listing["quantity"])
            required = float(demand["required_quantity"])

            # Skip insufficient quantities
            if available < required:
                continue

            # 2. Waste type score
            waste_score = 40

            # 3. Quantity score
            quantity_score = min(
                (available / required) * 35,
                35
            )

            # 4. Location score
            farmer_location = listing["location"].strip().lower()
            industry_location = demand["location"].strip().lower()

            if farmer_location == industry_location:
                location_score = 25
            else:
                location_score = 10

            # Calculate total score
            total_score = round(
                waste_score + quantity_score + location_score
            )

            matches.append({
                "farmer": listing,
                "industry": demand,
                "score": total_score,
                "waste_score": waste_score,
                "quantity_score": round(quantity_score),
                "location_score": location_score,
                "same_location": farmer_location == industry_location
            })

    matches.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return render_template(
        "matching.html",
        matches=matches
    )
@app.route("/dashboard")
def dashboard():
    connection = get_db()

    # Total farmer listings
    total_listings = connection.execute(
        "SELECT COUNT(*) FROM waste_listings"
    ).fetchone()[0]

    # Total industry requirements
    total_demands = connection.execute(
        "SELECT COUNT(*) FROM industry_demands"
    ).fetchone()[0]

    # Total waste quantity listed
    total_waste = connection.execute(
        "SELECT COALESCE(SUM(quantity), 0) FROM waste_listings"
    ).fetchone()[0]

    # Potential matches: same waste type and sufficient quantity
    total_matches = connection.execute("""
        SELECT COUNT(*)
        FROM waste_listings AS w
        JOIN industry_demands AS d
        ON LOWER(TRIM(w.waste_type)) = LOWER(TRIM(d.waste_type))
        WHERE w.quantity >= d.required_quantity
    """).fetchone()[0]

    # Waste quantity grouped by category
    waste_categories = connection.execute("""
        SELECT waste_type, SUM(quantity) AS total_quantity
        FROM waste_listings
        GROUP BY waste_type
        ORDER BY total_quantity DESC
    """).fetchall()

    # Latest farmer listings
    recent_farmers = connection.execute("""
        SELECT * FROM waste_listings
        ORDER BY id DESC LIMIT 5
    """).fetchall()

    # Latest industry requirements
    recent_industries = connection.execute("""
        SELECT * FROM industry_demands
        ORDER BY id DESC LIMIT 5
    """).fetchall()

    connection.close()

    return render_template(
        "dashboard.html",
        total_listings=total_listings,
        total_demands=total_demands,
        total_waste=total_waste,
        total_matches=total_matches,
        waste_categories=waste_categories,
        recent_farmers=recent_farmers,
        recent_industries=recent_industries
    )
if __name__ == "__main__":
    app.run(debug=True)
