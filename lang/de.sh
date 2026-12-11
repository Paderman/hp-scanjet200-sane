# Deutsche Meldungen. Schlüssel wie in lang/en.sh.
# Jeder Text ist ein printf-Format: %s ist ein Platzhalter, %% ein Prozentzeichen.

# install.sh / uninstall.sh / calibrate.sh
T[run_install]='Bitte so starten: sudo bash install.sh'
T[run_uninstall]='Bitte so starten: sudo bash uninstall.sh [--purge]'
T[build_deps]='Bitte zuerst einen C-Compiler, pkg-config, die Entwicklungsdateien von SANE und libusb sowie sane-utils installieren.
Debian/Ubuntu: sudo apt install build-essential pkg-config libsane-dev libusb-1.0-0-dev sane-utils'
T[data_ok]='Python und die Scanner-Programmdaten sind in Ordnung.'
T[installed]='Installiert. Einmal mit einem weißen A4-Blatt kalibrieren:
  Menüeintrag „HP Scanjet 200“  oder  sudo hp200-calibrate all'
T[reconnect]='War der Scanner während der Installation angeschlossen, ihn bitte einmal aus- und wieder einstecken.'
T[profiles_kept]='Die Kalibrierprofile bleiben in /var/lib/hp200-sane erhalten (--purge entfernt sie).'
T[removed]='Der Treiber hp200 wurde entfernt. Andere SANE-Backends bleiben unberührt.'
T[install_first]='Bitte zuerst das Backend installieren: sudo bash install.sh'

# hp200-calibrate
T[usage]='Aufruf: sudo hp200-calibrate [--yes] [300|600|1200|2400|all]...
  300 dpi gilt auch für 75-200 dpi. Standard: 300.'
T[need_root]='Dafür sind Administratorrechte nötig: sudo hp200-calibrate'
T[place_sheet]='Ein sauberes, leeres, weißes A4-Blatt auf das Glas legen und den Deckel schließen.'
T[close_apps]='Andere Scanprogramme schließen. Je Auflösung folgen zwei kurze Durchläufe (%s dpi).'
T[press_enter]='Enter drücken, sobald alles bereit ist (Strg+C bricht ab): '
T[calibrating]='Kalibrierung für %s dpi ...'
T[cal_done]='Kalibrierung gespeichert (%s dpi). Jetzt kann gescannt werden, z. B. mit Skanlite, XSane oder Simple Scan.'

# hp200-calibrate-gui (Menüeintrag)
T[title]='HP Scanjet 200 kalibrieren'
T[choose]='Welche Auflösung soll kalibriert werden?'
T[resolution]='Auflösung'
T[choice_all]='Alle: 300, 600 und 1200 dpi'
T[choice_300]='300 dpi (gilt auch für 75-200 dpi)'
T[choice_600]='600 dpi'
T[choice_1200]='1200 dpi'
T[choice_2400]='2400 dpi (langsam, etwa 4 Minuten)'
T[time_one]='etwa 1 Minute'
T[time_all]='etwa 3 Minuten'
T[time_2400]='etwa 4 Minuten'
T[prepare]='Kalibrierung für %s dpi (%s)

Vorbereitung:
  1.  Ein sauberes, leeres, weißes A4-Blatt auf das Glas legen.
  2.  Den Deckel schließen und bis zum Ende geschlossen lassen.
  3.  Andere Scanprogramme (z. B. Skanlite, XSane) beenden.

Nach dem Start wird das Administrator-Passwort abgefragt.'
T[start]='Kalibrierung starten'
T[cancel]='Abbrechen'
T[waiting]='Warte auf das Administrator-Passwort ...'
T[progress]='Kalibrierung für %s dpi läuft, der Schlitten fährt zweimal ...'
T[failed]='Die Kalibrierung ist fehlgeschlagen:'
T[close_window]='Enter drücken, um das Fenster zu schließen.'

