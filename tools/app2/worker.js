// OSMON WEATHER Mini App 2.0 — the server (test version, branch app2). Serves the app's files and /api/obs:
// the latest METAR/SPECI of the airports (aviationweather.gov) and SYNOP of Uzhydromet's stations (OGIMET, block 38),
// gathered on the server, decoded, with a freshness status per station. Cached 5 minutes; if a source fails, the last good
// answer is given with its real times (status «stale»), never as the weather now. Nothing is filled in: a missing group → null.
const UA = { 'user-agent': 'OsmonObHavo/1.0 (https://t.me/osmon_obhavo)' };
const FRESH_METAR = 75, FRESH_SYNOP = 210;   // minutes: an observation older than this is «stale», not «now»

const num = (s) => (s == null || s === '' || /\//.test(s) ? null : Number(s));
const r1 = (x) => (x == null || !isFinite(x) ? null : Math.round(x * 10) / 10);

// ---------- METAR ----------
const WXRE = /^(?:[-+]|VC)?(?:MI|BC|PR|DR|BL|SH|TS|FZ)?(?:DZ|RA|SN|SG|PL|GR|GS|BR|FG|FU|HZ|DU|SA|UP)+$|^(?:[-+])?TS$/;
export function parseMetar(raw, now = new Date()) {
  const g = raw.trim().replace(/=$/, '').split(/\s+/); let i = 0;
  let type = 'METAR'; if (g[0] === 'METAR' || g[0] === 'SPECI') { type = g[0]; i = 1; }
  const icao = g[i]; const tm = /^(\d\d)(\d\d)(\d\d)Z$/.exec(g[i + 1] || ''); if (!tm) return null;
  const t = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), +tm[1], +tm[2], +tm[3]));
  if (t - now > 6 * 3600e3) t.setUTCMonth(t.getUTCMonth() - 1);   // a report of the previous month's last day
  let body = g.slice(i + 2); const rk = body.indexOf('RMK'); if (rk >= 0) body = body.slice(0, rk);
  const tr = body.findIndex((x) => ['TEMPO', 'BECMG', 'NOSIG'].includes(x)); if (tr >= 0) body = body.slice(0, tr);   // the observation, not the trend
  const o = { id: icao, src: type, time: t.toISOString(), raw: raw.trim(), auto: body.includes('AUTO') };
  for (const x of body) {
    let m;
    if ((m = /^(\d{3}|VRB)(\d{2,3})(?:G(\d{2,3}))?(KT|MPS)$/.exec(x))) {
      const k = m[4] === 'KT' ? 0.514444 : 1; o.wd = m[1] === 'VRB' ? null : +m[1]; o.vrb = m[1] === 'VRB'; o.ws = r1(+m[2] * k); o.g = m[3] ? r1(+m[3] * k) : null;
    } else if (x === 'CAVOK') { o.vis = 10000; o.cavok = true; }
    else if (/^\d{4}$/.test(x) && o.vis == null) o.vis = +x;
    else if ((m = /^(M?\d\d)\/(M?\d\d)?$/.exec(x))) { const v = (s) => (s ? (s[0] === 'M' ? -1 : 1) * +s.replace('M', '') : null); o.t = v(m[1]); o.td = v(m[2]); }
    else if ((m = /^Q(\d{4})$/.exec(x))) o.qnh = +m[1];
    else if ((m = /^A(\d{4})$/.exec(x))) o.qnh = r1(+m[1] / 100 * 33.8639);
    else if ((m = /^(FEW|SCT|BKN|OVC)(\d{3}|\/\/\/)(CB|TCU)?$/.exec(x))) (o.cl = o.cl || []).push({ c: m[1], h: m[2] === '///' ? null : +m[2] * 30, cb: m[3] || null });
    else if ((m = /^VV(\d{3}|\/\/\/)$/.exec(x))) (o.cl = o.cl || []).push({ c: 'VV', h: m[1] === '///' ? null : +m[1] * 30 });
    else if (['NSC', 'SKC', 'CLR', 'NCD'].includes(x)) o.cl = [];
    else if (WXRE.test(x) && !x.startsWith('RE')) (o.wx = o.wx || []).push(x);
  }
  if (o.cavok) o.cl = [];
  const n8 = { FEW: 2, SCT: 4, BKN: 6, OVC: 8, VV: 8 };
  o.n8 = o.cl ? (o.cl.length ? Math.max(...o.cl.map((c) => n8[c.c])) : 0) : null;
  if (o.t != null && o.td != null) o.rh = rh(o.t, o.td);
  o.ph = metarPh(o.wx || [], o.vis, o.t);
  return o;
}
function metarPh(wx, vis, t) {   // the phenomena the OSMON LIVE monitor confirms (the same rules)
  const out = [];
  for (const w of wx) {
    if (w.startsWith('VC')) continue; const b = w.replace(/^[-+]/, '');
    if (b.includes('TS')) out.push('ts');
    if (b.includes('SN') && (b.includes('RA') || b.includes('DZ'))) out.push('mix');
    else if ((b.includes('SN') || b.includes('SG')) && !/^(DR|BL)/.test(b) && !(t != null && t >= 4)) out.push(w[0] === '+' ? 'snow3' : w[0] === '-' ? 'snow1' : 'snow2');
    else if (/RA|DZ/.test(b)) out.push(b.startsWith('FZ') ? 'fzra' : w[0] === '+' ? 'rain3' : 'rain');
    if (b.includes('FG') && !/^(MI|BC|PR)/.test(b) && vis != null && vis < 1000) out.push(b.startsWith('FZ') && t != null && t <= 0 ? 'fzfg' : 'fog');
    if (b === 'BR') out.push('mist');
    if (/DU|SA/.test(b)) out.push('dust');
  }
  return [...new Set(out)];
}

