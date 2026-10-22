#!/usr/bin/env bash
# Thin wrapper: source env, then run a REA CLI command.
# Usage: ./tooling/rea.sh inspect-android-package "$APK"
set -euo pipefail
PROJECT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=../env.sh
. "$PROJECT/env.sh"
exec npx -y rea-agents@6.7.0 "$@"
