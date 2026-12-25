# Source at the existing SaharaG3# prompt. No boot files are changed.
_s178_mounts() {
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

_s178_probe() {
    local label result rc early loaded
    label=$1
    case "$label" in
        A|A2) set -- /bin/bash --noprofile --norc -c 'echo S178-BASH' ;;
        B) set -- /bin/sh -c 'echo S178-SH' ;;
        C) set -- /bin/launchctl help ;;
        *) return 2 ;;
    esac
    printf 'S178 %s %s\n' "$label" "$1"
    if result=$(
        unset DYLD_PRINT_SEGMENTS BASH_ENV ENV || exit 2
        export DYLD_LIBRARY_PATH=/s79:/SaharaCompat07/patched || exit 2
        export DYLD_PRINT_LIBRARIES=1 DYLD_PRINT_INITIALIZERS=1 || exit 2
        export DYLD_SHARED_REGION=avoid DYLD_NO_FIX_PREBINDING=1 || exit 2
        "$@" </dev/null 2>&1
    ); then rc=0; else rc=$?; fi
    printf '%s\n' "$result"
    early=no
    loaded=no
    case $'\n'"$result"$'\n' in
        *$'\ndyld: loaded: /SaharaCompat07/patched/libSystem.B.dylib\n'*) loaded=yes ;;
    esac
    if [ "$rc" = 133 ] && [ "$result" = 'dyld: incompatible cpu-subtype' ]; then
        early=yes
    fi
    s178_summary="$s178_summary $label=$rc/$early"
    printf 'S178 %s status=%s subtype-only=%s compat-System=%s\n' "$label" "$rc" "$early" "$loaded"
    case "$label" in
        A|A2)
            [ "$rc" = 0 ] && [ "$loaded" = yes ] || return 2
            case $'\n'"$result"$'\n' in *$'\nS178-BASH\n'*) return 0;; esac ;;
        B)
            [ "$early" = yes ] && return 0
            if [ "$rc" = 0 ] && [ "$loaded" = yes ]; then
                case $'\n'"$result"$'\n' in *$'\nS178-SH\n'*) return 0;; esac
            fi ;;
        C)
            [ "$early" = yes ] && return 0
            [ "$rc" = 0 ] && [ "$loaded" = yes ] && return 0 ;;
    esac
    return 2
}

s178() {
    local mounts f s178_summary=''
    if [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s178 c or s178 check.\n'; return 2
    fi
    if [ -n "${DYLD_INSERT_LIBRARIES:-}" ] || [ -n "${DYLD_FRAMEWORK_PATH:-}" ]; then
        printf 'S178 STOP. Unexpected loader overrides.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S178 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S178 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /bin/bash /bin/sh /bin/launchctl /SaharaMount24/mount; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S178 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S178 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S178 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s178_mounts "$mounts"; then
        printf 'S178 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S178 read-only root verified. Shell 2 under PID 1.\n'
    for f in A B C A2; do
        _s178_probe "$f" || { printf 'S178 STOP at %s. Photograph this screen.\n' "$f"; return 2; }
    done
    printf 'S178 status/subtype-only%s\n' "$s178_summary"
    printf 'S178 END. Controls matched. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 1.78-ChildLoad ready. Type s178 c once.\n'
