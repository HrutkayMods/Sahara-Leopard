# Source at the existing SaharaG3# prompt. No boot files are changed.
_s430_mounts() {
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
_s430_trace() {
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
                    _s430_show 'TEXT %.30s %.36s\n' "${image:-unknown}" "$span"
                fi
                count=$((count+1))
                image= ;;
            *"Mach exception"*|*"Fault PC"*|*"SRR1:"*|*"LR:"*|*"Exception code"*|*"Exception subcode"*|*"dyld: Library not loaded"*|*"Reason:"*|*"dyld: incompatible"*|*"dyld: Symbol not found"*)
                _s430_show '%s\n' "$line" || return 2
                n=$((n+1)) ;;
        esac
    done
    if [ "$count" = 0 ]; then _s430_show 'S430 no TEXT ranges captured.\n'; fi
}

_s430_help() {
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
        if [ "$n" -lt 3 ]; then _s430_show 'OUT %.92s\n' "$line"; fi
        n=$((n+1))
    done
    _s430_show 'S430 output lines=%s help=%s list=%s remove=%s\n' "$n" "$havehelp" "$havelist" "$haveremove"
    [ "$havehelp" = yes ] && [ "$havelist" = yes ] && [ "$haveremove" = yes ]
}

# Usage must identify the subcommand. A bootstrap_parent line is insufficient.
_s430_usage() {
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
        if [ "$n" -lt 4 ]; then _s430_show 'OUT %.98s\n' "$line"; fi
        n=$((n+1))
    done
    [ "$matched" = 1 ]
}

_s430_env() {
        export DYLD_PRINT_SEGMENTS=1 || return 2
        export DYLD_LIBRARY_PATH=/s189:/s181:/s79:/SaharaCompat07/patched || return 2
        export DYLD_PRINT_LIBRARIES=1 DYLD_PRINT_INITIALIZERS=1 || return 2
        export DYLD_SHARED_REGION=avoid DYLD_NO_FIX_PREBINDING=1 || return 2
}
_s430_setup() {
    unset BASH_ENV ENV POSIXLY_CORRECT CDPATH || return 2
    export HOME=/dev HISTFILE=/dev/null TERM=vt100 || return 2
    body='
[ "$0" = -sh ] || exit 71
shopt -qo posix || exit 72
shopt -q login_shell || exit 73
case "$-" in *i*) exit 74 ;; esac
[ "$TERM" = vt100 ] || exit 75
[ "$DYLD_LIBRARY_PATH" = /s189:/s181:/s79:/SaharaCompat07/patched ] || exit 76
s430_done() {
    printf "\nS430 EOF pid=%s rc=%s\n" "$$" "$1"
}
trap "s430_done \$?" 0 || exit 77
printf "S430 input pid=%s ppid=%s\n" "$$" "$PPID"
'
    set +o pipefail || return 2
}
_s430_child() {
    if [ -n "$feed" ]; then
        printf '%s\n' "$body$ending" | (exec -a -sh /bin/bash --noprofile --norc -c "$feed" -sh 2>&1) &
    else
        printf '%s\n' "$body$ending" | (exec -a -sh /bin/bash --noprofile --norc 2>&1) &
    fi
        pid=$!
        if wait "$pid"; then rc=0; else rc=$?; fi
        printf '\nS430 WAIT %s pid=%s rc=%s\n' "$label" "$pid" "$rc"
}

# One collector owns both children. Only its asynchronous children exec.
_s430_pair() {
    local body ending label pid rc
    _s430_setup || return 2
    for label in C D; do
        case "$label" in
            C) ending='/s214/launchctl bootstrap -s </dev/null' ;;
            D) ending='/s214/launchctl bootstrap -s </dev/null
status=$?
[ "$status" = 1 ] || exit 78
[ "$0" = -sh ] && shopt -qo posix && shopt -q login_shell || exit 79
printf "\nS430 RESUME pid=%s rc=%s\n" "$$" "$status"
/s214/launchctl help </dev/null' ;;
        esac
        _s430_child || return 2
        if [ "$label" = C ]; then
            [ "$rc" = 1 ] || return 2
            printf 'S430 NEXT\n'
        else
            [ "$rc" = 0 ] || return 2
        fi
    done
}

# Read the wait record and the shell markers independently. Keep only
# the helper's loader records for the subsequent command checks.
_s430_checkshell() {
    local footer pid pp mark path shelltrace rest
    footer=${result##*$'\n'}
    case "$footer" in "S430 WAIT $label pid="*" rc=$rc") ;; *) return 2 ;; esac
    pid=${footer#*pid=}
    pid=${pid%% *}
    case "$pid" in ''|*[!0-9]*|0*|1|2) return 2 ;; esac
    [ "$footer" = "S430 WAIT $label pid=$pid rc=$rc" ] || return 2
    rest=$'\n'"${result%$'\n'*}"$'\n'
    case "$rest" in *$'\nS430 WAIT '*|*$'\nS430 NEXT\n'*) return 2 ;; esac
    mark=$'\n'"S430 input pid=$pid ppid="
    case "$rest" in *"$mark"*) ;; *) return 2 ;; esac
    shelltrace=${rest%%"$mark"*}$'\n'
    rest=${rest#*"$mark"}
    pp=${rest%%$'\n'*}
    case "$pp" in ''|*[!0-9]*|0*|1|2|"$pid") return 2 ;; esac
    case "$shelltrace$rest" in *$'\nS430 input '*) return 2 ;; esac
    if [ "$label" = C ] || [ "$label" = R1 ]; then
        first_pid=$pid
        pair_ppid=$pp
    else
        [ "$pid" != "$first_pid" ] && [ "$pp" = "$pair_ppid" ] || return 2
    fi
    _s430_shellpaths || return 2
    result=${rest#*$'\n'}
    mark=$'\n'"S430 EOF pid=$pid rc=$rc"$'\n\n'
    case "$result" in
        *"$mark") result=${result%"$mark"} ;;
        *) _s430_show 'S430 %s missing or unequal EOF status for pid=%s\n' "$label" "$pid"; return 2 ;;
    esac
    observed=$'\n'"$result"$'\n'
    case "$shelltrace$observed" in *$'\nS430 EOF '*) return 2 ;; esac
    shell_pid=$pid
    _s430_show 'S430 %s -sh pid=%s ppid=%s eof=%s wait=%s paths=yes\n' "$label" "$pid" "$pp" "$rc" "$rc"

}

_s430_probe() {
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
        B) _s430_show 'S430 B direct bootstrap -s without a session\n' ;;
        C) _s430_show 'S430 C wait for -sh EOF, same missing session\n' ;;
    esac
    _s430_show 'S430 %s %s ICU=%s\n' "$label" "$target" "$icudir"
    [ "$halted" = 0 ] || return 2
    if result=$(
        _s430_env || exit 2
        if [ "$label" = B ]; then
            "$target" bootstrap -s </dev/null 2>&1
        elif [ "$label" = C ]; then
            _s430_pair
        else
            "$target" </dev/null 2>&1
        fi
    ); then rc=0; else rc=$?; fi
    if [ "$label" = C ]; then
        local delim first_pid pair_ppid
        delim=$'\nS430 NEXT\n'
        case "$result" in
            *"$delim"*) ;;
            *) _s430_show 'S430 C no second child. Last line %.92s\n' "${result##*$'\n'}"
               _s430_trace "$result"
               return 2 ;;
        esac
        _s430_validate C "${result%%"$delim"*}" 1 || return 2
        stop_at=D
        _s430_show 'S430 D one -sh, missing session then help\n'
        _s430_validate D "${result#*"$delim"}" 0 || return 2
        [ "$rc" = 0 ] || return 2
        return 0
    fi
    _s430_validate "$label" "$result" "$rc"
}

