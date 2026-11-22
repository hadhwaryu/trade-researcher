#!/usr/bin/env bash
# Paste when prompted. Never commit secret values.
set -euo pipefail
cd "$(dirname "$0")"
echo "Worker: catalyst-desk-worker"
echo "1/2 — CATALYST_DASHBOARD_ACCESS_SECRET (board password)"
npx wrangler secret put CATALYST_DASHBOARD_ACCESS_SECRET
echo "2/2 — CATALYST_GITHUB_STATE_TOKEN (GitHub PAT, Contents: Read on catalyst-desk)"
npx wrangler secret put CATALYST_GITHUB_STATE_TOKEN
echo "Done. Listing secret names only:"
npx wrangler secret list
