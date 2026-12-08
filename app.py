import os
print("DATABASE PATH:", os.path.abspath("database.db"))
import math
import sqlite3
import click
from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "").lower() == "true",
)

MIN_PASSWORD_LENGTH = 12


def get_db_connection():
    connection = sqlite3.connect("database.db")
    connection.row_factory = sqlite3.Row
    columns = connection.execute("PRAGMA table_info(users)").fetchall()
    if not any(column["name"] == "password_hash" for column in columns):
        connection.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
        connection.commit()
    return connection


@app.before_request
def require_login():
    if request.endpoint in {"login", "logout", "static"}:
        return None

    if not session.get("user_id"):
        return redirect(url_for("login"))

    return None


@app.after_request
def prevent_page_caching(response):
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("home"))

    error = None
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        connection = get_db_connection()
        user = connection.execute(
            "SELECT id, password_hash FROM users WHERE lower(email) = lower(?)",
            (email,)
        ).fetchone()
        connection.close()

        if (
            user
            and user["password_hash"]
            and check_password_hash(user["password_hash"], password)
        ):
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("home"))

        error = "Invalid email or password."

    return render_template(
        "login.html",
        error=error,
        logged_out=request.args.get("logged_out") == "1"
    )


@app.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    return redirect(url_for("login", logged_out="1"))


@app.cli.command("set-admin-password")
def set_admin_password():
    """Set or reset the password for an existing admin account."""
    email = click.prompt("Admin email").strip()
    password = click.prompt(
        "New password",
        hide_input=True,
        confirmation_prompt=True
    )
    if len(password) < MIN_PASSWORD_LENGTH:
        raise click.ClickException(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
        )

    connection = get_db_connection()
    cursor = connection.execute(
        """
        UPDATE users
        SET password_hash = ?
        WHERE lower(email) = lower(?) AND role = 'Admin'
        """,
        (generate_password_hash(password), email)
    )
    connection.commit()
    connection.close()

    if cursor.rowcount == 0:
        raise click.ClickException("No admin account exists with that email address.")
    click.echo("Admin password updated.")


@app.route("/")
def home():
    connection = get_db_connection()

    total_users = connection.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    total_orders = connection.execute(
        "SELECT COUNT(*) FROM orders"
    ).fetchone()[0]

    total_revenue = connection.execute(
        "SELECT SUM(amount) FROM orders WHERE status = 'Completed'"
    ).fetchone()[0]

    pending_orders = connection.execute(
        "SELECT COUNT(*) FROM orders WHERE status = 'Pending'"
    ).fetchone()[0]

    recent_orders = connection.execute("""
        SELECT
            orders.id,
            users.name,
            orders.amount,
            orders.status,
            orders.order_date
        FROM orders
        JOIN users ON orders.customer_id = users.id
        ORDER BY orders.id DESC
        LIMIT 5
    """).fetchall()

    # Get completed order amounts for the chart
    revenue_data = connection.execute("""
        SELECT id, amount
        FROM orders
        WHERE status = 'Completed'
        ORDER BY id ASC
        LIMIT 7
    """).fetchall()
    admin = connection.execute("""
        SELECT name, email, role
        FROM users
        WHERE role = 'Admin'
        LIMIT 1
    """).fetchone()
    connection.close()

    chart_labels = [f"Order #{row['id']}" for row in revenue_data]
    chart_values = [row["amount"] for row in revenue_data]
    print("ADMIN DATA:", dict(admin) if admin else "No admin found")
    return render_template(
        "index.html",
        admin=admin,
        total_users=total_users,
        total_orders=total_orders,
        total_revenue=total_revenue or 0,
        pending_orders=pending_orders,
        recent_orders=recent_orders,
        chart_labels=chart_labels,
        chart_values=chart_values
    )
@app.route("/users", methods=["GET", "POST"])
def users():
    connection = get_db_connection()

    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip()
        role = request.form["role"]
        password = request.form.get("password", "")

        if not name or not email or role not in ["User", "Admin"]:
            connection.close()
            return "Invalid user details.", 400
        if len(password) < MIN_PASSWORD_LENGTH:
            connection.close()
            return f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.", 400

        if name and email and role:
            try:
                connection.execute("""
                    INSERT INTO users (name, email, role, password_hash)
                    VALUES (?, ?, ?, ?)
                """, (name, email, role, generate_password_hash(password)))

                connection.commit()

            except sqlite3.IntegrityError:
                connection.close()
                return "This email address already exists.", 400

        connection.close()
        return redirect(url_for("users"))

    all_users = connection.execute("""
        SELECT id, name, email, role, created_at
        FROM users
        ORDER BY id DESC
    """).fetchall()

    connection.close()

    return render_template("users.html", users=all_users)
