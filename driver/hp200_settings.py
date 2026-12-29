#!/usr/bin/python3
"""HP Scanjet 200/300 settings window (menu entry "HP Scanjet 200/300").

Tabs: calibration (age of the profiles, calibrate selected resolutions through
pkexec hp200-calibrate), reminder (after how many days scanning suggests to
calibrate again, stored for the user) and info.

    hp200_settings.py [--bindir DIR] [300|600|1200|2400|all|reminder]

Qt through PySide6, otherwise PyQt6. Without either, the dialogs of
hp200-calibrate-gui (kdialog/zenity) are started instead. Texts come from
lang/<code>.sh like those of the shell scripts.
"""
import html
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sane_bridge as bridge  # noqa: E402  (texts, profiles, settings)

PROJECT = 'https://github.com/Paderman/hp-scanjet200-sane'
USB_IDS = (('03f0', '1c05'), ('03f0', '1d05'))  # Scanjet 200, Scanjet 300
REMINDER_DAYS = (90, 180, 365, 0)
# Where hp200-calibrate writes the profiles.
PROFILE_DIR = '/var/lib/hp200-sane'
# Rough duration of the calibration per resolution (text keys).
DURATION = {300: 'time_one', 600: 'time_one', 1200: 'time_one', 2400: 'time_2400'}
# Exit codes of pkexec: password dialog cancelled / not authorised.
NOT_AUTHORISED = (126, 127)


def msg(key, *args):
    return bridge.msg(key, *args)


def version():
    """Version of the installation (VERSION next to this file or in the source tree)."""
    here = Path(__file__).resolve().parent
    for path in (here / 'VERSION', here.parent / 'VERSION'):
        if path.is_file():
            return path.read_text().strip()
    return '?'


def scanner_connected(root='/sys/bus/usb/devices'):
    """True if an HP Scanjet 200/300 is on USB (sysfs, no USB access needed)."""
    for device in Path(root).glob('*'):
        try:
            ids = ((device / 'idVendor').read_text().strip(), (device / 'idProduct').read_text().strip())
        except OSError:
            continue
        if ids in USB_IDS:
            return True
    return False


def reminder_label(days):
    texts = bridge.texts()
    key = 'every_%d' % days
    return texts[key] if key in texts else msg('every_days', days)


