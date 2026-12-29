# HP Scanjet 200 and 300: experimental SANE backend

A standalone SANE backend for the **HP Scanjet 200, USB 03f0:1c05**, and the
**HP Scanjet 300, USB 03f0:1d05**. Both appear as `hp200:usb`.
Designed for Ubuntu 18.04. XSane does not need modifications.

The C backend invokes a Python/libusb worker based on the USB protocol
implementation in [kropochev/scanjet200](https://github.com/kropochev/scanjet200).
See `UPSTREAM.txt` for the exact upstream revision and `LICENSE` for its MIT license.
This is an independent experimental project, not an official HP or SANE release.

## Features

- 300, 600, 1200 and 2400 dpi hardware passes, each replaying its own USB
  program captured from the Windows driver (`driver/data/hp_<dpi>.*`). At 1200
  and 2400 dpi the Windows driver's calibration passes are replayed too,
  synchronised on the scanner status (a 30 mm strip takes about 50 s at
  1200 dpi; at 2400 dpi the calibration passes alone take about 75 s and an
  A4 page about 15–20 minutes)
- 75, 100, 150 and 200 dpi are produced by downscaling the calibrated 300 dpi
  image in software (Pillow Lanczos), as the Windows driver does as well
- RGB color and grayscale with 8 or 16 bits per channel (`--depth 16`;
  16 bit samples in native byte order, as SANE specifies)
- Lineart (black and white, 1 bit per pixel) from the calibrated gray image
  with an adjustable threshold (`--threshold`, 0–100 %, default 50 %)
- A4 and rectangular selection; software cropping
- Per-column two-point dark/white calibration
- Cancellation requests parking through the Python worker

## Installation

### Packages

Packages are built from this working tree; each was tested by building,
installing and loading the backend in a container of the distribution.

| Distribution | Build | Install |
|---|---|---|
| Debian, Ubuntu, Kubuntu, Mint | `bash packaging/build-deb.sh` | `sudo apt install ./dist/hp200-sane_*.deb` |
| Fedora, openSUSE | `bash packaging/build-rpm.sh` (needs `rpm-build`) | `sudo dnf install ./dist/hp200-sane-*.x86_64.rpm` or `sudo zypper install ...` |
| Arch, Manjaro | `cd packaging/arch && makepkg -si` | (done by `makepkg -i`) |

Prebuilt packages for x86_64 and arm64 are attached to the [releases](https://github.com/Paderman/hp-scanjet200-sane/releases).

GitHub Actions run `make test` on x86_64 and arm64 for every push. To make a
release, set `VERSION`, the RPM spec and both PKGBUILDs to the new version
(a test checks they match), then push a tag `vX.Y.Z`: the release workflow
builds all packages and attaches them with `SHA256SUMS` to a pre-release.
Started by hand without a tag it only builds them, as workflow artifacts.
`packaging/aur/` holds a PKGBUILD and `.SRCINFO` for the AUR that build from
the release tarball (with `make test` in `check()`).

The package manager pulls in the runtime dependencies. Remove a manual
installation first (`sudo bash uninstall.sh`); the Debian package takes over
its calibration profiles. Removing the package keeps the calibration in
`/var/lib/hp200-sane`; `apt purge` removes it. The version is in `VERSION`
(and in the RPM spec and PKGBUILD). The package maintainer is
`HP200_MAINTAINER` or the git user name with a GitHub noreply address; a
personal e-mail address is not put into packages.

### From source

Unpack or clone this repository and open a terminal in its root directory.
Debian, Ubuntu, Kubuntu, Mint:

```bash
sudo apt update
sudo apt install build-essential pkg-config libsane-dev libusb-1.0-0-dev sane-utils python3-usb python3-numpy python3-pil
sudo bash install.sh
```

Other distributions need the same parts (C compiler, pkg-config, SANE and
libusb development files, Python 3 with pyusb, NumPy and Pillow), e.g. Fedora:
`gcc make pkgconf sane-backends-devel libusb1-devel python3-pyusb python3-numpy
python3-pillow`; Arch: `base-devel sane libusb python-pyusb python-numpy
python-pillow`. `install.sh` also updates an existing installation and keeps
the calibration. `sudo bash uninstall.sh` removes it again (`--purge` also
removes the calibration).

`install.sh` runs `make` and `make install` with `PREFIX=/usr/local`.
Packages use `make install` directly, e.g. `make PREFIX=/usr && make install
PREFIX=/usr DESTDIR=pkg UDEVDIR=/usr/lib/udev/rules.d`. The SANE backend goes
to the directory reported by `pkg-config sane-backends` (override with
`SANE_LIBDIR=`), the polkit rule to `/usr/share/polkit-1/actions`.

The scripts and the calibration dialog speak English, German and Czech,
chosen from `LANG` (`HP200_LANG=de|cs|en` overrides it). The texts are in
`lang/<code>.sh`; a new language only needs a copy of `lang/en.sh` with
translated texts (the tests check that every language has all keys).

Reconnect the scanner and check detection as your normal desktop user:

```bash
scanimage -L
```

Expected device: `hp200:usb`. Installation adds a separate backend and does
not replace other drivers or the main `dll.conf`.

## Calibration: required before scanning

No scanner-specific calibration is distributed. Close scanning applications,
place a clean blank white A4 sheet directly on the glass and close the lid.
Then start **HP Scanjet 200/300** from the application menu (Settings). Its
window has three tabs: *Calibration* lists the profiles with date, age and
state; select resolutions and press *Calibrate selected* (the administrator
password is requested, the progress is shown in the window). *Reminder* sets
when scanning suggests to calibrate again, *Info* shows the version and
whether the scanner is connected. Right-clicking the entry offers single
resolutions. The window needs Qt for Python (PySide6 or PyQt6, recommended by
the packages); without it the entry falls back to simple kdialog/zenity
dialogs. Without a desktop the same is available in a terminal:

```bash
sudo hp200-calibrate all      # 300, 600 and 1200 dpi (about 3 minutes)
sudo hp200-calibrate          # 300 dpi only (also used for 75–200 dpi)
sudo hp200-calibrate 600      # 600 dpi only
sudo hp200-calibrate 2400     # 2400 dpi (about 4 minutes, not part of "all")
```

Two short passes per resolution measure dark and white reference. Each
hardware resolution needs its own profile, stored as
`/var/lib/hp200-sane/calibration-<dpi>.npz` (earlier versions used
`/usr/local/share/hp200-sane`; `install.sh` moves them). Do not calibrate
while another scanning program is running. Repeat the calibration if a new
profile is needed: the existing one is replaced only after a successful
measurement. Do not commit profiles to Git.

The lamp ages slowly. When a profile is older than half a year, scanning
shows a reminder to calibrate again: a desktop notification at most once a
day per resolution, and a line in the `scanimage` output. The scan itself is
not affected. The tab *Reminder* of the menu entry **HP Scanjet 200/300** sets
the time (3, 6 or 12 months or never) for the own user account, without a
password; it is stored in `~/.config/hp200-sane/hp200.conf`. The default for all users
is set in `/etc/sane.d/hp200.conf` (package updates keep a changed file):

```
calibration-max-age 180    # days; 0 turns the reminder off
```

### Alignment check (optional)

The image start (top and left paper edge) was measured on one scanner. If
another device cuts off a strip at the top or left edge, or shows a margin
there, the tab *Alignment* of the menu entry **HP Scanjet 200/300** corrects it.
Print the test chart in your language (A4, actual size 100 %) and scan it
twice with *Measure*, face down with the triangle towards the scanner
corner, in either order; the program tells from the paper edges in the image
how the sheet lies:

- pushed all the way against the opposite edge of the glass, so a gap remains
  at the corner: the scanner sees the paper edges and measures where the
  printer put lines A and B. No ruler is needed;
- flush in the corner: where the lines appear now shows where the image
  starts.

The window shows both scans as pictures with the distances, the deviation,
and stores a correction for the device (administrator password) in
`/var/lib/hp200-sane/geometry.conf`; it applies to all resolutions. The
paper edges are found to about 0.1 mm, so deviations below 0.2 mm need no
correction. Without a desktop:
`sudo hp200-calibrate geometry TOP LEFT` (mm, positive: the image starts
further into the sheet) and `sudo hp200-calibrate geometry reset`.

## First scan

Replace the white reference with your document, close the lid, then:

```bash
scanimage -d hp200:usb --mode Color --resolution 300 -l 0 -t 0 -x 210 -y 30 --format=pnm > test.pnm 2> test.log
xdg-open test.pnm
# 16 bit color as TIFF, black and white text page
scanimage -d hp200:usb --mode Color --depth 16 --resolution 600 -x 210 -y 30 --format=tiff > test16.tif
scanimage -d hp200:usb --mode Lineart --threshold 55 --resolution 300 --format=pnm > text.pbm
xsane hp200:usb
```

Scan applications installed as Flatpak or Snap (for example Skanlite from
Flathub) bring their own SANE libraries and do not see this backend; they
will not find the scanner. Use the distribution package instead
(`sudo apt install skanlite`, `sudo dnf install skanlite`, ...).

Use XSane as the normal user, without sudo. Disable frontend automatic color
adjustments for the first comparison with the calibrated Python output.
Image acquisition and decoding finish before pixels reach the frontend, so
XSane may appear busy without progress during acquisition. Preview has no
lower-resolution hardware mode: 75–200 dpi still run the full 300 dpi pass. A Y crop captures down to the crop bottom.
A full A4 page at 600 dpi produces about 217 MB raw data, at 1200 dpi about
870 MB and at 2400 dpi about 3.5 GB; decoding runs in strips, so memory use
stays moderate. Raw data from 512 MB on is kept in /var/tmp instead of /tmp,
which is often a RAM disk. The image itself is large too: an A4 page at
2400 dpi has 19888 × 28064 pixels (1.7 GB in 8 bit RGB), so select only the
area needed.

## HP Scanjet 300

The Scanjet 300 uses the same chip, motor tables and line format as the
Scanjet 200. The model is chosen by the USB product ID; everything above
applies to both, with these differences:

- own USB programs in `driver/data/300`, recorded from the Windows driver
  1.0.48. They contain the complete setup and a single pass, so there are no
  calibration passes at 1200 and 2400 dpi
- `hp_init` is the start-up after plugging in; it does not move the carriage
- a pass starts only if the scanner reports the carriage at home
- red and blue are moved by 1/3 line onto green, which removes most of the
  coloured fringes at horizontal edges. The Scanjet 200 may need the same, but
  this has not been checked
- the 4800 dpi mode of the Windows driver is not supported

Tested on one scanner under Linux Mint 22.3: calibration at 300, 600, 1200 and
2400 dpi, full A4 pages at 300, 600 (72 s), 1200 (200 s) and 2400 dpi (gray,
13 minutes), all modes and depths, partial areas, and cancelling a scan. The
scale is within 0.25 %, and the image start agrees within 0.3 mm between the
resolutions; it is not aligned to the paper edge yet. Without colour
correction, grays look slightly warmer and colours a little paler than with
the Windows driver.

## Status and limits

This section describes the Scanjet 200.

Direct Python capture and calibration have been confirmed on one scanner
under Ubuntu 18.04. Detection through the installed SANE backend has been
confirmed (`hp200:usb`). Full hardware scanning through XSane has not yet been
reported in this project. 600 dpi has been tested on hardware through
`scanimage` (calibration and full A4 scans). With the test chart, the image
start was aligned to the paper top and left edge within 0.05 mm at 300, 600
and 1200 dpi (feed register 0x3d, first sensor column). 1200 dpi has been
tested on hardware with short strips and its calibration. 2400 dpi has been
tested on hardware with strips up to 45 mm, its calibration and the test
chart (image start within 0.3 mm of the paper edge, like 600 dpi). The scale is about 0.15 %
(horizontal) and 0.27 % (vertical) short; this is not corrected.
There is no support for ADF, nonblocking I/O or network/saned operation.
At 2400 dpi the motor needs about 80 ms to stop after each calibration pass;
the replay waits for that (without the wait a later pass sometimes never
started).

## USB captures

`tools/pcap2program.py` converts a Linux usbmon capture (Wireshark/dumpcap on
`usbmonN`) of the Windows driver into the `hp_<dpi>.txt/.bin` replay format;
`--first-pass` stops at the first scan start like `hp_300.txt`; `--sync`
keeps all passes up to the last start and turns the driver's status polling
into WAIT conditions and its pauses into SLEEP (used for 1200/2400 dpi). Captures are
not part of the repository.

`tools/make_testchart.py` creates a printable A4 test chart (reference lines,
rulers, crosses, line pairs, grey wedge); `tools/analyse_testchart.py`
measures a scan of it: start position, scale and skew in millimetres.

C backend tests cover byte streaming, crops, grayscale, 16 bit and lineart parameters,
resolution constraints, repeat scans, invalid geometry and cancellation.
The worker has been compared against the original decoder on real RAW data
with a validated calibration. These tests do not replace hardware testing.

After Cancel, wait for the carriage to park; a new scan may temporarily report
busy. Closing the frontend may wait for USB timeouts and parking. Avoid forced
termination while the carriage is moving. Disconnect USB if it starts hitting
an end stop or produces abnormal mechanical noise.

## Diagnostics and removal

```bash
SANE_DEBUG_DLL=128 scanimage -L 2> detection.log
sudo bash uninstall.sh
```

Worker errors are written to stderr and appear in `test.log`.
For USB permissions reconnect in an active local desktop session.
Uninstall removes this package, including its installed calibration, and
keeps your original Python driver directory and other scanner backends.

## Development

```bash
make
make test
```

Tests use a simulated worker, not a scanner. Never install the test library.
The backend links to the system libusb and uses the system SANE headers.
Source is compiled on the target system, not shipped as a prebuilt binary.

Czech instructions: [README_CZ.txt](README_CZ.txt).
SANE API: https://sane-project.org/html/doc012.html

## License and attribution

MIT; retain the original copyright notice. USB initialization payloads and
Python communication logic derive from the upstream project. Calibration
profiles and user scans are not included. Contributions and hardware reports
are welcome; please distinguish verified behavior from proposed support.
