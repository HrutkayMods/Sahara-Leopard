# Source only from the already working SaharaG3# shell.
_sahara25a_mount_verify() {
    local rest line rootcount flags
    rest="$1"
    rootcount=0
    while [ -n "$rest" ]; do
        line=${rest%%$'\n'*}
        if [ "$rest" = "$line" ]; then rest=; else rest=${rest#*$'\n'}; fi
        case "$line" in
            /dev/disk*" on / ("*")"|root_device" on / ("*")")
                rootcount=$((rootcount+1))
                flags=${line#*" on / ("}
                flags=${flags%")"}
                case ", $flags," in
                    *", hfs,"*) ;;
                    *) printf 'Refusing: root filesystem type is not hfs.\n'; return 2 ;;
                esac
                case ", $flags," in
                    *", read-only,"*) ;;
                    *) printf 'Refusing: root is not explicitly read-only.\n'; return 2 ;;
                esac
                ;;
            devfs" on /dev (devfs"*")"|fdesc" on /dev/fd (fdesc"*")") ;;
            *)
                printf 'Refusing: extra or unrecognized mount output: %s\n' "$line"
                return 2 ;;
        esac
    done
    if [ "$rootcount" != 1 ]; then
        printf 'Refusing: exactly one read-only HFS root was not verified.\n'
        return 2
    fi
    printf 'Read-only root verified; no additional filesystem mounts identified.\n'
}
s25a() {
    local mounts
    if [ "${1:-}" != accepted ]; then
        printf 'Usage: s25a accepted\n'; return 2
    fi
    if [ "$PPID" != 1 ] || [ "$$" = 1 ]; then
        printf 'Refusing exec: expected non-PID1 direct child of PID1.\n'; return 2
    fi
    # No flags or operands: list mounts only. Silence loader logging in the
    # subshell, not in the launchd test. Any stderr or extra output fails closed.
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_SEGMENTS DYLD_PRINT_INITIALIZERS; DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'Could not inspect mounts; stop and report.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    _sahara25a_mount_verify "$mounts" || return 2
    printf 'Replacing ONLY the current diagnostic shell (PID=%s, PPID=%s).\n' "$$" "$PPID"
    printf 'Private manager and receive-buffer checkpoint success PC: 0x00007ac8. This ends the shell.\n'
    DYLD_LIBRARY_PATH=/Sahara25a:/SaharaCompat07/patched exec /Sahara25a/launchd-checkpoint
    printf 'Unexpected exec failure; stop and report.\n'
    return 2
}
printf 'Sahara 0.25a-Private ready. Type s25a accepted.\n'