_s430_paths() {
    local path
    case "$observed" in
        *$'\n'"dyld: loaded: $other/libicucore.A.dylib"$'\n'*|*$'\n'"dyld: loaded: /usr/lib/libicucore.A.dylib"$'\n'*)
            _s430_show 'S430 %s unexpected ICU path.\n' "$label"; return 2 ;;
    esac
    # Each command must supply exactly one executable load.
    local hit tail
    hit=$'\n'"dyld: loaded: $target"$'\n'
    case "$observed" in
        *"$hit"*) tail=${observed#*"$hit"} ;;
        *) _s430_show 'S430 %s missing executable trace.\n' "$label"; return 2 ;;
    esac
    case $'\n'"$tail" in *"$hit"*) _s430_show 'S430 %s duplicate executable trace.\n' "$label"; return 2 ;; esac
    set -- "$target" /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib
    set -- "$@" /SaharaCompat07/patched/libncurses.5.4.dylib /usr/lib/libauto.dylib
    for path in $s430_libs; do
        if [ "$path" = libicucore.A.dylib ]; then
            set -- "$@" "$icudir/$path"
        else
            set -- "$@" "/s181/$path"
        fi
    done
    for path in "$@"; do
        case "$observed" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) _s430_show 'S430 %s missing trace for %s\n' "$label" "$path"; return 2 ;;
        esac
    done
}

# Check the two helper traces separately so one cannot fill a gap in the other.
_s430_resume() {
    local mark before after
    mark=$'\n'"S430 RESUME pid=$shell_pid rc=1"$'\n'
    case "$result" in
        *"$mark"*) ;;
        *) _s430_show 'S430 D missing or mismatched resume record.\n'; return 2 ;;
    esac
    before=${result%%"$mark"*}
    after=${result#*"$mark"}
    case "$before$after" in *"S430 RESUME "*) return 2 ;; esac
    observed=$'\n'"$before"$'\n'
    if ! _s430_usage "$before" || ! _s430_paths; then
        _s430_show 'S430 D first command mismatch.\n'
        return 2
    fi
    _s430_show 'S430 D resumed pid=%s status=1 paths=yes\n' "$shell_pid"
    result=$after
    observed=$'\n'"$result"$'\n'
}

_s430_validate() {
    local label result rc observed path id rest shell_pid
    label=$1
    result=$2
    rc=$3
    observed=$'\n'"$result"$'\n'
    if [ "$label" = C ] || [ "$label" = D ]; then
        if ! _s430_checkshell; then
            _s430_show 'S430 %s child mismatch. Last line %.92s\n' "$label" "${result##*$'\n'}"
            _s430_trace "$result"
            return 2
        fi
    fi
    if [ "$label" = B ] || [ "$label" = C ]; then
        if ! _s430_usage "$result" || [ "$rc" != 1 ]; then
            _s430_show 'S430 %s status=%s. Expected bootstrap usage and status 1.\n' "$label" "$rc"
            _s430_trace "$result"
            return 2
        fi
    elif [ "$label" = D ]; then
        if ! _s430_resume; then
            _s430_trace "$result"
            return 2
        fi
        if ! _s430_help "$result" || [ "$rc" != 0 ]; then
            _s430_show 'S430 %s status=%s. Inspect help output.\n' "$label" "$rc"
            _s430_trace "$result"
            return 2
        fi
    else
        if [ "$rc" != 41 ]; then _s430_trace "$result"; fi
        case "$observed" in
            *$'\n'"$expected"$'\n'*) ;;
            *) _s430_show 'S430 %s status=%s marker=no\n' "$label" "$rc"; return 2 ;;
        esac
        if [ "$rc" != 41 ]; then
            _s430_show 'S430 %s unexpected status=%s\n' "$label" "$rc"; return 2
        fi
    fi
    _s430_paths || return 2
    if [ "$label" = A ] || [ "$label" = A2 ]; then
        case "$observed" in
            *$'\nS193 id '*)
                rest=${observed#*$'\nS193 id '}
                id=${rest%%$'\n'*} ;;
            *) _s430_show 'S430 missing build identifier.\n'; return 2 ;;
        esac
        case "$rest" in *$'\nS193 id '*) _s430_show 'S430 duplicate build identifier.\n'; return 2 ;; esac
        case "$id" in
            ''|*[!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-]*)
                _s430_show 'S430 unexpected build identifier.\n'; return 2 ;;
        esac
        if [ "${#id}" -gt 31 ]; then _s430_show 'S430 long build identifier.\n'; return 2; fi
        _s430_show 'S430 ProductBuildVersion=%s\n' "$id"
        if [ "$id" != "$ref" ]; then
            _s430_show 'S430 build mismatch. G4 XML=%s\n' "$ref"; return 2
        fi
    fi
    if [ "$label" = B ] || [ "$label" = C ]; then
        _s430_show 'S430 %s bootstrap usage status=1 paths=yes\n' "$label"
    elif [ "$label" = D ]; then
        _s430_show 'S430 %s launchctl help status=0 commands=yes paths=yes\n' "$label"
    else
        _s430_show 'S430 %s status=41 marker=yes paths=yes\n' "$label"
    fi
}

# Fixed command lists only. No part of the input comes from console arguments.
_s430_series() {
    local paging=off
    local batch=$1 actions finish want action saved label=C rc pid body ending
    local shell_pid first_pid pair_ppid mark block result observed
    local target=/s214/launchctl icudir=/s189 other=/s181
    case "$batch" in
        227) actions='H U'; finish='s430_return() { return "$1"; }; s430_return "$saved"'; rc=1 ;;
        228) actions='U'; finish='exit 0'; rc=0 ;;
        229) actions='U H U H'; finish='s430_return() { return "$1"; }; s430_return "$saved"'; rc=0 ;;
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
    printf "\nS430 PART %s pid=%s rc=%s\n" "$action" "$$" "$saved"
    case "$action/$saved" in U/1|H/0) ;; *) exit 81 ;; esac
    [ "$0" = -sh ] && shopt -qo posix && shopt -q login_shell || exit 82
done
'"$finish"
    if ! result=$(
        _s430_env || exit 2
        _s430_setup || exit 2
        _s430_child
    ); then return 2; fi
    if ! _s430_checkshell; then
        printf 'S%s child record mismatch. Last line %.92s\n' "$batch" "${result##*$'\n'}"
        _s430_trace "$result"
        return 2
    fi
    for action in $actions; do
        case "$action" in U) want=1 ;; H) want=0 ;; esac
        mark=$'\n'"S430 PART $action pid=$shell_pid rc=$want"$'\n'
        case "$result" in
            *"$mark"*) block=${result%%"$mark"*}; result=${result#*"$mark"} ;;
            *) printf 'S%s missing %s record\n' "$batch" "$action"; return 2 ;;
        esac
        case "$block" in *'S430 PART '*|*'S430 RESUME '*) return 2 ;; esac
        observed=$'\n'"$block"$'\n'
        _s430_paths || return 2
        case "$action" in
            U) _s430_usage "$block" || return 2 ;;
            H) _s430_help "$block" || return 2 ;;
        esac
    done
    [ -z "$result" ] || return 2
    printf 'S%s %s pid=%s exit=%s wait=%s paths=yes\n' "$batch" "$actions" "$shell_pid" "$rc" "$rc"
}


