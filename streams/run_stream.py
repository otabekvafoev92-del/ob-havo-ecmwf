"""python3 streams/run_stream.py wind|precip|clouds|temp OUTDIR — one independent stream (own fields, own schedule, own branch)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import run_stream, LEV

STREAMS = {
    'wind':   dict(sfc=['10u', '10v', '10fg', '10fg3', '10fg6', 'msl'], pl=[], lev=[]),
    'precip': dict(sfc=['tp', 'sf', 'cp'], pl=[], lev=[]),
    'clouds': dict(sfc=['tcc', 'lcc', 'mcc', 'hcc'], pl=['r'], lev=LEV),
    'temp':   dict(sfc=['2t', '2d', 'skt', 'z'], pl=['t', 'gh'], lev=LEV),
}
if __name__ == '__main__':
    n = sys.argv[1]; c = STREAMS[n]
    run_stream(n, c['sfc'], c['pl'], c['lev'], sys.argv[2])
