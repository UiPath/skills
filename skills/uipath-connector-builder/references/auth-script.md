# Auth Script (community route)

`app/element/v4/scripts/auth.js` checks the connection's credentials and says how every vendor call authenticates.

On a community-route connector, `auth set` (or `init --auth`) with `basic`, `apiKey`, `oauth2` or `oauth2ClientCredentials` creates the file as an empty skeleton (`Data.AuthScriptCreated: true`). Fill it in right after, from the vendor's API docs. An existing file is never overwritten.

`--validation-vendor-path` and `auth system create` are refused: the script does that work. So are `--api-key-param-name`, `--api-key-location` and `--api-key-prefix`: the script sets the header or query the credential goes in.

`validate` warns about an empty stage; `validate --checks rules` does not. Fill every stage before publishing.

Which section to read, by auth type:

| Auth type | Stages | Section |
|---|---|---|
| `basic`, `apiKey` | `connect`, `test` | [Write it](#write-it-basic-apikey) |
| `oauth2` | `authorize`, `connect`, `refresh`, `test` | [OAuth](#oauth) |
| `oauth2ClientCredentials` | `connect`, `refresh`, `test` | [Client credentials](#client-credentials) |

## Write it (`basic`, `apiKey`)

1. Read the config keys: `uip is connectors builder auth get --output json`.
2. `requestBase()`: return the headers or query the vendor expects ([table](#requestbase)).
3. `execute`: answer 400 for each config key the vendor requires that is empty.
4. Pick the vendor's cheapest read-only authenticated endpoint (current user, account) as the check. None in the docs → no vendor call.
5. `connect` and `test`: fill in as below. Keep the vendor call in one shared function.

## With a check endpoint

```javascript
const cfg = intsvc.connectionConfig;

function requestBase() {
  return { headers: { '<HEADER_NAME>': cfg.get('api.key') } };
}

async function execute(context) {
  if (!cfg.get('api.key')) {
    return { status: 400, headers: { 'content-type': 'application/json' }, body: { error: 'missing_api_key' } };
  }
  switch (context.stage) {
    case 'connect':
      return connect();
    case 'test':
      return test();
    default:
      return intsvc.auth.unsupported();
  }
}

async function connect() {
  const checked = await check();
  if (!checked.ok) {
    return checked;
  }
  return {
    status: 200,
    headers: { 'content-type': 'application/json' },
    body: {
      connectionIdentity: '<VENDOR_NAME> key',
      config: {},
      requestBase: requestBase(),
    },
  };
}

async function test() {
  return check();
}

const check = () => intsvc.http({
  method: 'GET',
  url: '<CHECK_PATH>',
  ...requestBase(),
});
```

## Without a check endpoint

No vendor call. `connect` returns the `requestBase`; `test` returns an empty success. Everything else is as above.

```javascript
async function connect() {
  return {
    status: 200,
    headers: { 'content-type': 'application/json' },
    body: {
      connectionIdentity: '<VENDOR_NAME> key',
      config: {},
      requestBase: requestBase(),
    },
  };
}

async function test() {
  return { status: 200, headers: { 'content-type': 'application/json' }, body: {} };
}
```

## requestBase

Always `{ headers }`, `{ query }` or both. A bare header map stores no credential and every activity call then fails.

| Auth type | Vendor expects | Return |
|---|---|---|
| `apiKey` | key in a header | `{ headers: { '<HEADER_NAME>': cfg.get('api.key') } }` |
| `apiKey` | key in the query | `{ query: { '<PARAM_NAME>': cfg.get('api.key') } }` |
| `basic` | Basic header | `{ headers: { Authorization: intsvc.auth.basic(cfg.get('username'), cfg.get('password')) } }` |
| `apiKey` | Bearer token | `` { headers: { Authorization: `Bearer ${cfg.get('api.key')}` } } `` |

Use the prefix the vendor documents (`Bearer`, `Token`, none).

## OAuth

`auth set --auth-type oauth2` (with `--authorization-url`, `--token-url`, `--scope`) writes the config keys and the skeleton. The script makes the token calls through two helpers and never sees the client secret, the code or a token: it gets references.

| Stage | What it does |
|---|---|
| `authorize` | builds the login URL |
| `connect` | trades `context.providerData.code` for tokens |
| `refresh` | trades the refresh token for new tokens |
| `test` | one cheap vendor call with the stored token |

```javascript
const cfg = intsvc.connectionConfig;
const client = () => ({
  url: cfg.get('oauth.token.url'),
  clientId: cfg.get('oauth.api.key'),
  clientSecret: cfg.get('oauth.api.secret'),
  clientAuth: '<CLIENT_AUTH>',   // client_secret_post or client_secret_basic, from the vendor's docs
});

async function execute(context) {
  switch (context.stage) {
    case 'authorize':
      return authorize(context);
    case 'connect':
      return connect(context);
    case 'refresh':
      return refresh(context);
    case 'test':
      return test(context);
    default:
      return intsvc.auth.unsupported();
  }
}

async function authorize(context) {
  const { url } = intsvc.auth.oauth2.authorizeUrl({
    url: cfg.get('oauth.authorization.url'),
    clientId: cfg.get('oauth.api.key'),
    redirectUri: cfg.get('oauth.callback.url'),
    state: context.providerData?.state,
    scope: cfg.get('oauth.scope'),
  });
  return { status: 200, headers: {}, body: { oauthUrl: url } };
}

async function connect(context) {
  return saved(await intsvc.auth.oauth2.getToken({
    ...client(),
    grantType: 'authorization_code',
    code: context.providerData?.code,
    redirectUri: cfg.get('oauth.callback.url'),
  }));
}

async function refresh(context) {
  return saved(await intsvc.auth.oauth2.getToken({
    ...client(),
    grantType: 'refresh_token',
    refreshToken: cfg.get('oauth.user.refresh_token'),
  }));
}

async function test(context) {
  return intsvc.http({
    method: 'GET',
    url: '<CHECK_PATH>',
    headers: { Authorization: 'Bearer ' + cfg.get('oauth.user.token') },
  });
}

// What connect and refresh return. A failed token reply goes back as it is.
function saved(r) {
  if (!r.ok || r.body?.error !== undefined || !r.body?.access_token) {
    return r;
  }
  const config = { 'oauth.user.token': r.body.access_token };
  if (r.body.refresh_token) {
    config['oauth.user.refresh_token'] = r.body.refresh_token;
  }
  const body = { config, requestBase: { headers: { Authorization: 'Bearer ' + r.body.access_token } } };
  if (r.body.expires_in !== undefined) {
    body.expiresIn = Number(r.body.expires_in);
  }
  return { status: 200, headers: { 'content-type': 'application/json' }, body };
}
```

OAuth rules:

1. **Declare the token host** when it is not the `base.url` origin, or the token call is blocked (403 `origin_not_in_allowlist`). [scripts.md](scripts.md), rule 8.
2. **`clientAuth` has no default.** Take it from the vendor's docs: `client_secret_post` (id and secret in the form) or `client_secret_basic` (Basic header).
3. **Vendor extras go in `params`**: `params: { audience: '<AUDIENCE>', prompt: 'consent' }` on `authorizeUrl` or `getToken`. A redirect extra is read from `context.providerData.<NAME>`.
4. **`state` comes from `context.providerData.state`.** Never make one.
5. **No secret in `authorizeUrl`.** The login URL goes to the user's browser.
6. **Save the refresh token only when the reply carries one**, so a vendor that rotates it is handled and one that does not keeps the old one.
7. **Return `expiresIn`** when the vendor sends `expires_in`. The platform tracks expiry; do not store it.
8. **`await` each `getToken` call**, one at a time.
9. **Read only the keys `auth get` lists.** The callback URL is filled by the platform; the token and refresh token by this script.

## Client credentials

`auth set --auth-type oauth2ClientCredentials --token-url <TOKEN_URL>` writes `oauth.api.key` (client ID), `oauth.api.secret` (client secret), `oauth.token.url`, `oauth.scope` and the skeleton. Pass `--scope` when the vendor needs one; an empty scope is not sent. There is no login, so there is no `authorize` stage. A CLI that answers `auth type oauth2ClientCredentials is not supported for community connectors.` is too old: tell the user to update it.

| Stage | What it does |
|---|---|
| `connect` | gets the first token |
| `refresh` | gets a new token when the old one is due |
| `test` | checks the connection by getting a token. The platform does not call it for this type yet |

All three make the same token call. `refresh` returns `connect()`; `test` returns a failed `connect()` as it is, else an empty success, so no token leaves it.

```javascript
const cfg = intsvc.connectionConfig;

async function execute(context) {
  switch (context.stage) {
    case 'connect':
      return connect();
    case 'refresh':
      return refresh();
    case 'test':
      return test();
    default:
      return intsvc.auth.unsupported();
  }
}

async function connect() {
  const r = await intsvc.auth.oauth2.getToken({
    url: cfg.get('oauth.token.url'),
    clientId: cfg.get('oauth.api.key'),
    clientSecret: cfg.get('oauth.api.secret'),
    clientAuth: '<CLIENT_AUTH>',   // client_secret_post or client_secret_basic, from the vendor's docs
    grantType: 'client_credentials',
    scope: cfg.get('oauth.scope'),
  });
  if (!r.ok || r.body?.error !== undefined || !r.body?.access_token) {
    return r;
  }
  const body = { requestBase: { headers: { Authorization: 'Bearer ' + r.body.access_token } } };
  if (r.body.expires_in !== undefined) {
    body.expiresIn = Number(r.body.expires_in);
  }
  return { status: 200, headers: { 'content-type': 'application/json' }, body };
}

async function refresh() {
  return connect();
}

async function test() {
  const r = await connect();
  if (r.status !== 200) {
    return r;
  }
  return { status: 200, headers: { 'content-type': 'application/json' }, body: {} };
}
```

Client credentials rules:

1. **As for OAuth**: declare the token host, take `clientAuth` from the docs, put vendor extras in `params`, `await` each call.
2. **Pass `expires_in` through as `expiresIn`.** No `expires_in` means the token never expires, and the platform never renews it (`0` counts the same). A vendor that documents a lifetime but does not return it: return that lifetime yourself, e.g. `expiresIn: 3600`.

## Rules

1. **Check every config key the vendor requires**, one 400 each, before the `switch`: `{ error: 'missing_<name>' }`. For `basic`: `username` and `password`.
2. **A failed check is returned as it is** (return `checked` when `!checked.ok`), so the vendor's own status and message reach the user.
3. **A vendor that fails inside a 2xx**: test its own signal after `check()` and return a 400 answer, not the success body.
4. **`connectionIdentity` is optional.** When you return one, use the account the vendor returns (`checked.body.email`) if the check gives one, else a fixed label.
5. **A config value the vendor supplies is returned from `connect` only**: `config: { '<CONFIG_KEY>': checked.body.<FIELD> }`. Declare the key in `element.json` first (`state patch element.json/configuration/<CONFIG_KEY>`); an undeclared key is dropped. Never return an `auth.*` key.
6. **A secret from `cfg.get` is a reference, not the value.** Send it or prefix it; do not read, split or encode it. For Basic use `intsvc.auth.basic`, never a hand-built base64.
7. **`connect` and `refresh` return `requestBase`.** `test` answers with the check's result or an empty success; only its status is read.
8. **Every other stage returns `intsvc.auth.unsupported()`.**
9. **No hard-coded credential, and no credential in `connectionIdentity`, `config` or an error body.**
10. **A script that returns `expiresIn` implements `refresh`**, whatever the auth type. When the stored `expiresIn` is due, the platform calls `refresh`, never `connect`; `refresh` can reuse `connect`'s code.

The rest of the script contract (`intsvc.http`, limits, what is not available) is in [scripts.md](scripts.md).

## Anti-patterns

1. Leaving `requestBase`, `connect` or `test` empty: the connection cannot be created.
2. `requestBase: requestBase().headers`, or returning the header map itself.
3. Repeating the vendor call in `connect` and `test` instead of one shared function.
4. Checking a config key the vendor does not require, or skipping one it does.
