"""Unit tests for the 3D Best-Fit Decreasing bin-packing algorithm."""

from decimal import Decimal
import json
import math

import pytest

from app.algorithms.bin_packing import (
    PackedBox,
    UnpackablePackageError,
    _aabbs_overlap,
    _to_dec,
    _unique_orientations,
    pack_packages,
)
from app.config.boxes import Box
from app.schemas.package import BoxAllocation, Package, PackingResponse


def _assert_valid_packing(packed_boxes: list[PackedBox]) -> None:
    """Verify all 3D placements stay inside box bounds, do not overlap, and obey weight."""
    for pb in packed_boxes:
        total_weight = sum((p.weight for p in pb.placements), Decimal("0"))
        assert total_weight <= Decimal(pb.box.max_weight)
        assert pb.used_weight == total_weight

        for i, a in enumerate(pb.placements):
            assert isinstance(a.x, Decimal)
            assert isinstance(a.y, Decimal)
            assert isinstance(a.z, Decimal)
            assert a.x >= 0
            assert a.y >= 0
            assert a.z >= 0
            assert a.x + a.width <= Decimal(pb.box.width)
            assert a.y + a.height <= Decimal(pb.box.height)
            assert a.z + a.length <= Decimal(pb.box.length)

            for b in pb.placements[i + 1 :]:
                assert not _aabbs_overlap(
                    a.x, a.y, a.z, a.width, a.height, a.length,
                    b.x, b.y, b.z, b.width, b.height, b.length,
                )


class TestOrientations:
    def test_all_six_unique_orientations_generated(self) -> None:
        orientations = _unique_orientations(Decimal("10"), Decimal("20"), Decimal("30"))
        assert len(orientations) == 6
        assert set(orientations) == {
            (Decimal("10"), Decimal("20"), Decimal("30")),
            (Decimal("10"), Decimal("30"), Decimal("20")),
            (Decimal("20"), Decimal("10"), Decimal("30")),
            (Decimal("20"), Decimal("30"), Decimal("10")),
            (Decimal("30"), Decimal("10"), Decimal("20")),
            (Decimal("30"), Decimal("20"), Decimal("10")),
        }

    @pytest.mark.parametrize(
        ("w", "h", "l"),
        [
            (10, 20, 30),
            (10, 30, 20),
            (20, 10, 30),
            (20, 30, 10),
            (30, 10, 20),
            (30, 20, 10),
        ],
    )
    def test_package_fits_in_any_of_six_orientations(
        self, w: float, h: float, l: float
    ) -> None:
        # Custom box only fits (10, 20, 30) in exact orientation (30, 10, 20)
        narrow_box = Box(name="NARROW", width=30, height=10, length=20, max_weight=100)
        pkg = Package(id="orient", width=w, height=h, length=l, weight=5)
        result = pack_packages([pkg], catalogue=[narrow_box])
        assert len(result) == 1
        placed = result[0].placements[0]
        assert (placed.width, placed.height, placed.length) == (30, 10, 20)
        _assert_valid_packing(result)


