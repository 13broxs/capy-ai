#!/bin/bash
# CAPY — Deploy to remote server via rsync.
# Run from local machine: bash scripts/deploy.sh user@host[:port] [/remote/path]

set -e

SERVER="${1:-${CAPY_SERVER:-capy@127.0.0.1}}"
REMOTE_DIR="${2:-${CAPY_REMOTE_DIR:-/home/capy/capy-agents}}"
LOCAL_DIR="$(dirname "$0")/.."

echo "=== Deploying CAPY to ${SERVER}:${REMOTE_DIR} ==="

rsync -avz --progress \
    --exclude='.venv/' \
    --exclude='archive/' \
    --exclude='data/*.db' \
    --exclude='data/screenshots/' \
    --exclude='data/backups/' \
    --exclude='data/browser_profile/' \
    --exclude='extensions/' \
    --exclude='config/.env' \
    --exclude='__pycache__/' \
    --exclude='*.pyc' \
    --exclude='.git/' \
    --exclude='wiki/' \
    "${LOCAL_DIR}/" "${SERVER}:${REMOTE_DIR}/"

echo ""
echo "=== Deploy Complete ==="
echo ""
echo "Next on the server:"
echo "  ssh ${SERVER}"
echo "  cd ${REMOTE_DIR}"
echo "  bash scripts/setup.sh        # first time only"
echo "  sudo systemctl restart capy"
