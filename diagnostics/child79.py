"""Local process baseline. No launchd jobs, disk access or boot changes."""
import os
import select
import subprocess
import sys

CHILD = """
import os, signal, sys
signal.alarm(12)
os.write(1, "READY".encode("ascii"))
if os.read(0, 1) != "Q".encode("ascii"):
    sys.exit(2)
sys.exit(int(sys.argv[1]))
"""
RESULTS = (
    "Host Python child ready, released and reaped with exit 0.",
    "Host Python child ready, released and reaped with expected exit 7.")

def trial(status):
    if status not in (0,7):
        raise ValueError("unexpected child test")
    child = subprocess.Popen([sys.executable,"-E","-S","-c",CHILD,str(status)],
                             stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                             close_fds=True,bufsize=0)
    try:
        if not select.select([child.stdout],[],[],10)[0]:
            raise ValueError("child readiness timeout")
        if os.read(child.stdout.fileno(),5)!="READY".encode("ascii"):
            raise ValueError("child readiness missing")
        if child.poll() is not None:
            raise ValueError("child exited before release")
        if os.write(child.stdin.fileno(),"Q".encode("ascii"))!=1:
            raise ValueError("child release failed")
        child.stdin.close()
        if child.wait()!=status:
            raise ValueError("unexpected child status")
    finally:
        if not child.stdin.closed:
            child.stdin.close()
        child.wait()
        child.stdout.close()
    return True

if __name__=="__main__":
    try:
        for code, message in zip((0,7),RESULTS):
            trial(code)
            sys.stdout.write(message+"\n")
    except (IOError,OSError,ValueError,select.error):
        sys.stderr.write("Host child check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
