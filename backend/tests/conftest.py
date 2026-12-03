"""
Shared pytest fixtures for the backend.

Big picture: tests never touch the developer's real database. At the very top of this file
we point DATABASE_URL at a separate database, `adrian_test`, on the same local Postgres
(`make db`). Doing it here, before any Adrian module reads its settings, means every piece
of code under test (the FastAPI app, the worker, Alembic's env.py) uses the test database
without needing special wiring.

Fixtures:
- `client`: an HTTP client for the FastAPI app, in-process (no server, no open port),
  talking to the (migrated) test database.
- `db_url`: the test database address. First use creates the database if needed and runs
  every Alembic migration on it, once per test run.
- `engine`: a SQLAlchemy engine on the test database. After each test that used it, all
  tables are emptied (TRUNCATE). We truncate instead of rolling back a transaction because
  queue tests deliberately use several real connections at once.
- `session`: a session on that engine, closed after the test.
- `make_scan`: inserts a site plus one scan for it and returns the scan.

Tests that don't ask for a database fixture (e.g. the "database unreachable" health test)
run without Postgres doing anything special.
"""

import os
import uuid
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from functools import partial
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest
from alembic import command
from alembic.config import Config
from playwright.sync_api import sync_playwright
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.orm import Session, sessionmaker

from adrian.config import Settings, get_settings

TEST_DATABASE_NAME = "adrian_test"
BACKEND_DIR = Path(__file__).resolve().parents[1]

# The developer's database address (from the environment or .env); we reuse its server and
# login, and only swap the database name.
DEV_DATABASE_URL = make_url(Settings().database_url)
TEST_DATABASE_URL = DEV_DATABASE_URL.set(database=TEST_DATABASE_NAME)

# Point all Adrian code at the test database. This must happen before the app is imported
# below, and the settings cache is cleared in case something read them already.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL.render_as_string(hide_password=False)

# Tests must not depend on the developer's own `.env` (e.g. ALLOW_PRIVATE_TARGETS=true or a
# real API key would change what the network guard and AI code do). Real environment
# variables win over `.env`, so we pin the values tests rely on here. A test that needs a
# different value sets it with monkeypatch and calls `get_settings.cache_clear()`.
os.environ.update(
    {
        "ALLOW_PRIVATE_TARGETS": "false",
        "ANTHROPIC_API_KEY": "",
        "SCAN_REUSE_MINUTES": "15",
        "SCAN_RATE_LIMIT_PER_IP_PER_MINUTE": "10",
        "RULESET_VERSION": "test-ruleset",
        "SCAN_REGION": "test",
    }
)
get_settings.cache_clear()

from fastapi.testclient import TestClient  # noqa: E402

from adrian.api.main import app  # noqa: E402
from adrian.api.rate_limit import scan_rate_limiter  # noqa: E402
from adrian.db.models import Base, Scan, ScanStatus, Site  # noqa: E402


@pytest.fixture
def client(db_url: str, engine: Engine) -> Iterator[TestClient]:
    """An HTTP client for the app; overrides and the rate limiter are reset after each test."""
    # Depending on `db_url` guarantees the test database exists before the app talks to it,
    # and on `engine` that rows the API wrote are emptied after the test.
    scan_rate_limiter.reset()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    scan_rate_limiter.reset()
    get_settings.cache_clear()


def _create_test_database_if_missing() -> None:
    """Create `adrian_test` on the local server, unless it already exists."""
    # CREATE DATABASE can't run inside a transaction, hence AUTOCOMMIT on the dev database.
    admin_engine = create_engine(DEV_DATABASE_URL, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as connection:
            exists = connection.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": TEST_DATABASE_NAME},
            ).scalar()
            if not exists:
                connection.execute(text(f'CREATE DATABASE "{TEST_DATABASE_NAME}"'))
    finally:
        admin_engine.dispose()


