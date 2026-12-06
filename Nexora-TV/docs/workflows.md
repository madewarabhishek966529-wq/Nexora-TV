# Workflows

[GitHub Actions](https://docs.github.com/en/actions) workflows in `.github/workflows/` automate the CLI.

| Workflow | Trigger | What it runs |
| -------- | ------- | ------------ |
| `ci` | push / pull request | `pytest` on Python 3.10 - 3.13 |
| `check` | pull request touching `streams/` | `api load`, `playlist lint`, `playlist validate --log-level error` on the changed files |
| `format` | manual | `api load`, `playlist format`, `lint`, `validate`; commits the result |
| `update` | daily 00:00 UTC / manual | `api load`, `playlist update`, `lint`, `validate`, `generate`, `export`, `readme update`; commits and deploys `dist/` to the `gh-pages` branch |
| `validate_issue` | issue opened / edited | `issue validate`; comments the errors and sets `check:passed` / `check:failed` |
| `validate_discussion` | discussion created / edited | `discussion validate` for the *Channel Search* category |
| `validate_label` | label added | Blocks self-approval of requests |

## Secrets and permissions

- `update`, `format` and the validators use a GitHub App token if `APP_ID` and `APP_PRIVATE_KEY` secrets exist, and fall back to `GITHUB_TOKEN`.
- Public playlists are deployed from `dist/` to the `gh-pages` branch of the same repository.
- To run workflows locally use [nektos/gh-act](https://github.com/nektos/gh-act), for example
  `gh act workflow_dispatch -W .github/workflows/update.yml`. Mock events live in `.github/mocks/events/`.
