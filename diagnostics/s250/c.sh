# Source at the existing SaharaG3# prompt. No boot files are changed.
_s250_mounts() {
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
_s250_trace() {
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
                    _s250_show 'TEXT %.30s %.36s\n' "${image:-unknown}" "$span"
                fi
                count=$((count+1))
                image= ;;
            *"Mach exception"*|*"Fault PC"*|*"SRR1:"*|*"LR:"*|*"Exception code"*|*"Exception subcode"*|*"dyld: Library not loaded"*|*"Reason:"*|*"dyld: incompatible"*|*"dyld: Symbol not found"*)
                _s250_show '%s\n' "$line" || return 2
                n=$((n+1)) ;;
        esac
    done
    if [ "$count" = 0 ]; then _s250_show 'S250 no TEXT ranges captured.\n'; fi
}

_s250_help() {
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
        if [ "$n" -lt 3 ]; then _s250_show 'OUT %.92s\n' "$line"; fi
        n=$((n+1))
    done
    _s250_show 'S250 output lines=%s help=%s list=%s remove=%s\n' "$n" "$havehelp" "$havelist" "$haveremove"
    [ "$havehelp" = yes ] && [ "$havelist" = yes ] && [ "$haveremove" = yes ]
}

# Usage must identify the subcommand. A bootstrap_parent line is insufficient.
_s250_usage() {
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
        if [ "$n" -lt 4 ]; then _s250_show 'OUT %.98s\n' "$line"; fi
        n=$((n+1))
    done
    [ "$matched" = 1 ]
}

_s250_env() {
        export DYLD_PRINT_SEGMENTS=1 || return 2
        export DYLD_LIBRARY_PATH=/s189:/s181:/s79:/SaharaCompat07/patched || return 2
        export DYLD_PRINT_LIBRARIES=1 DYLD_PRINT_INITIALIZERS=1 || return 2
        export DYLD_SHARED_REGION=avoid DYLD_NO_FIX_PREBINDING=1 || return 2
}
_s250_setup() {
    unset BASH_ENV ENV POSIXLY_CORRECT CDPATH || return 2
    export HOME=/dev HISTFILE=/dev/null TERM=vt100 || return 2
    body='
[ "$0" = -sh ] || exit 71
shopt -qo posix || exit 72
shopt -q login_shell || exit 73
case "$-" in *i*) exit 74 ;; esac
[ "$TERM" = vt100 ] || exit 75
[ "$DYLD_LIBRARY_PATH" = /s189:/s181:/s79:/SaharaCompat07/patched ] || exit 76
s250_done() {
    printf "\nS250 EOF pid=%s rc=%s\n" "$$" "$1"
}
trap "s250_done \$?" 0 || exit 77
printf "S250 input pid=%s ppid=%s\n" "$$" "$PPID"
'
    set +o pipefail || return 2
}
_s250_child() {
        printf '%s\n' "$body$ending" | (exec -a -sh /bin/bash --noprofile --norc 2>&1) &
        pid=$!
        if wait "$pid"; then rc=0; else rc=$?; fi
        printf '\nS250 WAIT %s pid=%s rc=%s\n' "$label" "$pid" "$rc"
}

# One collector owns both children. Only its asynchronous children exec.
_s250_pair() {
    local body ending label pid rc
    _s250_setup || return 2
    for label in C D; do
        case "$label" in
            C) ending='/s214/launchctl bootstrap -s </dev/null' ;;
            D) ending='/s214/launchctl bootstrap -s </dev/null
status=$?
[ "$status" = 1 ] || exit 78
[ "$0" = -sh ] && shopt -qo posix && shopt -q login_shell || exit 79
printf "\nS250 RESUME pid=%s rc=%s\n" "$$" "$status"
/s214/launchctl help </dev/null' ;;
        esac
        _s250_child || return 2
        if [ "$label" = C ]; then
            [ "$rc" = 1 ] || return 2
            printf 'S250 NEXT\n'
        else
            [ "$rc" = 0 ] || return 2
        fi
    done
}

