"""Optional Python 3 host verifier. Reads the ZIP in memory, never runs its files."""
import argparse
import os
import zipfile
import collect as c

def verify_capture(path):
    c.require(os.path.getsize(path) <= 200*c.MIB, "Oversize ZIP")
    data_names = {c.PREFIX+k for k in c.FILES}
    meta = {c.META+k for k in ("target-g3.txt","host-volume.txt","inventory.tsv","slices.tsv")}
    names = data_names | meta
    with zipfile.ZipFile(path, 'r') as z:
        c.require(sorted(z.namelist()) == sorted(names | {"SHA256SUMS"}), "Unexpected ZIP inventory")
        c.require(sum(i.file_size for i in z.infolist()) <= 193*c.MIB, "Oversize capture")
        for i in z.infolist():
            cap = c.LIMIT if i.filename in data_names else 65536
            c.require(0 < i.file_size <= cap and i.compress_type == zipfile.ZIP_DEFLATED,
                      "Invalid archive entry size or compression")
        hashes = {}
        slices = ["path\tppc_offset\tppc_bytes\tcpu_subtype\tfile_type\n"]
        for key in sorted(names):
            data = z.read(key)
            hashes[key] = c.sha(data)
            if key in data_names:
                rel = key[len(c.PREFIX):]
                if rel in c.KNOWN:
                    c.require(hashes[key] == c.KNOWN[rel], "Wrong reference bytes for " + rel)
                else:
                    slices.append(c.check_ppc(data,c.SYSTEM[rel],rel))
            del data
        expected = "".join("%s  %s\n" % (hashes[k],k) for k in sorted(hashes))
        c.require(z.read("SHA256SUMS") == expected.encode("ascii"), "Bad hash manifest")
        c.require(z.read("bench/target-g3.txt") == c.TARGET.encode("ascii"), "Wrong target profile")
        c.require(z.read("bench/slices.tsv") == "".join(slices).encode("ascii"), "Wrong slice metadata")
        return hashes

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture")
    args = parser.parse_args()
    try:
        results = verify_capture(args.capture)
    except (OSError, c.Stop, zipfile.BadZipFile, RuntimeError) as exc:
        parser.error(str(exc))
    print("Capture verified. %d volume files and four metadata files." % len(c.FILES))
    print("s36 SHA-256 " + results["volume/s36/launchd-checkpoint"])
