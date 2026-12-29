#!/usr/bin/python3
"""Geometry check with the test chart of the settings window.

The chart has reference line A 12 mm below the top edge and line B 12 mm
right of the left edge; printers shift the page by a few millimetres. So the
sheet is scanned twice:

1. away from the scanner's corner (pushed against the opposite edges of the
   glass): the paper edges lie inside the image, and the scan shows how far
   lines A and B really are from them;
2. flush in the corner: where the lines appear now shows where the image
   starts relative to the paper edge. The difference becomes a correction
   of the device (top-mm/left-mm in /var/lib/hp200-sane/geometry.conf).

    hp200_geometry.py measure [--auto] [--edges] [--image FILE]
                                          scan 45 mm at 300 dpi, print
                                          "RESULT line_a_mm line_b_mm skew_deg"
                                          and "CORNER top left" (paper edges
                                          seen in the image, "-" if none);
                                          --edges (sheet away from the corner)
                                          also "EDGES top_mm left_mm paper_a_mm
                                          paper_b_mm"; --image saves the
                                          greyscale strip (numpy .npy); --auto
                                          tells by the paper edges whether the
                                          sheet lies in the corner or away from
                                          it: "PLACE corner|offset|partial"
    hp200_geometry.py save TOP LEFT       store the correction (as root, called
    hp200_geometry.py reset               by hp200-calibrate geometry ...)
    hp200_geometry.py status              print "top-mm X" and "left-mm Y"
"""
import argparse
import fcntl
import logging
import math
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))

# Chart layout in mm from the paper corner (drawn by hp200_settings.py).
LINE_A, LINE_B = 12.0, 12.0
LINE_WIDTH = 0.4
STRIP_MM = 45          # scanned height: line A and the clear part of line B
DPI = 300
A_COLUMNS = ((40, 95), (115, 165))   # line A is measured here (skew from both)
B_ROWS = (18, 30)                   # line B: mm below line A, nothing else there
SEARCH_MM = 30                      # lines are searched within this distance
MIN_CONTRAST = 0.25                 # darkness of a printed line above paper
MAX_SKEW = 0.5                      # degrees; more: sheet not placed flush
SKEW_COLUMNS = (60, 75, 90, 120, 140, 160)   # mm: narrow windows on line A
SKEW_WIDTH = 4                               # mm
# Paper edges (sheet away from the corner). The lid is a little darker than
# paper; at the top edge the scanner sees a bright seam, at the left edge a
# shadow: the edge is the steepest rise from lid to paper.
EDGE_COLUMNS = ((55, 95), (115, 165))   # top edge; nothing printed above A here
EDGE_SKIP_MM = 0.8                      # the image starts with a dark seam
EDGE_CLEAR_MM = 8.0                     # above A (triangle, corner text) or left of B
MIN_EDGE = 0.02                         # rise per pixel, white reference = 1



class ChartError(ValueError):
    """The chart was not found (wrong side, rotated, missing)."""


class SkewError(ChartError):
    """The sheet lies askew; angle in degrees."""

    def __init__(self, angle):
        super().__init__('sheet askew by %.2f degrees' % angle)
        self.angle = angle


class EdgeError(ChartError):
    """A paper edge was not found: the sheet lies in the corner."""


def smooth(profile):
    import numpy as np
    padded = np.pad(np.asarray(profile, np.float64), 2, mode='edge')
    return np.convolve(padded, np.array([1, 4, 6, 4, 1]) / 16, mode='valid')


def edge(profile, lo, hi):
    """Pixel boundary (0 = image start) of the steepest rise in
    profile[lo:hi] (linear brightness, white reference = 1)."""
    import numpy as np
    lo, hi = max(1, int(lo)), min(len(profile) - 1, int(hi))
    if hi - lo < 4:
        raise EdgeError('search window for the paper edge too small')
    rise = np.diff(smooth(profile))        # rise[i]: boundary i + 1
    seg = rise[lo - 1:hi - 1]
    i = int(seg.argmax())
    if seg[i] < MIN_EDGE:
        raise EdgeError('no paper edge found')
    delta = 0.0
    if 0 < i < len(seg) - 1:
        a, b, c = seg[i - 1], seg[i], seg[i + 1]
        if a - 2 * b + c < 0:
            delta = 0.5 * (a - c) / (a - 2 * b + c)
    return lo + i + delta


