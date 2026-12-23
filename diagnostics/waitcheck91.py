"""Run just the packaged Bash child checks under the G4 user account."""
import hashlib
import os
import subprocess
import sys

SCRIPT_HASH = "ac02bec116c19b19884f5dd9e238e12e3338cc91681c51af718d53446fc615d3"
RESULT = "Host Bash verified. Tokens matched, waited by PID for B=7 C=3 A=0."
EXPECTED = "Sahara 0.91-ChildStreams ready. Type s91 acc.\nS91 PASS: tokens OK, waited B=7 C=3 A=0.\n"

def trial():
    path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "c_91.sh")
    if os.path.islink(path) or not os.path.isfile(path):
        raise ValueError("missing or linked script")
    f = open(path,"rb")
    try:
        data = f.read(65537)
    finally:
        f.close()
    if hashlib.sha256(data).hexdigest() != SCRIPT_HASH:
        raise ValueError("unexpected script content")
    # Use the exact checked bytes. Never call s91 or read the test disk here.
    command = data.decode("ascii") + "\n_sahara91_children\n"
    child = subprocess.Popen(["/bin/bash","--noprofile","--norc","-c",command],
                             env={"PATH":"/usr/bin:/bin","LC_ALL":"C"},
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True)
    out, err = child.communicate()
    if child.returncode != 0 or err or out != EXPECTED.encode("ascii"):
        raise ValueError("unexpected Bash child output or status")
    return True

if __name__ == "__main__":
    try:
        trial()
        sys.stdout.write(RESULT+"\n")
    except (ValueError,IOError,OSError):
        sys.stderr.write("Host Bash check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
