"""
API routes.

Big picture: one module per area of the API (health now; scans, sites and monitors from
M1 on). Each module exposes a `router` that `api/main.py` plugs into the app.
"""
