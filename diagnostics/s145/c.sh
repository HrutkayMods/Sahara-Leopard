# Source at the existing SaharaG3# prompt. No boot files are changed.
_s145_mounts() {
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

_s145_probe() {
    local label prog pathmode result rc marker
    label=$1
    case "$label" in
        A|A2) prog=/s142/p00; pathmode=compat ;;
        B)    prog=/s145/libs; pathmode=compat ;;
        C)    prog=/s145/libs; pathmode=s79+compat ;;
        *) return 2 ;;
    esac
    printf 'S145 %s %s path=%s\n' "$label" "$prog" "$pathmode"
    # The marker runs as a child. The diagnostic shell keeps its settings.
    if result=$(
        unset DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS || exit 2
        export DYLD_PRINT_LIBRARIES=1
        if [ "$label" = C ]; then
            export DYLD_LIBRARY_PATH=/s79:/SaharaCompat07/patched || exit 2
        fi
        "$prog" 2>&1
    ); then rc=0; else rc=$?; fi
    printf '%s\n' "$result"
    marker=no
    case $'\n'"$result"$'\n' in
        *$'\nS141 marker\n'*) marker=yes ;;
    esac
    printf 'S145 %s status=%s marker=%s\n' "$label" "$rc" "$marker"
    # B and C are observations. A and A2 are controls.
    case "$label" in
        A|A2)
            if [ "$rc" != 41 ] || [ "$marker" != yes ]; then
                printf 'S145 STOP. Control %s did not match.\n' "$label"
                return 2
            fi
            case $'\n'"$result"$'\n' in
                *$'\ndyld: loaded: /SaharaCompat07/patched/libSystem.B.dylib\n'*) ;;
                *) printf 'S145 STOP. Control %s library unconfirmed.\n' "$label"; return 2 ;;
            esac ;;
    esac
    return 0
}

s145() {
    local mounts f
    if [ "$#" != 1 ] || [ "${1:-}" != check ]; then
        printf 'Use s145 check only.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S145 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S145 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /s142/p00 /s145/libs /SaharaMount24/mount; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S145 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S145 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S145 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s145_mounts "$mounts"; then
        printf 'S145 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S145 read-only root verified. Shell 2 under PID 1.\n'
    _s145_probe A || return 2
    _s145_probe B || return 2
    _s145_probe C || return 2
    _s145_probe A2 || return 2
    printf 'S145 END. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 1.45-LaunchLibraries ready. Type s145 check once.\n'