# Read the wait record and the shell markers independently. Keep only
# the helper's loader records for the subsequent command checks.
_s250_checkshell() {
    local footer pid pp mark path shelltrace rest
    footer=${result##*$'\n'}
    case "$footer" in "S250 WAIT $label pid="*" rc=$rc") ;; *) return 2 ;; esac
    pid=${footer#*pid=}
    pid=${pid%% *}
    case "$pid" in ''|*[!0-9]*|0*|1|2) return 2 ;; esac
    [ "$footer" = "S250 WAIT $label pid=$pid rc=$rc" ] || return 2
    rest=$'\n'"${result%$'\n'*}"$'\n'
    case "$rest" in *$'\nS250 WAIT '*|*$'\nS250 NEXT\n'*) return 2 ;; esac
    mark=$'\n'"S250 input pid=$pid ppid="
    case "$rest" in *"$mark"*) ;; *) return 2 ;; esac
    shelltrace=${rest%%"$mark"*}$'\n'
    rest=${rest#*"$mark"}
    pp=${rest%%$'\n'*}
    case "$pp" in ''|*[!0-9]*|0*|1|2|"$pid") return 2 ;; esac
    case "$shelltrace$rest" in *$'\nS250 input '*) return 2 ;; esac
    if [ "$label" = C ] || [ "$label" = R1 ]; then
        first_pid=$pid
        pair_ppid=$pp
    else
        [ "$pid" != "$first_pid" ] && [ "$pp" = "$pair_ppid" ] || return 2
    fi
    for path in /bin/bash /SaharaCompat07/patched/libiconv.2.dylib /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib /SaharaCompat07/patched/libncurses.5.4.dylib; do
        case "$shelltrace" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) _s250_show 'S250 %s missing shell trace for %s\n' "$label" "$path"; return 2 ;;
        esac
    done
    result=${rest#*$'\n'}
    mark=$'\n'"S250 EOF pid=$pid rc=$rc"$'\n\n'
    case "$result" in
        *"$mark") result=${result%"$mark"} ;;
        *) _s250_show 'S250 %s missing or unequal EOF status for pid=%s\n' "$label" "$pid"; return 2 ;;
    esac
    observed=$'\n'"$result"$'\n'
    case "$shelltrace$observed" in *$'\nS250 EOF '*) return 2 ;; esac
    shell_pid=$pid
    _s250_show 'S250 %s -sh pid=%s ppid=%s eof=%s wait=%s paths=yes\n' "$label" "$pid" "$pp" "$rc" "$rc"

}

_s250_probe() {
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
        B) _s250_show 'S250 B direct bootstrap -s without a session\n' ;;
        C) _s250_show 'S250 C wait for -sh EOF, same missing session\n' ;;
    esac
    _s250_show 'S250 %s %s ICU=%s\n' "$label" "$target" "$icudir"
    [ "$halted" = 0 ] || return 2
    if result=$(
        _s250_env || exit 2
        if [ "$label" = B ]; then
            "$target" bootstrap -s </dev/null 2>&1
        elif [ "$label" = C ]; then
            _s250_pair
        else
            "$target" </dev/null 2>&1
        fi
    ); then rc=0; else rc=$?; fi
    if [ "$label" = C ]; then
        local delim first_pid pair_ppid
        delim=$'\nS250 NEXT\n'
        case "$result" in
            *"$delim"*) ;;
            *) _s250_show 'S250 C no second child. Last line %.92s\n' "${result##*$'\n'}"
               _s250_trace "$result"
               return 2 ;;
        esac
        _s250_validate C "${result%%"$delim"*}" 1 || return 2
        stop_at=D
        _s250_show 'S250 D one -sh, missing session then help\n'
        _s250_validate D "${result#*"$delim"}" 0 || return 2
        [ "$rc" = 0 ] || return 2
        return 0
    fi
    _s250_validate "$label" "$result" "$rc"
}

