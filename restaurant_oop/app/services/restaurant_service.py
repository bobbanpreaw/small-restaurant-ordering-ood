import threading
from app.models.menu import Food, Beverage, MenuItem
from app.models.table import Table
from app.models.order import Order, OrderItem, OrderStatus
from app.strategies.discount import get_discount_strategy
from app.exceptions import OrderNotFoundError
from app.database import (
    init_db,
    sync_tables,
    load_tables_state,
    save_active_order,
    delete_active_order,
    load_active_orders,
    get_max_order_id,
    save_paid_order,
)


class RestaurantService:
    def __init__(self):
        self._lock = threading.Lock()
        init_db()

        saved_tables = load_tables_state()
        self.tables: dict[int, Table] = {}
        for num in range(1, 7):
            occupied = bool(saved_tables[num]["is_occupied"]) if num in saved_tables else False
            self.tables[num] = Table(num, capacity=4, is_occupied=occupied)
        sync_tables(list(self.tables.values()))

        self.menu: dict[int, MenuItem] = {
            1: Food(1, "ข้าวกะเพราหมูกรอบ", 65.0, spicy_level="มาก"),
            2: Food(2, "ข้าวผัดปู + ไข่ดาว", 80.0, spicy_level="ไม่เผ็ด", extra_topping=True),
            3: Food(3, "ต้มยำกุ้งน้ำข้น", 150.0, spicy_level="กลาง"),
            4: Food(4, "ผัดไทยกุ้งสด", 85.0, spicy_level="น้อย"),
            5: Beverage(5, "ชาไทยเย็น", 45.0, sweetness="50%", is_large=False),
            6: Beverage(6, "อเมริกาโน่เย็น", 55.0, sweetness="0%", is_large=True),
        }

        self.active_orders: dict[int, Order] = {}
        for row in load_active_orders():
            t_num = row["table_number"]
            order = Order(
                order_id=row["order_id"],
                table_number=t_num,
                status=OrderStatus(row["status"]),
                discount_strategy=get_discount_strategy(row["discount_code"]),
            )
            for item_data in row["items"]:
                menu_item = self.menu.get(item_data["menu_id"])
                extra_charge = float(item_data.get("extra_charge", 0.0))
                if menu_item is None:
                    base_p = max(0.0, float(item_data["unit_price"]) - extra_charge)
                    menu_item = Food(item_data["menu_id"], item_data["name"], base_p)
                order.items.append(
                    OrderItem(
                        menu_item=menu_item,
                        quantity=item_data["quantity"],
                        note=item_data.get("note", ""),
                        extra_charge=extra_charge,
                    )
                )
            self.active_orders[t_num] = order
            if t_num in self.tables:
                self.tables[t_num]._is_occupied = True

        sync_tables(list(self.tables.values()))
        self._next_order_id = get_max_order_id() + 1

    def _get_order_or_raise(self, table_number: int) -> Order:
        order = self.active_orders.get(table_number)
        if not order:
            raise OrderNotFoundError(f"ไม่พบออเดอร์ที่เปิดอยู่ของโต๊ะ {table_number}")
        return order

    def create_or_get_order(self, table_number: int) -> Order:
        table = self.tables[table_number]
        if table_number not in self.active_orders:
            table.occupy()
            order = Order(self._next_order_id, table_number)
            self._next_order_id += 1
            self.active_orders[table_number] = order
            sync_tables([table])
            save_active_order(order)
        return self.active_orders[table_number]

    def add_item_to_table(
        self,
        table_number: int,
        menu_id: int,
        qty: int = 1,
        note: str = "",
        extra_charge: float = 0.0,
    ):
        with self._lock:
            order = self.create_or_get_order(table_number)
            menu_item = self.menu[menu_id]
            order.add_item(menu_item, qty, note=note, extra_charge=extra_charge)
            if order.status == OrderStatus.SERVED:
                order._status = OrderStatus.PENDING
            save_active_order(order)

    def submit_round(self, table_number: int, entries: list[dict]):
        with self._lock:
            order = self.create_or_get_order(table_number)
            for entry in entries:
                menu_item = self.menu[int(entry["menu_id"])]
                qty = int(entry.get("qty", 1))
                note = str(entry.get("note", ""))
                extra_charge = float(entry.get("extra_charge", 0.0))
                order.add_item(menu_item, qty, note=note, extra_charge=extra_charge)
            if order.status == OrderStatus.SERVED:
                order._status = OrderStatus.PENDING
            save_active_order(order)

    def adjust_item_qty(self, table_number: int, item_index: int, delta: int):
        with self._lock:
            order = self._get_order_or_raise(table_number)
            order.update_item_quantity(item_index, delta)
            if not order.items:
                delete_active_order(table_number)
                del self.active_orders[table_number]
                self.tables[table_number].release()
                sync_tables([self.tables[table_number]])
            else:
                save_active_order(order)

    def apply_discount(self, table_number: int, discount_type: str):
        with self._lock:
            order = self._get_order_or_raise(table_number)
            order.discount_strategy = get_discount_strategy(discount_type)
            save_active_order(order)

    def next_order_step(self, table_number: int):
        with self._lock:
            order = self._get_order_or_raise(table_number)
            order.advance_status()
            save_active_order(order)

    def checkout_order(self, table_number: int, discount_type: str | None = None):
        with self._lock:
            order = self._get_order_or_raise(table_number)
            if discount_type is not None:
                order.discount_strategy = get_discount_strategy(discount_type)
            order.mark_paid()
            save_paid_order(order)
            delete_active_order(table_number)
            del self.active_orders[table_number]
            self.tables[table_number].release()
            sync_tables([self.tables[table_number]])

    def cancel_order(self, table_number: int):
        with self._lock:
            self._get_order_or_raise(table_number)
            delete_active_order(table_number)
            del self.active_orders[table_number]
            self.tables[table_number].release()
            sync_tables([self.tables[table_number]])
