"""One-off (27.12.2026, the owner): find the channel's posts that name SYNOP / the agency as the source and fix their text.
  python3 scan_fix.py dry|apply   (apply needs TGT, the bot token)"""
import html, json, os, re, subprocess, sys, time
import requests
from bs4 import BeautifulSoup
CH = 'osmon_obhavo'; CHAT = '-1005868797289'
QUERIES = ['SYNOP', 'O‘zgidromet', 'Uzgidromet', 'Узгидромет', 'Uzhydromet', 'gidromet']
REPL = [  # source phrases → neutral ones; «not an official forecast of …» notes are kept (they protect the owner)
    ('meteorologik stansiyalar (SYNOP)', 'meteostansiyalar (xalqaro ochiq ma’lumotlar)'),
    ('O‘zgidromet stansiyalari (WMO SYNOP)', 'meteostansiyalar (xalqaro ochiq ma’lumotlar)'),
    ('O‘zgidromet stansiyalari (SYNOP)', 'meteostansiyalar (xalqaro ochiq ma’lumotlar)'),
    ('O‘zgidromet meteostansiyalari (SYNOP)', 'meteostansiyalar (xalqaro ochiq ma’lumotlar)'),
    ('O‘zgidromet meteostansiyalarida', 'meteostansiyalarda'),
    ('O‘zgidromet stansiyalari', 'meteostansiyalar'),
    ('O‘zgidromet meteostansiyalari', 'meteostansiyalar'),
    ('станции Узгидромета (WMO SYNOP)', 'метеостанции (международные открытые данные)'),
    ('станции Узгидромета (SYNOP)', 'метеостанции (международные открытые данные)'),
    ('станций Узгидромета', 'метеостанций'), ('станциях Узгидромета', 'метеостанциях'), ('Станции Узгидромета', 'Метеостанции'), ('станции Узгидромета', 'метеостанции'),
    ('метеостанциях Узгидромета', 'метеостанциях'),
    ('(WMO SYNOP)', '(xalqaro ochiq ma’lumotlar)'), (' (SYNOP)', ' (xalqaro ochiq ma’lumotlar)'), ('SYNOP', 'meteostansiyalar'),
]
KEEP = re.compile(r'rasmiy prognozi hisoblanmaydi|официальным прогнозом|official forecast')

def to_tg(el):
    for e in el.select('i.emoji'): e.replace_with(e.get_text())
    for e in el.select('mark'): e.replace_with(e.get_text())
    for e in el.select('span'): e.decompose()
    for a in el.select('a'): a.attrs = {'href': a.get('href')}
    for d in el.select('div'): d.unwrap()
    for br in el.select('br'): br.replace_with('\n')
    s = el.decode_contents()
    s = re.sub(r'<(/?)(?:strong)>', r'<\1b>', s); s = re.sub(r'<(/?)(?:em)>', r'<\1i>', s)
    return s

posts = {}
for q in QUERIES:
    url = f'https://t.me/s/{CH}?q={requests.utils.quote(q)}'
    for _ in range(20):
        r = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=30); soup = BeautifulSoup(r.text, 'html.parser')
        msgs = soup.select('.tgme_widget_message')
        for m in msgs:
            pid = m.get('data-post', '').split('/')[-1]; t = m.select_one('.tgme_widget_message_text')
            if not pid or not t or pid in posts: continue
            posts[pid] = dict(media=bool(m.select_one('.tgme_widget_message_photo_wrap, .tgme_widget_message_video_player, video, .tgme_widget_message_document')), html=to_tg(t))
        more = soup.select_one('a.tme_messages_more[data-before]')
        if not more or not msgs: break
        url = f'https://t.me/s/{CH}?q={requests.utils.quote(q)}&before={more["data-before"]}'; time.sleep(1)
todo = {}
for pid, p in sorted(posts.items(), key=lambda x: int(x[0])):
    h = p['html']; new = h
    lines = new.split('\n')
    for i, l in enumerate(lines):
        if KEEP.search(l) and 'SYNOP' not in l: continue
        for a, b in REPL: l = l.replace(a, b)
        lines[i] = l
    new = '\n'.join(lines)
    if new != h: todo[pid] = dict(media=p['media'], html=new, old=h)
print('posts found', len(posts), '· to fix', len(todo))
for pid, p in todo.items():
    ol = [l for l in p['old'].split('\n') if l not in p['html'].split('\n')]; nl = [l for l in p['html'].split('\n') if l not in p['old'].split('\n')]
    print(f'--- {pid} ({"caption" if p["media"] else "text"})'); [print('  -', html.unescape(re.sub('<[^>]+>', '', x))[:200]) for x in ol]; [print('  +', html.unescape(re.sub('<[^>]+>', '', x))[:200]) for x in nl]
if sys.argv[1] == 'apply':
    for pid, p in todo.items():
        m = 'editMessageCaption' if p['media'] else 'editMessageText'
        args = ['--form-string', f'chat_id={CHAT}', '--form-string', f'message_id={pid}', '--form-string', ('caption=' if p['media'] else 'text=') + p['html'], '--form-string', 'parse_mode=HTML']
        if not p['media']: args += ['--form-string', 'disable_web_page_preview=true']
        r = subprocess.run(['curl', '-s', '--max-time', '60', *args, f"https://api.telegram.org/bot{os.environ['TGT']}/{m}"], capture_output=True, text=True)
        j = json.loads(r.stdout or '{}')
        if not j.get('ok') and 'no text in the message' in j.get('description', ''):   # a media post the page did not show as one
            args[6] = 'caption=' + p['html']; args = args[:8]
            r = subprocess.run(['curl', '-s', '--max-time', '60', *args, f"https://api.telegram.org/bot{os.environ['TGT']}/editMessageCaption"], capture_output=True, text=True); j = json.loads(r.stdout or '{}')
        print('EDIT', pid, j.get('ok'), j.get('description', '')); time.sleep(1.2)