_s250_paths() {
    local path
    case "$observed" in
        *$'\n'"dyld: loaded: $other/libicucore.A.dylib"$'\n'*|*$'\n'"dyld: loaded: /usr/lib/libicucore.A.dylib"$'\n'*)
            _s250_show 'S250 %s unexpected ICU path.\n' "$label"; return 2 ;;
    esac
    # Each command must supply exactly one executable load.
    local hit tail
    hit=$'\n'"dyld: loaded: $target"$'\n'
    case "$observed" in
        *"$hit"*) tail=${observed#*"$hit"} ;;
        *) _s250_show 'S250 %s missing executable trace.\n' "$label"; return 2 ;;
    esac
    case $'\n'"$tail" in *"$hit"*) _s250_show 'S250 %s duplicate executable trace.\n' "$label"; return 2 ;; esac
    set -- "$target" /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib
    set -- "$@" /SaharaCompat07/patched/libncurses.5.4.dylib /usr/lib/libauto.dylib
    for path in $s250_libs; do
        if [ "$path" = libicucore.A.dylib ]; then
            set -- "$@" "$icudir/$path"
        else
            set -- "$@" "/s181/$path"
        fi
    done
    for path in "$@"; do
        case "$observed" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) _s250_show 'S250 %s missing trace for %s\n' "$label" "$path"; return 2 ;;
        esac
    done
}

# Check the two helper traces separately so one cannot fill a gap in the other.
_s250_resume() {
    local mark before after
    mark=$'\n'"S250 RESUME pid=$shell_pid rc=1"$'\n'
    case "$result" in
        *"$mark"*) ;;
        *) _s250_show 'S250 D missing or mismatched resume record.\n'; return 2 ;;
    esac
    before=${result%%"$mark"*}
    after=${result#*"$mark"}
    case "$before$after" in *"S250 RESUME "*) return 2 ;; esac
    observed=$'\n'"$before"$'\n'
    if ! _s250_usage "$before" || ! _s250_paths; then
        _s250_show 'S250 D first command mismatch.\n'
        return 2
    fi
    _s250_show 'S250 D resumed pid=%s status=1 paths=yes\n' "$shell_pid"
    result=$after
    observed=$'\n'"$result"$'\n'
}

_s250_validate() {
    local label result rc observed path id rest shell_pid
    label=$1
    result=$2
    rc=$3
    observed=$'\n'"$result"$'\n'
    if [ "$label" = C ] || [ "$label" = D ]; then
        if ! _s250_checkshell; then
            _s250_show 'S250 %s child mismatch. Last line %.92s\n' "$label" "${result##*$'\n'}"
            _s250_trace "$result"
            return 2
        fi
    fi
    if [ "$label" = B ] || [ "$label" = C ]; then
        if ! _s250_usage "$result" || [ "$rc" != 1 ]; then
            _s250_show 'S250 %s status=%s. Expected bootstrap usage and status 1.\n' "$label" "$rc"
            _s250_trace "$result"
            return 2
        fi
    elif [ "$label" = D ]; then
        if ! _s250_resume; then
            _s250_trace "$result"
            return 2
        fi
        if ! _s250_help "$result" || [ "$rc" != 0 ]; then
            _s250_show 'S250 %s status=%s. Inspect help output.\n' "$label" "$rc"
            _s250_trace "$result"
            return 2
        fi
    else
        if [ "$rc" != 41 ]; then _s250_trace "$result"; fi
        case "$observed" in
            *$'\n'"$expected"$'\n'*) ;;
            *) _s250_show 'S250 %s status=%s marker=no\n' "$label" "$rc"; return 2 ;;
        esac
        if [ "$rc" != 41 ]; then
            _s250_show 'S250 %s unexpected status=%s\n' "$label" "$rc"; return 2
        fi
    fi
    _s250_paths || return 2
    if [ "$label" = A ] || [ "$label" = A2 ]; then
        case "$observed" in
            *$'\nS193 id '*)
                rest=${observed#*$'\nS193 id '}
                id=${rest%%$'\n'*} ;;
            *) _s250_show 'S250 missing build identifier.\n'; return 2 ;;
        esac
        case "$rest" in *$'\nS193 id '*) _s250_show 'S250 duplicate build identifier.\n'; return 2 ;; esac
        case "$id" in
            ''|*[!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-]*)
                _s250_show 'S250 unexpected build identifier.\n'; return 2 ;;
        esac
        if [ "${#id}" -gt 31 ]; then _s250_show 'S250 long build identifier.\n'; return 2; fi
        _s250_show 'S250 ProductBuildVersion=%s\n' "$id"
        if [ "$id" != "$ref" ]; then
            _s250_show 'S250 build mismatch. G4 XML=%s\n' "$ref"; return 2
        else
            _s250_show 'S250 G4 XML matched.\n'
        fi
    fi
    if [ "$label" = B ] || [ "$label" = C ]; then
        _s250_show 'S250 %s bootstrap usage status=1 paths=yes\n' "$label"
    elif [ "$label" = D ]; then
        _s250_show 'S250 %s launchctl help status=0 commands=yes paths=yes\n' "$label"
    else
        _s250_show '%s\n' "$expected"
        _s250_show 'S250 %s status=41 marker=yes paths=yes\n' "$label"
    fi
}

