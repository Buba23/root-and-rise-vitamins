from __future__ import annotations

from datetime import datetime, timezone
from hashlib import pbkdf2_hmac
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
import threading
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest, urlopen

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
from dotenv import load_dotenv


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")
DB_PATH = Path(os.environ.get("WELLNESS_DB_PATH", ROOT_DIR / "data" / "wellness_store.db"))
db_lock = threading.Lock()
admin_sessions: dict[str, int] = {}
INITIAL_ADMIN_PASSWORD = "admin1234"
ORDER_STATUSES = {"awaiting_payment", "received", "processing", "shipped", "completed", "cancelled"}
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
STORE_BASE_URL = os.environ.get("STORE_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
SHOPIFY_STORE_DOMAIN = os.environ.get("SHOPIFY_STORE_DOMAIN", "")
SHOPIFY_ADMIN_ACCESS_TOKEN = os.environ.get("SHOPIFY_ADMIN_ACCESS_TOKEN", "")
SHOPIFY_API_VERSION = os.environ.get("SHOPIFY_API_VERSION", "2025-07")

PRODUCTS = [
    ("Daily Essential Multi", "vitamins", "Vitamins", "Complete daily support", 29.99, "Multi", "#e8efe4", "#93856b", "Popular"),
    ("Vitamin D3 + K2", "vitamins", "Vitamins", "Bone and immune support", 21.00, "D3 + K2", "#f2ead7", "#d39d4d", "New"),
    ("Vitamin C Complex", "vitamins", "Vitamins", "Antioxidant formula", 18.50, "Vit C", "#f3eee0", "#cf9852", None),
    ("B-Complex Energy", "vitamins", "Vitamins", "Daily cellular energy", 24.00, "B+", "#e8eee0", "#697c52", None),
    ("Magnesium Calm", "minerals", "Minerals", "Rest and relaxation", 25.00, "Mg", "#e4eae3", "#778877", "Best Seller"),
    ("Zinc Defense", "minerals", "Minerals", "Immune health support", 16.00, "Zinc", "#e7ece9", "#5c776c", None),
    ("Calcium Restore", "minerals", "Minerals", "Strong bone support", 27.50, "Ca", "#ece7df", "#aa9277", None),
    ("Iron Gentle+", "minerals", "Minerals", "Easy-on-stomach formula", 19.99, "Iron", "#efe7de", "#8b6750", None),
    ("Ashwagandha Balance", "herbal", "Herbal", "Stress support blend", 28.00, "Ashwa", "#edf0df", "#627347", "Popular"),
    ("Turmeric Curcumin", "herbal", "Herbal", "Joint wellness support", 26.00, "Root", "#f3e8d2", "#bf8033", None),
    ("Milk Thistle Cleanse", "herbal", "Herbal", "Traditional herbal care", 23.00, "Herb", "#e9ede2", "#6f8660", None),
    ("Elderberry Shield", "herbal", "Herbal", "Seasonal wellness", 22.50, "Berry", "#ece7eb", "#5f4b63", None),
    ("Plant Protein Vanilla", "protein", "Protein", "22g plant protein", 42.00, "Plant", "#efe9df", "#b09670", "Clean"),
    ("Collagen Peptides", "protein", "Protein", "Skin and joint support", 39.99, "Collagen", "#f1e8e3", "#c18471", None),
    ("Recovery Greens", "protein", "Protein", "Protein with superfoods", 45.00, "Green", "#e4ecdf", "#526f4d", None),
    ("Whey Protein Cocoa", "protein", "Protein", "25g grass-fed whey", 47.50, "Whey", "#ebe4dc", "#74594a", None),
    ("Daily Probiotic 30B", "probiotics", "Probiotics", "Gut flora support", 33.00, "30B", "#e4efe9", "#548271", "Best Seller"),
    ("Digestive Enzymes", "probiotics", "Probiotics", "Mealtime digestive care", 27.00, "Digest", "#eceddf", "#748456", None),
    ("Prebiotic Fiber", "probiotics", "Probiotics", "Daily microbiome fuel", 25.50, "Fiber", "#eee7db", "#a6835f", None),
    ("Women's Microbiome", "probiotics", "Probiotics", "Targeted daily balance", 36.00, "Flora", "#f1e6e7", "#a56e73", None),
]


class CustomerPayload(BaseModel):
    customerEmail: str = Field(min_length=3, max_length=254)
    customerName: str = Field(min_length=2, max_length=120)
    customerPhone: str = Field(min_length=7, max_length=30)
    homeAddress: str = Field(min_length=3, max_length=200)
    homeCity: str = Field(min_length=2, max_length=100)
    homeState: str = Field(min_length=2, max_length=60)
    homeZip: str = Field(min_length=3, max_length=15)
    billingDifferent: bool = False
    billingAddress: str = ""
    billingCity: str = ""
    billingState: str = ""
    billingZip: str = ""

    @field_validator("customerEmail")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or "." not in normalized.rsplit("@", 1)[-1]:
            raise ValueError("Enter a valid email address.")
        return normalized


class OrderItemPayload(BaseModel):
    productId: int
    quantity: int = Field(ge=1, le=99)


class OrderPayload(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    phone: str = Field(min_length=7, max_length=30)
    address: str = Field(min_length=3, max_length=200)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=60)
    zip: str = Field(min_length=3, max_length=15)
    items: list[OrderItemPayload] = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or "." not in normalized.rsplit("@", 1)[-1]:
            raise ValueError("Enter a valid email address.")
        return normalized


class AdminLoginPayload(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or "." not in normalized.rsplit("@", 1)[-1]:
            raise ValueError("Enter a valid email address.")
        return normalized


class AdminCreatePayload(AdminLoginPayload):
    pass


class AdminPasswordPayload(BaseModel):
    password: str = Field(min_length=8, max_length=128)


class OrderStatusPayload(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in ORDER_STATUSES:
            raise ValueError("Invalid order status.")
        return normalized


class ProductIntegrationPayload(BaseModel):
    shopifyVariantId: str = Field(min_length=1, max_length=100)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def ensure_column(connection: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    columns = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in columns:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def row_to_customer(row: sqlite3.Row) -> dict:
    return {
        "customerEmail": row["email"],
        "customerName": row["name"],
        "customerPhone": row["phone"] or "",
        "homeAddress": row["home_address"],
        "homeCity": row["home_city"],
        "homeState": row["home_state"],
        "homeZip": row["home_zip"],
        "billingDifferent": bool(row["billing_different"]),
        "billingAddress": row["billing_address"] or "",
        "billingCity": row["billing_city"] or "",
        "billingState": row["billing_state"] or "",
        "billingZip": row["billing_zip"] or "",
    }


def hash_password(password: str, salt: bytes | None = None) -> tuple[str, str]:
    salt_value = salt or secrets.token_bytes(16)
    digest = pbkdf2_hmac("sha256", password.encode("utf-8"), salt_value, 180_000)
    return salt_value.hex(), digest.hex()


def verify_password(password: str, salt: str, expected_hash: str) -> bool:
    _, candidate = hash_password(password, bytes.fromhex(salt))
    return hmac.compare_digest(candidate, expected_hash)


def require_admin(authorization: str | None) -> sqlite3.Row:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Administrator sign-in required.")
    admin_id = admin_sessions.get(authorization[7:])
    if not admin_id:
        raise HTTPException(status_code=401, detail="Administrator session is invalid.")
    with connect() as connection:
        admin = connection.execute(
            "SELECT id, email, name FROM administrators WHERE id = ? AND active = 1",
            (admin_id,),
        ).fetchone()
    if not admin:
        raise HTTPException(status_code=401, detail="Administrator account is inactive.")
    return admin


def order_with_items(connection: sqlite3.Connection, order: sqlite3.Row) -> dict:
    items = connection.execute(
        """
        SELECT product_name, quantity, unit_price, line_total
        FROM order_items
        WHERE order_id = ?
        ORDER BY id
        """,
        (order["id"],),
    ).fetchall()
    return {
        "id": order["id"],
        "orderNumber": order["order_number"],
        "customerName": order["customer_name"],
        "customerEmail": order["customer_email"],
        "status": order["status"],
        "paymentStatus": order["payment_status"],
        "fulfillmentStatus": order["fulfillment_status"],
        "subtotal": order["subtotal"],
        "shipping": order["shipping"],
        "total": order["total"],
        "createdAt": order["created_at"],
        "items": [dict(item) for item in items],
    }


def initialize_database() -> None:
    with db_lock, connect() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                category TEXT NOT NULL,
                label TEXT NOT NULL,
                detail TEXT NOT NULL,
                price REAL NOT NULL,
                mark TEXT NOT NULL,
                tone TEXT NOT NULL,
                jar TEXT NOT NULL,
                tag TEXT,
                inventory INTEGER NOT NULL DEFAULT 100,
                active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                name TEXT NOT NULL,
                phone TEXT NOT NULL DEFAULT '',
                home_address TEXT NOT NULL,
                home_city TEXT NOT NULL,
                home_state TEXT NOT NULL,
                home_zip TEXT NOT NULL,
                billing_different INTEGER NOT NULL DEFAULT 0,
                billing_address TEXT,
                billing_city TEXT,
                billing_state TEXT,
                billing_zip TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS customer_checkins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL REFERENCES customers(id),
                checked_in_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_number TEXT NOT NULL UNIQUE,
                customer_id INTEGER REFERENCES customers(id),
                customer_name TEXT NOT NULL,
                customer_email TEXT NOT NULL,
                customer_phone TEXT NOT NULL DEFAULT '',
                shipping_address TEXT NOT NULL,
                shipping_city TEXT NOT NULL,
                shipping_state TEXT NOT NULL DEFAULT '',
                shipping_zip TEXT NOT NULL,
                subtotal REAL NOT NULL,
                shipping REAL NOT NULL,
                total REAL NOT NULL,
                status TEXT NOT NULL,
                payment_status TEXT NOT NULL DEFAULT 'unpaid',
                fulfillment_status TEXT NOT NULL DEFAULT 'not_started',
                stripe_checkout_session_id TEXT,
                stripe_payment_intent_id TEXT,
                shopify_order_id TEXT,
                fulfillment_error TEXT,
                paid_at TEXT,
                fulfilled_at TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL REFERENCES orders(id),
                product_id INTEGER NOT NULL REFERENCES products(id),
                product_name TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                unit_price REAL NOT NULL,
                line_total REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS administrators (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                name TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        ensure_column(connection, "products", "shopify_variant_id", "TEXT")
        ensure_column(connection, "customers", "phone", "TEXT NOT NULL DEFAULT ''")
        ensure_column(connection, "orders", "customer_phone", "TEXT NOT NULL DEFAULT ''")
        ensure_column(connection, "orders", "shipping_state", "TEXT NOT NULL DEFAULT ''")
        ensure_column(connection, "orders", "payment_status", "TEXT NOT NULL DEFAULT 'unpaid'")
        ensure_column(connection, "orders", "fulfillment_status", "TEXT NOT NULL DEFAULT 'not_started'")
        ensure_column(connection, "orders", "stripe_checkout_session_id", "TEXT")
        ensure_column(connection, "orders", "stripe_payment_intent_id", "TEXT")
        ensure_column(connection, "orders", "shopify_order_id", "TEXT")
        ensure_column(connection, "orders", "fulfillment_error", "TEXT")
        ensure_column(connection, "orders", "paid_at", "TEXT")
        ensure_column(connection, "orders", "fulfilled_at", "TEXT")
        connection.executemany(
            """
            INSERT OR IGNORE INTO products
                (name, category, label, detail, price, mark, tone, jar, tag)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            PRODUCTS,
        )
        connection.commit()


initialize_database()
app = FastAPI(title="Root & Rise Wellness Store")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["null", "http://127.0.0.1:8000", "http://localhost:8000"],
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.get("/api/products")
def list_products() -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT id, name, category, label, detail, price, mark, tone, jar, tag, inventory
            FROM products
            WHERE active = 1
            ORDER BY id
            """
        ).fetchall()
    return [dict(row) for row in rows]


@app.get("/api/health")
def health_check() -> dict:
    return {"healthy": True}


@app.get("/api/customers/lookup")
def customer_lookup(email: str = Query(min_length=3, max_length=254)) -> dict:
    with connect() as connection:
        row = connection.execute(
            "SELECT * FROM customers WHERE email = ? COLLATE NOCASE",
            (email.strip().lower(),),
        ).fetchone()
    if not row:
        return {"found": False}
    return {"found": True, "customer": row_to_customer(row)}


@app.post("/api/customers/check-in")
def customer_check_in(payload: CustomerPayload) -> dict:
    timestamp = now()
    billing = payload if payload.billingDifferent else None
    with db_lock, connect() as connection:
        connection.execute(
            """
            INSERT INTO customers (
                email, name, phone, home_address, home_city, home_state, home_zip,
                billing_different, billing_address, billing_city, billing_state, billing_zip,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(email) DO UPDATE SET
                name = excluded.name,
                phone = excluded.phone,
                home_address = excluded.home_address,
                home_city = excluded.home_city,
                home_state = excluded.home_state,
                home_zip = excluded.home_zip,
                billing_different = excluded.billing_different,
                billing_address = excluded.billing_address,
                billing_city = excluded.billing_city,
                billing_state = excluded.billing_state,
                billing_zip = excluded.billing_zip,
                updated_at = excluded.updated_at
            """,
            (
                payload.customerEmail,
                payload.customerName.strip(),
                payload.customerPhone.strip(),
                payload.homeAddress.strip(),
                payload.homeCity.strip(),
                payload.homeState.strip(),
                payload.homeZip.strip(),
                int(payload.billingDifferent),
                billing.billingAddress.strip() if billing else None,
                billing.billingCity.strip() if billing else None,
                billing.billingState.strip() if billing else None,
                billing.billingZip.strip() if billing else None,
                timestamp,
                timestamp,
            ),
        )
        customer_row = connection.execute(
            "SELECT * FROM customers WHERE email = ? COLLATE NOCASE", (payload.customerEmail,)
        ).fetchone()
        connection.execute(
            "INSERT INTO customer_checkins (customer_id, checked_in_at) VALUES (?, ?)",
            (customer_row["id"], timestamp),
        )
        connection.commit()
    return {"saved": True, "customer": row_to_customer(customer_row)}


@app.get("/api/customers/orders")
def customer_orders(email: str = Query(min_length=3, max_length=254)) -> dict:
    normalized_email = email.strip().lower()
    with connect() as connection:
        customer = connection.execute(
            "SELECT id, name, email FROM customers WHERE email = ? COLLATE NOCASE",
            (normalized_email,),
        ).fetchone()
        if not customer:
            raise HTTPException(status_code=404, detail="Customer was not found.")
        order_rows = connection.execute(
            """
            SELECT *
            FROM orders
            WHERE customer_id = ? OR customer_email = ? COLLATE NOCASE
            ORDER BY created_at DESC, id DESC
            """,
            (customer["id"], normalized_email),
        ).fetchall()
        orders = []
        for order in order_rows:
            orders.append(order_with_items(connection, order))
    return {"customerName": customer["name"], "orders": orders}


def load_cart_products(connection: sqlite3.Connection, payload: OrderPayload) -> tuple[dict[int, sqlite3.Row], float]:
    product_ids = [item.productId for item in payload.items]
    placeholders = ",".join("?" for _ in product_ids)
    rows = connection.execute(
        f"SELECT id, name, detail, price, inventory FROM products WHERE active = 1 AND id IN ({placeholders})",
        product_ids,
    ).fetchall()
    product_by_id = {row["id"]: row for row in rows}
    if len(product_by_id) != len(set(product_ids)):
        raise HTTPException(status_code=400, detail="One or more products are unavailable.")
    subtotal = 0.0
    for item in payload.items:
        product = product_by_id[item.productId]
        if item.quantity > product["inventory"]:
            raise HTTPException(status_code=400, detail=f"Not enough inventory for {product['name']}.")
        subtotal += product["price"] * item.quantity
    return product_by_id, round(subtotal, 2)


@app.post("/api/checkout/session")
def create_checkout_session(payload: OrderPayload) -> dict:
    if not STRIPE_SECRET_KEY:
        raise HTTPException(
            status_code=503,
            detail="Stripe checkout is not configured yet. Add STRIPE_SECRET_KEY to accept payments.",
        )
    try:
        import stripe
    except ModuleNotFoundError as error:
        raise HTTPException(
            status_code=503,
            detail="Stripe support is not installed. Install the Python requirements and restart the store.",
        ) from error

    with db_lock, connect() as connection:
        product_by_id, subtotal = load_cart_products(connection, payload)
        shipping = 0.0 if subtotal >= 60 else 6.95
        total = round(subtotal + shipping, 2)
        order_number = f"RR-{secrets.randbelow(900000) + 100000}"
        customer = connection.execute(
            "SELECT id FROM customers WHERE email = ? COLLATE NOCASE", (payload.email,)
        ).fetchone()
        cursor = connection.execute(
            """
            INSERT INTO orders (
                order_number, customer_id, customer_name, customer_email,
                customer_phone, shipping_address, shipping_city, shipping_state, shipping_zip,
                subtotal, shipping, total, status, payment_status, fulfillment_status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_number,
                customer["id"] if customer else None,
                payload.name.strip(),
                payload.email,
                payload.phone.strip(),
                payload.address.strip(),
                payload.city.strip(),
                payload.state.strip(),
                payload.zip.strip(),
                subtotal,
                shipping,
                total,
                "awaiting_payment",
                "unpaid",
                "not_started",
                now(),
            ),
        )
        order_id = cursor.lastrowid
        for item in payload.items:
            product = product_by_id[item.productId]
            line_total = round(product["price"] * item.quantity, 2)
            connection.execute(
                """
                INSERT INTO order_items
                    (order_id, product_id, product_name, quantity, unit_price, line_total)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (order_id, product["id"], product["name"], item.quantity, product["price"], line_total),
            )
        line_items = [
            {
                "price_data": {
                    "currency": "usd",
                    "product_data": {
                        "name": product_by_id[item.productId]["name"],
                        "description": product_by_id[item.productId]["detail"],
                    },
                    "unit_amount": round(product_by_id[item.productId]["price"] * 100),
                },
                "quantity": item.quantity,
            }
            for item in payload.items
        ]
        if shipping:
            line_items.append(
                {
                    "price_data": {
                        "currency": "usd",
                        "product_data": {"name": "Standard Shipping"},
                        "unit_amount": round(shipping * 100),
                    },
                    "quantity": 1,
                }
            )
        stripe.api_key = STRIPE_SECRET_KEY
        try:
            session = stripe.checkout.Session.create(
                mode="payment",
                line_items=line_items,
                customer_email=payload.email,
                success_url=f"{STORE_BASE_URL}/?payment=success&session_id={{CHECKOUT_SESSION_ID}}",
                cancel_url=f"{STORE_BASE_URL}/?payment=cancelled",
                metadata={"order_id": str(order_id), "order_number": order_number},
            )
        except Exception as error:
            raise HTTPException(status_code=502, detail="Stripe could not start checkout right now.") from error
        connection.execute(
            "UPDATE orders SET stripe_checkout_session_id = ? WHERE id = ?",
            (session.id, order_id),
        )
        connection.commit()
    return {"orderNumber": order_number, "checkoutUrl": session.url, "total": total}


def submit_order_to_shopify(order_id: int) -> None:
    with connect() as connection:
        order = connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        items = connection.execute(
            """
            SELECT oi.quantity, p.shopify_variant_id
            FROM order_items oi
            JOIN products p ON p.id = oi.product_id
            WHERE oi.order_id = ?
            """,
            (order_id,),
        ).fetchall()
    if not SHOPIFY_STORE_DOMAIN or not SHOPIFY_ADMIN_ACCESS_TOKEN:
        with connect() as connection:
            connection.execute(
                """
                UPDATE orders
                SET fulfillment_status = ?, fulfillment_error = ?
                WHERE id = ?
                """,
                ("awaiting_configuration", "Add Shopify/Supliful API credentials to submit fulfillment.", order_id),
            )
            connection.commit()
        return
    if any(not item["shopify_variant_id"] for item in items):
        with connect() as connection:
            connection.execute(
                """
                UPDATE orders
                SET fulfillment_status = ?, fulfillment_error = ?
                WHERE id = ?
                """,
                ("awaiting_product_mapping", "Map each purchased product to its Supliful-published Shopify variant.", order_id),
            )
            connection.commit()
        return

    name_parts = order["customer_name"].split(" ", 1)
    first_name = name_parts[0]
    last_name = name_parts[1] if len(name_parts) > 1 else "."
    address = {
        "firstName": first_name,
        "lastName": last_name,
        "address1": order["shipping_address"],
        "city": order["shipping_city"],
        "provinceCode": order["shipping_state"],
        "countryCode": "US",
        "zip": order["shipping_zip"],
        "phone": order["customer_phone"],
    }
    mutation = """
        mutation CreateOrder($order: OrderCreateOrderInput!) {
          orderCreate(order: $order) {
            order { id name }
            userErrors { field message }
          }
        }
    """
    variables = {
        "order": {
            "lineItems": [
                {"variantId": item["shopify_variant_id"], "quantity": item["quantity"]}
                for item in items
            ],
            "shippingAddress": address,
            "billingAddress": address,
            "email": order["customer_email"],
            "phone": order["customer_phone"],
            "note": f"Root & Rise order {order['order_number']}",
            "financialStatus": "PAID",
            "sendReceipt": False,
            "sendFulfillmentReceipt": False,
            "customAttributes": [{"key": "internal_order_id", "value": order["order_number"]}],
        }
    }
    store_domain = SHOPIFY_STORE_DOMAIN.removeprefix("https://").rstrip("/")
    endpoint = f"https://{store_domain}/admin/api/{SHOPIFY_API_VERSION}/graphql.json"
    request = UrlRequest(
        endpoint,
        data=json.dumps({"query": mutation, "variables": variables}).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-Shopify-Access-Token": SHOPIFY_ADMIN_ACCESS_TOKEN,
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
        payload = result.get("data", {}).get("orderCreate", {})
        errors = payload.get("userErrors", [])
        if errors:
            raise ValueError("; ".join(error["message"] for error in errors))
        shopify_order_id = payload["order"]["id"]
        with connect() as connection:
            connection.execute(
                """
                UPDATE orders
                SET fulfillment_status = ?, shopify_order_id = ?, fulfillment_error = NULL, fulfilled_at = ?
                WHERE id = ?
                """,
                ("submitted_to_supliful", shopify_order_id, now(), order_id),
            )
            connection.commit()
    except (HTTPError, URLError, KeyError, ValueError) as error:
        with connect() as connection:
            connection.execute(
                """
                UPDATE orders
                SET fulfillment_status = ?, fulfillment_error = ?
                WHERE id = ?
                """,
                ("submission_failed", str(error)[:250], order_id),
            )
            connection.commit()


def fulfill_paid_checkout(session: dict) -> None:
    session_id = session.get("id")
    metadata = session.get("metadata") or {}
    payment_intent = session.get("payment_intent")
    with db_lock, connect() as connection:
        order = connection.execute(
            "SELECT * FROM orders WHERE stripe_checkout_session_id = ? OR id = ?",
            (session_id, metadata.get("order_id", -1)),
        ).fetchone()
        if not order:
            return
        if order["payment_status"] == "paid":
            return
        items = connection.execute(
            """
            SELECT oi.product_id, oi.quantity, p.name, p.inventory
            FROM order_items oi
            JOIN products p ON p.id = oi.product_id
            WHERE oi.order_id = ?
            """,
            (order["id"],),
        ).fetchall()
        insufficient = next((item for item in items if item["quantity"] > item["inventory"]), None)
        if insufficient:
            connection.execute(
                """
                UPDATE orders
                SET payment_status = 'paid', status = 'processing',
                    fulfillment_status = 'inventory_review', stripe_payment_intent_id = ?, paid_at = ?
                WHERE id = ?
                """,
                (payment_intent, now(), order["id"]),
            )
            connection.commit()
            return
        for item in items:
            connection.execute(
                "UPDATE products SET inventory = inventory - ? WHERE id = ?",
                (item["quantity"], item["product_id"]),
            )
        connection.execute(
            """
            UPDATE orders
            SET payment_status = 'paid', status = 'processing', fulfillment_status = 'queued',
                stripe_payment_intent_id = ?, paid_at = ?
            WHERE id = ?
            """,
            (payment_intent, now(), order["id"]),
        )
        connection.commit()
        order_id = order["id"]
    submit_order_to_shopify(order_id)


@app.post("/api/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    stripe_signature: str | None = Header(default=None, alias="Stripe-Signature"),
) -> dict:
    if not STRIPE_WEBHOOK_SECRET:
        raise HTTPException(status_code=503, detail="Stripe webhook verification is not configured.")
    if not stripe_signature:
        raise HTTPException(status_code=400, detail="Stripe signature is required.")
    try:
        import stripe
    except ModuleNotFoundError as error:
        raise HTTPException(status_code=503, detail="Stripe support is not installed.") from error
    try:
        event = stripe.Webhook.construct_event(
            await request.body(),
            stripe_signature,
            STRIPE_WEBHOOK_SECRET,
        )
    except Exception as error:
        raise HTTPException(status_code=400, detail="Stripe webhook signature is invalid.") from error

    event_type = event["type"]
    session = event["data"]["object"]
    if event_type in {"checkout.session.completed", "checkout.session.async_payment_succeeded"}:
        if session.get("payment_status") != "unpaid":
            fulfill_paid_checkout(session)
    elif event_type == "checkout.session.async_payment_failed":
        with connect() as connection:
            connection.execute(
                """
                UPDATE orders
                SET payment_status = 'failed', status = 'cancelled',
                    fulfillment_status = 'not_started'
                WHERE stripe_checkout_session_id = ?
                """,
                (session.get("id"),),
            )
            connection.commit()
    return {"received": True}


@app.post("/api/admin/login")
def admin_login(payload: AdminLoginPayload) -> dict:
    with db_lock, connect() as connection:
        admins_count = connection.execute(
            "SELECT COUNT(*) FROM administrators WHERE active = 1"
        ).fetchone()[0]
        admin = connection.execute(
            "SELECT * FROM administrators WHERE email = ? COLLATE NOCASE AND active = 1",
            (payload.email,),
        ).fetchone()

        if admins_count == 0:
            if payload.password != INITIAL_ADMIN_PASSWORD:
                raise HTTPException(status_code=401, detail="Initial administrator password is incorrect.")
            salt, password_hash = hash_password(payload.password)
            cursor = connection.execute(
                """
                INSERT INTO administrators
                    (email, name, password_salt, password_hash, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (payload.email, payload.name.strip(), salt, password_hash, now(), now()),
            )
            connection.commit()
            admin_id = cursor.lastrowid
            admin_name = payload.name.strip()
            admin_email = payload.email
        else:
            if not admin or not verify_password(payload.password, admin["password_salt"], admin["password_hash"]):
                raise HTTPException(status_code=401, detail="Administrator email or password is incorrect.")
            admin_id = admin["id"]
            admin_name = admin["name"]
            admin_email = admin["email"]

    token = secrets.token_urlsafe(32)
    admin_sessions[token] = admin_id
    return {"token": token, "administrator": {"id": admin_id, "name": admin_name, "email": admin_email}}


@app.get("/api/admin/orders")
def admin_orders(authorization: str | None = Header(default=None)) -> list[dict]:
    require_admin(authorization)
    with connect() as connection:
        rows = connection.execute(
            "SELECT * FROM orders ORDER BY created_at DESC, id DESC"
        ).fetchall()
        return [order_with_items(connection, row) for row in rows]


@app.get("/api/admin/integrations")
def admin_integrations(authorization: str | None = Header(default=None)) -> dict:
    require_admin(authorization)
    with connect() as connection:
        products = connection.execute(
            "SELECT id, name, shopify_variant_id FROM products WHERE active = 1 ORDER BY id"
        ).fetchall()
    return {
        "stripeConfigured": bool(STRIPE_SECRET_KEY and STRIPE_WEBHOOK_SECRET),
        "shopifyConfigured": bool(SHOPIFY_STORE_DOMAIN and SHOPIFY_ADMIN_ACCESS_TOKEN),
        "products": [dict(product) for product in products],
    }


@app.patch("/api/admin/products/{product_id}/integration")
def update_product_integration(
    product_id: int,
    payload: ProductIntegrationPayload,
    authorization: str | None = Header(default=None),
) -> dict:
    require_admin(authorization)
    variant_id = payload.shopifyVariantId.strip()
    if not variant_id.startswith("gid://shopify/ProductVariant/"):
        raise HTTPException(status_code=400, detail="Enter a Shopify ProductVariant GID.")
    with db_lock, connect() as connection:
        cursor = connection.execute(
            "UPDATE products SET shopify_variant_id = ? WHERE id = ? AND active = 1",
            (variant_id, product_id),
        )
        if not cursor.rowcount:
            raise HTTPException(status_code=404, detail="Product was not found.")
        connection.commit()
    return {"updated": True, "shopifyVariantId": variant_id}


@app.patch("/api/admin/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    payload: OrderStatusPayload,
    authorization: str | None = Header(default=None),
) -> dict:
    require_admin(authorization)
    with db_lock, connect() as connection:
        cursor = connection.execute(
            "UPDATE orders SET status = ? WHERE id = ?",
            (payload.status, order_id),
        )
        if not cursor.rowcount:
            raise HTTPException(status_code=404, detail="Order was not found.")
        connection.commit()
    return {"updated": True, "status": payload.status}


@app.get("/api/admin/administrators")
def list_administrators(authorization: str | None = Header(default=None)) -> list[dict]:
    require_admin(authorization)
    with connect() as connection:
        rows = connection.execute(
            "SELECT id, name, email, active, created_at FROM administrators ORDER BY id"
        ).fetchall()
    return [dict(row) for row in rows]


@app.post("/api/admin/administrators")
def create_administrator(
    payload: AdminCreatePayload,
    authorization: str | None = Header(default=None),
) -> dict:
    require_admin(authorization)
    salt, password_hash = hash_password(payload.password)
    with db_lock, connect() as connection:
        try:
            cursor = connection.execute(
                """
                INSERT INTO administrators
                    (email, name, password_salt, password_hash, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (payload.email, payload.name.strip(), salt, password_hash, now(), now()),
            )
            connection.commit()
        except sqlite3.IntegrityError as error:
            raise HTTPException(status_code=409, detail="An administrator with this email already exists.") from error
    return {"id": cursor.lastrowid, "email": payload.email, "name": payload.name.strip()}


@app.patch("/api/admin/administrators/{admin_id}/password")
def update_administrator_password(
    admin_id: int,
    payload: AdminPasswordPayload,
    authorization: str | None = Header(default=None),
) -> dict:
    require_admin(authorization)
    salt, password_hash = hash_password(payload.password)
    with db_lock, connect() as connection:
        cursor = connection.execute(
            """
            UPDATE administrators
            SET password_salt = ?, password_hash = ?, updated_at = ?
            WHERE id = ? AND active = 1
            """,
            (salt, password_hash, now(), admin_id),
        )
        if not cursor.rowcount:
            raise HTTPException(status_code=404, detail="Administrator was not found.")
        connection.commit()
    return {"updated": True}


@app.get("/")
def home() -> FileResponse:
    return FileResponse(ROOT_DIR / "index.html")


@app.get("/styles.css")
def stylesheet() -> FileResponse:
    return FileResponse(ROOT_DIR / "styles.css", media_type="text/css")


@app.get("/script.js")
def javascript() -> FileResponse:
    return FileResponse(ROOT_DIR / "script.js", media_type="text/javascript")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
