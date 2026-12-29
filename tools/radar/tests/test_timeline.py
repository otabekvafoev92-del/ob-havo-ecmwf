"""ECMWF 3-hour timeline (the owner, 29.12.2026): every film shows forecast time only on the model's 3-hour UTC grid — 00, 03, 06 … 21 UTC,
T+ from the real run — never an intermediate hour, and no 3-hour mark is skipped. python3 -m pytest -q tools/radar/tests (or: python3 this file)"""
import datetime as dt, pathlib, sys
R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / 'ecmwf'), str(R / 'radar'), str(R / 'world')]
import render as RD


def shown_sequence(run, per, first_step=3):
    """the frames exactly as main() schedules them (a true 3-hour step: every frame belongs to one model step) and the step each shows"""
    P = RD.PER[per]; n = P['n'] + 1
    A = [run + dt.timedelta(hours=first_step + 3 * i) for i in range(n)]
    hold = P['hold'] if not P.get('full') else 30.0 / max(1, n - 1); fps_s = max(8, int(round(hold * RD.FPS))); nf = n * fps_s + RD.FPS
    ks = [min(n - 1, f // fps_s) for f in range(nf)]
    for k in range(n - 1): assert ks.count(k) == fps_s, f'{per}: step {k} has {ks.count(k)} frames, not {fps_s}'
    return A, [A[k] for k in ks]


def check(per, count):
    run = dt.datetime(2026, 12, 29, 0)
    A, seq = shown_sequence(run, per)
    for t in seq: assert t.minute == 0 and t.hour % 3 == 0 and (t + dt.timedelta(hours=5)).hour % 3 == 2, f"{per}: {t:%H:%M} UTC is not on the 3-hour grid"
    for a, b in zip(seq, seq[1:]): assert b >= a, f'{per}: the time goes back {a} → {b}'
    distinct = sorted(set(seq)); assert distinct == A, f'{per}: shown {len(distinct)} of {len(A)} steps'
    for a, b in zip(distinct, distinct[1:]): assert (b - a) == dt.timedelta(hours=3), f'{per}: a 3-hour mark skipped after {a}'
    assert len(A) - 1 == count, f'{per}: {len(A) - 1} intervals, expected {count}'
    assert RD.tplus(run, A[0]) == 3 and all(RD.tplus(run, t) % 3 == 0 for t in A)


def test_72h(): check('72h', 24)
def test_7d(): check('7d', 56)
def test_14d(): check('14d', 112)


if __name__ == '__main__':
    for f in (test_72h, test_7d, test_14d): f(); print('ok', f.__name__)
