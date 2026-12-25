# Source at the existing SaharaG3# prompt. No boot files are changed.
_s182_mounts() {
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

_s182_probe() {
    local label target result rc path observed expected
    label=$1
    case "$label" in
        A|A2) target=/s180/all; expected='S180 marker' ;;
        B) target=/s182/eager; expected='S182 slots 14 nonzero' ;;
        C) target=/s182/four; expected='S182 slots 37 nonzero' ;;
        D) target=/s182/full; expected='S182 slots 183 nonzero' ;;
        *) return 2 ;;
    esac
    printf 'S182 %s %s\n' "$label" "$target"
    if result=$(
        unset DYLD_PRINT_SEGMENTS || exit 2
        export DYLD_LIBRARY_PATH=/s181:/s79:/SaharaCompat07/patched || exit 2
        export DYLD_PRINT_LIBRARIES=1 DYLD_PRINT_INITIALIZERS=1 || exit 2
        export DYLD_SHARED_REGION=avoid DYLD_NO_FIX_PREBINDING=1 || exit 2
        "$target" </dev/null 2>&1
    ); then rc=0; else rc=$?; fi
    observed=$'\n'"$result"$'\n'
    case "$observed" in
        *$'\n'"$expected"$'\n'*) ;;
        *) printf 'S182 %s status=%s marker=no\n%s\n' "$label" "$rc" "$result"; return 2 ;;
    esac
    if [ "$rc" != 41 ]; then
        printf 'S182 %s unexpected status=%s\n%s\n' "$label" "$rc" "$result"; return 2
    fi
    set -- "$target" /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib
    set -- "$@" /SaharaCompat07/patched/libncurses.5.4.dylib /usr/lib/libauto.dylib
    for path in $s182_libs; do set -- "$@" "/s181/$path"; done
    for path in "$@"; do
        case "$observed" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) printf 'S182 %s missing trace for %s\n%s\n' "$label" "$path" "$result"; return 2 ;;
        esac
    done
    printf '%s\n' "$expected"
    printf 'S182 %s status=41 marker=yes paths=yes\n' "$label"
}

s182() {
    local mounts f
    local IFS=$' \t\n'
    local s182_libs='IOKit CoreFoundation libedit.2.dylib Security libz.1.dylib libicucore.A.dylib libobjc.A.dylib libstdc++.6.dylib'
    if [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s182 c or s182 check.\n'; return 2
    fi
    if [ -n "${DYLD_INSERT_LIBRARIES:-}" ] || [ -n "${DYLD_FRAMEWORK_PATH:-}" ]; then
        printf 'S182 STOP. Unexpected loader overrides.\n'; return 2
    fi
    if [ -n "${DYLD_FALLBACK_LIBRARY_PATH:-}${DYLD_FALLBACK_FRAMEWORK_PATH:-}${DYLD_ROOT_PATH:-}${DYLD_IMAGE_SUFFIX:-}" ]; then
        printf 'S182 STOP. Unexpected search paths.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S182 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S182 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /SaharaMount24/mount /s180/all /s182/eager /s182/four /s182/full; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S182 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S182 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if [ -L /s182 ] || [ -L /s181 ] || [ -L /s79 ] || [ -L /SaharaCompat07/patched ] || [ -L /SaharaCompat07 ] || [ -L /SaharaMount24 ] || [ -L /s180 ]; then
        printf 'S182 STOP. Linked folder.\n'; return 2
    fi
    for f in $s182_libs; do
        if [ ! -f "/s181/$f" ] || [ -L "/s181/$f" ] || [ ! -r "/s181/$f" ]; then
            printf 'S182 STOP. Missing or linked copy %s.\n' "$f"; return 2
        fi
    done
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S182 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s182_mounts "$mounts"; then
        printf 'S182 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S182 read-only root verified. Shell 2 under PID 1.\n'
    for f in A B C D A2; do
        _s182_probe "$f" || { printf 'S182 STOP at %s. Photograph this screen.\n' "$f"; return 2; }
    done
    printf 'S182 END. All five matched. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 1.82-CtlImports ready. Type s182 c once.\n'
