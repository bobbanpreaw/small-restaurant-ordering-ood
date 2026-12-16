import os
import json
import sqlite3

DB_PATH = os.getenv("DB_PATH", "restaurant.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS tables_state (
            table_number INTEGER PRIMARY KEY,
            capacity INTEGER NOT NULL,
            is_occupied INTEGER NOT NULL DEFAULT 0
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS active_orders (
            table_number INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            discount_code TEXT NOT NULL DEFAULT 'none',
            items_json TEXT NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS paid_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            table_number INTEGER NOT NULL,
            discount_label TEXT NOT NULL DEFAULT 'ไม่ลดราคา',
            items_json TEXT NOT NULL,
            subtotal REAL NOT NULL,
            final_total REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def sync_tables(tables: list):
    conn = get_connection()
    c = conn.cursor()
    for t in tables:
        c.execute(
            """
            INSERT INTO tables_state (table_number, capacity, is_occupied)
            VALUES (?, ?, ?)
            ON CONFLICT(table_number) DO UPDATE SET is_occupied = excluded.is_occupied
            """,
            (t.table_number, t.capacity, 1 if t.is_occupied else 0),
        )
    conn.commit()
    conn.close()


def load_tables_state() -> dict[int, dict]:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM tables_state").fetchall()
    conn.close()
    return {r["table_number"]: dict(r) for r in rows}


def save_active_order(order):
    conn = get_connection()
    c = conn.cursor()
    items_payload = [
        {
            "menu_id": i.menu_item.item_id,
            "name": i.menu_item.name,
            "details": i.menu_item.get_details(),
            "unit_price": i.get_unit_price(),
            "extra_charge": i.extra_charge,
            "quantity": i.quantity,
            "note": i.note,
        }
        for i in order.items
    ]
    c.execute(
        """
        INSERT INTO active_orders (table_number, order_id, status, discount_code, items_json)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(table_number) DO UPDATE SET
            order_id = excluded.order_id,
            status = excluded.status,
            discount_code = excluded.discount_code,
            items_json = excluded.items_json
        """,
        (
            order.table_number,
            order.order_id,
            order.status.value,
            order.discount_strategy.code,
            json.dumps(items_payload, ensure_ascii=False),
        ),
    )
    conn.commit()
    conn.close()


def delete_active_order(table_number: int):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM active_orders WHERE table_number = ?", (table_number,))
    conn.commit()
    conn.close()


def load_active_orders() -> list[dict]:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM active_orders").fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        d["items"] = json.loads(d.pop("items_json"))
        result.append(d)
    return result


def get_max_order_id() -> int:
    conn = get_connection()
    active_max = conn.execute("SELECT COALESCE(MAX(order_id), 0) AS m FROM active_orders").fetchone()["m"]
    paid_max = conn.execute("SELECT COALESCE(MAX(order_id), 0) AS m FROM paid_orders").fetchone()["m"]
    conn.close()
    return max(int(active_max), int(paid_max))


def save_paid_order(order):
    conn = get_connection()
    c = conn.cursor()
    items_data = [
        {
            "name": i.menu_item.get_details(),
            "note": i.note,
            "extra_charge": i.extra_charge,
            "qty": i.quantity,
            "total": i.get_total(),
        }
        for i in order.items
    ]
    c.execute(
        """
        INSERT INTO paid_orders (order_id, table_number, discount_label, items_json, subtotal, final_total)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            order.order_id,
            order.table_number,
            order.discount_strategy.label,
            json.dumps(items_data, ensure_ascii=False),
            order.calculate_subtotal(),
            order.calculate_final_total(),
        ),
    )
    conn.commit()
    conn.close()


def get_order_history(limit: int = 20) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM paid_orders ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        d["items"] = json.loads(d.pop("items_json"))
        result.append(d)
    return result


def get_sales_summary() -> dict:
    conn = get_connection()
    row = conn.execute(
        """
        SELECT
            COUNT(*) AS paid_count,
            COALESCE(SUM(subtotal), 0.0) AS gross_sales,
            COALESCE(SUM(subtotal - final_total), 0.0) AS total_discount,
            COALESCE(SUM(final_total), 0.0) AS net_sales
        FROM paid_orders
        """
    ).fetchone()
    conn.close()
    return {
        "paid_count": int(row["paid_count"]),
        "gross_sales": float(row["gross_sales"]),
        "total_discount": float(row["total_discount"]),
        "net_sales": float(row["net_sales"]),
    }
