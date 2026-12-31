"""Offline only. Uses temporary directories and synthetic Mach-O records."""
import re,struct,contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage430 as s

HERE=Path(__file__).resolve().parent
MOUNTS="root_device on / (hfs, local, read-only, journaled)\ndevfs on /dev (devfs, local)"

class Console(unittest.TestCase):
    def check(self,cmd="s430 c",mount=MOUNTS,pid=True,fail="",keys="ok\n",**env):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text().replace("DYLD_","FAKE_")
            src=src.replace("[ -L /bin ]","[ -L "+tmp+"/bin ]")
            src=src.replace("HOME=/dev HISTFILE","HOME="+tmp+" HISTFILE")
            traces=["dyld: loaded: /bin/bash"]+["dyld: loaded: /SaharaCompat07/patched/"+n for n in ("libiconv.2.dylib","libncurses.5.4.dylib","libgcc_s.1.dylib","libSystem.B.dylib","libmathCommon.A.dylib")]
            if fail=="shelllib":traces.pop()
            src=src.replace("(exec -a","("+"".join("echo '"+x+"'; " for x in traces)+"exec -a")
            # Simulate the second dyld startup independently of the first.
            import shlex
            if fail!="image2":
                trace2="\n".join(traces)+"\n"
                src=src.replace('    _s430_child\n}', '    body+='+shlex.quote("printf '%s' "+shlex.quote(trace2)+"\n")+'\n    _s430_child\n}')
                if fail!="feed2":
                    cmd2="exec -a -sh /bin/bash --noprofile --norc"
                    src=src.replace("'"+cmd2+"'",shlex.quote("printf '%s' "+shlex.quote(trace2)+"\n"+cmd2))
            if fail=="diffparent":src=src.replace('parent=$gate_ppid','parent=1')
            if fail=="repeatkid":src=src.replace('first=$gate_pid','first=7').replace('= "$gate_ppid" ] &&', '= "$gate_ppid" ] &&').replace('    [ "$parent" = "$gate_ppid" ]','    gate_pid=7\n    [ "$parent" = "$gate_ppid" ]')
            if fail=="bogusdecision":src=src.replace("printf 'S430 DECISION resume","printf 'S430 DECISION limit")
            if fail=="extraattempt":src=src.replace("printf 'S430 SECOND","printf 'S430 SECOND\\nS430 SECOND")
            if fail=="misswait":src=src.replace("shared_rc=$rc", "shared_rc=0")
            if fail=="relaypid":src=src.replace("export S430_PARENT=$$","export S430_PARENT=0")
            if fail=="relayline":src=src.replace('fixed input" ] || exit 90','bad input" ] || exit 90')
            if fail=="relayfile":src=src.replace("297) ending='/s193/file", "297) ending='exit 41; /s193/file")
            if fail=="relayusage":src=src.replace("298) ending='/s214/launchctl bootstrap -s","298) ending='/s214/launchctl help")
            if fail=="relayresume":src=src.replace('exit 89\nprintf "\\nS430 RESUME pid=%s','exit 89\nprintf "\\nS430 RESUME pid=9%s')
            if fail=="relayhelp":src=src.replace("/s214/launchctl help </dev/null' ;;\n        287)", "exit 0' ;;\n        287)")
            if fail=="tag":src=src.replace('export S430_TAG=$$', 'export S430_TAG=0')
            if fail=="workdir":src=src.replace('cd /s193 ||', 'cd / ||')
            if fail=="mask":src=src.replace('umask 077 ||', 'umask 022 ||')
            if fail=="line288":src=src.replace('S288 fixed input','S288 wrong')
            if fail=="line289":src=src.replace('S289 fixed input','S289 wrong')
            if fail=="argv287":src=src.replace('[ "$#" = 0 ] && [ "$0" = -sh ] && echo argv','false')
            if fail=="feedpid":src=src.replace('feed="${body/S430 input/S430 before}', 'feed="${body/S430 input pid=/S430 before pid=7}')
            if fail=="feedusage":src=src.replace("268) ending='/s214/launchctl bootstrap -s","268) ending='/s214/launchctl help")
            if fail=="feedhelp":src=src.replace("269) ending='/s214/launchctl help","269) ending='exit 0; /s214/launchctl help")
            if fail=="feedfile":src=src.replace("267) ending='/s193/file","267) ending='exit 41; /s193/file")
            if fail=="samepid":src=src.replace('body=${body/S430 input/S430 before}',r'body=${body/S430 input pid=/S430 before pid=7}')
            if fail=="sameparent":src=src.replace('    _s430_child\n}',r'    body=${body/ppid=/ppid=7}'+'\n    _s430_child\n}')
            if fail=="swapusage":src=src.replace("258) payload='/s214/launchctl bootstrap -s", "258) payload='/s214/launchctl help")
            if fail=="swaphelp":src=src.replace("259) payload='/s214/launchctl help", "259) payload='exit 0; /s214/launchctl help")
            if fail=="gatepid":src=src.replace("gate_pid=$shell_pid","gate_pid=99")
            if fail=="gatewait":src=src.replace("gate_rc=$observed_wait","gate_rc=42")
            if fail=="gatecontrol":src=src.replace('if result=$(_s430_env || exit 2; "$target" </dev/null','if result=$(exit 41; "$target" </dev/null')
            if fail=="gateretry":src=src.replace('if [ "$1" = 308 ]; then code=269;', 'if false; then code=269;')
            if fail=="swaptrap":src=src.replace('S257 replaced\\n','S257 replaced\\nS430 EOF extra\\n')
            (root/"s390").mkdir()
            (root/"s351").mkdir()
            src=src.replace("/s351",tmp+"/s351")
            (root/"s360").mkdir()
            src=src.replace("/s360",tmp+"/s360")
            (root/"s370").mkdir()
            src=src.replace("/s370",tmp+"/s370")
            if fail!="noroute":
                (root/"s390/route.txt").write_text(env.pop("ROUTES","1 1 0 0 0\n"))
            (root/"s380").mkdir()
            src=src.replace("/s380",tmp+"/s380").replace("dir=/sbin","dir="+tmp+"/sbin").replace("/s400",tmp+"/s400")
            (root/"sbin").mkdir()
            for f in ("launchd","launchd.original"):
                path=root/"sbin"/f
                path.write_bytes(b"supervisor")
                path.chmod(0o755)
            backup=root/"s390/supervisor.bin"
            backup.write_bytes(b"supervisor")
            backup.chmod(0o644)
            if fail=="no_copy":backup.unlink()
            if fail=="exec_copy":backup.chmod(0o755)
            if fail=="link_copy":
                backup.unlink()
                backup.symlink_to(root/"sbin/launchd")
            if fail=="marker":(root/"sbin/launchd.s400").touch()
            if fail=="trial":(root/"s400").symlink_to("missing")
            child=root/"s380/stack"
            if fail!="nocall":
                child.write_text("#!/bin/bash\nprintf '%s' '"+s.CALL_TEXT.decode()+("extra" if fail=="callnoise" else "")+"'\nexit "+env.pop("CALL_RC","92")+"\n")
                child.chmod(0o755)
            child=root/"s370/stack"
            if fail!="lanemissing":
                child.write_text("#!/bin/bash\nprintf '%s' '"+s.LANE_TEXT.decode()+("extra" if fail=="lanenoise" else "")+"'\nexit "+env.pop("LANE_RC","92")+"\n")
                child.chmod(0o755)
            child=root/"s360/stack"
            if fail!="pairmissing":
                child.write_text("#!/bin/bash\nprintf '%s' '"+s.FRAME_TEXT.decode()+("extra" if fail=="pairnoise" else "")+"'\nexit "+env.pop("PAIR_RC","92")+"\n")
                child.chmod(0o755)
            child=root/"s351/stack"
            if fail!="nochild":
                child.write_text("#!/bin/bash\nprintf '%s' '"+s.STACK_TEXT.decode()+("extra" if fail=="noise" else "")+"'\nexit "+("48" if fail=="childstatus" else env.pop("STACK_RC","92"))+"\n")
                child.chmod(0o755)

            data=env.pop("MAP","8e90 1 Y Y Y\nexecl sh login nil N\nY\nYYN\n")
            if fail!="map":(root/"s390/map.txt").write_text(data)
            if fail!="missingpair":
                (root/"s390/pair.txt").write_text(env.pop("PAIR",s.pair_data(['S390 PAIR YY 7c0802a6bde1ffbc900100089421f7207c0042a690010898640080007c0043a6 380000003ec000013b8100407c7b1b78900100507c9f2378']).decode()))
            src=src.replace("/s390",tmp+"/s390")
            if fail=="changed":src=src.replace('    _s430_mounts "$after"', '    after=changed; _s430_mounts "$after"')
            (root/"s430").mkdir()
            src=src.replace("/s430",tmp+"/s430")
            for n in ["input","login.sh"]:
                if n==fail:continue
                data=(HERE/n).read_text().replace("DYLD_","FAKE_")
                if fail=="badtoken":data=data.replace("S430 OK","S430 FAKE")
                if fail=="mismatch":data=data.replace("408|419) exit 0","408|419) exit 41")
                if fail=="notrap":data=data.replace("S430 DONE","BAD")
                if fail=="barezero":data=data.replace("ok() {",'ok() { if [ "$S430_STEP" = 408 ]; then exit 0; fi')
                if fail=="repeat":data=data.replace('"$$" "$S430_STEP" "$?"','"90003" "$S430_STEP" "$?"').replace('"$$" "$PPID" "$S430_STEP"','"90003" "$PPID" "$S430_STEP"')
                if fail=="badeof":data=data.replace("418) return 0","418) return 37")
                if fail=="badlast":data=data.replace("408|419)","419) exit 1 ;; 408)")
                if fail=="badmask":data=data.replace('= "$S430_MASK" ] || exit 82','= 8888 ] || exit 82')
                if fail=="exitonly":data="exit 41"
                if fail=="badparent":data=data.replace('= "$S430_PARENT"','= "0"')
                (root/"s430"/n).write_text(data)
            # Replace the Mach-O entry with a host execve stand-in.
            helper=root/"s430/relay"
            if fail!="missinghelper":
                helper.write_text("""import os,sys
fault=os.environ.get("FAULT430")
if sys.argv[1:]!=["-sh"]:
    print("S430 REJECT")
    sys.exit(63 if fault=="reject" else 64)
if fault=="exfail":sys.exit(71)
print("S430 PPC %08x"%(os.getpid()+int(fault=="badhex")),flush=True)
folder=os.path.dirname(sys.argv[0])
env=dict(FAKE_LIBRARY_PATH="/SaharaCompat07/patched",FAKE_NO_FIX_PREBINDING="1",
         FAKE_SHARED_REGION="avoid",PATH="/usr/bin:/bin:/usr/sbin:/sbin",
         HOME="/dev",HISTFILE="/dev/null",TERM="dumb",ENV=folder+"/login.sh",
         S430_PARENT=str(os.getppid()),S430_STEP="relay",PS1="S430 ERROR - press Control-D once> ")
if fault=="leak":env["S430_LOCAL"]=os.environ["S430_LOCAL"]
os.execve("/bin/bash",["-sh","--noprofile","--norc","--noediting","-i","+m"],env)
""")
                helper.chmod(0o755)
            env["FAULT430"]=fail
            for arg in ("sh","-sh"):
                src=src.replace("exec -a "+arg+" "+str(helper),"exec /usr/bin/python3 "+str(helper)+" "+arg)
            if fail=="childname":src=src.replace("exec -a -sh","exec -a sh")
            if fail=="eof":src=src.replace('S430 EOF pid=%s','BAD pid=%s')
            if fail=="eofpid":src=src.replace('S430 EOF pid=%s','S430 EOF pid=9%s')
            if fail=="eofrc":src=src.replace('S430 EOF pid=%s rc=%s','S430 EOF pid=%s rc=9%s')
            if fail=="eofdup":src=src.replace('S430 EOF pid=%s','S430 EOF extra\\nS430 EOF pid=%s')
            if fail=="midpid":src=src.replace("RESUME pid=%s","RESUME pid=9%s")
            if fail=="midrc":src=src.replace("RESUME pid=%s rc=%s","RESUME pid=%s rc=0%s")
            if fail=="nodiv":src=src.replace("RESUME pid=%s","RESUMED pid=%s")
            if fail=="doublemid":src=src.replace("RESUME pid=%s","RESUME duplicate\\nS430 RESUME pid=%s")
            if fail=="partpid":src=src.replace('PART %s pid=%s','PART %s pid=9%s')
            if fail=="partstatus":src=src.replace('PART %s pid=%s rc=%s','PART %s pid=%s rc=9%s')
            if fail=="partdup":src=src.replace('PART %s pid=',r'PART duplicate\nS430 PART %s pid=')
            if fail=="parttail":src=src.replace('done\n\'"$finish"', 'done\necho stray\n\'"$finish"')
            if fail=="last":src=src.replace("H) /s214/launchctl", 'H) if [ "$previous" = H ]; then export SKIP=libSystem.B.dylib WHICH=launchctl; fi; previous=H; /s214/launchctl')
            if fail=="partorder":src=src.replace('PART %s pid=%s rc=%s\\n" "$action"','PART %s pid=%s rc=%s\\n" "U"')
            if fail=="override":src=src.replace("finish='exit 0'","finish='exit 1'")
            if fail=="wronghelp":src=src.replace('H) /s214/launchctl help','H) /s214/launchctl bootstrap -s')
            if fail=="skipusage":src=src.replace('U) /s214/launchctl bootstrap -s', 'U) false')
            if fail=="badR1":src=src.replace("237) ending='/s214/launchctl help", "237) ending='/s214/launchctl bootstrap -s")
            if fail=="badR2":src=src.replace("if [ \"$1\" != 239 ]; then ending=", "if false; then ending=")
            if fail=="third":src=src.replace("    # Hard cap", '    if [ "$1" = 239 ]; then _s430_child; fi\n    # Hard cap')
            if fail=="skipped":src=src.replace("    label=R2", "    return 0\n    label=R2")
            if fail=="bridge17":src=src.replace("S247 code 17","S247 code 19")
            if fail=="bridge255":src=src.replace("exit 255'","exit 254'")
            if fail=="bridge41":src=src.replace("249) ending='/s193/file","249) ending='exit 41; /s193/file")
            if fail=="duplicatebridge":src=src.replace("printf 'S430 BRIDGE",r"printf 'S430 BRIDGE\nS430 BRIDGE")
            if fail=="duplicateretry":src=src.replace("printf 'S430 RETRY",r"printf 'S430 RETRY\nS430 RETRY")
            if fail=="bridgehelp":src=src.replace("\n    ending='/s214/launchctl help","\n    ending='/s214/launchctl bootstrap -s")
            if fail=="marker":src=src.replace('printf "S430 input','printf "missing')
            if fail=="wrongpid":src=src.replace('"$$" "$PPID"','"7$$" "$PPID"')
            if fail=="wrongpp":src=src.replace("D) ending='", "D) body=${body/\\$PPID/1}; ending='")
            if fail=="double":src=src.replace('printf "S430 input','printf "S430 input duplicate\\n"\nprintf "S430 input')
            if fail=="footer":src=src.replace("printf '\\nS430 WAIT","printf '\\nBAD WAIT")
            if fail=="childrc":src=src.replace("if wait \"$pid\"; then rc=0; else rc=$?; fi","wait \"$pid\"; rc=0")
            if fail=="helpchild":src=src.replace("if wait \"$pid\"; then rc=0; else rc=$?; fi","wait \"$pid\"; rc=1")
            if fail=="missinglib":src=src.replace("/s214/launchctl bootstrap -s", "export WHICH=launchctl SKIP=libSystem.B.dylib; /s214/launchctl bootstrap -s")
            if fail=="helpicu":src=src.replace("/s214/launchctl help", "export WRONG=launchctl; /s214/launchctl help")
            if pid:
                src=src.replace('"$$" != 2','"2" != 2').replace('"$PPID" != 1','"1" != 1')
            src=src.replace("/SaharaMount24/mount",tmp+"/mount").replace("/s79/libbsm.dylib",tmp+"/bsm").replace("/s193",tmp+"/s193").replace("/s181",tmp+"/s181").replace("/s185",tmp+"/s185").replace("/s189",tmp+"/s189").replace("/s214",tmp+"/s214")
            src=src.replace("/System/",tmp+"/System/").replace("in /System ","in "+tmp+"/System ")
            plist=root/"System/Library/CoreServices/SystemVersion.plist"
            plist.parent.mkdir(parents=True)
            if fail!="plist":plist.write_bytes(b"" if fail=="empty" else b"plist")
            if fail=="alias":
                plist.rename(root/"real")
                plist.symlink_to(root/"real")
            if fail=="linkdir":
                plist.parent.rename(root/"real")
                plist.parent.symlink_to(root/"real")
            if fail!="bsm": (root/"bsm").touch()
            if fail!="mount":
                m=root/"mount"
                m.write_text('#!/bin/bash\nprintf "%s\\n" "$MOUNTS"\nexit "$MRC"\n')
                m.chmod(0o755)
                if fail=="link":m.rename(root/"alt");m.symlink_to("alt")
            (root/"s193").mkdir()
            (root/"s185").mkdir()
            (root/"s189").mkdir()
            (root/"s214").mkdir()
            (root/"s208").mkdir()
            src=src.replace("/s208",tmp+"/s208")
            if fail!="new":(root/"s189"/s.ICU).touch()
            if fail!="ref":(root/"s208"/"build.txt").write_text(env.pop("REF","9L31b")+"\n")
            (root/"s181").mkdir()
            for name in s.NAMES:
                if fail!=name:(root/"s181"/name).touch()
            if fail=="symlink":
                f=root/"s181/IOKit"
                f.unlink()
                f.symlink_to(root/"bsm")
            for name in ["file","launchctl"]:
                if fail==name:continue
                f=root/("s193" if name=="file" else "s214")/name
                f.write_text(r"""#!/bin/bash
nm=${0##*/}
if [ "$nm" = file ] && [ -f "$HOME/ran" ]; then nm=again; fi
if [ "$nm" = file ]; then touch "$HOME/ran"; fi
path=/s79:/SaharaCompat07/patched
path="$HOME/s181:$path"
path="$HOME/s189:$path"
icu=s189
[ "$FAKE_PRINT_SEGMENTS" = 1 ] || exit 43
printf 'dyld: Mapping /s189/libicucore.A.dylib\n    __TEXT at 0x980000->0xadffff with permissions r.x\n'
if [ "$nm" = "$WRONG" ]; then icu=s181; fi
[ "$FAKE_LIBRARY_PATH" = "$path" ] || exit 42
[ "$FAKE_PRINT_LIBRARIES" = 1 ] && [ "$FAKE_PRINT_INITIALIZERS" = 1 ] || exit 43
if [ "$nm" = "$BAD" ]; then printf '%s\n' "$OUTPUT" >&2; exit "$RC"; fi
trace() {
    if [ "$nm" != "$WHICH" ] || [ "${1##*/}" != "$SKIP" ]; then echo "dyld: loaded: $1"; fi
}
if [ "$nm" = launchctl ] && [ -e "$HOME/second" ] && [ "$1" = "$DROP_FOR" ]; then
    WHICH=launchctl; SKIP=libSystem.B.dylib
fi
if [ "$nm" = launchctl ] && [ "$1" = "$DOUBLE_FOR" ]; then trace "$0"; fi
trace "$0"
for f in libSystem.B.dylib libgcc_s.1.dylib libmathCommon.A.dylib; do trace "/SaharaCompat07/patched/$f"; done
trace /SaharaCompat07/patched/libncurses.5.4.dylib
trace /usr/lib/libauto.dylib
for f in CoreFoundation libobjc.A.dylib libstdc++.6.dylib libicucore.A.dylib libedit.2.dylib Security IOKit libz.1.dylib; do
    if [ "$f" = libicucore.A.dylib ]; then trace "$HOME/$icu/$f"; else trace "$HOME/s181/$f"; fi
done
if [ "$nm" = "$EXTRA" ]; then trace "$HOME/s181/libicucore.A.dylib"; fi
case "$nm" in
    file|again) msg="S193 bytes and build OK"
        if [ "$NOBUILD" != 1 ]; then printf 'S193 id %s\n' "${BUILD-9L31b}"; fi ;;
    launchctl)
        if [ "$1" = bootstrap ]; then
            [ "$#" = 2 ] && [ "$2" = -s ] || exit 44
            if [ -e "$HOME/second" ]; then probe=D
            elif [ -e "$HOME/first" ]; then probe=C; touch "$HOME/second"
            else probe=B; touch "$HOME/first"; fi
            printf 'bootstrap_parent() 268435459\n' >&2
            if [ "$probe" = "$BREAK_AT" ]; then
                printf '%s\n' "$BAD_MESSAGE" >&2
                exit "${BAD_STATUS:-1}"
            fi
            printf 'usage: launchctl bootstrap [-s] -S <session-type>\n' >&2
            exit 1
        fi
        [ "$#" = 1 ] && [ "$1" = help ] || exit 44
        printf 'usage: launchctl <command>\n  list    list jobs\n\tremove  remove job\n'
        if [ "$NOMARK" != launchctl ]; then echo '  help     usage'; fi
        exit "${HELP_RC:-0}" ;;
esac
if [ "$nm" != "$NOMARK" ]; then echo "$msg"; fi
if [ "$nm" = "$ZERO" ]; then exit 0; fi
exit 41
""")
                f.chmod(0o755)
            e=dict(PATH="/usr/bin:/bin",MOUNTS=mount,MRC="0",TERM="parent",HOME=tmp,
                   FAKE_LIBRARY_PATH="/SaharaCompat07/patched",FAKE_PRINT_SEGMENTS="1",
                   FAKE_SHARED_REGION="avoid",FAKE_NO_FIX_PREBINDING="1")
            e.update(env)
            r=subprocess.run(["/bin/bash","--noprofile","--norc","-c",src+"\n"+cmd+
                '\nrc=$?; echo kept=$FAKE_LIBRARY_PATH,$TERM,$FAKE_PRINT_SEGMENTS; exit "$rc"'],
                env=e,input=keys,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                text=True,timeout=5)
            self.assertIn("kept="+e["FAKE_LIBRARY_PATH"]+",parent,1",r.stdout,r.stdout)
            return r
    def test_interactive(self):
        r=self.check()
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertIn("14/14",r.stdout)
        self.assertIn("S430> ",r.stdout)
        self.assertIn("S409 parent resumed",r.stdout)
        self.assertNotIn("S357 raw",r.stdout)
        self.assertEqual(r.stdout.count("status=41 marker=yes paths=yes"),2)
        self.assertEqual(r.stdout.count("wait=41 OK"),2)
        self.assertIn("S408 zero control",r.stdout)
        self.assertIn("S417 restart after zero",r.stdout)
        self.assertIn("S418 file EOF",r.stdout)
        self.assertIn("S419 restart after EOF",r.stdout)
        self.assertNotIn("S367 integer",r.stdout)
        self.assertEqual(r.stdout.count('wait=0 OK'),5)
        self.assertEqual(len(set(re.findall(r' pid=(\d+) parent=',r.stdout))),7)
        self.assertIn('S427 native helper rejected',r.stdout)
        self.assertIn('S428 file PPC to -sh same pid=',r.stdout)
        self.assertIn('S429 keyboard PPC to -sh same pid=',r.stdout)
        self.assertIn('mounts verified after relay',r.stdout)
        self.assertNotIn("S377 call",r.stdout)
    def test_relay_stops(self):
        for fail,stage in [('reject',427),('missinghelper',427),('exfail',428),
                           ('badhex',428),('leak',428)]:
            with self.subTest(fail=fail):
                r=self.check(fail=fail)
                self.assertEqual(r.returncode,2,r.stdout)
                self.assertIn("STOP at S%d"%stage,r.stdout)
                self.assertNotIn("14/14",r.stdout)
    def test_child_records(self):
        for fault,stage in [('repeat',408),('mismatch',408),('barezero',408),('notrap',407),
                            ('badeof',418),('badlast',419),('badmask',407)]:
            with self.subTest(fault=fault):
                r=self.check(fail=fault)
                self.assertEqual(r.returncode,2,r.stdout)
                self.assertIn('STOP at S%d'%stage,r.stdout)
                self.assertNotIn("14/14",r.stdout)
    def test_no_ok(self):
        r=self.check(keys='exit 0\n')
        self.assertIn("STOP at S429",r.stdout)
        self.assertNotIn('S429 keyboard PPC',r.stdout)
    def test_stops(self):
        for fail in ("input","login.sh","badtoken","exitonly","badparent","trial","no_copy","childname"):
            with self.subTest(fail=fail):
                r=self.check(fail=fail)
                self.assertNotEqual(r.returncode,0,r.stdout)
                self.assertNotIn("14/14",r.stdout)
    def test_console_errors(self):
        for keys in ("","exit 41\n","ok extra\n","false\n"):
            r=self.check(keys=keys)
            self.assertIn("STOP at S429",r.stdout)
            self.assertEqual(r.returncode,2)
    def test_guards(self):
        for kv in (dict(pid=False),dict(mount=MOUNTS.replace("read-only","rw")),dict(FAKE_INSERT_LIBRARIES="x")):
            self.assertEqual(self.check(**kv).returncode,2)

    def test_full(self):
        r=self.check(cmd="s430 full",keys="\n"*3+"ok\n")
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertIn("All 65 matched",r.stdout)
        self.assertIn("S357 raw",r.stdout)
        self.assertIn("PHOTO 3",r.stdout)
    def test_quit_at_photo(self):
        r=self.check(cmd="s430 full",keys="q\n")
        self.assertEqual(r.returncode,2,r.stdout)
        self.assertNotIn("S429 At",r.stdout)
    def test_replay(self):
        r=self.check(cmd="s430 c && s430 r")
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertEqual(r.stdout.count("S409 parent resumed"),2)
        self.assertEqual(r.stdout.count("S430> logout"),1)
    def test_recheck(self):
        r=self.check(fail="changed")
        self.assertEqual(r.returncode,2,r.stdout)
        self.assertIn("STOP at S409",r.stdout)
        self.assertNotIn("14/14",r.stdout)

