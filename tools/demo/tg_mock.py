"""Telegram-like screenshots of the bot's screens, for approval before anything changes in the bot.
  python tg_mock.py screens.json out_dir → one PNG per screen (Chrome headless). A screen: {name, title, msgs: [{photo?, text (HTML), buttons: [[label, …], …]}]}"""
import html, json, pathlib, subprocess, sys, tempfile

CSS = """body{margin:0;background:#c8d7e4;font-family:Inter,'Segoe UI',sans-serif;width:560px}
.top{background:#517da2;color:#fff;padding:14px 18px;font-weight:700;font-size:17px;display:flex;gap:10px;align-items:center}
.top img{width:34px;height:34px;border-radius:50%;background:#fff}
.wrap{padding:14px 12px 18px}
.msg{background:#fff;border-radius:14px 14px 14px 4px;padding:10px 12px;font-size:15px;line-height:1.38;max-width:470px;box-shadow:0 1px 1px rgba(0,0,0,.12);margin-top:10px}
.msg img.ph{width:100%;border-radius:10px;margin:-2px 0 8px}
.msg blockquote{border-left:3px solid #517da2;margin:6px 0;padding:2px 8px;background:#eef4fa;border-radius:4px}
.msg i{color:#6b7785}
.msg a{color:#2a72b5;text-decoration:none}
.kb{max-width:494px}
.row{display:flex;gap:4px;margin-top:4px}
.btn{flex:1;background:rgba(77,109,138,.55);color:#fff;text-align:center;border-radius:8px;padding:9px 6px;font-size:14px;font-weight:600}
.btn.url:after{content:' ↗';font-weight:400}
.user{background:#effdde;border-radius:14px 14px 4px 14px;margin-left:auto;width:fit-content;max-width:300px}
.note{font-size:12px;color:#40546a;text-align:center;margin:12px 0 0}"""


def page(screen, root):
    out = [f"<div class='top'><img src='{root}/assets/brand/horizon/avatar_bot.png'>Osmon ☁️ Ob-havo</div><div class='wrap'>"]
    for m in screen['msgs']:
        if m.get('user'): out.append(f"<div class='msg user'>{html.escape(m['user'])}</div>"); continue
        ph = f"<img class='ph' src='{m['photo']}'>" if m.get('photo') else ''
        out.append(f"<div class='msg'>{ph}{m['text']}</div>")
        if m.get('buttons'):
            out.append("<div class='kb'>" + ''.join("<div class='row'>" + ''.join(
                f"<div class='btn{' url' if b.startswith('↗') else ''}'>{html.escape(b.lstrip('↗'))}</div>" for b in row) + "</div>" for row in m['buttons']) + "</div>")
    if screen.get('note'): out.append(f"<div class='note'>{html.escape(screen['note'])}</div>")
    return f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{''.join(out)}</div></body></html>"


def main():
    screens = json.load(open(sys.argv[1])); od = pathlib.Path(sys.argv[2]); od.mkdir(parents=True, exist_ok=True)
    root = pathlib.Path(__file__).resolve().parents[2].as_uri()
    for s in screens:
        f = pathlib.Path(tempfile.mkdtemp()) / 'p.html'; f.write_text(page(s, root))
        png = od / f"{s['name']}.png"
        h = s.get('height', 1100)
        subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=2',
                        f'--window-size=560,{h}', f'--screenshot={png}', f.as_uri()], check=True, capture_output=True)
        print(png)


if __name__ == '__main__':
    main()
