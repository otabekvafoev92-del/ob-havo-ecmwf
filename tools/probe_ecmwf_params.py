import sys, json, collections
sys.path.insert(0, 'prob'); import fetch as F
run = F.pick_run(); d, h = run.strftime('%Y%m%d'), run.strftime('%H'); print('run', run)
for name, step, tail in [('oper fc 0p25 s3', 3, 'ifs/0p25/oper/{d}{h}0000-3h-oper-fc'), ('oper fc 0p25 s243', 243, 'ifs/0p25/oper/{d}{h}0000-243h-oper-fc'), ('oper fc 0p25 s240', 240, 'ifs/0p25/oper/{d}{h}0000-240h-oper-fc'),
                         ('enfo em s3', 3, 'ifs/0p25/enfo/{d}{h}0000-3h-enfo-em'), ('enfo em s252', 252, 'ifs/0p25/enfo/{d}{h}0000-252h-enfo-em'), ('enfo em s360', 360, 'ifs/0p25/enfo/{d}{h}0000-360h-enfo-em'),
                         ('enfo ef s12', 12, 'ifs/0p25/enfo/{d}{h}0000-12h-enfo-ef'), ('aifs-ens s12 cf', 12, 'aifs-ens/0p25/enfo/{d}{h}0000-12h-enfo-cf')]:
    idx = F.get(f"{F.ECM}/{d}/{h}z/" + tail.format(d=d, h=h) + '.index')
    if not idx: print(name, 'NO INDEX'); continue
    c = collections.Counter(json.loads(l).get('param') for l in idx.decode().strip().split('\n')); print(name, dict(c))
