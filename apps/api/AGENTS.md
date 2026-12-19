# Backend instructions

Apply the root instructions. Backend contracts that need particular care:

- Keep exact mathematics and immutable domain objects independent of FastAPI,
  database models, and provider clients. Never evaluate learner text as code.
- Public Pydantic schemas must be separate from private persistence/domain objects.
  Prove with serialization tests that expected answers and secrets cannot leak.
- SQLite is the supported database (D004). Use SQLAlchemy/Alembic with Python's
  sqlite3 driver. On runtime changes, check `sqlite3.sqlite_version` in the
  selected interpreter against `MIN_SQLITE_VERSION` in
  [settings](src/math_tutor/settings.py).
- Enable WAL, foreign keys on every connection, bounded lock waits, and explicit
  transaction control. Keep writes short; inference happens after commit. API and
  worker share one local directory on one host; no network-mounted database.
- Apply learner ownership and adult authorization in backend services on every
  relevant operation; an opaque UUID is not authorization.
- Public API schema changes use `make contracts` to regenerate OpenAPI and frontend
  types, then `make contracts-check` to check drift.
- For persistence changes, test migrations, rollback and transaction behavior
  on disposable on-disk SQLite with production connection settings. Run
  `make test-integration` from the repo root. No database daemon or Docker is required.