// ---------- SYNOP (FM 12, section 1 and 333) ----------
const VV = (vv) => (vv == null ? null : vv <= 50 ? vv * 100 : vv >= 56 && vv <= 80 ? (vv - 50) * 1000 : vv >= 81 && vv <= 88 ? (vv - 74) * 5000 : ({ 90: 25, 91: 50, 92: 200, 93: 500, 94: 1000, 95: 2000, 96: 4000, 97: 10000, 98: 20000, 99: 50000 })[vv] ?? null);
const TR = { 1: 6, 2: 12, 3: 18, 4: 24, 5: 1, 6: 2, 7: 3, 8: 9, 9: 15 };
export function parseSynop(line) {
  const p = line.split(','); if (p.length < 7) return null;
  const id = p[0]; const t = new Date(Date.UTC(+p[1], +p[2] - 1, +p[3], +p[4], +p[5]));
  const text = p.slice(6).join(',').replace(/=\s*$/, ''); const g = text.split(/\s+/);
  const a = g.indexOf('AAXX'); const ai = a >= 0 ? g[a + 1] : null; const iw = ai && ai.length === 5 ? +ai[4] : 1;
  const i = g.indexOf(id, a >= 0 ? a : 0); if (i < 0 || g[i + 1] === 'NIL') return null;
  const o = { id, src: 'SYNOP', time: t.toISOString(), raw: text };
  const ir = g[i + 1] || '', nd = g[i + 2] || '';
  if (/^\d{4}[\d/]$/.test(ir) || /^[\d/]{5}$/.test(ir)) o.vis = VV(num(ir.slice(3, 5)));
  const iR = num(ir[0]);   // 0/1: the precipitation group is in section 1; 3: no precipitation; 4: not measured
  if (iR === 3) { o.rr = 0; o.rrh = null; }
  if (/^[\d/]{5}$/.test(nd)) {
    o.n8 = num(nd[0]); if (o.n8 === 9) { o.n8 = 8; o.obsc = true; }
    const dd = num(nd.slice(1, 3)), ff = num(nd.slice(3, 5)); const k = iw >= 3 ? 0.514444 : 1;
    o.wd = dd == null ? null : dd === 0 ? null : dd === 99 ? null : dd * 10; o.vrb = dd === 99; o.ws = ff == null ? null : r1(ff * k); o.k = k;
  }
  const end = g.indexOf('333') >= 0 ? g.indexOf('333') : g.length; const s1 = g.slice(i + 3, end);
  const sg = (s) => (s[1] === '1' ? -1 : 1) * num(s.slice(2)) / 10;
  for (const x of s1) {
    if (!/^\d[\d/]{4}$/.test(x)) continue;
    const c = x[0];
    if (c === '0' && x.startsWith('00') && o.ws != null && o.ws >= 99 * (o.k || 1) - 0.1) o.ws = r1(num(x.slice(2)) * (o.k || 1));
    else if (c === '1' && /^1[01]\d{3}$/.test(x) && o.t == null) o.t = sg(x);
    else if (c === '2' && /^2[01]\d{3}$/.test(x) && o.td == null) o.td = sg(x);
    else if (c === '2' && /^29\d{3}$/.test(x)) o.rh = num(x.slice(2));
    else if (c === '3' && /^3\d{4}$/.test(x)) { const v = num(x.slice(1)) / 10; o.pst = v < 100 ? v + 1000 : v; }
    else if (c === '4' && /^4\d{4}$/.test(x)) { const v = num(x.slice(1)) / 10; o.msl = v < 100 ? r1(v + 1000) : r1(v); }
    else if (c === '6' && /^6[\d/]{4}$/.test(x) && (iR === 0 || iR === 1)) { const r = num(x.slice(1, 4)); if (r != null) { o.rr = r >= 990 ? (r === 990 ? 0.05 : (r - 990) / 10) : r; o.rrh = TR[num(x[4])] ?? null; } }
    else if (c === '7' && /^7\d\d[\d/]{2}$/.test(x)) o.ww = num(x.slice(1, 3));
    else if (c === '8' && /^8[\d/]{4}$/.test(x)) o.cl8 = x.slice(1);
  }
  if (end < g.length) {
    for (let j = end + 1; j < g.length; j++) {
      const x = g[j]; if (x === '555') break;
      if (/^1[01]\d{3}$/.test(x)) o.tx = sg(x);
      else if (/^2[01]\d{3}$/.test(x)) o.tn = sg(x);
      else if (/^4[\d/]\d{3}$/.test(x)) { const s = num(x.slice(2)); o.snow = s == null ? null : s >= 997 ? (s === 997 ? 0 : s === 998 ? 'patchy' : null) : s; }
      else if (/^91[01]\d\d$/.test(x)) o.g = r1(num(x.slice(3)) * (o.k || 1));
      else if (/^6[\d/]{4}$/.test(x) && o.rr == null) { const r = num(x.slice(1, 4)); if (r != null) { o.rr = r >= 990 ? (r === 990 ? 0.05 : (r - 990) / 10) : r; o.rrh = TR[num(x[4])] ?? null; } }
    }
  }
  if (o.rh == null && o.t != null && o.td != null) o.rh = rh(o.t, o.td);
  o.ph = synopPh(o.ww, o.vis, o.t);
  delete o.k;
  return o;
}
function synopPh(ww, vis, t) {
  if (ww == null) return [];
  const w = ww, out = [];
  if (w >= 41 && w <= 49 && vis != null && vis < 1000) out.push((w === 48 || w === 49) && t != null && t <= 0 ? 'fzfg' : 'fog');
  if (w === 10) out.push('mist');
  if ([70, 71, 85].includes(w) && !(t != null && t >= 4)) out.push('snow1');
  else if ([72, 73].includes(w) && !(t != null && t >= 4)) out.push('snow2');
  else if ([74, 75, 86].includes(w) && !(t != null && t >= 4)) out.push('snow3');
  else if ([68, 69, 83, 84].includes(w)) out.push('mix');
  else if ((w >= 50 && w <= 67) || (w >= 80 && w <= 82)) out.push([56, 57, 66, 67].includes(w) ? 'fzra' : [65, 82].includes(w) ? 'rain3' : 'rain');
  if ((w >= 95 && w <= 99) || w === 17 || w === 29) out.push('ts');
  if ((w >= 30 && w <= 35) || w === 6 || w === 7) out.push('dust');
  return out;
}
function rh(t, td) { const a = 17.625, b = 243.04; return Math.round(Math.max(0, Math.min(100, 100 * Math.exp(a * td / (b + td) - a * t / (b + t))))); }

