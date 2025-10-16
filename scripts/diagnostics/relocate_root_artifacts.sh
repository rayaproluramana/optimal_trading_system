#!/usr/bin/env bash
set -euo pipefail

mkdir -p outputs/{backtests,analytics,data} notebooks

# csv/parquet/feather/pkl/npz at root → outputs/data
for f in *.csv *.parquet *.feather *.npy *.npz *.pkl *.pickle; do
  [ -e "$f" ] && git mv "$f" outputs/data/ || true
done

# logs/html/png/pdf at root → outputs
for f in *.log *.html *.png *.jpg *.jpeg *.pdf; do
  [ -e "$f" ] && git mv "$f" outputs/ || true
done

# notebooks at root → notebooks
for f in *.ipynb; do
  [ -e "$f" ] && git mv "$f" notebooks/ || true
done

echo "Relocation complete. Review 'git status' then commit."