def peak(profile, lo, hi):
    """Sub-pixel centre of the strongest dark line in profile[lo:hi]."""
    import numpy as np
    lo, hi = max(0, int(lo)), min(len(profile), int(hi))
    seg = profile[lo:hi]
    if len(seg) < 9:
        raise ChartError('search window too small')
    i = int(seg.argmax())
    if seg[i] - np.median(seg) < MIN_CONTRAST:
        raise ChartError('no line found')
    a, b = max(0, i - 4), min(len(seg), i + 5)
    w = np.clip(seg[a:b] - np.median(seg), 0, None)
    return lo + float((w * np.arange(a, b)).sum() / w.sum())


def check_skew(d, px):
    """Line A in narrow windows: SkewError if the sheet lies askew by more
    than MAX_SKEW. Over the wide windows of analyse() a skewed line blurs
    and is not found at all."""
    import numpy as np
    points = []
    for x in SKEW_COLUMNS:
        cols = slice(int(x * px), int((x + SKEW_WIDTH) * px))
        try:
            points.append((x + SKEW_WIDTH / 2, peak(d[:, cols].mean(axis=1), EDGE_SKIP_MM * px, SEARCH_MM * px) / px))
        except ChartError:
            pass
    if len(points) < 3:
        return  # analyse() reports the chart as not found
    xs, ys = np.array(points).T
    slope = np.polyfit(xs, ys, 1)[0]
    angle = math.degrees(math.atan(slope))
    if abs(angle) > MAX_SKEW:
        raise SkewError(angle)


def analyse(gray, dpi=DPI):
    """(line A mm from the image top, line B mm from the image left, skew in
    degrees) of a greyscale uint8 image of the chart's top part."""
    import numpy as np
    px = dpi / 25.4
    d = 1 - gray.astype(np.float32) / 255
    check_skew(d, px)
    lo = EDGE_SKIP_MM * px   # below the dark seam at the image start
    ys = []
    for x0, x1 in A_COLUMNS:
        ys.append(peak(d[:, int(x0 * px):int(x1 * px)].mean(axis=1), lo, SEARCH_MM * px))
    ya = sum(ys) / 2
    centre = [(x0 + x1) / 2 for x0, x1 in A_COLUMNS]
    skew = math.degrees(math.atan2(ys[1] - ys[0], (centre[1] - centre[0]) * px))
    rows = d[int(ya + B_ROWS[0] * px):int(ya + B_ROWS[1] * px)]
    if rows.shape[0] < 9:
        raise ChartError('scan too short for line B')
    xb = peak(rows.mean(axis=0), 0, SEARCH_MM * px)
    # Pixel i covers i..i+1: its centre lies half a pixel into the image.
    return (ya + .5) / px, (xb + .5) / px, skew


def top_edge(gray, linear, dpi=DPI):
    """(paper edge at the top in mm from the image start, distance to the
    middle of line A in mm); EdgeError if no edge is in the image."""
    import numpy as np
    px = dpi / 25.4
    d = 1 - gray.astype(np.float32) / 255
    tops, dist = [], []
    for x0, x1 in EDGE_COLUMNS:
        cols = slice(int(x0 * px), int(x1 * px))
        centre = peak(d[:, cols].mean(axis=1), 0, SEARCH_MM * px) + .5
        top = edge(linear[:, cols].mean(axis=1), EDGE_SKIP_MM * px, centre - EDGE_CLEAR_MM * px)
        tops.append(top / px)
        dist.append((centre - top) / px)
    return float(sum(tops) / 2), float(sum(dist) / 2)


def left_edge(gray, linear, line_a, dpi=DPI):
    """(paper edge at the left in mm, distance to the middle of line B)."""
    import numpy as np
    px = dpi / 25.4
    d = 1 - gray.astype(np.float32) / 255
    ya = line_a * px
    rows = slice(int(ya + B_ROWS[0] * px), int(ya + B_ROWS[1] * px))
    centre = peak(d[rows].mean(axis=0), 0, SEARCH_MM * px) + .5
    left = edge(linear[rows].mean(axis=0), EDGE_SKIP_MM * px, centre - EDGE_CLEAR_MM * px / 2)
    return float(left / px), float((centre - left) / px)


