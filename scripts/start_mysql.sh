#!/usr/bin/env bash
set -euo pipefail

# Start MySQL via Docker Compose (expects a service named 'mysql' or 'db')
if command -v docker >/dev/null 2>&1; then
  if [ -f docker-compose.yml ] || [ -f compose.yml ] || [ -f docker/compose.yml ]; then
    docker compose up -d mysql || docker compose up -d db || true
    echo "MySQL containers attempted to start."
  else
    echo "No docker-compose file found. Please start MySQL manually."
    exit 1
  fi
else
  echo "Docker is not installed or not in PATH. Please start MySQL manually."
  exit 1
fi















