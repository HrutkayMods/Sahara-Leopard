# Source at the existing SaharaG3# prompt. No boot files are changed.
_s185_mounts() {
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

_s185_probe() {
    local label target result rc path observed expected id rest
    label=$1
    case "$label" in
        A|A2) target=/s184/utf8; expected='S184 UTF8 ProductBuildVersion OK' ;;
        B) target=/s185/dict; expected='S185 version dictionary OK' ;;
        C) target=/s185/lookup; expected='S185 build value is a string' ;;
        D) target=/s185/build; expected='S185 build conversion OK' ;;
        *) return 2 ;;
    esac
    printf 'S185 %s %s\n' "$label" "$target"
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
        *) printf 'S185 %s status=%s marker=no\n%s\n' "$label" "$rc" "$result"; return 2 ;;
    esac
    if [ "$rc" != 41 ]; then
        printf 'S185 %s unexpected status=%s\n%s\n' "$label" "$rc" "$result"; return 2
    fi
    if [ "$label" = D ]; then
        case "$observed" in
            *$'\nS185 id '*)
                rest=${observed#*$'\nS185 id '}
                id=${rest%%$'\n'*} ;;
            *) printf 'S185 missing build identifier.\n'; return 2 ;;
        esac
        case "$rest" in *$'\nS185 id '*) printf 'S185 duplicate build identifier.\n'; return 2 ;; esac
        case "$id" in
            ''|*[!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-]*)
                printf 'S185 unexpected build identifier.\n'; return 2 ;;
        esac
        if [ "${#id}" -gt 31 ]; then printf 'S185 long build identifier.\n'; return 2; fi
        printf 'S185 ProductBuildVersion=%s\n' "$id"
    fi
    set -- "$target" /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib
    set -- "$@" /SaharaCompat07/patched/libncurses.5.4.dylib /usr/lib/libauto.dylib
    for path in $s185_libs; do set -- "$@" "/s181/$path"; done
    for path in "$@"; do
        case "$observed" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) printf 'S185 %s missing trace for %s\n%s\n' "$label" "$path" "$result"; return 2 ;;
        esac
    done
    printf '%s\n' "$expected"
    printf 'S185 %s status=41 marker=yes paths=yes\n' "$label"
}

s185() {
    local mounts f
    local IFS=$' \t\n'
    local s185_libs='IOKit CoreFoundation libedit.2.dylib Security libz.1.dylib libicucore.A.dylib libobjc.A.dylib libstdc++.6.dylib'
    if [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s185 c or s185 check.\n'; return 2
    fi
    if [ -n "${DYLD_INSERT_LIBRARIES:-}" ] || [ -n "${DYLD_FRAMEWORK_PATH:-}" ]; then
        printf 'S185 STOP. Unexpected loader overrides.\n'; return 2
    fi
    if [ -n "${DYLD_FALLBACK_LIBRARY_PATH:-}${DYLD_FALLBACK_FRAMEWORK_PATH:-}${DYLD_ROOT_PATH:-}${DYLD_IMAGE_SUFFIX:-}" ]; then
        printf 'S185 STOP. Unexpected search paths.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S185 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S185 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /SaharaMount24/mount /s184/utf8 /s185/dict /s185/lookup /s185/build; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S185 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S185 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if [ -L /s185 ] || [ -L /s181 ] || [ -L /s79 ] || [ -L /SaharaCompat07/patched ] || [ -L /SaharaCompat07 ] || [ -L /SaharaMount24 ] || [ -L /s184 ]; then
        printf 'S185 STOP. Linked folder.\n'; return 2
    fi
    for f in $s185_libs; do
        if [ ! -f "/s181/$f" ] || [ -L "/s181/$f" ] || [ ! -r "/s181/$f" ]; then
            printf 'S185 STOP. Missing or linked copy %s.\n' "$f"; return 2
        fi
    done
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S185 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s185_mounts "$mounts"; then
        printf 'S185 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S185 read-only root verified. Shell 2 under PID 1.\n'
    for f in A B C D A2; do
        _s185_probe "$f" || { printf 'S185 STOP at %s. Photograph this screen.\n' "$f"; return 2; }
    done
    printf 'S185 END. All five matched. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 1.85-CtlBuildValue ready. Type s185 c once.\n'
