from abc import ABC, abstractmethod


class MenuItem(ABC):
    def __init__(self, item_id: int, name: str, base_price: float):
        self.item_id = item_id
        self.name = name
        self._base_price = float(base_price)

    @property
    def base_price(self) -> float:
        return self._base_price

    @abstractmethod
    def calculate_price(self) -> float:
        pass

    @abstractmethod
    def get_details(self) -> str:
        pass


class Food(MenuItem):
    def __init__(
        self,
        item_id: int,
        name: str,
        base_price: float,
        spicy_level: str = "ปกติ",
        extra_topping: bool = False,
    ):
        super().__init__(item_id, name, base_price)
        self.spicy_level = spicy_level
        self.extra_topping = extra_topping

    def calculate_price(self) -> float:
        return round(self._base_price + (15.0 if self.extra_topping else 0.0), 2)

    def get_details(self) -> str:
        topping = " +เพิ่มท็อปปิ้ง" if self.extra_topping else ""
        return f"{self.name} (เผ็ด{self.spicy_level}{topping})"


class Beverage(MenuItem):
    def __init__(
        self,
        item_id: int,
        name: str,
        base_price: float,
        sweetness: str = "100%",
        is_large: bool = False,
    ):
        super().__init__(item_id, name, base_price)
        self.sweetness = sweetness
        self.is_large = is_large

    def calculate_price(self) -> float:
        return round(self._base_price + (10.0 if self.is_large else 0.0), 2)

    def get_details(self) -> str:
        size = "แก้วใหญ่" if self.is_large else "แก้วปกติ"
        return f"{self.name} ({size}, หวาน {self.sweetness})"