// ---------- gathering ----------
async function stations(env, req) {
  const r = env.ASSETS ? await env.ASSETS.fetch(new Request(new URL('/data/meta.json', req.url))) : await fetch(env.RAW + 'data/meta.json');
  if (!r.ok) throw new Error('meta ' + r.status);
  return (await r.json()).stations;
}
async function getText(url, tries = 2) {
  let last;
  for (let k = 0; k < tries; k++) {
    try { const r = await fetch(url, { headers: UA, cf: { cacheTtl: 0 } }); if (r.ok) return await r.text(); last = new Error(url.split('?')[0] + ' ' + r.status); }
    catch (e) { last = e; }
    await new Promise((s) => setTimeout(s, 800 * (k + 1)));
  }
  throw last;
}
export async function gather(env, req, now = new Date()) {
  const S = await stations(env, req); const icao = S.filter((s) => s.kind === 'metar').map((s) => s.id), wmo = new Set(S.filter((s) => s.kind === 'synop').map((s) => s.id));
  const B = new Date(now - 12 * 3600e3), f = (d) => d.toISOString().slice(0, 16).replace(/[-T:]/g, '');
  const [mt, sy] = await Promise.allSettled([
    getText(`https://aviationweather.gov/api/data/metar?ids=${icao.join(',')}&hours=12&format=raw`),
    getText(`https://www.ogimet.com/cgi-bin/getsynop?block=38&begin=${f(B)}&end=${f(now)}`),
  ]);
  const hist = {};
  if (mt.status === 'fulfilled') for (const l of mt.value.split('\n')) { if (!l.trim()) continue; const o = parseMetar(l, now); if (o && icao.includes(o.id)) (hist[o.id] = hist[o.id] || []).push(o); }
  if (sy.status === 'fulfilled') for (const l of sy.value.split('\n')) { const id = l.split(',')[0]; if (!wmo.has(id)) continue; const o = parseSynop(l); if (o) (hist[o.id] = hist[o.id] || []).push(o); }
  const out = [];
  for (const s of S) {
    const h = (hist[s.id] || []).filter((o) => new Date(o.time) <= new Date(+now + 5 * 60e3)).sort((a, b) => b.time.localeCompare(a.time));
    const seen = new Set(); const hh = h.filter((o) => (seen.has(o.time + o.src) ? false : seen.add(o.time + o.src)));
    const last = hh[0] || null; const age = last ? Math.round((now - new Date(last.time)) / 60e3) : null;
    const lim = s.kind === 'metar' ? FRESH_METAR : FRESH_SYNOP;
    const ph = last && age <= lim ? (s.mountain ? last.ph.filter((x) => x !== 'fog' && x !== 'fzfg' && x !== 'mist') : last.ph) : [];
    out.push({ ...s, status: !last ? 'none' : age <= lim ? 'fresh' : 'stale', age, last, ph, hist: hh.slice(0, 12).map((o) => ({ time: o.time, src: o.src, t: o.t, td: o.td, rh: o.rh, ws: o.ws, g: o.g, wd: o.wd, vis: o.vis, p: o.qnh ?? o.msl ?? null, ph: o.ph, ww: o.ww ?? null, wx: o.wx || null, raw: o.raw })) });
  }
  return { made: now.toISOString(), sources: { metar: mt.status === 'fulfilled' ? 'ok' : String(mt.reason).slice(0, 120), synop: sy.status === 'fulfilled' ? 'ok' : String(sy.reason).slice(0, 120) }, fresh: { metar: FRESH_METAR, synop: FRESH_SYNOP }, stations: out };
}

