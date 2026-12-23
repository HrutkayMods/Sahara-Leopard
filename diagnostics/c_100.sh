# Source only from the already working SaharaG3# shell.
_sahara100_mount_verify() {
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
# Run only inside command substitution so job state stays local.
# Very short children may finish in any order. Wait by saved PID.
_sahara100_waits() {
    local a b c sa sb sc
    set +m || return 2
    ( exit 0 ) &
    a=$!
    ( exit 7 ) &
    b=$!
    if wait "$b"; then sb=0; else sb=$?; fi
    if [ "$sb" != 7 ]; then
        wait "$a" || :
        printf 'B=%s' "$sb"
        return 2
    fi
    ( exit 3 ) &
    c=$!
    if wait "$c"; then sc=0; else sc=$?; fi
    if wait "$a"; then sa=0; else sa=$?; fi
    if [ -z "$a" ] || [ -z "$b" ] || [ -z "$c" ] ||
       [ "$a" = "$b" ] || [ "$a" = "$c" ] || [ "$b" = "$c" ]; then
        printf 'Invalid child identifiers'
        return 2
    fi
    printf 'B=%s C=%s A=%s' "$sb" "$sc" "$sa"
}
# Short, text-only pipelines. Save both statuses before any other command.
_sahara100_produce() {
    local i
    i=0
    while [ "$i" -lt 32 ]; do
        printf '%s-%s\n' "$1" "$i" || return 125
        i=$((i+1))
    done
    return "$2"
}
_sahara100_consume() {
    local i row
    i=0
    while [ "$i" -lt 32 ]; do
        IFS= read -r row || return 121
        [ "$row" = "$1-$i" ] || return 122
        i=$((i+1))
    done
    row=
    if IFS= read -r row || [ -n "$row" ]; then
        return 123
    fi
    printf '%s/%s' "$1" "$i" || return 124
    return "$2"
}
_sahara100_pipe() {
    local -a codes
    if _sahara100_produce "$1" "$2" | _sahara100_consume "$1" "$3"; then
        codes=("${PIPESTATUS[@]}")
    else
        codes=("${PIPESTATUS[@]}")
    fi
    [ "${#codes[@]}" = 2 ] || return 126
    printf '/%s/%s' "${codes[0]}" "${codes[1]}"
}
# Bash waits for each command substitution. Match BOTH its output and
# status so a shell failure cannot masquerade as an intentional exit.
_sahara100_children() {
    local token status
    if token=$(printf 'S100-A' || exit 125; exit 0); then
        status=0
    else
        status=$?
    fi
    if [ "$token" != S100-A ] || [ "$status" != 0 ]; then
        printf 'S100 child A failed (status %s). Stop here.\n' "$status"
        return 2
    fi
    if token=$(printf 'S100-B' || exit 125; exit 7); then
        status=0
    else
        status=$?
    fi
    if [ "$token" != S100-B ] || [ "$status" != 7 ]; then
        printf 'S100 child B failed (status %s). Stop here.\n' "$status"
        return 2
    fi
    if token=$(_sahara100_waits 2>&1); then
        status=0
    else
        status=$?
    fi
    if [ "$status" != 0 ] || [ "$token" != 'B=7 C=3 A=0' ]; then
        printf 'S100 wait check failed (%s, status %s). Stop here.\n' "$token" "$status"
        return 2
    fi
    if ! token=$(_sahara100_pipe X 7 0 2>&1) || [ "$token" != 'X/32/7/0' ]; then
        printf 'S100 pipeline X failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara100_pipe Y 0 7 2>&1) || [ "$token" != 'Y/32/0/7' ]; then
        printf 'S100 pipeline Y failed (%s). Stop here.\n' "$token"
        return 2
    fi
    printf 'S100 PASS: tokens OK, waited B=7 C=3 A=0. Pipes X=32/7/0 Y=32/0/7.\n'
}
s100() {
    local mounts
    if [ "$#" != 1 ] || { [ "${1:-}" != acc ] && [ "${1:-}" != check ]; }; then
        printf 'Usage: s100 check or s100 acc\n'; return 2
    fi
    if [ "$PPID" != 1 ] || [ "$$" != 2 ]; then
        printf 'Refusing exec: expected PID 2 under PID 1.\n'; return 2
    fi
    # No flags or operands: list mounts only. Silence loader logging in the
    # subshell only. Any stderr or extra output fails closed.
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_SEGMENTS DYLD_PRINT_INITIALIZERS; DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'Could not inspect mounts; stop and report.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    _sahara100_mount_verify "$mounts" || return 2
    _sahara100_children || return 2
    if [ "$1" = check ]; then
        printf 'Check complete. Shell retained.\n'
        return 0
    fi
    printf 'Replacing ONLY the current diagnostic shell (PID=%s, PPID=%s).\n' "$$" "$PPID"
    printf 'Running /s100/launchd-checkpoint. This ends the shell for this boot.\n'
    DYLD_LIBRARY_PATH=/s100:/SaharaCompat07/patched exec /s100/launchd-checkpoint
    printf 'Unexpected exec failure; stop and report.\n'
    return 2
}
printf 'Sahara 1.00-ChildPipeline ready. Type s100 check or s100 acc.\n'