def profile_rows(now=None):
    """(dpi, created or None, age in days or None, state key) per hardware resolution."""
    now = time.time() if now is None else now
    limit = bridge.max_age_days(bridge.read_config())
    rows = []
    for hw in bridge.NATIVE_DPI:
        created = bridge.profile_time(hw)
        if created is None:
            rows.append((hw, None, None, 'ui_state_missing'))
            continue
        age = int((now - created) // bridge.DAY)
        rows.append((hw, created, age, 'ui_state_old' if limit and age > limit else 'ui_state_ok'))
    return rows


def preselected(rows, choice):
    """Resolutions checked at the start: the argument, else missing or old profiles."""
    if choice == 'all':
        return {300, 600, 1200}
    if choice and choice.isdigit():
        return {int(choice)}
    return {hw for hw, _, _, state in rows if state != 'ui_state_ok'}


def calibrate_command(bindir, dpis):
    """pkexec call of hp200-calibrate; --progress prints PROGRESS lines."""
    return ['pkexec', os.path.join(bindir, 'hp200-calibrate'), '--yes', '--progress',
            '--lang=' + bridge.lang_code()] + [str(d) for d in sorted(dpis)]


def parse_progress(line):
    """'PROGRESS done total [dpi]' -> (percent, dpi or None); other lines -> None."""
    fields = line.split()
    if len(fields) < 3 or fields[0] != 'PROGRESS':
        return None
    try:
        done, total = int(fields[1]), int(fields[2])
    except ValueError:
        return None
    return done * 100 // max(1, total), (fields[3] if len(fields) > 3 else None)


GEO_NO_NEED_MM = 0.2   # the paper edges are found to about 0.1 mm
GEO_REPORT = {'ok': ('\u2714', '#2e9d48'), 'warn': ('\u26a0', '#e07b00'), 'error': ('\u2716', '#d9534f')}
GEO_EXACT_MM = 0.05


def geometry_texts(dev, fmt):
    """Result lines for a deviation (top, left) in mm; fmt formats a number."""
    keys = (('geo_top_exact', 'geo_top_cut', 'geo_top_extra'),
            ('geo_left_exact', 'geo_left_cut', 'geo_left_extra'))
    lines = []
    for value, (exact, cut, extra) in zip(dev, keys):
        if abs(value) < GEO_EXACT_MM:
            lines.append(msg(exact))
        elif value > 0:
            lines.append(msg(cut, fmt(value)))
        else:
            lines.append(msg(extra, fmt(-value)))
    return lines


FIGURE_W, FIGURE_H = 100.0, 74.0   # figure units; the drawing scales to its rect


def draw_figure(qt, painter, rect, kind, dpi, caption_color='#202020'):
    """Sketch how to place the sheet: away from the corner (kind 'offset') or
    flush in it ('place'), into rect; dpi of the device (fonts are sized in points).
    The caption below the sketch lies on the background of the device: dark
    on paper, the text colour of the colour scheme in the window."""
    QtCore, QtGui, QtWidgets = qt
    Qt = QtCore.Qt
    k = min(rect.width() / FIGURE_W, rect.height() / FIGURE_H)
    ox, oy = rect.x() + (rect.width() - FIGURE_W * k) / 2, rect.y()

    def pt(x, y):
        return QtCore.QPointF(ox + x * k, oy + y * k)

    def box(x, y, w, h):
        return QtCore.QRectF(ox + x * k, oy + y * k, w * k, h * k)

    def pen(color, width, style=Qt.PenStyle.SolidLine):
        p = QtGui.QPen(QtGui.QColor(color))
        p.setWidthF(width * k)
        p.setStyle(style)
        p.setCapStyle(Qt.PenCapStyle.FlatCap)
        return p

    def label(x, y, w, h, value, size=4.2, bold=False, color='#202020', align=None):
        font = QtGui.QFont('Sans')
        font.setPointSizeF(max(1.0, size * k * 72 / dpi))
        font.setBold(bold)
        painter.setFont(font)
        painter.setPen(QtGui.QColor(color))
        flags = int(align if align is not None else (Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter))
        painter.drawText(box(x, y, w, h), flags | int(Qt.TextFlag.TextWordWrap), value)

    def arrow(x0, y0, x1, y1, color, both=True):
        """Dimension line with arrow heads at both ends (or only at x1/y1)."""
        import math
        painter.setPen(pen(color, 0.6))
        painter.drawLine(pt(x0, y0), pt(x1, y1))
        angle = math.atan2(y1 - y0, x1 - x0)
        painter.setBrush(QtGui.QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        heads = (((x0, y0), angle + math.pi), ((x1, y1), angle)) if both else (((x1, y1), angle),)
        for (x, y), a in heads:
            head = [pt(x, y)]
            for side in (-0.45, 0.45):
                head.append(pt(x - 3.2 * math.cos(a + side), y - 3.2 * math.sin(a + side)))
            painter.drawPolygon(QtGui.QPolygonF(head))

    blue = '#1d63c4'
    painter.save()
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    # Scanner from above, the corner (stops) top left; the sheet face down.
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QtGui.QColor('#5a5a5a'))
    painter.drawRoundedRect(box(0, 0, 100, 60), 4 * k, 4 * k)           # scanner
    painter.fillRect(box(8, 8, 86, 46), QtGui.QColor('#bcd3e0'))        # glass
    painter.setBrush(QtGui.QColor('#f2c94c'))
    painter.drawPolygon(QtGui.QPolygonF([pt(2, 2), pt(8, 2), pt(8, 8), pt(2, 8)]))
    label(10, 0.5, 60, 7, msg('geo_fig_corner'), 3.8, True, 'white')
    sx, sy, sh = (8, 8, 46) if kind == 'place' else (32, 11, 43)
    painter.setPen(pen('#808080', 0.3))
    painter.setBrush(QtGui.QColor('white'))
    painter.drawRect(box(sx, sy, 62, sh))                               # sheet
    painter.setPen(pen('#404040', 0.5, Qt.PenStyle.DashLine))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPolygon(QtGui.QPolygonF([pt(sx + 2, sy + 2), pt(sx + 8, sy + 2), pt(sx + 2, sy + 8)]))
    painter.setPen(pen('#9a9a9a', 0.6, Qt.PenStyle.DashLine))
    painter.drawLine(pt(sx + 12, sy + 12), pt(sx + 62, sy + 12))           # line A, printed below
    painter.drawLine(pt(sx + 12, sy + 12), pt(sx + 12, sy + sh))           # line B
    if kind == 'place':
        label(24, 26, 44, 22, msg('geo_fig_face_down'), 3.8, False, '#303030',
              Qt.AlignmentFlag.AlignCenter)
        caption = msg('geo_fig_place')
    else:
        arrow(sx + 30, sy + 26, sx + 56, sy + 26, blue, False)              # pushed to the right
        arrow(sx + 30, sy + 26, sx + 30, sy + 40, blue, False)              # and down
        painter.setPen(pen('#e07b00', 0.8))
        hatch = QtGui.QBrush(QtGui.QColor('#e07b00'), Qt.BrushStyle.BDiagPattern)
        hatch.setTransform(QtGui.QTransform.fromScale(max(1.0, k / 2.5), max(1.0, k / 2.5)))
        painter.setBrush(hatch)
        painter.drawRect(box(8, 8, sx - 8, 46))                             # gaps at the stops
        painter.drawRect(box(sx, 8, 62, sy - 8))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QtGui.QColor(255, 255, 255, 230))
        painter.drawRoundedRect(box(10, 27.5, sx - 12, 7), 1.5 * k, 1.5 * k)
        label(9, 26, sx - 10, 10, msg('geo_fig_gap'), 3.6, True, '#e07b00',
              Qt.AlignmentFlag.AlignCenter)
        caption = msg('geo_fig_offset')
    label(0, 61, 100, 13, caption, 4, False, caption_color,
          Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
    painter.restore()


PICTURE_COLUMNS_MM = (62, 80)    # line A: clear of the corner text and labels
PICTURE_ROWS_MM = (19, 29)       # line B: mm below line A, as hp200_geometry.B_ROWS


def geometry_picture(qt, gray, axis, start_mm, line_mm, line_a_mm, start_text, value_text,  # noqa: C901
                     gap_mm=0.0, dpi=300, size=None, height=120):
    """Part of a measured strip as QPixmap: from the paper edge (or the image
    start) to the middle of line A (axis 'a') or B ('b'), with both marked
    and the distance written on it. gray: uint8 array of the strip; gap_mm:
    hatched area beyond the paper (image start to paper edge); size: longer
    side of the picture in pixels, else height (thumbnails of equal height)."""
    import numpy as np
    QtCore, QtGui, QtWidgets = qt
    Qt = QtCore.Qt
    px = dpi / 25.4
    if axis == 'a':
        x0, x1 = (int(v * px) for v in PICTURE_COLUMNS_MM)
        y0, y1 = 0, min(gray.shape[0], int((line_mm + 3) * px))
    else:
        y0 = int((line_a_mm + PICTURE_ROWS_MM[0]) * px)
        y1 = min(gray.shape[0], int((line_a_mm + PICTURE_ROWS_MM[1]) * px))
        x0, x1 = 0, min(gray.shape[1], int((line_mm + 4) * px))
    crop = gray[y0:y1, x0:x1].astype(np.float32)
    # More contrast: the lid is only a little darker than the paper.
    crop = np.ascontiguousarray(((crop - 190) / 65).clip(0, 1) * 255, dtype=np.uint8)
    h, w = crop.shape
    image = QtGui.QImage(crop.tobytes(), w, h, w, QtGui.QImage.Format.Format_Grayscale8).copy()
    if size:
        k = size / max(w, h)
    else:
        k = min(height / h, 2.4 * height / w)
    big = max(1.0, k * max(w, h) / 300)   # lines and text grow with the picture
    pixmap = QtGui.QPixmap.fromImage(image.convertToFormat(QtGui.QImage.Format.Format_RGB32)).scaled(
        round(w * k), round(h * k), Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation)
    W, H = pixmap.width(), pixmap.height()
    painter = QtGui.QPainter(pixmap)
    try:
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        orange, blue = QtGui.QColor('#e07b00'), QtGui.QColor('#1d63c4')
        font = painter.font()
        font.setPointSizeF(7.5 * big ** 0.6)
        painter.setFont(font)
        start = ((start_mm * px) - (y0 if axis == 'a' else x0)) * k
        line = ((line_mm * px) - (y0 if axis == 'a' else x0)) * k
        mid = (W if axis == 'a' else H) * 0.5
        gap = gap_mm * px * k          # y0 resp. x0 is 0: the image start
        if gap > 0:
            area = QtCore.QRectF(0, 0, W, gap) if axis == 'a' else QtCore.QRectF(0, 0, gap, H)
            painter.fillRect(area, QtGui.QColor(224, 123, 0, 45))
            hatch = QtGui.QBrush(orange, Qt.BrushStyle.BDiagPattern)
            hatch.setTransform(QtGui.QTransform.fromScale(big, big))
            painter.fillRect(area, hatch)

        def p(along, across):
            return QtCore.QPointF(across, along) if axis == 'a' else QtCore.QPointF(along, across)

        for pos, color, style in ((start, orange, Qt.PenStyle.DashLine), (line, blue, Qt.PenStyle.SolidLine)):
            pen = QtGui.QPen(color, 1.5 * big, style)
            painter.setPen(pen)
            painter.drawLine(p(pos, 0), p(pos, W if axis == 'a' else H))
        painter.setPen(QtGui.QPen(blue, 1.5 * big))
        painter.drawLine(p(start, mid), p(line, mid))
        for pos, sign in ((start, 1), (line, -1)):
            painter.drawLine(p(pos, mid), p(pos + sign * 6 * big, mid - 4 * big))
            painter.drawLine(p(pos, mid), p(pos + sign * 6 * big, mid + 4 * big))

        def tag(point, value, color, align):
            metrics = QtGui.QFontMetricsF(painter.font())
            rect = metrics.boundingRect(value).adjusted(-3, -1, 3, 1)
            if align == 'right':
                rect.moveTopLeft(point)
            else:
                rect.moveCenter(point)
            rect.moveLeft(max(1, min(W - rect.width() - 1, rect.left())))
            rect.moveTop(max(1, min(H - rect.height() - 1, rect.top())))
            painter.fillRect(rect, QtGui.QColor(255, 255, 255, 220))
            painter.setPen(color)
            painter.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), value)

        # The letter of the line, as on the chart.
        bold = QtGui.QFont(painter.font())
        bold.setBold(True)
        bold.setPointSizeF(painter.font().pointSizeF() * 1.4)
        painter.save()
        painter.setFont(bold)
        letter = QtGui.QFontMetricsF(bold).boundingRect('A')
        if axis == 'a':
            spot = QtCore.QPointF(W - letter.width() - 6 * big, line - 4 * big - letter.height())
        else:
            spot = QtCore.QPointF(line + 8 * big, H - letter.height() - 6 * big)
        box = QtCore.QRectF(spot, letter.size()).adjusted(-2, -1, 2, 1)
        painter.fillRect(box, QtGui.QColor(255, 255, 255, 220))
        painter.setPen(QtGui.QColor('black'))
        painter.drawText(box, int(Qt.AlignmentFlag.AlignCenter), axis.upper())
        painter.restore()
        centre = (start + line) / 2
        if axis == 'a':
            tag(QtCore.QPointF(mid + 6 * big, centre - 8 * big), value_text, blue, 'right')
            tag(QtCore.QPointF(4, start + 3 * big), start_text, orange, 'right')
        else:
            tag(QtCore.QPointF(centre, mid + 12 * big), value_text, blue, 'centre')
            tag(QtCore.QPointF(start + 3 * big, 3), start_text, orange, 'right')
    finally:
        painter.end()
    return pixmap


