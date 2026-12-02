"""
Adrian backend package.

Big picture: Adrian scans a public website and reports gaps against India's DPDP Act
2023 and DPDP Rules 2025. This package holds every backend pillar: `api` (HTTP in, JSON
out), `db` (storage), and, from milestone M1 on, the worker, scanner, ai, checks,
storage and reporting pillars. Shared settings live in `config.py`.
"""
