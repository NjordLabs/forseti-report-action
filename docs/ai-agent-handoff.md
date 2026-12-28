# AI Agent Handoff

Living snapshot for the next agent. The authored backlog is [`docs/issues.yml`](issues.yml). Do not copy it here.

**Last updated:** 2026-12-28
**Last agent focus:** Move of the repository to `NjordLabs` (`FRA-MOVE-001`).

---

## What this repo is

Public composite GitHub Action (`NjordLabs/forseti-report-action`) that reports a repository's `docs/guardrail-deviations.yml` to Forseti at tag time using GitHub Actions OIDC (`REL-PUB-007`).

**Visibility rule:** This repository is **public**. NEVER commit real exported index artifacts, guardrail text, or rationale here. Only JSON schemas, guardrail IDs, and synthetic test data are allowed.

## Pins

- `docs/guardrails`: annotated tag `1.23.0` (`dbf920f7bdf22f763221895a05be995aa1bb6bc5`)
- `.github/scaffold`: annotated tag `1.23.0` (`6147210a9d803e4d94833f325843cd50dc27fa9b`)
- `pydevops`: `4.1.0` (`c062711dfefb96233b34f7ed4cd115f080213a96`)
- `commondevops`: `v6.33.0` (`f7932e71ccde0323e83423dc58a2633d8d1a6341`)

## Delivery status

| Item | Status |
|------|--------|
| Initial scaffold seed (`main`) | done (`c968072`) |
| `FRA-ACTION-001` (`v1.0.0`) | done (PR #1, tag `v1.0.0` @ `be83406ed996a7279776faa8d359a884fbe90ef7`, signed release verified) |
| `FRA-ACTION-002` (`v1.0.1`) | code done (PR #10, `7958039`); release run 49632480712 failed, so the release has no signed assets |
| `FRA-ACTION-003` (`v1.0.2`) | done, signed release |
| `PYDEVOPS-001` | done |
| `FRA-ACTION-004` (`v1.1.0`) | done, signed release |
| `FRA-MOVE-001` | done. The report job of `forseti-api` `v0.4.2` loaded the action from `NjordLabs` |

## Verification

```sh
sh scripts/check-ci-local.sh
```

## Known pitfalls

- `common-scaffold-verify.yml` reads private `docs/guardrails` via `packs_token: ${{ secrets.GUARDRAILS_READ_TOKEN }}`.
- The scaffold sync overwrites `scripts/check_suppressions.py` and `scripts/lint-doc-links.py`. Put the typed argument namespace back after each sync, because `python-quality` counts `Any` in every script.
- CI runs the suppression and link checks of the pinned `commondevops` revision, not the copies in `scripts/`.
- `.github/config/mutation-profile.yml` repeats `mutation_score_min`, because CI cannot read the private guardrails submodule. Remove it when pirlruc/pydevops#411 ships. The local checks compare both values.
- `vulture` and `deptry` read their settings from `pyproject.toml`. CI passes `.` as the path.
- Release by pushing an annotated tag only. `common-release-sign.yml` creates the GitHub Release and fails if one exists.
- The tracker accepts each OIDC token once. Mint a new token for every attempt.
- `src/` cannot import `subprocess`: the quality job allows no bandit finding. `action.yml` runs `git ls-tree` and passes the commit on.
- The runtime keeps the hash-locked `uv` environment. The deviations file needs a YAML parser, and Python has none in its standard library.
- `python-quality` and `secrets-sast` run in private images under `ghcr.io/pirlruc`. They need the secret `GHCR_READ_TOKEN` (a second copy is for Dependabot) and `container_username: pirlruc`, because the token of a repository in another account cannot read those packages.
- The `$id` in `schema/report-v1.schema.json` keeps the owner `pirlruc`. It is an identifier that the tracker shares, not a link.
- The shared workflows stay on `pirlruc/*devops`. A signed asset of `v1.1.0` or earlier names `pirlruc/forseti-report-action` in its attestation.
- The files of a release are signed by a workflow of `pirlruc/commondevops`. Since the move, `gh attestation verify` needs `--signer-repo pirlruc/commondevops`.
- `json.loads` is typed through `Callable[[str], object]` to stay under the `pydevops` Any-density gate.

## Suggested next work

- `FRA-SCAF-001` and `FRA-LINK-001`: small open tasks from the review of 2026-12-24.
- Consumer adoption via the scaffold `--with-report` option after the tracker has a public ingest address.

*Last updated: 2026-12-28 — owner references for `FRA-MOVE-001`.*
