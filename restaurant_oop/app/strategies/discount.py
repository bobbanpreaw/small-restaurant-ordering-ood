from abc import ABC, abstractmethod


class DiscountStrategy(ABC):
    code: str = "none"
    label: str = "ไม่ลดราคา"

    @abstractmethod
    def apply_discount(self, subtotal: float) -> float:
        pass


class NoDiscount(DiscountStrategy):
    code = "none"
    label = "ไม่ลดราคา"

    def apply_discount(self, subtotal: float) -> float:
        return round(max(0.0, subtotal), 2)


class MemberDiscount(DiscountStrategy):
    code = "member"
    label = "สมาชิก ลด 10%"

    def apply_discount(self, subtotal: float) -> float:
        return round(max(0.0, subtotal * 0.90), 2)


class Promo50Discount(DiscountStrategy):
    code = "promo50"
    label = "ครบ 300 ลด 50 บาท"

    def apply_discount(self, subtotal: float) -> float:
        if subtotal >= 300:
            return round(max(0.0, subtotal - 50.0), 2)
        return round(max(0.0, subtotal), 2)


def get_discount_strategy(code: str) -> DiscountStrategy:
    strategies = {
        "none": NoDiscount(),
        "member": MemberDiscount(),
        "promo50": Promo50Discount(),
    }
    return strategies.get(code, NoDiscount())
