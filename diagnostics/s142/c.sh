# Source at the existing SaharaG3# prompt. No boot files are changed.
_s142_mounts() {
    local rest line flags roots devs
    rest=$1
    roots=0
    devs=0
    while [ -n "$rest" ]; do
        line=${rest%%$'\n'*}
        if [ "$rest" = "$line" ]; then rest=; else rest=${rest#*$'\n'}; fi
        case "$line" in
            root_device" on / ("*")"|/dev/disk*" on / ("*")")
                roots=$((roots+1))
                flags=${line#*" on / ("}
                flags=${flags%")"}
                case ", $flags," in *", hfs,"*) ;; *) return 2;; esac
                case ", $flags," in *", read-only,"*) ;; *) return 2;; esac
                case ", $flags," in *", rw,"*|*", read-write,"*) return 2;; esac ;;
            "devfs on /dev (devfs, local)"|"devfs on /dev (devfs)") devs=$((devs+1)) ;;
            *) return 2 ;;
        esac
    done
    [ "$roots" = 1 ] && [ "$devs" = 1 ]
}

_s142_probe() {
    local label file result rc
    label=$1
    case "$label" in
        A|A2) file=/s142/p00 ;;
        B) file=/s142/p10 ;;
        *) return 2 ;;
    esac
    printf 'S142 %s %s\n' "$label" "$file"
    # Keep each program in a child. Preserve the compatibility path.
    if result=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                "$file" 2>&1); then rc=0; else rc=$?; fi
    printf '%s\nS142 %s status=%s\n' "$result" "$label" "$rc"
    if [ "$result" = 'S141 marker' ] && [ "$rc" = 41 ]; then
        return 0
    fi
    if [ "$label" = B ] && [ "$result" = 'dyld: incompatible cpu-subtype' ] && [ "$rc" = 133 ]; then
        printf 'S142 B reproduced the 1.40 loader message.\n'
        return 0
    fi
    printf 'S142 STOP. Unexpected result for %s.\n' "$label"
    return 2
}

s142() {
    local mounts f
    if [ "$#" != 1 ] || [ "${1:-}" != check ]; then
        printf 'Use s142 check only.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S142 STOP. Unexpected shell or library path.\n'; return 2
    fi
    for f in /s142/p00 /s142/p10 /SaharaMount24/mount; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S142 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S142 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s142_mounts "$mounts"; then
        printf 'S142 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S142 read-only root verified. Shell 2 under PID 1.\n'
    _s142_probe A || return 2
    _s142_probe B || return 2
    _s142_probe A2 || return 2
    printf 'S142 END. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 1.42-G3Pair ready. Type s142 check once.\n'
