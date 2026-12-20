#!/usr/bin/env bash
# Builds dist/PC-Monitor-Linux-Setup.run: one self-extracting installer for any x86_64
# distro. It carries the app plus its Python libraries (psutil, nvidia-ml-py, segno), so
# installing needs no internet or pip; only the optional window packages come from the
# distro. Downloads are cached in .build-cache/.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

APP_VER=$(<VERSION)   # bump the VERSION file for each release you send out (the app shows it)
# Linux wheels (pinned). psutil's is abi3: one wheel for every CPython 3.6+.
WHEELS=(psutil==7.2.2 nvidia-ml-py==13.620.70 segno==1.6.6)

CACHE=.build-cache
STAGE=dist/pc-monitor-setup
OUT=dist/PC-Monitor-Linux-Setup.run
mkdir -p "$CACHE/wheels"

echo "== wheels"
PIP=.venv/bin/pip
[ -x "$PIP" ] || { python3 -m venv "$CACHE/venv"; PIP="$CACHE/venv/bin/pip"; }
"$PIP" download -q --no-deps --only-binary=:all: --platform manylinux_2_17_x86_64 \
    --platform manylinux2014_x86_64 --python-version 3.8 --implementation cp --abi abi3 --abi none \
    -d "$CACHE/wheels" "${WHEELS[@]}"

echo "== assembling $STAGE"
rm -rf "$STAGE" "$OUT"
APP="$STAGE/app"
mkdir -p "$APP/static" "$APP/lib" "$APP/licenses"
cp server.py gpus.py alerts.py limits.py mango.py phone.py settings.py app.py window.py "$APP/"
cp static/index.html "$APP/static/"
for f in static/companion.*; do [ -e "$f" ] && cp "$f" "$APP/static/"; done
cp -r static/themes static/fonts "$APP/static/"   # theme art and fonts
cp packaging/launcher.py "$APP/pc-monitor"
cp packaging/pc-monitor.svg "$APP/"   # the menu entry points at this file directly
cp packaging/uninstall.sh packaging/README.txt "$APP/"
echo "$APP_VER" > "$APP/VERSION"
for spec in "${WHEELS[@]}"; do
    name=${spec%%==*}; ver=${spec#*==}
    whl=$(ls "$CACHE/wheels/${name//-/_}-$ver-"*.whl)
    python3 - "$whl" "$APP/lib" "$APP/licenses/$name.txt" <<'EOF'
import sys, zipfile
whl, lib, lic = sys.argv[1:]
with zipfile.ZipFile(whl) as z:
    z.extractall(lib)
    names = [n for n in z.namelist() if ".dist-info/" in n and n.rsplit("/", 1)[1].upper().startswith(("LICENSE", "COPYING"))]
    open(lic, "wb").write(b"\n\n".join(z.read(n) for n in names) or b"see the package's PyPI page")
EOF
done
rm -rf "$APP"/lib/*.dist-info "$APP"/lib/psutil/tests
find "$APP" -name __pycache__ -prune -exec rm -rf {} +
cp packaging/install.sh packaging/setup_helper.py packaging/pc-monitor.svg "$STAGE/"
chmod +x "$STAGE/install.sh" "$APP/pc-monitor" "$APP/uninstall.sh"

echo "== checks"
bash -n packaging/install.sh packaging/uninstall.sh
sh -n packaging/header.sh
python3 -m py_compile "$APP"/*.py "$APP/pc-monitor" "$STAGE/setup_helper.py"
find "$APP" -name __pycache__ -prune -exec rm -rf {} +
(cd "$APP" && PYTHONPATH=lib python3 -c "import server, gpus, phone, app, window, psutil, pynvml, segno")
find "$APP" -name __pycache__ -prune -exec rm -rf {} +

echo "== packing $OUT"
TAR="$CACHE/payload.tar.gz"
tar --owner=0 --group=0 --sort=name -czf "$TAR" -C dist pc-monitor-setup
SHA=$(sha256sum "$TAR" | cut -d' ' -f1)
LINES=$(wc -l < packaging/header.sh)
sed -e "s/@VERSION@/$APP_VER/" -e "s/@PAYLOAD_LINE@/$((LINES + 1))/" -e "s/@PAYLOAD_SHA256@/$SHA/" \
    packaging/header.sh > "$OUT"
cat "$TAR" >> "$OUT"
chmod +x "$OUT"
rm -rf "$STAGE"
echo "built $OUT ($(du -h "$OUT" | cut -f1)), version $APP_VER"