class TestBinPackingAlgorithm:
    def test_empty_package_input(self) -> None:
        assert pack_packages([]) == []

    def test_package_fitting_each_box_type(self) -> None:
        # Fits B (100x200x100, vol 2M)
        pkg_b = Package(id="fit-b", width=100, height=200, length=100, weight=500)
        res_b = pack_packages([pkg_b])
        assert len(res_b) == 1
        assert res_b[0].box.name == "B"
        _assert_valid_packing(res_b)

        # Fits A (150x150x150, vol 3.375M), does not fit B
        pkg_a = Package(id="fit-a", width=150, height=150, length=150, weight=500)
        res_a = pack_packages([pkg_a])
        assert len(res_a) == 1
        assert res_a[0].box.name == "A"
        _assert_valid_packing(res_a)

        # Fits C (300x400x300, vol 36M), does not fit A or B
        pkg_c = Package(id="fit-c", width=250, height=350, length=250, weight=2000)
        res_c = pack_packages([pkg_c])
        assert len(res_c) == 1
        assert res_c[0].box.name == "C"
        _assert_valid_packing(res_c)

    def test_rotation_allows_package_to_fit(self) -> None:
        # Box B is 100x200x100; package 200x100x100 only fits when rotated
        pkg = Package(id="rotated", width=200, height=100, length=100, weight=10)
        result = pack_packages([pkg])
        assert len(result) == 1
        assert result[0].box.name == "B"
        placed = result[0].placements[0]
        assert (placed.width, placed.height, placed.length) == (100, 200, 100)
        _assert_valid_packing(result)

    def test_multiple_packages_share_box_and_do_not_overlap(self) -> None:
        packages = [
            Package(id=1, width=100, height=100, length=100, weight=200),
            Package(id=2, width=100, height=100, length=100, weight=200),
        ]
        result = pack_packages(packages)
        assert len(result) == 1
        assert result[0].box.name == "B"
        assert sorted(result[0].package_ids) == [1, 2]
        _assert_valid_packing(result)

    def test_existing_box_tried_before_opening_new_box(self) -> None:
        packages = [
            Package(id="big", width=200, height=300, length=200, weight=500),
            Package(id="small", width=50, height=50, length=50, weight=50),
        ]
        result = pack_packages(packages)
        assert len(result) == 1
        assert result[0].box.name == "C"
        assert result[0].package_ids == ["big", "small"]
        _assert_valid_packing(result)

    def test_exact_weight_limit_and_decimal_sum_allowed(self) -> None:
        # 0.1 + 0.2 + 999.7 == 1000.0 exactly in Decimal
        packages = [
            Package(id="w1", width=10, height=10, length=10, weight=0.1),
            Package(id="w2", width=10, height=10, length=10, weight=0.2),
            Package(id="w3", width=10, height=10, length=10, weight=999.7),
        ]
        result = pack_packages(packages)
        assert len(result) == 1
        assert result[0].box.name == "B"
        _assert_valid_packing(result)

    def test_just_over_weight_limit_rejected_or_split(self) -> None:
        # 1000 + 1e-10 exceeds Box B and Box A max_weight (1000), so must use Box C
        pkg = Package(id="over-ab", width=10, height=10, length=10, weight=1000 + 1e-10)
        result = pack_packages([pkg])
        assert len(result) == 1
        assert result[0].box.name == "C"
        _assert_valid_packing(result)

        # 3000 + 1e-10 exceeds Box C max_weight (3000), must fail
        overweight = Package(id="over-c", width=10, height=10, length=10, weight=3000 + 1e-10)
        with pytest.raises(UnpackablePackageError, match="over-c"):
            pack_packages([overweight])

    def test_exact_dimensional_boundary_and_just_over_boundary(self) -> None:
        # Exact decimal sum 0.1 + 0.2 + 149.7 == 150.0 fits in Box A (150x150x150)
        exact_packages = [
            Package(id="d1", width=149.7, height=150, length=150, weight=1),
            Package(id="d2", width=0.1, height=150, length=150, weight=1),
            Package(id="d3", width=0.2, height=150, length=150, weight=1),
        ]
        res_exact = pack_packages(exact_packages)
        assert len(res_exact) == 1
        assert res_exact[0].box.name == "A"
        _assert_valid_packing(res_exact)

        # 150 + 1e-10 does not fit in A or B, must go to C
        just_over_a = Package(
            id="just-over-a", width=150 + 1e-10, height=150, length=150, weight=1
        )
        res_over_a = pack_packages([just_over_a])
        assert len(res_over_a) == 1
        assert res_over_a[0].box.name == "C"
        _assert_valid_packing(res_over_a)

        # 400 + 1e-10 exceeds even Box C's largest dimension (400)
        just_over_c = Package(
            id="just-over-c", width=300, height=400 + 1e-10, length=300, weight=1
        )
        with pytest.raises(UnpackablePackageError, match="just-over-c"):
            pack_packages([just_over_c])

    def test_volume_alone_does_not_guarantee_3d_fit(self) -> None:
        # Two 100x110x100 packages have total volume 2.2M < A's 3.375M,
        # yet 110 + 110 = 220 > 150 on every axis, so they cannot share one Box A.
        box_a = Box(name="A", width=150, height=150, length=150, max_weight=1000)
        packages = [
            Package(id="p1", width=100, height=110, length=100, weight=10),
            Package(id="p2", width=100, height=110, length=100, weight=10),
        ]
        result = pack_packages(packages, catalogue=[box_a])
        assert len(result) == 2
        _assert_valid_packing(result)

    def test_unpackable_package_by_dimensions_raises_error(self) -> None:
        oversized = Package(id="too-big", width=301, height=400, length=300, weight=10)
        with pytest.raises(UnpackablePackageError, match="too-big"):
            pack_packages([oversized])

    def test_unpackable_package_by_weight_raises_error(self) -> None:
        overweight = Package(id="too-heavy", width=10, height=10, length=10, weight=3001)
        with pytest.raises(UnpackablePackageError, match="too-heavy"):
            pack_packages([overweight])

    def test_deterministic_results_across_repeated_runs(self) -> None:
        packages = [
            Package(id="a", width=50, height=60, length=70, weight=100),
            Package(id="b", width=120, height=80, length=90, weight=200),
            Package(id="c", width=40, height=40, length=40, weight=50),
            Package(id="d", width=200, height=100, length=100, weight=300),
            Package(id=123, width=50, height=60, length=70, weight=100),
            Package(id="123", width=50, height=60, length=70, weight=100),
        ]
        baseline = pack_packages(packages)
        for _ in range(5):
            run = pack_packages(list(reversed(packages)))
            assert [(pb.box.name, pb.package_ids) for pb in run] == [
                (pb.box.name, pb.package_ids) for pb in baseline
            ]
        _assert_valid_packing(baseline)


