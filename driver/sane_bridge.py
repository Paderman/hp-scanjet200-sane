#!/usr/bin/python3
"""SANE worker. stdout is exclusively the SJ21 header and RGB/gray/lineart pixels.

Arguments: x y width height (300 dpi grid) mode dpi [depth threshold]
mode is Color, Gray or Lineart; depth 8 or 16 (1 for Lineart); threshold
0..255 is the gray level below which a Lineart pixel is black.
Header: b'SJ21', width, height, channels, bits per sample (uint32 little endian).
16 bit samples are written in native byte order, as SANE requires.
"""
import contextlib
import fcntl
import logging
import os
from pathlib import Path
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import traceback
import numpy as np
from PIL import Image
from scanjet200 import (Scanner, decode, decode_strips, load_profile, calibration_path, profile_created,
                        set_geometry, width, PAGE_ROWS, VISIBLE)

# hp200.c always passes the rectangle in 300 dpi pixels (HW_DPI grid) plus the
# requested resolution. 300, 600, 1200 and 2400 dpi are hardware passes, each
# with its own captured USB program (data/hp_<dpi>.*) and calibration-<dpi>.npz.
# Lower resolutions downscale the 300 dpi pass, exactly like the Windows driver.
HW_DPI = 300
NATIVE_DPI = (300, 600, 1200, 2400)
SUPPORTED_DPI = (75, 100, 150, 200) + NATIVE_DPI
# Pillow >= 9.1 has Image.Resampling; Ubuntu 18.04 (Pillow 5.1) has Image.LANCZOS.
LANCZOS = getattr(Image, 'Resampling', Image).LANCZOS


