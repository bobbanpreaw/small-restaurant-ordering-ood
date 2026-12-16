from enum import Enum
from app.models.menu import MenuItem
from app.strategies.discount import DiscountStrategy, NoDiscount
from app.exceptions import InvalidOrderStateError, EmptyOrderError, InvalidQuantityError


class OrderStatus(str, Enum):
    PENDING = "PENDING"
    COOKING = "COOKING"
    SERVED = "SERVED"
    PAID = "PAID"


class OrderItem:
    def __init__(
        self,
        menu_item: MenuItem,
        quantity: int = 1,
        note: str = "",
        extra_charge: float = 0.0,
    ):
        if quantity < 1:
            raise InvalidQuantityError("จำนวนต้องมากกว่าหรือเท่ากับ 1")
        if extra_charge < 0:
            raise InvalidQuantityError("ค่าปรับแต่งเพิ่มเติมต้องไม่ติดลบ")
        self.menu_item = menu_item
        self.quantity = quantity
        self.note = note.strip()
        self.extra_charge = round(float(extra_charge), 2)

    def get_unit_price(self) -> float:
        return round(self.menu_item.calculate_price() + self.extra_charge, 2)

    def get_total(self) -> float:
        return round(self.get_unit_price() * self.quantity, 2)


class Order:
    def __init__(
        self,
        order_id: int,
        table_number: int,
        status: OrderStatus = OrderStatus.PENDING,
        discount_strategy: DiscountStrategy | None = None,
    ):
        self.order_id = order_id
        self.table_number = table_number
        self.items: list[OrderItem] = []
        self._status = OrderStatus(status)
        self.discount_strategy: DiscountStrategy = discount_strategy or NoDiscount()

    @property
    def status(self) -> OrderStatus:
        return self._status

    def add_item(
        self,
        menu_item: MenuItem,
        quantity: int = 1,
        note: str = "",
        extra_charge: float = 0.0,
    ):
        if self._status == OrderStatus.PAID:
            raise InvalidOrderStateError("บิลนี้ชำระเงินไปแล้ว เพิ่มรายการไม่ได้")
        clean_note = note.strip()
        clean_extra = round(float(extra_charge), 2)
        for existing in self.items:
            if (
                existing.menu_item.item_id == menu_item.item_id
                and existing.note == clean_note
                and existing.extra_charge == clean_extra
            ):
                existing.quantity += quantity
                return
        self.items.append(OrderItem(menu_item, quantity, clean_note, clean_extra))

    def update_item_quantity(self, index: int, delta: int):
        if self._status == OrderStatus.PAID:
            raise InvalidOrderStateError("บิลนี้ชำระเงินไปแล้ว แก้ไขไม่ได้")
        if index < 0 or index >= len(self.items):
            raise InvalidQuantityError("ไม่พบรายการที่ต้องการแก้ไข")
        new_qty = self.items[index].quantity + delta
        if new_qty <= 0:
            self.items.pop(index)
        else:
            self.items[index].quantity = new_qty

    def advance_status(self):
        if not self.items:
            raise EmptyOrderError("ยังไม่มีรายการอาหารในออเดอร์")

        transitions = {
            OrderStatus.PENDING: OrderStatus.COOKING,
            OrderStatus.COOKING: OrderStatus.SERVED,
        }
        if self._status == OrderStatus.SERVED:
            raise InvalidOrderStateError("รายการเสิร์ฟครบแล้ว รอแคชเชียร์เช็กบิล")
        if self._status not in transitions:
            raise InvalidOrderStateError("ออเดอร์นี้ปิดบิลเสร็จสมบูรณ์แล้ว")
        self._status = transitions[self._status]

    def mark_paid(self):
        if not self.items:
            raise EmptyOrderError("ยังไม่มีรายการอาหารในออเดอร์")
        if self._status == OrderStatus.PAID:
            raise InvalidOrderStateError("ออเดอร์นี้ปิดบิลเสร็จสมบูรณ์แล้ว")
        self._status = OrderStatus.PAID

    def calculate_subtotal(self) -> float:
        return round(sum(item.get_total() for item in self.items), 2)

    def calculate_final_total(self) -> float:
        return self.discount_strategy.apply_discount(self.calculate_subtotal())
