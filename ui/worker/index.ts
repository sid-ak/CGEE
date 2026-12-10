// The Worker in front of the UI's static assets. Cloudflare runs it only for /api/* paths (see
// run_worker_first in wrangler.jsonc); it serves stored data from the DATA key-value namespace and
// hands any other request to the assets.

const DATA_PREFIX = '/api/data/'

/** Builds a JSON error response with the given status. */
function jsonError(status: number, message: string, headers?: HeadersInit): Response {
  return Response.json({ error: message }, { status, headers })
}

/** Answers GET /api/data/<key> with the JSON value stored under <key>, or a 404 if there is none. */
async function serveData(request: Request, env: Env, key: string): Promise<Response> {
  if (request.method !== 'GET') {
    return jsonError(405, `${request.method} is not allowed`, { Allow: 'GET' })
  }
  if (key === '') {
    return jsonError(404, 'no key given')
  }
  const value = await env.DATA.get(key, 'json')
  if (value === null) {
    return jsonError(404, `no data for ${key}`)
  }
  return Response.json(value)
}

export default {
  /** Routes /api/data/* to the data store and everything else to the static assets. */
  async fetch(request, env): Promise<Response> {
    const url = new URL(request.url)
    if (url.pathname.startsWith(DATA_PREFIX)) {
      let key: string
      try {
        key = decodeURIComponent(url.pathname.slice(DATA_PREFIX.length))
      } catch {
        return jsonError(400, 'the key is not validly percent-encoded')
      }
      return serveData(request, env, key)
    }
    return env.ASSETS.fetch(request)
  },
} satisfies ExportedHandler<Env>
