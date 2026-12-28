# FormulaLab Architecture

```mermaid
flowchart LR
    UI["React + TypeScript + Vite Frontend"] -->|"REST JSON"| API["FastAPI Backend (backend/app)"]
    API --> Domain["Deterministic Chemistry & Regulatory Rules"]
    API --> Provenance["Ingredient / INCI Provenance Store"]
    API --> DB["PostgreSQL / SQLAlchemy + Alembic"]
    API --> Workers["Async Jobs (Celery)"]
```

## Design Principles (Benchmarked vs. OpenBeautyFacts & INCIDB)
1. **Strict Provenance:** Ingredient entries, limits, and physical properties link to authoritative references rather than unverified LLM text.
2. **Deterministic First:** Formulation math, percentage balances, HLB/phase calculations, and regulatory flags run deterministically before any ML assistance.
3. **Honest Safety Boundaries:** Predictions are research support only and do not replace stability testing, preservative challenge testing, or qualified safety assessments.
4. **Reproducible Deploys:** Docker Compose stack, Alembic migrations, Ruff linting, Pytest suite, and GitHub Actions CI covering both backend and frontend.