@app.route("/delete-user/<int:user_id>", methods=["POST"])
def delete_user(user_id):
    connection = get_db_connection()

    user = connection.execute(
        "SELECT role FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()

    if user is None:
        connection.close()
        return "User not found.", 404

    if user["role"] == "Admin":
        connection.close()
        return "Admin accounts cannot be deleted.", 403

    connection.execute(
        "DELETE FROM users WHERE id = ?",
        (user_id,)
    )

    connection.commit()
    connection.close()

    return redirect(url_for("users"))
@app.route("/edit-user/<int:user_id>", methods=["GET", "POST"])
def edit_user(user_id):
    connection = get_db_connection()

    user = connection.execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()

    if user is None:
        connection.close()
        return "User not found.", 404

    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip()
        role = request.form["role"]
        password = request.form.get("password", "")

        if not name or not email or role not in ["User", "Admin"]:
            connection.close()
            return "Invalid user details.", 400
        if password and len(password) < MIN_PASSWORD_LENGTH:
            connection.close()
            return f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.", 400

        try:
            if password:
                connection.execute("""
                    UPDATE users
                    SET name = ?, email = ?, role = ?, password_hash = ?
                    WHERE id = ?
                """, (
                    name,
                    email,
                    role,
                    generate_password_hash(password),
                    user_id
                ))
            else:
                connection.execute("""
                    UPDATE users
                    SET name = ?, email = ?, role = ?
                    WHERE id = ?
                """, (name, email, role, user_id))

            connection.commit()

        except sqlite3.IntegrityError:
            connection.close()
            return "This email address is already in use.", 400

        connection.close()
        return redirect(url_for("users"))

    connection.close()
    return render_template("edit_user.html", user=user)
@app.route("/orders", methods=["GET", "POST"])
def orders():
    connection = get_db_connection()

    if request.method == "POST":
        order_id = request.form["order_id"]
        status = request.form["status"]

        if status not in ["Pending", "Processing", "Completed"]:
            connection.close()
            return "Invalid order status.", 400

        connection.execute("""
            UPDATE orders
            SET status = ?
            WHERE id = ?
        """, (status, order_id))

        connection.commit()
        connection.close()

        return redirect(url_for("orders"))

    current_user = connection.execute(
        "SELECT role FROM users WHERE id = ?",
        (session["user_id"],)
    ).fetchone()
    customers = connection.execute("""
        SELECT id, name, email
        FROM users
        WHERE role = 'User'
        ORDER BY name
    """).fetchall()
    admin = connection.execute("""
        SELECT name, email, role
        FROM users
        WHERE role = 'Admin'
        LIMIT 1
    """).fetchone()

    all_orders = connection.execute("""
        SELECT
            orders.id,
            users.name,
            orders.amount,
            orders.status,
            orders.order_date
        FROM orders
        JOIN users ON orders.customer_id = users.id
        ORDER BY orders.id DESC
    """).fetchall()

    connection.close()

    return render_template(
        "orders.html",
        orders=all_orders,
        customers=customers,
        admin=admin,
        can_create_orders=current_user is not None and current_user["role"] == "Admin"
    )


@app.route("/orders/create", methods=["POST"])
def create_order():
    connection = get_db_connection()
    current_user = connection.execute(
        "SELECT role FROM users WHERE id = ?",
        (session["user_id"],)
    ).fetchone()

    if current_user is None or current_user["role"] != "Admin":
        connection.close()
        return "Only admins can record orders.", 403

    try:
        customer_id = int(request.form.get("customer_id", ""))
        amount = float(request.form.get("amount", ""))
    except ValueError:
        connection.close()
        return "Enter a valid customer and order amount.", 400

    if customer_id <= 0 or not math.isfinite(amount) or amount <= 0:
        connection.close()
        return "Enter a valid customer and a positive order amount.", 400

    customer = connection.execute(
        "SELECT id FROM users WHERE id = ? AND role = 'User'",
        (customer_id,)
    ).fetchone()
    if customer is None:
        connection.close()
        return "Select a valid user for this order.", 400

    connection.execute("""
        INSERT INTO orders (customer_id, amount, status)
        VALUES (?, ?, 'Pending')
    """, (customer_id, amount))
    connection.commit()
    connection.close()

    return redirect(url_for("orders"))

@app.route("/delete-order/<int:order_id>", methods=["POST"])
def delete_order(order_id):
    connection = get_db_connection()

    order = connection.execute(
        "SELECT id FROM orders WHERE id = ?",
        (order_id,)
    ).fetchone()

    if order is None:
        connection.close()
        return "Order not found.", 404

    connection.execute(
        "DELETE FROM orders WHERE id = ?",
        (order_id,)
    )

    connection.commit()
    connection.close()

    return redirect(url_for("orders"))

@app.route("/analytics")
def analytics():
    connection = get_db_connection()

    status_summary = connection.execute("""
        SELECT status, COUNT(*) AS total
        FROM orders
        GROUP BY status
    """).fetchall()

    revenue_summary = connection.execute("""
        SELECT SUM(amount)
        FROM orders
        WHERE status = 'Completed'
    """).fetchone()[0]

    connection.close()

    return render_template(
        "analytics.html",
        status_summary=status_summary,
        revenue_summary=revenue_summary or 0
    )
@app.route("/settings", methods=["GET", "POST"])
def settings():
    connection = get_db_connection()

    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip()

        if name and email:
            try:
                connection.execute("""
                    UPDATE users
                    SET name = ?, email = ?
                    WHERE role = 'Admin'
                """, (name, email))

                connection.commit()
            except sqlite3.IntegrityError:
                connection.close()
                return "This email address is already in use.", 400

        connection.close()
        return redirect(url_for("settings"))

    admin = connection.execute("""
        SELECT name, email, role
        FROM users
        WHERE role = 'Admin'
        LIMIT 1
        
    """).fetchone()

    connection.close()

    return render_template("settings.html", admin=admin)



if __name__ == "__main__":
    app.run(debug=True)

