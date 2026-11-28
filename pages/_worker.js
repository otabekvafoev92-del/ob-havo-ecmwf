// osmon-obhavo.pages.dev: the same site as otabekvafoev92-del.github.io/ob-havo-ecmwf, under the channel's own short address.
// Every request is passed through to GitHub Pages (always the fresh build); the root opens the live map.
const ORIGIN = 'https://otabekvafoev92-del.github.io/ob-havo-ecmwf';
export default {
  async fetch(req) {
    const u = new URL(req.url);
    let p = u.pathname;
    if (p === '/' || p === '') return Response.redirect(u.origin + '/live.html' + u.search, 302);
    const r = await fetch(ORIGIN + p + u.search, { headers: { 'user-agent': req.headers.get('user-agent') || 'osmon' }, cf: { cacheTtl: 120, cacheEverything: true } });
    const h = new Headers(r.headers); h.delete('x-github-request-id'); h.set('access-control-allow-origin', '*');
    return new Response(r.body, { status: r.status, headers: h });
  },
};
