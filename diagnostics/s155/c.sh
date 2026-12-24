# Source at the existing SaharaG3# prompt. No boot files are changed.
_s155_mounts() {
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

_s155_probe() {
    local label prog expected result rc marker paths lib
    label=$1
    case "$label" in
        A|A2) prog=/s154/buffered; expected='S154 buffered early=1 EOF OK' ;;
        B) prog=/s155/halves; expected='S155 halves EOF 4 2 0 OK' ;;
        C) prog=/s155/singles; expected='S155 singles EOF 4 3 2 1 0 OK' ;;
        *) return 2 ;;
    esac
    printf 'S155 %s %s\n' "$label" "$prog"
    if result=$(
        unset DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS || exit 2
        export DYLD_PRINT_LIBRARIES=1 || exit 2
        export DYLD_LIBRARY_PATH=/s79:/SaharaCompat07/patched || exit 2
        "$prog" 2>&1
    ); then rc=0; else rc=$?; fi
    printf '%s\n' "$result"
    marker=no
    case $'\n'"$result"$'\n' in
        *$'\n'"$expected"$'\n'*) marker=yes ;;
    esac
    paths=yes
    for lib in /s79/libbsm.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libmathCommon.A.dylib; do
        case $'\n'"$result"$'\n' in
            *$'\n'"dyld: loaded: $lib"$'\n'*) ;;
            *) paths=no ;;
        esac
    done
    printf 'S155 %s status=%s marker=%s paths=%s\n' "$label" "$rc" "$marker" "$paths"
    [ "$rc" = 41 ] && [ "$marker" = yes ] && [ "$paths" = yes ]
}

s155() {
    local mounts f
    if [ "$#" != 1 ] || [ "${1:-}" != check ]; then
        printf 'Use s155 check only.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S155 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S155 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /s154/buffered /s155/halves /s155/singles /SaharaMount24/mount; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S155 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S155 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S155 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s155_mounts "$mounts"; then
        printf 'S155 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S155 read-only root verified. Shell 2 under PID 1.\n'
    _s155_probe A || { printf 'S155 STOP. First control failed.\n'; return 2; }
    local ok
    ok=yes
    if _s155_probe B; then
        _s155_probe C || ok=no
    else
        printf 'S155 C skipped after B.\n'
        ok=no
    fi
    _s155_probe A2 || { printf 'S155 STOP. Final control failed.\n'; return 2; }
    printf 'S155 END. All matched=%s. Shell retained. Photograph this screen.\n' "$ok"
    [ "$ok" = yes ]
}
printf 'Sahara 1.55-PipeTail ready. Type s155 check once.\n'
