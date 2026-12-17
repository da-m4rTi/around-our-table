# Contributing

Use synthetic data and separate volumes. Never run browser tests against a household installation. Keep store integrations and AI model access in external agents. Include translations and tests for new interactions.

## Local checks

Run the following from the root with Docker, Node 24, OpenSSL and a fresh Compose project.

```sh
docker build --target tests -t table-tests .
docker run --rm --network none table-tests
cd web
npm ci
npm test
npm run build
npx playwright install chromium
cd ..
export SECRET_DIR="$(mktemp -d)" ORIGIN=http://localhost:18108 AOT_PORT=18108
export COMPOSE_PROJECT_NAME="table-test-$(date +%s)" COMPOSE_FILE=compose.yaml:compose.test.yaml
scripts/init.sh
docker compose up -d --wait --build
AOT_E2E=1 npm --prefix web run e2e
docker compose exec -T app python - < tests/mcp_roundtrip.py
docker compose stop
```

The test override enables a known setup fixture and insecure cookies on a loopback port. Use it only with an isolated, disposable database. Each browser run creates one household. Use a fresh project for subsequent runs.

Run Ruff on Python sources and Prettier under web. The CI workflow scans the Git history and runs the same tests. Tag releases using semantic version numbers after the main checks pass.