# Fixed command lists only. No part of the input comes from console arguments.
_s250_series() {
    local paging=off
    local batch=$1 actions finish want action saved label=C rc pid body ending
    local shell_pid first_pid pair_ppid mark block result observed
    local target=/s214/launchctl icudir=/s189 other=/s181
    case "$batch" in
        227) actions='H U'; finish='s250_return() { return "$1"; }; s250_return "$saved"'; rc=1 ;;
        228) actions='U'; finish='exit 0'; rc=0 ;;
        229) actions='U H U H'; finish='s250_return() { return "$1"; }; s250_return "$saved"'; rc=0 ;;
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
    printf "\nS250 PART %s pid=%s rc=%s\n" "$action" "$$" "$saved"
    case "$action/$saved" in U/1|H/0) ;; *) exit 81 ;; esac
    [ "$0" = -sh ] && shopt -qo posix && shopt -q login_shell || exit 82
done
'"$finish"
    if ! result=$(
        _s250_env || exit 2
        _s250_setup || exit 2
        _s250_child
    ); then return 2; fi
    if ! _s250_checkshell; then
        printf 'S%s child record mismatch. Last line %.92s\n' "$batch" "${result##*$'\n'}"
        _s250_trace "$result"
        return 2
    fi
    for action in $actions; do
        case "$action" in U) want=1 ;; H) want=0 ;; esac
        mark=$'\n'"S250 PART $action pid=$shell_pid rc=$want"$'\n'
        case "$result" in
            *"$mark"*) block=${result%%"$mark"*}; result=${result#*"$mark"} ;;
            *) printf 'S%s missing %s record\n' "$batch" "$action"; return 2 ;;
        esac
        case "$block" in *'S250 PART '*|*'S250 RESUME '*) return 2 ;; esac
        observed=$'\n'"$block"$'\n'
        _s250_paths || return 2
        case "$action" in
            U) _s250_usage "$block" || return 2 ;;
            H) _s250_help "$block" || return 2 ;;
        esac
    done
    [ -z "$result" ] || return 2
    printf 'S%s %s pid=%s exit=%s wait=%s paths=yes\n' "$batch" "$actions" "$shell_pid" "$rc" "$rc"
}


# Only the foreground parent reads console input. Never pipe the diagnostic
# into a pager. Retain the displayed lines until the next run or shutdown.
_s250_pause() {
    local answer
    printf 'S250 PHOTO %s - Return continues, q then Return stops > ' "$pg"
    if ! IFS= read -r answer || [ -n "$answer" ]; then
        printf '\nS250 STOP. Photo pause ended. Shell retained.\n'
        halted=1
        return 2
    fi
    pg=$((pg+1))
    used=1
    printf 'S250 PAGE %s  %s\n' "$pg" "$phase"
}

