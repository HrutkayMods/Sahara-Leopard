# Source at the existing SaharaG3# prompt. No boot files are changed.
_s218_mounts() {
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
_s218_trace() {
    local rest line image span count detail n
    rest=$1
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
            *"Mach exception"*|*"Fault PC"*|*"SRR1:"*|*"LR:"*|*"Exception code"*|*"Exception subcode"*|*"dyld: Library not loaded"*|*"Reason:"*|*"dyld: incompatible"*|*"dyld: Symbol not found"*)
                if [ "$n" -lt 8 ]; then printf '%.100s\n' "$line"; fi
                n=$((n+1)) ;;
        esac
    done
    if [ "$count" = 0 ]; then printf 'S218 no TEXT ranges captured.\n'; fi
}

_s218_help() {
    local rest line word havehelp havelist haveremove n
    rest=$1
    havehelp=no
    havelist=no
    haveremove=no
    n=0
    while [ -n "$rest" ]; do
        line=${rest%%$'\n'*}
        if [ "$rest" = "$line" ]; then rest=; else rest=${rest#*$'\n'}; fi
        case "$line" in
            dyld:*|' '*__*|'') continue ;;
        esac
        line=${line#"${line%%[![:space:]]*}"}
        word=${line%%[[:space:]]*}
        case "$word" in
            help) havehelp=yes ;;
            list) havelist=yes ;;
            remove) haveremove=yes ;;
        esac
        if [ "$n" -lt 3 ]; then printf 'OUT %.92s\n' "$line"; fi
        n=$((n+1))
    done
    printf 'S218 output lines=%s help=%s list=%s remove=%s\n' "$n" "$havehelp" "$havelist" "$haveremove"
    [ "$havehelp" = yes ] && [ "$havelist" = yes ] && [ "$haveremove" = yes ]
}

# Usage must identify the subcommand. A bootstrap_parent line is insufficient.
_s218_usage() {
    local rest line matched n
    rest=$1
    matched=0
    n=0
    while [ -n "$rest" ]; do
        line=${rest%%$'\n'*}
        if [ "$rest" = "$line" ]; then rest=; else rest=${rest#*$'\n'}; fi
        case "$line" in
            dyld:*|' '*__*|'') continue ;;
        esac
        line=${line#"${line%%[![:space:]]*}"}
        case "$line" in
            [Uu]sage*' bootstrap '*|bootstrap' '*'-S'*) matched=$((matched+1)) ;;
        esac
        if [ "$n" -lt 4 ]; then printf 'OUT %.98s\n' "$line"; fi
        n=$((n+1))
    done
    [ "$matched" = 1 ]
}

_s218_probe() {
    local icudir other label target result rc path observed expected id rest
    label=$1
    icudir=/s189
    other=/s181
    case "$label" in
        A|A2) target=/s193/file; expected='S193 bytes and build OK' ;;
        B|C|D) target=/s214/launchctl ;;
        *) return 2 ;;
    esac
    if [ "$label" = C ]; then printf 'S218 C bootstrap without a session\n'; fi
    if [ "$label" = D ]; then printf 'S218 D bootstrap -s without a session\n'; fi
    printf 'S218 %s %s ICU=%s\n' "$label" "$target" "$icudir"
    if result=$(
        export DYLD_PRINT_SEGMENTS=1 || exit 2
        export DYLD_LIBRARY_PATH=/s189:/s181:/s79:/SaharaCompat07/patched || exit 2
        export DYLD_PRINT_LIBRARIES=1 DYLD_PRINT_INITIALIZERS=1 || exit 2
        export DYLD_SHARED_REGION=avoid DYLD_NO_FIX_PREBINDING=1 || exit 2
        if [ "$label" = C ]; then
            "$target" bootstrap </dev/null 2>&1
        elif [ "$label" = D ]; then
            "$target" bootstrap -s </dev/null 2>&1
        elif [ "$label" = B ]; then
            "$target" help </dev/null 2>&1
        else
            "$target" </dev/null 2>&1
        fi
    ); then rc=0; else rc=$?; fi
    observed=$'\n'"$result"$'\n'
    if [ "$label" = C ] || [ "$label" = D ]; then
        if ! _s218_usage "$result" || [ "$rc" != 1 ]; then
            printf 'S218 %s status=%s. Expected bootstrap usage and status 1.\n' "$label" "$rc"
            _s218_trace "$result"
            return 2
        fi
    elif [ "$label" = B ]; then
        if ! _s218_help "$result" || [ "$rc" != 0 ]; then
            printf 'S218 %s status=%s. Inspect help output.\n' "$label" "$rc"
            _s218_trace "$result"
            return 2
        fi
    else
        if [ "$rc" != 41 ]; then _s218_trace "$result"; fi
        case "$observed" in
            *$'\n'"$expected"$'\n'*) ;;
            *) printf 'S218 %s status=%s marker=no\n' "$label" "$rc"; return 2 ;;
        esac
        if [ "$rc" != 41 ]; then
            printf 'S218 %s unexpected status=%s\n' "$label" "$rc"; return 2
        fi
    fi
    case "$observed" in
        *$'\n'"dyld: loaded: $other/libicucore.A.dylib"$'\n'*|*$'\n'"dyld: loaded: /usr/lib/libicucore.A.dylib"$'\n'*)
            printf 'S218 %s unexpected ICU path.\n' "$label"; return 2 ;;
    esac
    set -- "$target" /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib
    set -- "$@" /SaharaCompat07/patched/libncurses.5.4.dylib /usr/lib/libauto.dylib
    for path in $s218_libs; do
        if [ "$path" = libicucore.A.dylib ]; then
            set -- "$@" "$icudir/$path"
        else
            set -- "$@" "/s181/$path"
        fi
    done
    for path in "$@"; do
        case "$observed" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) printf 'S218 %s missing trace for %s\n' "$label" "$path"; return 2 ;;
        esac
    done
    if [ "$label" = A ] || [ "$label" = A2 ]; then
        case "$observed" in
            *$'\nS193 id '*)
                rest=${observed#*$'\nS193 id '}
                id=${rest%%$'\n'*} ;;
            *) printf 'S218 missing build identifier.\n'; return 2 ;;
        esac
        case "$rest" in *$'\nS193 id '*) printf 'S218 duplicate build identifier.\n'; return 2 ;; esac
        case "$id" in
            ''|*[!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-]*)
                printf 'S218 unexpected build identifier.\n'; return 2 ;;
        esac
        if [ "${#id}" -gt 31 ]; then printf 'S218 long build identifier.\n'; return 2; fi
        printf 'S218 ProductBuildVersion=%s\n' "$id"
        if [ "$id" != "$ref" ]; then
            printf 'S218 build mismatch. G4 XML=%s\n' "$ref"; return 2
        else
            printf 'S218 G4 XML matched.\n'
        fi
    fi
    if [ "$label" = C ] || [ "$label" = D ]; then
        printf 'S218 %s bootstrap usage status=1 paths=yes\n' "$label"
    elif [ "$label" = B ]; then
        printf 'S218 %s launchctl help status=0 commands=yes paths=yes\n' "$label"
    else
        printf '%s\n' "$expected"
        printf 'S218 %s status=41 marker=yes paths=yes\n' "$label"
    fi
}

