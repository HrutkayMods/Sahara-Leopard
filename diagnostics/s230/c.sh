# Source at the existing SaharaG3# prompt. No boot files are changed.
_s230_mounts() {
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
_s230_trace() {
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
    if [ "$count" = 0 ]; then printf 'S230 no TEXT ranges captured.\n'; fi
}

_s230_help() {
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
    printf 'S230 output lines=%s help=%s list=%s remove=%s\n' "$n" "$havehelp" "$havelist" "$haveremove"
    [ "$havehelp" = yes ] && [ "$havelist" = yes ] && [ "$haveremove" = yes ]
}

# Usage must identify the subcommand. A bootstrap_parent line is insufficient.
_s230_usage() {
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

_s230_env() {
        export DYLD_PRINT_SEGMENTS=1 || return 2
        export DYLD_LIBRARY_PATH=/s189:/s181:/s79:/SaharaCompat07/patched || return 2
        export DYLD_PRINT_LIBRARIES=1 DYLD_PRINT_INITIALIZERS=1 || return 2
        export DYLD_SHARED_REGION=avoid DYLD_NO_FIX_PREBINDING=1 || return 2
}
_s230_setup() {
    unset BASH_ENV ENV POSIXLY_CORRECT CDPATH || return 2
    export HOME=/dev HISTFILE=/dev/null TERM=vt100 || return 2
    body='
[ "$0" = -sh ] || exit 71
shopt -qo posix || exit 72
shopt -q login_shell || exit 73
case "$-" in *i*) exit 74 ;; esac
[ "$TERM" = vt100 ] || exit 75
[ "$DYLD_LIBRARY_PATH" = /s189:/s181:/s79:/SaharaCompat07/patched ] || exit 76
s230_done() {
    printf "\nS230 EOF pid=%s rc=%s\n" "$$" "$1"
}
trap "s230_done \$?" 0 || exit 77
printf "S230 input pid=%s ppid=%s\n" "$$" "$PPID"
'
    set +o pipefail || return 2
}
_s230_child() {
        printf '%s\n' "$body$ending" | (exec -a -sh /bin/bash --noprofile --norc 2>&1) &
        pid=$!
        if wait "$pid"; then rc=0; else rc=$?; fi
        printf '\nS230 WAIT %s pid=%s rc=%s\n' "$label" "$pid" "$rc"
}

# One collector owns both children. Only its asynchronous children exec.
_s230_pair() {
    local body ending label pid rc
    _s230_setup || return 2
    for label in C D; do
        case "$label" in
            C) ending='/s214/launchctl bootstrap -s </dev/null' ;;
            D) ending='/s214/launchctl bootstrap -s </dev/null
status=$?
[ "$status" = 1 ] || exit 78
[ "$0" = -sh ] && shopt -qo posix && shopt -q login_shell || exit 79
printf "\nS230 RESUME pid=%s rc=%s\n" "$$" "$status"
/s214/launchctl help </dev/null' ;;
        esac
        _s230_child || return 2
        if [ "$label" = C ]; then
            [ "$rc" = 1 ] || return 2
            printf 'S230 NEXT\n'
        else
            [ "$rc" = 0 ] || return 2
        fi
    done
}

# Read the wait record and the shell markers independently. Keep only
# the helper's loader records for the subsequent command checks.
_s230_checkshell() {
    local footer pid pp mark path shelltrace rest
    footer=${result##*$'\n'}
    case "$footer" in "S230 WAIT $label pid="*" rc=$rc") ;; *) return 2 ;; esac
    pid=${footer#*pid=}
    pid=${pid%% *}
    case "$pid" in ''|*[!0-9]*|0*|1|2) return 2 ;; esac
    [ "$footer" = "S230 WAIT $label pid=$pid rc=$rc" ] || return 2
    rest=$'\n'"${result%$'\n'*}"$'\n'
    case "$rest" in *$'\nS230 WAIT '*|*$'\nS230 NEXT\n'*) return 2 ;; esac
    mark=$'\n'"S230 input pid=$pid ppid="
    case "$rest" in *"$mark"*) ;; *) return 2 ;; esac
    shelltrace=${rest%%"$mark"*}$'\n'
    rest=${rest#*"$mark"}
    pp=${rest%%$'\n'*}
    case "$pp" in ''|*[!0-9]*|0*|1|2|"$pid") return 2 ;; esac
    case "$shelltrace$rest" in *$'\nS230 input '*) return 2 ;; esac
    if [ "$label" = C ]; then
        first_pid=$pid
        pair_ppid=$pp
    else
        [ "$pid" != "$first_pid" ] && [ "$pp" = "$pair_ppid" ] || return 2
    fi
    for path in /bin/bash /SaharaCompat07/patched/libiconv.2.dylib /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib /SaharaCompat07/patched/libncurses.5.4.dylib; do
        case "$shelltrace" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) printf 'S230 %s missing shell trace for %s\n' "$label" "$path"; return 2 ;;
        esac
    done
    result=${rest#*$'\n'}
    mark=$'\n'"S230 EOF pid=$pid rc=$rc"$'\n\n'
    case "$result" in
        *"$mark") result=${result%"$mark"} ;;
        *) printf 'S230 %s missing or unequal EOF status for pid=%s\n' "$label" "$pid"; return 2 ;;
    esac
    observed=$'\n'"$result"$'\n'
    case "$shelltrace$observed" in *$'\nS230 EOF '*) return 2 ;; esac
    shell_pid=$pid
    printf 'S230 %s -sh pid=%s ppid=%s eof=%s wait=%s paths=yes\n' "$label" "$pid" "$pp" "$rc" "$rc"

}

