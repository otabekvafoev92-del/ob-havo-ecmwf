// osmon-obhavo.pages.dev (the owner, 27.12.2026): /live.html is the hourly map fed by every ECMWF run (telegram/live.html → data from the
// branch live-data, refreshed by radar.yml); every other page is passed through to the old GitHub Pages site as before.
const ORIGIN = 'https://otabekvafoev92-del.github.io/ob-havo-ecmwf';
export default {
  async fetch(req, env) {
    const u = new URL(req.url); const p = u.pathname;
    if (p === '/' || p === '') return Response.redirect(u.origin + '/live.html' + u.search, 302);
    if (p === '/live.html' || p === '/live') {
      const r = await env.ASSETS.fetch(new Request(new URL('/live.html', req.url)));
      const h = new Headers(r.headers); h.set('cache-control', 'public, max-age=300'); return new Response(r.body, { status: r.status, headers: h });
    }
    const r = await fetch(ORIGIN + p + u.search, { headers: { 'user-agent': req.headers.get('user-agent') || 'osmon' }, cf: { cacheTtl: 120, cacheEverything: true } });
    const h = new Headers(r.headers); h.delete('x-github-request-id'); h.set('access-control-allow-origin', '*');
    return new Response(r.body, { status: r.status, headers: h });
  },
};