def analyse_edges(gray, linear, dpi=DPI):
    """Sheet away from the corner: dict with the lines (as analyse()), the
    paper edges (mm from the image start) and the distances paper edge ->
    middle of line A/B on the sheet. linear: brightness of the same image
    without clipping (white reference = 1)."""
    line_a, line_b, skew = analyse(gray, dpi)
    edge_top, paper_a = top_edge(gray, linear, dpi)
    edge_left, paper_b = left_edge(gray, linear, line_a, dpi)
    return {'line_a': line_a, 'line_b': line_b, 'skew': skew, 'edge_top': edge_top,
            'edge_left': edge_left, 'paper_a': paper_a, 'paper_b': paper_b}


def corner_edges(gray, linear, line_a, dpi=DPI):
    """Sheet in the corner: paper edges that can be seen in the image (mm,
    None if not). An edge there means the sheet is not flush in the corner."""
    found = []
    for find in (lambda: top_edge(gray, linear, dpi), lambda: left_edge(gray, linear, line_a, dpi)):
        try:
            found.append(find()[0])
        except EdgeError:
            found.append(None)
    return tuple(found)


def linear_green(raw, rows, profile, dpi=DPI):
    """Green channel of a raw frame, dark/white corrected, not clipped."""
    import numpy as np
    from scanjet200 import X_OFFSET, load_profile, raw_planes, rgb_rows, visible
    o, v = X_OFFSET[dpi], visible(dpi)
    white, dark = load_profile(profile, dpi)
    green = rgb_rows(raw_planes(raw, rows, dpi), 0, rows)[:, o:o + v, 1].astype(np.float32)
    return (green - dark[o:o + v, 1]) / np.maximum(1, white[o:o + v, 1] - dark[o:o + v, 1])


def deviation(line_a, line_b, paper_a, paper_b):
    """How far the image start lies inside the paper (positive: a strip of
    the sheet is missing; negative: area beyond the paper edge is scanned)."""
    return paper_a - line_a, paper_b - line_b


def corrected(current, dev):
    """New (top, left) correction so the image starts at the paper edge."""
    import scanjet200
    low, high = scanjet200.geometry_range()
    top = current[0] - dev[0]
    left = current[1] - dev[1]
    limit = scanjet200.GEOMETRY_LIMIT_MM
    return (round(max(-limit, min(limit, top)), 2), round(max(low, min(high, left)), 2))


def placement(gray, linear, dpi=DPI):
    """How the sheet lies, from the paper edges in the image: ('corner', None)
    when none is seen, ('offset', analyse_edges()) when both are, else
    ('partial', (top, left)) with the edges seen (mm or None)."""
    line_a, line_b, skew = analyse(gray, dpi)
    top, left = corner_edges(gray, linear, line_a, dpi)
    if top is None and left is None:
        return 'corner', None
    if top is not None and left is not None:
        return 'offset', analyse_edges(gray, linear, dpi)
    return 'partial', (top, left)


