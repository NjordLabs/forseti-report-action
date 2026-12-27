#!/bin/sh
# Local CI parity for forseti-report-action (CI-008).
# ci-jobs: python-quality docs pins secrets-sast suppressions scaffold-verify codeql dependency-review selftest required
set -eu

SCRIPT_DIR="$(dirname "$0")"
SCRIPT_DIR="$(cd "${SCRIPT_DIR}" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
USE_DOCKER=1

while [ "$#" -gt 0 ]; do
	case "$1" in
	--no-docker)
		USE_DOCKER=0
		shift
		;;
	*)
		echo "usage: sh scripts/check-ci-local.sh [--no-docker]" >&2
		exit 2
		;;
	esac
done

cd "${ROOT}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

echo "==> uv sync"
uv sync --frozen --all-groups

echo "==> pytest (95% branch floor)"
uv run pytest

echo "==> mypy --strict + any-exprs density"
uv run mypy . \
	--exclude '(\.devops|\.venv|docs/guardrails|\.github/scaffold)' \
	--strict --show-error-codes \
	--any-exprs-report "${TMP_DIR}"
MYPY_ANY_DIR="${TMP_DIR}" uv run python -c '
import os
from pathlib import Path
lines = (Path(os.environ["MYPY_ANY_DIR"]) / "any-exprs.txt").read_text(encoding="utf-8").splitlines()
total = [ln for ln in lines if ln.strip().startswith("Total")]
assert total, lines
parts = total[-1].split()
anys = int(parts[1])
sloc = sum(
    sum(1 for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.strip().startswith("#"))
    for folder in ("src", "tests")
    for p in Path(folder).rglob("*.py")
)
density = (anys * 1000.0) / max(sloc, 1)
print(f"mypy any-exprs density: {density:.3f} per 1K SLOC ({anys} any / {sloc} SLOC)")
assert density < 1.0, f"Any expression density >= 1.0/1K SLOC: {density:.3f}\n" + "\n".join(lines)
'

echo "==> ruff check + format"
uv run ruff check src tests scripts/lint-doc-links.py scripts/validate-yaml.py
uv run ruff format --check src tests scripts/lint-doc-links.py scripts/validate-yaml.py

echo "==> pydoclint"
uv run pydoclint --style=google src tests

echo "==> interrogate"
uv run interrogate -vv -e .venv -e docs -e .github -e build -e dist .

echo "==> radon CC/MI"
uv run python -c '
import json, subprocess, sys
cc = json.loads(subprocess.check_output(["uv", "run", "radon", "cc", "-j", "src", "tests"], text=True))
bad_cc = [(p, b["name"], b["complexity"]) for p, bs in cc.items() for b in bs if b["complexity"] > 8]
mi = json.loads(subprocess.check_output(["uv", "run", "radon", "mi", "-j", "src", "tests"], text=True))
bad_mi = [(p, v["mi"]) for p, v in mi.items() if v["mi"] < 40.0]
blocks = [b["complexity"] for bs in cc.values() for b in bs]
avg_cc = sum(blocks) / len(blocks)
avg_mi = sum(v["mi"] for v in mi.values()) / len(mi)
if bad_cc or bad_mi or avg_cc > 5.0 or avg_mi < 60.0:
    print("radon failures:", bad_cc, bad_mi, avg_cc, avg_mi, file=sys.stderr)
    sys.exit(1)
print(f"radon passed for src and tests: average CC {avg_cc:.2f}, average MI {avg_mi:.2f}")
'

echo "==> bandit"
uv run bandit -c pyproject.toml -q -r src

echo "==> pylint"
uv run pylint . --ignore=".devops,build,.gradle,.venv,.github" --ignore-paths="^(\./)?(scripts|docs|mutants)/.*"

echo "==> vulture + deptry (PY-QUAL-003)"
uv run vulture . --exclude .venv,.github,docs/guardrails,build,dist,mutants
uv run deptry .

echo "==> pip-audit"
uv run pip-audit

echo "==> submodule pins"
sh scripts/check-submodule-pins.sh

echo "==> mutation floor matches the pinned profile (PY-TEST-005)"
floor="$(sed -n 's/^mutation_score_min: *\([0-9]*\).*/\1/p' docs/guardrails/python/profile.thresholds.yml)"
used="$(sed -n 's/^mutation_score_min: *\([0-9]*\).*/\1/p' .github/config/mutation-profile.yml)"
if [ -z "${floor}" ] || [ "${floor}" != "${used}" ]; then
	echo "error: mutation floor ${used:-missing} differs from the profile ${floor:-missing}" >&2
	exit 1
fi

echo "==> release tag format, Dependabot entries, guardrails packs"
sh .github/scaffold/scripts/check-tag-format.sh .
python3 .github/scaffold/scripts/check-dependabot-from.py .
python3 .github/scaffold/scripts/check-guardrails-packs.py --root .

echo "==> shfmt"
if command -v shfmt >/dev/null 2>&1; then
	shfmt --diff scripts/*.sh
else
	echo "error: shfmt is required" >&2
	exit 1
fi

echo "==> shellcheck"
if command -v shellcheck >/dev/null 2>&1; then
	shellcheck scripts/*.sh
fi

echo "==> yaml parse"
uv run python scripts/validate-yaml.py --root "${ROOT}" \
	.syft.yaml \
	action.yml \
	docs/issues.yml \
	docs/guardrail-deviations.yml \
	docs/issues-sync-targets.yml \
	.github/config/zizmor.yml \
	.github/dependabot.yml \
	.github/config/mutation-profile.yml \
	.github/workflows/ci.yml \
	.github/workflows/guardrails-report.yml \
	.github/workflows/mutation.yml \
	.github/workflows/release.yml \
	.github/workflows/scorecard.yml

echo "==> reusable workflow callers"
uv run python .github/scaffold/scripts/check-reusable-callers.py .github/workflows/*.yml

echo "==> markdown links"
python3 scripts/lint-doc-links.py --root "${ROOT}"

echo "==> suppressions"
if git rev-parse --verify origin/main >/dev/null 2>&1; then
	PYTHONPATH=scripts uv run python scripts/check_suppressions.py --base origin/main
fi

echo "==> A1 guardrails content check"
if git grep -nl "guardrails-index" -- ':!scripts/check-ci-local.sh' 2>/dev/null; then
	echo "error: guardrails-index reference found in public repo" >&2
	exit 1
fi

if [ "${USE_DOCKER}" = "1" ]; then
	sh "${SCRIPT_DIR}/check-ci-docker.sh"
fi

echo "Local CI parity finished."
