# Source at the existing SaharaG3# prompt. No boot files are changed.
_s143_mounts() {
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

_s143_probe() {
    local label result rc marker
    label=$1
    case "$label" in
        A|A2) printf 'S143 %s compatibility path\n' "$label" ;;
        B) printf 'S143 B library path unset\n' ;;
        *) return 2 ;;
    esac
    # Only this subprocess changes the environment. Keep the shared
    # region and prebinding settings identical in all three runs.
    if result=$(
        unset DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS || exit 2
        export DYLD_PRINT_LIBRARIES=1
        if [ "$label" = B ]; then
            unset DYLD_LIBRARY_PATH || exit 2
        fi
        /s142/p00 2>&1
    ); then rc=0; else rc=$?; fi
    printf '%s\n' "$result"
    marker=no
    case $'\n'"$result"$'\n' in
        *$'\nS141 marker\n'*) marker=yes ;;
    esac
    printf 'S143 %s status=%s marker=%s\n' "$label" "$rc" "$marker"
    if [ "$label" = B ]; then
        # Never infer which library ran from a numeric status.
        # Repeat the known control after the middle observation.
        return 0
    fi
    if [ "$rc" != 41 ] || [ "$marker" != yes ]; then
        printf 'S143 STOP. Control %s did not match.\n' "$label"
        return 2
    fi
}

s143() {
    local mounts f
    if [ "$#" != 1 ] || [ "${1:-}" != check ]; then
        printf 'Use s143 check only.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S143 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S143 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /s142/p00 /SaharaMount24/mount; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S143 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S143 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s143_mounts "$mounts"; then
        printf 'S143 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S143 read-only root verified. Shell 2 under PID 1.\n'
    _s143_probe A || return 2
    _s143_probe B || return 2
    _s143_probe A2 || return 2
    printf 'S143 END. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 1.43-LibraryPath ready. Type s143 check once.\n'
