#!/usr/bin/env bash
# Python packages of a build: pip with up to three tries, then every package is imported — a missing one stops the job loudly.
#   bash tools/ci/pydeps.sh numpy eccodes requests ...
set -u
pk=("$@")
for i in 1 2 3; do pip install -q "${pk[@]}" && break; echo "pip try $i failed"; sleep $((i * 15)); done
mods=()
for p in "${pk[@]}"; do
  case $p in
    pillow) mods+=(PIL) ;; opencv-python-headless) mods+=(cv2) ;; eccodes) mods+=(eccodes) ;; *) mods+=("${p//-/_}") ;;
  esac
done
python3 - "${mods[@]}" <<'PY' || { echo "::error::a Python package is missing"; exit 1; }
import importlib, sys
bad = []
for m in sys.argv[1:]:
    try: importlib.import_module(m)
    except Exception as ex: bad.append(f'{m}: {ex}')
if bad: print('missing:', bad); sys.exit(1)
print('python packages OK:', ' '.join(sys.argv[1:]))
PY
