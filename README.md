# Shipping Box Packing Service

A FastAPI-based 3D shipping box packing service that allocates a list of packages into a fixed catalogue of shipping boxes using a deterministic Best-Fit Decreasing heuristic.

## Project Overview

This service exposes an HTTP REST API built with **Python 3.12**, **FastAPI** (`0.169.1`), and **Pydantic v2** (`2.14.4`). Given a list of packages—each with an ID, 3D dimensions (`width`, `height`, `length`), and `weight`—the service determines a feasible 3D packing into fixed shipping box types (`A`, `B`, `C`) and returns the box allocations along with the total box count.

## Features

- **Fixed Shipping Box Catalogue**: Immutable `Box` specifications (`A`, `B`, `C`) with explicit dimension and weight limits.
- **Strict Input Validation (Pydantic v2)**:
  - Supports integer and non-empty string package IDs while preserving original values (rejects booleans and whitespace-only strings).
  - Enforces strictly positive finite dimensions (`width`, `height`, `length > 0`) and non-negative finite weights (`weight >= 0`).
  - Rejects `NaN`, `Infinity`, `-Infinity`, and duplicate package IDs within a request.
  - Allows empty package lists (`{"packages": []}`).
- **3D Orientation Handling**: Evaluates up to six unique axis-aligned orientations per package.
- **Deterministic Best-Fit Decreasing Heuristic**: Converts dimensions, coordinates, and weights via `Decimal(str(...))` so coordinate, boundary, overlap, and weight comparisons avoid binary floating-point representation and rounding errors (such as `0.1 + 0.2` drift).
- **Explicit Unpackable Package Handling**: Returns HTTP `422` with the affected package ID and reason instead of silently dropping items or returning HTTP `500`.
- **REST API & Health Check**: `POST /api/v1/pack` for packing and `GET /health` for service health checks.

## Project Structure

```text
.
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI application setup, router registration, GET /health
│   ├── algorithms/
│   │   ├── __init__.py
│   │   └── bin_packing.py       # Deterministic 3D Best-Fit Decreasing packing engine
│   ├── api/
│   │   ├── __init__.py
│   │   └── packing.py           # POST /api/v1/pack endpoint and HTTP error mapping
│   ├── config/
│   │   ├── __init__.py
│   │   └── boxes.py             # Frozen Box dataclass and fixed BOX_CATALOGUE (A, B, C)
│   └── schemas/
│       ├── __init__.py
│       └── package.py           # Pydantic v2 request/response schemas and validators
├── tests/
│   ├── test_api.py              # FastAPI endpoint integration tests
│   ├── test_boxes.py            # Box catalogue and immutability tests
│   ├── test_packing.py          # 3D packing, Decimal geometry, and edge-case tests
│   └── test_schemas.py          # Pydantic v2 schema validation tests
├── requirements.txt             # Pinned project dependencies
└── README.md
```

## Shipping Box Catalogue

The fixed catalogue defined in `app/config/boxes.py`:

| Box | Width | Height | Length | Max Weight | Volume |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | 150 | 150 | 150 | 1000 | 3,375,000 |
| **B** | 100 | 200 | 100 | 1000 | 2,000,000 |
| **C** | 300 | 400 | 300 | 3000 | 36,000,000 |

## Prerequisites

- **Python**: `3.12` (tested with `Python 3.12.3`)
- **pip** and **venv**

Key pinned dependencies (`requirements.txt`):
- `fastapi==0.169.1`
- `pydantic==2.14.4`
- `uvicorn==0.58.0`
- `pytest==9.2.0`
- `httpx==0.29.0`

## Installation and Setup

Create and activate a virtual environment, then install the pinned dependencies:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Running the Application

Start the FastAPI development server:

```bash
uvicorn app.main:app --reload
```

Interactive OpenAPI documentation is served by FastAPI at `/docs` once the server is running.

## API Documentation

### `GET /health`

Returns the service health status.

**Response (`200 OK`):**

```json
{
  "status": "ok"
}
```

### `POST /api/v1/pack`

Packs a list of packages into feasible shipping boxes from the fixed catalogue.

**Request (`PackingRequest`):**

