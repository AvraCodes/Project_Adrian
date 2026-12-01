"""
API pillar.

Big picture: HTTP in, JSON out. The web app (and Bruno) talk to Adrian only through this
pillar. It validates input, reads/writes the database and enqueues jobs, but it never
scans a website itself; that is the worker's job (ARCHITECTURE §3).
"""
