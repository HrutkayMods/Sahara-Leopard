"""Run just the packaged Bash child checks under the G4 user account."""
import hashlib
import os
import subprocess
import sys

SCRIPT_HASH = "01c56a5cb34aef0285a47b60a3574245ab5218e84d92b89c93cf5e8ebd29b959"
RESULT = "Host Bash verified. Tokens matched, waited by PID for B=7 C=3 A=0. Pipelines X=32/7/0 Y=32/0/7. Relay=32/0/0/0,32/0/7/0. Normal=0,0 pipefail=7,3. Jobs LR=7,3 RL=3,7. Replace L=7,0,3 R=3,0,7. Limit 0/skip/3 7/0/3 7/7/3. Paired retries 0,1,1,2,2,2,2. Follow-up run,run,run,skip,skip,run,skip. Chain direct,recovered,limited,blocked. Final 7/0 7/7 3/skip. Join 0/0/run 7/0/skip 0/3/skip."
EXPECTED = "Sahara 1.10-ChildJobJoin ready. Type s110 check or s110 acc.\nS110 PASS: tokens OK, waited B=7 C=3 A=0. Pipes X=32/7/0 Y=32/0/7.\nRelay=32/0/0/0,32/0/7/0. Normal=0,0 pipefail=7,3.\nJobs LR=7,3 RL=3,7. Replace L=7,0,3 R=3,0,7.\nLimit 0/skip/3 7/0/3 7/7/3. Paired retries 0,1,1,2,2,2,2.\nFollow-up run,run,run,skip,skip,run,skip.\nChain direct,recovered,limited,blocked.\nFinal 7/0 7/7 3/skip.\nS110 JOIN: 0/0/run 7/0/skip 0/3/skip.\n"

def trial():
    path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "c_110.sh")
    if os.path.islink(path) or not os.path.isfile(path):
        raise ValueError("missing or linked script")
    f = open(path,"rb")
    try:
        data = f.read(65537)
    finally:
        f.close()
    if hashlib.sha256(data).hexdigest() != SCRIPT_HASH:
        raise ValueError("unexpected script content")
    # Use the exact checked bytes. Never call s110 or read the test disk here.
    command = data.decode("ascii") + "\n_sahara110_children\n"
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