_s230_probe() {
    local icudir other label target result rc path observed expected id rest
    label=$1
    icudir=/s189
    other=/s181
    case "$label" in
        A|A2) target=/s193/file; expected='S193 bytes and build OK' ;;
        B|C) target=/s214/launchctl ;;
        *) return 2 ;;
    esac
    case "$label" in
        B) printf 'S230 B direct bootstrap -s without a session\n' ;;
        C) printf 'S230 C wait for -sh EOF, same missing session\n' ;;
    esac
    printf 'S230 %s %s ICU=%s\n' "$label" "$target" "$icudir"
    if result=$(
        _s230_env || exit 2
        if [ "$label" = B ]; then
            "$target" bootstrap -s </dev/null 2>&1
        elif [ "$label" = C ]; then
            _s230_pair
        else
            "$target" </dev/null 2>&1
        fi
    ); then rc=0; else rc=$?; fi
    if [ "$label" = C ]; then
        local delim first_pid pair_ppid
        delim=$'\nS230 NEXT\n'
        case "$result" in
            *"$delim"*) ;;
            *) printf 'S230 C no second child. Last line %.92s\n' "${result##*$'\n'}"
               _s230_trace "$result"
               return 2 ;;
        esac
        _s230_validate C "${result%%"$delim"*}" 1 || return 2
        stop_at=D
        printf 'S230 D one -sh, missing session then help\n'
        _s230_validate D "${result#*"$delim"}" 0 || return 2
        [ "$rc" = 0 ] || return 2
        return 0
    fi
    _s230_validate "$label" "$result" "$rc"
}

_s230_paths() {
    local path
    case "$observed" in
        *$'\n'"dyld: loaded: $other/libicucore.A.dylib"$'\n'*|*$'\n'"dyld: loaded: /usr/lib/libicucore.A.dylib"$'\n'*)
            printf 'S230 %s unexpected ICU path.\n' "$label"; return 2 ;;
    esac
    # Each command must supply exactly one executable load.
    local hit tail
    hit=$'\n'"dyld: loaded: $target"$'\n'
    case "$observed" in
        *"$hit"*) tail=${observed#*"$hit"} ;;
        *) printf 'S230 %s missing executable trace.\n' "$label"; return 2 ;;
    esac
    case $'\n'"$tail" in *"$hit"*) printf 'S230 %s duplicate executable trace.\n' "$label"; return 2 ;; esac
    set -- "$target" /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib
    set -- "$@" /SaharaCompat07/patched/libncurses.5.4.dylib /usr/lib/libauto.dylib
    for path in $s230_libs; do
        if [ "$path" = libicucore.A.dylib ]; then
            set -- "$@" "$icudir/$path"
        else
            set -- "$@" "/s181/$path"
        fi
    done
    for path in "$@"; do
        case "$observed" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) printf 'S230 %s missing trace for %s\n' "$label" "$path"; return 2 ;;
        esac
    done
}

# Check the two helper traces separately so one cannot fill a gap in the other.
_s230_resume() {
    local mark before after
    mark=$'\n'"S230 RESUME pid=$shell_pid rc=1"$'\n'
    case "$result" in
        *"$mark"*) ;;
        *) printf 'S230 D missing or mismatched resume record.\n'; return 2 ;;
    esac
    before=${result%%"$mark"*}
    after=${result#*"$mark"}
    case "$before$after" in *"S230 RESUME "*) return 2 ;; esac
    observed=$'\n'"$before"$'\n'
    if ! _s230_usage "$before" || ! _s230_paths; then
        printf 'S230 D first command mismatch.\n'
        return 2
    fi
    printf 'S230 D resumed pid=%s status=1 paths=yes\n' "$shell_pid"
    result=$after
    observed=$'\n'"$result"$'\n'
}

