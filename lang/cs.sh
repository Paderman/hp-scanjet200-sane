# České zprávy. Klíče jako v lang/en.sh.
# Každý text je formát printf: %s je zástupný symbol, %% znak procenta.

# install.sh / uninstall.sh / calibrate.sh
T[run_install]='Spusťte prosím takto: sudo bash install.sh'
T[run_uninstall]='Spusťte prosím takto: sudo bash uninstall.sh [--purge]'
T[build_deps]='Nejprve prosím nainstalujte překladač C, pkg-config, vývojové soubory SANE a libusb a sane-utils.
Debian/Ubuntu: sudo apt install build-essential pkg-config libsane-dev libusb-1.0-0-dev sane-utils'
T[data_ok]='Python a programová data skeneru jsou v pořádku.'
T[installed]='Nainstalováno. Jednou proveďte kalibraci s bílým listem A4:
  položka nabídky „HP Scanjet 200“  nebo  sudo hp200-calibrate all'
T[reconnect]='Pokud byl skener během instalace připojen, odpojte ho prosím a znovu připojte.'
T[profiles_kept]='Kalibrační profily zůstávají v /var/lib/hp200-sane (--purge je odstraní).'
T[removed]='Ovladač hp200 byl odstraněn. Ostatní backendy SANE zůstávají beze změny.'
T[install_first]='Nejprve prosím nainstalujte backend: sudo bash install.sh'

# hp200-calibrate
T[usage]='Použití: sudo hp200-calibrate [--yes] [300|600|1200|2400|all]...
  300 dpi platí i pro 75-200 dpi. Výchozí: 300.'
T[need_root]='Jsou potřeba práva správce: sudo hp200-calibrate'
T[place_sheet]='Položte na sklo čistý, prázdný, bílý list A4 a zavřete víko.'
T[close_apps]='Zavřete jiné skenovací programy. Pro každé rozlišení proběhnou dva krátké průchody (%s dpi).'
T[press_enter]='Až budete připraveni, stiskněte Enter (Ctrl+C zruší): '
T[calibrating]='Kalibrace pro %s dpi ...'
T[cal_done]='Kalibrace uložena (%s dpi). Nyní můžete skenovat, např. v Skanlite, XSane nebo Simple Scan.'

# hp200-calibrate-gui (položka nabídky)
T[title]='Kalibrovat HP Scanjet 200'
T[choose]='Které rozlišení se má kalibrovat?'
T[resolution]='Rozlišení'
T[choice_all]='Vše: 300, 600 a 1200 dpi'
T[choice_300]='300 dpi (platí i pro 75-200 dpi)'
T[choice_600]='600 dpi'
T[choice_1200]='1200 dpi'
T[choice_2400]='2400 dpi (pomalé, asi 4 minuty)'
T[time_one]='asi 1 minuta'
T[time_all]='asi 3 minuty'
T[time_2400]='asi 4 minuty'
T[prepare]='Kalibrace pro %s dpi (%s)

Příprava:
  1.  Položte na sklo čistý, prázdný, bílý list A4.
  2.  Zavřete víko a nechte ho zavřené až do konce.
  3.  Ukončete jiné skenovací programy (např. Skanlite, XSane).

Po spuštění bude vyžádáno heslo správce.'
T[start]='Spustit kalibraci'
T[cancel]='Zrušit'
T[waiting]='Čekám na heslo správce ...'
T[progress]='Probíhá kalibrace pro %s dpi, vozík projede dvakrát ...'
T[failed]='Kalibrace selhala:'
T[close_window]='Stisknutím Enter zavřete okno.'

# hp200-calibrate-gui: nastavení připomenutí
T[do_calibrate]='Kalibrovat ...'
T[do_reminder]='Nastavit připomenutí ...'
T[close]='Zavřít'
T[reminder_current]='Připomenutí nové kalibrace: %s'
T[every_days]='Po %s dnech'
T[reminder]='Připomenutí'
T[reminder_ages]='Stáří kalibračních profilů:'
T[age_days]='  %s dpi: %s'
T[age_none]='  %s dpi: nekalibrováno'
T[reminder_question]='Po jaké době má skenování připomenout novou kalibraci?
Nastavení platí pro tento uživatelský účet.'
T[every_90]='Po 3 měsících'
T[every_180]='Po 6 měsících (doporučeno)'
T[every_365]='Po 12 měsících'
T[every_0]='Nikdy'
T[reminder_saved]='Připomenutí nové kalibrace: %s.'

# sane_bridge.py (připomenutí při skenování)
T[old_profile_title]='HP Scanjet 200: kalibrace je stará'
T[old_profile]='Kalibrace pro %s dpi je %s stará. Pro věrné barvy proveďte novou kalibraci s čistým bílým listem A4: položka nabídky „HP Scanjet 200“ nebo sudo hp200-calibrate %s.'

# hp200_settings.py (okno položky nabídky „HP Scanjet 200“)
T[ui_window_title]='HP Scanjet 200'
T[ui_tab_calibration]='Kalibrace'
T[ui_tab_reminder]='Připomenutí'
T[ui_tab_info]='Informace'
T[ui_cal_intro]='Kalibrace měří tmavou a bílou referenci skeneru. Před spuštěním položte na sklo čistý, prázdný, bílý list A4, zavřete víko a ukončete jiné skenovací programy. Při spuštění budete požádáni o heslo správce.'
T[ui_col_resolution]='Rozlišení'
T[ui_col_date]='Kalibrováno'
T[ui_col_age]='Stáří'
T[ui_col_state]='Stav'
T[ui_col_time]='Doba'
T[ui_dpi]='%s dpi'
T[ui_state_ok]='V pořádku'
T[ui_state_old]='Znovu kalibrovat'
T[ui_state_missing]='Nekalibrováno'
T[ui_calibrate]='Kalibrovat vybraná'
T[ui_select_hint]='Vyberte rozlišení ke kalibraci.'
T[ui_cancelled]='Kalibrace nebyla spuštěna: heslo nebylo zadáno.'
T[ui_wait_close]='Kalibrace ještě probíhá. Počkejte prosím na její dokončení.'
T[ui_reminder_intro]='Lampa skeneru pomalu stárne. Je-li kalibrační profil starší než zde zvolená doba, skenování připomene novou kalibraci (nejvýše jednou denně pro každé rozlišení). Samotné skenování tím není ovlivněno.'
T[ui_reminder_scope]='Nastavení platí pro tento uživatelský účet a ukládá se do %s. Výchozí hodnota pro všechny uživatele se nastavuje v %s.'
T[ui_check_again]='Znovu zkontrolovat'
T[ui_info_version]='hp200-sane verze %s'
T[ui_info_scanner_ok]='Skener: připojen (USB 03f0:1c05).'
T[ui_info_scanner_missing]='Skener: nenalezen. Připojte jej prosím přes USB.'
T[ui_info_backend]='Název zařízení SANE: hp200:usb'
T[ui_info_profiles]='Kalibrační profily: %s'
T[ui_info_config]='Nastavení: %s (tento uživatelský účet), %s (všichni uživatelé)'
T[ui_info_project]='Stránka projektu a nápověda: %s'

# Počet dní (pravidlo množného čísla v sane_bridge.plural a hp200-calibrate-gui)
T[day_one]='%s den'
T[day_few]='%s dny'
T[day_other]='%s dní'
