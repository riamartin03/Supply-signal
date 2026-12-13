# Database schema

SQLAlchemy models are in `backend/app/models/entities.py`; initial Alembic migration is in `backend/alembic/versions/0001_initial_schema.py`.

Core tables: users, businesses, commodities, districts, datasets, des_records, quality_issues, anomalies, transactions, corrections, audit_logs and notifications. DES source payload is retained in `des_records.original_payload`. Corrections are stored in a separate table and do not overwrite DES rows. Transactions reference both a business and submitting user. Indexes support user email, role, business, commodity, district, date and review status lookups. Foreign keys preserve entity relationships.
