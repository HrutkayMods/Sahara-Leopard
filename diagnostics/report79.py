"""Check the completed G4 transcript before the wrapper adds a success line."""
import re
import sys
import check_overlays
import child79
import verify79

def expected(action, volume, earlier):
    overlays = ["Verified "+folder+"/"+row[0]
                for folder in ("control","patched") for row in check_overlays.EXPECTED]
    overlays.append("All ten 0.7 overlay copies match the successful preparation report.")
    refs = ["Verified s70 reference. All three hashes and modes match.",
            "Verified mount helper and library. Both hashes match and mount is executable.",
            "Verified both s36 inputs and both original system files by SHA-256."]
    build = ["Checked 1916 addresses, 2276 call states, 9 syscall sites.",
             "Reachable imports "+", ".join(sorted(verify79.prep.SAFE_IMPORTS)),
             "Verified 503 changed PPC words. ChildLifecycle checkpoint SHA256 "+verify79.INSTALLED[1][2]]
    files = ["Verified s79 layout. Mode 0755, exactly three regular files, one link each."]
    for name, mode, digest in verify79.INSTALLED:
        files.extend(["Readback s79/"+name+" SHA256 "+digest, "Verified s79/"+name+" mode "+mode])
    start = [volume]+overlays+earlier+list(child79.RESULTS)
    if action == "install":
        copies = []
        for item in verify79.COPY_ORDER:
            copies.extend([volume,"Verified source and destination before copying "+item+".","Created s79/"+item+" exclusively."])
        prepare = ["Verified "+name for name, digest in verify79.prep.FILES]+build
        return (start+refs+prepare+["Preparation complete."]+prepare+
                ["Verification complete.",volume,"Verified empty s79 directory, mode 0755, on the test volume."]+
                copies+["Starting post-sync readback.", volume]+overlays+files+refs+
                [volume,"Post-sync readback complete. Supervisor matches the 0.8 reference.",
                 "Sahara Leopard 0.79-ChildLifecycle installed in /s79 only."])
    if action == "verify":
        return (start+build+["Verified s79/launchd-checkpoint","Verified s79/libbsm.dylib",
                "Verified s79/c.sh"]+files+["Verification complete."]+refs+[volume])
    raise ValueError("unknown report type")

def check(action, data):
    if not data.endswith("\n") or len(data)>65536:
        raise ValueError("incomplete or oversized report")
    lines = data.splitlines()
    if not lines or not re.match(r"^Verified local HFS test volume on /dev/disk[0-9]+(s[0-9]+)*\.$",lines[0]):
        raise ValueError("missing initial volume check")
    earlier = [line for line in lines if line.startswith("Earlier ")]
    if len(earlier)!=3:
        raise ValueError("expected three earlier script observations")
    for number, line in zip(("45","46","47"),earlier):
        if not re.match(r"^Earlier s"+number+r"/c\.sh (mode [0-7]{4}, content (matches|DIFFERS from) package|unavailable|skipped \((linked path|unexpected file)\))$",line):
            raise ValueError("unexpected earlier script observation")
    want = expected(action, lines[0], earlier)
    for index in range(len(want)):
        if index>=len(lines) or lines[index]!=want[index]:
            raise ValueError("missing or unexpected result at line %d" % (index+1))
    if len(lines)!=len(want):
        raise ValueError("unexpected extra results")
    return True

if __name__=="__main__":
    try:
        if len(sys.argv)!=2:
            raise ValueError("expected install or verify")
        check(sys.argv[1],sys.stdin.read(65537))
    except (IOError,ValueError):
        sys.stderr.write("Report check stopped. "+str(sys.exc_info()[1])+"\n")
        sys.exit(1)
