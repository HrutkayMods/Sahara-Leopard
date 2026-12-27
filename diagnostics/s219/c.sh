# Source at the existing SaharaG3# prompt. No boot files are changed.
_s219_mounts() {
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
_s219_trace() {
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
    if [ "$count" = 0 ]; then printf 'S219 no TEXT ranges captured.\n'; fi
}

_s219_help() {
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
    printf 'S219 output lines=%s help=%s list=%s remove=%s\n' "$n" "$havehelp" "$havelist" "$haveremove"
    [ "$havehelp" = yes ] && [ "$havelist" = yes ] && [ "$haveremove" = yes ]
}

# Usage must identify the subcommand. A bootstrap_parent line is insufficient.
_s219_usage() {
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
            'usage: launchctl bootstrap [-s] -S <session-type>') matched=$((matched+1)) ;;
        esac
        if [ "$n" -lt 4 ]; then printf 'OUT %.98s\n' "$line"; fi
        n=$((n+1))
    done
    [ "$matched" = 1 ]
}

# Only a subshell running in a pipeline can reach exec.
_s219_shell() {
    local body ending
    body='
[ "$0" = -sh ] || exit 71
shopt -qo posix || exit 72
shopt -q login_shell || exit 73
case "$-" in *i*) exit 74 ;; esac
[ "$TERM" = vt100 ] || exit 75
[ "$DYLD_LIBRARY_PATH" = /s189:/s181:/s79:/SaharaCompat07/patched ] || exit 76
printf "S219 login -sh posix vt100 OK\n"
'
    case "$1" in
        C) ending='/s214/launchctl bootstrap -s </dev/null' ;;
        D) ending='/s214/launchctl help </dev/null' ;;
        *) return 2 ;;
    esac
    ending=$ending'
status=$?
printf "S219 helper returned %s\n" "$status"
exit "$status"'
    unset BASH_ENV ENV POSIXLY_CORRECT CDPATH || return 2
    export HOME=/dev HISTFILE=/dev/null TERM=vt100 || return 2
    set -o pipefail || return 2
    printf '%s\n' "$body" "$ending" | (exec -a -sh /bin/bash --noprofile --norc 2>&1)
}

_s219_checkshell() {
    local label observed rc path expect shelltrace
    label=$1
    observed=$2
    rc=$3
    expect=0
    if [ "$label" = C ]; then expect=1; fi
    [ "$rc" = "$expect" ] || return 2
    case "$observed" in *$'\nS219 login -sh posix vt100 OK\n'*) ;; *) return 2 ;; esac
    shelltrace=${observed%%$'\nS219 login -sh posix vt100 OK\n'*}
    shelltrace="$shelltrace"$'\n'
    for path in /bin/bash /SaharaCompat07/patched/libiconv.2.dylib /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib /SaharaCompat07/patched/libncurses.5.4.dylib; do
        case "$shelltrace" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) printf 'S219 %s missing shell trace for %s\n' "$label" "$path"; return 2 ;;
        esac
    done
    case "$observed" in
        *$'\n'"S219 helper returned $expect"$'\n'*) ;;
        *) printf 'S219 %s missing helper return marker.\n' "$label"; return 2 ;;
    esac
    printf 'S219 %s -sh mode=yes paths=yes status=%s\n' "$label" "$rc"
}

