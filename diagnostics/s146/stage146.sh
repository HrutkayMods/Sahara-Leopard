#!/bin/bash
set -eu
test "$#" -eq 0 && test "$EUID" != 0 || { echo "Run without sudo or arguments."; exit 1; }
pkg="$(cd "$(/usr/bin/dirname "$0")" && pwd -P)"
desktop="$(cd "$HOME/Desktop" && pwd -P)"
case "$pkg" in "$desktop"/*) ;; *) echo "Extract on the G4 Desktop first."; exit 1;; esac
case "$desktop" in /Volumes/*) echo "Use the G4 internal Desktop."; exit 1;; esac
test -f "$pkg/startup146.py" && test ! -L "$pkg/startup146.py" || exit 1
cd /
rootdev="$(/usr/bin/stat -f %d /)"
for dest in "$desktop" "$pkg" "$pkg/startup146.py"; do
    dev="$(/usr/bin/stat -f %d "$dest")"
    test -n "$dev" && test "$dev" = "$rootdev" || { echo "Use the G4 startup disk."; exit 1; }
done
umask 077
tmp="$(/usr/bin/mktemp "$desktop/.Sahara-1.46A.XXXXXX")"
trap '/bin/rm -f "$tmp"' EXIT
rc=0
/usr/bin/python -E -S "$pkg/startup146.py" >"$tmp" 2>&1 || rc=$?
report="$desktop/Sahara-1.46A-report.txt"
n=0
while [ -e "$report" ] || [ -L "$report" ]; do
    n=$((n+1))
    report="$desktop/Sahara-1.46A-report-$n.txt"
done
/bin/ln "$tmp" "$report"
/bin/cat "$report"
echo "Report saved to $report"
echo "Leave the spare on the G4. No G3 boot for 1.46A."
exit "$rc"
