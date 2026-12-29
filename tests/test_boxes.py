"""Unit tests for the fixed shipping box catalogue."""

from dataclasses import FrozenInstanceError

import pytest

from app.config.boxes import BOX_CATALOGUE, Box


class TestBoxCatalogue:
    def test_catalogue_contains_exact_three_boxes(self) -> None:
        assert isinstance(BOX_CATALOGUE, tuple)
        assert len(BOX_CATALOGUE) == 3
        assert [box.name for box in BOX_CATALOGUE] == ["A", "B", "C"]

    @pytest.mark.parametrize(
        ("index", "expected"),
        [
            (0, Box(name="A", width=150, height=150, length=150, max_weight=1000)),
            (1, Box(name="B", width=100, height=200, length=100, max_weight=1000)),
            (2, Box(name="C", width=300, height=400, length=300, max_weight=3000)),
        ],
    )
    def test_box_dimensions_and_weight_limits(self, index: int, expected: Box) -> None:
        box = BOX_CATALOGUE[index]
        assert box == expected
        assert box.name == expected.name
        assert box.width == expected.width
        assert box.height == expected.height
        assert box.length == expected.length
        assert box.max_weight == expected.max_weight

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("name", "Z"),
            ("width", 999),
            ("height", 999),
            ("length", 999),
            ("max_weight", 9999),
        ],
    )
    def test_box_is_immutable(self, field: str, value: object) -> None:
        box = BOX_CATALOGUE[0]
        with pytest.raises(FrozenInstanceError):
            setattr(box, field, value)
