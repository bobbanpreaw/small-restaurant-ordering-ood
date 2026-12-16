import pytest
from app.models.menu import Food, Beverage
from app.models.order import Order, OrderStatus
from app.strategies.discount import Promo50Discount
from app.exceptions import InvalidOrderStateError


def test_polymorphism_pricing_and_note():
    food = Food(1, "กะเพรา", 60.0, extra_topping=True)
    drink = Beverage(2, "ชาไทย", 40.0, is_large=True)
    assert food.calculate_price() == 75.0
    assert drink.calculate_price() == 50.0

    order = Order(1, table_number=1)
    order.add_item(food, 1, note="ไม่ใส่ถั่ว")
    assert order.items[0].note == "ไม่ใส่ถั่ว"


def test_order_workflow_discount_and_qty():
    order = Order(1, table_number=1)
    order.add_item(Food(1, "ต้มยำ", 200.0), 2)
    order.discount_strategy = Promo50Discount()
    assert order.calculate_final_total() == 350.0

    order.update_item_quantity(0, -1)
    assert order.items[0].quantity == 1
    assert order.calculate_final_total() == 200.0

    order.advance_status()
    assert order.status == OrderStatus.COOKING
    order.advance_status()
    assert order.status == OrderStatus.SERVED
    order.advance_status()
    assert order.status == OrderStatus.PAID

    with pytest.raises(InvalidOrderStateError):
        order.add_item(Food(2, "ข้าวเปล่า", 15.0), 1)
