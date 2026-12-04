#!/bin/sh
# Every check the code has to pass, run by the pre-push hook and by CI alike: the compose
# file parses, the image builds, and the code is formatted, linted, strictly typed and
# fully covered by its tests.
set -e
cd "$(dirname "$0")/.."

docker compose --env-file .env.example config --quiet
echo "docker-compose.yml is valid"
docker build --quiet . > /dev/null
echo "the image builds"

uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy
uv run --frozen pytest -q
