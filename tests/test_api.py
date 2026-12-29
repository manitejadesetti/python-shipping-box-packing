"""Integration tests for the FastAPI shipping box packing endpoints."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


class TestHealthEndpoint:
    def test_health_check(self) -> None:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


class TestPackEndpoint:
    def test_successful_packing_single_box(self) -> None:
        payload = {
            "packages": [
                {"id": 123, "width": 10, "height": 10, "length": 10, "weight": 5},
                {"id": "pkg-2", "width": 5, "height": 5, "length": 10, "weight": 10},
            ]
        }
        response = client.post("/api/v1/pack", json=payload)
        assert response.status_code == 200

        body = response.json()
        assert body["total_boxes"] == 1
        assert len(body["allocations"]) == 1
        assert body["allocations"][0]["box_type"] == "B"
        assert body["allocations"][0]["package_ids"] == [123, "pkg-2"]

    def test_multiple_boxes_allocated(self) -> None:
        payload = {
            "packages": [
                {"id": "heavy-1", "width": 50, "height": 50, "length": 50, "weight": 600},
                {"id": "heavy-2", "width": 50, "height": 50, "length": 50, "weight": 600},
            ]
        }
        response = client.post("/api/v1/pack", json=payload)
        assert response.status_code == 200

        body = response.json()
        assert body["total_boxes"] == 2
        assert len(body["allocations"]) == 2
        assert all(alloc["box_type"] == "B" for alloc in body["allocations"])
        packed_ids = [pkg_id for alloc in body["allocations"] for pkg_id in alloc["package_ids"]]
        assert sorted(packed_ids) == ["heavy-1", "heavy-2"]

    def test_empty_package_list_returns_zero_boxes(self) -> None:
        response = client.post("/api/v1/pack", json={"packages": []})
        assert response.status_code == 200
        assert response.json() == {"allocations": [], "total_boxes": 0}

    def test_unpackable_oversized_package_returns_422(self) -> None:
        payload = {
            "packages": [
                {"id": "oversized-1", "width": 301, "height": 400, "length": 300, "weight": 10}
            ]
        }
        response = client.post("/api/v1/pack", json=payload)
        assert response.status_code == 422

        detail = response.json()["detail"]
        assert detail["package_id"] == "oversized-1"
        assert "oversized-1" in detail["message"]

    def test_unpackable_overweight_package_returns_422(self) -> None:
        payload = {
            "packages": [
                {"id": 999, "width": 10, "height": 10, "length": 10, "weight": 3001}
            ]
        }
        response = client.post("/api/v1/pack", json=payload)
        assert response.status_code == 422

        detail = response.json()["detail"]
        assert detail["package_id"] == 999
        assert "999" in detail["message"]

    def test_invalid_schema_input_returns_422(self) -> None:
        payload = {
            "packages": [
                {"id": "bad", "width": -5, "height": 10, "length": 10, "weight": 1}
            ]
        }
        response = client.post("/api/v1/pack", json=payload)
        assert response.status_code == 422
