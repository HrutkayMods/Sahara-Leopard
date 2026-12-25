# Source at the existing SaharaG3# prompt. No boot files are changed.
_s179_mounts() {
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

_s179_probe() {
    local label name posix login input body expected result rc loaded matched
    label=$1
    input=command
    case "$label" in
        A|A2) name=/bin/bash; posix=no; login=no ;;
        B) name=sh; posix=yes; login=no ;;
        C) name=-sh; posix=yes; login=yes ;;
        D) name=-sh; posix=yes; login=yes; input=pipe ;;
        *) return 2 ;;
    esac
    body='
p=no
l=no
shopt -qo posix && p=yes
shopt -q login_shell && l=yes
case "$-" in *i*) i=yes ;; *) i=no ;; esac
echo "S179 name=$0 posix=$p login=$l interactive=$i term=$TERM"
'
    expected="S179 name=$name posix=$posix login=$login interactive=no term=vt100"
    printf 'S179 %s /bin/bash as %s input=%s\n' "$label" "$name" "$input"
    # Every exec is inside a command substitution, never in the retained shell.
    if result=$(
        unset DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS BASH_ENV ENV POSIXLY_CORRECT || exit 2
        export HOME=/dev/null HISTFILE=/dev/null TERM=vt100 || exit 2
        export DYLD_LIBRARY_PATH=/s79:/SaharaCompat07/patched || exit 2
        export DYLD_PRINT_LIBRARIES=1 DYLD_SHARED_REGION=avoid DYLD_NO_FIX_PREBINDING=1 || exit 2
        if [ "$input" = pipe ]; then
            set -o pipefail || exit 2
            printf '%s\n' "$body" 'v=179' 'echo "S179 pipe $v OK"' |
                (exec -a "$name" /bin/bash --noprofile --norc 2>&1)
        elif [ "$name" = /bin/bash ]; then
            /bin/bash --noprofile --norc -c "$body" </dev/null 2>&1
        else
            exec -a "$name" /bin/bash --noprofile --norc -c "$body" </dev/null 2>&1
        fi
    ); then rc=0; else rc=$?; fi
    loaded=no
    matched=no
    case $'\n'"$result"$'\n' in
        *$'\ndyld: loaded: /SaharaCompat07/patched/libSystem.B.dylib\n'*) loaded=yes ;;
    esac
    case $'\n'"$result"$'\n' in
        *$'\n'"$expected"$'\n'*) matched=yes ;;
    esac
    if [ "$input" = pipe ]; then
        case $'\n'"$result"$'\n' in
            *$'\nS179 pipe 179 OK\n'*) ;;
            *) matched=no ;;
        esac
    fi
    printf 'S179 %s status=%s mode=%s compat-System=%s\n' "$label" "$rc" "$matched" "$loaded"
    if [ "$rc" != 0 ] || [ "$loaded" != yes ] || [ "$matched" != yes ]; then
        printf '%s\n' "$result"
        return 2
    fi
    printf '%s\n' "$expected"
    if [ "$input" = pipe ]; then printf 'S179 pipe 179 OK\n'; fi
    return 0
}

s179() {
    local mounts f
    if [ "$#" != 1 ] || { [ "${1:-}" != c ] && [ "${1:-}" != check ]; }; then
        printf 'Use s179 c or s179 check.\n'; return 2
    fi
    if [ -n "${DYLD_INSERT_LIBRARIES:-}" ] || [ -n "${DYLD_FRAMEWORK_PATH:-}" ]; then
        printf 'S179 STOP. Unexpected loader overrides.\n'; return 2
    fi
    if [ "$$" != 2 ] || [ "$PPID" != 1 ] || [ "${DYLD_LIBRARY_PATH:-}" != /SaharaCompat07/patched ]; then
        printf 'S179 STOP. Unexpected shell or library path.\n'; return 2
    fi
    if [ "${DYLD_SHARED_REGION:-}" != avoid ] || [ "${DYLD_NO_FIX_PREBINDING:-}" != 1 ]; then
        printf 'S179 STOP. Unexpected loader settings.\n'; return 2
    fi
    for f in /bin/bash /SaharaMount24/mount; do
        if [ ! -f "$f" ] || [ ! -x "$f" ] || [ -L "$f" ]; then
            printf 'S179 STOP. Missing or linked program.\n'; return 2
        fi
    done
    if [ ! -f /s79/libbsm.dylib ] || [ -L /s79/libbsm.dylib ]; then
        printf 'S179 STOP. Missing or linked 0.79 library.\n'; return 2
    fi
    if ! mounts=$(unset DYLD_PRINT_LIBRARIES DYLD_PRINT_INITIALIZERS DYLD_PRINT_SEGMENTS
                  DYLD_LIBRARY_PATH=/SaharaMount24:/SaharaCompat07/patched /SaharaMount24/mount 2>&1); then
        printf 'S179 STOP. Mount check failed.\n%s\n' "$mounts"; return 2
    fi
    printf '%s\n' "$mounts"
    if ! _s179_mounts "$mounts"; then
        printf 'S179 STOP. Expected read-only HFS root and devfs only.\n'; return 2
    fi
    printf 'S179 read-only root verified. Shell 2 under PID 1.\n'
    for f in A B C D A2; do
        _s179_probe "$f" || { printf 'S179 STOP at %s. Photograph this screen.\n' "$f"; return 2; }
    done
    printf 'S179 END. All five matched. Shell retained. Photograph this screen.\n'
}
printf 'Sahara 1.79-ShellMode ready. Type s179 c once.\n'
