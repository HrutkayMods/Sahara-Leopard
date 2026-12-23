#!/bin/bash
# G4 internal boot only. Install a fresh, inactive diagnostic copy.
set -eu
set -o pipefail
VOL="/Volumes/SorbetG3-Test"
PKG="$(cd "$(dirname "$0")" && pwd -P)"
DEST="$VOL/s121"
trap 'echo "Stopped at installer line $LINENO. Keep the disk on the G4 and review the report." >&2' ERR
# The shell opens the input as the invoking user. Run the fixed writer
# from / with system libraries only. Do not import package code as root.
copy_new() (
    cd /
    sudo /usr/bin/python -E -S -c '
import os, sys, stat, hashlib, errno
root = "/Volumes/SorbetG3-Test"
stage = root + "/s121"
files = {
    "c.sh": ("0644", "62cc9f72c5d479f3fe4ca1a74b8f48af64e7c8fd38e9345ece27c6f88108747e"),
    "launchd-checkpoint": ("0755", "d4681dcb266d959dc733c581f96e0e8b5aef485910972db91ea689a38d338081"),
    "libbsm.dylib": ("0755", "cd92a12fa11045a53f23da1592468cb69f1b19d0a3ba27d589f79fa64df9859c")
}
if len(sys.argv)!=2 or sys.argv[1] not in files:
    sys.exit("Unexpected destination name.")
name = sys.argv[1]
mode, digest = files[name]
data = getattr(sys.stdin, "buffer", sys.stdin).read(8388609)
if len(data)>8388608 or hashlib.sha256(data).hexdigest()!=digest:
    sys.exit("Source bytes changed before creation of "+name)
if os.path.realpath(stage)!=stage:
    sys.exit("Linked destination directory.")
os.chdir(stage)
info = os.stat(".")
if (os.getcwd()!=stage or info.st_dev!=os.stat(root).st_dev or
        stat.S_IMODE(info.st_mode)!=int("755",8)):
    sys.exit("Unexpected destination directory.")
os.umask(int("022",8))
try:
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, int(mode,8))
except OSError:
    if sys.exc_info()[1].errno==errno.EEXIST:
        sys.exit("Destination already exists. Preserved s121/"+name)
    raise
try:
    while data:
        count = os.write(fd,data)
        if count<=0:
            sys.exit("Short write to s121/"+name)
        data = data[count:]
    os.fsync(fd)
finally:
    os.close(fd)
sys.stdout.write("Created s121/"+name+" exclusively.\n")
' "$1" < "$2"
)

device="$(mount | python "$PKG/volume75.py" install)"
test -d "$VOL"
test ! -L "$VOL"
test -d "$VOL/sbin"
test ! -L "$VOL/sbin"
for name in launchd launchd.original; do
    test -f "$VOL/sbin/$name"
    test ! -L "$VOL/sbin/$name"
done
for path in "$DEST" "$PKG/generated"; do
    if [ -e "$path" ] || [ -L "$path" ]; then
        echo "Stop. $path already exists. No files overwritten." >&2
        exit 1
    fi
done
test -f "$PKG/c_121.sh"
test ! -L "$PKG/c_121.sh"
test -f "$PKG/expected-08-shell"
test ! -L "$PKG/expected-08-shell"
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
python "$PKG/milestone71.py"
python "$PKG/mountcheck72.py"
python "$PKG/sourcecheck73.py"
sudo cmp "$VOL/sbin/launchd" "$PKG/expected-08-shell"
python "$PKG/prepare_childsharedstatus121.py" --root "$VOL" --output "$PKG/generated"
python "$PKG/prepare_childsharedstatus121.py" --root "$VOL" --output "$PKG/generated" --check
umask 022
mount | python "$PKG/volume75.py" install "$device" >/dev/null
sudo mkdir -m 755 "$DEST"
python "$PKG/verify121.py" --empty
for name in launchd-checkpoint libbsm.dylib; do
    mount | python "$PKG/volume75.py" install "$device" >/dev/null
    python "$PKG/verify121.py" --before-copy "$name"
    copy_new "$name" "$PKG/generated/$name"
    sudo cmp "$PKG/generated/$name" "$DEST/$name"
done
mount | python "$PKG/volume75.py" install "$device" >/dev/null
python "$PKG/verify121.py" --before-copy c.sh
copy_new c.sh "$PKG/c_121.sh"
sudo cmp "$PKG/c_121.sh" "$DEST/c.sh"
sudo cmp "$VOL/sbin/launchd" "$PKG/expected-08-shell"
sync
echo "Starting post-sync readback."
mount | python "$PKG/volume75.py" install "$device" >/dev/null
python "$PKG/check_overlays.py"
python "$PKG/verify121.py" --readback
python "$PKG/milestone71.py"
python "$PKG/mountcheck72.py"
python "$PKG/sourcecheck73.py"
sudo cmp "$VOL/sbin/launchd" "$PKG/expected-08-shell"
mount | python "$PKG/volume75.py" install "$device" >/dev/null
echo "Post-sync readback complete. Supervisor matches the 0.8 reference."
echo "Sahara Leopard 1.21-ChildSharedStatus installed in /s121 only."
