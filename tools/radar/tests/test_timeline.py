"""ECMWF 3-hour timeline (the owner, 29.12.2026): every film shows forecast time only on the model's 3-hour UTC grid — 00, 03, 06 … 21 UTC,
T+ from the real run — never an intermediate hour, and no 3-hour mark is skipped. python3 -m pytest -q tools/radar/tests (or: python3 this file)"""
import datetime as dt, pathlib, sys
R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / 'ecmwf'), str(R / 'radar'), str(R / 'world')]
import render as RD


def shown_sequence(run, per, first_step=3):
    """the frames exactly as main() schedules them, and the model step each frame shows (header, chart tag, centre values)"""
    P = RD.PER[per]; n = P['n'] + 1
    A = [run + dt.timedelta(hours=first_step + 3 * i) for i in range(n)]
    hold = P['hold'] if not P.get('full') else 30.0 / max(1, n - 1); nf = int(round(((n - 1) * hold + 2.0) * RD.FPS)); out = []
    for f in range(nf):
        pos = min(n - 1, f / RD.FPS / hold); k = min(n - 1, int(pos)); q = pos - k if k < n - 1 else 0.0
        out.append(A[RD.shown_step(A, k, q)])
    return A, out


def check(per, count):
    run = dt.datetime(2026, 12, 29, 0)
    A, seq = shown_sequence(run, per)
    for t in seq: assert t.minute == 0 and t.hour % 3 == 0, f'{per}: {t:%H:%M} UTC is not on the 3-hour grid'
    for a, b in zip(seq, seq[1:]): assert b >= a, f'{per}: the time goes back {a} → {b}'
    distinct = sorted(set(seq)); assert distinct == A, f'{per}: shown {len(distinct)} of {len(A)} steps'
    for a, b in zip(distinct, distinct[1:]): assert (b - a) == dt.timedelta(hours=3), f'{per}: a 3-hour mark skipped after {a}'
    assert len(A) - 1 == count, f'{per}: {len(A) - 1} intervals, expected {count}'
    assert RD.tplus(run, A[0]) == 3 and all(RD.tplus(run, t) % 3 == 0 for t in A)


def test_72h(): check('72h', 24)
def test_7d(): check('7d', 56)
def test_14d(): check('14d', 112)


def test_precip_interval_index():
    A = [dt.datetime(2026, 12, 29, 3 * i) for i in range(1, 6)]
    assert RD.shown_step(A, 1, 0.9, precip_k=2) == 2   # precipitation: the interval holding the moment, as the chart says


if __name__ == '__main__':
    for f in (test_72h, test_7d, test_14d, test_precip_interval_index): f(); print('ok', f.__name__)
