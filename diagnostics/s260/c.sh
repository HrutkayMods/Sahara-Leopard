# Source at the existing SaharaG3# prompt. No boot files are changed.
_s260_mounts() {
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
_s260_trace() {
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
                if [ "${halted:-0}" = 0 ]; then
                    _s260_show 'TEXT %.30s %.36s\n' "${image:-unknown}" "$span"
                fi
                count=$((count+1))
                image= ;;
            *"Mach exception"*|*"Fault PC"*|*"SRR1:"*|*"LR:"*|*"Exception code"*|*"Exception subcode"*|*"dyld: Library not loaded"*|*"Reason:"*|*"dyld: incompatible"*|*"dyld: Symbol not found"*)
                _s260_show '%s\n' "$line" || return 2
                n=$((n+1)) ;;
        esac
    done
    if [ "$count" = 0 ]; then _s260_show 'S260 no TEXT ranges captured.\n'; fi
}

_s260_help() {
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
        if [ "$n" -lt 3 ]; then _s260_show 'OUT %.92s\n' "$line"; fi
        n=$((n+1))
    done
    _s260_show 'S260 output lines=%s help=%s list=%s remove=%s\n' "$n" "$havehelp" "$havelist" "$haveremove"
    [ "$havehelp" = yes ] && [ "$havelist" = yes ] && [ "$haveremove" = yes ]
}

# Usage must identify the subcommand. A bootstrap_parent line is insufficient.
_s260_usage() {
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
        if [ "$n" -lt 4 ]; then _s260_show 'OUT %.98s\n' "$line"; fi
        n=$((n+1))
    done
    [ "$matched" = 1 ]
}

_s260_env() {
        export DYLD_PRINT_SEGMENTS=1 || return 2
        export DYLD_LIBRARY_PATH=/s189:/s181:/s79:/SaharaCompat07/patched || return 2
        export DYLD_PRINT_LIBRARIES=1 DYLD_PRINT_INITIALIZERS=1 || return 2
        export DYLD_SHARED_REGION=avoid DYLD_NO_FIX_PREBINDING=1 || return 2
}
_s260_setup() {
    unset BASH_ENV ENV POSIXLY_CORRECT CDPATH || return 2
    export HOME=/dev HISTFILE=/dev/null TERM=vt100 || return 2
    body='
[ "$0" = -sh ] || exit 71
shopt -qo posix || exit 72
shopt -q login_shell || exit 73
case "$-" in *i*) exit 74 ;; esac
[ "$TERM" = vt100 ] || exit 75
[ "$DYLD_LIBRARY_PATH" = /s189:/s181:/s79:/SaharaCompat07/patched ] || exit 76
s260_done() {
    printf "\nS260 EOF pid=%s rc=%s\n" "$$" "$1"
}
trap "s260_done \$?" 0 || exit 77
printf "S260 input pid=%s ppid=%s\n" "$$" "$PPID"
'
    set +o pipefail || return 2
}
_s260_child() {
        printf '%s\n' "$body$ending" | (exec -a -sh /bin/bash --noprofile --norc 2>&1) &
        pid=$!
        if wait "$pid"; then rc=0; else rc=$?; fi
        printf '\nS260 WAIT %s pid=%s rc=%s\n' "$label" "$pid" "$rc"
}

# One collector owns both children. Only its asynchronous children exec.
_s260_pair() {
    local body ending label pid rc
    _s260_setup || return 2
    for label in C D; do
        case "$label" in
            C) ending='/s214/launchctl bootstrap -s </dev/null' ;;
            D) ending='/s214/launchctl bootstrap -s </dev/null
status=$?
[ "$status" = 1 ] || exit 78
[ "$0" = -sh ] && shopt -qo posix && shopt -q login_shell || exit 79
printf "\nS260 RESUME pid=%s rc=%s\n" "$$" "$status"
/s214/launchctl help </dev/null' ;;
        esac
        _s260_child || return 2
        if [ "$label" = C ]; then
            [ "$rc" = 1 ] || return 2
            printf 'S260 NEXT\n'
        else
            [ "$rc" = 0 ] || return 2
        fi
    done
}