# The parent handles paging. Only S429 also reads console input. Never pipe the diagnostic
# into a pager. Retain the displayed lines until the next run or shutdown.
_s430_pause() {
    local answer
    printf 'S430 PHOTO %s - Return continues, q then Return stops > ' "$pg"
    if ! IFS= read -r answer || [ -n "$answer" ]; then
        printf '\nS430 STOP. Photo pause ended. Shell retained.\n'
        halted=1
        return 2
    fi
    pg=$((pg+1))
    used=1
    printf 'S430 PAGE %s  %s\n' "$pg" "$phase"
}

_s430_room() {
    [ "$halted" = 0 ] || return 2
    if [ $((used+$1)) -gt 46 ]; then _s430_pause || return 2; fi
    used=$((used+$1))
}

_s430_screen() {
    local chunk row
    while [ -n "$1" ]; do
        row=${1%%$'\n'*}
        if [ "$1" = "$row" ]; then set -- ''; else set -- "${1#*$'\n'}"; fi
        row=${row//$'\t'/ }
        row=${row//$'\r'/}
        row=${row//[[:cntrl:]]/?}
        while :; do
            _s430_room 1 || return 2
            chunk=${row:0:76}
            printf '%s\n' "$chunk" || return 2
            [ "${#row}" -gt 76 ] || break
            row=${row:76}
        done
    done
}

_s430_show() {
    local formatted
    if [ "${paging:-}" != on ]; then printf "$@"; return; fi
    [ "$halted" = 0 ] || return 2
    printf -v formatted "$@" || return 2
    S430_PHOTO="$S430_PHOTO$formatted"
    _s430_screen "$formatted"
}

_s430_replay() {
    local pg=1 used=1 halted=0 phase=REPLAY
    if [ -z "${S430_PHOTO:-}" ]; then printf 'S430 no previous output.\n'; return 2; fi
    printf 'S430 REPLAY 1 - saved script output only\n'
    _s430_screen "$S430_PHOTO" || return 2
    _s430_room 1 || return 2
    printf 'S430 replay finished. No probes run.\n'
}

# The collector owns the child PIDs. It runs one optional second child.
_s430_collect() {
    local label=R1 pid rc body ending
    _s430_env || return 2
    _s430_setup || return 2
    case "$1" in
        237) ending='/s214/launchctl help </dev/null' ;;
        238|239) ending='/s214/launchctl bootstrap -s </dev/null' ;;
        *) return 2 ;;
    esac
    _s430_child || return 2
    case "$rc" in
        0) return 0 ;;
        1) ;;
        *) return 2 ;;
    esac
    printf 'S430 RETRY\n'
    label=R2
    if [ "$1" != 239 ]; then ending='/s214/launchctl help </dev/null'; fi
    _s430_child || return 2
    # Hard cap of two launches even if the last exit was nonzero.
}

_s430_one() {
    local label=$1 result=$2 rc=$3 observed shell_pid
    _s430_checkshell || return 2
    _s430_paths || return 2
    if [ "$rc" = 1 ]; then _s430_usage "$result"; else _s430_help "$result"; fi
}

_s430_retry() {
    local paging=off batch=$1 captured delim first_pid pair_ppid last
    local target=/s214/launchctl icudir=/s189 other=/s181
    delim=$'\nS430 RETRY\n'
    if ! captured=$(_s430_collect "$batch"); then
        printf 'S%s unexpected child failure\n' "$batch"
        _s430_trace "$captured"
        return 2
    fi
    if [ "$batch" = 237 ]; then
        case "$captured" in *"$delim"*) return 2 ;; esac
        _s430_one R1 "$captured" 0 || return 2
        printf 'S237 help=0 children=1 retry skipped OK\n'
    else
        case "$captured" in *"$delim"*) ;; *) return 2 ;; esac
        last=${captured#*"$delim"}
        case $'\n'"$last" in *"$delim"*) return 2 ;; esac
        _s430_one R1 "${captured%%"$delim"*}" 1 || return 2
        if [ "$batch" = 238 ]; then
            _s430_one R2 "$last" 0 || return 2
            printf 'S238 usage=1 help=0 children=2 recovered OK\n'
        else
            _s430_one R2 "$last" 1 || return 2
            printf 'S239 usage=1 usage=1 children=2 retry limit OK\n'
        fi
    fi
}


# Keep both children under the same collector. Only a known first
# status allows one more child. Check both complete transcripts below.
_s430_bridge_collect() {
    local label=R1 pid rc body ending
    _s430_env || return 2
    _s430_setup || return 2
    case "$1" in
        247) ending='printf "S247 code 17\n"; exit 17' ;;
        248) ending='printf "S248 code 255\n"; exit 255' ;;
        249) ending='/s193/file </dev/null' ;;
        *) return 2 ;;
    esac
    _s430_child || return 2
    [ "$rc" = "$2" ] || return 2
    printf 'S430 BRIDGE\n'
    label=R2
    ending='/s214/launchctl help </dev/null'
    _s430_child || return 2
    [ "$rc" = 0 ]
}

_s430_bridge() {
    local paging=off batch=$1 captured delim first_pid pair_ppid last
    local label=R1 result rc observed shell_pid expected
    local target=/s193/file icudir=/s189 other=/s181
    case "$batch" in
        247) rc=17 ;;
        248) rc=255 ;;
        249) rc=41 ;;
        *) return 2 ;;
    esac
    delim=$'\nS430 BRIDGE\n'
    if ! captured=$(_s430_bridge_collect "$batch" "$rc"); then
        printf 'S%s unexpected child result. %.92s\n' "$batch" "${captured##*$'\n'}"
        _s430_trace "$captured"
        return 2
    fi
    case "$captured" in *"$delim"*) ;; *) return 2 ;; esac
    last=${captured#*"$delim"}
    case $'\n'"$last" in *"$delim"*) return 2 ;; esac
    result=${captured%%"$delim"*}
    _s430_checkshell || return 2
    if [ "$batch" = 249 ]; then
        expected='S193 bytes and build OK'
        _s430_validate A "$result" "$rc" || return 2
    elif [ "$result" != "S$batch code $rc"$'\n' ]; then
        printf 'S%s unexpected builtin marker\n' "$batch"
        return 2
    fi
    target=/s214/launchctl
    _s430_one R2 "$last" 0 || return 2
    printf 'S%s exit=%s wait=%s next help=0 two children OK\n' "$batch" "$rc" "$rc"
}


_s430_shellpaths() {
    local path
    for path in /bin/bash /SaharaCompat07/patched/libiconv.2.dylib /SaharaCompat07/patched/libSystem.B.dylib /SaharaCompat07/patched/libgcc_s.1.dylib /SaharaCompat07/patched/libmathCommon.A.dylib /SaharaCompat07/patched/libncurses.5.4.dylib; do
        case "$shelltrace" in
            *$'\n'"dyld: loaded: $path"$'\n'*) ;;
            *) _s430_show 'S430 %s missing shell trace for %s\n' "$label" "$path"; return 2 ;;
        esac
    done
}

