# Architecture

React + TypeScript + Vite is served locally and calls FastAPI over HTTP using a centralized Axios client. FastAPI validates requests, applies JWT authentication and backend role checks, then accesses Neon PostgreSQL through SQLAlchemy 2.0. Alembic manages schema changes. Statistical validation and IQR/Z-score anomaly detection run in Python. Original DES payloads are retained separately from proposed corrections. Audit events use an application-level SHA-256 hash chain. Business aggregates are only returned when the configured distinct-business threshold is met.

## Trust boundaries
- Browser never receives `DATABASE_URL` or `SECRET_KEY`.
- Shop users can only read/write transactions belonging to their business.
- Analysts receive aggregated DES/market summaries, not individual business transactions.
- Official DES observations are treated as read-only source records.
- AI explanations are deterministic and evidence-based by default; no automatic decision-making.

This is a college-project development implementation, not a certified government platform or security-audited production system.
