// The vendor's answer is relayed as it is, a failure included, so a 429 keeps its retry-after.
async function execute(context) {
  const query = { ...(context.request?.query ?? {}) };
  return intsvc.http({ method: 'GET', url: '/contacts', query });
}
