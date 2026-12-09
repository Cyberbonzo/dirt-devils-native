#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")"
if [[ $# != 1 ]]; then
    echo "Usage: $0 /path/to/dirtdvls.zip" >&2
    exit 2
fi
rom=$(realpath -- "$1")
revision=be4c53de4d889e8d4e4c9b9f6a5075cd0600dedb
if [[ ! -d hardware ]]; then
    git init -q hardware
    git -C hardware remote add origin https://github.com/trzy/Supermodel.git
    git -C hardware fetch --depth 1 origin "$revision"
    git -C hardware checkout -q --detach FETCH_HEAD
fi
if [[ $(git -C hardware rev-parse HEAD) != "$revision" ]]; then
    echo "The hardware checkout must be at $revision." >&2
    exit 1
fi
# Older builds shaped the ADC inside Inputs::Poll. Remove that exact published
# edit when upgrading, so the race-aware curve is applied only once.
input_source=Src/Inputs/Inputs.cpp
if grep -q 'DirtDevilsRallySteering' "hardware/$input_source"; then
    if [[ $(git hash-object --no-filters "hardware/$input_source") != a3394c7f27d37bb69f92e968ed416234689836c1 ]]; then
        echo "The previous steering filter has local edits in hardware/$input_source. Merge those edits before rebuilding." >&2
        exit 1
    fi
    git -C hardware show "$revision:$input_source" > "hardware/$input_source.stock"
    mv -- "hardware/$input_source.stock" "hardware/$input_source"
fi
for patch in rally-steering.patch visual-menus.patch cabinet-autosave.patch; do
    if git -C hardware apply --reverse --check "../$patch" 2>/dev/null; then
        continue
    fi
    git -C hardware apply --whitespace=nowarn "../$patch"
done
python3 compile_game.py "$rom"
as --64 private/game.S -o hardware/game-native.o
install -m 644 private/ops.inc native.inc hardware/Src/CPU/PowerPC/
python3 connect_native.py hardware
# ppc.cpp includes the generated native helpers; the translated object is linked via LDOPT.
make -C hardware -f Makefiles/Makefile.UNIX -W Src/CPU/PowerPC/ppc.cpp -j"${JOBS:-4}" SUPERMODEL_BINARY=dirtdevils-native LDOPT=game-native.o bin/dirtdevils-native
mkdir -p run/{Assets,Config,ROMs,NVRAM,Saves,logs}
install -m 755 hardware/bin/dirtdevils-native profile/jogar.sh run/
install -m 644 profile/pause-r3.py run/
cp -R hardware/Assets/. run/Assets/
install -m 644 hardware/Config/{Games,Music}.xml run/Config/
if [[ ! -e run/Config/Supermodel.ini ]]; then
    install -m 644 profile/Supermodel.ini run/Config/
fi
if [[ ! run/ROMs/dirtdvls.zip -ef "$rom" ]]; then
    cp -- "$rom" run/ROMs/dirtdvls.zip
fi
echo "Start Dirt Devils with ./run/jogar.sh"