class Stage(unittest.TestCase):
    def setUp(self):
        real_stat=os.stat
        fake=patch.object(s.os,"stat",lambda path,*a,**kw:real_stat(HERE if path=="/" else path,*a,**kw))
        fake.start()
        self.addCleanup(fake.stop)
    def test_package(self):
        self.assertIn(s.digest((HERE/'stage430.py').read_bytes()),(HERE/'stage430.sh').read_text())
        self.assertEqual([n for n,b in s.inputs430(str(HERE))],['c.sh','input','login.sh','relay'])
    def test_mock_install(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            key=("disk9s3","FireWire",os.stat(tmp).st_dev,0)
            with patch.object(s,"target",lambda:key), patch.multiple(s,ROOT=tmp,baseline420=lambda k:self.assertEqual(k,key)):
                dest=Path(tmp)/"s430"
                s.stage430(str(HERE),None,True)
                self.assertFalse(dest.exists())
                self.assertRaises(s.Stop,s.stage430,str(HERE),lambda x:False)
                self.assertFalse(dest.exists())
                s.stage430(str(HERE),lambda x:x==key[0])
                s.stage430(str(HERE),None)
                self.assertEqual(sorted(p.name for p in dest.iterdir()),["c.sh","input","login.sh","relay"])
                self.assertEqual((dest/"relay").read_bytes(),s.relay_image())
                (dest/"relay").chmod(0o644)
                self.assertRaises(s.Stop,s.stage430,str(HERE),None)
                (dest/"relay").chmod(0o755)
                (dest/"input").write_text("wrong")
                self.assertRaises(s.Stop,s.stage430,str(HERE),None)
                self.assertEqual((dest/"input").read_text(),"wrong")
