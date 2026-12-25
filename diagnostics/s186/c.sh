# Source at the existing SaharaG3# prompt. No boot files are changed.
_s186_mounts() {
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

# Use shell builtins only. Keep direct kernel exception lines on screen.
_s186_trace() {
    local rest line image span count detail n
    rest=$1
    steps=
    image=
    count=0
    n=0
    while [ -n "$rest" ]; do
        line=${rest%%$'\n'*}
        if [ "$rest" = "$line" ]; then rest=; else rest=${rest#*$'\n'}; fi
        case "$line" in
            "dyld: Mapping /"*|"dyld: mapping /"*) image=${line##*/} ;;
            *"__TEXT at 0x"*)
                span=${line#*__TEXT at }
                span=${span%% with permissions*}
                if [ "$count" -lt 17 ]; then
                    printf 'TEXT %.30s %.36s\n' "${image:-unknown}" "$span"
                fi
                count=$((count+1))
                image= ;;
            "S186 > "*)
                steps="$steps ${line#S186 > }"
                printf '%s\n' "$line" ;;
            *"Mach exception"*|*"Fault PC"*|*"SRR1:"*|*"LR:"*|*"Exception code"*|*"Exception subcode"*|*"dyld: Library not loaded"*|*"Reason:"*|*"dyld: incompatible"*|*"dyld: Symbol not found"*)
                if [ "$n" -lt 8 ]; then printf '%.100s\n' "$line"; fi
                n=$((n+1)) ;;
        esac
    done
    if [ "$count" = 0 ]; then printf 'S186 no TEXT ranges captured.\n'; fi
}

_s186_probe() {
    local label target result rc path observed expected steps
    label=$1
    case "$label" in
        A|A2) target=/s184/utf8; expected='S184 UTF8 ProductBuildVersion OK' ;;
        B) target=/s186/type; expected='S186 dictionary type stable' ;;
        C) target=/s186/steps; expected='S186 dictionary released' ;;
        *) return 2 ;;
    esac
    printf 'S186 %s %s\n' "$label" "$target"
    if result=$(
        if [ "$label" = C ]; then
            export DYLD_PRINT_SEGMENTS=1 || exit 2
        else
            unset DYLD_PRINT_SEGMENTS || exit 2
        fi
        export DYLD_LIBRARY_PATH=/s181:/s79:/SaharaCompat07/patched || exit 2
        export DYLD_PRINT_LIBRARIES=1 DYLD_PRINT_INITIALIZERS=1 || exit 2
        export DYLD_SHARED_REGION=avoid DYLD_NO_FIX_PREBINDING=1 || exit 2
        "$target" </dev/null 2>&1
    ); then rc=0; else rc=$?; fi
    observed=$'\n'"$result"$'\n'
    if [ "$label" = C ]; then
        _s186_trace "$result"
    fi
    case "$observed" in
        *$'\n'"$expected"$'\n'*) ;;
        *) printf 'S186 %s status=%s marker=no\n' "$label" "$rc"
           if [ "$label" != C ]; then printf '%s\n' "$result"; fi
           return 2 ;;
    esac
    if [ "$rc" != 41 ]; then
        printf 'S186 %s unexpected status=%s\n' "$label" "$rc"; return 2
    fi
    if [ "$label" = C ] && [ "$steps" != " copy type object release" ]; then
        printf 'S186 incomplete or unexpected call order.\n'; return 2
    fi
    set -- "$target" /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib
    set -- "$@" /SaharaCompat07/patched/libncurses.5.4.dylib /usr/lib/libauto.dylib
    for path in $s186_libs; do set -- "$@" "/s181/$path"; done
    for path in "$@"; do
        case "$observed" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) printf 'S186 %s missing trace for %s\n' "$label" "$path"; return 2 ;;
        esac
    done
    printf '%s\n' "$expected"
    printf 'S186 %s status=41 marker=yes paths=yes\n' "$label"
}

s186() {
    local mounts f
    local IFS=$' \t\n'
    local s186_libs='IOKit CoreFoundation libedit.2.dylib Security libz.1.dylib libicucore.A.dylib libobjc.A.dylib libstdc++.6.dylib'
    if [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s186 c or s186 check.\n'; return 2
    fi
    if [ -n "${DYLD_INSERT_LIBRARIES:-}" ] || [ -n "${DYLD_FRAMEWORK_PATH:-}" ]; then
        printf 'S186 STOP. Unexpected loader overrides.\n'; return 2
    fi
    if [ -n "${DYLD_FALLBACK_LIBRARY_PATH:-}${DYLD_FALLBACK_FRAMEWORK_PATH:-}${DYLD_ROOT_PATH:-}${DYLD_IMAGE_SUFFIX:-}" ]; then
        printf 'S186 STOP. Unexpected search paths.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S186 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S186 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /SaharaMount24/mount /s184/utf8 /s186/type /s186/steps; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S186 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S186 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if [ -L /s186 ] || [ -L /s181 ] || [ -L /s79 ] || [ -L /SaharaCompat07/patched ] || [ -L /SaharaCompat07 ] || [ -L /SaharaMount24 ] || [ -L /s184 ]; then
        printf 'S186 STOP. Linked folder.\n'; return 2
    fi
    for f in $s186_libs; do
        if [ ! -f "/s181/$f" ] || [ -L "/s181/$f" ] || [ ! -r "/s181/$f" ]; then
            printf 'S186 STOP. Missing or linked copy %s.\n' "$f"; return 2
        fi
    done
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S186 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s186_mounts "$mounts"; then
        printf 'S186 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S186 read-only root verified. Shell 2 under PID 1.\n'
    for f in A B C A2; do
        _s186_probe "$f" || { printf 'S186 STOP at %s. Photograph this screen.\n' "$f"; return 2; }
    done
    printf 'S186 END. All four matched. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 1.86-CtlDictTrace ready. Type s186 c once.\n'
