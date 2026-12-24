#!/bin/bash
set -eu
set -o pipefail
test "$#" -eq 0 && test "$EUID" != 0 || { echo "Run without sudo or arguments."; exit 1; }
pkg="$(cd "$(/usr/bin/dirname "$0")" && pwd -P)"
desktop="$(cd "$HOME/Desktop" && pwd -P)"
case "$pkg" in "$desktop"/*) ;; *) echo "Extract on the G4 Desktop first."; exit 1;; esac
case "$desktop" in /Volumes/*) echo "Use the G4 internal Desktop."; exit 1;; esac
test -f "$pkg/stage168.py" && test ! -L "$pkg/stage168.py" || exit 1
cd /
rootdev="$(/usr/bin/stat -f %d /)"
for dest in "$desktop" "$pkg" "$pkg/stage168.py" "$pkg/c.sh"; do
    dev="$(/usr/bin/stat -f %d "$dest")"
    test -n "$dev" && test "$dev" = "$rootdev" || { echo "Use the G4 startup disk."; exit 1; }
done
umask 077
tmp="$(/usr/bin/mktemp "$desktop/.Sahara-1.68.XXXXXX")"
trap '/bin/rm -f "$tmp"' EXIT
rc=0
echo "G4 only. Keep the SSD unplugged. Use only the same 1.67 FireWire spare."
/usr/bin/sudo /usr/bin/python -E -S "$pkg/stage168.py" 2>&1 | /usr/bin/tee "$tmp" || rc=$?
report="$desktop/Sahara-1.68-report.txt"
n=0
while [ -e "$report" ] || [ -L "$report" ]; do
    n=$((n+1))
    report="$desktop/Sahara-1.68-report-$n.txt"
done
/bin/ln "$tmp" "$report"
if [ "$rc" != 0 ]; then echo "STOP. Keep the spare on the G4."; fi
echo "Report saved to $report"
exit "$rc"
