#!/bin/sh
# Run CI steps backed by ghcr.io/pirlruc/ci-lint and markdownlint-cli2 in Docker.
set -eu

SCRIPT_DIR="$(dirname "$0")"
SCRIPT_DIR="$(cd "${SCRIPT_DIR}" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

CI_LINT_IMAGE="${FRA_CI_IMAGE:-ghcr.io/pirlruc/ci-lint@sha256:2794301842c92ac6c63b75bdae7ca4f833f4cc4d20ca28b23664bf0414af38b3}"
MDLINT_IMAGE="davidanson/markdownlint-cli2:v0.18.1@sha256:173cb697a255a8a985f2c6a83b4f7a8b3c98f4fb382c71c45f1c52e4d4fed63a"

echo "==> ci-lint (actionlint, shellcheck, zizmor, gitleaks)"
docker run --rm -v "${ROOT}:/work:ro" -w /work "${CI_LINT_IMAGE}" \
	sh -c '
		set -eu
		actionlint
		shellcheck scripts/*.sh
		if [ -f .github/config/zizmor.yml ]; then
			zizmor --offline --min-severity=low -c .github/config/zizmor.yml .github/workflows
		else
			zizmor --offline --min-severity=low .github/workflows
		fi
		gitleaks dir .
	'

echo "==> markdownlint"
docker run --rm -v "${ROOT}:/work:ro" -w /work "${MDLINT_IMAGE}" \
	"**/*.md" "#**/node_modules" "#**/docs/guardrails" "#**/.github/scaffold" "#**/.agents" "#**/.claude" "#**/.cursor" "#**/AGENTS.md" "#**/SKILLS.md" "#**/CLAUDE.md"

echo "Docker CI steps finished."