def measure(progress=None, edges=False, image=None, auto=False):
    """Scan the chart's top STRIP_MM at 300 dpi with the current correction;
    progress(received, expected) while the image arrives. Returns analyse()
    plus corner_edges() (sheet in the corner) or, with edges,
    analyse_edges(); image: path for the greyscale strip."""
    import numpy as np
    import sane_bridge as bridge
    from scanjet200 import Scanner, decode
    rows = int(round(STRIP_MM * DPI / 25.4))
    try:
        profile = bridge.find_profile(DPI)
    except RuntimeError:
        if edges:
            raise  # the edges need the calibrated brightness
        profile = None  # the lines are found without a profile, too
    bridge.apply_geometry()
    fd = os.open('/tmp/hp200-sane-%d.lock' % os.getuid(), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        scanner = Scanner()
        scanner.open()
        try:
            with tempfile.TemporaryDirectory(prefix='hp200-geometry-') as tmp:
                raw = Path(tmp) / 'frame.raw'
                scanner.capture(rows, raw, dpi=DPI, progress=progress)
                rgb = decode(raw, rows, profile, DPI)
                linear = linear_green(raw, rows, profile) if profile is not None else None
        finally:
            scanner.close()
    gray = np.asarray(rgb, dtype=np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    gray = gray.clip(0, 255).astype(np.uint8)
    if image is not None:
        np.save(str(image), gray)
    if auto:
        if linear is None:
            raise RuntimeError('No calibration profile for 300 dpi')
        return analyse(gray), placement(gray, linear)
    if edges:
        return analyse_edges(gray, linear)
    result = analyse(gray)
    return result, (corner_edges(gray, linear, result[0]) if linear is not None else (None, None))


def save(directory, top, left):
    """Write geometry.conf atomically; (0, 0) removes it."""
    import scanjet200
    scanjet200.set_geometry(top, left)  # validates the range
    scanjet200.set_geometry(0, 0)
    path = Path(directory) / 'geometry.conf'
    if abs(top) < 0.005 and abs(left) < 0.005:
        if path.exists():
            path.unlink()
        return path
    tmp = path.with_suffix('.tmp')
    tmp.write_text('# HP Scanjet 200/300: image start of this device, measured with the test chart\n'
                   '# of the menu entry "HP Scanjet 200/300" (positive: further into the sheet).\n'
                   'top-mm %.2f\nleft-mm %.2f\n' % (top, left))
    tmp.chmod(0o644)
    os.replace(str(tmp), str(path))
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=['measure', 'save', 'reset', 'status'])
    parser.add_argument('values', nargs='*', type=float, help='TOP LEFT in mm (save)')
    parser.add_argument('--dir', default='/var/lib/hp200-sane', help='where geometry.conf is stored')
    parser.add_argument('--edges', action='store_true', help='sheet away from the corner: measure the paper edges')
    parser.add_argument('--auto', action='store_true',
                        help='find out how the sheet lies; prints "PLACE corner|offset|partial" as well')
    parser.add_argument('--image', help='save the greyscale strip here (numpy .npy)')
    # Values after "--" are split off by hand: before Python 3.13, argparse
    # does not hand them to a positional that already matched nothing.
    argv = list(sys.argv[1:] if argv is None else argv)
    tail = []
    if '--' in argv:
        tail = argv[argv.index('--') + 1:]
        argv = argv[:argv.index('--')]
    args = parser.parse_args(argv)
    try:
        args.values += [float(v) for v in tail]
    except ValueError:
        parser.error('TOP LEFT must be numbers')
    logging.basicConfig(level=logging.WARNING, format='%(message)s')
    if args.command == 'measure':
        shown = [-1]

        def progress(received, expected):
            percent = received * 100 // max(1, expected)
            if percent != shown[0]:
                shown[0] = percent
                print('PROGRESS %d 100' % percent, flush=True)

        result = measure(progress, args.edges, args.image, args.auto)
        if args.auto:
            lines, (place, detail) = result
            print('RESULT %.3f %.3f %.3f' % lines)
            print('PLACE ' + place)
            if place == 'offset':
                print('EDGES %.3f %.3f %.3f %.3f' % (detail['edge_top'], detail['edge_left'],
                                                    detail['paper_a'], detail['paper_b']))
            elif place == 'partial':
                print('CORNER ' + ' '.join('-' if v is None else '%.3f' % v for v in detail))
        elif args.edges:
            print('RESULT %.3f %.3f %.3f' % (result['line_a'], result['line_b'], result['skew']))
            print('EDGES %.3f %.3f %.3f %.3f' % (result['edge_top'], result['edge_left'],
                                                result['paper_a'], result['paper_b']))
        else:
            lines, seen = result
            print('RESULT %.3f %.3f %.3f' % lines)
            print('CORNER ' + ' '.join('-' if v is None else '%.3f' % v for v in seen))
    elif args.command == 'status':
        import sane_bridge as bridge
        top, left = bridge.read_geometry()
        print('top-mm %.2f\nleft-mm %.2f' % (top, left))
    else:
        values = args.values if args.command == 'save' else [0.0, 0.0]
        if len(values) != 2:
            parser.error('save needs TOP and LEFT in mm')
        save(args.dir, *values)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except SkewError as error:
        print('SKEW %.3f' % error.angle)
        sys.exit(5)
    except EdgeError as error:
        print('EDGE %s' % error, file=sys.stderr)
        sys.exit(4)
    except ChartError as error:
        print('CHART %s' % error, file=sys.stderr)
        sys.exit(3)
