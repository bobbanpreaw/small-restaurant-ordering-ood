from app.exceptions import TableOccupiedError


class Table:
    def __init__(self, table_number: int, capacity: int = 4, is_occupied: bool = False):
        self.table_number = table_number
        self.capacity = capacity
        self._is_occupied = bool(is_occupied)

    @property
    def is_occupied(self) -> bool:
        return self._is_occupied

    def occupy(self):
        if self._is_occupied:
            raise TableOccupiedError(f"โต๊ะ {self.table_number} ไม่ว่าง")
        self._is_occupied = True

    def release(self):
        self._is_occupied = False
