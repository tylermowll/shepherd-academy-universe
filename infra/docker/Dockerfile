FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 AS web
WORKDIR /src
RUN npm install --global npm@12.2.3 \
    && npm install --global pnpm@12.30.1 --allow-scripts=pnpm
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/web/package.json apps/web/package.json
COPY tools/contracts/package.json tools/contracts/package.json
RUN pnpm install --frozen-lockfile
COPY apps/web apps/web
COPY tsconfig.json ./
COPY scripts/build-pwa.mjs scripts/build-pwa.mjs
RUN pnpm --filter @math-tutor/web build

# uv supplies the standalone Python 3.15 runtime copied into the final image.
FROM python:3.15.3-slim-bookworm@sha256:d774b04182cb28e408cc2857045ca7de23fcd4e813e901ea7c7038c0f43c8017 AS api
ENV UV_PYTHON_INSTALL_DIR=/opt/python UV_PYTHON_PREFERENCE=only-managed UV_LINK_MODE=copy
RUN pip install --no-cache-dir uv==0.14.0
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
COPY apps/api/src apps/api/src
RUN uv sync --locked --no-dev --python "$(cat .python-version)" --python-preference only-managed
# Installers are build tools. Remove their code and bundled wheels from the
# standalone interpreter; application dependencies live in the separate venv.
RUN .venv/bin/python - <<'PYTHON'
import shutil
import sys
from pathlib import Path
runtime = Path(sys.base_prefix)
stdlib = runtime / f"lib/python{sys.version_info.major}.{sys.version_info.minor}"
for directory in (stdlib / "site-packages", stdlib / "ensurepip"):
    shutil.rmtree(directory)
for installer in (runtime / "bin").glob("pip*"):
    installer.unlink()
PYTHON

FROM gcr.io/distroless/cc-debian13:nonroot@sha256:147226966a55b5d45e282d5c504872f2b0abcc2ef2a3a7eba44f8e175f872bdd
COPY --from=api /opt/python /opt/python
COPY --from=api /app/.venv /app/.venv
COPY --from=api /app/apps/api/src /app/apps/api/src
COPY apps/api/migrations /app/apps/api/migrations
COPY apps/api/alembic.ini /app/apps/api/alembic.ini
COPY --from=web /src/apps/web/dist /app/web
ENV PATH=/app/.venv/bin:/usr/bin DATABASE_URL=sqlite+pysqlite:////app/data/math_tutor.sqlite3 MATH_TUTOR_DATA_DIR=/app/data PYTHONDONTWRITEBYTECODE=1
WORKDIR /app/apps/api
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "math_tutor.api.app:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers", "--no-access-log"]