# One child, two images. Fixed script text is the only -c input.
# The first shell's exit trap must disappear during exec.
_s430_swap_collect() {
    local label=R1 pid rc body ending payload
    _s430_env || return 2
    _s430_setup || return 2
    case "$1" in
        297) ending='/s193/file </dev/null' ;;
        298) ending='/s214/launchctl bootstrap -s </dev/null' ;;
        299) ending='/s214/launchctl bootstrap -s </dev/null
status=$?
[ "$status" = 1 ] && [ "$S430_PARENT" = "$$" ] || exit 89
printf "\nS430 RESUME pid=%s rc=%s\n" "$$" "$status"
/s214/launchctl help </dev/null' ;;
        287) ending='[ "$#" = 0 ] && [ "$0" = -sh ] && echo argv' ;;
        288) ending='[ "$S430_LINE" = "S288 fixed input" ] && echo line' ;;
        289) ending='[ "$S430_LINE" = "S289 fixed input" ] && echo restored' ;;
        277) ending='[ "$S430_TAG" = "$$" ] && echo env' ;;
        278) ending='[ . -ef /s193 ] && echo cwd' ;;
        279) ending='case "$(umask)" in 0077|077) echo mask ;; *) exit 79 ;; esac' ;;
        267) ending='/s193/file </dev/null' ;;
        268) ending='/s214/launchctl bootstrap -s </dev/null' ;;
        269) ending='/s214/launchctl help </dev/null' ;;
        257) payload='printf "S257 replaced\n"; exit 17' ;;
        258) payload='/s214/launchctl bootstrap -s </dev/null' ;;
        259) payload='/s214/launchctl help </dev/null' ;;
        *) return 2 ;;
    esac
    # S288, S289 and the relay probes consume a fixed first line before replacement.
    local feed=
    case "$1" in 267|268|269|277|278|279|287|288|289|297|298|299)
        local prep=
        case "$1" in
            288) prep='IFS= read -r S430_LINE && export S430_LINE || exit 81' ;;
            289|297|298|299) prep='IFS= read -r S430_LINE && export S430_LINE || exit 81
exec 7<&0 </dev/null || exit 82
if IFS= read -r ignored; then exit 83; fi
exec 0<&7 7<&- || exit 84' ;;
            277) prep='export S430_TAG=$$ || exit 79' ;;
            278) prep='cd /s193 || exit 79' ;;
            279) prep='umask 077 || exit 79' ;;
        esac
        case "$1" in
            297|298|299) prep="$prep"'
export S430_PARENT=$$ || exit 85
cd /s193 && umask 077 || exit 86'
                ending='[ "$#" = 0 ] && [ "$S430_PARENT" = "$$" ] && [ . -ef /s193 ] || exit 87
case "$(umask)" in 0077|077) ;; *) exit 88 ;; esac
[ "$S430_LINE" = "S'"$1"' fixed input" ] || exit 90
'"$ending" ;;
        esac
        feed="${body/S430 input/S430 before}$prep
"'exec -a -sh /bin/bash --noprofile --norc'
        case "$1" in 288|289|297|298|299) body="S$1 fixed input"$'\n'"$body" ;; esac
        _s430_child || return 2
        if [ "${2:-}" = shared ]; then shared_rc=$rc; fi
        return 0 ;;
    esac
    case "$body$payload" in *"'"*) return 2 ;; esac
    ending="exec -a -sh /bin/bash --noprofile --norc -c '$body$payload' -sh </dev/null"
    body=${body/S430 input/S430 before}
    _s430_child
}

_s430_swap() {
    local paging=off label=R1 rc result observed shell_pid first_pid pair_ppid
    local target=/s214/launchctl icudir=/s189 other=/s181 mark line shelltrace
    case "$1" in
        257) rc=17 ;;
        267|297) rc=41 ;;
        258|268|298) rc=1 ;;
        259|269|277|278|279|287|288|289|299) rc=0 ;;
        *) return 2 ;;
    esac
    if [ "${2:-}" = record ]; then
        result=$3
    else
        result=$(_s430_swap_collect "$1") || return 2
    fi
    local observed_wait=${result##* rc=}
    mark=$'\nS430 before '
    case "$result" in *"$mark"*) ;; *) printf 'Missing first PID\n'; return 2 ;; esac
    shelltrace=$'\n'${result%%"$mark"*}$'\n'
    result=${result#*"$mark"}
    line=${result%%$'\n'*}
    result=${result#*$'\n'}
    case "$shelltrace$result" in *"$mark"*) return 2 ;; esac
    case "$shelltrace" in *$'\nS430 '*) return 2 ;; esac
    _s430_shellpaths || return 2
    if ! _s430_checkshell; then
        printf 'S%s second shell mismatch. %.78s\n' "$1" "${result##*$'\n'}"
        _s430_trace "$result"
        return 2
    fi
    if [ "$line" != "pid=$shell_pid ppid=$pair_ppid" ]; then
        printf 'S%s PID or parent changed\n' "$1"
        return 2
    fi
    case "$1" in
        257) [ "$result" = $'S257 replaced\n' ] || return 2 ;;
        277) [ "$result" = $'env\n' ] || return 2 ;;
        278) [ "$result" = $'cwd\n' ] || return 2 ;;
        279) [ "$result" = $'mask\n' ] || return 2 ;;
        287) [ "$result" = $'argv\n' ] || return 2 ;;
        288) [ "$result" = $'line\n' ] || return 2 ;;
        289) [ "$result" = $'restored\n' ] || return 2 ;;
        267|297) local expected='S193 bytes and build OK'
             target=/s193/file
             _s430_validate A "$result" "$rc" || return 2 ;;
        258|268|298) _s430_paths && _s430_usage "$result" || return 2 ;;
        299) _s430_resume && _s430_paths && _s430_help "$result" || return 2 ;;
        259|269) _s430_paths && _s430_help "$result" || return 2 ;;
    esac
    if [ "${2:-}" = gate ] || [ "${2:-}" = record ]; then
        gate_ppid=$pair_ppid
        [ "$observed_wait" = "$rc" ] || return 2
        gate_rc=$observed_wait
        gate_pid=$shell_pid
        return 0
    fi
    printf 'S%s exec same pid=%s ppid=%s wait=%s both shells OK\n' "$1" "$shell_pid" "$pair_ppid" "$rc"
}

# Use only a validated wait record. Each attempt gets a fresh collector.
# A read-only control stands in for the branch after a zero exit.
_s430_gate() {
    local paging=off gate_rc gate_pid gate_ppid seen= count=0 code seq= cont=skip want result
    local target=/s193/file icudir=/s189 other=/s181 expected='S193 bytes and build OK'
    case "$1" in
        307) code=269; want='0/1/41' ;;
        308) code=268; want='1,0/2/41' ;;
        309) code=268; want='1,1/2/skip' ;;
        *) return 2 ;;
    esac
    while [ "$count" -lt 2 ]; do
        gate_rc= gate_pid=
        _s430_swap "$code" gate || return 2
        [ -n "$gate_pid" ] && [ "$gate_pid" != "$seen" ] || return 2
        seen=$gate_pid
        count=$((count+1))
        seq=${seq:+$seq,}$gate_rc
        case "$gate_rc" in
            0)
                if result=$(_s430_env || exit 2; "$target" </dev/null 2>&1); then
                    cont=0
                else
                    cont=$?
                fi
                _s430_validate A "$result" "$cont" || return 2
                break ;;
            1) if [ "$1" = 308 ]; then code=269; fi ;;
            *) return 2 ;;
        esac
    done
    [ "$seq/$count/$cont" = "$want" ] || return 2
    printf 'S%s waits=%s shells=%s control=%s gate OK\n' "$1" "$seq" "$count" "$cont"
}

