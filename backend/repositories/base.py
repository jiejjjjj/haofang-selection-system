"""集合仓储契约。"""
from typing import Protocol, TypeVar

T = TypeVar("T")


class Collection(Protocol[T]):
    def load_all(self) -> list[T]: ...
    def save_all(self, items: list[T]) -> None: ...
    def find(self, item_id: str) -> T | None: ...
    def upsert(self, item: T) -> None: ...
    def remove(self, item_id: str) -> bool: ...


def next_id(prefix: str, existing: list[str]) -> str:
    suffixes = (s[len(prefix):] for s in existing if s.startswith(prefix))
    return f"{max((int(n) for n in suffixes if n.isdigit()), default=0) + 1:04d}"
