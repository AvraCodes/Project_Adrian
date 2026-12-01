"""
Worker pillar.

Big picture: a separate process (`python -m adrian.worker.main`) that takes scan jobs off
the Postgres queue (`queue.py`) and runs them through the scan pipeline (`pipeline.py`).
The API only enqueues; all slow work happens here. Run more worker processes to go faster
(ADR-0004).
"""