# Read the wait record and the shell markers independently. Keep only
# the helper's loader records for the subsequent command checks.
_s260_checkshell() {
    local footer pid pp mark path shelltrace rest
    footer=${result##*$'\n'}
    case "$footer" in "S260 WAIT $label pid="*" rc=$rc") ;; *) return 2 ;; esac
    pid=${footer#*pid=}
    pid=${pid%% *}
    case "$pid" in ''|*[!0-9]*|0*|1|2) return 2 ;; esac
    [ "$footer" = "S260 WAIT $label pid=$pid rc=$rc" ] || return 2
    rest=$'\n'"${result%$'\n'*}"$'\n'
    case "$rest" in *$'\nS260 WAIT '*|*$'\nS260 NEXT\n'*) return 2 ;; esac
    mark=$'\n'"S260 input pid=$pid ppid="
    case "$rest" in *"$mark"*) ;; *) return 2 ;; esac
    shelltrace=${rest%%"$mark"*}$'\n'
    rest=${rest#*"$mark"}
    pp=${rest%%$'\n'*}
    case "$pp" in ''|*[!0-9]*|0*|1|2|"$pid") return 2 ;; esac
    case "$shelltrace$rest" in *$'\nS260 input '*) return 2 ;; esac
    if [ "$label" = C ] || [ "$label" = R1 ]; then
        first_pid=$pid
        pair_ppid=$pp
    else
        [ "$pid" != "$first_pid" ] && [ "$pp" = "$pair_ppid" ] || return 2
    fi
    _s260_shellpaths || return 2
    result=${rest#*$'\n'}
    mark=$'\n'"S260 EOF pid=$pid rc=$rc"$'\n\n'
    case "$result" in
        *"$mark") result=${result%"$mark"} ;;
        *) _s260_show 'S260 %s missing or unequal EOF status for pid=%s\n' "$label" "$pid"; return 2 ;;
    esac
    observed=$'\n'"$result"$'\n'
    case "$shelltrace$observed" in *$'\nS260 EOF '*) return 2 ;; esac
    shell_pid=$pid
    _s260_show 'S260 %s -sh pid=%s ppid=%s eof=%s wait=%s paths=yes\n' "$label" "$pid" "$pp" "$rc" "$rc"

}

_s260_probe() {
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
        B) _s260_show 'S260 B direct bootstrap -s without a session\n' ;;
        C) _s260_show 'S260 C wait for -sh EOF, same missing session\n' ;;
    esac
    _s260_show 'S260 %s %s ICU=%s\n' "$label" "$target" "$icudir"
    [ "$halted" = 0 ] || return 2
    if result=$(
        _s260_env || exit 2
        if [ "$label" = B ]; then
            "$target" bootstrap -s </dev/null 2>&1
        elif [ "$label" = C ]; then
            _s260_pair
        else
            "$target" </dev/null 2>&1
        fi
    ); then rc=0; else rc=$?; fi
    if [ "$label" = C ]; then
        local delim first_pid pair_ppid
        delim=$'\nS260 NEXT\n'
        case "$result" in
            *"$delim"*) ;;
            *) _s260_show 'S260 C no second child. Last line %.92s\n' "${result##*$'\n'}"
               _s260_trace "$result"
               return 2 ;;
        esac
        _s260_validate C "${result%%"$delim"*}" 1 || return 2
        stop_at=D
        _s260_show 'S260 D one -sh, missing session then help\n'
        _s260_validate D "${result#*"$delim"}" 0 || return 2
        [ "$rc" = 0 ] || return 2
        return 0
    fi
    _s260_validate "$label" "$result" "$rc"
}

