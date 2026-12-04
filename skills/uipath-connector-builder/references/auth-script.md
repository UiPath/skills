# Auth Script (community route)

`app/element/v4/scripts/auth.js` checks the connection's credentials and says how every vendor call authenticates.

On a community-route connector, `auth set` (or `init --auth`) with `basic` or `apiKey` creates the file as an empty skeleton (`Data.AuthScriptCreated: true`). Fill it in right after, from the vendor's API docs. An existing file is never overwritten.

For these two auth types `--validation-vendor-path` and `auth system create` are refused: the script does that work. So are `--api-key-param-name`, `--api-key-location` and `--api-key-prefix`: the script sets the header or query the credential goes in.

`validate` warns while `requestBase`, `connect` or `test` is still empty.

## Write it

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
  if (!checked.ok) return checked;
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

## Rules

1. **Check every config key the vendor requires**, one 400 each, before the `switch`: `{ error: 'missing_<name>' }`. For `basic`: `username` and `password`.
2. **A failed check is returned as it is** (`if (!checked.ok) return checked;`), so the vendor's own status and message reach the user.
3. **A vendor that fails inside a 2xx**: test its own signal after `check()` and return a 400 answer, not the success body.
4. **`connectionIdentity`** is the account the vendor returns (`checked.body.email`) when the check gives one, else a fixed label.
5. **A config value the vendor supplies is returned from `connect` only**: `config: { '<CONFIG_KEY>': checked.body.<FIELD> }`. Declare the key in `element.json` first (`state patch element.json/configuration/<CONFIG_KEY>`); an undeclared key is dropped. Never return an `auth.*` key.
6. **A secret from `cfg.get` is a reference, not the value.** Send it or prefix it; do not read, split or encode it. For Basic use `intsvc.auth.basic`, never a hand-built base64.
7. **Only `connect` returns `requestBase`.** `test` answers with the check's result or an empty success; only its status is read.
8. **Every other stage returns `intsvc.auth.unsupported()`.**
9. **No hard-coded credential, and no credential in `connectionIdentity`, `config` or an error body.**

The rest of the script contract (`intsvc.http`, limits, what is not available) is in [scripts.md](scripts.md).

## Anti-patterns

1. Leaving `requestBase`, `connect` or `test` empty: the connection cannot be created.
2. `requestBase: requestBase().headers`, or returning the header map itself.
3. Repeating the vendor call in `connect` and `test` instead of one shared function.
4. Checking a config key the vendor does not require, or skipping one it does.
