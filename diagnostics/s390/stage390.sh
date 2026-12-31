#!/bin/bash
set -eu
set -o pipefail
test "$EUID" != 0 || { echo "Run as a normal user."; exit 1; }
if [ "$#" -gt 1 ] || { [ "$#" = 1 ] && [ "$1" != check ]; }; then
    echo "Use bash stage390.sh or bash stage390.sh check"; exit 1
fi
pkg="$(cd "$(/usr/bin/dirname "$0")" && pwd -P)"
desktop="$(cd "$HOME/Desktop" && pwd -P)"
case "$pkg" in "$desktop"/*) ;; *) echo "Extract on the G4 Desktop first."; exit 1;; esac
case "$desktop" in /Volumes/*) echo "Use the G4 internal Desktop."; exit 1;; esac
src="$pkg/stage390.py"
test -f "$src" && test ! -L "$src" || exit 1
cd /
rootdev="$(/usr/bin/stat -f %d /)"
test -f "$pkg/c.sh" && test ! -L "$pkg/c.sh" || exit 1
for dest in "$desktop" "$pkg" "$src" "$pkg/c.sh"; do
    dev="$(/usr/bin/stat -f %d "$dest")"
    test -n "$dev" && test "$dev" = "$rootdev" || { echo "Use the G4 startup disk."; exit 1; }
done
umask 077
tmp="$(/usr/bin/mktemp "$desktop/.Sahara-3.9.0.XXXXXX")"
trap '/bin/rm -f "$tmp"' EXIT
# Read the fixed local source once. Verify the same bytes that will run.
runner='import sys
sys.path = [p for p in sys.path if p.startswith("/")]
import hashlib
data=open(sys.argv[1],"rb").read(262145)
if hashlib.sha256(data).hexdigest()!="c4f50fe1bfec5eeb0136247b021ff49c4a05ea57b2b596824390b71607382c98":
    sys.exit("STOP. Source mismatch. Extract the original ZIP again.")
sys.argv=sys.argv[1:]
eval(compile(data,sys.argv[0],"exec"))'
rc=0
echo "Sahara 3.9.0. G4 only. Connect only the restored FireWire test disk."
run_stage390() {
    /usr/bin/sudo /usr/bin/python -E -S -c "$runner" "$src" "$@" || return $?
    if [ "$#" -eq 0 ]; then
        /usr/bin/python -E -S -c "$runner" "$src" backup || return $?
    fi
    return 0
}
run_stage390 "$@" 2>&1 | /usr/bin/tee "$tmp" || rc=$?

report="$desktop/Sahara-3.9.0-report.txt"
n=0
while [ -e "$report" ] || [ -L "$report" ]; do
    n=$((n+1))
    report="$desktop/Sahara-3.9.0-report-$n.txt"
done
/bin/ln "$tmp" "$report"
echo "Report file: $report"
if [ "$rc" != 0 ]; then echo "STOP. Do not boot. Check the report on the G4."; fi
exit "$rc"
