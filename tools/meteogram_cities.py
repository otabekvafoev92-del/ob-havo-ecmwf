"""A meteogram video for every regional centre of Uzbekistan (7 days, 3-hour steps: temperature, wind, clouds by height, pressure,
freezing level, rain and snow), unvoiced with music, uz and ru → OUTDIR/mg_<id>_<lang>.mp4 and OUTDIR/mgcities.json (ids, names, places).
The bot posts them to the channel (albums), then sends each subscriber the video of the city nearest to them.
Usage: python3 tools/meteogram_cities.py OUTDIR [--fake]"""
import json, os, pathlib, sys, time, datetime as dt
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import meteogram_video as M

CITIES = [('tashkent', 'Toshkent', 'Ташкент', 41.311, 69.279), ('nurafshon', 'Nurafshon', 'Нурафшон', 41.04, 69.36), ('samarkand', 'Samarqand', 'Самарканд', 39.655, 66.976),
          ('bukhara', 'Buxoro', 'Бухара', 39.768, 64.421), ('andijan', 'Andijon', 'Андижан', 40.783, 72.344), ('fergana', 'Farg‘ona', 'Фергана', 40.384, 71.784),
          ('namangan', 'Namangan', 'Наманган', 40.998, 71.673), ('karshi', 'Qarshi', 'Карши', 38.861, 65.79), ('termez', 'Termiz', 'Термез', 37.224, 67.278),
          ('jizzakh', 'Jizzax', 'Джизак', 40.116, 67.842), ('gulistan', 'Guliston', 'Гулистан', 40.49, 68.78), ('navoi', 'Navoiy', 'Навои', 40.103, 65.374),
          ('urgench', 'Urganch', 'Ургенч', 41.55, 60.631), ('nukus', 'Nukus', 'Нукус', 42.461, 59.611)]


def still(tp, L, extra, tag, path):
    """The photo: the first slide fully drawn (the whole meteogram and its summary), cut above the slide dots."""
    from playwright.sync_api import sync_playwright
    from PIL import Image
    with sync_playwright() as pw:
        br = pw.chromium.launch(); pg = br.new_page(viewport={'width': 1080, 'height': 1920})
        pg.goto((ROOT / 'tools' / 'explain_scene.html').as_uri()); pg.wait_for_timeout(1200)
        pg.evaluate('d => window.init(d)', dict(lang=L, title=tp[L]['title'], slides=tp[L]['slides'], scene=tp['scene'], tag=tag[L], more='', qr=[], dur=tp.get('dur', [2.6, 8.0, 6.0]), extra=extra))
        pg.evaluate(f'window.frame({int((2.6 + 6.0) * 30)})'); pg.screenshot(path=str(path))
        br.close()
    Image.open(path).convert('RGB').crop((0, 0, 1080, 1600)).save(path, optimize=True)


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); fake = '--fake' in sys.argv
    for k in ('PIPER_MODEL', 'NAVOIY'): os.environ.pop(k, None)  # music only: 28 videos
    import explain_video
    meta = []
    for cid, uz, ru, la, lo in CITIES:
        try: P = M.place(dict(lat=la, lon=lo, elev=None), fake)
        except Exception as e: print('skip', cid, e, flush=True); continue
        P.update(uz=uz, ru=ru, elev=None); S = dict(places=[P])
        sg = lambda v: f"{'+' if v > 0.5 else ''}{round(v)}°".replace('-', '−')
        T = [v for v in P['t'] if v is not None]; pr = M.daytot(P, 'pr'); sn = M.daytot(P, 'sn'); wet = max(pr, key=pr.get); snd = max(sn, key=sn.get)
        fz = [v for v in P['fz'] if v is not None]
        def tx(L):
            U = L == 'uz'; dn = f"{int(wet[8:10])} {M.MO[L][int(wet[5:7]) - 1]}"; ds = f"{int(snd[8:10])} {M.MO[L][int(snd[5:7]) - 1]}"
            a = (f"Harorat {sg(min(T))} dan {sg(max(T))} gacha. " if U else f"Температура от {sg(min(T))} до {sg(max(T))}. ") + \
                ((f"Eng ko‘p yog‘in — {dn}, {round(pr[wet], 1)} mm." if U else f"Больше всего осадков — {dn}, {round(pr[wet], 1)} мм.") if pr[wet] >= 0.3 else ('Yog‘in deyarli kutilmaydi.' if U else 'Осадков почти не ожидается.'))
            b = ((f"Qor: jami {round(sum(sn.values()), 1)} sm, eng ko‘p — {ds}." if U else f"Снег: всего {round(sum(sn.values()), 1)} см, больше всего — {ds}.") if sum(sn.values()) >= 0.3 else
                 (f"0° balandligi {round(min(fz))} metrgacha tushadi." if U else f"Высота 0° опускается до {round(min(fz))} метров.") if fz else ('Prognoz har kuni yangilanadi.' if U else 'Прогноз обновляется каждый день.'))
            return [a, b]
        ex = lambda L: dict(theme='soft', places=[dict(name=P[L], elev=None, time=P['time'], t=P['t'], pr=P['pr'], sn=P['sn'], ws=P['ws'], wd=P['wd'], p=P['p'], fz=P['fz'], clouds=P['clouds'],
                                         days=[f"{M.WD[L][dt.date.fromisoformat(d).weekday()]} {int(d[8:10])}" for d in dict.fromkeys(t[:10] for t in P['time'])])])
        LEG = {'uz': 'Belgilar nimani anglatadi?', 'ru': 'Что означают обозначения?'}
        tp = {'id': 'mg', 'scene': ['mgram0', 'mglegend', 'mgram0f'], 'dur': [2.6, 9.0, 14.0, 8.0],
              'uz': {'title': f'{uz}: 7 kun soatma-soat', 'slides': [tx('uz')[0], LEG['uz'], tx('uz')[1]]}, 'ru': {'title': f'{ru}: 7 дней по часам', 'slides': [tx('ru')[0], LEG['ru'], tx('ru')[1]]}}
        TAG = {'uz': '7 kun, har 3 soat · harorat, shamol, bulut, yog‘in', 'ru': '7 дней, каждые 3 часа · температура, ветер, облака, осадки'}
        for L in ('uz', 'ru'): explain_video.render(tp, out, [L], name=f'mg_{cid}', extra=ex(L), tag=TAG); still(tp, L, ex(L), TAG, out / f'mg_{cid}_{L}.png')
        meta.append(dict(id=cid, uz=uz, ru=ru, lat=la, lon=lo)); time.sleep(1.5)
    json.dump(dict(made=(dt.datetime.utcnow() + dt.timedelta(hours=5)).isoformat(timespec='minutes'), cities=meta), open(out / 'mgcities.json', 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()