_s219_probe() {
    local icudir other label target result rc path observed expected id rest
    label=$1
    icudir=/s189
    other=/s181
    case "$label" in
        A|A2) target=/s193/file; expected='S193 bytes and build OK' ;;
        B|C|D) target=/s214/launchctl ;;
        *) return 2 ;;
    esac
    case "$label" in
        B) printf 'S219 B direct bootstrap -s without a session\n' ;;
        C) printf 'S219 C via -sh, same missing session\n' ;;
        D) printf 'S219 D fresh -sh, help only\n' ;;
    esac
    printf 'S219 %s %s ICU=%s\n' "$label" "$target" "$icudir"
    if result=$(
        export DYLD_PRINT_SEGMENTS=1 || exit 2
        export DYLD_LIBRARY_PATH=/s189:/s181:/s79:/SaharaCompat07/patched || exit 2
        export DYLD_PRINT_LIBRARIES=1 DYLD_PRINT_INITIALIZERS=1 || exit 2
        export DYLD_SHARED_REGION=avoid DYLD_NO_FIX_PREBINDING=1 || exit 2
        if [ "$label" = B ]; then
            "$target" bootstrap -s </dev/null 2>&1
        elif [ "$label" = C ] || [ "$label" = D ]; then
            _s219_shell "$label"
        else
            "$target" </dev/null 2>&1
        fi
    ); then rc=0; else rc=$?; fi
    observed=$'\n'"$result"$'\n'
    if [ "$label" = C ] || [ "$label" = D ]; then
        if ! _s219_checkshell "$label" "$observed" "$rc"; then
            printf 'S219 %s child mismatch. status=%s\n' "$label" "$rc"
            _s219_trace "$result"
            return 2
        fi
        # Require a separate loader trace for the command after the shell marker.
        observed=$'\n'"${observed#*$'\nS219 login -sh posix vt100 OK\n'}"
        result=$observed
    fi
    if [ "$label" = B ] || [ "$label" = C ]; then
        if ! _s219_usage "$result" || [ "$rc" != 1 ]; then
            printf 'S219 %s status=%s. Expected bootstrap usage and status 1.\n' "$label" "$rc"
            _s219_trace "$result"
            return 2
        fi
    elif [ "$label" = D ]; then
        if ! _s219_help "$result" || [ "$rc" != 0 ]; then
            printf 'S219 %s status=%s. Inspect help output.\n' "$label" "$rc"
            _s219_trace "$result"
            return 2
        fi
    else
        if [ "$rc" != 41 ]; then _s219_trace "$result"; fi
        case "$observed" in
            *$'\n'"$expected"$'\n'*) ;;
            *) printf 'S219 %s status=%s marker=no\n' "$label" "$rc"; return 2 ;;
        esac
        if [ "$rc" != 41 ]; then
            printf 'S219 %s unexpected status=%s\n' "$label" "$rc"; return 2
        fi
    fi
    case "$observed" in
        *$'\n'"dyld: loaded: $other/libicucore.A.dylib"$'\n'*|*$'\n'"dyld: loaded: /usr/lib/libicucore.A.dylib"$'\n'*)
            printf 'S219 %s unexpected ICU path.\n' "$label"; return 2 ;;
    esac
    set -- "$target" /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib
    set -- "$@" /SaharaCompat07/patched/libncurses.5.4.dylib /usr/lib/libauto.dylib
    for path in $s219_libs; do
        if [ "$path" = libicucore.A.dylib ]; then
            set -- "$@" "$icudir/$path"
        else
            set -- "$@" "/s181/$path"
        fi
    done
    for path in "$@"; do
        case "$observed" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) printf 'S219 %s missing trace for %s\n' "$label" "$path"; return 2 ;;
        esac
    done
    if [ "$label" = A ] || [ "$label" = A2 ]; then
        case "$observed" in
            *$'\nS193 id '*)
                rest=${observed#*$'\nS193 id '}
                id=${rest%%$'\n'*} ;;
            *) printf 'S219 missing build identifier.\n'; return 2 ;;
        esac
        case "$rest" in *$'\nS193 id '*) printf 'S219 duplicate build identifier.\n'; return 2 ;; esac
        case "$id" in
            ''|*[!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-]*)
                printf 'S219 unexpected build identifier.\n'; return 2 ;;
        esac
        if [ "${#id}" -gt 31 ]; then printf 'S219 long build identifier.\n'; return 2; fi
        printf 'S219 ProductBuildVersion=%s\n' "$id"
        if [ "$id" != "$ref" ]; then
            printf 'S219 build mismatch. G4 XML=%s\n' "$ref"; return 2
        else
            printf 'S219 G4 XML matched.\n'
        fi
    fi
    if [ "$label" = B ] || [ "$label" = C ]; then
        printf 'S219 %s bootstrap usage status=1 paths=yes\n' "$label"
    elif [ "$label" = D ]; then
        printf 'S219 %s launchctl help status=0 commands=yes paths=yes\n' "$label"
    else
        printf '%s\n' "$expected"
        printf 'S219 %s status=41 marker=yes paths=yes\n' "$label"
    fi
}

