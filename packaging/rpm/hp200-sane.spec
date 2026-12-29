# RPM package for Fedora and openSUSE.
#   bash packaging/build-rpm.sh     (creates the source tarball, runs rpmbuild)
Name:           hp200-sane
Version:        0.3.4
Release:        1%{?dist}
Summary:        SANE backend for the HP Scanjet 200/300 flatbed scanner
License:        MIT
URL:            https://github.com/monteko/hp-scanjet200-sane
Source0:        %{name}-%{version}.tar.gz

BuildRequires:  gcc
BuildRequires:  make
BuildRequires:  pkgconfig(sane-backends)
BuildRequires:  pkgconfig(libusb-1.0)
BuildRequires:  pkgconfig(udev)

Requires:       sane-backends
Requires:       python3
Requires:       python3-pyusb
Requires:       python3-numpy
%if 0%{?suse_version}
Requires:       python3-Pillow
%else
Requires:       python3-pillow
%endif
Recommends:     polkit
Recommends:     (python3-pyside6 or python3-pyqt6 or python3-PyQt6)
Recommends:     (kdialog or zenity)

%description
Experimental SANE backend for the HP Scanjet 200/300 (USB 03f0:1c05,
03f0:1d05). It replays the USB programs of the Windows driver: 300, 600 and
1200 dpi in hardware, 75 to 200 dpi scaled from 300 dpi, colour and greyscale.

After installation calibrate once with a white A4 sheet: menu entry
"HP Scanjet 200/300" or "sudo hp200-calibrate all".

%global udevdir %(pkg-config --variable=udevdir udev)

%prep
%autosetup

%build
%make_build PREFIX=%{_prefix} CFLAGS="%{optflags}" LDFLAGS="%{?build_ldflags}"

%install
%make_install PREFIX=%{_prefix} SANE_LIBDIR=%{_libdir}/sane UDEVDIR=%{udevdir}/rules.d

%post
udevadm control --reload-rules >/dev/null 2>&1 || :
udevadm trigger --subsystem-match=usb --attr-match=idVendor=03f0 >/dev/null 2>&1 || :

%postun
udevadm control --reload-rules >/dev/null 2>&1 || :

%files
%license LICENSE
%doc README.md UPSTREAM.txt
%{_bindir}/hp200-calibrate
%{_bindir}/hp200-calibrate-gui
%{_bindir}/hp200-settings
%{_libdir}/sane/libsane-hp200.so
%{_libdir}/sane/libsane-hp200.so.1
%dir %{_sysconfdir}/sane.d/dll.d
%config(noreplace) %{_sysconfdir}/sane.d/dll.d/hp200
%config(noreplace) %{_sysconfdir}/sane.d/hp200.conf
%{udevdir}/rules.d/70-hp200-sane.rules
%{_datadir}/applications/hp200-calibrate.desktop
%{_datadir}/polkit-1/actions/io.github.hp200sane.calibrate.policy
%{_datadir}/hp200-sane/
%dir %{_sharedstatedir}/hp200-sane

%changelog
* Sat Dec 12 2026 hp200-sane <noreply@users.noreply.github.com> - 0.3.4-1
- Alignment check with the test chart, no ruler needed

* Sat Dec 12 2026 hp200-sane <noreply@users.noreply.github.com> - 0.3.3-1
- Calibration reminder, settings window "HP Scanjet 200"

* Fri Dec 11 2026 hp200-sane <noreply@users.noreply.github.com> - 0.3.2-1
- 2400 dpi

* Fri Dec 11 2026 hp200-sane <noreply@users.noreply.github.com> - 0.3.1-1
- 16 bit per channel output, Lineart mode with threshold

* Thu Dec 10 2026 hp200-sane <noreply@users.noreply.github.com> - 0.3.0-1
- Native 600 and 1200 dpi, calibration menu entry, packages