_s260_paths() {
    local path
    case "$observed" in
        *$'\n'"dyld: loaded: $other/libicucore.A.dylib"$'\n'*|*$'\n'"dyld: loaded: /usr/lib/libicucore.A.dylib"$'\n'*)
            _s260_show 'S260 %s unexpected ICU path.\n' "$label"; return 2 ;;
    esac
    # Each command must supply exactly one executable load.
    local hit tail
    hit=$'\n'"dyld: loaded: $target"$'\n'
    case "$observed" in
        *"$hit"*) tail=${observed#*"$hit"} ;;
        *) _s260_show 'S260 %s missing executable trace.\n' "$label"; return 2 ;;
    esac
    case $'\n'"$tail" in *"$hit"*) _s260_show 'S260 %s duplicate executable trace.\n' "$label"; return 2 ;; esac
    set -- "$target" /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib
    set -- "$@" /SaharaCompat07/patched/libncurses.5.4.dylib /usr/lib/libauto.dylib
    for path in $s260_libs; do
        if [ "$path" = libicucore.A.dylib ]; then
            set -- "$@" "$icudir/$path"
        else
            set -- "$@" "/s181/$path"
        fi
    done
    for path in "$@"; do
        case "$observed" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) _s260_show 'S260 %s missing trace for %s\n' "$label" "$path"; return 2 ;;
        esac
    done
}

# Check the two helper traces separately so one cannot fill a gap in the other.
_s260_resume() {
    local mark before after
    mark=$'\n'"S260 RESUME pid=$shell_pid rc=1"$'\n'
    case "$result" in
        *"$mark"*) ;;
        *) _s260_show 'S260 D missing or mismatched resume record.\n'; return 2 ;;
    esac
    before=${result%%"$mark"*}
    after=${result#*"$mark"}
    case "$before$after" in *"S260 RESUME "*) return 2 ;; esac
    observed=$'\n'"$before"$'\n'
    if ! _s260_usage "$before" || ! _s260_paths; then
        _s260_show 'S260 D first command mismatch.\n'
        return 2
    fi
    _s260_show 'S260 D resumed pid=%s status=1 paths=yes\n' "$shell_pid"
    result=$after
    observed=$'\n'"$result"$'\n'
}

_s260_validate() {
    local label result rc observed path id rest shell_pid
    label=$1
    result=$2
    rc=$3
    observed=$'\n'"$result"$'\n'
    if [ "$label" = C ] || [ "$label" = D ]; then
        if ! _s260_checkshell; then
            _s260_show 'S260 %s child mismatch. Last line %.92s\n' "$label" "${result##*$'\n'}"
            _s260_trace "$result"
            return 2
        fi
    fi
    if [ "$label" = B ] || [ "$label" = C ]; then
        if ! _s260_usage "$result" || [ "$rc" != 1 ]; then
            _s260_show 'S260 %s status=%s. Expected bootstrap usage and status 1.\n' "$label" "$rc"
            _s260_trace "$result"
            return 2
        fi
    elif [ "$label" = D ]; then
        if ! _s260_resume; then
            _s260_trace "$result"
            return 2
        fi
        if ! _s260_help "$result" || [ "$rc" != 0 ]; then
            _s260_show 'S260 %s status=%s. Inspect help output.\n' "$label" "$rc"
            _s260_trace "$result"
            return 2
        fi
    else
        if [ "$rc" != 41 ]; then _s260_trace "$result"; fi
        case "$observed" in
            *$'\n'"$expected"$'\n'*) ;;
            *) _s260_show 'S260 %s status=%s marker=no\n' "$label" "$rc"; return 2 ;;
        esac
        if [ "$rc" != 41 ]; then
            _s260_show 'S260 %s unexpected status=%s\n' "$label" "$rc"; return 2
        fi
    fi
    _s260_paths || return 2
    if [ "$label" = A ] || [ "$label" = A2 ]; then
        case "$observed" in
            *$'\nS193 id '*)
                rest=${observed#*$'\nS193 id '}
                id=${rest%%$'\n'*} ;;
            *) _s260_show 'S260 missing build identifier.\n'; return 2 ;;
        esac
        case "$rest" in *$'\nS193 id '*) _s260_show 'S260 duplicate build identifier.\n'; return 2 ;; esac
        case "$id" in
            ''|*[!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-]*)
                _s260_show 'S260 unexpected build identifier.\n'; return 2 ;;
        esac
        if [ "${#id}" -gt 31 ]; then _s260_show 'S260 long build identifier.\n'; return 2; fi
        _s260_show 'S260 ProductBuildVersion=%s\n' "$id"
        if [ "$id" != "$ref" ]; then
            _s260_show 'S260 build mismatch. G4 XML=%s\n' "$ref"; return 2
        else
            _s260_show 'S260 G4 XML matched.\n'
        fi
    fi
    if [ "$label" = B ] || [ "$label" = C ]; then
        _s260_show 'S260 %s bootstrap usage status=1 paths=yes\n' "$label"
    elif [ "$label" = D ]; then
        _s260_show 'S260 %s launchctl help status=0 commands=yes paths=yes\n' "$label"
    else
        _s260_show '%s\n' "$expected"
        _s260_show 'S260 %s status=41 marker=yes paths=yes\n' "$label"
    fi
}

