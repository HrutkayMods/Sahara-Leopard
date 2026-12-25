# Source at the existing SaharaG3# prompt. No boot files are changed.
_s180_mounts() {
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

_s180_probe() {
    local label prog result rc line rest missing reason loaded marker target trimmed
    label=$1
    case "$label" in
        A|A2) prog=base ;;
        B) prog=io ;;
        C) prog=cf ;;
        D) prog=edit ;;
        E) prog=security ;;
        F) prog=all ;;
        *) return 2 ;;
    esac
    target=/s180/$prog
    printf 'S180 %s %s\n' "$label" "$target"
    if result=$(
        unset DYLD_PRINT_SEGMENTS DYLD_PRINT_INITIALIZERS || exit 2
        export DYLD_LIBRARY_PATH=/s79:/SaharaCompat07/patched || exit 2
        export DYLD_PRINT_LIBRARIES=1 DYLD_SHARED_REGION=avoid DYLD_NO_FIX_PREBINDING=1 || exit 2
        "$target" </dev/null 2>&1
    ); then rc=0; else rc=$?; fi
    loaded=no
    marker=no
    missing=
    reason=no
    rest=$result
    while [ -n "$rest" ]; do
        line=${rest%%$'\n'*}
        if [ "$rest" = "$line" ]; then rest=; else rest=${rest#*$'\n'}; fi
        case "$line" in
            "dyld: loaded: $target") loaded=yes ;;
            "S180 marker") marker=yes ;;
            "dyld: Library not loaded: /"*) missing=${line#dyld: Library not loaded: } ;;
            *"no matching architecture in universal wrapper")
                trimmed=${line#"${line%%[![:space:]]*}"}
                if [ -n "$missing" ] && [ "$trimmed" = "$missing: no matching architecture in universal wrapper" ]; then
                    reason=$missing
                fi ;;
        esac
    done
    if [ "$rc" = 41 ] && [ "$marker" = yes ] && [ "$loaded" = yes ] && [ -z "$missing" ]; then
        case $'\n'"$result"$'\n' in
            *$'\ndyld: loaded: /SaharaCompat07/patched/libSystem.B.dylib\n'*)
                case $'\n'"$result"$'\n' in
                    *$'\ndyld: loaded: /SaharaCompat07/patched/libgcc_s.1.dylib\n'*)
                        if [ "$prog" != base ]; then printf '%s\n' "$result"; fi
                        printf 'S180 %s status=41 marker=yes compat=yes\n' "$label"
                        return 0 ;;
                esac ;;
        esac
    fi
    if [ "$prog" != base ] && [ "$rc" = 133 ] && [ "$loaded" = yes ] &&
       [ "$marker" = no ] && [ -n "$missing" ] && [ "$reason" = "$missing" ]; then
        printf 'S180 %s status=133 arch=%s\n' "$label" "$missing"
        return 0
    fi
    printf 'S180 %s unexpected status=%s loaded=%s marker=%s\n%s\n' "$label" "$rc" "$loaded" "$marker" "$result"
    return 2
}


s180() {
    local mounts f
    if [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s180 c or s180 check.\n'; return 2
    fi
    if [ -n "${DYLD_INSERT_LIBRARIES:-}" ] || [ -n "${DYLD_FRAMEWORK_PATH:-}" ]; then
        printf 'S180 STOP. Unexpected loader overrides.\n'; return 2
    fi
    if [ -n "${DYLD_FALLBACK_LIBRARY_PATH:-}${DYLD_FALLBACK_FRAMEWORK_PATH:-}${DYLD_ROOT_PATH:-}${DYLD_IMAGE_SUFFIX:-}" ]; then
        printf 'S180 STOP. Unexpected search paths.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S180 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S180 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /SaharaMount24/mount /s180/base /s180/io /s180/cf /s180/edit /s180/security /s180/all; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S180 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S180 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S180 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s180_mounts "$mounts"; then
        printf 'S180 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S180 read-only root verified. Shell 2 under PID 1.\n'
    for f in A B C D E F A2; do
        _s180_probe "$f" || { printf 'S180 STOP at %s. Photograph this screen.\n' "$f"; return 2; }
    done
    printf 'S180 END. Controls matched. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 1.80-CtlLibraries ready. Type s180 c once.\n'
