# Progress

Current lesson: 6 | Status: done
Last commit: <hash> — <message>
Done:
- Repository: https://github.com/abolfazlmohammadiseif/pharmasignal
- Lesson 1: repo skeleton, problem statement, ADR 0001, first PR, clean-clone check, lockfile and conflict exercises, interview recording
- Lesson 2: core/config.py, core/errors.py, core/logging.py, data/schemas.py, unit tests, mypy clean, interview recording
- Lesson 3: ruff, pytest config, coverage gate, network guard, redaction fix (TDD), pre-commit, GitHub Actions CI, PR template, main ruleset, interview recording
- Lesson 4: FastAPI app, /v1/health, /v1/documents, problem details, request ID middleware, idempotency, pagination, API tests, blocking demo, interview recording
- Lesson 5: Dockerfile (non-root), compose.yaml, PostgreSQL/pgvector, SQLAlchemy models, Alembic 0001, Postgres repository, readiness endpoint, integration tests and CI job, interview recording
- Lesson 6: openFDA and PubMed connectors, rate limit and retry, raw cache, idempotent ingestion with watermarks, data quality report and quarantine, SOURCES.md, recorded-response tests, interview recording
Pending: start lesson 7 (SQL, PySpark, Medallion on Databricks)
Environment notes: WSL/Linux, uv, Python 3.12, Docker Compose; proxy/index: -; model provider: ollama (default in config, not used yet)
Decisions / deviations from syllabus:
- pytest added in lesson 1 for a smoke test
- No separate end-of-lesson homework; any exercise is inside the lesson with its answer
- The teacher shows the full PROGRESS.md at the end of every lesson
- Repository boundary moved from api/ to data/
- Annotate @contextmanager with Generator[T, None, None] and @asynccontextmanager with AsyncGenerator[T, None] (Iterator forms are deprecated in Pylance)
- Ingestion writes JSONL files (input for the Bronze layer), not API database tables
Tech debt and open errors: uvicorn logs are not JSON; base images pinned by tag, not digest; postgres repository excluded from unit coverage; ingestion dependencies are also in the API image
Weak interview topics: -