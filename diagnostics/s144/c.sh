# Source at the existing SaharaG3# prompt. No boot files are changed.
_s144_mounts() {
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

_s144_probe() {
    local label prog pathmode result rc marker
    label=$1
    case "$label" in
        A|A2) prog=/s142/p00; pathmode=compat ;;
        B)    prog=/s142/p00; pathmode=unset ;;
        C)    prog=/s142/p10; pathmode=unset ;;
        D)    prog=/s142/p10; pathmode=compat ;;
        *) return 2 ;;
    esac
    printf 'S144 %s %s path=%s\n' "$label" "$prog" "$pathmode"
    # The marker runs as a child. The diagnostic shell keeps its settings.
    if result=$(
        unset DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS || exit 2
        export DYLD_PRINT_LIBRARIES=1
        if [ "$pathmode" = unset ]; then
            unset DYLD_LIBRARY_PATH || exit 2
        fi
        "$prog" 2>&1
    ); then rc=0; else rc=$?; fi
    printf '%s\n' "$result"
    marker=no
    case $'\n'"$result"$'\n' in
        *$'\nS141 marker\n'*) marker=yes ;;
    esac
    printf 'S144 %s status=%s marker=%s\n' "$label" "$rc" "$marker"
    # B, C and D are observations. A and A2 are controls.
    case "$label" in
        A|A2)
            if [ "$rc" != 41 ] || [ "$marker" != yes ]; then
                printf 'S144 STOP. Control %s did not match.\n' "$label"
                return 2
            fi
            case $'\n'"$result"$'\n' in
                *$'\ndyld: loaded: /SaharaCompat07/patched/libSystem.B.dylib\n'*) ;;
                *) printf 'S144 STOP. Control %s library unconfirmed.\n' "$label"; return 2 ;;
            esac ;;
    esac
    return 0
}

s144() {
    local mounts f
    if [ "$#" != 1 ] || [ "${1:-}" != check ]; then
        printf 'Use s144 check only.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S144 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S144 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /s142/p00 /s142/p10 /SaharaMount24/mount; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S144 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S144 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s144_mounts "$mounts"; then
        printf 'S144 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S144 read-only root verified. Shell 2 under PID 1.\n'
    _s144_probe A || return 2
    _s144_probe B || return 2
    _s144_probe C || return 2
    _s144_probe D || return 2
    _s144_probe A2 || return 2
    printf 'S144 END. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 1.44-LoaderMatrix ready. Type s144 check once.\n'