# Fixed command lists only. No part of the input comes from console arguments.
_s260_series() {
    local paging=off
    local batch=$1 actions finish want action saved label=C rc pid body ending
    local shell_pid first_pid pair_ppid mark block result observed
    local target=/s214/launchctl icudir=/s189 other=/s181
    case "$batch" in
        227) actions='H U'; finish='s260_return() { return "$1"; }; s260_return "$saved"'; rc=1 ;;
        228) actions='U'; finish='exit 0'; rc=0 ;;
        229) actions='U H U H'; finish='s260_return() { return "$1"; }; s260_return "$saved"'; rc=0 ;;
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
    printf "\nS260 PART %s pid=%s rc=%s\n" "$action" "$$" "$saved"
    case "$action/$saved" in U/1|H/0) ;; *) exit 81 ;; esac
    [ "$0" = -sh ] && shopt -qo posix && shopt -q login_shell || exit 82
done
'"$finish"
    if ! result=$(
        _s260_env || exit 2
        _s260_setup || exit 2
        _s260_child
    ); then return 2; fi
    if ! _s260_checkshell; then
        printf 'S%s child record mismatch. Last line %.92s\n' "$batch" "${result##*$'\n'}"
        _s260_trace "$result"
        return 2
    fi
    for action in $actions; do
        case "$action" in U) want=1 ;; H) want=0 ;; esac
        mark=$'\n'"S260 PART $action pid=$shell_pid rc=$want"$'\n'
        case "$result" in
            *"$mark"*) block=${result%%"$mark"*}; result=${result#*"$mark"} ;;
            *) printf 'S%s missing %s record\n' "$batch" "$action"; return 2 ;;
        esac
        case "$block" in *'S260 PART '*|*'S260 RESUME '*) return 2 ;; esac
        observed=$'\n'"$block"$'\n'
        _s260_paths || return 2
        case "$action" in
            U) _s260_usage "$block" || return 2 ;;
            H) _s260_help "$block" || return 2 ;;
        esac
    done
    [ -z "$result" ] || return 2
    printf 'S%s %s pid=%s exit=%s wait=%s paths=yes\n' "$batch" "$actions" "$shell_pid" "$rc" "$rc"
}


# Only the foreground parent reads console input. Never pipe the diagnostic
# into a pager. Retain the displayed lines until the next run or shutdown.
_s260_pause() {
    local answer
    printf 'S260 PHOTO %s - Return continues, q then Return stops > ' "$pg"
    if ! IFS= read -r answer || [ -n "$answer" ]; then
        printf '\nS260 STOP. Photo pause ended. Shell retained.\n'
        halted=1
        return 2
    fi
    pg=$((pg+1))
    used=1
    printf 'S260 PAGE %s  %s\n' "$pg" "$phase"
}

