# External App Management

Workflows for OAuth2 external clients via `uip admin external-apps`. See [identity-commands.md](identity-commands.md#external-apps--uip-admin-external-apps) for full syntax and flags.

External apps provide Client ID and Secret credentials for API integrations, CI/CD, and external systems. **They are not robot credentials.** See [Key Concepts — Robot Accounts vs External Apps](key-concepts.md#robot-accounts-vs-external-apps).

## Scopes and Grant Types

Run `uip admin scopes list --output json` to discover valid scopes.

- `--app-scope` grants app permissions for `client_credentials` (for example, `uip login --client-id`).
- `--user-scope` delegates user permissions for the `authorization_code` browser flow.
- Apps may have both, but each grant must use its matching scopes. Requesting user scopes through `client_credentials` fails with `not allowed to access User scopes`.
- `<APP_SCOPES>` and `<USER_SCOPES>` are comma-separated, no spaces: `<SCOPE_1>,<SCOPE_2>`.

## Create an External App

The app name, scopes, and redirect URI come from the user's request. Map a stated need to scope names from `uip admin scopes list`. If the request does not determine a value, ask for it; never copy one from an example or invent one.

### Confidential app (server-side)

1. Check for duplicates by running `uip admin external-apps list --output json`.
2. Run:
   ```bash
   uip admin external-apps create '<APP_NAME>' \
     --app-scope '<APP_SCOPES>' \
     --output json
   ```
3. Save the response immediately: `id` is the Client ID and `secret` is the Client Secret, shown only once.

### Public app (SPA/mobile)

Run:
```bash
uip admin external-apps create '<APP_NAME>' \
  --non-confidential \
  --user-scope '<USER_SCOPES>' \
  --redirect-uri '<REDIRECT_URI>' \
  --output json
```

Public apps have no client secret, require `--redirect-uri`, and support only `--user-scope`. Do not use `--app-scope` with `--non-confidential`; create a confidential app for app-only scopes.

### App with both scope types

Run:
```bash
uip admin external-apps create '<APP_NAME>' \
  --app-scope '<APP_SCOPES>' \
  --user-scope '<USER_SCOPES>' \
  --redirect-uri '<REDIRECT_URI>' \
  --output json
```

Any app with `--user-scope` requires `--redirect-uri` for authorization-code flow.

## Secrets

Run the following to generate a secret; its value is shown only once:
```bash
uip admin external-apps generate-secret '<CLIENT_ID>' --description '<DESCRIPTION>' --expiration '<EXPIRATION_DATE>' --output json
```

Confirm with the user first, then run the following to delete a secret; only the secret ID is required:
```bash
uip admin external-apps delete-secret <SECRET_ID> --output json
```

## Update an External App

Provide at least one update flag. Scopes are replaced, not merged; provide the complete list.

```bash
uip admin external-apps update <CLIENT_ID> \
  --name '<NEW_NAME>' \
  --app-scope '<APP_SCOPES>' \
  --output json
```

Valid update fields are `--name`, `--app-scope`, `--user-scope`, and `--redirect-uri`.

## Delete an External App

Confirm with the user first; deletion revokes all secrets and access. Then run:
```bash
uip admin external-apps delete <CLIENT_ID> --output json
```

## Federated Credentials

Use workload identity federation with external identity providers such as GitHub Actions or Azure AD to authenticate without client secrets.

### Create

The issuer and subject come from the user's request; ask for any part it does not determine, and never copy one from an example. Name the credential as the user asks, or after the workload it trusts.

```bash
uip admin external-apps federated-credentials create <CLIENT_ID> \
  --name '<CREDENTIAL_NAME>' \
  --issuer '<ISSUER>' \
  --audience '<AUDIENCE>' \
  --subject '<SUBJECT>' \
  --output json
```

For GitHub Actions, `<ISSUER>` is `https://token.actions.githubusercontent.com`, and `<SUBJECT>` has the form `repo:<OWNER>/<REPO>:ref:refs/heads/<BRANCH>` for the repository and branch the user names.

`--audience` is required and must equal the `aud` claim of the token the workload presents. For GitHub Actions, when the user names no audience, use GitHub's default, `https://github.com/<OWNER>` (the repository owner), and state in the result that the workflow must not request a custom audience. For any other identity provider, ask which audience the workload uses; never invent one.

### List

```bash
uip admin external-apps federated-credentials list <CLIENT_ID> --output json
```

### Update

All fields are required; updates are full replacements. Run `federated-credentials list` first and copy every field the user is not changing from it; the GitHub audience default applies only to create.

```bash
uip admin external-apps federated-credentials update <CLIENT_ID> <CREDENTIAL_ID> \
  --name '<CREDENTIAL_NAME>' \
  --issuer '<ISSUER>' \
  --audience '<AUDIENCE>' \
  --subject '<SUBJECT>' \
  --output json
```

### Delete

Confirm with the user first, then run:
```bash
uip admin external-apps federated-credentials delete <CLIENT_ID> <CREDENTIAL_ID> --output json
```

## Authenticate with an External App

Give the user this command for their CI/CD pipeline, external API integration, service-to-service call, or automated script. Never run it in this session: it replaces the stored login that every other session on the machine shares (Critical Rule 4), and it puts the client secret on your command line. Leave `<CLIENT_SECRET>` as a placeholder, or write `env.<SECRET_VARIABLE>` so the CLI reads the pipeline's secret variable; never fill in the value, which would show the secret a second time (Critical Rule 7).
```bash
uip login --client-id "<CLIENT_ID>" --client-secret '<CLIENT_SECRET>' --tenant '<TENANT_NAME>' --output json
```

## Error Handling

| Error | Cause | Fix |
|---|---|---|
| `already exists` | App name taken | Choose a unique name |
| `No fields to update` | No update flags provided | Provide `--name`, `--app-scope`, `--user-scope`, or `--redirect-uri` |
| `not found` | Invalid client ID | Run `external-apps list` to find the correct ID |
| `scope not found` | Invalid scope name | Run `uip admin scopes list` to find valid scopes |
| Non-confidential + `--app-scope` | Public apps cannot use app scopes | Use `--user-scope` only |
| User scopes without redirect URI | Authorization-code flow requires redirect | Add `--redirect-uri` |