def figure_widget(qt, kind):
    """The sketch as a widget for the window."""
    QtCore, QtGui, QtWidgets = qt

    class Figure(QtWidgets.QWidget):
        def __init__(self):
            super().__init__()
            self.setMinimumSize(220, int(220 * FIGURE_H / FIGURE_W))
            self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Preferred, QtWidgets.QSizePolicy.Policy.Fixed)

        def paintEvent(self, event):
            painter = QtGui.QPainter(self)
            try:
                draw_figure(qt, painter, QtCore.QRectF(self.rect()), kind, self.logicalDpiY(),
                            self.palette().color(QtGui.QPalette.ColorRole.WindowText))
            finally:
                painter.end()

    return Figure()


def draw_chart(qt, device):
    """The geometry test chart on a paint device (printer or PDF) whose
    origin is the paper corner. Layout constants: hp200_geometry.py."""
    import hp200_geometry as geo
    QtCore, QtGui, QtWidgets = qt
    scale = device.logicalDpiX() / 25.4

    def mm(*values):
        return [v * scale for v in values]

    painter = QtGui.QPainter(device)
    try:
        black = QtGui.QColor(0, 0, 0)
        pen = QtGui.QPen(black)
        pen.setWidthF(geo.LINE_WIDTH * scale)
        pen.setCapStyle(QtCore.Qt.PenCapStyle.FlatCap)
        painter.setPen(pen)
        a, b = geo.LINE_A, geo.LINE_B
        painter.drawLine(QtCore.QLineF(*mm(b - geo.LINE_WIDTH / 2, a, 198, a)))
        painter.drawLine(QtCore.QLineF(*mm(b, a - geo.LINE_WIDTH / 2, b, 285)))
        # Triangle in the corner that goes into the scanner's corner.
        corner = QtGui.QPolygonF([QtCore.QPointF(*mm(5, 5)), QtCore.QPointF(*mm(10.5, 5)),
                                  QtCore.QPointF(*mm(5, 10.5))])
        painter.setBrush(black)
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.drawPolygon(corner)
        painter.setPen(black)

        def text(x, y, value, size=10, bold=False, width=170):
            font = QtGui.QFont('Sans')
            font.setPointSizeF(size)
            font.setBold(bold)
            painter.setFont(font)
            rect = QtCore.QRectF(*mm(x, y, width, 60))
            flags = int(QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignTop) | \
                int(QtCore.Qt.TextFlag.TextWordWrap)
            bound = painter.boundingRect(rect, flags, value)
            painter.drawText(rect, flags, value)
            return y + bound.height() / scale

        # Labels outside the areas the lines are measured in (columns 40-95
        # and 115-165 mm for A, rows 30-42 mm left of 30 mm for B).
        text(98, a - 5.5, 'A', 9, True, 12)
        text(b + 1.5, 150, 'B', 9, True, 10)
        text(13, 5.2, msg('chart_corner'), 7, False, 26)
        y = text(22, 70, msg('chart_title'), 15, True)
        y = text(22, y + 6, msg('chart_print'))
        y = text(22, y + 5, msg('chart_step1'))
        y = text(22, y + 4, msg('chart_step2'))
        y = text(22, y + 4, msg('chart_ruler'))
        # The sketches below the text (outside the measured top strip).
        for x, kind in ((22, 'place'), (112, 'offset')):
            draw_figure(qt, painter, QtCore.QRectF(*mm(x, y + 12, 80, 80 * FIGURE_H / FIGURE_W)),
                        kind, device.logicalDpiY())
        text(22, 280, 'hp200-sane %s' % version(), 7)
    finally:
        painter.end()


