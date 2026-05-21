#!/bin/bash
# Download and extract a browser wallet extension for Playwright.
# Usage:
#   bash scripts/install_wallet_extension.sh [metamask|rabby|phantom]
#
# Defaults to MetaMask. Picking a different backend just changes the
# destination folder and the download URL — selectors are still
# wallet-backend-aware via src/tools/wallet_manager.py.

set -e

BACKEND="${1:-metamask}"
cd "$(dirname "$0")/.."

EXTENSIONS_DIR="./extensions"
DEST_DIR="${EXTENSIONS_DIR}/${BACKEND}"

if [ -d "$DEST_DIR" ]; then
    echo "[$BACKEND] Already installed at ${DEST_DIR}"
    exit 0
fi

echo "=== Installing browser wallet extension: ${BACKEND} ==="

case "$BACKEND" in
    metamask)
        VERSION="12.4.1"
        URL="https://github.com/nicokant/metamask-chrome-extension/releases/download/${VERSION}/MetaMask_v${VERSION}.zip"
        ;;
    rabby)
        echo "Rabby: no automated mirror available."
        echo "Please download the latest .zip / .crx from https://rabby.io/ and extract to ${DEST_DIR}/"
        exit 1
        ;;
    phantom)
        echo "Phantom (Solana): no automated mirror available."
        echo "Please download the .crx from the Chrome Web Store and extract to ${DEST_DIR}/"
        exit 1
        ;;
    *)
        echo "Unknown backend: $BACKEND"
        echo "Supported: metamask | rabby | phantom"
        echo "(You can still install any extension manually into ./extensions/<name>/.)"
        exit 2
        ;;
esac

echo "[1/3] Downloading $BACKEND from $URL ..."
mkdir -p "${EXTENSIONS_DIR}"
wget -q -O "/tmp/${BACKEND}.zip" "$URL" || {
    echo "Direct download failed."
    echo "Download manually and extract to ${DEST_DIR}/."
    exit 1
}

echo "[2/3] Extracting..."
mkdir -p "$DEST_DIR"
unzip -q "/tmp/${BACKEND}.zip" -d "$DEST_DIR"

echo "[3/3] Cleaning up..."
rm -f "/tmp/${BACKEND}.zip"

echo "[$BACKEND] Installed to ${DEST_DIR}"
echo "Manifest: $(cat ${DEST_DIR}/manifest.json | python3 -c 'import json,sys;d=json.load(sys.stdin);print(d.get(\"name\",\"?\"), d.get(\"version\",\"?\"))' 2>/dev/null || echo "(manifest unreadable)")"

echo ""
echo "Now point config.yaml at it:"
echo "  browser.extension_path: \"./extensions/${BACKEND}\""
echo "  wallet.extension_backend: \"${BACKEND}\""
