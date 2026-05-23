#!/usr/bin/env bash
# First-time setup script for Trading Terminal.
# Run this once after cloning the repository.
set -euo pipefail

YELLOW='\033[1;33m'
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m'

info()    { echo -e "${GREEN}[setup]${NC} $*"; }
warn()    { echo -e "${YELLOW}[warn]${NC}  $*"; }
error()   { echo -e "${RED}[error]${NC} $*"; exit 1; }

# ── Prerequisites ────────────────────────────────────────────────────────────

command -v docker >/dev/null 2>&1 || error "Docker is not installed. See https://docs.docker.com/get-docker/"
command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1 || error "Docker Compose v2 is required. Update Docker Desktop or install the plugin."

info "Docker:         $(docker --version)"
info "Docker Compose: $(docker compose version)"

# ── Environment file ─────────────────────────────────────────────────────────

if [ ! -f .env ]; then
    info "Creating .env from .env.example …"
    cp .env.example .env

    # Generate a random SECRET_KEY
    SECRET=$(openssl rand -hex 32 2>/dev/null || python3 -c "import secrets; print(secrets.token_hex(32))")
    # Portable sed (macOS needs '' after -i)
    sed -i'' -e "s/^SECRET_KEY=.*/SECRET_KEY=${SECRET}/" .env
    info "Generated SECRET_KEY and wrote to .env"
    warn "Review .env and set POSTGRES_PASSWORD, REDIS_PASSWORD, JUPYTER_TOKEN before proceeding."
else
    info ".env already exists — skipping copy."
fi

# ── Directory structure ───────────────────────────────────────────────────────

info "Creating runtime directories …"
mkdir -p \
    backups \
    logs \
    notebooks/work \
    notebooks/data \
    postgres/data

# Jupyter notebooks directory needs to be writable by the container (uid 1000)
chmod 777 notebooks/work notebooks/data 2>/dev/null || true

info "Directories ready."

# ── Build images ─────────────────────────────────────────────────────────────

info "Building Docker images (this may take a few minutes on first run) …"
docker compose build --parallel

info "Build complete."

# ── Start services ────────────────────────────────────────────────────────────

info "Starting services …"
docker compose up -d postgres redis

info "Waiting for PostgreSQL to be ready …"
until docker compose exec -T postgres pg_isready -U trader -d trading_terminal >/dev/null 2>&1; do
    sleep 1
done
info "PostgreSQL is ready."

info "Waiting for Redis to be ready …"
until docker compose exec -T redis redis-cli ping 2>/dev/null | grep -q PONG; do
    sleep 1
done
info "Redis is ready."

# ── Database migrations ───────────────────────────────────────────────────────

info "Running Alembic migrations …"
docker compose run --rm backend alembic upgrade head
info "Migrations complete."

# ── Start remaining services ─────────────────────────────────────────────────

info "Starting remaining services …"
docker compose up -d

info "Waiting for backend to be healthy …"
for i in $(seq 1 30); do
    if curl -sf http://localhost/api/v1/system/health >/dev/null 2>&1; then
        break
    fi
    if [ "$i" -eq 30 ]; then
        warn "Backend health check timed out. Check logs: docker compose logs backend"
    fi
    sleep 2
done

# ── Summary ───────────────────────────────────────────────────────────────────

echo ""
echo -e "${GREEN}════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  Trading Terminal is ready!${NC}"
echo -e "${GREEN}════════════════════════════════════════════════${NC}"
echo ""
echo "  Dashboard:   http://localhost:3000"
echo "  API Docs:    http://localhost/docs"
echo "  JupyterLab:  http://localhost:8888"
echo "  Flower:      http://localhost:5555"
echo ""
echo "  Logs:        make logs"
echo "  Stop:        make down"
echo ""
