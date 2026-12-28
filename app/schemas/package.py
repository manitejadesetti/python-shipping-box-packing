"""Pydantic v2 request and response schemas for the shipping box packing service."""

import re
from typing import Self

from pydantic import BaseModel, Field, field_validator, model_validator

_PACKAGE_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def _validate_package_id(value: str) -> str:
    """Normalize and validate a package identifier."""
    stripped = value.strip()
    if not stripped:
        raise ValueError("Package ID must not be empty or whitespace.")
    if not _PACKAGE_ID_PATTERN.fullmatch(stripped):
        raise ValueError(
            "Package ID must start with an alphanumeric character and contain only "
            "letters, digits, hyphens, or underscores (max 64 characters)."
        )
    return stripped


class Package(BaseModel):
    """Input schema representing a single package to be packed."""

    id: str = Field(..., description="Unique package identifier.")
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

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        """Ensure package ID is non-empty and matches the allowed format."""
        return _validate_package_id(value)


class PackingRequest(BaseModel):
    """Request payload containing packages to allocate into shipping boxes."""

    packages: list[Package] = Field(
        ..., min_length=1, description="Non-empty list of packages to pack."
    )

    @model_validator(mode="after")
    def validate_unique_package_ids(self) -> Self:
        """Reject requests containing duplicate package IDs."""
        seen: set[str] = set()
        duplicates: list[str] = []
        for pkg in self.packages:
            if pkg.id in seen and pkg.id not in duplicates:
                duplicates.append(pkg.id)
            seen.add(pkg.id)
        if duplicates:
            raise ValueError(f"Duplicate package IDs found: {', '.join(duplicates)}")
        return self


class BoxAllocation(BaseModel):
    """Allocation details for a single shipping box."""

    box_type: str = Field(
        ..., min_length=1, description="Identifier or name of the selected box type."
    )
    package_ids: list[str] = Field(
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

    @field_validator("package_ids")
    @classmethod
    def validate_package_ids(cls, values: list[str]) -> list[str]:
        """Validate each package ID in the allocation."""
        return [_validate_package_id(v) for v in values]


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
