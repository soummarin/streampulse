#!/usr/bin/env bash
# Generate frontend/package-lock.json from the pinned package.json and prove `npm ci` accepts it.
set -euo pipefail
cd "$(dirname "$0")/../frontend"
command -v npm >/dev/null || { echo "npm not found (brew install node@20)"; exit 1; }
node -e 'process.exit(parseInt(process.versions.node) >= 20 ? 0 : 1)' || { echo "Node >= 20 required"; exit 1; }
rm -rf node_modules
npm install --package-lock-only --ignore-scripts --no-audit --no-fund
npm ci --ignore-scripts --no-audit --no-fund
echo "OK: frontend/package-lock.json created and verified with 'npm ci'. Commit it."