_s250_room() {
    [ "$halted" = 0 ] || return 2
    if [ $((used+$1)) -gt 46 ]; then _s250_pause || return 2; fi
    used=$((used+$1))
}

_s250_screen() {
    local chunk row
    while [ -n "$1" ]; do
        row=${1%%$'\n'*}
        if [ "$1" = "$row" ]; then set -- ''; else set -- "${1#*$'\n'}"; fi
        row=${row//$'\t'/ }
        row=${row//$'\r'/}
        row=${row//[[:cntrl:]]/?}
        while :; do
            _s250_room 1 || return 2
            chunk=${row:0:76}
            printf '%s\n' "$chunk" || return 2
            [ "${#row}" -gt 76 ] || break
            row=${row:76}
        done
    done
}

_s250_show() {
    local formatted
    if [ "${paging:-}" != on ]; then printf "$@"; return; fi
    [ "$halted" = 0 ] || return 2
    printf -v formatted "$@" || return 2
    S250_PHOTO="$S250_PHOTO$formatted"
    _s250_screen "$formatted"
}

_s250_replay() {
    local pg=1 used=1 halted=0 phase=REPLAY
    if [ -z "${S250_PHOTO:-}" ]; then printf 'S250 no previous output.\n'; return 2; fi
    printf 'S250 REPLAY 1 - saved script output only\n'
    _s250_screen "$S250_PHOTO" || return 2
    _s250_room 1 || return 2
    printf 'S250 replay finished. No probes run.\n'
}

# The collector owns the child PIDs. It runs one optional second child.
_s250_collect() {
    local label=R1 pid rc body ending
    _s250_env || return 2
    _s250_setup || return 2
    case "$1" in
        237) ending='/s214/launchctl help </dev/null' ;;
        238|239) ending='/s214/launchctl bootstrap -s </dev/null' ;;
        *) return 2 ;;
    esac
    _s250_child || return 2
    case "$rc" in
        0) return 0 ;;
        1) ;;
        *) return 2 ;;
    esac
    printf 'S250 RETRY\n'
    label=R2
    if [ "$1" != 239 ]; then ending='/s214/launchctl help </dev/null'; fi
    _s250_child || return 2
    # Hard cap of two launches even if the last exit was nonzero.
}

_s250_one() {
    local label=$1 result=$2 rc=$3 observed shell_pid
    _s250_checkshell || return 2
    _s250_paths || return 2
    if [ "$rc" = 1 ]; then _s250_usage "$result"; else _s250_help "$result"; fi
}

_s250_retry() {
    local paging=off batch=$1 captured delim first_pid pair_ppid last
    local target=/s214/launchctl icudir=/s189 other=/s181
    delim=$'\nS250 RETRY\n'
    if ! captured=$(_s250_collect "$batch"); then
        printf 'S%s unexpected child failure\n' "$batch"
        _s250_trace "$captured"
        return 2
    fi
    if [ "$batch" = 237 ]; then
        case "$captured" in *"$delim"*) return 2 ;; esac
        _s250_one R1 "$captured" 0 || return 2
        printf 'S237 help=0 children=1 retry skipped OK\n'
    else
        case "$captured" in *"$delim"*) ;; *) return 2 ;; esac
        last=${captured#*"$delim"}
        case $'\n'"$last" in *"$delim"*) return 2 ;; esac
        _s250_one R1 "${captured%%"$delim"*}" 1 || return 2
        if [ "$batch" = 238 ]; then
            _s250_one R2 "$last" 0 || return 2
            printf 'S238 usage=1 help=0 children=2 recovered OK\n'
        else
            _s250_one R2 "$last" 1 || return 2
            printf 'S239 usage=1 usage=1 children=2 retry limit OK\n'
        fi
    fi
}