# hp200-calibrate-gui: Einstellung der Erinnerung
T[do_calibrate]='Kalibrieren ...'
T[do_reminder]='Erinnerung einstellen ...'
T[close]='Schließen'
T[reminder_current]='Erinnerung an Neukalibrierung: %s'
T[every_days]='Nach %s Tagen'
T[reminder]='Erinnerung'
T[reminder_ages]='Alter der Kalibrierprofile:'
T[age_days]='  %s dpi: %s'
T[age_none]='  %s dpi: nicht kalibriert'
T[reminder_question]='Nach welcher Zeit soll beim Scannen an eine neue Kalibrierung erinnert werden?
Die Einstellung gilt für dieses Benutzerkonto.'
T[every_90]='Nach 3 Monaten'
T[every_180]='Nach 6 Monaten (empfohlen)'
T[every_365]='Nach 12 Monaten'
T[every_0]='Nie'
T[reminder_saved]='Erinnerung an Neukalibrierung: %s.'

# sane_bridge.py (Erinnerung beim Scannen)
T[old_profile_title]='HP Scanjet 200: Kalibrierung ist alt'
T[old_profile]='Die Kalibrierung für %s dpi ist %s alt. Für naturgetreue Farben mit einem sauberen weißen A4-Blatt neu kalibrieren: Menüeintrag „HP Scanjet 200“ oder sudo hp200-calibrate %s.'

# hp200_settings.py (Fenster des Menüeintrags „HP Scanjet 200“)
T[ui_window_title]='HP Scanjet 200'
T[ui_tab_calibration]='Kalibrierung'
T[ui_tab_reminder]='Erinnerung'
T[ui_tab_info]='Info'
T[ui_cal_intro]='Die Kalibrierung misst die Dunkel- und Weißreferenz des Scanners. Vor dem Start ein sauberes, leeres, weißes A4-Blatt auf das Glas legen, den Deckel schließen und andere Scanprogramme beenden. Beim Start wird das Administrator-Passwort abgefragt.'
T[ui_col_resolution]='Auflösung'
T[ui_col_date]='Kalibriert am'
T[ui_col_age]='Alter'
T[ui_col_state]='Zustand'
T[ui_col_time]='Dauer'
T[ui_dpi]='%s dpi'
T[ui_state_ok]='In Ordnung'
T[ui_state_old]='Neu kalibrieren'
T[ui_state_missing]='Nicht kalibriert'
T[ui_calibrate]='Ausgewählte kalibrieren'
T[ui_select_hint]='Die zu kalibrierenden Auflösungen auswählen.'
T[ui_cancelled]='Die Kalibrierung wurde nicht gestartet: Das Passwort wurde nicht eingegeben.'
T[ui_wait_close]='Die Kalibrierung läuft noch. Bitte warten, bis sie beendet ist.'
T[ui_reminder_intro]='Die Lampe des Scanners altert langsam. Ist ein Kalibrierprofil älter als die hier gewählte Zeit, erinnert das Scannen an eine neue Kalibrierung (höchstens einmal am Tag je Auflösung). Der Scan selbst wird dadurch nicht beeinträchtigt.'
T[ui_reminder_scope]='Die Einstellung gilt für dieses Benutzerkonto und wird in %s gespeichert. Der Standard für alle Benutzer wird in %s festgelegt.'
T[ui_check_again]='Erneut prüfen'
T[ui_info_version]='hp200-sane Version %s'
T[ui_info_scanner_ok]='Scanner: angeschlossen (USB 03f0:1c05).'
T[ui_info_scanner_missing]='Scanner: nicht gefunden. Bitte per USB anschließen.'
T[ui_info_backend]='SANE-Gerätename: hp200:usb'
T[ui_info_profiles]='Kalibrierprofile: %s'
T[ui_info_config]='Einstellungen: %s (dieses Benutzerkonto), %s (alle Benutzer)'
T[ui_info_project]='Projektseite und Hilfe: %s'

# Anzahl Tage (Mehrzahlregel in sane_bridge.plural und hp200-calibrate-gui)
T[day_one]='%s Tag'
T[day_few]='%s Tage'
T[day_other]='%s Tage'