_s260_room() {
    [ "$halted" = 0 ] || return 2
    if [ $((used+$1)) -gt 46 ]; then _s260_pause || return 2; fi
    used=$((used+$1))
}

_s260_screen() {
    local chunk row
    while [ -n "$1" ]; do
        row=${1%%$'\n'*}
        if [ "$1" = "$row" ]; then set -- ''; else set -- "${1#*$'\n'}"; fi
        row=${row//$'\t'/ }
        row=${row//$'\r'/}
        row=${row//[[:cntrl:]]/?}
        while :; do
            _s260_room 1 || return 2
            chunk=${row:0:76}
            printf '%s\n' "$chunk" || return 2
            [ "${#row}" -gt 76 ] || break
            row=${row:76}
        done
    done
}

_s260_show() {
    local formatted
    if [ "${paging:-}" != on ]; then printf "$@"; return; fi
    [ "$halted" = 0 ] || return 2
    printf -v formatted "$@" || return 2
    S260_PHOTO="$S260_PHOTO$formatted"
    _s260_screen "$formatted"
}

_s260_replay() {
    local pg=1 used=1 halted=0 phase=REPLAY
    if [ -z "${S260_PHOTO:-}" ]; then printf 'S260 no previous output.\n'; return 2; fi
    printf 'S260 REPLAY 1 - saved script output only\n'
    _s260_screen "$S260_PHOTO" || return 2
    _s260_room 1 || return 2
    printf 'S260 replay finished. No probes run.\n'
}

# The collector owns the child PIDs. It runs one optional second child.
_s260_collect() {
    local label=R1 pid rc body ending
    _s260_env || return 2
    _s260_setup || return 2
    case "$1" in
        237) ending='/s214/launchctl help </dev/null' ;;
        238|239) ending='/s214/launchctl bootstrap -s </dev/null' ;;
        *) return 2 ;;
    esac
    _s260_child || return 2
    case "$rc" in
        0) return 0 ;;
        1) ;;
        *) return 2 ;;
    esac
    printf 'S260 RETRY\n'
    label=R2
    if [ "$1" != 239 ]; then ending='/s214/launchctl help </dev/null'; fi
    _s260_child || return 2
    # Hard cap of two launches even if the last exit was nonzero.
}

_s260_one() {
    local label=$1 result=$2 rc=$3 observed shell_pid
    _s260_checkshell || return 2
    _s260_paths || return 2
    if [ "$rc" = 1 ]; then _s260_usage "$result"; else _s260_help "$result"; fi
}

_s260_retry() {
    local paging=off batch=$1 captured delim first_pid pair_ppid last
    local target=/s214/launchctl icudir=/s189 other=/s181
    delim=$'\nS260 RETRY\n'
    if ! captured=$(_s260_collect "$batch"); then
        printf 'S%s unexpected child failure\n' "$batch"
        _s260_trace "$captured"
        return 2
    fi
    if [ "$batch" = 237 ]; then
        case "$captured" in *"$delim"*) return 2 ;; esac
        _s260_one R1 "$captured" 0 || return 2
        printf 'S237 help=0 children=1 retry skipped OK\n'
    else
        case "$captured" in *"$delim"*) ;; *) return 2 ;; esac
        last=${captured#*"$delim"}
        case $'\n'"$last" in *"$delim"*) return 2 ;; esac
        _s260_one R1 "${captured%%"$delim"*}" 1 || return 2
        if [ "$batch" = 238 ]; then
            _s260_one R2 "$last" 0 || return 2
            printf 'S238 usage=1 help=0 children=2 recovered OK\n'
        else
            _s260_one R2 "$last" 1 || return 2
            printf 'S239 usage=1 usage=1 children=2 retry limit OK\n'
        fi
    fi
}


