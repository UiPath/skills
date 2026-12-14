# uipath-connector-builder task tests

Task-tier coverage for the `uipath-connector-builder` skill (`uip is connectors builder`).

These tasks exercise the **offline authoring flow** only, which is hermetic and
needs no tenant or login:

```
init (offline via --organization) → auth (init --auth or auth set) → activity create (+ fields) → validate
```

They assert on the real generated artifacts under
`periodic-design-<org>-<slug>/app/element/` (`element.json`,
`standard-resources/*.json`), not on agent self-reports, so a task can't pass
just because `validate` was invoked.

Grade outcomes, not verbs, wherever the skill documents more than one valid
path. Example: OAuth2 can be configured inline with `init --auth oauth2 ...`
(the skill's "New connector" workflow) or with `auth set`; both write the same
`element.json`, so `oauth2-activity` checks the resulting auth block rather than
requiring `auth set`. Verb checks (`command_executed`) are fine for steps with
exactly one way to do them (`init`, `activity create`, `validate`).

| Task | Tier | Covers |
|------|------|--------|
| `init-validate` | smoke | scaffold a connector shell (auth `none`) + validate; element key is derived |
| `oauth2-activity` | e2e | init → OAuth2 auth → CRUD activity with a typed field schema → validate |
| `icon-dark-theme` | integration | install a solid-black vendor logo as `image.svg`; graded by `check_icon_contrast.py` (dark + light surface, no backdrop tile) because `validate` passes a black icon |
| `dry-run-mock` | smoke | write a vendor mock for the staged v4 connector in `_fixtures/acme-contacts` and dry-run it; graded by `_shared/check_dry_run.py` re-running the dry run: no error, warning or unanswered call, the by-id input comes from `inputs`, the connector is unchanged |
| `dry-run-vendor-error` | e2e | prove a vendor 429 with `retry-after` passes through the list activity: a route scoped to that activity and placed before the general one, while the auth test stage on the same endpoint still passes |

`dry-run-mock` and `dry-run-vendor-error` are `skip: true` until a dev CLI build has `uip is connectors builder dry-run` (UiPath/cli#6959); unskip them in the PR that first runs against one.

`import` / `publish` / `download` need `uip login` and a tenant, so they're out of
scope here — those belong in a live e2e run, not the hermetic task suite.