# A single subshell owns and waits for both shell replacements.
# The first verified stimulus is always nonzero. Never start a third child.
_s430_collect_two() {
    local shared_rc=
    _s430_swap_collect "$1" shared || return 2
    case "$1/$shared_rc" in 298/1|297/41) ;; *) return 2 ;; esac
    printf 'S430 SECOND\n'
    shared_rc=
    _s430_swap_collect "$2" shared || return 2
    case "$2/$shared_rc" in
        299/0) printf 'S430 DECISION resume\n' ;;
        297/41) printf 'S430 DECISION limit\n' ;;
        *) return 2 ;;
    esac
}

_s430_parent() {
    local paging=off one two expected report a b parent first code
    local gate_pid gate_ppid gate_rc sep=$'\nS430 SECOND\n' final=$'\nS430 DECISION '
    case "$1" in
        317) one=298; two=299; expected='1,0/resume' ;;
        318) one=297; two=299; expected='41,0/resume' ;;
        319) one=298; two=297; expected='1,41/limit' ;;
        *) return 2 ;;
    esac
    if ! report=$(_s430_collect_two "$one" "$two"); then
        printf 'S%s collector stopped. %.72s\n' "$1" "${report##*$'\n'}"
        return 2
    fi
    case "$report" in *"$sep"*"$final"*) ;; *) return 2 ;; esac
    a=${report%%"$sep"*}
    b=${report#*"$sep"}
    case "$a$b" in *"$sep"*) return 2 ;; esac
    case "$a" in *"$final"*) return 2 ;; esac
    code=${b##*"$final"}
    b=${b%"$final"*}
    case "$b" in *"$final"*) return 2 ;; esac
    _s430_swap "$one" record "$a" || return 2
    parent=$gate_ppid
    first=$gate_pid
    local status=$gate_rc
    gate_pid= gate_ppid= gate_rc=
    _s430_swap "$two" record "$b" || return 2
    [ "$parent" = "$gate_ppid" ] && [ "$first" != "$gate_pid" ] || return 2
    [ "$status,$gate_rc/$code" = "$expected" ] || return 2
    printf 'S%s ppid=%s kids=%s,%s waits=%s,%s %s OK\n' \
        "$1" "$parent" "$first" "$gate_pid" "$status" "$gate_rc" "$code"
}

# Display the G4's fixed-format static findings as data only.
_s430_map() {
    local file=/s390/map.txt row tail detail v chain paths
    [ -f "$file" ] && [ -r "$file" ] && [ ! -L "$file" ] || return 2
    {
        IFS= read -r row || return 2
        IFS= read -r detail || return 2
        IFS= read -r chain || return 2
        IFS= read -r paths || return 2
        case "$paths" in [YN][YN][YN]|XXX) ;; *) return 2 ;; esac
        case "$chain" in Y|X) ;; *) return 2 ;; esac
        if IFS= read -r tail || [ -n "$tail" ]; then return 2; fi
    } < "$file"
    case "$row" in *[!0-9a-fYNX\ ]*) return 2 ;; esac
    local IFS=' '
    set -- $row
    [ "$#" = 5 ] && [ "$row" = "$1 $2 $3 $4 $5" ] || return 2
    case "$1" in *[!0-9a-f]*|?????????*) return 2 ;; esac
    case "$2" in *[!0-9]*|?????*) return 2 ;; esac
    case "$3$4$5" in [YNX][YNX][YNX]) ;; *) return 2 ;; esac
    _s430_show 'S430 G4 model exec=%s sites=%s scalar=%s zero=%s pair=%s\n' "$@" || return 2
    case "$detail" in *[!A-Za-z\ ]*) return 2 ;; esac
    set -- $detail
    [ "$#" = 5 ] && [ "$detail" = "$1 $2 $3 $4 $5" ] || return 2
    case "$1" in execl|execle|execlp|execv|execve|execvp|execvP|X) ;; *) return 2 ;; esac
    for v in "$2" "$3" "$4"; do
        case "$v" in sh|bash|login|nil|other|X) ;; *) return 2 ;; esac
    done
    case "$5" in Y|N|X) ;; *) return 2 ;; esac
    _s430_show 'S430 G4 return paths need 3eb8=%s 3ed4=%s scalar=%s\n' \
        "${paths:0:1}" "${paths:1:1}" "${paths:2:1}" || return 2
    _s430_show 'S430 G4 api=%s r3=%s r4=%s r5=%s ret=%s chain=%s\n' "$@" "$chain"
}


# Hex buffers only. Do not use the reported words as instructions.
_s430_clear() {
    local base pos
    base=$(( ($1 & ~15) * 2 ))
    for pos in "$base" "$((base+8))" "$((base+16))" "$((base+24))"; do
        buf=${buf:0:pos}00000000${buf:$((pos+8))}
    done
}
_s430_scalar() {
    local file=/s390/pair.txt flags head gap left right both tail v buf n
    local seed=0102030405060708090A0B0C0D0E0F101112131415161718191A1B1C1D1E1F202122232425262728292A2B2C2D2E2F303132333435363738393A3B3C3D3E3F40
    [ -f "$file" ] && [ -r "$file" ] && [ ! -L "$file" ] || return 2
    {
        for v in flags head gap left right both; do
            IFS= read -r "$v" || return 2
        done
        if IFS= read -r tail || [ -n "$tail" ]; then return 2; fi
    } < "$file"
    case "$flags" in [YX][YX]) ;; *) return 2 ;; esac
    case "$head$gap" in *[!0123456789abcdef]*) return 2 ;; esac
    [ "${#head}" = 64 ] && [ "${#gap}" = 48 ] || return 2
    for v in "$left" "$right" "$both"; do
        [ "${#v}" = 128 ] || return 2
        case "$v" in *[!0123456789ABCDEF]*) return 2 ;; esac
    done
    _s430_routes || return 2
    if [ "$suite" = recent ]; then
        [ "$flags" = YY ] && [ "$head" = 7c0802a6bde1ffbc900100089421f7207c0042a690010898640080007c0043a6 ] && [ "$gap" = 380000003ec000013b8100407c7b1b78900100507c9f2378 ]
        return $?
    fi
    for ((n=16;n<32;n++)); do
        buf=$seed
        _s430_clear "$n"
        [ "$buf" = "$left" ] || return 2
    done
    _s430_show 'S327 model offsets 16-31 guards OK\n' || return 2
    for ((n=32;n<48;n++)); do
        buf=$seed
        _s430_clear "$n"
        [ "$buf" = "$right" ] || return 2
    done
    _s430_show 'S328 model offsets 32-47 guards OK\n' || return 2
    for n in 31 32; do
        buf=$seed
        _s430_clear "$n"
        _s430_clear "$((63-n))"
        [ "$buf" = "$both" ] || return 2
    done
    _s430_show 'S329 model boundary 31/32 both orders guards OK\n' || return 2
    _s430_frame
}

