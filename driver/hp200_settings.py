#!/usr/bin/python3
"""HP Scanjet 200 settings window (menu entry "HP Scanjet 200").

Tabs: calibration (age of the profiles, calibrate selected resolutions through
pkexec hp200-calibrate), reminder (after how many days scanning suggests to
calibrate again, stored for the user) and info.

    hp200_settings.py [--bindir DIR] [300|600|1200|2400|all|reminder]

Qt through PySide6, otherwise PyQt6. Without either, the dialogs of
hp200-calibrate-gui (kdialog/zenity) are started instead. Texts come from
lang/<code>.sh like those of the shell scripts.
"""
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sane_bridge as bridge  # noqa: E402  (texts, profiles, settings)

PROJECT = 'https://github.com/Paderman/hp-scanjet200-sane'
USB_ID = ('03f0', '1c05')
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
    """True if an HP Scanjet 200 is on USB (sysfs, no USB access needed)."""
    for device in Path(root).glob('*'):
        try:
            ids = ((device / 'idVendor').read_text().strip(), (device / 'idProduct').read_text().strip())
        except OSError:
            continue
        if ids == USB_ID:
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

    class Window(QtWidgets.QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle(msg('ui_window_title'))
            self.setWindowIcon(QtGui.QIcon.fromTheme('scanner'))
            self.process = None
            self.output = []
            self.tabs = QtWidgets.QTabWidget()
            self.tabs.addTab(self.calibration_tab(), msg('ui_tab_calibration'))
            self.tabs.addTab(self.reminder_tab(), msg('ui_tab_reminder'))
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
            self.resize(640, 440)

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
            if self.process is not None:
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
    if choice not in (None, '300', '600', '1200', '2400', 'all', 'reminder'):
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
