# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- The repository moves to `NjordLabs/forseti-report-action`. Change the owner in `uses:`. The commit SHA stays the same.

## [1.1.0] - 2026-12-27

### Upgrade notes

- The default `audience` is now the origin of `url`, such as `https://forseti.example`. Set `audience` when your tracker expects a value with a path or a trailing slash.
- An `http://` address is refused, except on `localhost`, `127.0.0.1`, and `::1`.

### Added

- `cf_access_client_id` and `cf_access_client_secret` send a Cloudflare Access service token. The request does not change when they are empty.
- The deviations file is checked before a token is requested. The message names the entry and the field.
- A refused report shows the problem code and the detail of the tracker.
- The release has a CycloneDX and an SPDX SBOM. It stops when the tag differs from the package version.
- A monthly workflow measures the mutation score.
- This repository reports its own guardrail deviations on a tag.

### Changed

- The licence is Apache-2.0, with a `NOTICE` file. Releases up to `v1.0.2` stay under the MIT License.
- `commondevops` is pinned to `v6.33.0` and `pydevops` to `4.1.0`. The quality job no longer has `actions: write`, and it fails on dead code and on undeclared dependencies.
- `docs/guardrails` and `.github/scaffold` are `1.23.0`.
- Every retry adds a random share of one second, and `Retry-After` also accepts a date.

### Fixed

- A failed download of `uv` or of the Python packages follows `fail-on-error`. Before, it always failed the job.
- Invalid YAML is a reported failure with its position. Before, it ended in a traceback.
- An odd value in `findings_summary` does not turn a stored report into a failure.
- A YAML timestamp is sent as a date. The tracker refused the time.
- A trailing slash in `guardrails-path` does not reach the report.
- `fail-on-error` accepts `True` and `TRUE` in every step.
- A redirect, such as a login page, fails at once and is not retried.
- Values from the tracker cannot break the table or the warning of the job summary.
- The scheduled Scorecard workflow starts. GitHub rejected it, because the caller did not match the reusable workflow. The local checks now compare every caller with its pinned workflow.

## [1.0.2] - 2026-12-20

`v1.0.1` has no signed assets, because its GitHub Release existed before the release workflow ran. Use `v1.0.2` instead.

### Fixed

- Every attempt requests a new OIDC token. The tracker accepts a token once, so a retry after a lost response was rejected as a replay and reported as a failure.
- HTTP 429 is retried. `Retry-After` in seconds is honoured up to 60 seconds.
- Messages in workflow annotations escape `%`, CR, and LF.
- The skip decision is a step output. It was written to the job environment, where later steps could see it.
- The reported generator version comes from the package metadata. It said `1.0.0` in `v1.0.1`.

### Changed

- JSON responses are decoded with `json.loads`. `v1.0.1` still used the YAML parser.
- `commondevops` is pinned to `v6.20.1` and `pydevops` to `3.11.4`.
- Local and CI YAML checks include `scorecard.yml`.

## [1.0.1] - 2026-12-15

### Fixed

- `action.yml` passes `--no-dev` to `uv run` so consumer tag pushes do not install development dependencies.
- `normalize_ingest_url` appends `/api/v1/reports` when given a base URL with a path prefix (for example `https://host/forseti`).
- `_decode_json_object` handles malformed UTF-8/YAML payloads safely with default empty objects.

### Added

- Scheduled OpenSSF Scorecard workflow (`.github/workflows/scorecard.yml`).

### Changed

- Bumped `ruff` to `0.17.6` in `pyproject.toml` and `uv.lock`.

## [1.0.0] - 2026-12-07

### Added

- Composite GitHub Action (`action.yml`) reporting `docs/guardrail-deviations.yml` to Forseti at tag time using GitHub Actions OIDC (`REL-PUB-007`, `FRA-ACTION-001`).
- Python package `src/forseti_report/` (hash-locked via `uv.lock`) with YAML date normalization, `git ls-tree HEAD` gitlink resolution, `::add-mask::` token protection, 3-retry exponential backoff on 5xx/network errors (no retry on 4xx), and `$GITHUB_STEP_SUMMARY` Markdown reporting.
- Canonical payload JSON Schema 2020-12 at `schema/report-v1.schema.json`.
- Offline test suite (`>= 95%` branch coverage) and CI `selftest` job against `tests/mock_server.py`.
- CI workflows calling `pydevops` `3.11.1`, `commondevops` `v6.19.0`, CodeQL, Dependency Review, and keyless signed releases (`common-release-sign`).