```json
{
  "packages": [
    { "id": 123, "width": 10, "height": 10, "length": 10, "weight": 5 },
    { "id": "pkg-2", "width": 5, "height": 5, "length": 10, "weight": 10 }
  ]
}
```

**Success Response (`200 OK`, `PackingResponse`):**

```json
{
  "allocations": [
    {
      "box_type": "B",
      "package_ids": [123, "pkg-2"]
    }
  ],
  "total_boxes": 1
}
```

**Empty Input (`200 OK`):**

Sending `{"packages": []}` returns:

```json
{
  "allocations": [],
  "total_boxes": 0
}
```

**Error Responses (`422 Unprocessable Entity`):**

1. **Schema Validation Errors**: Returned automatically by FastAPI/Pydantic for missing fields, non-positive dimensions, negative weights, `NaN`/`Infinity`, empty/boolean package IDs, or duplicate package IDs.
2. **Unpackable Package Errors**: When a package exceeds the dimensions (across all 6 orientations) or weight capacity of every box in the catalogue, `UnpackablePackageError` is caught and returned as HTTP `422`:

```json
{
  "detail": {
    "message": "Package 'oversized-1' cannot fit in any box: dimensions (301.0x400.0x300.0) and/or weight (10.0) exceed all available box capacities.",
    "package_id": "oversized-1",
    "reason": "dimensions (301.0x400.0x300.0) and/or weight (10.0) exceed all available box capacities."
  }
}
```

## Running Tests

With the virtual environment activated:

```bash
pytest -v
```

Or without activating the virtual environment:

```bash
venv/bin/python -m pytest -v
```

## Packing Algorithm and Assumptions

The packing engine in `app/algorithms/bin_packing.py` implements a deterministic **3D Best-Fit Decreasing** heuristic:

1. **Package Ordering**: Packages are sorted by descending volume, with deterministic tie-breakers on maximum dimension, weight, package ID type, and stringified package ID.
2. **Six Orientations**: Each package is evaluated across up to six unique axis-aligned `(width, height, length)` permutations.
3. **3D Feasibility & Exact Decimal Arithmetic**:
   - Coordinates, dimensions, weights, and extreme-point anchors are stored and compared using `Decimal`.
   - Placements must stay within `[0, box.width] × [0, box.height] × [0, box.length]` and must not exceed `box.max_weight`.
   - Axis-aligned bounding-box (AABB) checks prevent 3D overlap while allowing exact face-to-face boundary touching.
4. **Best-Fit Among Open Boxes**: Existing open boxes are checked before opening a new box. Among feasible open boxes, the box that yields the smallest remaining volume is selected.
5. **Smallest Feasible New Box**: If no open box can fit the package, the smallest-volume catalogue box type (`B`, then `A`, then `C`) that satisfies both 3D dimensions and weight capacity is opened.
6. **Heuristic Nature & Extreme-Point Limitations**:
   - 3D bin packing is NP-hard; this greedy heuristic does **not** guarantee a globally optimal (minimum) number of boxes.
   - Extreme-point anchor generation only adds the three direct corner offsets `(x + width, y, z)`, `(x, y + height, z)`, and `(x, y, z + length)` without projecting onto adjacent faces, so valid placements in fragmented remaining space may be missed.

## Design Decisions

- **Separation of Concerns**:
  - `app/api/packing.py` handles HTTP routing and maps domain errors (`UnpackablePackageError`) to HTTP `422`.
  - `app/schemas/package.py` isolates Pydantic v2 request/response validation.
  - `app/config/boxes.py` centralizes the immutable box catalogue.
  - `app/algorithms/bin_packing.py` contains pure, FastAPI-independent 3D packing logic.

## Limitations

- **Implemented Behavior**:
  - Greedy, single-pass 3D Best-Fit Decreasing packing into boxes `A`, `B`, and `C`.
  - Axis-aligned rotations only (90-degree orthogonal orientations).
  - Synchronous in-memory execution with no persistence or authentication.
- **Potential Future Improvements** (not implemented):
  - Full extreme-point projection onto adjacent surfaces or guillotine/maximal-spaces splitting to reduce wasted fragmented space.
  - Optional return of 3D placement coordinates in the API response if visualization or pick-list instructions are needed.
