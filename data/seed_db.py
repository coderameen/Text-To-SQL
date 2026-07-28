"""
Generates a realistic sample e-commerce SQLite database for the text-to-SQL demo.

Schema:
    categories(category_id, category_name)
    products(product_id, product_name, category_id, unit_price, unit_cost)
    customers(customer_id, first_name, last_name, email, city, state, country, signup_date)
    orders(order_id, customer_id, order_date, status)
    order_items(order_item_id, order_id, product_id, quantity, unit_price)

Run with:  python data/seed_db.py
"""
import os
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

random.seed(42)

BASE_DIR = Path(__file__).resolve().parent.parent


def resolve_db_path() -> Path:
    env_path = os.environ.get("DATABASE_PATH", "data/ecommerce.db")
    path = Path(env_path)
    if not path.is_absolute():
        path = BASE_DIR / path
    return path

SCHEMA_SQL = """
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS categories;

CREATE TABLE categories (
    category_id   INTEGER PRIMARY KEY,
    category_name TEXT NOT NULL
);

CREATE TABLE products (
    product_id   INTEGER PRIMARY KEY,
    product_name TEXT NOT NULL,
    category_id  INTEGER NOT NULL REFERENCES categories(category_id),
    unit_price   REAL NOT NULL,
    unit_cost    REAL NOT NULL
);

CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    first_name  TEXT NOT NULL,
    last_name   TEXT NOT NULL,
    email       TEXT NOT NULL,
    city        TEXT NOT NULL,
    state       TEXT NOT NULL,
    country     TEXT NOT NULL,
    signup_date TEXT NOT NULL
);

CREATE TABLE orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    order_date  TEXT NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('completed', 'pending', 'cancelled', 'refunded'))
);

CREATE TABLE order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id      INTEGER NOT NULL REFERENCES orders(order_id),
    product_id    INTEGER NOT NULL REFERENCES products(product_id),
    quantity      INTEGER NOT NULL,
    unit_price    REAL NOT NULL
);
"""

CATEGORIES = [
    "Electronics", "Clothing", "Home & Kitchen", "Sports & Outdoors", "Books", "Beauty",
]

PRODUCTS_BY_CATEGORY = {
    "Electronics": [
        ("Wireless Earbuds", 59.99, 22.00), ("Bluetooth Speaker", 39.99, 15.00),
        ("Smartwatch", 129.99, 55.00), ("4K Action Camera", 89.99, 40.00),
        ("Laptop Stand", 24.99, 9.00), ("Mechanical Keyboard", 74.99, 30.00),
        ("USB-C Hub", 19.99, 7.00), ("Portable Power Bank", 29.99, 11.00),
    ],
    "Clothing": [
        ("Men's Running Shoes", 64.99, 26.00), ("Women's Yoga Pants", 34.99, 12.00),
        ("Unisex Hoodie", 44.99, 17.00), ("Winter Jacket", 99.99, 42.00),
        ("Cotton T-Shirt (3-Pack)", 22.99, 8.00), ("Denim Jeans", 54.99, 21.00),
    ],
    "Home & Kitchen": [
        ("Stainless Steel Cookware Set", 149.99, 65.00), ("Air Fryer", 79.99, 33.00),
        ("Coffee Maker", 49.99, 19.00), ("Memory Foam Pillow", 27.99, 10.00),
        ("Robot Vacuum", 199.99, 90.00), ("Knife Set", 39.99, 14.00),
    ],
    "Sports & Outdoors": [
        ("Yoga Mat", 24.99, 8.00), ("Adjustable Dumbbell Set", 119.99, 50.00),
        ("Camping Tent (4-Person)", 89.99, 38.00), ("Insulated Water Bottle", 18.99, 6.00),
        ("Hiking Backpack", 64.99, 25.00),
    ],
    "Books": [
        ("The Data Analyst's Handbook", 29.99, 9.00), ("SQL for Beginners", 24.99, 7.00),
        ("Modern Marketing Strategy", 19.99, 6.00), ("Atomic Habits (Paperback)", 16.99, 5.00),
    ],
    "Beauty": [
        ("Vitamin C Serum", 21.99, 6.50), ("Electric Facial Cleanser", 34.99, 13.00),
        ("Hair Dryer", 44.99, 18.00), ("Skincare Gift Set", 59.99, 22.00),
    ],
}

