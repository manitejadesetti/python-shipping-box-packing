"""Pydantic v2 request and response schemas for the shipping box packing service."""

from typing import Annotated, Self

from pydantic import BaseModel, BeforeValidator, Field, field_validator, model_validator


def _validate_package_id(value: object) -> int | str:
    """Validate a package identifier while preserving its original value."""
    if isinstance(value, bool):
        raise ValueError("Package ID must be an integer or string, not a boolean.")
    if not isinstance(value, (int, str)):
        raise ValueError("Package ID must be an integer or string.")
    if isinstance(value, str) and not value.strip():
        raise ValueError("Package ID must not be empty or whitespace.")
    return value


PackageId = Annotated[int | str, BeforeValidator(_validate_package_id)]


class Package(BaseModel):
    """Input schema representing a single package to be packed."""

    id: PackageId = Field(..., description="Unique package identifier.")
    length: float = Field(
        ..., gt=0, allow_inf_nan=False, description="Package length (must be > 0)."
    )
    width: float = Field(
        ..., gt=0, allow_inf_nan=False, description="Package width (must be > 0)."
    )
    height: float = Field(
        ..., gt=0, allow_inf_nan=False, description="Package height (must be > 0)."
    )
    weight: float = Field(
        ..., ge=0, allow_inf_nan=False, description="Package weight (must be >= 0)."
    )


class PackingRequest(BaseModel):
    """Request payload containing packages to allocate into shipping boxes."""

    packages: list[Package] = Field(
        ..., description="List of packages to pack."
    )

    @model_validator(mode="after")
    def validate_unique_package_ids(self) -> Self:
        """Reject requests containing duplicate package IDs."""
        seen: set[PackageId] = set()
        duplicates: list[str] = []
        for pkg in self.packages:
            if pkg.id in seen and str(pkg.id) not in duplicates:
                duplicates.append(str(pkg.id))
            seen.add(pkg.id)
        if duplicates:
            raise ValueError(f"Duplicate package IDs found: {', '.join(duplicates)}")
        return self


class BoxAllocation(BaseModel):
    """Allocation details for a single shipping box."""

    box_type: str = Field(
        ..., min_length=1, description="Identifier or name of the selected box type."
    )
    package_ids: list[PackageId] = Field(
        ..., min_length=1, description="IDs of packages packed into this box."
    )

    @field_validator("box_type")
    @classmethod
    def validate_box_type(cls, value: str) -> str:
        """Ensure box_type is non-empty after trimming whitespace."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("box_type must not be empty or whitespace.")
        return stripped


class PackingResponse(BaseModel):
    """Response payload summarizing box allocations and total box count."""

    allocations: list[BoxAllocation] = Field(
        default_factory=list, description="List of allocated shipping boxes."
    )
    total_boxes: int = Field(
        ..., ge=0, description="Total number of shipping boxes allocated."
    )

    @model_validator(mode="after")
    def validate_total_boxes_matches_allocations(self) -> Self:
        """Ensure total_boxes equals the number of box allocations."""
        if self.total_boxes != len(self.allocations):
            raise ValueError(
                f"total_boxes ({self.total_boxes}) must match the number of "
                f"allocations ({len(self.allocations)})."
            )
        return self