def load_print_support():
    """QtPrintSupport of the same binding, None without it."""
    try:
        from PySide6 import QtPrintSupport
    except ImportError:
        try:
            from PyQt6 import QtPrintSupport
        except ImportError:
            return None
    return QtPrintSupport


def load_qt():
    """(QtCore, QtGui, QtWidgets) of PySide6 or PyQt6; None without Qt."""
    try:
        from PySide6 import QtCore, QtGui, QtWidgets
    except ImportError:
        try:
            from PyQt6 import QtCore, QtGui, QtWidgets
        except ImportError:
            return None
    return QtCore, QtGui, QtWidgets


def build_window(qt, bindir, choice=None):
    """The main window; returned so tests can inspect it without showing it."""
    QtCore, QtGui, QtWidgets = qt
    Qt = QtCore.Qt

    class Thumbnail(QtWidgets.QLabel):
        """Picture that opens a large view when clicked."""
        def __init__(self, clicked):
            super().__init__()
            self.clicked = clicked

        def mousePressEvent(self, event):
            if event.button() == Qt.MouseButton.LeftButton:
                self.clicked()

    class Window(QtWidgets.QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle(msg('ui_window_title'))
            self.setWindowIcon(QtGui.QIcon.fromTheme('scanner'))
            self.process = None
            self.output = []
            self.tabs = QtWidgets.QTabWidget()
            self.tabs.addTab(self.calibration_tab(), msg('ui_tab_calibration'))
            self.geo_process = None
            self.geo_result = None
            self.geo_paper = None       # (A, B) on the sheet, from the scan away from the corner
            self.geo_mode = None
            import tempfile
            self.geo_tmp = tempfile.TemporaryDirectory(prefix='hp200-settings-')
            self.tabs.addTab(self.reminder_tab(), msg('ui_tab_reminder'))
            self.tabs.addTab(self.geometry_tab(), msg('ui_tab_geometry'))
            self.tabs.addTab(self.info_tab(), msg('ui_tab_info'))
            close = QtWidgets.QPushButton(msg('close'))
            close.clicked.connect(self.close)
            bottom = QtWidgets.QHBoxLayout()
            bottom.addStretch()
            bottom.addWidget(close)
            layout = QtWidgets.QVBoxLayout(self)
            layout.addWidget(self.tabs)
            layout.addLayout(bottom)
            self.refresh(preselected(profile_rows(), choice))
            if choice == 'reminder':
                self.tabs.setCurrentIndex(1)
            elif choice == 'geometry':
                self.tabs.setCurrentIndex(2)
            self.resize(860, 790)

        # --- Calibration tab ---------------------------------------------
        def calibration_tab(self):
            page = QtWidgets.QWidget()
            intro = QtWidgets.QLabel(msg('ui_cal_intro'))
            intro.setWordWrap(True)
            self.table = QtWidgets.QTreeWidget()
            self.table.setRootIsDecorated(False)
            self.table.setHeaderLabels([msg('ui_col_resolution'), msg('ui_col_date'), msg('ui_col_age'),
                                        msg('ui_col_state'), msg('ui_col_time')])
            self.table.itemChanged.connect(self.update_button)
            self.status = QtWidgets.QLabel()
            self.status.setWordWrap(True)
            self.progress = QtWidgets.QProgressBar()
            self.progress.setRange(0, 100)
            self.progress.hide()
            self.start = QtWidgets.QPushButton(QtGui.QIcon.fromTheme('scanner'), msg('ui_calibrate'))
            self.start.clicked.connect(self.calibrate)
            buttons = QtWidgets.QHBoxLayout()
            buttons.addWidget(self.status, 1)
            buttons.addWidget(self.start)
            layout = QtWidgets.QVBoxLayout(page)
            layout.addWidget(intro)
            layout.addWidget(self.table, 1)
            layout.addWidget(self.progress)
            layout.addLayout(buttons)
            return page

        def refresh(self, checked=None):
            """Fill the table; keep the check marks unless new ones are given."""
            if checked is None:
                checked = self.selected()
            self.table.blockSignals(True)
            self.table.clear()
            for hw, created, age, state in profile_rows():
                name = msg('choice_300') if hw == 300 else msg('ui_dpi', hw)
                date = (QtCore.QLocale.system().toString(QtCore.QDateTime.fromSecsSinceEpoch(int(created)).date(),
                                                         QtCore.QLocale.FormatType.ShortFormat)
                        if created else '–')
                item = QtWidgets.QTreeWidgetItem([
                    name, date, bridge.days_text(age) if age is not None else '–', msg(state),
                    msg(DURATION[hw])])
                item.setData(0, Qt.ItemDataRole.UserRole, hw)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(0, Qt.CheckState.Checked if hw in checked else Qt.CheckState.Unchecked)
                icon = {'ui_state_ok': 'emblem-ok-symbolic', 'ui_state_old': 'dialog-warning',
                        'ui_state_missing': 'dialog-error'}[state]
                item.setIcon(3, QtGui.QIcon.fromTheme(icon))
                self.table.addTopLevelItem(item)
            for column in range(5):
                self.table.resizeColumnToContents(column)
            self.table.blockSignals(False)
            self.update_button()

        def selected(self):
            items = [self.table.topLevelItem(i) for i in range(self.table.topLevelItemCount())]
            return {item.data(0, Qt.ItemDataRole.UserRole) for item in items
                    if item.checkState(0) == Qt.CheckState.Checked}

        def update_button(self, *args):
            running = self.process is not None
            self.start.setEnabled(bool(self.selected()) and not running)
            self.table.setEnabled(not running)
            if not running:
                self.status.setText('' if self.selected() else msg('ui_select_hint'))

        def calibrate(self):
            dpis = self.selected()
            if not dpis or self.process is not None:
                return
            command = calibrate_command(bindir, dpis)
            self.output = []
            self.process = QtCore.QProcess(self)
            self.process.setProcessChannelMode(QtCore.QProcess.ProcessChannelMode.MergedChannels)
            self.process.readyReadStandardOutput.connect(self.read_output)
            self.process.finished.connect(self.finished)
            self.progress.setValue(0)
            self.progress.show()
            self.status.setText(msg('waiting'))
            self.update_button()
            self.process.start(command[0], command[1:])

        def read_output(self):
            data = bytes(self.process.readAllStandardOutput()).decode('utf-8', 'replace')
            for line in data.splitlines():
                progress = parse_progress(line)
                if progress is None:
                    if line.strip():
                        self.output.append(line)
                    continue
                percent, dpi = progress
                self.progress.setValue(percent)
                if dpi:
                    self.status.setText(msg('progress', dpi))

        def finished(self, code, *status):
            self.read_output()
            self.process = None
            self.progress.hide()
            lines = [l for l in self.output if not l.startswith('INFO')]
            if code == 0:
                self.status.setText(lines[-1] if lines else '')
            elif code in NOT_AUTHORISED:
                self.status.setText(msg('ui_cancelled'))
            else:
                self.status.setText('')
                QtWidgets.QMessageBox.critical(self, msg('ui_window_title'),
                                               msg('failed') + '\n\n' + '\n'.join(lines[-8:]))
            self.refresh(set() if code == 0 else None)
            if code == 0:  # refresh() clears the status text for an empty selection
                self.status.setText(lines[-1] if lines else '')

        def closeEvent(self, event):
            if self.process is not None or self.geo_process is not None:
                QtWidgets.QMessageBox.information(self, msg('ui_window_title'), msg('ui_wait_close'))
                event.ignore()
            else:
                event.accept()

        # --- Reminder tab -------------------------------------------------
        def reminder_tab(self):
            page = QtWidgets.QWidget()
            intro = QtWidgets.QLabel(msg('ui_reminder_intro'))
            intro.setWordWrap(True)
            group = QtWidgets.QGroupBox(msg('reminder_question').split('\n')[0])
            box = QtWidgets.QVBoxLayout(group)
            current = bridge.max_age_days(bridge.read_config())
            days = list(REMINDER_DAYS) + ([current] if current not in REMINDER_DAYS else [])
            self.reminder_buttons = {}
            for d in days:
                button = QtWidgets.QRadioButton(reminder_label(d))
                button.setChecked(d == current)
                button.toggled.connect(lambda on, d=d: on and self.save_reminder(d))
                box.addWidget(button)
                self.reminder_buttons[d] = button
            self.reminder_status = QtWidgets.QLabel()
            scope = QtWidgets.QLabel(msg('ui_reminder_scope', bridge.user_config(), bridge.CONFIG))
            scope.setWordWrap(True)
            scope.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout = QtWidgets.QVBoxLayout(page)
            layout.addWidget(intro)
            layout.addWidget(group)
            layout.addWidget(self.reminder_status)
            layout.addStretch()
            layout.addWidget(scope)
            return page

        def save_reminder(self, days):
            try:
                bridge.save_user_max_age(days)
            except OSError as error:
                self.reminder_status.setText(str(error))
                return
            self.reminder_status.setText(msg('reminder_saved', reminder_label(days)))
            self.refresh()  # the state column depends on the reminder time

        # --- Geometry tab --------------------------------------------------
        def number(self, value, digits=2):
            # Numbers like the texts (a German text gets a decimal comma).
            return QtCore.QLocale(bridge.lang_code()).toString(float(value), 'f', digits)

        def geometry_tab(self):
            intro = QtWidgets.QLabel(msg('geo_intro'))
            intro.setWordWrap(True)
            self.geo_corner = None      # (A, B) seen from the image start, sheet in the corner
            self.geo_corner_count = 0   # scans in the corner; the smallest values count
            # 1. chart
            step1 = QtWidgets.QGroupBox(msg('geo_step1'))
            self.geo_groups = {'chart': (step1, 'geo_step1')}
            row1 = QtWidgets.QHBoxLayout(step1)
            self.print_button = QtWidgets.QPushButton(QtGui.QIcon.fromTheme('document-print'), msg('geo_print'))
            self.print_button.clicked.connect(self.print_chart)
            self.print_button.setVisible(load_print_support() is not None)
            pdf = QtWidgets.QPushButton(QtGui.QIcon.fromTheme('document-save-as'), msg('geo_pdf'))
            pdf.clicked.connect(self.save_chart)
            row1.addWidget(self.print_button)
            row1.addWidget(pdf)
            row1.addStretch()
            self.geo_pdf_status = QtWidgets.QLabel()
            row1.addWidget(self.geo_pdf_status)
            # 2. scan twice, in any order: the program tells how the sheet lies
            step2 = QtWidgets.QGroupBox(msg('geo_step2'))
            self.geo_groups['scan'] = (step2, 'geo_step2')
            hint = QtWidgets.QLabel(msg('geo_step2_text'))
            hint.setWordWrap(True)
            self.measure_button = QtWidgets.QPushButton(QtGui.QIcon.fromTheme('scanner'), msg('geo_measure'))
            self.measure_button.clicked.connect(self.measure)
            self.geo_busy = QtWidgets.QProgressBar()
            self.geo_busy.setTextVisible(True)
            self.geo_busy.hide()
            row = QtWidgets.QHBoxLayout()
            row.addWidget(self.measure_button)
            row.addWidget(self.geo_busy, 1)
            row.addStretch()
            self.geo_reports = {'scan': self.report_labels(), 'result': self.report_labels()}
            panels = QtWidgets.QHBoxLayout()
            self.geo_steps = {}
            for mode in ('corner', 'offset'):
                panels.addWidget(self.geometry_panel(mode), 1)
            box2 = QtWidgets.QVBoxLayout(step2)
            box2.addWidget(hint)
            box2.addLayout(row)
            for label in self.geo_reports['scan']:
                box2.addWidget(label)
            box2.addLayout(panels)
            # 3. result
            step3 = QtWidgets.QGroupBox(msg('geo_step3'))
            self.geo_groups['result'] = (step3, 'geo_step3')
            self.apply_button = QtWidgets.QPushButton(msg('geo_apply'))
            self.apply_button.clicked.connect(self.apply_geometry)
            self.reset_button = QtWidgets.QPushButton(msg('geo_reset'))
            self.reset_button.clicked.connect(self.reset_geometry)
            self.geo_current = QtWidgets.QLabel()
            self.geo_current.setWordWrap(True)
            buttons = QtWidgets.QHBoxLayout()
            buttons.addWidget(self.geo_current, 1)
            buttons.addWidget(self.apply_button)
            buttons.addWidget(self.reset_button)
            box3 = QtWidgets.QVBoxLayout(step3)
            for label in self.geo_reports['result']:
                box3.addWidget(label)
            box3.addLayout(buttons)
            page = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(page)
            layout.addWidget(intro)
            layout.addWidget(step1)
            layout.addWidget(step2)
            layout.addWidget(step3)
            layout.addStretch()
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            scroll.setWidget(page)
            self.show_result()
            self.update_geometry()
            return scroll

        def report_labels(self):
            head = QtWidgets.QLabel()
            head.setTextFormat(Qt.TextFormat.RichText)
            head.hide()
            details = QtWidgets.QLabel()
            details.setWordWrap(True)
            details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            return head, details

        def geometry_panel(self, mode):
            """One of the two placements: title with its state, the sketch
            (after the measurement the pictures of A and B) and the values."""
            panel = QtWidgets.QFrame()
            panel.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
            title = QtWidgets.QLabel()
            title.setTextFormat(Qt.TextFormat.RichText)
            pictures = QtWidgets.QWidget()
            column = QtWidgets.QVBoxLayout(pictures)
            column.setContentsMargins(0, 0, 0, 0)
            pair = QtWidgets.QHBoxLayout()
            pair.setSpacing(14)
            pair.addStretch()
            column.addLayout(pair)
            labels = []
            for index in range(2):
                picture = Thumbnail(lambda m=mode, i=index: self.zoom_picture(m, i))
                picture.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
                picture.setToolTip(msg('geo_pic_zoom'))
                picture.setCursor(QtGui.QCursor(Qt.CursorShape.PointingHandCursor))
                pair.addWidget(picture)
                labels.append(picture)
            pair.addStretch()
            zoom = QtWidgets.QLabel(msg('geo_pic_zoom'))
            zoom.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            font = zoom.font()
            font.setPointSizeF(font.pointSizeF() * 0.85)
            zoom.setFont(font)
            column.addWidget(zoom)
            column.addStretch()
            right = QtWidgets.QStackedWidget()
            right.addWidget(figure_widget(qt, 'place' if mode == 'corner' else 'offset'))
            right.addWidget(pictures)
            right.setFixedHeight(175)
            value = QtWidgets.QLabel()
            value.setWordWrap(True)
            box = QtWidgets.QVBoxLayout(panel)
            box.addWidget(title)
            box.addWidget(right)
            box.addWidget(value)
            box.addStretch()
            self.geo_steps[mode] = {'title': title, 'pictures': labels, 'right': right, 'value': value,
                                    'specs': [None, None]}
            self.panel_state(mode, False)
            return panel

        def panel_state(self, mode, done, value=''):
            key = 'geo_panel_corner' if mode == 'corner' else 'geo_panel_offset'
            if done:
                state = '<span style="color:%s">%s</span>' % (GEO_REPORT['ok'][1], GEO_REPORT['ok'][0])
            else:
                state = '<span style="color:gray">%s</span>' % html.escape(msg('geo_panel_todo'))
            self.geo_steps[mode]['title'].setText('<b>%s</b>&nbsp;&nbsp;%s' % (html.escape(msg(key)), state))
            self.geo_steps[mode]['value'].setText(value)

        def current_geometry(self):
            try:
                return bridge.read_geometry()
            except (OSError, ValueError):
                return 0.0, 0.0

        def report(self, target, kind, head, details=''):
            """A coloured headline with a symbol (kind ok, warn, error) and the
            details below it, in step 2 ('scan') or 3 ('result'); kind None:
            details only."""
            head_label, details_label = self.geo_reports[target]
            if kind is None:
                head_label.hide()
            else:
                symbol, color = GEO_REPORT[kind]
                head_label.setText('<span style="color:%s"><b>%s&nbsp;%s</b></span>' % (
                    color, symbol, html.escape(msg(head))))
                head_label.show()
            details_label.setText(details)
            details_label.setVisible(bool(details))

        def mark_done(self, key, done=True):
            group, title = self.geo_groups[key]
            group.setTitle(msg(title) + ('  \u2713' if done else ''))

        def update_geometry(self, *args):
            busy = self.geo_process is not None
            current = self.current_geometry()
            self.measure_button.setEnabled(not busy)
            self.apply_button.setVisible(self.geo_result is not None)
            self.apply_button.setEnabled(not busy)
            self.reset_button.setVisible(any(current))
            self.reset_button.setEnabled(not busy)
            if any(current):
                self.geo_current.setText(msg('geo_current', self.number(current[0]), self.number(current[1])))
            else:
                self.geo_current.setText(msg('geo_current_none'))
            self.mark_done('scan', self.geo_paper is not None and self.geo_corner is not None)

        def chart_device_page(self, device):
            # A4 from the paper corner. In the standard mode a printer keeps
            # its minimum margins (4.23 mm on many lasers) and the chart moves.
            page = QtGui.QPageLayout(QtGui.QPageSize(QtGui.QPageSize.PageSizeId.A4),
                                     QtGui.QPageLayout.Orientation.Portrait, QtCore.QMarginsF(0, 0, 0, 0))
            page.setMode(QtGui.QPageLayout.Mode.FullPageMode)
            device.setPageLayout(page)
            if hasattr(device, 'setFullPage'):
                device.setFullPage(True)

        def save_chart(self):
            name = 'hp200-%s.pdf' % msg('geo_pdf_name')
            start = str(Path(QtCore.QStandardPaths.writableLocation(
                QtCore.QStandardPaths.StandardLocation.DocumentsLocation)) / name)
            path, _ = QtWidgets.QFileDialog.getSaveFileName(self, msg('geo_pdf'), start, 'PDF (*.pdf)')
            if not path:
                return
            writer = QtGui.QPdfWriter(path)
            writer.setResolution(1200)
            writer.setTitle(msg('chart_title'))
            self.chart_device_page(writer)
            draw_chart(qt, writer)
            self.geo_pdf_status.setText(msg('geo_pdf_saved', path))
            self.mark_done('chart')

        def print_chart(self, dialog_class=None):
            QtPrintSupport = load_print_support()
            printer = QtPrintSupport.QPrinter(QtPrintSupport.QPrinter.PrinterMode.HighResolution)
            self.chart_device_page(printer)
            printer.setDocName(msg('chart_title'))
            dialog = (dialog_class or QtPrintSupport.QPrintDialog)(printer, self)
            if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
                # The page tab of the dialog sets margins (0.17 in) and turns
                # full page off: the chart would move by the margins.
                self.chart_device_page(printer)
                draw_chart(qt, printer)
                self.mark_done('chart')

        def measure(self):
            if self.geo_process is not None:
                return
            self.geo_mode = 'scan'
            self.geo_output = []
            image = os.path.join(self.geo_tmp.name, 'scan.npy')
            if os.path.exists(image):
                os.unlink(image)
            self.geo_process = QtCore.QProcess(self)
            self.geo_process.setProcessChannelMode(QtCore.QProcess.ProcessChannelMode.MergedChannels)
            self.geo_process.readyReadStandardOutput.connect(self.read_geometry_output)
            self.geo_process.finished.connect(self.measured)
            self.report('scan', None, None, msg('geo_measuring'))
            self.geo_phase('geo_phase_prepare')
            self.geo_busy.show()
            self.update_geometry()
            self.geo_process.start(sys.executable, [str(Path(__file__).resolve().parent / 'hp200_geometry.py'),
                                                    'measure', '--auto', '--image', image])

        def geo_phase(self, key, percent=None):
            """Progress bar: busy without percent (preparing, evaluating)."""
            busy = self.geo_busy
            if percent is None:
                busy.setRange(0, 0)
                busy.setFormat(msg(key))
            else:
                busy.setRange(0, 100)
                busy.setValue(percent)
                busy.setFormat(msg(key, self.number(percent, 0)))

        def read_geometry_output(self):
            data = bytes(self.geo_process.readAllStandardOutput()).decode('utf-8', 'replace')
            for line in data.splitlines():
                progress = parse_progress(line)
                if progress is None:
                    if line.strip():
                        self.geo_output.append(line)
                elif progress[0] >= 100:
                    self.geo_phase('geo_phase_evaluate')
                else:
                    self.geo_phase('geo_phase_scan', progress[0])

        def measured(self, code, *status):
            self.read_geometry_output()
            self.geo_process = None
            self.geo_busy.hide()
            gray = None
            image = os.path.join(self.geo_tmp.name, 'scan.npy')
            if code == 0 and os.path.exists(image):
                import numpy as np
                gray = np.load(image)
            values = {}
            for line in self.geo_output:
                fields = line.split()
                if not fields:
                    continue
                if fields[0] in ('RESULT', 'EDGES', 'SKEW'):
                    values[fields[0]] = [float(v) for v in fields[1:]]
                elif fields[0] == 'CORNER':
                    values['CORNER'] = [None if v == '-' else float(v) for v in fields[1:3]]
                elif fields[0] == 'PLACE':
                    values['PLACE'] = fields[1]
            self.measured_result(code, values, gray)
            self.update_geometry()

        def measured_result(self, code, values, gray):
            """Show what the measuring process returned."""
            place = values.get('PLACE')
            if code == 0 and 'RESULT' in values and place:
                line_a, line_b, skew = values['RESULT'][:3]
                if place == 'offset' and 'EDGES' in values:
                    edge_top, edge_left, paper_a, paper_b = values['EDGES'][:4]
                    self.show_offset({'line_a': line_a, 'line_b': line_b, 'skew': skew,
                                      'edge_top': edge_top, 'edge_left': edge_left,
                                      'paper_a': paper_a, 'paper_b': paper_b}, gray)
                elif place == 'corner':
                    self.show_corner(line_a, line_b, gray)
                else:
                    self.show_partial(values.get('CORNER', (None, None)))
            elif code == 5:
                self.report('scan', 'error', 'geo_head_retry',
                            msg('geo_skew', self.number(abs(values.get('SKEW', [0.0])[0]), 1)))
            elif code == 3:
                self.report('scan', 'error', 'geo_head_retry', msg('geo_chart_error'))
            else:
                lines = [l for l in self.geo_output
                         if l.split()[0] not in ('RESULT', 'EDGES', 'CORNER', 'SKEW', 'PLACE')]
                self.report('scan', 'error', 'geo_head_retry',
                            msg('geo_scan_error') + ('\n' + lines[-1] if lines else ''))

        def set_pictures(self, mode, specs):
            """specs: arguments of geometry_picture() for line A and B, or None."""
            step = self.geo_steps[mode]
            step['specs'] = list(specs or (None, None))
            for label, spec in zip(step['pictures'], step['specs']):
                label.setPixmap(geometry_picture(qt, **dict(spec, height=110)) if spec is not None
                                else QtGui.QPixmap())
            step['right'].setCurrentIndex(1 if specs else 0)

        def zoom_picture(self, mode, index, show=True):
            """The picture large in a dialog of its own."""
            spec = self.geo_steps[mode]['specs'][index]
            if spec is None:
                return None
            screen = self.screen().availableGeometry() if self.screen() else QtCore.QRect(0, 0, 1280, 900)
            size = int(min(900, screen.width() * 0.7, screen.height() * 0.7))
            dialog = QtWidgets.QDialog(self)
            dialog.setWindowTitle(msg(('geo_pic_a', 'geo_pic_b')[index]))
            picture = QtWidgets.QLabel()
            picture.setPixmap(geometry_picture(qt, **dict(spec, size=size)))
            close = QtWidgets.QPushButton(msg('close'))
            close.clicked.connect(dialog.accept)
            row = QtWidgets.QHBoxLayout()
            row.addStretch()
            row.addWidget(close)
            layout = QtWidgets.QVBoxLayout(dialog)
            layout.addWidget(picture)
            layout.addLayout(row)
            if show:
                dialog.exec()
            return dialog

        def mm(self, value):
            return msg('geo_mm', self.number(value))

        def next_hint(self):
            if self.geo_corner is None:
                return msg('geo_next_corner')
            if self.geo_paper is None:
                return msg('geo_next_offset')
            if self.geo_corner_count < 2:
                return msg('geo_corner_again')
            return ''

        def show_offset(self, r, gray):
            """Sheet away from the corner: the distances on the sheet."""
            self.geo_paper = (r['paper_a'], r['paper_b'])
            self.panel_state('offset', True, msg('geo_paper', self.number(r['paper_a']), self.number(r['paper_b'])))
            if gray is not None:
                edge = msg('geo_pic_edge')
                self.set_pictures('offset', [
                    dict(gray=gray, axis='a', start_mm=r['edge_top'], line_mm=r['line_a'], line_a_mm=r['line_a'],
                         start_text=edge, value_text=self.mm(r['paper_a']), gap_mm=r['edge_top']),
                    dict(gray=gray, axis='b', start_mm=r['edge_left'], line_mm=r['line_b'], line_a_mm=r['line_a'],
                         start_text=edge, value_text=self.mm(r['paper_b']), gap_mm=r['edge_left'])])
            self.report('scan', 'ok', 'geo_head_offset_found', self.next_hint())
            self.show_result()

        def show_corner(self, line_a, line_b, gray):
            """Sheet in the corner: where the lines appear from the image start.
            A sheet not quite flush only moves the lines further in, never
            out: over several scans the smallest value per line counts."""
            old = self.geo_corner
            self.geo_corner_count += 1
            best = [line_a, line_b]
            if old is not None:
                best = [min(new, prev) for new, prev in zip(best, old)]
            self.geo_corner = tuple(best)
            value = msg('geo_seen', self.number(best[0]), self.number(best[1]))
            if self.geo_corner_count > 1:
                value += '\n' + msg('geo_corner_best', self.geo_corner_count)
            self.panel_state('corner', True, value)
            if gray is not None:
                start = msg('geo_pic_start')
                specs = list(self.geo_steps['corner']['specs'])
                for index, (axis, line) in enumerate((('a', line_a), ('b', line_b))):
                    if old is None or line <= old[index] or specs[index] is None:
                        specs[index] = dict(gray=gray, axis=axis, start_mm=0, line_mm=line, line_a_mm=line_a,
                                            start_text=start, value_text=self.mm(line))
                self.set_pictures('corner', specs)
            self.report('scan', 'ok', 'geo_head_corner_found', self.next_hint())
            self.show_result()

        def show_partial(self, seen):
            """Only one paper edge seen: neither in the corner nor away from it."""
            lines = [msg(key, self.number(value)) for key, value in
                     zip(('geo_edge_seen_top', 'geo_edge_seen_left'), seen) if value is not None]
            self.report('scan', 'warn', 'geo_head_partial', '\n'.join(lines + [msg('geo_partial')]))

        def show_result(self):
            """Deviation and correction once both placements are measured."""
            import hp200_geometry as geo
            self.geo_result = None
            if self.geo_paper is None or self.geo_corner is None:
                self.report('result', None, None, msg('geo_result_wait'))
                self.mark_done('result', False)
                return
            dev = geo.deviation(self.geo_corner[0], self.geo_corner[1], *self.geo_paper)
            lines = geometry_texts(dev, self.number)
            new = geo.corrected(self.current_geometry(), dev)
            if max(abs(v) for v in dev) < GEO_NO_NEED_MM:
                kind, head = 'ok', 'geo_head_ok'
                lines.append(msg('geo_no_need'))
            elif self.geo_corner_count < 2:
                # One scan in the corner may be off by how flush the sheet lay.
                kind, head = 'warn', 'geo_head_preliminary'
                lines.append(msg('geo_corner_twice'))
            else:
                kind, head = 'warn', 'geo_head_fix'
                lines.append(msg('geo_suggest', self.number(new[0]), self.number(new[1])))
                self.geo_result = new
            self.report('result', kind, head, '\n'.join(lines))
            self.mark_done('result')

        def run_geometry(self, args):
            if self.geo_process is not None:
                return
            self.geo_mode = 'save'
            self.geo_output = []
            self.geo_process = QtCore.QProcess(self)
            self.geo_process.setProcessChannelMode(QtCore.QProcess.ProcessChannelMode.MergedChannels)
            self.geo_process.readyReadStandardOutput.connect(self.read_geometry_output)
            self.geo_process.finished.connect(self.geometry_saved)
            self.update_geometry()
            self.geo_process.start('pkexec', [os.path.join(bindir, 'hp200-calibrate'),
                                              '--lang=' + bridge.lang_code(), 'geometry'] + args)

        def apply_geometry(self):
            if self.geo_result is not None:
                self.run_geometry(['%.2f' % self.geo_result[0], '%.2f' % self.geo_result[1]])

        def reset_geometry(self):
            self.run_geometry(['reset'])

        def geometry_saved(self, code, *status):
            self.read_geometry_output()
            self.geo_process = None
            if code == 0:
                # The image starts elsewhere now: the scan in the corner is
                # out of date, the distances on the sheet stay valid.
                self.geo_result = None
                self.geo_corner = None
                self.geo_corner_count = 0
                self.panel_state('corner', False)
                self.set_pictures('corner', None)
                self.report('result', 'ok', 'geo_head_saved', msg('geo_check_again'))
                self.mark_done('result', False)
            elif code in NOT_AUTHORISED:
                self.report('result', None, None, msg('geo_cancelled'))
            else:
                self.report('result', 'error', 'geo_head_retry',
                            msg('failed') + ('\n' + self.geo_output[-1] if self.geo_output else ''))
            self.update_geometry()

        # --- Info tab -------------------------------------------------------
        def info_tab(self):
            page = QtWidgets.QWidget()
            self.info = QtWidgets.QLabel()
            self.info.setWordWrap(True)
            self.info.setTextFormat(Qt.TextFormat.RichText)
            self.info.setOpenExternalLinks(True)
            self.info.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
            check = QtWidgets.QPushButton(QtGui.QIcon.fromTheme('view-refresh'), msg('ui_check_again'))
            check.clicked.connect(self.update_info)
            row = QtWidgets.QHBoxLayout()
            row.addStretch()
            row.addWidget(check)
            layout = QtWidgets.QVBoxLayout(page)
            layout.addWidget(self.info)
            layout.addStretch()
            layout.addLayout(row)
            self.update_info()
            return page

        def update_info(self):
            import html
            lines = [msg('ui_info_version', version()),
                     msg('ui_info_scanner_ok') if scanner_connected() else msg('ui_info_scanner_missing'),
                     msg('ui_info_backend'),
                     msg('ui_info_profiles', PROFILE_DIR),
                     msg('ui_info_config', bridge.user_config(), bridge.CONFIG)]
            link = '<a href="%s">%s</a>' % (PROJECT, PROJECT)
            self.info.setText('<p>' + '</p><p>'.join(html.escape(l) for l in lines) + '</p><p>'
                              + html.escape(msg('ui_info_project', '@')).replace('@', link) + '</p>')

    return Window()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    bindir = '/usr/bin'
    if argv[:1] == ['--bindir'] and len(argv) > 1:
        bindir, argv = argv[1], argv[2:]
    choice = argv[0] if argv else None
    if choice not in (None, '300', '600', '1200', '2400', 'all', 'reminder', 'geometry'):
        print(msg('usage'), file=sys.stderr)
        return 2
    qt = load_qt()
    if qt is None:
        # No Qt: the kdialog/zenity dialogs of the earlier versions.
        fallback = os.path.join(bindir, 'hp200-calibrate-gui')
        os.execv(fallback, [fallback] + argv)
    app = qt[2].QApplication(sys.argv[:1])
    app.setApplicationName('hp200-settings')
    app.setDesktopFileName('hp200-calibrate')
    window = build_window(qt, bindir, choice)
    window.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
