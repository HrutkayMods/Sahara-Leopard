#!/bin/bash
set -eu
set -o pipefail
test "$EUID" != 0 && test "$#" -le 1 || { echo "Run as your normal user."; exit 1; }
action="${1:-check}"
case "$action" in check|status|arm|restore) ;; *) echo "Use check, status, arm or restore."; exit 2;; esac
pkg="$(cd "$(/usr/bin/dirname "$0")" && pwd -P)"
desktop="$(cd "$HOME/Desktop" && pwd -P)"
case "$pkg" in "$desktop"/*) ;; *) echo "Extract on the G4 Desktop first."; exit 1;; esac
case "$desktop" in /Volumes/*) echo "Use the G4 internal Desktop."; exit 1;; esac
src="$pkg/startup400.py"
test -f "$src" && test ! -L "$src" || exit 1
cd /
rootdev="$(/usr/bin/stat -f %d /)"
for dest in "$desktop" "$pkg" "$src"; do
    dev="$(/usr/bin/stat -f %d "$dest")"
    test -n "$dev" && test "$dev" = "$rootdev" || { echo "Use the G4 startup disk."; exit 1; }
done
umask 077
tmp="$(/usr/bin/mktemp "$desktop/.Sahara-4.0.0-PID1.XXXXXX")"
trap '/bin/rm -f "$tmp"' EXIT
# Read the fixed local source once. Verify the same bytes that will run.
runner='import sys
sys.path = [p for p in sys.path if p.startswith("/")]
import hashlib
data=open(sys.argv[1],"rb").read(262145)
if hashlib.sha256(data).hexdigest()!="b40e676741ed8bf046a7eb2602b0b5a1aa40593990f4ab9e75c11babbab0c9eb":
    sys.exit("STOP. Source mismatch. Extract the original ZIP again.")
sys.argv=sys.argv[1:]
eval(compile(data,sys.argv[0],"exec"))'
rc=0
case "$action" in
    check|status)
        /usr/bin/python -E -S -c "$runner" "$src" "$action" "$desktop" 2>&1 | /usr/bin/tee "$tmp" || rc=$? ;;
    arm|restore)
        test -t 0 || { echo "Use an interactive Terminal."; exit 1; }
        /usr/bin/sudo /usr/bin/python -E -S -c "$runner" "$src" "$action" "$desktop" 2>&1 | /usr/bin/tee "$tmp" || rc=$? ;;
esac
report="$desktop/Sahara-4.0.0-PID1-$action.txt"
n=0
while [ -e "$report" ] || [ -L "$report" ]; do
    n=$((n+1))
    report="$desktop/Sahara-4.0.0-PID1-$action-$n.txt"
done
/bin/ln "$tmp" "$report"
echo "Report file: $report"
if [ "$rc" != 0 ]; then echo "STOP. Do not boot. Keep the spare on the G4."; fi
exit "$rc"