s219() {
    local mounts f ref
    local IFS=$' \t\n'
    local s219_libs='IOKit CoreFoundation libedit.2.dylib Security libz.1.dylib libicucore.A.dylib libobjc.A.dylib libstdc++.6.dylib'
    if [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s219 c or s219 check.\n'; return 2
    fi
    if [ -n "${DYLD_INSERT_LIBRARIES:-}" ] || [ -n "${DYLD_FRAMEWORK_PATH:-}" ]; then
        printf 'S219 STOP. Unexpected loader overrides.\n'; return 2
    fi
    if [ -n "${DYLD_FALLBACK_LIBRARY_PATH:-}${DYLD_FALLBACK_FRAMEWORK_PATH:-}${DYLD_ROOT_PATH:-}${DYLD_IMAGE_SUFFIX:-}" ]; then
        printf 'S219 STOP. Unexpected search paths.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S219 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S219 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /bin/bash /SaharaMount24/mount /s193/file /s214/launchctl; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S219 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S219 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if [ ! -f /s189/libicucore.A.dylib ] || [ -L /s189/libicucore.A.dylib ] || [ ! -r /s189/libicucore.A.dylib ]; then
        printf 'S219 STOP. Missing or linked test ICU.\n'; return 2
    fi
    if [ -L /bin ] || [ -L /s219 ] || [ -L /s208 ] || [ -L /s214 ] || [ -L /s189 ] || [ -L /s181 ] || [ -L /s79 ] || [ -L /SaharaCompat07/patched ] || [ -L /SaharaCompat07 ] || [ -L /SaharaMount24 ] || [ -L /s193 ]; then
        printf 'S219 STOP. Linked folder.\n'; return 2
    fi
    for f in $s219_libs; do
        if [ ! -f "/s181/$f" ] || [ -L "/s181/$f" ] || [ ! -r "/s181/$f" ]; then
            printf 'S219 STOP. Missing or linked copy %s.\n' "$f"; return 2
        fi
    done
    if [ ! -f /s208/build.txt ] || [ -L /s208/build.txt ] || ! IFS= read -r ref < /s208/build.txt; then
        printf 'S219 STOP. Missing or linked build reference.\n'; return 2
    fi
    case "$ref" in
        ''|*[!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-]*)
            printf 'S219 STOP. Invalid build reference.\n'; return 2 ;;
    esac
    if [ "${#ref}" -gt 31 ]; then printf 'S219 STOP. Long build reference.\n'; return 2; fi
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S219 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s219_mounts "$mounts"; then
        printf 'S219 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S219 read-only root verified. Shell 2 under PID 1.\n'
    for f in /System /System/Library /System/Library/CoreServices; do
        if [ -L "$f" ] || [ ! -d "$f" ]; then
            printf 'S219 STOP. Missing or linked system folder.\n'; return 2
        fi
    done
    f=/System/Library/CoreServices/SystemVersion.plist
    if [ -L "$f" ] || [ ! -f "$f" ] || [ ! -r "$f" ] || [ ! -s "$f" ]; then
        printf 'S219 STOP. Missing, linked, empty or unreadable system plist.\n'; return 2
    fi
    if [ "$ref" != 9L31b ]; then printf 'S219 STOP. Wrong build.\n'; return 2; fi
    # Each of C and D runs exactly one new child. Stop on any mismatch.
    for f in A B C D A2; do
        _s219_probe "$f" || { printf 'S219 STOP at %s. Photograph this screen.\n' "$f"; return 2; }
    done
    printf 'S219 END. All five matched. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 2.19-ShellReturn ready. Type s219 c once.\n'
