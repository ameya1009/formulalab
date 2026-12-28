"""Phase 5 API integration tests: health, evaluation, search, exports (JSON/XLSX/PDF), and BO."""

import pytest
from app.main import app
from httpx import ASGITransport, AsyncClient


@pytest.mark.asyncio
async def test_health_and_formulation_api_and_exports() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        health = await client.get("/health")
        assert health.status_code == 200
        assert "Research support only" in health.json()["disclaimer"]

        eval_payload = {
            "region": "EU",
            "batch_size_g": 500.0,
            "ingredients": [
                {
                    "inci_name": "Glycerin",
                    "functional_role": "humectant",
                    "pct_ww": 5.0,
                    "phase": "A",
                    "cost_per_kg": 4.0,
                },
                {
                    "inci_name": "Caprylic/Capric Triglyceride",
                    "functional_role": "emollient",
                    "pct_ww": 10.0,
                    "phase": "B",
                    "cost_per_kg": 12.0,
                    "properties": {"required_hlb": 11.0},
                },
                {
                    "inci_name": "Polysorbate 60",
                    "functional_role": "emulsifier",
                    "pct_ww": 3.0,
                    "phase": "B",
                    "cost_per_kg": 11.0,
                    "properties": {"hlb": 14.9},
                },
            ],
        }
        ev_resp = await client.post("/api/v1/formulations/evaluate", json=eval_payload)
        assert ev_resp.status_code == 200
        ev_data = ev_resp.json()["evaluation"]
        assert ev_data["mass_balance"]["total_pct"] == pytest.approx(100.0)

        for fmt in ("json", "xlsx", "pdf"):
            exp = await client.post(f"/api/v1/exports/{fmt}", json={"evaluation": ev_data})
            assert exp.status_code == 200
            assert len(exp.content) > 50

        bo_resp = await client.post(
            "/api/v1/ml/optimize",
            json={
                "region": "EU",
                "n_trials": 6,
                "candidates_by_role": {
                    "humectant": [
                        {
                            "inci_name": "Glycerin",
                            "functional_role": "humectant",
                            "min_pct": 2.0,
                            "max_pct": 5.0,
                            "phase": "A",
                            "cost_per_kg": 4.0,
                        }
                    ]
                },
            },
        )
        assert bo_resp.status_code == 200
        assert bo_resp.json()["total_trials"] == 6

        # Security check: unauthenticated lab-batch write must fail closed with 401
        unauth_batch = await client.post("/api/v1/ml/lab-batches", json={"batch_size_g": 100.0})
        assert unauth_batch.status_code == 401

        # Security check: disallowed upload extension must return 400
        bad_upload = await client.post(
            "/api/v1/ingredients/bulk-import",
            files={"file": ("evil.exe", b"MZ\x90\x00", "application/octet-stream")},
        )
        assert bad_upload.status_code == 400

        # Readiness probe
        ready = await client.get("/readyz")
        assert ready.status_code == 200
        assert ready.json()["status"] == "ready"
        assert ready.json()["auth_enforced_on_lab_batch_writes"] is True


def test_production_secret_fails_closed() -> None:
    from app.core.config import Settings

    insecure = Settings(app_env="production", jwt_secret="CHANGE_ME_IN_PRODUCTION")
    with pytest.raises(RuntimeError, match="Insecure JWT_SECRET"):
        insecure.validate_production_secrets()

    secure = Settings(app_env="production", jwt_secret="a" * 40)
    secure.validate_production_secrets()
