#!/usr/bin/python3
"""SANE worker. stdout is exclusively SJ20 header and RGB/gray pixels."""
import contextlib
import fcntl
import logging
import os
from pathlib import Path
import signal
import struct
import sys
import tempfile
import traceback
import numpy as np
from PIL import Image
from scanjet200 import Scanner, decode, load_profile, calibration_path, PAGE_ROWS, VISIBLE

# hp200.c always passes the rectangle in 300 dpi pixels (HW_DPI grid) plus the
# requested resolution. 300 and 600 dpi are hardware passes, each with its own
# captured USB program (data/hp_<dpi>.*) and calibration-<dpi>.npz; the Windows
# driver does the same. Lower resolutions downscale the 300 dpi pass, exactly
# like the Windows driver. 1200/2400 dpi need warm captures before they may be
# added (their captures contain calibration passes that cannot be replayed).
HW_DPI = 300
SUPPORTED_DPI = (75, 100, 150, 200, 300, 600)
# Pillow >= 9.1 has Image.Resampling; Ubuntu 18.04 (Pillow 5.1) has Image.LANCZOS.
LANCZOS = getattr(Image, 'Resampling', Image).LANCZOS


def out_size(n, dpi):
    """Output pixels for n hardware pixels; must match scaled() in hp200.c."""
    return max(1, (n * dpi + HW_DPI // 2) // HW_DPI)


def downscale(image, width, height):
    """Area-correct (antialiased) Lanczos downscale of an uint8 RGB/gray array."""
    mode = 'L' if image.ndim == 2 else 'RGB'
    small = Image.fromarray(np.ascontiguousarray(image), mode).resize((width, height), LANCZOS)
    return np.asarray(small, dtype=np.uint8)


def hardware_dpi(dpi):
    """Hardware pass used for a requested resolution."""
    return 600 if dpi == 600 else HW_DPI


def interrupted(signum, frame):
    # First cancellation unwinds capture, whose finally parks the carriage.
    # Further SIGINT must not interrupt parking/USB resource release.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    raise KeyboardInterrupt


def main():
    x, y, width, height = [int(v) for v in sys.argv[1:5]]
    gray = sys.argv[5] == 'Gray'
    dpi = int(sys.argv[6]) if len(sys.argv) > 6 else HW_DPI
    if dpi not in SUPPORTED_DPI:
        raise ValueError('Unsupported resolution %d dpi' % dpi)
    if not (0 <= x < VISIBLE and 0 <= y < PAGE_ROWS and
            1 <= width <= VISIBLE-x and 1 <= height <= PAGE_ROWS-y):
        raise ValueError('Invalid scan rectangle')
    hw = hardware_dpi(dpi)
    k = hw // HW_DPI  # 300 dpi grid -> hardware pixels
    profile = calibration_path(Path(__file__).parent, hw)
    if not profile.exists():
        raise RuntimeError('Missing %s: run "sudo bash calibrate.sh %d" first' % (profile.name, hw))
    load_profile(profile, hw)  # validate before moving the head
    signal.signal(signal.SIGINT, interrupted)
    # Local lock prevents another XSane session starting while cancellation parks.
    fd = os.open('/tmp/hp200-sane-%d.lock' % os.getuid(),
                 os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        scanner = Scanner()
        try:
            scanner.open()
            with tempfile.TemporaryDirectory(prefix='hp200-sane-') as tmp:
                raw = Path(tmp)/'frame.raw'
                rows = (y + height) * k
                scanner.capture(rows, raw, dpi=hw)
                image = decode(raw, rows, profile, hw, crop=(y*k, rows, x*k, (x+width)*k))
                if gray:
                    rgb = image.astype(np.uint32)
                    image = ((77*rgb[:,:,0]+150*rgb[:,:,1]+29*rgb[:,:,2]) >> 8).astype(np.uint8)
                out_w, out_h = out_size(width, dpi), out_size(height, dpi)
                if dpi != hw:
                    image = downscale(image, out_w, out_h)
                if image.shape[:2] != (out_h, out_w):
                    raise RuntimeError('Unexpected output size %r' % (image.shape,))
                output = sys.stdout.buffer
                output.write(struct.pack('<4sIII', b'SJ20', out_w, out_h, 1 if gray else 3))
                output.flush()
                for row in image:
                    output.write(row.tobytes())
                output.flush()
        finally:
            scanner.close()

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='hp200: %(levelname)s: %(message)s')
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception:
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
