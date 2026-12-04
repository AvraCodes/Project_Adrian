"""
Backend settings.

Big picture: every tunable value (database address, scan limits, AI model names, retention
periods...) is read once into a single `Settings` object. Other modules call
`get_settings()` instead of reading environment variables themselves, so there is one
place to see every knob. The variables and their defaults mirror the repo-root
`.env.example`; their meaning is described in docs/01-architecture/ARCHITECTURE.md §8.

Order of precedence: real environment variables win over the repo-root `.env` file, which
wins over the defaults written here.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# The repo-root `.env` is found relative to this file (backend/src/adrian/config.py), so
# settings load the same way whether we start from the repo root, backend/, or a test run.
REPO_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE = REPO_ROOT / ".env"


class Settings(BaseSettings):
    """All backend settings. Field names match the env variable names, lower-cased."""

    # `extra="ignore"` lets the shared .env carry values meant for other tools without
    # breaking startup.
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    # Database (Postgres from docker-compose.yml).
    database_url: str = "postgresql+psycopg://adrian:adrian@localhost:5432/adrian"

    # AI is optional: an empty key switches AI features off and rule-based fallbacks run.
    anthropic_api_key: SecretStr = SecretStr("")
    adrian_ai_model: str = "claude-sonnet-5-5"
    adrian_ai_fast_model: str = "claude-haiku-5-5"
    ai_daily_budget_usd: float = 5.0

    # Scanning limits: be a polite guest on other people's servers.
    scan_max_pages: int = 30
    scan_page_timeout_seconds: int = 20
    scan_hard_timeout_seconds: int = 360
    scan_reuse_minutes: int = 15
    # Scan requests per visitor IP per minute: generous while we test, tighten before launch.
    scan_rate_limit_per_ip_per_minute: int = 10
    scan_user_agent: str = "AdrianBot/0.1 (+https://adrian.example/bot)"
    scan_region: str = "local"
    # The public IP our scans leave from. Shown in the "this site blocks automated checks"
    # note, so a site can allow Adrian by name AND address, never by name alone.
    scan_egress_ip: str = ""

    # Safety (ADR-0010): true ONLY in tests/dev so fixture sites on localhost can be scanned.
    allow_private_targets: bool = False

    # Screenshots (ADR-0012): local disk now, object storage later.
    media_backend: Literal["local", "s3"] = "local"
    media_dir: str = "./data/media"

    # Retention: we keep data only as long as we need it.
    retention_screenshot_days: int = 30
    retention_scan_days: int = 90

    # Bumped whenever checks, severities or the tracker list change (ADR-0013).
    ruleset_version: str = "2026.12.10"

    # Misc: log style, and the web app's address allowed by CORS.
    log_format: Literal["pretty", "json"] = "pretty"
    web_origin: str = "http://localhost:3000"

    # "production" turns on the startup checks below; the deploy sets it (deploy/).
    environment: Literal["development", "production"] = "development"

    @model_validator(mode="after")
    def _refuse_unsafe_production(self) -> "Settings":
        """In production, fail at startup on settings only fit for a laptop (Codex M7 review).

        A missing or half-filled production.env would otherwise start against the public
        development password, allow scans of private addresses, or answer on plain HTTP.
        """
        if self.environment != "production":
            return self
        problems = []
        if "adrian:adrian@" in self.database_url:
            problems.append("DATABASE_URL uses the development password")
        if self.allow_private_targets:
            problems.append("ALLOW_PRIVATE_TARGETS must be false")
        if not self.web_origin.startswith("https://"):
            problems.append("WEB_ORIGIN must be an https:// address")
        if problems:
            raise ValueError("Unsafe production settings: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    """Build the settings once per process and reuse them everywhere."""
    return Settings()