FIRST_NAMES = [
    "James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda",
    "David", "Elizabeth", "William", "Barbara", "Priya", "Arjun", "Wei", "Fatima",
    "Carlos", "Sofia", "Liam", "Emma", "Noah", "Olivia", "Ethan", "Ava", "Mason", "Isabella",
]
LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Sharma", "Chen", "Khan", "Lopez", "Wilson", "Anderson",
    "Thomas", "Taylor", "Moore", "Jackson",
]
CITIES = [
    ("New York", "NY", "USA"), ("Los Angeles", "CA", "USA"), ("Chicago", "IL", "USA"),
    ("Houston", "TX", "USA"), ("Phoenix", "AZ", "USA"), ("Seattle", "WA", "USA"),
    ("Austin", "TX", "USA"), ("Denver", "CO", "USA"), ("Miami", "FL", "USA"),
    ("Boston", "MA", "USA"), ("Toronto", "ON", "Canada"), ("Vancouver", "BC", "Canada"),
    ("London", "ENG", "UK"), ("Manchester", "ENG", "UK"),
]

START_DATE = date(2024, 1, 1)
END_DATE = date(2025, 12, 31)
TOTAL_DAYS = (END_DATE - START_DATE).days

# Relative order-volume weight per calendar month to create a realistic,
# non-uniform "best month" (Nov/Dec holiday spike, Jan/Feb slump).
MONTH_WEIGHTS = {
    1: 0.7, 2: 0.65, 3: 0.85, 4: 0.9, 5: 0.95, 6: 1.0,
    7: 1.0, 8: 0.95, 9: 1.0, 10: 1.15, 11: 1.6, 12: 1.85,
}


def random_date_weighted() -> date:
    while True:
        offset = random.randint(0, TOTAL_DAYS)
        d = START_DATE + timedelta(days=offset)
        if random.random() < MONTH_WEIGHTS[d.month] / max(MONTH_WEIGHTS.values()):
            return d


def build_products(cur):
    category_ids = {}
    for name in CATEGORIES:
        cur.execute("INSERT INTO categories (category_name) VALUES (?)", (name,))
        category_ids[name] = cur.lastrowid

    product_ids = []
    for category, items in PRODUCTS_BY_CATEGORY.items():
        for product_name, price, cost in items:
            cur.execute(
                "INSERT INTO products (product_name, category_id, unit_price, unit_cost) "
                "VALUES (?, ?, ?, ?)",
                (product_name, category_ids[category], price, cost),
            )
            product_ids.append(cur.lastrowid)
    return product_ids


def build_customers(cur, count=60):
    customer_ids = []
    used_emails = set()
    for _ in range(count):
        first = random.choice(FIRST_NAMES)
        last = random.choice(LAST_NAMES)
        city, state, country = random.choice(CITIES)
        email = f"{first.lower()}.{last.lower()}{random.randint(1, 999)}@example.com"
        while email in used_emails:
            email = f"{first.lower()}.{last.lower()}{random.randint(1, 999)}@example.com"
        used_emails.add(email)
        signup = START_DATE - timedelta(days=random.randint(0, 400))
        cur.execute(
            "INSERT INTO customers (first_name, last_name, email, city, state, country, signup_date) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (first, last, email, city, state, country, signup.isoformat()),
        )
        customer_ids.append(cur.lastrowid)
    return customer_ids


def build_orders_and_items(cur, customer_ids, product_ids, order_count=650):
    status_choices = ["completed"] * 85 + ["pending"] * 5 + ["cancelled"] * 6 + ["refunded"] * 4
    order_item_id = 0
    for _ in range(order_count):
        customer_id = random.choice(customer_ids)
        order_date = random_date_weighted()
        status = random.choice(status_choices)
        cur.execute(
            "INSERT INTO orders (customer_id, order_date, status) VALUES (?, ?, ?)",
            (customer_id, order_date.isoformat(), status),
        )
        order_id = cur.lastrowid

        num_items = random.choices([1, 2, 3, 4, 5], weights=[35, 30, 20, 10, 5])[0]
        chosen_products = random.sample(product_ids, k=min(num_items, len(product_ids)))
        for product_id in chosen_products:
            cur.execute("SELECT unit_price FROM products WHERE product_id = ?", (product_id,))
            base_price = cur.fetchone()[0]
            quantity = random.choices([1, 2, 3], weights=[70, 22, 8])[0]
            order_item_id += 1
            cur.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) "
                "VALUES (?, ?, ?, ?)",
                (order_id, product_id, quantity, base_price),
            )


def seed_database(db_path: Path | None = None, force: bool = False) -> Path:
    """Create the sample database. Skips if it already exists unless force=True."""
    target = db_path or resolve_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)

    if target.exists() and not force:
        return target

    if target.exists() and force:
        target.unlink()

    conn = sqlite3.connect(target)
    cur = conn.cursor()
    cur.executescript(SCHEMA_SQL)

    product_ids = build_products(cur)
    customer_ids = build_customers(cur)
    build_orders_and_items(cur, customer_ids, product_ids)

    conn.commit()
    conn.close()
    return target


def ensure_database() -> Path:
    """Ensure the database exists (used on app startup / Render deploy)."""
    return seed_database(force=False)


def main():
    path = seed_database(force=True)
    print(f"Sample e-commerce database created at: {path}")


if __name__ == "__main__":
    main()