_s230_validate() {
    local label result rc observed path id rest shell_pid
    label=$1
    result=$2
    rc=$3
    observed=$'\n'"$result"$'\n'
    if [ "$label" = C ] || [ "$label" = D ]; then
        if ! _s230_checkshell; then
            printf 'S230 %s child mismatch. Last line %.92s\n' "$label" "${result##*$'\n'}"
            _s230_trace "$result"
            return 2
        fi
    fi
    if [ "$label" = B ] || [ "$label" = C ]; then
        if ! _s230_usage "$result" || [ "$rc" != 1 ]; then
            printf 'S230 %s status=%s. Expected bootstrap usage and status 1.\n' "$label" "$rc"
            _s230_trace "$result"
            return 2
        fi
    elif [ "$label" = D ]; then
        if ! _s230_resume; then
            _s230_trace "$result"
            return 2
        fi
        if ! _s230_help "$result" || [ "$rc" != 0 ]; then
            printf 'S230 %s status=%s. Inspect help output.\n' "$label" "$rc"
            _s230_trace "$result"
            return 2
        fi
    else
        if [ "$rc" != 41 ]; then _s230_trace "$result"; fi
        case "$observed" in
            *$'\n'"$expected"$'\n'*) ;;
            *) printf 'S230 %s status=%s marker=no\n' "$label" "$rc"; return 2 ;;
        esac
        if [ "$rc" != 41 ]; then
            printf 'S230 %s unexpected status=%s\n' "$label" "$rc"; return 2
        fi
    fi
    _s230_paths || return 2
    if [ "$label" = A ] || [ "$label" = A2 ]; then
        case "$observed" in
            *$'\nS193 id '*)
                rest=${observed#*$'\nS193 id '}
                id=${rest%%$'\n'*} ;;
            *) printf 'S230 missing build identifier.\n'; return 2 ;;
        esac
        case "$rest" in *$'\nS193 id '*) printf 'S230 duplicate build identifier.\n'; return 2 ;; esac
        case "$id" in
            ''|*[!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-]*)
                printf 'S230 unexpected build identifier.\n'; return 2 ;;
        esac
        if [ "${#id}" -gt 31 ]; then printf 'S230 long build identifier.\n'; return 2; fi
        printf 'S230 ProductBuildVersion=%s\n' "$id"
        if [ "$id" != "$ref" ]; then
            printf 'S230 build mismatch. G4 XML=%s\n' "$ref"; return 2
        else
            printf 'S230 G4 XML matched.\n'
        fi
    fi
    if [ "$label" = B ] || [ "$label" = C ]; then
        printf 'S230 %s bootstrap usage status=1 paths=yes\n' "$label"
    elif [ "$label" = D ]; then
        printf 'S230 %s launchctl help status=0 commands=yes paths=yes\n' "$label"
    else
        printf '%s\n' "$expected"
        printf 'S230 %s status=41 marker=yes paths=yes\n' "$label"
    fi
}

# Fixed command lists only. No part of the input comes from console arguments.
_s230_series() {
    local batch=$1 actions finish want action saved label=C rc pid body ending
    local shell_pid first_pid pair_ppid mark block result observed
    local target=/s214/launchctl icudir=/s189 other=/s181
    case "$batch" in
        227) actions='H U'; finish='s230_return() { return "$1"; }; s230_return "$saved"'; rc=1 ;;
        228) actions='U'; finish='exit 0'; rc=0 ;;
        229) actions='U H U H'; finish='s230_return() { return "$1"; }; s230_return "$saved"'; rc=0 ;;
        *) return 2 ;;
    esac
    ending='
for action in '"$actions"'; do
    case "$action" in
        U) /s214/launchctl bootstrap -s </dev/null ;;
        H) /s214/launchctl help </dev/null ;;
        *) exit 80 ;;
    esac
    saved=$?
    printf "\nS230 PART %s pid=%s rc=%s\n" "$action" "$$" "$saved"
    case "$action/$saved" in U/1|H/0) ;; *) exit 81 ;; esac
    [ "$0" = -sh ] && shopt -qo posix && shopt -q login_shell || exit 82
done
'"$finish"
    if ! result=$(
        _s230_env || exit 2
        _s230_setup || exit 2
        _s230_child
    ); then return 2; fi
    if ! _s230_checkshell; then
        printf 'S%s child record mismatch. Last line %.92s\n' "$batch" "${result##*$'\n'}"
        _s230_trace "$result"
        return 2
    fi
    for action in $actions; do
        case "$action" in U) want=1 ;; H) want=0 ;; esac
        mark=$'\n'"S230 PART $action pid=$shell_pid rc=$want"$'\n'
        case "$result" in
            *"$mark"*) block=${result%%"$mark"*}; result=${result#*"$mark"} ;;
            *) printf 'S%s missing %s record\n' "$batch" "$action"; return 2 ;;
        esac
        case "$block" in *'S230 PART '*|*'S230 RESUME '*) return 2 ;; esac
        observed=$'\n'"$block"$'\n'
        _s230_paths || return 2
        case "$action" in
            U) _s230_usage "$block" || return 2 ;;
            H) _s230_help "$block" || return 2 ;;
        esac
    done
    [ -z "$result" ] || return 2
    printf 'S%s %s pid=%s exit=%s wait=%s paths=yes\n' "$batch" "$actions" "$shell_pid" "$rc" "$rc"
}


