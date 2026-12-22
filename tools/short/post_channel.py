"""The channel post of «today's weather»: ONE album — the Uzbek film first, the Russian second — and the comment in both languages under it.

Runs in short.yml right after both films are built (so it never posts half). Once per period: the key «date_day|night» is kept in short.json
(posted=true) on the "short" branch; a second build of the same period does not post again.

    TELEGRAM_BOT_TOKEN=… python post_channel.py OUT [PREVIOUS_short.json]
"""
import html, json, os, pathlib, sys

import requests

CHAN = -1005868797289   # @osmon_obhavo
FOOT = '📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot'


def caption(C):
    q = lambda c: f"<b>{html.escape(c['head'])}</b>\n<blockquote>{html.escape(c['text'])}</blockquote>"
    return f"{q(C['uz'])}\n\n{q(C['ru'])}\n\n{FOOT}"


def main():
    out = pathlib.Path(sys.argv[1]); M = json.load(open(out / 'short.json'))
    prev = json.load(open(sys.argv[2])) if len(sys.argv) > 2 and os.path.exists(sys.argv[2]) else {}
    if not M.get('ok') or M.get('sample'): sys.exit('not both films: no post')
    if prev.get('key') == M['key'] and prev.get('posted'):
        print('already posted', M['key']); M['posted'] = True; M['posted_at'] = prev.get('posted_at'); json.dump(M, open(out / 'short.json', 'w'), ensure_ascii=False); return
    tok = os.environ.get('TELEGRAM_BOT_TOKEN')
    if not tok: print('no TELEGRAM_BOT_TOKEN: the bot posts it on its own schedule'); return
    cap = caption(M['comment'])
    if len(cap) > 1024: cap = cap[:1000] + '…'
    media = [dict(type='video', media='attach://uz', supports_streaming=True, width=1080, height=1920, caption=cap, parse_mode='HTML'),
             dict(type='video', media='attach://ru', supports_streaming=True, width=1080, height=1920)]
    with open(out / M['files']['uz'], 'rb') as fu, open(out / M['files']['ru'], 'rb') as fr:
        r = requests.post(f'https://api.telegram.org/bot{tok}/sendMediaGroup', data=dict(chat_id=CHAN, media=json.dumps(media)), files=dict(uz=fu, ru=fr), timeout=300).json()
    if not r.get('ok'): sys.exit(f"channel: {r.get('description')}")
    import datetime as dt
    M['posted'] = True; M['posted_at'] = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'); M['message_ids'] = [m['message_id'] for m in r['result']]
    json.dump(M, open(out / 'short.json', 'w'), ensure_ascii=False); print('posted', M['key'], M['message_ids'])


if __name__ == '__main__':
    main()
