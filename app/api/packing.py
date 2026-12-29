"""FastAPI routes for the shipping box packing service."""

from fastapi import APIRouter, HTTPException, status

from app.algorithms.bin_packing import UnpackablePackageError, pack_packages
from app.schemas.package import BoxAllocation, PackingRequest, PackingResponse

router = APIRouter(prefix="/api/v1", tags=["packing"])


@router.post(
    "/pack",
    response_model=PackingResponse,
    status_code=status.HTTP_200_OK,
    summary="Pack packages into shipping boxes",
)
def pack_items(request: PackingRequest) -> PackingResponse:
    """Allocate a list of packages into feasible shipping boxes."""
    try:
        packed_boxes = pack_packages(request.packages)
    except UnpackablePackageError as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "message": str(exc),
                "package_id": exc.package_id,
                "reason": exc.reason,
            },
        ) from exc

    allocations = [
        BoxAllocation(box_type=packed_box.box.name, package_ids=packed_box.package_ids)
        for packed_box in packed_boxes
    ]
    return PackingResponse(allocations=allocations, total_boxes=len(allocations))
