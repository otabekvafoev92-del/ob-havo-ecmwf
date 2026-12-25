#!/usr/bin/env bash
# System dependencies of a build, before any ECMWF download (the owner, 25.12.2026):
#   bash tools/ci/deps.sh ffmpeg fonts-inter ...
# installs with up to three tries (the package lists are refreshed after a failed try), then CHECKS every critical
# program and font and stops the job loudly if one is missing — never a silent «|| true».
set -u
pk=("$@")
for i in 1 2 3; do
  timeout 300 sudo apt-get install -y -qq --no-install-recommends "${pk[@]}" >/dev/null 2>&1 && break
  echo "apt try $i failed: refreshing the package lists"; timeout 240 sudo apt-get update -qq >/dev/null 2>&1 || true; sleep $((i * 10))
done
bad=0
need() { command -v "$1" >/dev/null || { echo "::error::$1 is missing after installation"; bad=1; }; }
font() { fc-list | grep -qi "$1" || { echo "::error::the font «$1» is missing after installation"; bad=1; }; }
for p in "${pk[@]}"; do
  case $p in
    ffmpeg) need ffmpeg; need ffprobe ;;
    fonts-inter) font Inter ;;
    fonts-noto-color-emoji) font 'Noto Color Emoji' ;;
    jq) need jq ;;
    osmium-tool) need osmium ;;
  esac
done
[ $bad = 0 ] && echo "dependencies OK: ${pk[*]}$(command -v ffmpeg >/dev/null && echo " · $(ffmpeg -version | head -1 | cut -d' ' -f1-3)")"
exit $bad