def _migrate_test_database() -> None:
    """Run `alembic upgrade head` on the test database."""
    # A Config without an .ini file: env.py then skips alembic.ini's logging setup, which
    # would otherwise switch off loggers pytest relies on. env.py reads DATABASE_URL (set
    # above), so the migrations land in the test database.
    alembic_config = Config()
    alembic_config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    command.upgrade(alembic_config, "head")


@pytest.fixture(scope="session")
def db_url() -> str:
    """Address of a migrated, ready-to-use test database (prepared once per test run)."""
    _create_test_database_if_missing()
    _migrate_test_database()
    return TEST_DATABASE_URL.render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def _shared_engine(db_url: str) -> Iterator[Engine]:
    """One connection pool for the whole test run."""
    test_engine = create_engine(db_url)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def engine(_shared_engine: Engine) -> Iterator[Engine]:
    """The test-database engine; every table is emptied after the test."""
    yield _shared_engine
    # Remove every row (and reset id counters) so the next test starts from a clean slate.
    table_names = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with _shared_engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {table_names} RESTART IDENTITY CASCADE"))


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    """Makes sessions on the test database, configured like the app's own factory."""
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def session(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """A session on the test database, closed after the test."""
    with session_factory() as test_session:
        yield test_session


@pytest.fixture
def make_scan(session: Session) -> Callable[..., Scan]:
    """Factory: insert a new site and one scan for it (default status queued), commit."""

    def _make_scan(status: ScanStatus = ScanStatus.QUEUED) -> Scan:
        # A unique origin per call, so tests can create several independent sites.
        site = Site(origin=f"https://{uuid.uuid4().hex[:12]}.example.in")
        session.add(site)
        session.flush()
        scan = Scan(site_id=site.id, status=status, ruleset_version="test", region="local")
        session.add(scan)
        session.commit()
        return scan

    return _make_scan


@pytest.fixture
def serve_fixture_site() -> Callable[[Path], AbstractContextManager[str]]:
    """Serve one static fixture folder on a random localhost port until its context exits."""

    @contextmanager
    def serve(site_directory: Path) -> Iterator[str]:
        # Each test gets its own ephemeral port, so parallel scanner tests do not collide.
        handler = partial(SimpleHTTPRequestHandler, directory=str(site_directory))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        server.daemon_threads = True
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()

    return serve


# Browser tests (scanner and the checks' fixture-site acceptance test) skip without Chromium.
# When ADRIAN_REQUIRE_BROWSER is "1" (CI sets it), a missing Chromium fails them instead, so
# browser tests can never silently stop running.
@pytest.fixture(scope="session")
def chromium_available() -> None:
    """Run browser integration tests only when Chromium was installed (required in CI)."""
    with sync_playwright() as playwright:
        executable = Path(playwright.chromium.executable_path)
    if not executable.is_file():
        message = "Chromium is not installed in this environment"
        if os.environ.get("ADRIAN_REQUIRE_BROWSER") == "1":
            pytest.fail(f"{message}, but ADRIAN_REQUIRE_BROWSER=1 requires it")
        pytest.skip(message)


# A route is an HTML string (served as 200 text/html), a fixed (status, headers, body)
# answer, or a function that writes the response itself, e.g. one byte per second.
RouteAnswer = str | tuple[int, dict[str, str], bytes] | Callable[[BaseHTTPRequestHandler], None]


@pytest.fixture
def serve_routes() -> Callable[[dict[str, RouteAnswer]], AbstractContextManager[str]]:
    """Serve a dict of path -> answer on a random localhost port until the context exits."""

    @contextmanager
    def serve(routes: dict[str, RouteAnswer]) -> Iterator[str]:
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args: object) -> None:
                """Keep test output quiet."""

            def do_GET(self) -> None:
                """Answer from the routes table; unknown paths are a plain 404."""
                answer = routes.get(self.path.split("?", maxsplit=1)[0])
                if callable(answer):
                    answer(self)
                    return
                if isinstance(answer, str):
                    answer = (200, {"Content-Type": "text/html; charset=utf-8"}, answer.encode())
                status, headers, body = answer or (404, {}, b"not found")
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.daemon_threads = True
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()

    return serve