class TestDecimalGeometryAndOverlap:
    def test_touching_boundaries_allowed_in_aabb_and_packing(self) -> None:
        # Two boxes touching flush at x=50 do not overlap
        assert not _aabbs_overlap(
            Decimal("0"), Decimal("0"), Decimal("0"), Decimal("50"), Decimal("50"), Decimal("50"),
            Decimal("50"), Decimal("0"), Decimal("0"), Decimal("50"), Decimal("50"), Decimal("50"),
        )
        # Touching packages share a single box without overlap
        packages = [
            Package(id="t1", width=50.5, height=100, length=100, weight=10),
            Package(id="t2", width=49.5, height=100, length=100, weight=10),
        ]
        result = pack_packages(packages)
        assert len(result) == 1
        assert result[0].box.name == "B"
        p1, p2 = result[0].placements
        assert p1.x + p1.width == p2.x
        _assert_valid_packing(result)

    def test_overlapping_boxes_detected(self) -> None:
        assert _aabbs_overlap(
            Decimal("0"), Decimal("0"), Decimal("0"), Decimal("50"), Decimal("50"), Decimal("50"),
            Decimal("49.9999999999"), Decimal("0"), Decimal("0"), Decimal("50"), Decimal("50"), Decimal("50"),
        )

    def test_decimal_dimensions_and_coordinates_preserved(self) -> None:
        packages = [
            Package(id="dec1", width=10.1, height=20.2, length=30.3, weight=1.25),
            Package(id="dec2", width=10.2, height=20.2, length=30.3, weight=2.75),
        ]
        result = pack_packages(packages)
        assert len(result) == 1
        assert all(
            isinstance(coord, Decimal)
            for anchor in result[0]._anchors
            for coord in anchor
        )
        assert result[0].used_weight == Decimal("4.00")
        _assert_valid_packing(result)

    def test_exact_weight_capacity_and_small_decimal_excess(self) -> None:
        box_b = Box(name="B", width=100, height=200, length=100, max_weight=1000)
        exact = [
            Package(id="e1", width=10, height=10, length=10, weight=999.75),
            Package(id="e2", width=10, height=10, length=10, weight=0.25),
        ]
        res_exact = pack_packages(exact, catalogue=[box_b])
        assert len(res_exact) == 1
        assert res_exact[0].used_weight == Decimal("1000.00")

        exceeds = [
            Package(id="o1", width=10, height=10, length=10, weight=999.75),
            Package(id="o2", width=10, height=10, length=10, weight=0.26),
        ]
        res_exceeds = pack_packages(exceeds, catalogue=[box_b])
        assert len(res_exceeds) == 2
        _assert_valid_packing(res_exceeds)

    @pytest.mark.parametrize(
        "bad_value",
        [
            math.nan,
            math.inf,
            -math.inf,
            Decimal("NaN"),
            Decimal("Infinity"),
            Decimal("-Infinity"),
            True,
            False,
        ],
    )
    def test_to_dec_rejects_non_finite_and_bool_values(self, bad_value: object) -> None:
        with pytest.raises(ValueError, match="finite numeric value"):
            _to_dec(bad_value)  # type: ignore[arg-type]

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (10, Decimal("10")),
            (10.5, Decimal("10.5")),
            (Decimal("10.25"), Decimal("10.25")),
        ],
    )
    def test_to_dec_accepts_valid_int_float_and_decimal(
        self, value: int | float | Decimal, expected: Decimal
    ) -> None:
        result = _to_dec(value)
        assert isinstance(result, Decimal)
        assert result == expected

    def test_packing_response_serializes_packed_boxes_to_json(self) -> None:
        packages = [
            Package(id=123, width=10.1, height=20.2, length=30.3, weight=1.25),
            Package(id="pkg-2", width=10.2, height=20.2, length=30.3, weight=2.75),
        ]
        packed = pack_packages(packages)
        response = PackingResponse(
            allocations=[
                BoxAllocation(box_type=pb.box.name, package_ids=pb.package_ids)
                for pb in packed
            ],
            total_boxes=len(packed),
        )
        payload = json.loads(response.model_dump_json())
        assert payload == {
            "allocations": [
                {
                    "box_type": "B",
                    "package_ids": ["pkg-2", 123],
                }
            ],
            "total_boxes": 1,
        }
