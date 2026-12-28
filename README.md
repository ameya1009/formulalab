# FormulaLab

Cosmetic and personal-care formulation research platform with strict provenance, deterministic physical/chemical science, honest uncertainty-aware ML, and regulatory compliance checks.

> **Research Notice**: Predictions are research support and do not replace stability testing, preservative challenge testing, safety assessment by a qualified assessor, or regulatory compliance review.

## Phase 1 (Data Model, Ingredient Database & Source Ingestion)

### Quickstart (Docker Compose)
```bash
docker compose up --build
```

### Local Development (Python 3.12+)
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

> **Live Deployment:** [https://formulalab-web.vercel.app](https://formulalab-web.vercel.app)

