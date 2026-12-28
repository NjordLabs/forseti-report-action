# forseti-report-action

GitHub composite action that reports a repository's `docs/guardrail-deviations.yml` to the Forseti guardrails tracker on tagged releases ([REL-PUB-007](https://github.com/pirlruc/guardrails/blob/1.23.0/release/guardrails.md#publish)).

## Features

- Authenticates using GitHub Actions OIDC (`id-token: write`) with no long-lived secrets ([CI-038](https://github.com/pirlruc/guardrails/blob/1.23.0/ci/guardrails.md)).
- Reads the `docs/guardrails` gitlink via `git ls-tree HEAD` without checking out private submodules.
- Checks the deviations file before it asks for a token, and names the entry and the field that is wrong.
- Retries HTTP 429, 5xx, and network errors with a new OIDC token per attempt.
- Non-blocking by default (`fail-on-error: 'false'`): a tracker outage or a failed download of the Python environment emits a warning and does not fail a release.
- Refuses `http://` addresses, except on `localhost`, `127.0.0.1`, and `::1`.
- Masks the OIDC token with `::add-mask::` and writes a summary table to `$GITHUB_STEP_SUMMARY`.

## Usage

Pin by commit SHA ([CI-001](https://github.com/pirlruc/guardrails/blob/1.23.0/ci/guardrails.md)):

```yaml
permissions: {}

jobs:
  report:
    if: vars.FORSETI_URL != ''
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@<sha>
        with:
          persist-credentials: false
      - uses: NjordLabs/forseti-report-action@ad4d563d73c969f5cf8e6a395e0d9fa7f53caad3 # v1.1.0
        with:
          url: ${{ vars.FORSETI_URL }}
```

The repository moved from `pirlruc` to `NjordLabs`. Change the owner in your workflow. GitHub does not promise to redirect a `uses:` reference.

## Inputs

| Input | Required | Default | Description |
|-------|----------|---------|-------------|
| `url` | yes | — | Forseti URL, as a base (`https://forseti.example`) or with `/api/v1/reports` |
| `audience` | no | origin of `url` | OIDC token audience (`aud` claim). It must equal `FORSETI_OIDC_AUDIENCE` of the tracker |
| `deviations-file` | no | `docs/guardrail-deviations.yml` | Path to the deviations YAML file |
| `guardrails-path` | no | `docs/guardrails` | Path to the guardrails submodule gitlink |
| `fail-on-error` | no | `false` | Fail the step on error instead of warning and exiting 0 |
| `timeout-seconds` | no | `20` | HTTP request timeout in seconds |
| `cf_access_client_id` | no | empty | Client ID of a Cloudflare Access service token |
| `cf_access_client_secret` | no | empty | Client secret of that token. Pass it from a secret |

## Tracker behind Cloudflare Access

Set both inputs when a Cloudflare Access policy protects the tracker. The action then sends `CF-Access-Client-Id` and `CF-Access-Client-Secret` with the report, and only to the tracker. It masks the secret and never writes it to the log or the summary. With only one of the inputs, it sends neither and warns.

```yaml
        with:
          url: ${{ vars.FORSETI_URL }}
          cf_access_client_id: ${{ secrets.CF_ACCESS_CLIENT_ID }}
          cf_access_client_secret: ${{ secrets.CF_ACCESS_CLIENT_SECRET }}
```

This is optional. Forseti checks the OIDC token of every report with or without Access.

## Payload contract

Canonical JSON Schema (2020-12): [`schema/report-v1.schema.json`](schema/report-v1.schema.json).

## Local verification

```sh
sh scripts/check-ci-local.sh
```

## License

Apache License 2.0. See [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). Releases up to `v1.0.2` stay under the MIT License.
