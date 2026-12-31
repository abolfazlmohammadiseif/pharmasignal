# Progress

Current lesson: 4 | Status: done
Last commit: <hash> — <message>
Done:
- Repository: https://github.com/abolfazlmohammadiseif/pharmasignal
- Lesson 1: repo skeleton, problem statement, ADR 0001, first PR, clean-clone check, lockfile and conflict exercises, interview recording
- Lesson 2: core/config.py, core/errors.py, core/logging.py, data/schemas.py, unit tests, mypy clean, interview recording
- Lesson 3: ruff, pytest config, coverage gate, network guard, redaction fix (TDD), pre-commit, GitHub Actions CI, PR template, main ruleset, interview recording
- Lesson 4: FastAPI app, /v1/health, /v1/documents, problem details, request ID middleware, idempotency, pagination, API tests, blocking demo, interview recording
Pending: start lesson 5 (Docker, Compose, PostgreSQL)
Environment notes: WSL/Linux, uv, Python 3.12; proxy/index: -; model provider: ollama (default in config, not used yet)
Decisions / deviations from syllabus:
- pytest added in lesson 1 for a smoke test
- No separate end-of-lesson homework; any exercise is inside the lesson with its answer
- The teacher shows the full PROGRESS.md at the end of every lesson
Tech debt and open errors: in-memory document storage (lesson 5); uvicorn logs are not JSON
Weak interview topics: -