"""Run just the packaged Bash child checks under the G4 user account."""
import hashlib
import os
import subprocess
import sys

SCRIPT_HASH = "dafd445169e071c651eed88623ee21534a3617a09e21d397c4e8acccc021d0be"
RESULT = "Host Bash verified. Tokens matched, waited by PID for B=7 C=3 A=0. Pipelines X=32/7/0 Y=32/0/7. Relay=32/0/0/0,32/0/7/0. Normal=0,0 pipefail=7,3. Jobs LR=7,3 RL=3,7. Replace L=7,0,3 R=3,0,7. Limit 0/skip/3 7/0/3 7/7/3. Paired retries 0,1,1,2,2,2,2. Follow-up run,run,run,skip,skip,run,skip. Chain direct,recovered,limited,blocked. Final 7/0 7/7 3/skip. Join 0/0/run 7/0/skip 0/3/skip. Matrix 9 pairs, 1 run, 8 skips. Drain 121/0 0/123 123/121 rejected, 0/0 ran. Sender 5/0 0/5 5/5 blocked, 0/0 passed. Receiver 6, both 56, 7 blocked, 1 ran. Order LR=15/1 RL=15/1. Independent LR=9 RL=11. Groups AB and BA 80/0 then 0/80. Barrier AB and BA each ran 1, skipped 3. Group retry A=2/2 B=2/2 (run/skip). Dual retry AB-BA=1/3 BA-AB=1/3 (run/skip)."
EXPECTED = "Sahara 1.20-ChildDualRetry ready. Type s120 check or s120 acc.\nS120 PASS: tokens OK, waited B=7 C=3 A=0. Pipes X=32/7/0 Y=32/0/7.\nRelay=32/0/0/0,32/0/7/0. Normal=0,0 pipefail=7,3.\nJobs LR=7,3 RL=3,7. Replace L=7,0,3 R=3,0,7.\nLimit 0/skip/3 7/0/3 7/7/3. Paired retries 0,1,1,2,2,2,2.\nFollow-up run,run,run,skip,skip,run,skip.\nChain direct,recovered,limited,blocked.\nFinal 7/0 7/7 3/skip.\nS120 JOIN: 0/0/run 7/0/skip 0/3/skip.\nS120 MATRIX: 9 pairs, 1 run, 8 skips.\nS120 DRAIN: 121/0 0/123 123/121 rejected, 0/0 ran.\nS120 SENDER: 5/0 0/5 5/5 blocked, 0/0 passed.\nS120 RECEIVER: 6, both 56, 7 blocked, 1 ran.\nS120 ORDER: LR=15/1 RL=15/1.\nS120 INDEPENDENT: LR=9 RL=11.\nS120 GROUPS: AB and BA 80/0 then 0/80.\nS120 BARRIER: AB and BA each ran 1, skipped 3.\nS120 RETRY: A=2/2 B=2/2 (run/skip).\nS120 DUAL: AB-BA=1/3 BA-AB=1/3 (run/skip).\n"

def trial():
    path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "c_120.sh")
    if os.path.islink(path) or not os.path.isfile(path):
        raise ValueError("missing or linked script")
    f = open(path,"rb")
    try:
        data = f.read(65537)
    finally:
        f.close()
    if hashlib.sha256(data).hexdigest() != SCRIPT_HASH:
        raise ValueError("unexpected script content")
    # Use the exact checked bytes. Never call s120 or read the test disk here.
    command = data.decode("ascii") + "\n_sahara120_children\n"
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
