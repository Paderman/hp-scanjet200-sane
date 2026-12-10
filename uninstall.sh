#!/bin/bash
set -euo pipefail
. "$(dirname -- "$0")/lang.sh"
if [[ $EUID -ne 0 ]]; then msg 'Run: sudo bash uninstall.sh' 'Bitte so starten: sudo bash uninstall.sh' 'Spusť: sudo bash uninstall.sh'; exit 1; fi
multiarch=$(gcc -print-multiarch)
[[ -n $multiarch && $multiarch != */* ]] || exit 1
libdir="/usr/lib/$multiarch/sane"
rm -f -- /etc/sane.d/dll.d/hp200 /etc/udev/rules.d/70-hp200-sane.rules "$libdir/libsane-hp200.so" "$libdir/libsane-hp200.so.1"
# Only remove named files belonging to this package; preserve unexpected files.
rm -f -- /usr/local/share/hp200-sane/{scanjet200.py,sane_bridge.py,calibration-300.npz,calibration-600.npz,calibration-1200.npz,calibration-2400.npz,LICENSE,UPSTREAM.txt}
rm -f -- /usr/local/share/hp200-sane/__pycache__/{scanjet200,sane_bridge}.cpython-*.pyc
rmdir /usr/local/share/hp200-sane/__pycache__ 2>/dev/null || true
rm -f -- /usr/local/share/hp200-sane/data/{hp_300.bin,hp_300.txt,hp_600.bin,hp_600.txt,hp_1200.bin,hp_1200.txt,hp_2400.bin,hp_2400.txt,boot.json}
rmdir /usr/local/share/hp200-sane/data /usr/local/share/hp200-sane 2>/dev/null || true
udevadm control --reload-rules
msg 'hp200 driver removed. Other installed SANE backends are not affected.' \
 'Treiber hp200 entfernt. Andere installierte SANE-Backends bleiben unberührt.' \
 'Ovladač hp200 odstraněn. Ostatní nainstalované SANE backendy zůstávají beze změny.'
