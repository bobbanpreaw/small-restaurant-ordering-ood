class RestaurantError(Exception):
    """Base exception สำหรับระบบร้านอาหาร"""
    pass


class TableOccupiedError(RestaurantError):
    """โต๊ะมีลูกค้านั่งอยู่แล้ว"""
    pass


class OrderNotFoundError(RestaurantError):
    """ไม่พบออเดอร์ของโต๊ะนี้"""
    pass


class InvalidOrderStateError(RestaurantError):
    """เปลี่ยนสถานะออเดอร์ผิดลำดับหรือทำรายการหลังปิดบิล"""
    pass


class EmptyOrderError(RestaurantError):
    """ยังไม่มีรายการอาหารในออเดอร์"""
    pass


class InvalidQuantityError(RestaurantError):
    """จำนวนรายการไม่ถูกต้อง"""
    pass
