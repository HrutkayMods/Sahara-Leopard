# Read as ENV by a disposable interactive child only.
case "${S430_PARENT:-}" in ''|*[!0-9]*) return 83 ;; esac
[ "$#" = 0 ] && [ "$0" = -sh ] && [ "$PPID" = "$S430_PARENT" ] || exit 83
unset HISTFILE ENV PROMPT_COMMAND IGNOREEOF
set +o history
if [ "$S430_STEP" = relay ]; then
    [ "$DYLD_SHARED_REGION" = avoid ] && [ "$DYLD_NO_FIX_PREBINDING" = 1 ] &&
        [ -z "${S430_LOCAL+x}" ] || exit 88
    S430_MASK=$(umask) || exit 89
fi
PS1='S430> ' 
ok() {
    case "$-" in *i*) ;; *) exit 81 ;; esac
    [ "$#" = 0 ] && [ "$0" = -sh ] && shopt -qo posix &&
        shopt -q login_shell && [ "$PPID" = "$S430_PARENT" ] &&
        [ "$$" != "$PPID" ] && [ "$DYLD_LIBRARY_PATH" = /SaharaCompat07/patched ] &&
        [ -z "${S430_LOCAL+x}" ] && [ "$(umask)" = "$S430_MASK" ] || exit 82
    export S430_LOCAL=$$ || exit 85
    if [ "$S430_MASK" = 0077 ]; then umask 027; else umask 077; fi
    [ "$(umask)" != "$S430_MASK" ] || exit 86
    trap 'printf "S430 DONE %s %s %s\n" "$$" "$S430_STEP" "$?"' EXIT
    printf 'S430 OK %s %s %s\n' "$$" "$PPID" "$S430_STEP" || exit 84
    case "$S430_STEP" in
        407|417) exit 41 ;;
        relay) exit 0 ;;
        408|419) exit 0 ;;
        418) return 0 ;;
        *) exit 87 ;;
    esac
}
