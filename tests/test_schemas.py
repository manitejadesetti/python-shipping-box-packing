"""Focused unit tests for Pydantic v2 package packing schemas."""

import math

import pytest
from pydantic import ValidationError

from app.schemas.package import (
    BoxAllocation,
    Package,
    PackingRequest,
    PackingResponse,
)


class TestPackageSchema:
    def test_valid_package_with_positive_weight(self) -> None:
        pkg = Package(id="pkg-001", length=10.0, width=5.5, height=3.2, weight=2.5)
        assert pkg.id == "pkg-001"
        assert pkg.length == 10.0
        assert pkg.width == 5.5
        assert pkg.height == 3.2
        assert pkg.weight == 2.5

    def test_valid_package_with_integer_id(self) -> None:
        pkg = Package(id=123, length=10, width=10, height=10, weight=5)
        assert pkg.id == 123
        assert isinstance(pkg.id, int)

    def test_valid_package_with_zero_weight(self) -> None:
        pkg = Package(id="PKG_002", length=1, width=2, height=3, weight=0)
        assert pkg.weight == 0.0

    @pytest.mark.parametrize(
        "raw_id",
        [
            "  pkg-123  ",
            "-pkg",
            "_pkg",
            "pkg@1",
            "pkg/1",
            "a" * 100,
        ],
    )
    def test_string_package_id_is_preserved_without_modification(self, raw_id: str) -> None:
        pkg = Package(id=raw_id, length=1.0, width=1.0, height=1.0, weight=0.0)
        assert pkg.id == raw_id

    @pytest.mark.parametrize("dimension", ["length", "width", "height"])
    @pytest.mark.parametrize("invalid_val", [0, 0.0, -1, -0.01, math.nan, math.inf, -math.inf])
    def test_invalid_dimensions_rejected(self, dimension: str, invalid_val: float) -> None:
        data = {
            "id": "pkg-1",
            "length": 10.0,
            "width": 5.0,
            "height": 4.0,
            "weight": 1.0,
            dimension: invalid_val,
        }
        with pytest.raises(ValidationError):
            Package(**data)

    @pytest.mark.parametrize("invalid_weight", [-0.001, -5, math.nan, math.inf, -math.inf])
    def test_negative_or_non_finite_weight_rejected(self, invalid_weight: float) -> None:
        with pytest.raises(ValidationError):
            Package(id="pkg-1", length=1.0, width=1.0, height=1.0, weight=invalid_weight)

    @pytest.mark.parametrize("invalid_id", ["", "   ", "\t\n", True, False])
    def test_invalid_package_ids_rejected(self, invalid_id: object) -> None:
        with pytest.raises(ValidationError):
            Package(id=invalid_id, length=1.0, width=1.0, height=1.0, weight=1.0)


class TestPackingRequestSchema:
    def test_valid_packing_request(self) -> None:
        req = PackingRequest(
            packages=[
                Package(id=123, length=2.0, width=2.0, height=2.0, weight=1.0),
                Package(id="pkg-2", length=3.0, width=3.0, height=3.0, weight=0.0),
            ]
        )
        assert len(req.packages) == 2

    def test_empty_packages_allowed(self) -> None:
        req = PackingRequest(packages=[])
        assert req.packages == []

    def test_duplicate_string_package_ids_rejected(self) -> None:
        with pytest.raises(ValidationError, match="Duplicate package IDs"):
            PackingRequest(
                packages=[
                    Package(id="pkg-1", length=2.0, width=2.0, height=2.0, weight=1.0),
                    Package(id="pkg-1", length=3.0, width=3.0, height=3.0, weight=2.0),
                ]
            )

    def test_duplicate_integer_package_ids_rejected(self) -> None:
        with pytest.raises(ValidationError, match="Duplicate package IDs"):
            PackingRequest(
                packages=[
                    Package(id=123, length=2.0, width=2.0, height=2.0, weight=1.0),
                    Package(id=123, length=3.0, width=3.0, height=3.0, weight=2.0),
                ]
            )


class TestResponseSchemas:
    def test_valid_box_allocation_and_packing_response(self) -> None:
        alloc = BoxAllocation(box_type="A", package_ids=[123, "pkg-2"])
        resp = PackingResponse(allocations=[alloc], total_boxes=1)
        assert resp.total_boxes == 1
        assert resp.allocations[0].box_type == "A"
        assert resp.allocations[0].package_ids == [123, "pkg-2"]

    def test_empty_packing_response_valid(self) -> None:
        resp = PackingResponse(allocations=[], total_boxes=0)
        assert resp.total_boxes == 0
        assert resp.allocations == []

    def test_empty_box_allocation_fields_rejected(self) -> None:
        with pytest.raises(ValidationError):
            BoxAllocation(box_type="   ", package_ids=["pkg-1"])

        with pytest.raises(ValidationError):
            BoxAllocation(box_type="A", package_ids=[])

        with pytest.raises(ValidationError):
            BoxAllocation(box_type="A", package_ids=["   "])

    def test_mismatched_total_boxes_rejected(self) -> None:
        alloc = BoxAllocation(box_type="A", package_ids=["pkg-1"])
        with pytest.raises(ValidationError, match="total_boxes"):
            PackingResponse(allocations=[alloc], total_boxes=2)

    def test_negative_total_boxes_rejected(self) -> None:
        with pytest.raises(ValidationError):
            PackingResponse(allocations=[], total_boxes=-1)
