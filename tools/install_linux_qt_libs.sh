#!/bin/sh
# The system libraries Qt needs on Ubuntu, for the tests and the Linux bundle.
# The GitHub workflows run it on their Ubuntu machines; run it once on your own to build there.
set -e
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
    libegl1 libgl1 libglib2.0-0 libfontconfig1 libdbus-1-3 \
    libxkbcommon0 libxkbcommon-x11-0 \
    libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
    libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 \
    file
