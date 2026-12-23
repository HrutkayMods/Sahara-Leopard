#!/bin/bash
# Publish a completed report only after the installer or verifier exits.
set -eu
umask 077
cd "$(dirname "$0")"
PKG="$(pwd -P)"
VOL=/Volumes/SorbetG3-Test
DEST="$VOL/s121"
if [ -L "$DEST" ]; then
    echo "Refusing a linked /s121. Leave the disk on the G4." >&2
    exit 1
fi
if [ -e "$DEST" ]; then
    echo "Existing /s121 found. Checking it without reinstalling."
    action=verify
else
    echo "Preparing a new /s121 on $VOL."
    action=install
fi
sudo -v
export PYTHONDONTWRITEBYTECODE=1
tmp="$(mktemp "$HOME/Desktop/.Sahara-1.21.XXXXXX")"
trap 'rm -f "$tmp"' EXIT
rc=0
if [ "$action" = install ]; then
    bash "$PKG/install_childsharedstatus.sh" > "$tmp" 2>&1 || rc=$?
else
    set +e
    (
        set -eu
        set -o pipefail
        device="$(mount | python "$PKG/volume75.py" verify)"
        test -d "$DEST"
        for path in "$VOL" "$DEST" "$VOL/sbin" "$VOL/sbin/launchd" "$PKG/expected-08-shell" "$PKG/c_121.sh"; do
            test ! -L "$path"
        done
        python "$PKG/check_overlays.py"
        python "$PKG/check_previous.py"
        python "$PKG/child79.py"
        python "$PKG/child81.py"
        python "$PKG/child82.py"
        python "$PKG/child83.py"
        python "$PKG/child84.py"
        python "$PKG/child85.py"
        python "$PKG/child86.py"
        python "$PKG/child87.py"
        python "$PKG/child88.py"
        python "$PKG/child89.py"
        python "$PKG/waitcheck121.py"
        python "$PKG/child91.py"
        python "$PKG/child92.py"
        python "$PKG/child93.py"
        python "$PKG/child94.py"
        python "$PKG/child95.py"
        python "$PKG/child96.py"
        python "$PKG/child97.py"
        python "$PKG/child98.py"
        python "$PKG/child99.py"
        sudo cmp "$VOL/sbin/launchd" "$PKG/expected-08-shell"
        python "$PKG/verify121.py"
        python "$PKG/milestone71.py"
        python "$PKG/mountcheck72.py"
        python "$PKG/sourcecheck73.py"
        mount | python "$PKG/volume75.py" verify "$device" >/dev/null
    ) > "$tmp" 2>&1
    rc=$?
    set -e
fi
if [ "$rc" = 0 ]; then
    python "$PKG/report121.py" "$action" < "$tmp" >> "$tmp" 2>&1 || rc=$?
fi
if [ "$rc" = 0 ]; then
    echo "Report check passed. All expected results are present in order." >> "$tmp"
    if [ "$action" = install ]; then
        echo "s121 verified. Keep the disk on the G4." >> "$tmp"
    else
        echo "s121 verified in place. Keep the disk on the G4." >> "$tmp"
    fi
else
    echo "Check stopped (exit $rc). Keep the disk on the G4." >> "$tmp"
fi
report="$HOME/Desktop/Sahara-1.21-report.txt"
n=0
while [ -e "$report" ] || [ -L "$report" ]; do
    n=$((n+1))
    report="$HOME/Desktop/Sahara-1.21-report-$n.txt"
done
# Same-directory hard link publishes the whole file and cannot replace a report.
ln "$tmp" "$report"
tail -12 "$report"
echo "Report saved to $report"
exit "$rc"
