# Source only from the already working SaharaG3# shell.
_sahara111_mount_verify() {
    local rest line rootcount flags
    rest="$1"
    rootcount=0
    while [ -n "$rest" ]; do
        line=${rest%%$'\n'*}
        if [ "$rest" = "$line" ]; then rest=; else rest=${rest#*$'\n'}; fi
        case "$line" in
            /dev/disk*" on / ("*")"|root_device" on / ("*")")
                rootcount=$((rootcount+1))
                flags=${line#*" on / ("}
                flags=${flags%")"}
                case ", $flags," in
                    *", hfs,"*) ;;
                    *) printf 'Refusing: root filesystem type is not hfs.\n'; return 2 ;;
                esac
                case ", $flags," in
                    *", read-only,"*) ;;
                    *) printf 'Refusing: root is not explicitly read-only.\n'; return 2 ;;
                esac
                ;;
            devfs" on /dev (devfs"*")"|fdesc" on /dev/fd (fdesc"*")") ;;
            *)
                printf 'Refusing: extra or unrecognized mount output: %s\n' "$line"
                return 2 ;;
        esac
    done
    if [ "$rootcount" != 1 ]; then
        printf 'Refusing: exactly one read-only HFS root was not verified.\n'
        return 2
    fi
    printf 'Read-only root verified; no additional filesystem mounts identified.\n'
}
# Run only inside command substitution so job state stays local.
# Very short children may finish in any order. Wait by saved PID.
_sahara111_waits() {
    local a b c sa sb sc
    set +m || return 2
    ( exit 0 ) &
    a=$!
    ( exit 7 ) &
    b=$!
    if wait "$b"; then sb=0; else sb=$?; fi
    if [ "$sb" != 7 ]; then
        wait "$a" || :
        printf 'B=%s' "$sb"
        return 2
    fi
    ( exit 3 ) &
    c=$!
    if wait "$c"; then sc=0; else sc=$?; fi
    if wait "$a"; then sa=0; else sa=$?; fi
    if [ -z "$a" ] || [ -z "$b" ] || [ -z "$c" ] ||
       [ "$a" = "$b" ] || [ "$a" = "$c" ] || [ "$b" = "$c" ]; then
        printf 'Invalid child identifiers'
        return 2
    fi
    printf 'B=%s C=%s A=%s' "$sb" "$sc" "$sa"
}
# Short, text-only pipelines. Save both statuses before any other command.
_sahara111_produce() {
    local i
    i=0
    while [ "$i" -lt 32 ]; do
        printf '%s-%s\n' "$1" "$i" || return 125
        i=$((i+1))
    done
    return "$2"
}
_sahara111_consume() {
    local i row
    i=0
    while [ "$i" -lt 32 ]; do
        IFS= read -r row || return 121
        [ "$row" = "$1-$i" ] || return 122
        i=$((i+1))
    done
    row=
    if IFS= read -r row || [ -n "$row" ]; then
        return 123
    fi
    printf '%s/%s' "$1" "$i" || return 124
    return "$2"
}
_sahara111_pipe() {
    local -a codes
    if _sahara111_produce "$1" "$2" | _sahara111_consume "$1" "$3"; then
        codes=("${PIPESTATUS[@]}")
    else
        codes=("${PIPESTATUS[@]}")
    fi
    [ "${#codes[@]}" = 2 ] || return 126
    printf '/%s/%s' "${codes[0]}" "${codes[1]}"
}
# Verify every input record before forwarding a relabeled copy.
_sahara111_relay() {
    local i row
    i=0
    while [ "$i" -lt 32 ]; do
        IFS= read -r row || return 111
        [ "$row" = "R-$i" ] || return 112
        printf 'Z-%s\n' "$i" || return 113
        i=$((i+1))
    done
    row=
    if IFS= read -r row || [ -n "$row" ]; then
        return 114
    fi
    return "$1"
}
_sahara111_three() {
    local -a codes
    if _sahara111_produce R 0 | _sahara111_relay "$1" | _sahara111_consume Z 0; then
        codes=("${PIPESTATUS[@]}")
    else
        codes=("${PIPESTATUS[@]}")
    fi
    [ "${#codes[@]}" = 3 ] || return 126
    printf '/%s/%s/%s' "${codes[0]}" "${codes[1]}" "${codes[2]}"
}
# Called inside command substitution only. Keep pipefail local to it.
_sahara111_result() {
    local -a codes
    case "$1" in
        normal) set +o pipefail || return 119 ;;
        strict) set -o pipefail || return 119 ;;
        *) return 119 ;;
    esac
    if _sahara111_produce R "$2" | _sahara111_relay "$3" | _sahara111_consume Z 0; then
        codes=("$?" "${PIPESTATUS[@]}")
    else
        codes=("$?" "${PIPESTATUS[@]}")
    fi
    [ "${#codes[@]}" = 4 ] || return 126
    printf '/%s/%s/%s=%s' "${codes[1]}" "${codes[2]}" "${codes[3]}" "${codes[0]}"
}
_sahara111_results() {
    local answer
    if ! answer=$(_sahara111_result normal 3 7 2>&1) || [ "$answer" != 'Z/32/3/7/0=0' ]; then
        printf 'S111 normal 3/7 failed (%s). Stop here.\n' "$answer"
        return 2
    fi
    if ! answer=$(_sahara111_result strict 3 7 2>&1) || [ "$answer" != 'Z/32/3/7/0=7' ]; then
        printf 'S111 pipefail 3/7 failed (%s). Stop here.\n' "$answer"
        return 2
    fi
    if ! answer=$(_sahara111_result normal 7 3 2>&1) || [ "$answer" != 'Z/32/7/3/0=0' ]; then
        printf 'S111 normal 7/3 failed (%s). Stop here.\n' "$answer"
        return 2
    fi
    if ! answer=$(_sahara111_result strict 7 3 2>&1) || [ "$answer" != 'Z/32/7/3/0=3' ]; then
        printf 'S111 pipefail 7/3 failed (%s). Stop here.\n' "$answer"
        return 2
    fi
}
# Each background worker returns its own pipeline's aggregate status.
_sahara111_worker() {
    local -a codes
    set -o pipefail || return 118
    if _sahara111_produce R "$1" | _sahara111_relay "$2" | _sahara111_consume Z 0 >/dev/null; then
        codes=("$?" "${PIPESTATUS[@]}")
    else
        codes=("$?" "${PIPESTATUS[@]}")
    fi
    [ "${#codes[@]}" = 4 ] || return 117
    [ "${codes[1]}" = "$1" ] && [ "${codes[2]}" = "$2" ] &&
        [ "${codes[3]}" = 0 ] || return 116
    return "${codes[0]}"
}
# Use command substitution to isolate job state. Collect both before checking.
_sahara111_jobs() {
    local left right first second one two
    case "$1" in LR|RL) ;; *) return 115 ;; esac
    set +m || return 114
    _sahara111_worker 3 7 &
    left=$!
    _sahara111_worker 7 3 &
    right=$!
    if [ "$1" = LR ]; then
        first=$left
        second=$right
    else
        first=$right
        second=$left
    fi
    if wait "$first"; then one=0; else one=$?; fi
    if wait "$second"; then two=0; else two=$?; fi
    [ -n "$left" ] && [ -n "$right" ] && [ "$left" != "$right" ] || return 113
    printf '%s=%s,%s' "$1" "$one" "$two"
}
# Run in a subshell. Leave one job uncollected across the replacement.
_sahara111_replace() {
    local lp rp retire pending expected replacement retired fresh saved
    case "$1" in L|R) ;; *) return 112 ;; esac
    set +m || return 111
    _sahara111_worker 3 7 &
    lp=$!
    _sahara111_worker 7 3 &
    rp=$!
    if [ "$1" = L ]; then
        retire=$lp
        pending=$rp
        expected=7
    else
        retire=$rp
        pending=$lp
        expected=3
    fi
    if wait "$retire"; then retired=0; else retired=$?; fi
    if [ "$retired" != "$expected" ]; then
        wait "$pending" || :
        printf 'Unexpected first status %s' "$retired"
        return 110
    fi
    _sahara111_worker 0 0 &
    replacement=$!
    if wait "$replacement"; then fresh=0; else fresh=$?; fi
    if wait "$pending"; then saved=0; else saved=$?; fi
    [ -n "$lp" ] && [ -n "$rp" ] && [ -n "$replacement" ] &&
        [ "$lp" != "$rp" ] && [ "$replacement" != "$lp" ] &&
        [ "$replacement" != "$rp" ] || return 109
    printf '%s=%s,%s,%s' "$1" "$retired" "$fresh" "$saved"
}
# Only an observed 7 permits one retry. Always collect the other worker.
_sahara111_limit() {
    local partner initial retry rc next other
    case "$1/$2" in 0/7|7/0|7/7) ;; *) return 108 ;; esac
    set +m || return 107
    retry=none
    next=skip
    _sahara111_worker 0 3 &
    partner=$!
    _sahara111_worker 0 "$1" &
    initial=$!
    if wait "$initial"; then rc=0; else rc=$?; fi
    if [ "$rc" = 7 ]; then
        _sahara111_worker 0 "$2" &
        retry=$!
        if wait "$retry"; then next=0; else next=$?; fi
    fi
    if wait "$partner"; then other=0; else other=$?; fi
    [ -n "$partner" ] && [ -n "$initial" ] && [ "$partner" != "$initial" ] || return 106
    if [ "$retry" != none ]; then
        [ -n "$retry" ] && [ "$retry" != "$initial" ] && [ "$retry" != "$partner" ] || return 105
    fi
    printf '%s/%s/%s' "$rc" "$next" "$other"
}
# Decide each retry independently. Collect original PIDs left to right,
# then collect any new PIDs right to left. Always wait for both sides.
_sahara111_pair() {
    local pl pr nl nr sl sr tl tr x y
    local mode
    mode=${5:-}
    case "$#/$mode" in 4/|5/gate|5/direct|5/recover|5/exhaust|5/endrecover|5/endlimit|5/endstop) ;; *) return 104 ;; esac
    case "$1/$2/$3/$4" in
        0/0/7/7|0/7/7/0|7/0/0/7|7/7/0/7|7/7/7/0|7/7/0/0|7/7/7/7) ;;
        *) return 104 ;;
    esac
    set +m || return 103
    nl=none
    nr=none
    tl=-
    tr=-
    x=$1
    y=$2
    _sahara111_worker 0 "$x" &
    pl=$!
    _sahara111_worker 0 "$y" &
    pr=$!
    if wait "$pl"; then sl=0; else sl=$?; fi
    if wait "$pr"; then sr=0; else sr=$?; fi
    if [ "$sl" = 7 ]; then
        _sahara111_worker 0 "$3" &
        nl=$!
    fi
    if [ "$sr" = 7 ]; then
        _sahara111_worker 0 "$4" &
        nr=$!
    fi
    if [ "$nr" != none ]; then
        if wait "$nr"; then tr=0; else tr=$?; fi
    fi
    if [ "$nl" != none ]; then
        if wait "$nl"; then tl=0; else tl=$?; fi
    fi
    [ -n "$pl" ] && [ -n "$pr" ] && [ "$pl" != "$pr" ] || return 102
    for x in "$nl" "$nr"; do
        [ "$x" = none ] && continue
        [ -n "$x" ] && [ "$x" != "$pl" ] && [ "$x" != "$pr" ] || return 101
    done
    [ "$nl" = none ] || [ "$nl" != "$nr" ] || return 100
    printf '%s/%s+%s/%s' "$sl" "$tl" "$sr" "$tr" || return 97
    if [ -n "$mode" ]; then
        _sahara111_follow "$sl/$tl" "$sr/$tr" "$mode"
    fi
}
# A short diagnostic worker depends on two successful pipeline results.
_sahara111_follow() {
    local outcome held pid result
    held=0
    for outcome in "$1" "$2"; do
        case "$outcome" in
            0/-|7/0) ;;
            7/7) held=1 ;;
            *) return 99 ;;
        esac
    done
    if [ "$held" = 1 ]; then
        printf '/skip'
        return
    fi
    if [ "${3:-gate}" != gate ]; then
        _sahara111_chain "$3"
        return
    fi
    ( _sahara111_worker 0 0 ) &
    pid=$!
    if wait "$pid"; then result=0; else result=$?; fi
    [ "$result" = 0 ] || return 98
    printf '/run'
}
# The two prerequisites have already succeeded. Retry only this middle job.
_sahara111_chain() {
    local first_code retry_code mid again last first_rc retry_rc last_rc
    case "$1" in
        direct|endlimit|endstop) first_code=0; retry_code=7 ;;
        recover|endrecover) first_code=7; retry_code=0 ;;
        exhaust) first_code=7; retry_code=7 ;;
        *) return 96 ;;
    esac
    again=none
    retry_rc=-
    _sahara111_worker 0 "$first_code" &
    mid=$!
    if wait "$mid"; then first_rc=0; else first_rc=$?; fi
    case "$first_rc" in
        0) ;;
        7)
            _sahara111_worker 0 "$retry_code" &
            again=$!
            if wait "$again"; then retry_rc=0; else retry_rc=$?; fi
            [ "$mid" != "$again" ] || return 95
            case "$retry_rc" in
                0) ;;
                7) printf '/7/7/skip'; return ;;
                *) return 94 ;;
            esac ;;
        *) return 93 ;;
    esac
    case "$1" in
        endrecover|endlimit|endstop)
            printf '/%s/%s' "$first_rc" "$retry_rc" || return 87
            _sahara111_end "$1"
            return ;;
    esac
    _sahara111_worker 0 0 >/dev/null &
    last=$!
    if wait "$last"; then last_rc=0; else last_rc=$?; fi
    [ "$last" != "$mid" ] && [ "$last" != "$again" ] && [ "$last_rc" = 0 ] || return 92
    printf '/%s/%s/run' "$first_rc" "$retry_rc"
}
# Only the last job can be retried here. A 3 is terminal in this test.
_sahara111_end() {
    local code repeat endpid newpid status second
    case "$1" in
        endrecover) code=7; repeat=0 ;;
        endlimit) code=7; repeat=7 ;;
        endstop) code=3; repeat=0 ;;
        *) return 91 ;;
    esac
    newpid=none
    second=-
    _sahara111_worker 0 "$code" &
    endpid=$!
    if wait "$endpid"; then status=0; else status=$?; fi
    case "$status" in
        0|3) ;;
        7)
            _sahara111_worker 0 "$repeat" &
            newpid=$!
            if wait "$newpid"; then second=0; else second=$?; fi
            [ "$endpid" != "$newpid" ] || return 90
            case "$second" in 0|3|7) ;; *) return 89 ;; esac ;;
        *) return 88 ;;
    esac
    printf '/%s/%s' "$status" "$second"
}
# Each branch owns its retries. Validate the observed attempts before
# returning a status to the parent. No shared files or service jobs.
_sahara111_branch() {
    local lane observed
    lane=$1
    observed=$(_sahara111_end "$2" 2>&1) || return 86
    case "$2:$observed" in
        endrecover:/7/0) return 0 ;;
        endlimit:/7/7) return 7 ;;
        endstop:/3/-) return 3 ;;
        *) return 85 ;;
    esac
}
# Start both branches before collecting either. Wait right, then left,
# even when the right branch has already reported a terminal status.
_sahara111_join() {
    local jl jr js jt jp jc job
    [ "$#" = 2 ] || return 84
    for job in "$1" "$2"; do
        case "$job" in endrecover|endlimit|endstop) ;; *) return 84 ;; esac
    done
    set +m || return 83
    jp=none
    _sahara111_branch L "$1" &
    jl=$!
    _sahara111_branch R "$2" &
    jr=$!
    if wait "$jr"; then jt=0; else jt=$?; fi
    if wait "$jl"; then js=0; else js=$?; fi
    [ -n "$jl" ] && [ -n "$jr" ] && [ "$jl" != "$jr" ] || return 82
    case "$js/$jt" in
        0/0)
            _sahara111_worker 0 0 </dev/null &
            jp=$!
            if wait "$jp"; then jc=0; else jc=$?; fi
            [ -n "$jp" ] && [ "$jp" != "$jl" ] && [ "$jp" != "$jr" ] &&
                [ "$jc" = 0 ] || return 81
            printf '0/0/run' ;;
        7/0|0/3|0/7|3/0|3/3|3/7|7/3|7/7) printf '%s/%s/skip' "$js" "$jt" ;;
        *) return 80 ;;
    esac
}
# Bash waits for each command substitution. Match BOTH its output and
# status so a shell failure cannot masquerade as an intentional exit.
_sahara111_children() {
    local token status
    if token=$(printf 'S111-A' || exit 125; exit 0); then
        status=0
    else
        status=$?
    fi
    if [ "$token" != S111-A ] || [ "$status" != 0 ]; then
        printf 'S111 child A failed (status %s). Stop here.\n' "$status"
        return 2
    fi
    if token=$(printf 'S111-B' || exit 125; exit 7); then
        status=0
    else
        status=$?
    fi
    if [ "$token" != S111-B ] || [ "$status" != 7 ]; then
        printf 'S111 child B failed (status %s). Stop here.\n' "$status"
        return 2
    fi
    if token=$(_sahara111_waits 2>&1); then
        status=0
    else
        status=$?
    fi
    if [ "$status" != 0 ] || [ "$token" != 'B=7 C=3 A=0' ]; then
        printf 'S111 wait check failed (%s, status %s). Stop here.\n' "$token" "$status"
        return 2
    fi
    if ! token=$(_sahara111_pipe X 7 0 2>&1) || [ "$token" != 'X/32/7/0' ]; then
        printf 'S111 pipeline X failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pipe Y 0 7 2>&1) || [ "$token" != 'Y/32/0/7' ]; then
        printf 'S111 pipeline Y failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_three 0 2>&1) || [ "$token" != 'Z/32/0/0/0' ]; then
        printf 'S111 relay control failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_three 7 2>&1) || [ "$token" != 'Z/32/0/7/0' ]; then
        printf 'S111 relay status failed (%s). Stop here.\n' "$token"
        return 2
    fi
    _sahara111_results || return 2
    if ! token=$(_sahara111_jobs LR 2>&1) || [ "$token" != 'LR=7,3' ]; then
        printf 'S111 left-first wait failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_jobs RL 2>&1) || [ "$token" != 'RL=3,7' ]; then
        printf 'S111 right-first wait failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_replace L 2>&1) || [ "$token" != 'L=7,0,3' ]; then
        printf 'S111 left replacement failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_replace R 2>&1) || [ "$token" != 'R=3,0,7' ]; then
        printf 'S111 right replacement failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_limit 0 7 2>&1) || [ "$token" != '0/skip/3' ]; then
        printf 'S111 no-retry check failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_limit 7 0 2>&1) || [ "$token" != '7/0/3' ]; then
        printf 'S111 recovery check failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_limit 7 7 2>&1) || [ "$token" != '7/7/3' ]; then
        printf 'S111 retry limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 0 0 7 7 gate 2>&1) || [ "$token" != '0/-+0/-/run' ]; then
        printf 'S111 control failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 7 0 0 7 gate 2>&1) || [ "$token" != '7/0+0/-/run' ]; then
        printf 'S111 left retry failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 0 7 7 0 gate 2>&1) || [ "$token" != '0/-+7/0/run' ]; then
        printf 'S111 right retry failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 7 7 0 7 gate 2>&1) || [ "$token" != '7/0+7/7/skip' ]; then
        printf 'S111 left recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 7 7 7 0 gate 2>&1) || [ "$token" != '7/7+7/0/skip' ]; then
        printf 'S111 right recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 7 7 0 0 gate 2>&1) || [ "$token" != '7/0+7/0/run' ]; then
        printf 'S111 dual recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 7 7 7 7 gate 2>&1) || [ "$token" != '7/7+7/7/skip' ]; then
        printf 'S111 retry limits failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 0 0 7 7 direct 2>&1) || [ "$token" != '0/-+0/-/0/-/run' ]; then
        printf 'S111 direct chain failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 7 7 0 0 recover 2>&1) || [ "$token" != '7/0+7/0/7/0/run' ]; then
        printf 'S111 chain recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 7 7 0 0 exhaust 2>&1) || [ "$token" != '7/0+7/0/7/7/skip' ]; then
        printf 'S111 chain limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 7 7 0 7 direct 2>&1) || [ "$token" != '7/0+7/7/skip' ]; then
        printf 'S111 prerequisite limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 7 7 0 0 endrecover 2>&1) || [ "$token" != '7/0+7/0/7/0/7/0' ]; then
        printf 'S111 final recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 0 0 7 7 endlimit 2>&1) || [ "$token" != '0/-+0/-/0/-/7/7' ]; then
        printf 'S111 final limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_pair 0 0 7 7 endstop 2>&1) || [ "$token" != '0/-+0/-/0/-/3/-' ]; then
        printf 'S111 final stop failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_join endrecover endrecover 2>&1) || [ "$token" != '0/0/run' ]; then
        printf 'S111 joint recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_join endlimit endrecover 2>&1) || [ "$token" != '7/0/skip' ]; then
        printf 'S111 left limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_join endrecover endstop 2>&1) || [ "$token" != '0/3/skip' ]; then
        printf 'S111 right stop failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_join endrecover endlimit 2>&1) || [ "$token" != '0/7/skip' ]; then
        printf 'S111 join 0/7 failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_join endstop endrecover 2>&1) || [ "$token" != '3/0/skip' ]; then
        printf 'S111 join 3/0 failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_join endstop endstop 2>&1) || [ "$token" != '3/3/skip' ]; then
        printf 'S111 join 3/3 failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_join endstop endlimit 2>&1) || [ "$token" != '3/7/skip' ]; then
        printf 'S111 join 3/7 failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_join endlimit endstop 2>&1) || [ "$token" != '7/3/skip' ]; then
        printf 'S111 join 7/3 failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara111_join endlimit endlimit 2>&1) || [ "$token" != '7/7/skip' ]; then
        printf 'S111 join 7/7 failed (%s). Stop here.\n' "$token"
        return 2
    fi
    printf 'S111 PASS: tokens OK, waited B=7 C=3 A=0. Pipes X=32/7/0 Y=32/0/7.\nRelay=32/0/0/0,32/0/7/0. Normal=0,0 pipefail=7,3.\nJobs LR=7,3 RL=3,7. Replace L=7,0,3 R=3,0,7.\nLimit 0/skip/3 7/0/3 7/7/3. Paired retries 0,1,1,2,2,2,2.\nFollow-up run,run,run,skip,skip,run,skip.\nChain direct,recovered,limited,blocked.\nFinal 7/0 7/7 3/skip.\nS111 JOIN: 0/0/run 7/0/skip 0/3/skip.\nS111 MATRIX: 9 pairs, 1 run, 8 skips.\n'
}
s111() {
    local mounts
    if [ "$#" != 1 ] || { [ "${1:-}" != acc ] && [ "${1:-}" != check ]; }; then
        printf 'Usage: s111 check or s111 acc\n'; return 2
    fi
    if [ "$PPID" != 1 ] || [ "$$" != 2 ]; then
        printf 'Refusing exec: expected PID 2 under PID 1.\n'; return 2
    fi
    # No flags or operands: list mounts only. Silence loader logging in the
    # subshell only. Any stderr or extra output fails closed.
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_SEGMENTS DYLD_PRINT_INITIALIZERS; DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'Could not inspect mounts; stop and report.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    _sahara111_mount_verify "$mounts" || return 2
    _sahara111_children || return 2
    if [ "$1" = check ]; then
        printf 'Check complete. Shell retained.\n'
        return 0
    fi
    printf 'Replacing ONLY the current diagnostic shell (PID=%s, PPID=%s).\n' "$$" "$PPID"
    printf 'Running /s111/launchd-checkpoint. This ends the shell for this boot.\n'
    DYLD_LIBRARY_PATH=/s111:/SaharaCompat07/patched exec /s111/launchd-checkpoint
    printf 'Unexpected exec failure; stop and report.\n'
    return 2
}
printf 'Sahara 1.11-ChildJobMatrix ready. Type s111 check or s111 acc.\n'
