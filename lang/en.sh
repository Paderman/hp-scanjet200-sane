# English messages (reference for all languages).
# Each text is a printf format: %s is a placeholder, write %% for a percent sign.

# install.sh / uninstall.sh / calibrate.sh
T[run_install]='Please start it like this: sudo bash install.sh'
T[run_uninstall]='Please start it like this: sudo bash uninstall.sh [--purge]'
T[build_deps]='Please install a C compiler, pkg-config, the SANE and libusb development files and sane-utils first.
Debian/Ubuntu: sudo apt install build-essential pkg-config libsane-dev libusb-1.0-0-dev sane-utils'
T[data_ok]='Python and captured scanner programs are OK.'
T[installed]='Installed. Calibrate once with a white A4 sheet:
  menu entry "HP Scanjet 200"  or  sudo hp200-calibrate all'
T[reconnect]='If the scanner was connected during the installation, unplug it and connect it again.'
T[profiles_kept]='The calibration profiles stay in /var/lib/hp200-sane (--purge removes them).'
T[removed]='The hp200 driver has been removed. Other SANE backends are not affected.'
T[install_first]='Please install the backend first: sudo bash install.sh'

# hp200-calibrate
T[usage]='Usage: sudo hp200-calibrate [--yes] [300|600|1200|2400|all]...
  300 dpi is also used for 75-200 dpi. Default: 300.'
T[need_root]='Administrator rights are needed: sudo hp200-calibrate'
T[place_sheet]='Place a clean, blank, white A4 sheet on the glass and close the lid.'
T[close_apps]='Close other scanning programs. Two short passes run per resolution (%s dpi).'
T[press_enter]='Press Enter when ready (Ctrl+C cancels): '
T[calibrating]='Calibrating %s dpi ...'
T[cal_done]='Calibration saved (%s dpi). You can scan now, e.g. with Skanlite, XSane or Simple Scan.'

# hp200-calibrate-gui (menu entry)
T[title]='Calibrate HP Scanjet 200'
T[choose]='Which resolution should be calibrated?'
T[resolution]='Resolution'
T[choice_all]='All: 300, 600 and 1200 dpi'
T[choice_300]='300 dpi (also used for 75-200 dpi)'
T[choice_600]='600 dpi'
T[choice_1200]='1200 dpi'
T[choice_2400]='2400 dpi (slow, about 4 minutes)'
T[time_one]='about 1 minute'
T[time_all]='about 3 minutes'
T[time_2400]='about 4 minutes'
T[prepare]='Calibration of %s dpi (%s)

Preparation:
  1.  Place a clean, blank, white A4 sheet on the glass.
  2.  Close the lid and keep it closed until the end.
  3.  Close other scanning programs (e.g. Skanlite, XSane).

After the start the administrator password is requested.'
T[start]='Start calibration'
T[cancel]='Cancel'
T[waiting]='Waiting for the administrator password ...'
T[progress]='Calibrating %s dpi, the carriage moves twice ...'
T[failed]='The calibration failed:'
T[close_window]='Press Enter to close the window.'

# hp200-calibrate-gui: reminder setting
T[do_calibrate]='Calibrate ...'
T[do_reminder]='Set reminder ...'
T[close]='Close'
T[reminder_current]='Reminder to calibrate again: %s'
T[every_days]='After %s days'
T[reminder]='Reminder'
T[reminder_ages]='Age of the calibration profiles:'
T[age_days]='  %s dpi: %s'
T[age_none]='  %s dpi: not calibrated'
T[reminder_question]='After which time should scanning remind you to calibrate again?
The setting applies to this user account.'
T[every_90]='After 3 months'
T[every_180]='After 6 months (recommended)'
T[every_365]='After 12 months'
T[every_0]='Never'
T[reminder_saved]='Reminder to calibrate again: %s.'

# sane_bridge.py (reminder while scanning)
T[old_profile_title]='HP Scanjet 200: calibration is old'
T[old_profile]='The calibration for %s dpi is %s old. For true colours, calibrate again with a clean white A4 sheet: menu entry "HP Scanjet 200" or sudo hp200-calibrate %s.'

# hp200_settings.py (window of the menu entry "HP Scanjet 200")
T[ui_window_title]='HP Scanjet 200'
T[ui_tab_calibration]='Calibration'
T[ui_tab_reminder]='Reminder'
T[ui_tab_info]='Info'
T[ui_cal_intro]='The calibration measures the dark and white reference of the scanner. Before starting, place a clean, blank, white A4 sheet on the glass, close the lid and close other scanning programs. The administrator password is requested when starting.'
T[ui_col_resolution]='Resolution'
T[ui_col_date]='Calibrated on'
T[ui_col_age]='Age'
T[ui_col_state]='State'
T[ui_col_time]='Duration'
T[ui_dpi]='%s dpi'
T[ui_state_ok]='OK'
T[ui_state_old]='Calibrate again'
T[ui_state_missing]='Not calibrated'
T[ui_calibrate]='Calibrate selected'
T[ui_select_hint]='Select the resolutions to calibrate.'
T[ui_cancelled]='The calibration was not started: the password was not entered.'
T[ui_wait_close]='The calibration is still running. Please wait until it has finished.'
T[ui_reminder_intro]='The lamp of the scanner ages slowly. When a calibration profile is older than the time chosen here, scanning shows a reminder to calibrate again (at most once a day per resolution). The scan itself is not affected.'
T[ui_reminder_scope]='The setting applies to this user account and is stored in %s. The default for all users is set in %s.'
T[ui_check_again]='Check again'
T[ui_info_version]='hp200-sane version %s'
T[ui_info_scanner_ok]='Scanner: connected (USB 03f0:1c05).'
T[ui_info_scanner_missing]='Scanner: not found. Please connect it by USB.'
T[ui_info_backend]='SANE device name: hp200:usb'
T[ui_info_profiles]='Calibration profiles: %s'
T[ui_info_config]='Settings: %s (this user account), %s (all users)'
T[ui_info_project]='Project page and help: %s'

# Day counts (plural rule in sane_bridge.plural and hp200-calibrate-gui)
T[day_one]='%s day'
T[day_few]='%s days'
T[day_other]='%s days'