# Keep both children under the same collector. Only a known first
# status allows one more child. Check both complete transcripts below.
_s260_bridge_collect() {
    local label=R1 pid rc body ending
    _s260_env || return 2
    _s260_setup || return 2
    case "$1" in
        247) ending='printf "S247 code 17\n"; exit 17' ;;
        248) ending='printf "S248 code 255\n"; exit 255' ;;
        249) ending='/s193/file </dev/null' ;;
        *) return 2 ;;
    esac
    _s260_child || return 2
    [ "$rc" = "$2" ] || return 2
    printf 'S260 BRIDGE\n'
    label=R2
    ending='/s214/launchctl help </dev/null'
    _s260_child || return 2
    [ "$rc" = 0 ]
}

_s260_bridge() {
    local paging=off batch=$1 captured delim first_pid pair_ppid last
    local label=R1 result rc observed shell_pid expected
    local target=/s193/file icudir=/s189 other=/s181
    case "$batch" in
        247) rc=17 ;;
        248) rc=255 ;;
        249) rc=41 ;;
        *) return 2 ;;
    esac
    delim=$'\nS260 BRIDGE\n'
    if ! captured=$(_s260_bridge_collect "$batch" "$rc"); then
        printf 'S%s unexpected child result. %.92s\n' "$batch" "${captured##*$'\n'}"
        _s260_trace "$captured"
        return 2
    fi
    case "$captured" in *"$delim"*) ;; *) return 2 ;; esac
    last=${captured#*"$delim"}
    case $'\n'"$last" in *"$delim"*) return 2 ;; esac
    result=${captured%%"$delim"*}
    _s260_checkshell || return 2
    if [ "$batch" = 249 ]; then
        expected='S193 bytes and build OK'
        _s260_validate A "$result" "$rc" || return 2
    elif [ "$result" != "S$batch code $rc"$'\n' ]; then
        printf 'S%s unexpected builtin marker\n' "$batch"
        return 2
    fi
    target=/s214/launchctl
    _s260_one R2 "$last" 0 || return 2
    printf 'S%s exit=%s wait=%s next help=0 two children OK\n' "$batch" "$rc" "$rc"
}


_s260_shellpaths() {
    local path
    for path in /bin/bash /SaharaCompat07/patched/libiconv.2.dylib /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib /SaharaCompat07/patched/libncurses.5.4.dylib; do
        case "$shelltrace" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) _s260_show 'S260 %s missing shell trace for %s\n' "$label" "$path"; return 2 ;;
        esac
    done
}

# One child, two images. Fixed script text is the only -c input.
# The first shell's exit trap must disappear during exec.
_s260_swap_collect() {
    local label=R1 pid rc body ending payload
    _s260_env || return 2
    _s260_setup || return 2
    case "$1" in
        257) payload='printf "S257 replaced\n"; exit 17' ;;
        258) payload='/s214/launchctl bootstrap -s </dev/null' ;;
        259) payload='/s214/launchctl help </dev/null' ;;
        *) return 2 ;;
    esac
    case "$body$payload" in *"'"*) return 2 ;; esac
    ending="exec -a -sh /bin/bash --noprofile --norc -c '$body$payload' -sh </dev/null"
    body=${body/S260 input/S260 before}
    _s260_child
}

_s260_swap() {
    local paging=off label=R1 rc result observed shell_pid first_pid pair_ppid
    local target=/s214/launchctl icudir=/s189 other=/s181 mark line shelltrace
    case "$1" in
        257) rc=17 ;;
        258) rc=1 ;;
        259) rc=0 ;;
        *) return 2 ;;
    esac
    result=$(_s260_swap_collect "$1") || return 2
    mark=$'\nS260 before '
    case "$result" in *"$mark"*) ;; *) printf 'Missing first PID\n'; return 2 ;; esac
    shelltrace=$'\n'${result%%"$mark"*}$'\n'
    result=${result#*"$mark"}
    line=${result%%$'\n'*}
    result=${result#*$'\n'}
    case "$shelltrace$result" in *"$mark"*) return 2 ;; esac
    case "$shelltrace" in *$'\nS260 '*) return 2 ;; esac
    _s260_shellpaths || return 2
    if ! _s260_checkshell; then
        printf 'S%s second shell mismatch. %.78s\n' "$1" "${result##*$'\n'}"
        _s260_trace "$result"
        return 2
    fi
    if [ "$line" != "pid=$shell_pid ppid=$pair_ppid" ]; then
        printf 'S%s PID or parent changed\n' "$1"
        return 2
    fi
    case "$1" in
        257) [ "$result" = $'S257 replaced\n' ] || return 2 ;;
        258) _s260_paths && _s260_usage "$result" || return 2 ;;
        259) _s260_paths && _s260_help "$result" || return 2 ;;
    esac
    printf 'S%s exec same pid=%s ppid=%s wait=%s both shells OK\n' "$1" "$shell_pid" "$pair_ppid" "$rc"
}

