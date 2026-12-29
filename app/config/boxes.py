"""Fixed shipping box catalogue configuration."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Box:
    """Immutable specification of a shipping box type."""

    name: str
    width: int
    height: int
    length: int
    max_weight: int


BOX_CATALOGUE: tuple[Box, ...] = (
    Box(name="A", width=150, height=150, length=150, max_weight=1000),
    Box(name="B", width=100, height=200, length=100, max_weight=1000),
    Box(name="C", width=300, height=400, length=300, max_weight=3000),
)
