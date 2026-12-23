# Source only from the already working SaharaG3# shell.
_sahara121_mount_verify() {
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
_sahara121_waits() {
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
_sahara121_produce() {
    local i
    i=0
    while [ "$i" -lt 32 ]; do
        printf '%s-%s\n' "$1" "$i" || return 125
        i=$((i+1))
    done
    return "$2"
}
_sahara121_consume() {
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
_sahara121_pipe() {
    local -a codes
    if _sahara121_produce "$1" "$2" | _sahara121_consume "$1" "$3"; then
        codes=("${PIPESTATUS[@]}")
    else
        codes=("${PIPESTATUS[@]}")
    fi
    [ "${#codes[@]}" = 2 ] || return 126
    printf '/%s/%s' "${codes[0]}" "${codes[1]}"
}
# Verify every input record before forwarding a relabeled copy.
_sahara121_relay() {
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
_sahara121_three() {
    local -a codes
    if _sahara121_produce R 0 | _sahara121_relay "$1" | _sahara121_consume Z 0; then
        codes=("${PIPESTATUS[@]}")
    else
        codes=("${PIPESTATUS[@]}")
    fi
    [ "${#codes[@]}" = 3 ] || return 126
    printf '/%s/%s/%s' "${codes[0]}" "${codes[1]}" "${codes[2]}"
}
# Called inside command substitution only. Keep pipefail local to it.
_sahara121_result() {
    local -a codes
    case "$1" in
        normal) set +o pipefail || return 119 ;;
        strict) set -o pipefail || return 119 ;;
        *) return 119 ;;
    esac
    if _sahara121_produce R "$2" | _sahara121_relay "$3" | _sahara121_consume Z 0; then
        codes=("$?" "${PIPESTATUS[@]}")
    else
        codes=("$?" "${PIPESTATUS[@]}")
    fi
    [ "${#codes[@]}" = 4 ] || return 126
    printf '/%s/%s/%s=%s' "${codes[1]}" "${codes[2]}" "${codes[3]}" "${codes[0]}"
}
_sahara121_results() {
    local answer
    if ! answer=$(_sahara121_result normal 3 7 2>&1) || [ "$answer" != 'Z/32/3/7/0=0' ]; then
        printf 'S121 normal 3/7 failed (%s). Stop here.\n' "$answer"
        return 2
    fi
    if ! answer=$(_sahara121_result strict 3 7 2>&1) || [ "$answer" != 'Z/32/3/7/0=7' ]; then
        printf 'S121 pipefail 3/7 failed (%s). Stop here.\n' "$answer"
        return 2
    fi
    if ! answer=$(_sahara121_result normal 7 3 2>&1) || [ "$answer" != 'Z/32/7/3/0=0' ]; then
        printf 'S121 normal 7/3 failed (%s). Stop here.\n' "$answer"
        return 2
    fi
    if ! answer=$(_sahara121_result strict 7 3 2>&1) || [ "$answer" != 'Z/32/7/3/0=3' ]; then
        printf 'S121 pipefail 7/3 failed (%s). Stop here.\n' "$answer"
        return 2
    fi
}
# Each background worker returns its own pipeline's aggregate status.
_sahara121_worker() {
    local -a codes
    set -o pipefail || return 118
    if _sahara121_produce R "$1" | _sahara121_relay "$2" | _sahara121_consume Z 0 >/dev/null; then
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
_sahara121_jobs() {
    local left right first second one two
    case "$1" in LR|RL) ;; *) return 115 ;; esac
    set +m || return 114
    _sahara121_worker 3 7 &
    left=$!
    _sahara121_worker 7 3 &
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
_sahara121_replace() {
    local lp rp retire pending expected replacement retired fresh saved
    case "$1" in L|R) ;; *) return 112 ;; esac
    set +m || return 111
    _sahara121_worker 3 7 &
    lp=$!
    _sahara121_worker 7 3 &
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
    _sahara121_worker 0 0 &
    replacement=$!
    if wait "$replacement"; then fresh=0; else fresh=$?; fi
    if wait "$pending"; then saved=0; else saved=$?; fi
    [ -n "$lp" ] && [ -n "$rp" ] && [ -n "$replacement" ] &&
        [ "$lp" != "$rp" ] && [ "$replacement" != "$lp" ] &&
        [ "$replacement" != "$rp" ] || return 109
    printf '%s=%s,%s,%s' "$1" "$retired" "$fresh" "$saved"
}
# Only an observed 7 permits one retry. Always collect the other worker.
_sahara121_limit() {
    local partner initial retry rc next other
    case "$1/$2" in 0/7|7/0|7/7) ;; *) return 108 ;; esac
    set +m || return 107
    retry=none
    next=skip
    _sahara121_worker 0 3 &
    partner=$!
    _sahara121_worker 0 "$1" &
    initial=$!
    if wait "$initial"; then rc=0; else rc=$?; fi
    if [ "$rc" = 7 ]; then
        _sahara121_worker 0 "$2" &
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
_sahara121_pair() {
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
    _sahara121_worker 0 "$x" &
    pl=$!
    _sahara121_worker 0 "$y" &
    pr=$!
    if wait "$pl"; then sl=0; else sl=$?; fi
    if wait "$pr"; then sr=0; else sr=$?; fi
    if [ "$sl" = 7 ]; then
        _sahara121_worker 0 "$3" &
        nl=$!
    fi
    if [ "$sr" = 7 ]; then
        _sahara121_worker 0 "$4" &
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
        _sahara121_follow "$sl/$tl" "$sr/$tr" "$mode"
    fi
}
# A short diagnostic worker depends on two successful pipeline results.
_sahara121_follow() {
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
        _sahara121_chain "$3"
        return
    fi
    ( _sahara121_worker 0 0 ) &
    pid=$!
    if wait "$pid"; then result=0; else result=$?; fi
    [ "$result" = 0 ] || return 98
    printf '/run'
}
# The two prerequisites have already succeeded. Retry only this middle job.
_sahara121_chain() {
    local first_code retry_code mid again last first_rc retry_rc last_rc
    case "$1" in
        direct|endlimit|endstop) first_code=0; retry_code=7 ;;
        recover|endrecover) first_code=7; retry_code=0 ;;
        exhaust) first_code=7; retry_code=7 ;;
        *) return 96 ;;
    esac
    again=none
    retry_rc=-
    _sahara121_worker 0 "$first_code" &
    mid=$!
    if wait "$mid"; then first_rc=0; else first_rc=$?; fi
    case "$first_rc" in
        0) ;;
        7)
            _sahara121_worker 0 "$retry_code" &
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
            _sahara121_end "$1"
            return ;;
    esac
    _sahara121_worker 0 0 >/dev/null &
    last=$!
    if wait "$last"; then last_rc=0; else last_rc=$?; fi
    [ "$last" != "$mid" ] && [ "$last" != "$again" ] && [ "$last_rc" = 0 ] || return 92
    printf '/%s/%s/run' "$first_rc" "$retry_rc"
}
# Only the last job can be retried here. A 3 is terminal in this test.
_sahara121_end() {
    local code repeat endpid newpid status second
    case "$1" in
        endrecover) code=7; repeat=0 ;;
        endlimit) code=7; repeat=7 ;;
        endstop) code=3; repeat=0 ;;
        *) return 91 ;;
    esac
    newpid=none
    second=-
    _sahara121_worker 0 "$code" &
    endpid=$!
    if wait "$endpid"; then status=0; else status=$?; fi
    case "$status" in
        0|3) ;;
        7)
            _sahara121_worker 0 "$repeat" &
            newpid=$!
            if wait "$newpid"; then second=0; else second=$?; fi
            [ "$endpid" != "$newpid" ] || return 90
            case "$second" in 0|3|7) ;; *) return 89 ;; esac ;;
        *) return 88 ;;
    esac
    printf '/%s/%s' "$status" "$second"
}
# A local fixture. Both senders finish normally. The consumer alone
# distinguishes a missing final record from an extra record.
_sahara121_badstream() {
    local total i expected
    local -a statuses
    case "$1" in
        short) total=31; expected=121 ;;
        extra) total=33; expected=123 ;;
        *) return 79 ;;
    esac
    if {
        i=0
        while [ "$i" -lt "$total" ]; do
            printf 'D-%s\n' "$i" || exit 125
            i=$((i+1))
        done
    } | _sahara121_consume D 0; then
        statuses=("${PIPESTATUS[@]}")
    else
        statuses=("${PIPESTATUS[@]}")
    fi
    [ "${#statuses[@]}" = 2 ] && [ "${statuses[0]}" = 0 ] &&
        [ "${statuses[1]}" = "$expected" ] || return 78
    return "${statuses[1]}"
}
# A receiver can accept all records before the sender reports failure.
# Keep the lane, record count and both observed statuses together.
_sahara121_sender() {
    local requested receipt sender_rc
    case "$1" in L|R) ;; *) return 73 ;; esac
    case "$2" in
        late) requested=5 ;;
        clean) requested=0 ;;
        *) return 73 ;;
    esac
    receipt=$(_sahara121_pipe "$1" "$requested" 0 2>&1) || return 72
    [ "$receipt" = "$1/32/$requested/0" ] || return 71
    sender_rc=${receipt%/*}
    return "${sender_rc##*/}"
}
# The receiver checks the whole stream before returning 6. Use a
# separate diagnostic result for two failed ends of one pipeline.
_sahara121_receiver() {
    local send receipt
    case "$1" in L|R) ;; *) return 67 ;; esac
    case "$2" in
        recv) send=0 ;;
        both) send=5 ;;
        *) return 67 ;;
    esac
    receipt=$(_sahara121_pipe "$1" "$send" 6 2>&1) || return 66
    case "$2:$receipt" in
        "recv:$1/32/0/6") return 6 ;;
        "both:$1/32/5/6") return 56 ;;
        *) return 65 ;;
    esac
}
# Each branch owns its retries. Validate the observed attempts before
# returning a status to the parent. No shared files or service jobs.
_sahara121_branch() {
    local lane observed
    lane=$1
    case "$2" in recv|both) _sahara121_receiver "$lane" "$2"; return ;; esac
    case "$2" in late|clean) _sahara121_sender "$lane" "$2"; return ;; esac
    case "$2" in short|extra) _sahara121_badstream "$2"; return ;; esac
    observed=$(_sahara121_end "$2" 2>&1) || return 86
    case "$2:$observed" in
        endrecover:/7/0) return 0 ;;
        endlimit:/7/7) return 7 ;;
        endstop:/3/-) return 3 ;;
        *) return 85 ;;
    esac
}
# Start both branches before collecting either. Default to right first.
# Always collect the second PID, even when the first job failed.
_sahara121_join() {
    local jl jr js jt jp jc job side first_side last_side
    case "$#/${3-}" in
        2/|3/RL) first_side=R; last_side=L ;;
        3/LR) first_side=L; last_side=R ;;
        *) return 84 ;;
    esac
    for job in "$1" "$2"; do
        case "$job" in endrecover|endlimit|endstop|short|extra|late|clean|recv|both) ;; *) return 84 ;; esac
    done
    set +m || return 83
    jp=none
    _sahara121_branch L "$1" &
    jl=$!
    _sahara121_branch R "$2" &
    jr=$!
    for side in "$first_side" "$last_side"; do
        if [ "$side" = L ]; then
            if wait "$jl"; then js=0; else js=$?; fi
        else
            if wait "$jr"; then jt=0; else jt=$?; fi
        fi
    done
    [ -n "$jl" ] && [ -n "$jr" ] && [ "$jl" != "$jr" ] || return 82
    case "$js/$jt" in
        0/0)
            _sahara121_worker 0 0 </dev/null &
            jp=$!
            if wait "$jp"; then jc=0; else jc=$?; fi
            [ -n "$jp" ] && [ "$jp" != "$jl" ] && [ "$jp" != "$jr" ] &&
                [ "$jc" = 0 ] || return 81
            printf '0/0/run' ;;
        7/0|0/3|0/7|3/0|3/3|3/7|7/3|7/7) printf '%s/%s/skip' "$js" "$jt" ;;
        121/0|0/123|123/121|5/0|0/5|5/5|6/0|0/6|5/6|6/5|56/0|0/56|56/56|6/6|56/5|56/6|5/56|6/56)
            printf '%s/%s/reject ' "$js" "$jt" || return 74
            return 80 ;;
        *) return 80 ;;
    esac
}
# Exercise three rejected pairs and a valid pair in one subshell.
# Reject a missing status, a wrong status or any extra output.
_sahara121_drain() {
    local observed_rc
    if _sahara121_join short endrecover; then return 77; else observed_rc=$?; fi
    [ "$observed_rc" = 80 ] || return 77
    if _sahara121_join endrecover extra; then return 76; else observed_rc=$?; fi
    [ "$observed_rc" = 80 ] || return 76
    if _sahara121_join extra short; then return 75; else observed_rc=$?; fi
    [ "$observed_rc" = 80 ] || return 75
    _sahara121_join endrecover endrecover
}
# Use the same parent for every pair, including the clean control.
_sahara121_delivery() {
    local rc
    if _sahara121_join late clean; then return 70; else rc=$?; fi
    [ "$rc" = 80 ] || return 70
    if _sahara121_join clean late; then return 69; else rc=$?; fi
    [ "$rc" = 80 ] || return 69
    if _sahara121_join late late; then return 68; else rc=$?; fi
    [ "$rc" = 80 ] || return 68
    _sahara121_join clean clean
}
# Check the paired endpoint results and then a clean control in one shell.
_sahara121_endpoints() {
    local result
    if _sahara121_join recv clean; then return 64; else result=$?; fi
    [ "$result" = 80 ] || return 64
    if _sahara121_join clean recv; then return 64; else result=$?; fi
    [ "$result" = 80 ] || return 64
    if _sahara121_join late recv; then return 64; else result=$?; fi
    [ "$result" = 80 ] || return 64
    if _sahara121_join recv late; then return 64; else result=$?; fi
    [ "$result" = 80 ] || return 64
    if _sahara121_join both clean; then return 64; else result=$?; fi
    [ "$result" = 80 ] || return 64
    if _sahara121_join clean both; then return 64; else result=$?; fi
    [ "$result" = 80 ] || return 64
    if _sahara121_join both both; then return 64; else result=$?; fi
    [ "$result" = 80 ] || return 64
    _sahara121_join clean clean
}
# Run all endpoint pairs with one wait order. Keep the clean pair last
# so an earlier failure cannot hide a missed follow-up.
_sahara121_grid() {
    local order left_job right_job left_code right_code actual rc blocked ran
    [ "$#" = 1 ] || return 63
    case "$1" in LR|RL) order=$1 ;; *) return 63 ;; esac
    blocked=0
    ran=0
    for left_job in late recv both clean; do
        case "$left_job" in late) left_code=5 ;; recv) left_code=6 ;; both) left_code=56 ;; clean) left_code=0 ;; esac
        for right_job in late recv both clean; do
            case "$right_job" in late) right_code=5 ;; recv) right_code=6 ;; both) right_code=56 ;; clean) right_code=0 ;; esac
            if actual=$(_sahara121_join "$left_job" "$right_job" "$order" 2>&1); then
                rc=0
            else
                rc=$?
            fi
            if [ "$left_code/$right_code" = 0/0 ]; then
                [ "$rc" = 0 ] && [ "$actual" = '0/0/run' ] || return 62
                ran=$((ran+1))
            else
                [ "$rc" = 80 ] && [ "$actual" = "$left_code/$right_code/reject " ] || return 61
                blocked=$((blocked+1))
            fi
        done
    done
    printf '%s=%s/%s' "$order" "$blocked" "$ran"
}
# Keep one independent child uncollected across two pairs in the SAME
# shell. Always wait for it by its saved PID, even after a pair error.
_sahara121_isolate() {
    local other_pid other_code other_result first second reverse rejected accepted
    [ "$#" = 1 ] || return 60
    case "$1" in
        LR) other_code=9; first=late; second=recv; reverse=RL ;;
        RL) other_code=11; first=recv; second=late; reverse=LR ;;
        *) return 60 ;;
    esac
    set +m || return 59
    _sahara121_worker 0 "$other_code" &
    other_pid=$!
    accepted=none
    if _sahara121_join "$first" "$second" "$1"; then rejected=0; else rejected=$?; fi
    if [ "$rejected" = 80 ]; then
        if _sahara121_join clean clean "$reverse"; then accepted=0; else accepted=$?; fi
    fi
    if wait "$other_pid"; then other_result=0; else other_result=$?; fi
    [ "$rejected" = 80 ] && [ "$accepted" = 0 ] || return 58
    [ "$other_result" = "$other_code" ] || return 57
    printf ' independent=%s' "$other_result"
}
# Each group verifies its own two workers and reports one exit status.
# A rejection counts only when its status and exact output agree.
_sahara121_group() {
    local group_id inner left_job right_job reply group_rc
    group_id=$1
    case "$group_id" in A) inner=LR ;; B) inner=RL ;; *) return 49 ;; esac
    case "$2" in
        blocked) left_job=late; right_job=recv ;;
        ready) left_job=clean; right_job=clean ;;
        *) return 55 ;;
    esac
    if reply=$(_sahara121_join "$left_job" "$right_job" "$inner" 2>&1); then
        group_rc=0
    else
        group_rc=$?
    fi
    case "$2:$group_rc:$reply" in
        "blocked:80:5/6/reject ") return 80 ;;
        "ready:0:0/0/run") return 0 ;;
        *) return 54 ;;
    esac
}
# Start both groups before waiting. Always collect both saved PIDs,
# even after an unexpected result. Report in A/B order.
_sahara121_groups() {
    local final_pid final_rc decision producer_rc relay_rc expected_rc
    expected_rc=
    local ga gb sa sb mode_a mode_b first_group last_group which
    local retry_id retry_mode retry_pid retry_rc extra
    extra=
    retry_pid=
    case "$#" in
        2) ;;
        3)
            case "$1/$3" in
                none/shared-clean) producer_rc=0; relay_rc=0; expected_rc=0 ;;
                none/shared-producer) producer_rc=7; relay_rc=0; expected_rc=7 ;;
                none/shared-relay) producer_rc=0; relay_rc=3; expected_rc=3 ;;
                none/shared-both) producer_rc=7; relay_rc=3; expected_rc=3 ;;
                A/recover|B/recover) retry_mode=ready ;;
                A/limit|B/limit) retry_mode=blocked ;;
                *) return 53 ;;
            esac ;;
        *) return 53 ;;
    esac
    case "$1" in
        A) mode_a=blocked; mode_b=ready ;;
        B) mode_a=ready; mode_b=blocked ;;
        both) mode_a="blocked"; mode_b="blocked" ;;
        none) mode_a="ready"; mode_b="ready" ;;
        *) return 53 ;;
    esac
    case "$2" in
        AB) first_group=A; last_group=B ;;
        BA) first_group=B; last_group=A ;;
        *) return 53 ;;
    esac
    set +m || return 52
    _sahara121_group A "$mode_a" &
    ga=$!
    _sahara121_group B "$mode_b" &
    gb=$!
    for which in "$first_group" "$last_group"; do
        if [ "$which" = A ]; then
            if wait "$ga"; then sa=0; else sa=$?; fi
        else
            if wait "$gb"; then sb=0; else sb=$?; fi
        fi
    done
    [ -n "$ga" ] && [ -n "$gb" ] && [ "$ga" != "$gb" ] || return 51
    case "$1:$sa/$sb" in
        A:80/0|B:0/80|both:80/80|none:0/0) ;;
        *) return 50 ;;
    esac
    # The first two PIDs are reaped and the initial outcome is known.
    # Keep the successful group intact. Retry the rejected group once.
    if [ "$#" = 3 ] && [ -z "$expected_rc" ]; then
        case "$sa/$sb" in
            80/0) retry_id=A ;;
            0/80) retry_id=B ;;
            *) return 47 ;;
        esac
        _sahara121_group "$retry_id" "$retry_mode" &
        retry_pid=$!
        if wait "$retry_pid"; then retry_rc=0; else retry_rc=$?; fi
        [ -n "$retry_pid" ] && [ "$retry_pid" != "$ga" ] &&
            [ "$retry_pid" != "$gb" ] || return 46
        case "$3/$retry_rc" in
            recover/0|limit/80) ;;
            *) return 45 ;;
        esac
        if [ "$retry_id" = A ]; then sa=$retry_rc; else sb=$retry_rc; fi
        extra="/$retry_id-$retry_rc"
    fi
    # A shared final job depends on both groups, including their follow-ups.
    # Only the two observed successes may release it.
    decision=skip
    if [ "$sa/$sb" = 0/0 ]; then
        # Only explicit shared-status trials request a nonzero exit.
        if [ -n "$expected_rc" ]; then
            _sahara121_worker "$producer_rc" "$relay_rc" < /dev/null &
        else
            _sahara121_worker 0 0 < /dev/null &
        fi
        final_pid=$!
        if wait "$final_pid"; then final_rc=0; else final_rc=$?; fi
        [ -n "$final_pid" ] && [ "$final_pid" != "$ga" ] &&
            [ "$final_pid" != "$gb" ] && [ "$final_pid" != "$retry_pid" ] || return 48
        if [ -n "$expected_rc" ]; then
            [ "$final_rc" = "$expected_rc" ] || return 48
            decision="exit-$final_rc"
        else
            [ "$final_rc" = 0 ] || return 48
            decision=run
        fi
    fi
    printf '%s=%s/%s/%s%s' "$2" "$sa" "$sb" "$decision" "$extra"
}
# Both groups must reject their initial work before either retries.
# Reverse the wait order on the second round. Each round checks both
# saved PIDs, its worker results and the shared job decision.
_sahara121_dual() {
    local next_order first_result next_result expected
    [ "$#" = 2 ] || return 44
    case "$1" in AB) next_order=BA ;; BA) next_order=AB ;; *) return 44 ;; esac
    case "$2" in
        none) expected=0/0/run ;;
        A) expected=80/0/skip ;;
        B) expected=0/80/skip ;;
        both) expected=80/80/skip ;;
        *) return 44 ;;
    esac
    if ! first_result=$(_sahara121_groups both "$1" 2>&1) ||
        [ "$first_result" != "$1=80/80/skip" ]; then
        return 43
    fi
    if ! next_result=$(_sahara121_groups "$2" "$next_order" 2>&1) ||
        [ "$next_result" != "$next_order=$expected" ]; then
        return 42
    fi
    printf '%s -> %s' "$first_result" "$next_result"
}
# Bash waits for each command substitution. Match BOTH its output and
# status so a shell failure cannot masquerade as an intentional exit.
_sahara121_children() {
    local token status
    if token=$(printf 'S121-A' || exit 125; exit 0); then
        status=0
    else
        status=$?
    fi
    if [ "$token" != S121-A ] || [ "$status" != 0 ]; then
        printf 'S121 child A failed (status %s). Stop here.\n' "$status"
        return 2
    fi
    if token=$(printf 'S121-B' || exit 125; exit 7); then
        status=0
    else
        status=$?
    fi
    if [ "$token" != S121-B ] || [ "$status" != 7 ]; then
        printf 'S121 child B failed (status %s). Stop here.\n' "$status"
        return 2
    fi
    if token=$(_sahara121_waits 2>&1); then
        status=0
    else
        status=$?
    fi
    if [ "$status" != 0 ] || [ "$token" != 'B=7 C=3 A=0' ]; then
        printf 'S121 wait check failed (%s, status %s). Stop here.\n' "$token" "$status"
        return 2
    fi
    if ! token=$(_sahara121_pipe X 7 0 2>&1) || [ "$token" != 'X/32/7/0' ]; then
        printf 'S121 pipeline X failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pipe Y 0 7 2>&1) || [ "$token" != 'Y/32/0/7' ]; then
        printf 'S121 pipeline Y failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_three 0 2>&1) || [ "$token" != 'Z/32/0/0/0' ]; then
        printf 'S121 relay control failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_three 7 2>&1) || [ "$token" != 'Z/32/0/7/0' ]; then
        printf 'S121 relay status failed (%s). Stop here.\n' "$token"
        return 2
    fi
    _sahara121_results || return 2
    if ! token=$(_sahara121_jobs LR 2>&1) || [ "$token" != 'LR=7,3' ]; then
        printf 'S121 left-first wait failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_jobs RL 2>&1) || [ "$token" != 'RL=3,7' ]; then
        printf 'S121 right-first wait failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_replace L 2>&1) || [ "$token" != 'L=7,0,3' ]; then
        printf 'S121 left replacement failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_replace R 2>&1) || [ "$token" != 'R=3,0,7' ]; then
        printf 'S121 right replacement failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_limit 0 7 2>&1) || [ "$token" != '0/skip/3' ]; then
        printf 'S121 no-retry check failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_limit 7 0 2>&1) || [ "$token" != '7/0/3' ]; then
        printf 'S121 recovery check failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_limit 7 7 2>&1) || [ "$token" != '7/7/3' ]; then
        printf 'S121 retry limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 0 0 7 7 gate 2>&1) || [ "$token" != '0/-+0/-/run' ]; then
        printf 'S121 control failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 7 0 0 7 gate 2>&1) || [ "$token" != '7/0+0/-/run' ]; then
        printf 'S121 left retry failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 0 7 7 0 gate 2>&1) || [ "$token" != '0/-+7/0/run' ]; then
        printf 'S121 right retry failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 7 7 0 7 gate 2>&1) || [ "$token" != '7/0+7/7/skip' ]; then
        printf 'S121 left recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 7 7 7 0 gate 2>&1) || [ "$token" != '7/7+7/0/skip' ]; then
        printf 'S121 right recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 7 7 0 0 gate 2>&1) || [ "$token" != '7/0+7/0/run' ]; then
        printf 'S121 dual recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 7 7 7 7 gate 2>&1) || [ "$token" != '7/7+7/7/skip' ]; then
        printf 'S121 retry limits failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 0 0 7 7 direct 2>&1) || [ "$token" != '0/-+0/-/0/-/run' ]; then
        printf 'S121 direct chain failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 7 7 0 0 recover 2>&1) || [ "$token" != '7/0+7/0/7/0/run' ]; then
        printf 'S121 chain recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 7 7 0 0 exhaust 2>&1) || [ "$token" != '7/0+7/0/7/7/skip' ]; then
        printf 'S121 chain limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 7 7 0 7 direct 2>&1) || [ "$token" != '7/0+7/7/skip' ]; then
        printf 'S121 prerequisite limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 7 7 0 0 endrecover 2>&1) || [ "$token" != '7/0+7/0/7/0/7/0' ]; then
        printf 'S121 final recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 0 0 7 7 endlimit 2>&1) || [ "$token" != '0/-+0/-/0/-/7/7' ]; then
        printf 'S121 final limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_pair 0 0 7 7 endstop 2>&1) || [ "$token" != '0/-+0/-/0/-/3/-' ]; then
        printf 'S121 final stop failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_join endrecover endrecover 2>&1) || [ "$token" != '0/0/run' ]; then
        printf 'S121 joint recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_join endlimit endrecover 2>&1) || [ "$token" != '7/0/skip' ]; then
        printf 'S121 left limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_join endrecover endstop 2>&1) || [ "$token" != '0/3/skip' ]; then
        printf 'S121 right stop failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_join endrecover endlimit 2>&1) || [ "$token" != '0/7/skip' ]; then
        printf 'S121 join 0/7 failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_join endstop endrecover 2>&1) || [ "$token" != '3/0/skip' ]; then
        printf 'S121 join 3/0 failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_join endstop endstop 2>&1) || [ "$token" != '3/3/skip' ]; then
        printf 'S121 join 3/3 failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_join endstop endlimit 2>&1) || [ "$token" != '3/7/skip' ]; then
        printf 'S121 join 3/7 failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_join endlimit endstop 2>&1) || [ "$token" != '7/3/skip' ]; then
        printf 'S121 join 7/3 failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_join endlimit endlimit 2>&1) || [ "$token" != '7/7/skip' ]; then
        printf 'S121 join 7/7 failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_drain 2>&1) || [ "$token" != '121/0/reject 0/123/reject 123/121/reject 0/0/run' ]; then
        printf 'S121 stream rejection or recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_delivery 2>&1) || [ "$token" != '5/0/reject 0/5/reject 5/5/reject 0/0/run' ]; then
        printf 'S121 sender result or recovery failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_endpoints 2>&1) || [ "$token" != '6/0/reject 0/6/reject 5/6/reject 6/5/reject 56/0/reject 0/56/reject 56/56/reject 0/0/run' ]; then
        printf 'S121 endpoint check failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_grid LR 2>&1) || [ "$token" != 'LR=15/1' ]; then
        printf 'S121 left-first check failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_grid RL 2>&1) || [ "$token" != 'RL=15/1' ]; then
        printf 'S121 right-first check failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_isolate LR 2>&1) || [ "$token" != '5/6/reject 0/0/run independent=9' ]; then
        printf 'S121 left-first isolation failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_isolate RL 2>&1) || [ "$token" != '6/5/reject 0/0/run independent=11' ]; then
        printf 'S121 right-first isolation failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups A AB 2>&1) || [ "$token" != 'AB=80/0/skip' ]; then
        printf 'S121 barrier, blocked A, wait AB failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups A BA 2>&1) || [ "$token" != 'BA=80/0/skip' ]; then
        printf 'S121 barrier, blocked A, wait BA failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups B AB 2>&1) || [ "$token" != 'AB=0/80/skip' ]; then
        printf 'S121 barrier, blocked B, wait AB failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups B BA 2>&1) || [ "$token" != 'BA=0/80/skip' ]; then
        printf 'S121 barrier, blocked B, wait BA failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups both AB 2>&1) || [ "$token" != 'AB=80/80/skip' ]; then
        printf 'S121 barrier, blocked both, wait AB failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups both BA 2>&1) || [ "$token" != 'BA=80/80/skip' ]; then
        printf 'S121 barrier, blocked both, wait BA failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups none AB 2>&1) || [ "$token" != 'AB=0/0/run' ]; then
        printf 'S121 barrier, blocked none, wait AB failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups none BA 2>&1) || [ "$token" != 'BA=0/0/run' ]; then
        printf 'S121 barrier, blocked none, wait BA failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups A AB recover 2>&1) || [ "$token" != 'AB=0/0/run/A-0' ]; then
        printf 'S121 retry A, AB, recover failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups A AB limit 2>&1) || [ "$token" != 'AB=80/0/skip/A-80' ]; then
        printf 'S121 retry A, AB, limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups A BA recover 2>&1) || [ "$token" != 'BA=0/0/run/A-0' ]; then
        printf 'S121 retry A, BA, recover failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups A BA limit 2>&1) || [ "$token" != 'BA=80/0/skip/A-80' ]; then
        printf 'S121 retry A, BA, limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups B AB recover 2>&1) || [ "$token" != 'AB=0/0/run/B-0' ]; then
        printf 'S121 retry B, AB, recover failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups B AB limit 2>&1) || [ "$token" != 'AB=0/80/skip/B-80' ]; then
        printf 'S121 retry B, AB, limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups B BA recover 2>&1) || [ "$token" != 'BA=0/0/run/B-0' ]; then
        printf 'S121 retry B, BA, recover failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups B BA limit 2>&1) || [ "$token" != 'BA=0/80/skip/B-80' ]; then
        printf 'S121 retry B, BA, limit failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_dual AB none 2>&1) || [ "$token" != 'AB=80/80/skip -> BA=0/0/run' ]; then
        printf 'S121 dual retry AB, blocked none failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_dual AB A 2>&1) || [ "$token" != 'AB=80/80/skip -> BA=80/0/skip' ]; then
        printf 'S121 dual retry AB, blocked A failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_dual AB B 2>&1) || [ "$token" != 'AB=80/80/skip -> BA=0/80/skip' ]; then
        printf 'S121 dual retry AB, blocked B failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_dual AB both 2>&1) || [ "$token" != 'AB=80/80/skip -> BA=80/80/skip' ]; then
        printf 'S121 dual retry AB, blocked both failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_dual BA none 2>&1) || [ "$token" != 'BA=80/80/skip -> AB=0/0/run' ]; then
        printf 'S121 dual retry BA, blocked none failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_dual BA A 2>&1) || [ "$token" != 'BA=80/80/skip -> AB=80/0/skip' ]; then
        printf 'S121 dual retry BA, blocked A failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_dual BA B 2>&1) || [ "$token" != 'BA=80/80/skip -> AB=0/80/skip' ]; then
        printf 'S121 dual retry BA, blocked B failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_dual BA both 2>&1) || [ "$token" != 'BA=80/80/skip -> AB=80/80/skip' ]; then
        printf 'S121 dual retry BA, blocked both failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups none AB shared-clean 2>&1) || [ "$token" != 'AB=0/0/exit-0' ]; then
        printf 'S121 shared AB, clean failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups none AB shared-producer 2>&1) || [ "$token" != 'AB=0/0/exit-7' ]; then
        printf 'S121 shared AB, producer failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups none AB shared-relay 2>&1) || [ "$token" != 'AB=0/0/exit-3' ]; then
        printf 'S121 shared AB, relay failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups none AB shared-both 2>&1) || [ "$token" != 'AB=0/0/exit-3' ]; then
        printf 'S121 shared AB, both failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups none BA shared-clean 2>&1) || [ "$token" != 'BA=0/0/exit-0' ]; then
        printf 'S121 shared BA, clean failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups none BA shared-producer 2>&1) || [ "$token" != 'BA=0/0/exit-7' ]; then
        printf 'S121 shared BA, producer failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups none BA shared-relay 2>&1) || [ "$token" != 'BA=0/0/exit-3' ]; then
        printf 'S121 shared BA, relay failed (%s). Stop here.\n' "$token"
        return 2
    fi
    if ! token=$(_sahara121_groups none BA shared-both 2>&1) || [ "$token" != 'BA=0/0/exit-3' ]; then
        printf 'S121 shared BA, both failed (%s). Stop here.\n' "$token"
        return 2
    fi
    printf 'S121 PASS: tokens OK, waited B=7 C=3 A=0. Pipes X=32/7/0 Y=32/0/7.\nRelay=32/0/0/0,32/0/7/0. Normal=0,0 pipefail=7,3.\nJobs LR=7,3 RL=3,7. Replace L=7,0,3 R=3,0,7.\nLimit 0/skip/3 7/0/3 7/7/3. Paired retries 0,1,1,2,2,2,2.\nFollow-up run,run,run,skip,skip,run,skip.\nChain direct,recovered,limited,blocked.\nFinal 7/0 7/7 3/skip.\nS121 JOIN: 0/0/run 7/0/skip 0/3/skip.\nS121 MATRIX: 9 pairs, 1 run, 8 skips.\nS121 DRAIN: 121/0 0/123 123/121 rejected, 0/0 ran.\nS121 SENDER: 5/0 0/5 5/5 blocked, 0/0 passed.\nS121 RECEIVER: 6, both 56, 7 blocked, 1 ran.\nS121 ORDER: LR=15/1 RL=15/1.\nS121 INDEPENDENT: LR=9 RL=11.\nS121 GROUPS: AB and BA 80/0 then 0/80.\nS121 BARRIER: AB and BA each ran 1, skipped 3.\nS121 RETRY: A=2/2 B=2/2 (run/skip).\nS121 DUAL: AB-BA=1/3 BA-AB=1/3 (run/skip).\nS121 SHARED: AB=0,7,3,3 BA=0,7,3,3.\n'
}
s121() {
    local mounts
    if [ "$#" != 1 ] || { [ "${1:-}" != acc ] && [ "${1:-}" != check ]; }; then
        printf 'Usage: s121 check or s121 acc\n'; return 2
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
    _sahara121_mount_verify "$mounts" || return 2
    _sahara121_children || return 2
    if [ "$1" = check ]; then
        printf 'Check complete. Shell retained.\n'
        return 0
    fi
    printf 'Replacing ONLY the current diagnostic shell (PID=%s, PPID=%s).\n' "$$" "$PPID"
    printf 'Running /s121/launchd-checkpoint. This ends the shell for this boot.\n'
    DYLD_LIBRARY_PATH=/s121:/SaharaCompat07/patched exec /s121/launchd-checkpoint
    printf 'Unexpected exec failure; stop and report.\n'
    return 2
}
printf 'Sahara 1.21-ChildSharedStatus ready. Type s121 check or s121 acc.\n'