const J = (o, extra = {}) => new Response(JSON.stringify(o), { headers: { 'content-type': 'application/json; charset=utf-8', 'access-control-allow-origin': '*', 'cache-control': 'public, max-age=60', ...extra } });
async function obs(env, req, ctx) {
  const c = caches.default, slot = Math.floor(Date.now() / 300e3);
  const key = new Request(new URL(`/__obs/${slot}`, req.url)), lastKey = new Request(new URL('/__obs/last', req.url));
  const hit = await c.match(key); if (hit) return hit;
  try {
    const d = await gather(env, req);
    const okAny = d.sources.metar === 'ok' || d.sources.synop === 'ok';
    if (!okAny) throw new Error('both sources failed: ' + JSON.stringify(d.sources));
    const res = J({ status: 'ok', ...d });
    ctx.waitUntil(c.put(key, res.clone()));
    ctx.waitUntil(c.put(lastKey, new Response(JSON.stringify(d), { headers: { 'cache-control': 'public, max-age=86400' } })));
    return res;
  } catch (e) {
    const last = await c.match(lastKey);
    if (last) { const d = await last.json(); return J({ status: 'stale_source', error: String(e).slice(0, 200), ...d }); }
    return J({ status: 'unavailable', error: String(e).slice(0, 200), stations: [] }, { 'cache-control': 'no-store' });
  }
}

export default {
  async fetch(req, env, ctx) {
    const u = new URL(req.url);
    if (u.pathname === '/api/obs') return obs(env, req, ctx);
    if (u.pathname === '/api/health') return J({ ok: true, now: new Date().toISOString() });
    if (env.ASSETS) {
      const r = await env.ASSETS.fetch(req);
      if (r.status === 404 && !u.pathname.includes('.')) return env.ASSETS.fetch(new Request(new URL('/index.html', req.url)));
      return r;
    }
    return new Response('no assets', { status: 500 });
  },
};