def out_size(n, dpi):
    """Output pixels for n hardware pixels; must match scaled() in hp200.c."""
    return max(1, (n * dpi + HW_DPI // 2) // HW_DPI)


def downscale(image, width, height):
    """Area-correct (antialiased) Lanczos downscale of an uint8/uint16 RGB/gray array."""
    if image.dtype == np.uint8:
        mode = 'L' if image.ndim == 2 else 'RGB'
        small = Image.fromarray(np.ascontiguousarray(image), mode).resize((width, height), LANCZOS)
        return np.asarray(small, dtype=np.uint8)
    # Pillow has no 16 bit RGB mode: resize each channel as 32 bit float.
    planes = [image] if image.ndim == 2 else [image[..., c] for c in range(image.shape[2])]
    out = [np.asarray(Image.fromarray(p.astype(np.float32), 'F').resize((width, height), LANCZOS))
           for p in planes]
    out = out[0] if image.ndim == 2 else np.stack(out, axis=-1)
    return np.rint(out).clip(0, 65535).astype(np.uint16)


def hardware_dpi(dpi):
    """Hardware pass used for a requested resolution."""
    return dpi if dpi in NATIVE_DPI else HW_DPI


def to_gray(image):
    """Luma of an uint8 or uint16 RGB array, same dtype."""
    rgb = image.astype(np.uint32)
    return ((77*rgb[..., 0]+150*rgb[..., 1]+29*rgb[..., 2]) >> 8).astype(image.dtype)


def to_lineart(gray, threshold):
    """uint8 gray -> SANE lineart rows: 1 bit per pixel, MSB left, 1 = black."""
    return np.packbits(gray < threshold, axis=1)


# Raw frames from this size on go to disk: /tmp is often a RAM disk (tmpfs) and
# a 2400 dpi A4 page is about 3.5 GB.
BIG_RAW = 512 << 20


def temp_dir(rows, hw):
    """Directory for the raw frame: the default (/tmp) or /var/tmp for big frames."""
    if rows * 3 * width(hw) * 2 >= BIG_RAW and os.access('/var/tmp', os.W_OK):
        return '/var/tmp'
    return None


def interrupted(signum, frame):
    # First cancellation unwinds capture, whose finally parks the carriage.
    # Further SIGINT must not interrupt parking/USB resource release.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    raise KeyboardInterrupt


# Calibration profiles: written by hp200-calibrate to /var/lib/hp200-sane;
# installations before that kept them next to this script.
STATE_DIR = '/var/lib/hp200-sane'  # written by hp200-calibrate
PROFILE_DIRS = (STATE_DIR, str(Path(__file__).resolve().parent))


GEOMETRY = 'geometry.conf'


def geometry_path():
    """Where hp200-calibrate geometry stores the correction (next to the profiles)."""
    return Path(os.environ.get('HP200_CALIBRATION_DIR') or STATE_DIR) / GEOMETRY


def read_geometry():
    """(top_mm, left_mm) correction of this device, (0, 0) without one."""
    path = geometry_path()
    if not path.is_file():
        return 0.0, 0.0
    settings = read_config(path)
    return float(settings.get('top-mm', 0)), float(settings.get('left-mm', 0))


def apply_geometry():
    """Use the stored correction; an unreadable or invalid file is ignored."""
    try:
        set_geometry(*read_geometry())
    except (OSError, ValueError) as error:
        logging.warning('Geometry correction %s ignored: %s', geometry_path(), error)
        set_geometry(0, 0)


def find_profile(hw):
    dirs = PROFILE_DIRS
    if os.environ.get('HP200_CALIBRATION_DIR'):
        dirs = (os.environ['HP200_CALIBRATION_DIR'],) + dirs
    for directory in dirs:
        profile = calibration_path(directory, hw)
        if profile.exists():
            return profile
    raise RuntimeError('No calibration for %d dpi: run "sudo hp200-calibrate %d" or the '
                       'menu entry "Calibrate HP Scanjet 200/300" first' % (hw, hw))


# --- Reminder for old calibration profiles ----------------------------------
# Settings file of the backend; HP200_CONFIG overrides it (tests).
CONFIG = '/etc/sane.d/hp200.conf'
DEFAULT_MAX_AGE = 180  # days
DAY = 86400
# Texts: lang/<code>.sh of the shell scripts, installed next to this file
# (DATADIR/lang) or, in the source tree, in ../lang.
HERE = Path(__file__).resolve().parent
LANG_DIRS = (HERE / 'lang', HERE.parent / 'lang')


def user_config():
    """Settings of the user (menu dialog), read after the system file."""
    base = os.environ.get('XDG_CONFIG_HOME') or os.path.join(os.path.expanduser('~'), '.config')
    return Path(base) / 'hp200-sane' / 'hp200.conf'


def read_config(path=None):
    """Settings as {name: value}: the system file, then the user's file;
    comments start with #. With path only that file."""
    paths = [Path(path)] if path else [Path(os.environ.get('HP200_CONFIG') or CONFIG), user_config()]
    settings = {}
    for config in paths:
        try:
            lines = config.read_text().splitlines()
        except OSError:
            continue
        for line in lines:
            fields = line.split('#', 1)[0].split()
            if len(fields) == 2:
                settings[fields[0]] = fields[1]
    return settings


def max_age_days(settings):
    """calibration-max-age in days; 0 turns the reminder off."""
    value = settings.get('calibration-max-age', DEFAULT_MAX_AGE)
    try:
        return max(0, int(value))
    except ValueError:
        logging.warning('hp200.conf: invalid calibration-max-age %r, using %d', value, DEFAULT_MAX_AGE)
        return DEFAULT_MAX_AGE


def read_texts(path):
    """T[key]='text' entries of a language file (texts contain no ')."""
    return dict(re.findall(r"^T\[(\w+)\]='([^']*)'", path.read_text(), re.M))


def lang_folder():
    return next((d for d in LANG_DIRS if (d / 'en.sh').is_file()), None)


def lang_code():
    """Language like lang.sh: HP200_LANG, LC_ALL, LC_MESSAGES, LANG; "en" if
    there is no lang/<code>.sh for it."""
    code = next((os.environ[v] for v in ('HP200_LANG', 'LC_ALL', 'LC_MESSAGES', 'LANG') if os.environ.get(v)), 'en')
    code = re.split('[_.@]', code)[0]
    folder = lang_folder()
    if re.fullmatch('[a-z]{2,3}', code) and folder and (folder / (code + '.sh')).is_file():
        return code
    return 'en'


def texts():
    """Texts in the user's language; English as fallback for missing ones."""
    folder = lang_folder()
    if folder is None:
        return {}
    result = read_texts(folder / 'en.sh')
    code = lang_code()
    if code != 'en':
        result.update(read_texts(folder / (code + '.sh')))
    return result


def msg(key, *args):
    """Text of key, a printf format like in the shell scripts."""
    return texts().get(key, key) % args


DAY_FORMS = {'one': 'day_one', 'few': 'day_few', 'other': 'day_other'}


def plural(n, code=None):
    """Plural form of a count: German 0 and 1 "Tag", English 1 "day", Czech
    1 "den", 2-4 "dny", otherwise "dní"."""
    code = code or lang_code()
    if code == 'cs':
        return 'one' if n == 1 else 'few' if 2 <= n <= 4 else 'other'
    if code == 'de':
        return 'one' if n <= 1 else 'other'
    return 'one' if n == 1 else 'other'


def days_text(n):
    """"1 Tag", "2 Tage", ... in the user's language."""
    return msg(DAY_FORMS[plural(n)], n)


def notify(title, text):
    """Desktop notification; never blocks and never writes to stdout (the pixel pipe)."""
    if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')) or not shutil.which('notify-send'):
        return
    subprocess.Popen(['notify-send', '--app-name=HP Scanjet 200/300', '--icon=scanner', title, text],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)


def stamp_path(hw):
    """File whose time records the last reminder for a resolution."""
    cache = os.environ.get('XDG_CACHE_HOME') or os.path.join(os.path.expanduser('~'), '.cache')
    return Path(cache) / 'hp200-sane' / ('reminded-%d' % hw)


def remind_old_profile(profile, hw, now=None):
    """Warn when the profile is older than calibration-max-age: on stderr
    (scanimage) every scan, as desktop notification at most once a day."""
    now = time.time() if now is None else now
    limit = max_age_days(read_config())
    age = int((now - profile_created(profile)) // DAY)
    if not limit or age <= limit:
        return False
    text = msg('old_profile', hw, days_text(age), hw)
    logging.warning('%s', text)
    stamp = stamp_path(hw)
    if stamp.exists() and now - stamp.stat().st_mtime < DAY:
        return True
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.touch()
    os.utime(str(stamp), (now, now))
    notify(msg('old_profile_title'), text)
    return True


def save_user_max_age(days):
    """Store the reminder time for this user (menu entry, no password)."""
    path = user_config()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('# HP Scanjet 200/300: set with the menu entry, see /etc/sane.d/hp200.conf.\n'
                    'calibration-max-age %d\n' % max(0, int(days)))
    return path


def profile_time(hw):
    """When the profile of a hardware resolution was measured, None without one."""
    try:
        return profile_created(find_profile(hw))
    except (RuntimeError, OSError, ValueError, KeyError):
        return None


def reminder_status(now=None):
    """For the menu dialog: "max-age DAYS", then "DPI AGE_DAYS" per hardware
    resolution, "-" without profile."""
    now = time.time() if now is None else now
    lines = ['max-age %d' % max_age_days(read_config())]
    for hw in NATIVE_DPI:
        created = profile_time(hw)
        lines.append('%d %s' % (hw, '-' if created is None else '%d' % ((now - created) // DAY)))
    return '\n'.join(lines)


def main():
    if sys.argv[1:] == ['--reminder-status']:
        print(reminder_status())
        return
    x, y, width, height = [int(v) for v in sys.argv[1:5]]
    mode = sys.argv[5]
    if mode not in ('Color', 'Gray', 'Lineart'):
        raise ValueError('Unsupported mode %r' % mode)
    lineart = mode == 'Lineart'
    gray = mode != 'Color'
    dpi = int(sys.argv[6]) if len(sys.argv) > 6 else HW_DPI
    depth = int(sys.argv[7]) if len(sys.argv) > 7 else (1 if lineart else 8)
    threshold = int(sys.argv[8]) if len(sys.argv) > 8 else 128
    valid_depth = depth == 1 if lineart else depth in (8, 16)
    if not valid_depth:
        raise ValueError('Invalid depth %d for %s' % (depth, mode))
    if not 0 <= threshold <= 255:
        raise ValueError('Invalid threshold %d' % threshold)
    bits = 16 if depth == 16 else 8  # Lineart is thresholded from 8 bit gray
    if dpi not in SUPPORTED_DPI:
        raise ValueError('Unsupported resolution %d dpi' % dpi)
    if not (0 <= x < VISIBLE and 0 <= y < PAGE_ROWS and
            1 <= width <= VISIBLE-x and 1 <= height <= PAGE_ROWS-y):
        raise ValueError('Invalid scan rectangle')
    hw = hardware_dpi(dpi)
    k = hw // HW_DPI  # 300 dpi grid -> hardware pixels
    profile = find_profile(hw)
    load_profile(profile, hw)  # validate before moving the head
    apply_geometry()
    try:
        remind_old_profile(profile, hw)
    except Exception:  # a reminder must never stop a scan
        logging.debug('Calibration age check failed', exc_info=True)
    signal.signal(signal.SIGINT, interrupted)
    # Local lock prevents another XSane session starting while cancellation parks.
    fd = os.open('/tmp/hp200-sane-%d.lock' % os.getuid(),
                 os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        scanner = Scanner()
        try:
            scanner.open()
            rows = (y + height) * k
            with tempfile.TemporaryDirectory(prefix='hp200-sane-', dir=temp_dir(rows, hw)) as tmp:
                raw = Path(tmp)/'frame.raw'
                scanner.capture(rows, raw, dpi=hw)
                crop = (y*k, rows, x*k, (x+width)*k)
                out_w, out_h = out_size(width, dpi), out_size(height, dpi)
                output = sys.stdout.buffer
                if dpi != hw:
                    # Software resolutions: small 300 dpi image, downscale at once.
                    image = decode(raw, rows, profile, hw, crop=crop, bits=bits)
                    if gray:
                        image = to_gray(image)
                    image = downscale(image, out_w, out_h)
                    strips = [image]
                else:
                    # Native resolutions: stream strips, a 2400 dpi page is GBs.
                    strips = decode_strips(raw, rows, profile, hw, crop=crop, bits=bits)
                    if gray:
                        strips = (to_gray(s) for s in strips)
                output.write(struct.pack('<4sIIII', b'SJ21', out_w, out_h, 1 if gray else 3, depth))
                output.flush()
                sent = 0
                for strip in strips:
                    if strip.shape[1] != out_w:
                        raise RuntimeError('Unexpected output width %r' % (strip.shape,))
                    if lineart:
                        strip = to_lineart(strip, threshold)
                    output.write(np.ascontiguousarray(strip).tobytes())
                    sent += strip.shape[0]
                if sent != out_h:
                    raise RuntimeError('Unexpected output height %d, expected %d' % (sent, out_h))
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
