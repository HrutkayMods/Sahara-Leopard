# Source at the existing SaharaG3# prompt. No boot files are changed.
_s181_mounts() {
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

_s181_probe() {
    local prog label target result rc wanted path observed
    label=$1
    case "$label" in
        A|A2) prog=base; wanted='' ;;
        B) prog=edit; wanted='libedit.2.dylib' ;;
        C) prog=cf; wanted='CoreFoundation libicucore.A.dylib libobjc.A.dylib libstdc++.6.dylib' ;;
        D) prog=io; wanted='IOKit CoreFoundation libz.1.dylib libicucore.A.dylib libobjc.A.dylib libstdc++.6.dylib' ;;
        E) prog=security; wanted='Security CoreFoundation libicucore.A.dylib libobjc.A.dylib libstdc++.6.dylib' ;;
        F) prog=all; wanted="$s181_libs" ;;
        *) return 2 ;;
    esac
    target=/s180/$prog
    printf 'S181 %s %s\n' "$label" "$target"
    if result=$(
        unset DYLD_PRINT_SEGMENTS || exit 2
        export DYLD_LIBRARY_PATH=/s79:/SaharaCompat07/patched || exit 2
        if [ "$prog" != base ]; then
            export DYLD_LIBRARY_PATH=/s181:$DYLD_LIBRARY_PATH || exit 2
        fi
        export DYLD_PRINT_LIBRARIES=1 DYLD_PRINT_INITIALIZERS=1 || exit 2
        export DYLD_SHARED_REGION=avoid DYLD_NO_FIX_PREBINDING=1 || exit 2
        "$target" </dev/null 2>&1
    ); then rc=0; else rc=$?; fi
    observed=$'\n'"$result"$'\n'
    case "$observed" in
        *$'\nS180 marker\n'*) ;;
        *) printf 'S181 %s status=%s marker=no\n%s\n' "$label" "$rc" "$result"; return 2 ;;
    esac
    if [ "$rc" != 41 ]; then
        printf 'S181 %s unexpected status=%s\n%s\n' "$label" "$rc" "$result"; return 2
    fi
    set -- "$target" /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib
    for path in $wanted; do set -- "$@" "/s181/$path"; done
    case "$prog" in
        edit|all) set -- "$@" /SaharaCompat07/patched/libncurses.5.4.dylib ;;
    esac
    case "$prog" in
        cf|io|security|all) set -- "$@" /usr/lib/libauto.dylib ;;
    esac
    for path in "$@"; do
        case "$observed" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) printf 'S181 %s missing trace for %s\n%s\n' "$label" "$path" "$result"; return 2 ;;
        esac
    done
    if [ "$prog" = base ]; then
        case "$observed" in *$'\ndyld: loaded: /s181/'*) printf 'Unexpected test library in control.\n'; return 2 ;; esac
    fi
    if [ "$prog" = all ]; then printf '%s\n' "$result"; fi
    printf 'S181 %s status=41 marker=yes paths=yes\n' "$label"
}

s181() {
    local mounts f
    local IFS=$' \t\n'
    local s181_libs='IOKit CoreFoundation libedit.2.dylib Security libz.1.dylib libicucore.A.dylib libobjc.A.dylib libstdc++.6.dylib'
    if [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s181 c or s181 check.\n'; return 2
    fi
    if [ -n "${DYLD_INSERT_LIBRARIES:-}" ] || [ -n "${DYLD_FRAMEWORK_PATH:-}" ]; then
        printf 'S181 STOP. Unexpected loader overrides.\n'; return 2
    fi
    if [ -n "${DYLD_FALLBACK_LIBRARY_PATH:-}${DYLD_FALLBACK_FRAMEWORK_PATH:-}${DYLD_ROOT_PATH:-}${DYLD_IMAGE_SUFFIX:-}" ]; then
        printf 'S181 STOP. Unexpected search paths.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S181 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S181 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /SaharaMount24/mount /s180/base /s180/io /s180/cf /s180/edit /s180/security /s180/all; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S181 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S181 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if [ -L /s181 ] || [ -L /s180 ]; then
        printf 'S181 STOP. Linked folder.\n'; return 2
    fi
    for f in $s181_libs; do
        if [ ! -f "/s181/$f" ] || [ -L "/s181/$f" ] || [ ! -r "/s181/$f" ]; then
            printf 'S181 STOP. Missing or linked copy %s.\n' "$f"; return 2
        fi
    done
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S181 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s181_mounts "$mounts"; then
        printf 'S181 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S181 read-only root verified. Shell 2 under PID 1.\n'
    for f in A B C D E F A2; do
        _s181_probe "$f" || { printf 'S181 STOP at %s. Photograph this screen.\n' "$f"; return 2; }
    done
    printf 'S181 END. All seven matched. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 1.81-CtlCopies ready. Type s181 c once.\n'
