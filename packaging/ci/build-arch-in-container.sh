#!/bin/bash
# Build the Arch package inside an archlinux container (x86_64 only):
#   docker run --rm -v "$PWD":/src:ro -v "$PWD/dist":/out archlinux:latest bash /src/packaging/ci/build-arch-in-container.sh
set -euo pipefail
pacman -Syu --noconfirm --needed base-devel sane libusb python python-pyusb python-numpy \
 python-pillow git >/dev/null
useradd -m builder
cp -a /src /home/builder/src
chown -R builder /home/builder/src
cd /home/builder/src/packaging/arch
su builder -c 'makepkg -f --nodeps' >/dev/null
cp hp200-sane-[0-9]*-x86_64.pkg.tar.zst /out/   # without the -debug package
ls /out
