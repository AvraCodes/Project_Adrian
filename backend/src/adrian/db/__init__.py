"""
Database pillar.

Big picture: everything Adrian stores (sites, scans, findings, and the job queue itself)
lives in Postgres. This package owns the connection (`session.py`); table models arrive
in milestone M1 (`models.py`). Code is synchronous on purpose (ADR-0004).
"""
