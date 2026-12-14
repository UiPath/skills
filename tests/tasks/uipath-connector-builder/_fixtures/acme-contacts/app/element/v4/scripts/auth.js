const cfg = intsvc.connectionConfig;
const json = { 'content-type': 'application/json' };

function requestBase() {
  return { headers: { 'X-Api-Key': cfg.get('api.key') } };
}

async function execute(context) {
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
  if (!cfg.get('api.key')) {
    return { ok: false, status: 400, headers: json, body: { message: 'Enter your Acme API key.' } };
  }
  return { ok: true, status: 200, headers: json, body: { connectionIdentity: 'Acme Contacts', config: {}, requestBase: requestBase() } };
}

async function test() {
  const res = await intsvc.http({ method: 'GET', url: '/contacts', query: { limit: '1' } });
  if (res.ok) return { ok: true, status: 200, headers: json, body: {} };
  return { ok: false, status: res.status, headers: json, body: { message: 'Acme refused the API key.', providerMessage: JSON.stringify(res.body) } };
}
