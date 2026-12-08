#!/usr/bin/env bash
set -eu
cd -- "$(dirname -- "$(readlink -f -- "$0")")"
export LD_LIBRARY_PATH="$PWD/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export SDL_VIDEODRIVER=x11
python3 ./pause-r3.py "$$" >>logs/session.log 2>&1 &
exec ./dirtdevils-native ROMs/dirtdvls.zip -fullscreen -res=1920,1080 -wide-screen -no-net -channels=2 -show-fps >>logs/session.log 2>&1