# Inputs have already passed the hex format and length checks.
# Simulate the stack region from SP+48 through SP+111 as 64 bytes.
_s430_frame() {
    local frame vector word save mask high low original saved changed pos
    local buf n aligned actual plain
    [ "$flags" = YY ] && [ "$head" = 7c0802a6bde1ffbc900100089421f7207c0042a690010898640080007c0043a6 ] && [ "$gap" = 380000003ec000013b8100407c7b1b78900100507c9f2378 ] || return 2
    frame=$((65536-16#${head:28:4}))
    save=$((16#${head:44:4}))
    mask=$((16#${head:52:4}))
    vector=$((16#${gap:20:4}))
    word=$((16#${gap:36:4}))
    [ "$frame/$save/$mask/$vector/$word" = 2272/2200/32768/64/80 ] || return 2
    [ "$((frame%16))" = 0 ] && [ "$((save+4))" -le "$((frame-68))" ] || return 2
    for original in 00000000 12345678 80000001 ffffffff; do
        high=$((16#${original:0:4}))
        low=$((16#${original:4:4}))
        printf -v saved '%04x%04x' "$high" "$low" || return 2
        printf -v changed '%04x%04x' "$((high|mask))" "$low" || return 2
        [ "$saved" = "$original" ] || return 2
        case "$original/$changed" in
            00000000/80000000|12345678/92345678|80000001/80000001|ffffffff/ffffffff) ;;
            *) return 2 ;;
        esac
    done
    _s430_show 'S337 model frame=2272 VRSAVE slot=2200 mask OK\n' || return 2
    # Match the original store order, including the separate word at +80.
    for ((n=0;n<16;n++)); do
        pos=$((2*(word-48)))
        buf=${seed:0:pos}00000000${seed:$((pos+8))}
        plain=$buf
        aligned=$(( ((vector+n)&~15)-n-48 ))
        [ "$aligned" -ge 0 ] && [ "$aligned" -le 48 ] || return 2
        pos=$((2*aligned))
        actual=${buf:0:pos}00000000000000000000000000000000${buf:$((pos+32))}
        buf=$plain
        _s430_clear "$((vector-48))"
        if [ "$n" = 0 ]; then
            [ "$actual" = "$buf" ] && [ "$actual" = "${left:0:64}00000000${left:72}" ] || return 2
            _s430_show 'S338 model aligned SP+64..83 zero, guards OK\n' || return 2
        else
            [ "$actual" != "$buf" ] || return 2
            [ "${actual:64}" = "${plain:64}" ] || return 2
            buf=$plain
            for pos in 0 4 8 12; do
                pos=$((2*(aligned+pos)))
                buf=${buf:0:pos}00000000${buf:$((pos+8))}
            done
            [ "$actual" = "$buf" ] || return 2
        fi
    done
    _s430_show 'S339 model 15 misalignments detected, rounded stores OK\n'
}

_s430_native() {
    local rc report low gate why
    phase=347
    _s430_room 1 || return 2
    if report=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                /s351/stack </dev/null 2>&1); then rc=0; else rc=$?; fi
    if [ "$rc" -ge 16 ] && [ "$rc" -le 111 ]; then
        low=$((rc%16))
        gate=stop
        if [ "$low" = 0 ]; then gate=pass; fi
        _s430_show 'S430 prior child SP mod 16=%s. S350 alignment gate would %s.\n' "$low" "$gate" || return 2
        case "$((rc/16))" in
            1) why='entry SP not word aligned' ;;
            2) why='original frame SP+80 or guards' ;;
            3) why='aligned frame SP+64..83 or guards' ;;
            4) why='rounded stores or guards' ;;
            5) why='unexpected output or offset' ;;
            6) why='second frame alignment' ;;
        esac
        if [ "$rc" -ge 80 ] && [ "$rc" -le 95 ] && [ "$((low%4))" = 0 ] &&
           [ "$report" = 'S347 PPC original SP+80 and guards OK
S348 PPC aligned SP+64..83 zero and guards OK
S349 PPC rounded stores 16/16 OK' ]; then
            _s430_show '%s\n' "$report"
            return $?
        fi
    else
        why='unexpected child exit'
    fi
    _s430_show 'S430 STOP. Stack child status=%s. Check %s.\n%.200s\n' "$rc" "$why" "$report"
    return 2
}

_s430_pair_test() {
    local rc report low why
    phase=357
    _s430_room 1 || return 2
    if report=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                /s360/stack </dev/null 2>&1); then rc=0; else rc=$?; fi
    why='unexpected child exit'
    if [ "$rc" -ge 16 ] && [ "$rc" -le 95 ]; then
        low=$((rc%16))
        case "$((rc/16))" in
            1) why='non-word entry SP' ;;
            2) why='S357 fixed' ;;
            3) why='S358 rounded' ;;
            4) why='S359 reverse or back chain' ;;
            5) why='markers or offset' ;;
        esac
        if [ "$rc" -ge 80 ] && [ "$((low%4))" = 0 ] &&
           [ "$report" = 'S357 fixed OK
S358 rounded OK
S359 reverse OK' ]; then
            _s430_show 'S357 raw SP mod 16=%s. Fixed +64..79 and +80..83 OK\n' "$low" || return 2
            _s430_show 'S358 rounded +%s..%s and +80..83 OK. Gap=%s bytes\n' "$((64-low))" "$((79-low))" "$low" || return 2
            _s430_show 'S359 reverse order, guards and stack restore OK\n'
            return $?
        fi
    fi
    _s430_show 'S430 STOP. Pair status=%s (%s). Photograph screen.\n%.160s\n' "$rc" "$why" "$report"
    return 2
}

_s430_lane() {
    local rc report low why
    phase=367
    _s430_room 1 || return 2
    if report=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                /s370/stack </dev/null 2>&1); then rc=0; else rc=$?; fi
    case "$rc" in
        80|84|88|92)
            low=$((rc%16))
            if [ "$report" = 'S367 gap OK
S368 rounded OK
S369 state OK' ]; then
                _s430_show 'S367 integer sequence and tail OK. SP mod 16=%s\n' "$low" || return 2
                _s430_show 'S368 scalar +%s..%s and +80..83 OK. Gap=%s bytes\n' "$((64-low))" "$((79-low))" "$low" || return 2
                _s430_show 'S369 r28, inputs, copies, CR and stack restore OK\n'
                return $?
            fi ;;
    esac
    case "$((rc/16))" in
        1) why='entry alignment' ;;
        2) why='integer sequence' ;;
        3) why='store or guard' ;;
        4) why='state or back chain' ;;
        *) why='exit or markers' ;;
    esac
    _s430_show 'S430 STOP. Lane status=%s (%s). Photograph screen.\n%.160s\n' "$rc" "$why" "$report"
    return 2
}

_s430_routes() {
    local file=/s390/route.txt line tail v
    [ -f "$file" ] && [ -r "$file" ] && [ ! -L "$file" ] || return 2
    {
        IFS= read -r line || return 2
        if IFS= read -r tail || [ -n "$tail" ]; then return 2; fi
    } < "$file"
    case "$line" in *[!0-9\ ]*) return 2 ;; esac
    local IFS=' '
    set -- $line
    [ "$#" = 5 ] && [ "$line" = "$1 $2 $3 $4 $5" ] || return 2
    for v in "$@"; do case "$v" in ''|0?*|?????*) return 2 ;; esac; done
    [ "$line" = "1 1 0 0 0" ] || return 2
    _s430_show 'S430 G4 blr=%s mtVR=%s bypass=%s extraV=%s indirect=%s\n' "$@"
}