# Keep both children under the same collector. Only a known first
# status allows one more child. Check both complete transcripts below.
_s250_bridge_collect() {
    local label=R1 pid rc body ending
    _s250_env || return 2
    _s250_setup || return 2
    case "$1" in
        247) ending='printf "S247 code 17\n"; exit 17' ;;
        248) ending='printf "S248 code 255\n"; exit 255' ;;
        249) ending='/s193/file </dev/null' ;;
        *) return 2 ;;
    esac
    _s250_child || return 2
    [ "$rc" = "$2" ] || return 2
    printf 'S250 BRIDGE\n'
    label=R2
    ending='/s214/launchctl help </dev/null'
    _s250_child || return 2
    [ "$rc" = 0 ]
}

_s250_bridge() {
    local paging=off batch=$1 captured delim first_pid pair_ppid last
    local label=R1 result rc observed shell_pid expected
    local target=/s193/file icudir=/s189 other=/s181
    case "$batch" in
        247) rc=17 ;;
        248) rc=255 ;;
        249) rc=41 ;;
        *) return 2 ;;
    esac
    delim=$'\nS250 BRIDGE\n'
    if ! captured=$(_s250_bridge_collect "$batch" "$rc"); then
        printf 'S%s unexpected child result. %.92s\n' "$batch" "${captured##*$'\n'}"
        _s250_trace "$captured"
        return 2
    fi
    case "$captured" in *"$delim"*) ;; *) return 2 ;; esac
    last=${captured#*"$delim"}
    case $'\n'"$last" in *"$delim"*) return 2 ;; esac
    result=${captured%%"$delim"*}
    _s250_checkshell || return 2
    if [ "$batch" = 249 ]; then
        expected='S193 bytes and build OK'
        _s250_validate A "$result" "$rc" || return 2
    elif [ "$result" != "S$batch code $rc"$'\n' ]; then
        printf 'S%s unexpected builtin marker\n' "$batch"
        return 2
    fi
    target=/s214/launchctl
    _s250_one R2 "$last" 0 || return 2
    printf 'S%s exit=%s wait=%s next help=0 two children OK\n' "$batch" "$rc" "$rc"
}


