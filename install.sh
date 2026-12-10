#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
. ./lang.sh
if [[ $EUID -ne 0 ]]; then msg 'Run: sudo bash install.sh' 'Bitte so starten: sudo bash install.sh' 'Spusť: sudo bash install.sh'; exit 1; fi
multiarch=$(gcc -print-multiarch)
[[ -n $multiarch && $multiarch != */* ]] || { msg 'Cannot determine the architecture' 'Architektur kann nicht bestimmt werden' 'Nelze určit architekturu'; exit 1; }
libdir="/usr/lib/$multiarch/sane"
[[ -d $libdir && -d /etc/sane.d ]] || { msg 'Install libsane-dev and sane-utils first.' 'Bitte zuerst libsane-dev und sane-utils installieren.' 'Nejprve nainstaluj libsane-dev a sane-utils.'; exit 1; }
if [[ -e /usr/local/share/hp200-sane || -e /etc/sane.d/dll.d/hp200 || -e "$libdir/libsane-hp200.so.1" || -L "$libdir/libsane-hp200.so.1" || -e "$libdir/libsane-hp200.so" || -L "$libdir/libsane-hp200.so" || -e /etc/udev/rules.d/70-hp200-sane.rules ]]; then
 msg 'This driver is already installed or its paths exist. Run uninstall.sh first.' 'Dieser Treiber ist bereits installiert oder seine Pfade existieren. Bitte zuerst uninstall.sh ausführen.' 'Tento ovladač už je nainstalovaný nebo cesty existují. Nejprve použij uninstall.sh.'; exit 1
fi
/usr/bin/python3 - <<'PY'
import sys
sys.path.insert(0, 'driver')
import usb.core, numpy, PIL
from scanjet200 import load_program, page_rows, HW_DPIS
for dpi in HW_DPIS:
    load_program(page_rows(dpi), dpi=dpi)
PY
msg 'Python and scanner data OK; calibration is created after installation' 'Python und Scannerdaten in Ordnung; die Kalibrierung folgt nach der Installation' 'Python a inicializační data OK; kalibrace se vytvoří po instalaci'
# Always rebuild on the target Ubuntu. Do not install a binary built elsewhere.
make clean
make
install -d -m 755 /usr/local/share/hp200-sane
install -m 644 driver/scanjet200.py driver/sane_bridge.py /usr/local/share/hp200-sane/
install -d -m 755 /usr/local/share/hp200-sane/data
install -m 644 driver/data/* /usr/local/share/hp200-sane/data/
install -m 644 LICENSE UPSTREAM.txt /usr/local/share/hp200-sane/
install -m 755 libsane-hp200.so.1 "$libdir/libsane-hp200.so.1"
ln -s libsane-hp200.so.1 "$libdir/libsane-hp200.so"
install -d -m 755 /etc/sane.d/dll.d
printf 'hp200\n' > /etc/sane.d/dll.d/hp200
install -m 644 70-hp200-sane.rules /etc/udev/rules.d/70-hp200-sane.rules
udevadm control --reload-rules
msg 'Installed. Reconnect the scanner USB, then run scanimage -L as your normal user.' \
 'Installiert. USB-Stecker des Scanners ziehen und wieder einstecken, dann scanimage -L als normaler Benutzer ausführen.' \
 'Nainstalováno. Odpoj a připoj USB skeneru, pak spusť scanimage -L jako běžný uživatel.'
msg 'Before the first scan create your calibration: sudo bash calibrate.sh (and per resolution: calibrate.sh 600|1200)' \
 'Vor dem ersten Scan die Kalibrierung erstellen: sudo bash calibrate.sh (und je Auflösung: calibrate.sh 600|1200)' \
 'Před prvním skenem vytvoř vlastní kalibraci: sudo bash calibrate.sh (a pro další rozlišení: calibrate.sh 600|1200)'