# Display the G4's fixed-format static findings as data only.
_s260_map() {
    local file=/s260/map.txt row tail
    [ -f "$file" ] && [ -r "$file" ] && [ ! -L "$file" ] || return 2
    {
        IFS= read -r row || return 2
        if IFS= read -r tail || [ -n "$tail" ]; then return 2; fi
    } < "$file"
    case "$row" in *[!0-9a-fYNX\ ]*) return 2 ;; esac
    local IFS=' '
    set -- $row
    [ "$#" = 5 ] && [ "$row" = "$1 $2 $3 $4 $5" ] || return 2
    case "$1" in *[!0-9a-f]*|?????????*) return 2 ;; esac
    case "$2" in *[!0-9]*|?????*) return 2 ;; esac
    case "$3$4$5" in [YNX][YNX][YNX]) ;; *) return 2 ;; esac
    _s260_show 'S260 G4 model exec=%s sites=%s scalar=%s zero=%s pair=%s\n' "$@"
}


s260() {
    local mounts f ref stop_at
    local IFS=$' \t\n'
    local pg=1 used=1 halted=0 paging=on phase=START reserve
    if [ "$#" = 1 ] && [ "$1" = r ]; then _s260_replay; return $?; fi
    local s260_libs='IOKit CoreFoundation libedit.2.dylib Security libz.1.dylib libicucore.A.dylib libobjc.A.dylib libstdc++.6.dylib'
    if [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s260 c or s260 check.\n'; return 2
    fi
    if [ -n "${DYLD_INSERT_LIBRARIES:-}" ] || [ -n "${DYLD_FRAMEWORK_PATH:-}" ]; then
        printf 'S260 STOP. Unexpected loader overrides.\n'; return 2
    fi
    if [ -n "${DYLD_FALLBACK_LIBRARY_PATH:-}${DYLD_FALLBACK_FRAMEWORK_PATH:-}${DYLD_ROOT_PATH:-}${DYLD_IMAGE_SUFFIX:-}" ]; then
        printf 'S260 STOP. Unexpected search paths.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S260 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S260 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /bin/bash /SaharaMount24/mount /s193/file /s214/launchctl; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S260 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S260 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if [ ! -f /s189/libicucore.A.dylib ] || [ -L /s189/libicucore.A.dylib ] || [ ! -r /s189/libicucore.A.dylib ]; then
        printf 'S260 STOP. Missing or linked test ICU.\n'; return 2
    fi
    if [ -L /bin ] || [ -L /s260 ] || [ -L /s208 ] || [ -L /s214 ] || [ -L /s189 ] || [ -L /s181 ] || [ -L /s79 ] || [ -L /SaharaCompat07/patched ] || [ -L /SaharaCompat07 ] || [ -L /SaharaMount24 ] || [ -L /s193 ]; then
        printf 'S260 STOP. Linked folder.\n'; return 2
    fi
    for f in $s260_libs; do
        if [ ! -f "/s181/$f" ] || [ -L "/s181/$f" ] || [ ! -r "/s181/$f" ]; then
            printf 'S260 STOP. Missing or linked copy %s.\n' "$f"; return 2
        fi
    done
    if [ ! -f /s208/build.txt ] || [ -L /s208/build.txt ] || ! IFS= read -r ref < /s208/build.txt; then
        printf 'S260 STOP. Missing or linked build reference.\n'; return 2
    fi
    case "$ref" in
        ''|*[!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-]*)
            printf 'S260 STOP. Invalid build reference.\n'; return 2 ;;
    esac
    if [ "${#ref}" -gt 31 ]; then printf 'S260 STOP. Long build reference.\n'; return 2; fi
    S260_PHOTO=
    export -n S260_PHOTO || return 2
    _s260_show 'S260 PAGE 1. Photograph at PHOTO. Return continues.\n' || return 2
    _s260_room 1 || return 2
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        _s260_show 'S260 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    _s260_show '%s\n' "$mounts"
    [ "$halted" = 0 ] || return 2
    if ! _s260_mounts "$mounts"; then
        _s260_show 'S260 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    _s260_show 'S260 read-only root verified. Shell 2 under PID 1.\n'
    for f in /System /System/Library /System/Library/CoreServices; do
        if [ -L "$f" ] || [ ! -d "$f" ]; then
            _s260_show 'S260 STOP. Missing or linked system folder.\n'; return 2
        fi
    done
    f=/System/Library/CoreServices/SystemVersion.plist
    if [ -L "$f" ] || [ ! -f "$f" ] || [ ! -r "$f" ] || [ ! -s "$f" ]; then
        _s260_show 'S260 STOP. Missing, linked, empty or unreadable system plist.\n'; return 2
    fi
    if [ "$ref" != 9L31b ]; then _s260_show 'S260 STOP. Wrong build.\n'; return 2; fi
    # C collects and checks both wait records.
    local report
    _s260_map || { _s260_show 'S260 STOP. Check G4 map.\n'; return 2; }
    for f in A B C 257 258 259 227 228 229 237 238 239 247 248 249 A2; do
        phase=$f
        [ "$halted" = 0 ] || return 2
        # Reserve for direct kernel messages, which bypass the shell.
        case "$f" in
            B|258|259|228|237|247|248|249) reserve=1 ;;
            C) reserve=3 ;;
            227|238|239) reserve=2 ;;
            229) reserve=4 ;;
            *) reserve=0 ;;
        esac
        # Keep a group intact when practical. Leave space for fault lines.
        if [ "$f" = 227 ] || [ "$f" = 237 ] || [ "$f" = 247 ]; then
            if [ "$used" -gt 30 ]; then _s260_pause || return 2; fi
        fi
        _s260_room "$reserve" || return 2
        stop_at=$f
        case "$f" in
            257|258|259|227|228|229|237|238|239|247|248|249)
                _s260_show 'S260 running S%s\n' "$f"
                [ "$halted" = 0 ] || return 2
                if report=$(case "$f" in 257|258|259) _s260_swap "$f" ;; 247|248|249) _s260_bridge "$f" ;; 237|238|239) _s260_retry "$f" ;; *) _s260_series "$f" ;; esac); then
                    _s260_show '%s\n' "${report##*$'\n'}"
                else
                    _s260_show '%s\nS260 STOP at S%s. Photograph this screen.\n' "$report" "$f"
                    return 2
                fi
                continue ;;
        esac
        _s260_probe "$f" || { _s260_show 'S260 STOP at %s. Photograph this screen.\n' "$stop_at"; return 2; }
    done
    [ "$halted" = 0 ] || return 2
    phase=SUMMARY
    if [ "$used" -gt 42 ]; then _s260_pause || return 2; fi
    _s260_show 'S260 9L31b A/A2=41 B=1 C=1 D=1,0. S227=1 S228=0 S229=0.\n'
    _s260_show 'S260 S237=0 S238=1,0 S239=1,1. Retry limits matched.\n' || return 2
    _s260_show 'S260 S247=17,0 S248=255,0 S249=41,0. S257=17 S258=1 S259=0.\n' || return 2
    _s260_show 'S260 END. All 17 matched. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 2.60-ShellHandoff ready. Type s260 c once.\n'
