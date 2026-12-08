
import sqlite3

connection = sqlite3.connect("database.db")
cursor = connection.cursor()

# Users table
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    role TEXT DEFAULT 'User',
    created_at DATE DEFAULT CURRENT_DATE
)
""")

# Orders table
cursor.execute("""
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL,
    amount REAL NOT NULL,
    status TEXT NOT NULL,
    order_date DATE DEFAULT CURRENT_DATE,
    FOREIGN KEY (customer_id) REFERENCES users(id)
)
""")

# Sample users
cursor.executemany("""
INSERT OR IGNORE INTO users (name, email, role)
VALUES (?, ?, ?)
""", [
    ("Alex Johnson", "alex@example.com", "User"),
    ("Sarah Williams", "sarah@example.com", "User"),
    ("Michael Brown", "michael@example.com", "User"),
    ("Dilan Morgan", "dilan@example.com", "Admin"),
    ("Emma Davis", "emma@example.com", "User")
])

# Sample orders
cursor.executemany("""
INSERT INTO orders (customer_id, amount, status)
VALUES (?, ?, ?)
""", [
    (1, 12500, "Completed"),
    (2, 8200, "Pending"),
    (3, 15800, "Completed"),
    (5, 6400, "Processing"),
    (1, 9200, "Completed")
])

connection.commit()
connection.close()

print("Database and tables created successfully!")