s250() {
    local mounts f ref stop_at
    local IFS=$' \t\n'
    local pg=1 used=1 halted=0 paging=on phase=START reserve
    if [ "$#" = 1 ] && [ "$1" = r ]; then _s250_replay; return $?; fi
    local s250_libs='IOKit CoreFoundation libedit.2.dylib Security libz.1.dylib libicucore.A.dylib libobjc.A.dylib libstdc++.6.dylib'
    if [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s250 c or s250 check.\n'; return 2
    fi
    if [ -n "${DYLD_INSERT_LIBRARIES:-}" ] || [ -n "${DYLD_FRAMEWORK_PATH:-}" ]; then
        printf 'S250 STOP. Unexpected loader overrides.\n'; return 2
    fi
    if [ -n "${DYLD_FALLBACK_LIBRARY_PATH:-}${DYLD_FALLBACK_FRAMEWORK_PATH:-}${DYLD_ROOT_PATH:-}${DYLD_IMAGE_SUFFIX:-}" ]; then
        printf 'S250 STOP. Unexpected search paths.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S250 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S250 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /bin/bash /SaharaMount24/mount /s193/file /s214/launchctl; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S250 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S250 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if [ ! -f /s189/libicucore.A.dylib ] || [ -L /s189/libicucore.A.dylib ] || [ ! -r /s189/libicucore.A.dylib ]; then
        printf 'S250 STOP. Missing or linked test ICU.\n'; return 2
    fi
    if [ -L /bin ] || [ -L /s250 ] || [ -L /s208 ] || [ -L /s214 ] || [ -L /s189 ] || [ -L /s181 ] || [ -L /s79 ] || [ -L /SaharaCompat07/patched ] || [ -L /SaharaCompat07 ] || [ -L /SaharaMount24 ] || [ -L /s193 ]; then
        printf 'S250 STOP. Linked folder.\n'; return 2
    fi
    for f in $s250_libs; do
        if [ ! -f "/s181/$f" ] || [ -L "/s181/$f" ] || [ ! -r "/s181/$f" ]; then
            printf 'S250 STOP. Missing or linked copy %s.\n' "$f"; return 2
        fi
    done
    if [ ! -f /s208/build.txt ] || [ -L /s208/build.txt ] || ! IFS= read -r ref < /s208/build.txt; then
        printf 'S250 STOP. Missing or linked build reference.\n'; return 2
    fi
    case "$ref" in
        ''|*[!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-]*)
            printf 'S250 STOP. Invalid build reference.\n'; return 2 ;;
    esac
    if [ "${#ref}" -gt 31 ]; then printf 'S250 STOP. Long build reference.\n'; return 2; fi
    S250_PHOTO=
    export -n S250_PHOTO || return 2
    _s250_show 'S250 PAGE 1. Photograph at PHOTO. Return continues.\n' || return 2
    _s250_room 1 || return 2
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        _s250_show 'S250 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    _s250_show '%s\n' "$mounts"
    [ "$halted" = 0 ] || return 2
    if ! _s250_mounts "$mounts"; then
        _s250_show 'S250 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    _s250_show 'S250 read-only root verified. Shell 2 under PID 1.\n'
    for f in /System /System/Library /System/Library/CoreServices; do
        if [ -L "$f" ] || [ ! -d "$f" ]; then
            _s250_show 'S250 STOP. Missing or linked system folder.\n'; return 2
        fi
    done
    f=/System/Library/CoreServices/SystemVersion.plist
    if [ -L "$f" ] || [ ! -f "$f" ] || [ ! -r "$f" ] || [ ! -s "$f" ]; then
        _s250_show 'S250 STOP. Missing, linked, empty or unreadable system plist.\n'; return 2
    fi
    if [ "$ref" != 9L31b ]; then _s250_show 'S250 STOP. Wrong build.\n'; return 2; fi
    # C collects and checks both wait records.
    local report
    for f in A B C 227 228 229 237 238 239 247 248 249 A2; do
        phase=$f
        [ "$halted" = 0 ] || return 2
        # Reserve for direct kernel messages, which bypass the shell.
        case "$f" in
            B|228|237|247|248|249) reserve=1 ;;
            C) reserve=3 ;;
            227|238|239) reserve=2 ;;
            229) reserve=4 ;;
            *) reserve=0 ;;
        esac
        # Keep a group intact when practical. Leave space for fault lines.
        if [ "$f" = 227 ] || [ "$f" = 237 ] || [ "$f" = 247 ]; then
            if [ "$used" -gt 30 ]; then _s250_pause || return 2; fi
        fi
        _s250_room "$reserve" || return 2
        stop_at=$f
        case "$f" in
            227|228|229|237|238|239|247|248|249)
                _s250_show 'S250 running S%s\n' "$f"
                [ "$halted" = 0 ] || return 2
                if report=$(case "$f" in 247|248|249) _s250_bridge "$f" ;; 237|238|239) _s250_retry "$f" ;; *) _s250_series "$f" ;; esac); then
                    _s250_show '%s\n' "${report##*$'\n'}"
                else
                    _s250_show '%s\nS250 STOP at S%s. Photograph this screen.\n' "$report" "$f"
                    return 2
                fi
                continue ;;
        esac
        _s250_probe "$f" || { _s250_show 'S250 STOP at %s. Photograph this screen.\n' "$stop_at"; return 2; }
    done
    [ "$halted" = 0 ] || return 2
    phase=SUMMARY
    if [ "$used" -gt 42 ]; then _s250_pause || return 2; fi
    _s250_show 'S250 9L31b A/A2=41 B=1 C=1 D=1,0. S227=1 S228=0 S229=0.\n'
    _s250_show 'S250 S237=0 S238=1,0 S239=1,1. Retry limits matched.\n' || return 2
    _s250_show 'S250 S247=17,0 S248=255,0 S249=41,0. Shell exits matched.\n' || return 2
    _s250_show 'S250 END. All 14 matched. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 2.50-ShellBridge ready. Type s250 c once.\n'
