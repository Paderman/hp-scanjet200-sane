#!/bin/bash
set -euo pipefail
. "$(dirname -- "$0")/lang.sh"
dpi=${1:-300}
[[ $dpi =~ ^(300|600|1200|2400)$ ]] || { msg 'Usage: sudo bash calibrate.sh [300|600|1200|2400]' 'Aufruf: sudo bash calibrate.sh [300|600|1200|2400]' 'Použití: sudo bash calibrate.sh [300|600|1200|2400]'; exit 1; }
if [[ $EUID -ne 0 ]]; then msg "Run: sudo bash calibrate.sh $dpi" "Bitte so starten: sudo bash calibrate.sh $dpi" "Spusť: sudo bash calibrate.sh $dpi"; exit 1; fi
script=/usr/local/share/hp200-sane/scanjet200.py
[[ -f $script ]] || { msg 'Install the backend first.' 'Bitte zuerst das Backend installieren.' 'Nejprve nainstaluj backend.'; exit 1; }
msg 'Place a clean blank WHITE A4 sheet on the glass, close the lid.' \
 'Ein sauberes, leeres WEISSES A4-Blatt auf das Glas legen und den Deckel schließen.' \
 'Polož na sklo čistý prázdný BÍLÝ list A4 a zavři víko.'
msg "Close XSane and other scanning applications. Two short passes at $dpi dpi will run." \
 "XSane und andere Scanprogramme schließen. Es folgen zwei kurze Durchläufe mit $dpi dpi." \
 "Zavři XSane a jiné skenovací aplikace. Proběhnou dva krátké průchody při $dpi dpi."
read -r -p "$(msg 'Press Enter when ready (Ctrl+C cancels): ' 'Enter drücken, wenn bereit (Strg+C bricht ab): ' 'Až budeš připraven, stiskni Enter (Ctrl+C zruší): ')" answer
tmpdir=$(mktemp -d)
cleanup() { /usr/bin/python3 - "$tmpdir" <<'PYCODE'
import shutil, sys
shutil.rmtree(sys.argv[1])
PYCODE
}
trap cleanup EXIT
/usr/bin/python3 "$script" calibrate --dpi "$dpi" --calibration "$tmpdir/calibration-$dpi.npz"
install -m 644 "$tmpdir/calibration-$dpi.npz" "/usr/local/share/hp200-sane/calibration-$dpi.npz"
msg "Calibration for $dpi dpi installed. You can now scan using XSane." \
 "Kalibrierung für $dpi dpi installiert. Jetzt kann mit XSane gescannt werden." \
 "Kalibrace pro $dpi dpi nainstalována. Nyní můžeš skenovat v XSane."
