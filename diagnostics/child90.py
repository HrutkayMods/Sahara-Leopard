"""Run just the packaged Bash child checks under the G4 user account."""
import hashlib
import os
import subprocess
import sys

SCRIPT_HASH = "d613058ca369fff41bcd6097fd47364cd3ba0059e5997edb7a52e4c40de0dbb0"
RESULT = "Host Bash verified. Tokens matched, waited by PID for B=7 C=3 A=0."
EXPECTED = "Sahara 0.90-ChildWait ready. Type s90 acc.\nS90 PASS: tokens OK, waited B=7 C=3 A=0.\n"

def trial():
    path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "c_90.sh")
    if os.path.islink(path) or not os.path.isfile(path):
        raise ValueError("missing or linked script")
    f = open(path,"rb")
    try:
        data = f.read(65537)
    finally:
        f.close()
    if hashlib.sha256(data).hexdigest() != SCRIPT_HASH:
        raise ValueError("unexpected script content")
    # Use the exact checked bytes. Never call s90 or read the test disk here.
    command = data.decode("ascii") + "\n_sahara90_children\n"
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
