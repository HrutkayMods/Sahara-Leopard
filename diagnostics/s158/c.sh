# Source at the existing SaharaG3# prompt. No boot files are changed.
_s158_mounts() {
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

_s158_probe() {
    local label prog expected result rc marker paths lib
    label=$1
    case "$label" in
        A|A2) prog=/s157/open; expected='S157 open 1 quiet 3 quiet EOF 0 OK' ;;
        B) prog=/s158/open; expected='S158 open 2 1 3 quiet EOF 0 OK' ;;
        C) prog=/s158/closed; expected='S158 closed 2 1 3 EOF 3 0 OK' ;;
        *) return 2 ;;
    esac
    printf 'S158 %s %s\n' "$label" "$prog"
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
    printf 'S158 %s status=%s marker=%s paths=%s\n' "$label" "$rc" "$marker" "$paths"
    [ "$rc" = 41 ] && [ "$marker" = yes ] && [ "$paths" = yes ]
}

s158() {
    local mounts f
    if [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s158 c or s158 check.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S158 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S158 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /s157/open /s158/open /s158/closed /SaharaMount24/mount; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S158 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S158 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S158 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s158_mounts "$mounts"; then
        printf 'S158 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S158 read-only root verified. Shell 2 under PID 1.\n'
    _s158_probe A || { printf 'S158 STOP. First control failed.\n'; return 2; }
    local ok
    ok=yes
    if _s158_probe B; then
        _s158_probe C || ok=no
    else
        printf 'S158 C skipped after B.\n'
        ok=no
    fi
    _s158_probe A2 || { printf 'S158 STOP. Final control failed.\n'; return 2; }
    printf 'S158 END. All matched=%s. Shell retained. Photograph this screen.\n' "$ok"
    [ "$ok" = yes ]
}
printf 'Sahara 1.58-PipeAppend ready. Type s158 c once.\n'