s230() {
    local mounts f ref stop_at
    local IFS=$' \t\n'
    local s230_libs='IOKit CoreFoundation libedit.2.dylib Security libz.1.dylib libicucore.A.dylib libobjc.A.dylib libstdc++.6.dylib'
    if [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s230 c or s230 check.\n'; return 2
    fi
    if [ -n "${DYLD_INSERT_LIBRARIES:-}" ] || [ -n "${DYLD_FRAMEWORK_PATH:-}" ]; then
        printf 'S230 STOP. Unexpected loader overrides.\n'; return 2
    fi
    if [ -n "${DYLD_FALLBACK_LIBRARY_PATH:-}${DYLD_FALLBACK_FRAMEWORK_PATH:-}${DYLD_ROOT_PATH:-}${DYLD_IMAGE_SUFFIX:-}" ]; then
        printf 'S230 STOP. Unexpected search paths.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S230 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S230 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /bin/bash /SaharaMount24/mount /s193/file /s214/launchctl; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S230 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S230 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if [ ! -f /s189/libicucore.A.dylib ] || [ -L /s189/libicucore.A.dylib ] || [ ! -r /s189/libicucore.A.dylib ]; then
        printf 'S230 STOP. Missing or linked test ICU.\n'; return 2
    fi
    if [ -L /bin ] || [ -L /s230 ] || [ -L /s208 ] || [ -L /s214 ] || [ -L /s189 ] || [ -L /s181 ] || [ -L /s79 ] || [ -L /SaharaCompat07/patched ] || [ -L /SaharaCompat07 ] || [ -L /SaharaMount24 ] || [ -L /s193 ]; then
        printf 'S230 STOP. Linked folder.\n'; return 2
    fi
    for f in $s230_libs; do
        if [ ! -f "/s181/$f" ] || [ -L "/s181/$f" ] || [ ! -r "/s181/$f" ]; then
            printf 'S230 STOP. Missing or linked copy %s.\n' "$f"; return 2
        fi
    done
    if [ ! -f /s208/build.txt ] || [ -L /s208/build.txt ] || ! IFS= read -r ref < /s208/build.txt; then
        printf 'S230 STOP. Missing or linked build reference.\n'; return 2
    fi
    case "$ref" in
        ''|*[!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-]*)
            printf 'S230 STOP. Invalid build reference.\n'; return 2 ;;
    esac
    if [ "${#ref}" -gt 31 ]; then printf 'S230 STOP. Long build reference.\n'; return 2; fi
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S230 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s230_mounts "$mounts"; then
        printf 'S230 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S230 read-only root verified. Shell 2 under PID 1.\n'
    for f in /System /System/Library /System/Library/CoreServices; do
        if [ -L "$f" ] || [ ! -d "$f" ]; then
            printf 'S230 STOP. Missing or linked system folder.\n'; return 2
        fi
    done
    f=/System/Library/CoreServices/SystemVersion.plist
    if [ -L "$f" ] || [ ! -f "$f" ] || [ ! -r "$f" ] || [ ! -s "$f" ]; then
        printf 'S230 STOP. Missing, linked, empty or unreadable system plist.\n'; return 2
    fi
    if [ "$ref" != 9L31b ]; then printf 'S230 STOP. Wrong build.\n'; return 2; fi
    # C collects and checks both wait records.
    local report
    for f in A B C 227 228 229 A2; do
        stop_at=$f
        case "$f" in
            227|228|229)
                printf 'S230 running S%s\n' "$f"
                if report=$(_s230_series "$f"); then
                    printf '%s\n' "${report##*$'\n'}"
                else
                    printf '%s\nS230 STOP at S%s. Photograph this screen.\n' "$report" "$f"
                    return 2
                fi
                continue ;;
        esac
        _s230_probe "$f" || { printf 'S230 STOP at %s. Photograph this screen.\n' "$stop_at"; return 2; }
    done
    printf 'S230 9L31b A/A2=41 B=1 C=1 D=1,0. S227=1 S228=0 S229=0.\n'
    printf 'S230 END. All eight matched. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 2.30-ShellBatch ready. Type s230 c once.\n'