_s430_call() {
    local rc report
    phase=377
    _s430_room 1 || return 2
    if report=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                /s380/stack </dev/null 2>&1); then rc=0; else rc=$?; fi
    case "$rc" in
        80|84|88|92)
            if [ "$report" = 'S377 frame OK
S378 stores OK
S379 return OK' ]; then
                _s430_show 'S377 call frame=2272 SP mod 16=%s shadow slot=2200 OK\n' "$((rc%16))" || return 2
                _s430_show 'S378 rounded stores, tail, guards and r28 OK\n' || return 2
                _s430_show 'S379 blr, LR, r15..31, shadow and SP restored OK\n'
                return $?
            fi ;;
    esac
    _s430_show 'S430 STOP. Call child status=%s. Photograph screen.\n%.160s\n' "$rc" "$report"
    return 2
}

_s430_recovery() {
    local dir=/sbin copy=/s390/supervisor.bin file result
    phase=387
    [ -d "$dir" ] && [ ! -L "$dir" ] || return 2
    for file in "$dir/launchd" "$dir/launchd.original" "$copy"; do
        [ -f "$file" ] && [ ! -L "$file" ] && [ -s "$file" ] && [ -r "$file" ] || return 2
    done
    [ -x "$dir/launchd" ] && [ -x "$dir/launchd.original" ] && [ ! -x "$copy" ] || return 2
    if [ "$dir/launchd" -ef "$dir/launchd.original" ] ||
       [ "$copy" -ef "$dir/launchd" ] || [ "$copy" -ef "$dir/launchd.original" ]; then return 2; fi
    _s430_show 'S387 supervisor, original and separate recovery file OK\n' || return 2
    phase=388
    for file in "$dir/Sahara-400-saved-supervisor" "$dir/Sahara-400-staging" \
                "$dir/launchd.s400" "$dir/lctl.400" /s400; do
        [ ! -e "$file" ] && [ ! -L "$file" ] || return 2
    done
    _s430_show 'S388 five trial paths clear OK\n' || return 2
    phase=389
    _s430_room 3 || return 2
    if result=$(_s430_parent 317); then
        result=${result##*$'\n'}
        case "$result" in 'S317 ppid='*' waits=1,0 resume OK') ;; *) return 2 ;; esac
        _s430_show 'S389 %s\n' "${result#S317 }"
    else
        _s430_show '%s\n' "$result"
        return 2
    fi
}

_s430_console() {
    local result rc kid file after want label seen=' ' parent_mask
    phase=407
    [ -d /s430 ] && [ ! -L /s430 ] || return 2
    for file in /s430/login.sh /s430/input; do
        [ -f "$file" ] && [ ! -L "$file" ] && [ -s "$file" ] && [ -r "$file" ] || return 2
    done
    [ -z "${S430_LOCAL+x}" ] || return 2
    parent_mask=$(umask) || return 2
    for phase in 407 408 409 417 418 419; do
        case "$phase" in
            407) want=41; label='file control' ;;
            408) want=0; label='zero control' ;;
            409) _s430_resumed || return 2
                 _s430_show 'S409 parent resumed, read-only mounts unchanged OK\n' || return 2
                 continue ;;
            417) want=41; label='restart after zero' ;;
            418) want=0; label='file EOF' ;;
            419) want=0; label='restart after EOF' ;;
        esac
        if result=$(
            unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
            unset BASH_ENV PROMPT_COMMAND INPUTRC CDPATH IGNOREEOF
            export ENV=/s430/login.sh HOME=/dev HISTFILE=/dev/null S430_PARENT=$$ ||
                exit 80
            export S430_STEP=$phase S430_MASK="$parent_mask" || exit 80
            export PS1='S430 ERROR - press Control-D once> '
            exec -a -sh /bin/bash --noprofile --norc --noediting -i +m </s430/input 2>/dev/null
        ); then rc=0; else rc=$?; fi
        kid=${result#S430 OK }
        kid=${kid%% *}
        case "$kid" in ''|0*|*[!0-9]*) kid= ;; esac
        case "$seen" in *" $kid "*) kid= ;; esac
        if [ "$rc" != "$want" ] || [ -z "$kid" ] ||
           [ "$kid" = "$$" ] || [ "$kid" = 1 ] ||
           [ "$result" != "S430 OK $kid $$ $phase
S430 DONE $kid $phase $want" ]; then
            _s430_show 'S%s status=%s expected=%s. Check child and exit records.\n' "$phase" "$rc" "$want"
            return 2
        fi
        seen="$seen$kid "
        if [ "$phase" = 419 ]; then _s430_resumed || return 2; fi
        _s430_show 'S%s %s pid=%s parent=%s wait=%s OK\n' "$phase" "$label" "$kid" "$$" "$rc" || return 2
    done
    phase=427
    [ -f /s430/relay ] && [ ! -L /s430/relay ] && [ -x /s430/relay ] || return 2
    if result=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                exec -a sh /s430/relay </dev/null 2>/dev/null); then rc=0; else rc=$?; fi
    if [ "$rc" != 64 ] || [ "$result" != 'S430 REJECT' ]; then
        _s430_show 'S427 wrong-name control status=%s expected 64 and REJECT.\n' "$rc"
        return 2
    fi
    _s430_show 'S427 native helper rejected sh without the dash OK\n' || return 2
    local hex tail
    for phase in 428 429; do
        label=file
        if [ "$phase" = 429 ]; then
            label=keyboard
            _s430_room 6 || return 2
            _s430_show 'S429 At S430> type ok then Return once.\n' || return 2
        fi
        if result=$(
            unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
            export S430_LOCAL=must_disappear
            if [ "$phase" = 428 ]; then
                exec -a -sh /s430/relay </s430/input 2>/dev/null
            else
                exec -a -sh /s430/relay
            fi
        ); then rc=0; else rc=$?; fi
        tail=${result#*$'\n'}
        kid=${tail#S430 OK }
        kid=${kid%% *}
        case "$kid" in ''|0*|*[!0-9]*|1|2) kid= ;; esac
        case "$seen" in *" $kid "*) kid= ;; esac
        if [ "$rc" != 0 ] || [ -z "$kid" ] || [ "${#kid}" -gt 9 ] ||
           ! printf -v hex '%08x' "$kid" ||
           [ "$result" != "S430 PPC $hex
S430 OK $kid $$ relay
S430 DONE $kid relay 0" ]; then
            _s430_show 'S%s relay status=%s. Check PID, shell and exit records.\n' "$phase" "$rc"
            return 2
        fi
        seen="$seen$kid "
        _s430_show 'S%s %s PPC to -sh same pid=%s parent=%s wait=0 OK\n' "$phase" "$label" "$kid" "$$" || return 2
    done
    _s430_resumed || return 2
    _s430_show 'S430 parent and read-only mounts verified after relay.\n'
}

_s430_resumed() {
    if [ "$$" != 2 ] || [ "$PPID" != 1 ]; then return 2; fi
    [ -z "${S430_LOCAL+x}" ] && [ "$(umask)" = "$parent_mask" ] || return 2
    _s430_room 1 || return 2
    after=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
            DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1) || return 2
    _s430_mounts "$after" && [ "$after" = "$mounts" ] || return 2
}

