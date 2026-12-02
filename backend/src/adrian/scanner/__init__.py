"""
Scanner pillar: visits a public website and collects raw evidence.

Big picture: this pillar is the only part of Adrian that talks to the outside web. It
validates the URL a user typed (`urls.py`), refuses any address that points at a private or
internal network (`net_guard.py`, ADR-0010), and from milestone M2 on drives a real browser
to capture pages, requests, cookies and forms.

Rule: the scanner imports nothing from other Adrian pillars (not even `config`). Callers
pass in what it needs, such as `allow_private` and the user agent string.
"""
