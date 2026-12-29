"""Deterministic 3D Best-Fit Decreasing bin-packing heuristic.

Approach:
1. Sort packages by descending volume (with deterministic tie-breakers on
   maximum dimension, weight, and package ID).
2. For each package, first attempt to place it into an already-open box using
   axis-aligned 3D extreme-point placement across all 6 package orientations,
   while enforcing box boundaries, non-overlapping AABB checks, and max weight.
   Among feasible open boxes, select the one with the smallest remaining volume
   (Best-Fit).
3. If no open box can accommodate the package, open the smallest-volume box type
   from the fixed catalogue (A, B, C) that satisfies both 3D dimensions (under
   any of the 6 orientations) and weight capacity.
4. If no box in the catalogue can fit a package, raise ``UnpackablePackageError``.

Limitations:
- 3D bin packing is NP-hard; this greedy heuristic does not guarantee a globally
  optimal (minimum) number of boxes.
- Extreme-point anchor generation is a fast heuristic and may miss valid
  placements in complex fragmented spaces.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from app.config.boxes import BOX_CATALOGUE, Box
from app.schemas.package import Package, PackageId

Numeric = int | float | Decimal


def _to_dec(value: Numeric) -> Decimal:
    """Convert a finite numeric value to Decimal."""
    if isinstance(value, bool):
        raise ValueError(f"Expected a finite numeric value, got boolean {value!r}.")
    dec = value if isinstance(value, Decimal) else Decimal(str(value))
    if not dec.is_finite():
        raise ValueError(f"Expected a finite numeric value, got {value!r}.")
    return dec


class UnpackablePackageError(ValueError):
    """Raised when a package cannot fit into any box in the catalogue."""

    def __init__(self, package_id: PackageId, reason: str) -> None:
        self.package_id = package_id
        self.reason = reason
        super().__init__(f"Package '{package_id}' cannot fit in any box: {reason}")


@dataclass(frozen=True)
class PlacedPackage:
    """A package placed at specific 3D coordinates inside a box."""

    package_id: PackageId
    x: Decimal
    y: Decimal
    z: Decimal
    width: Decimal
    height: Decimal
    length: Decimal
    weight: Decimal


@dataclass
class PackedBox:
    """A single shipping box and the packages placed inside it."""

    box: Box
    placements: list[PlacedPackage] = field(default_factory=list)
    used_weight: Decimal = Decimal("0")
    used_volume: Decimal = Decimal("0")
    _anchors: list[tuple[Decimal, Decimal, Decimal]] = field(
        default_factory=lambda: [(Decimal("0"), Decimal("0"), Decimal("0"))],
        repr=False,
    )

    @property
    def box_volume(self) -> Decimal:
        return Decimal(self.box.width) * Decimal(self.box.height) * Decimal(self.box.length)

    @property
    def remaining_volume(self) -> Decimal:
        return self.box_volume - self.used_volume

    @property
    def remaining_weight(self) -> Decimal:
        return Decimal(self.box.max_weight) - self.used_weight

    @property
    def package_ids(self) -> list[PackageId]:
        return [p.package_id for p in self.placements]

    def can_fit_weight(self, weight: Numeric) -> bool:
        return self.used_weight + _to_dec(weight) <= Decimal(self.box.max_weight)

    def find_placement(self, package: Package) -> PlacedPackage | None:
        """Find the first feasible 3D placement for ``package`` in this box."""
        d_weight = _to_dec(package.weight)
        if not self.can_fit_weight(d_weight):
            return None

        orientations = _unique_orientations(
            _to_dec(package.width),
            _to_dec(package.height),
            _to_dec(package.length),
        )
        sorted_anchors = sorted(self._anchors, key=lambda pt: (pt[2], pt[1], pt[0]))
        box_w = Decimal(self.box.width)
        box_h = Decimal(self.box.height)
        box_l = Decimal(self.box.length)

        for ax, ay, az in sorted_anchors:
            for w, h, l in orientations:
                if (
                    ax + w <= box_w
                    and ay + h <= box_h
                    and az + l <= box_l
                    and not self._overlaps_any(ax, ay, az, w, h, l)
                ):
                    return PlacedPackage(
                        package_id=package.id,
                        x=ax,
                        y=ay,
                        z=az,
                        width=w,
                        height=h,
                        length=l,
                        weight=d_weight,
                    )
        return None

    def add_placement(self, placement: PlacedPackage) -> None:
        """Commit a validated placement and update weight, volume, and anchors."""
        self.placements.append(placement)
        self.used_weight += placement.weight
        self.used_volume += placement.width * placement.height * placement.length

        box_w = Decimal(self.box.width)
        box_h = Decimal(self.box.height)
        box_l = Decimal(self.box.length)
        new_anchors = (
            (placement.x + placement.width, placement.y, placement.z),
            (placement.x, placement.y + placement.height, placement.z),
            (placement.x, placement.y, placement.z + placement.length),
        )
        for anchor in new_anchors:
            if (
                anchor[0] < box_w
                and anchor[1] < box_h
                and anchor[2] < box_l
                and anchor not in self._anchors
            ):
                self._anchors.append(anchor)

    def _overlaps_any(
        self,
        x: Decimal,
        y: Decimal,
        z: Decimal,
        w: Decimal,
        h: Decimal,
        l: Decimal,
    ) -> bool:
        for placed in self.placements:
            if _aabbs_overlap(
                x, y, z, w, h, l,
                placed.x, placed.y, placed.z, placed.width, placed.height, placed.length,
            ):
                return True
        return False


def _aabbs_overlap(
    ax: Numeric,
    ay: Numeric,
    az: Numeric,
    aw: Numeric,
    ah: Numeric,
    al: Numeric,
    bx: Numeric,
    by: Numeric,
    bz: Numeric,
    bw: Numeric,
    bh: Numeric,
    bl: Numeric,
) -> bool:
    """Return True if two axis-aligned bounding boxes strictly overlap in 3D."""
    d_ax, d_ay, d_az = _to_dec(ax), _to_dec(ay), _to_dec(az)
    d_aw, d_ah, d_al = _to_dec(aw), _to_dec(ah), _to_dec(al)
    d_bx, d_by, d_bz = _to_dec(bx), _to_dec(by), _to_dec(bz)
    d_bw, d_bh, d_bl = _to_dec(bw), _to_dec(bh), _to_dec(bl)

    return (
        d_ax < d_bx + d_bw
        and d_ax + d_aw > d_bx
        and d_ay < d_by + d_bh
        and d_ay + d_ah > d_by
        and d_az < d_bz + d_bl
        and d_az + d_al > d_bz
    )


def _unique_orientations(
    width: Decimal, height: Decimal, length: Decimal
) -> list[tuple[Decimal, Decimal, Decimal]]:
    """Return up to 6 unique axis-aligned (width, height, length) orientations."""
    candidates = (
        (width, height, length),
        (width, length, height),
        (height, width, length),
        (height, length, width),
        (length, width, height),
        (length, height, width),
    )
    seen: set[tuple[Decimal, Decimal, Decimal]] = set()
    result: list[tuple[Decimal, Decimal, Decimal]] = []
    for dims in candidates:
        if dims not in seen:
            seen.add(dims)
            result.append(dims)
    return result


def _package_volume(package: Package) -> Decimal:
    return _to_dec(package.width) * _to_dec(package.height) * _to_dec(package.length)


def _package_sort_key(package: Package) -> tuple[Decimal, Decimal, Decimal, str, str]:
    volume = _package_volume(package)
    max_dim = max(_to_dec(package.width), _to_dec(package.height), _to_dec(package.length))
    return (-volume, -max_dim, -_to_dec(package.weight), type(package.id).__name__, str(package.id))


def _box_sort_key(box: Box) -> tuple[int, int, str]:
    return (box.width * box.height * box.length, box.max_weight, box.name)


def pack_packages(
    packages: Sequence[Package],
    catalogue: Sequence[Box] = BOX_CATALOGUE,
) -> list[PackedBox]:
    """Pack packages into shipping boxes using 3D Best-Fit Decreasing.

    Args:
        packages: Sequence of validated ``Package`` objects to pack.
        catalogue: Fixed box types to use (defaults to ``BOX_CATALOGUE``).

    Returns:
        A list of ``PackedBox`` instances representing the allocated boxes.

    Raises:
        UnpackablePackageError: If any package exceeds all box dimensions or weights.
    """
    if not packages:
        return []

    sorted_packages = sorted(packages, key=_package_sort_key)
    sorted_catalogue = sorted(catalogue, key=_box_sort_key)
    open_boxes: list[PackedBox] = []

    for pkg in sorted_packages:
        pkg_volume = _package_volume(pkg)
        best_box: PackedBox | None = None
        best_placement: PlacedPackage | None = None
        best_remaining_vol: Decimal | None = None

        for packed_box in open_boxes:
            placement = packed_box.find_placement(pkg)
            if placement is not None:
                rem_vol = packed_box.remaining_volume - pkg_volume
                if best_remaining_vol is None or rem_vol < best_remaining_vol:
                    best_box = packed_box
                    best_placement = placement
                    best_remaining_vol = rem_vol

        if best_box is not None and best_placement is not None:
            best_box.add_placement(best_placement)
            continue

        # No open box could fit the package; open the smallest-volume box type that can.
        opened = False
        for box_type in sorted_catalogue:
            candidate_box = PackedBox(box=box_type)
            placement = candidate_box.find_placement(pkg)
            if placement is not None:
                candidate_box.add_placement(placement)
                open_boxes.append(candidate_box)
                opened = True
                break

        if not opened:
            raise UnpackablePackageError(
                pkg.id,
                (
                    f"dimensions ({pkg.width}x{pkg.height}x{pkg.length}) and/or "
                    f"weight ({pkg.weight}) exceed all available box capacities."
                ),
            )

    return open_boxes
