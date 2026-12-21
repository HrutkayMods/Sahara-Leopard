#!/bin/bash
# Use only the internal system tools. No sudo or installation.
set -eu
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export LC_ALL=C
umask 077
cd -P "$(dirname "$0")"
exec /usr/bin/python -E -S ./collect.py