s430() {
    local mounts f ref stop_at feed=
    local IFS=$' \t\n'
    local pg=1 used=1 halted=0 paging=on phase=START reserve
    if [ "$#" = 1 ] && [ "$1" = r ]; then _s430_replay; return $?; fi
    local s430_libs='IOKit CoreFoundation libedit.2.dylib Security libz.1.dylib libicucore.A.dylib libobjc.A.dylib libstdc++.6.dylib'
    local suite=recent
    if [ "$#" = 1 ] && [ "$1" = full ]; then
        suite=full
    elif [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s430 c, s430 full or s430 r.\n'; return 2
    fi
    if [ -n "${DYLD_INSERT_LIBRARIES:-}" ] || [ -n "${DYLD_FRAMEWORK_PATH:-}" ]; then
        printf 'S430 STOP. Unexpected loader overrides.\n'; return 2
    fi
    if [ -n "${DYLD_FALLBACK_LIBRARY_PATH:-}${DYLD_FALLBACK_FRAMEWORK_PATH:-}${DYLD_ROOT_PATH:-}${DYLD_IMAGE_SUFFIX:-}" ]; then
        printf 'S430 STOP. Unexpected search paths.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S430 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S430 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /bin/bash /SaharaMount24/mount /s193/file /s214/launchctl /s351/stack /s360/stack /s370/stack /s380/stack; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S430 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S430 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if [ ! -f /s189/libicucore.A.dylib ] || [ -L /s189/libicucore.A.dylib ] || [ ! -r /s189/libicucore.A.dylib ]; then
        printf 'S430 STOP. Missing or linked test ICU.\n'; return 2
    fi
    if [ -L /bin ] || [ -L /s351 ] || [ -L /s360 ] || [ -L /s370 ] || [ -L /s380 ] || [ -L /s390 ] || [ -L /s208 ] || [ -L /s214 ] || [ -L /s189 ] || [ -L /s181 ] || [ -L /s79 ] || [ -L /SaharaCompat07/patched ] || [ -L /SaharaCompat07 ] || [ -L /SaharaMount24 ] || [ -L /s193 ]; then
        printf 'S430 STOP. Linked folder.\n'; return 2
    fi
    for f in $s430_libs; do
        if [ ! -f "/s181/$f" ] || [ -L "/s181/$f" ] || [ ! -r "/s181/$f" ]; then
            printf 'S430 STOP. Missing or linked copy %s.\n' "$f"; return 2
        fi
    done
    if [ ! -f /s208/build.txt ] || [ -L /s208/build.txt ] || ! IFS= read -r ref < /s208/build.txt; then
        printf 'S430 STOP. Missing or linked build reference.\n'; return 2
    fi
    case "$ref" in
        ''|*[!0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._-]*)
            printf 'S430 STOP. Invalid build reference.\n'; return 2 ;;
    esac
    if [ "${#ref}" -gt 31 ]; then printf 'S430 STOP. Long build reference.\n'; return 2; fi
    S430_PHOTO=
    export -n S430_PHOTO || return 2
    _s430_show 'S430 PAGE 1. Photograph at PHOTO. Return continues.\n' || return 2
    _s430_room 1 || return 2
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        _s430_show 'S430 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    _s430_show '%s\n' "$mounts"
    [ "$halted" = 0 ] || return 2
    if ! _s430_mounts "$mounts"; then
        _s430_show 'S430 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    _s430_show 'S430 read-only root verified. Shell 2 under PID 1.\n'
    for f in /System /System/Library /System/Library/CoreServices; do
        if [ -L "$f" ] || [ ! -d "$f" ]; then
            _s430_show 'S430 STOP. Missing or linked system folder.\n'; return 2
        fi
    done
    f=/System/Library/CoreServices/SystemVersion.plist
    if [ -L "$f" ] || [ ! -f "$f" ] || [ ! -r "$f" ] || [ ! -s "$f" ]; then
        _s430_show 'S430 STOP. Missing, linked, empty or unreadable system plist.\n'; return 2
    fi
    if [ "$ref" != 9L31b ]; then _s430_show 'S430 STOP. Wrong build.\n'; return 2; fi
    # C collects and checks both wait records.
    local report
    _s430_map || { _s430_show 'S430 STOP. Check G4 map.\n'; return 2; }
    for f in A B C 257 258 259 277 278 279 227 228 229 237 238 239 247 248 249 267 268 269 287 288 289 297 298 299 307 308 309 317 318 319 A2; do
        if [ "$suite" = recent ]; then
            case "$f" in A|A2) ;; *) continue ;; esac
        fi
        phase=$f
        [ "$halted" = 0 ] || return 2
        # Reserve for direct kernel messages, which bypass the shell.
        case "$f" in
            B|319|307|258|259|268|269|298|228|237|247|248|249) reserve=1 ;;
            C|317) reserve=3 ;;
            227|238|239|299|308|309|318) reserve=2 ;;
            229) reserve=4 ;;
            *) reserve=0 ;;
        esac
        # Keep a group intact when practical. Leave space for fault lines.
        if [ "$f" = 307 ] || [ "$f" = 227 ] || [ "$f" = 237 ] || [ "$f" = 247 ]; then
            if [ "$used" -gt 30 ]; then _s430_pause || return 2; fi
        fi
        _s430_room "$reserve" || return 2
        stop_at=$f
        case "$f" in
            257|258|259|267|268|269|277|278|279|287|288|289|297|298|299|307|308|309|317|318|319|227|228|229|237|238|239|247|248|249)
                [ "$halted" = 0 ] || return 2
                if report=$(case "$f" in 317|318|319) _s430_parent "$f" ;; 307|308|309) _s430_gate "$f" ;; 257|258|259|267|268|269|277|278|279|287|288|289|297|298|299) _s430_swap "$f" ;; 247|248|249) _s430_bridge "$f" ;; 237|238|239) _s430_retry "$f" ;; *) _s430_series "$f" ;; esac); then
                    _s430_show '%s\n' "${report##*$'\n'}"
                else
                    _s430_show '%s\nS430 STOP at S%s. Photograph this screen.\n' "$report" "$f"
                    return 2
                fi
                continue ;;
        esac
        if [ "$f" = A2 ]; then
            _s430_scalar || { _s430_show 'S430 STOP. Check stack model and pair.txt.\n'; return 2; }
            if [ "$suite" = full ]; then _s430_native || return 2; fi
            if [ "$suite" = full ]; then _s430_pair_test || return 2; fi
            if [ "$suite" = full ]; then _s430_lane || return 2; fi
            if [ "$suite" = full ]; then _s430_call || return 2; fi
            phase=387
            if [ "$suite" = full ]; then _s430_pause || return 2; fi
            _s430_recovery || { _s430_show 'S430 STOP at S%s. Check recovery.\n' "$phase"; return 2; }
            _s430_console || { _s430_show 'S430 STOP at S%s. Photograph this screen.\n' "$phase"; return 2; }
            phase=A2
        fi
        _s430_probe "$f" || { _s430_show 'S430 STOP at %s. Photograph this screen.\n' "$stop_at"; return 2; }
    done
    [ "$halted" = 0 ] || return 2
    phase=SUMMARY
    if [ "$suite" = recent ]; then
        _s430_show 'S430 END. 14/14 recent and controls matched. Photograph this screen.\n'
        return $?
    fi
    _s430_show 'S430 END. All 65 matched. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 4.3.0-NativeRelay ready. Type s430 c once.\n'