s218() {
    local mounts f ref
    local IFS=$' \t\n'
    local s218_libs='IOKit CoreFoundation libedit.2.dylib Security libz.1.dylib libicucore.A.dylib libobjc.A.dylib libstdc++.6.dylib'
    if [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s218 c or s218 check.\n'; return 2
    fi
    if [ -n "${DYLD_INSERT_LIBRARIES:-}" ] || [ -n "${DYLD_FRAMEWORK_PATH:-}" ]; then
        printf 'S218 STOP. Unexpected loader overrides.\n'; return 2
    fi
    if [ -n "${DYLD_FALLBACK_LIBRARY_PATH:-}${DYLD_FALLBACK_FRAMEWORK_PATH:-}${DYLD_ROOT_PATH:-}${DYLD_IMAGE_SUFFIX:-}" ]; then
        printf 'S218 STOP. Unexpected search paths.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S218 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S218 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /SaharaMount24/mount /s193/file /s214/launchctl; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S218 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S218 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if [ ! -f /s189/libicucore.A.dylib ] || [ -L /s189/libicucore.A.dylib ] || [ ! -r /s189/libicucore.A.dylib ]; then
        printf 'S218 STOP. Missing or linked test ICU.\n'; return 2
    fi
    if [ -L /bin ] || [ -L /s218 ] || [ -L /s208 ] || [ -L /s214 ] || [ -L /s189 ] || [ -L /s181 ] || [ -L /s79 ] || [ -L /SaharaCompat07/patched ] || [ -L /SaharaCompat07 ] || [ -L /SaharaMount24 ] || [ -L /s193 ]; then
        printf 'S218 STOP. Linked folder.\n'; return 2
    fi
    for f in $s218_libs; do
        if [ ! -f "/s181/$f" ] || [ -L "/s181/$f" ] || [ ! -r "/s181/$f" ]; then
            printf 'S218 STOP. Missing or linked copy %s.\n' "$f"; return 2
        fi
    done
    if [ ! -f /s208/build.txt ] || [ -L /s208/build.txt ] || ! IFS= read -r ref < /s208/build.txt; then
        printf 'S218 STOP. Missing or linked build reference.\n'; return 2
    fi
    case "$ref" in
        ''|*[!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-]*)
            printf 'S218 STOP. Invalid build reference.\n'; return 2 ;;
    esac
    if [ "${#ref}" -gt 31 ]; then printf 'S218 STOP. Long build reference.\n'; return 2; fi
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S218 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s218_mounts "$mounts"; then
        printf 'S218 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S218 read-only root verified. Shell 2 under PID 1.\n'
    for f in /System /System/Library /System/Library/CoreServices; do
        if [ -L "$f" ] || [ ! -d "$f" ]; then
            printf 'S218 STOP. Missing or linked system folder.\n'; return 2
        fi
    done
    f=/System/Library/CoreServices/SystemVersion.plist
    if [ -L "$f" ] || [ ! -f "$f" ] || [ ! -r "$f" ] || [ ! -s "$f" ]; then
        printf 'S218 STOP. Missing, linked, empty or unreadable system plist.\n'; return 2
    fi
    if [ "$ref" != 9L31b ]; then printf 'S218 STOP. Wrong build.\n'; return 2; fi
    for f in A B C D A2; do
        _s218_probe "$f" || { printf 'S218 STOP at %s. Photograph this screen.\n' "$f"; return 2; }
    done
    printf 'S218 END. All five matched. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 2.18-BootstrapUsage ready. Type s218 c once.\n'
