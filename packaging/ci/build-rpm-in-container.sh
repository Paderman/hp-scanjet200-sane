#!/bin/bash
# Build the RPM inside a Fedora or openSUSE container; used by the release
# workflow and usable locally:
#   docker run --rm -v "$PWD":/src:ro -v "$PWD/dist":/out fedora:latest bash /src/packaging/ci/build-rpm-in-container.sh
set -euo pipefail
. /etc/os-release
case $ID in
 fedora)
  dnf -y -q install rpm-build gcc make pkgconf-pkg-config sane-backends-devel \
   libusb1-devel systemd-devel git tar >/dev/null
  suffix= ;;
 opensuse*)
  zypper -q -n install rpm-build gcc make 'pkgconfig(udev)' 'pkgconfig(sane-backends)' \
   'pkgconfig(libusb-1.0)' git tar gzip >/dev/null
  suffix=.opensuse ;;
 *) echo "unsupported distribution: $ID" >&2; exit 1 ;;
esac
cp -a /src /build
cd /build
git config --global --add safe.directory /build
bash packaging/build-rpm.sh >/dev/null
version=$(cat VERSION)
for rpm in dist/hp200-sane-"$version"-*.rpm; do
 case $rpm in *debuginfo*|*debugsource*) continue ;; esac
 name=${rpm##*/}
 if [[ $name == *.src.rpm ]]; then
  [[ $ID == fedora && $(uname -m) == x86_64 ]] || continue   # one source RPM is enough
 elif [[ -n $suffix ]]; then
  name=${name%.$(uname -m).rpm}$suffix.$(uname -m).rpm
 fi
 cp "$rpm" "/out/$name"
done
ls /out
