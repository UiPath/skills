async function execute(context) {
  const { id } = context.request?.query ?? {};
  const res = await intsvc.http({ method: 'GET', url: '/contacts/' + encodeURIComponent(id) });
  if (res.ok) return res;
  const headers = { 'content-type': 'application/json' };
  if (res.headers?.['retry-after'] !== undefined) headers['retry-after'] = res.headers['retry-after'];
  return { ok: false, status: res.status, headers, body: { message: res.body?.message ?? 'Acme answered ' + res.status + '.', providerMessage: JSON.stringify(res.body) } };
}
