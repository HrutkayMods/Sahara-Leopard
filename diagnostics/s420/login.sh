# Read as ENV by a disposable interactive child only.
case "${S420_PARENT:-}" in ''|*[!0-9]*) return 83 ;; esac
[ "$#" = 0 ] && [ "$0" = -sh ] && [ "$PPID" = "$S420_PARENT" ] || exit 83
unset HISTFILE ENV PROMPT_COMMAND IGNOREEOF
set +o history
PS1='S420> '
ok() {
    case "$-" in *i*) ;; *) exit 81 ;; esac
    [ "$#" = 0 ] && [ "$0" = -sh ] && shopt -qo posix &&
        shopt -q login_shell && [ "$PPID" = "$S420_PARENT" ] &&
        [ "$$" != "$PPID" ] && [ "$DYLD_LIBRARY_PATH" = /SaharaCompat07/patched ] &&
        [ -z "${S420_LOCAL+x}" ] && [ "$(umask)" = "$S420_MASK" ] || exit 82
    export S420_LOCAL=$$ || exit 85
    if [ "$S420_MASK" = 0077 ]; then umask 027; else umask 077; fi
    [ "$(umask)" != "$S420_MASK" ] || exit 86
    trap 'printf "S420 DONE %s %s %s\n" "$$" "$S420_STEP" "$?"' EXIT
    printf 'S420 OK %s %s %s\n' "$$" "$PPID" "$S420_STEP" || exit 84
    case "$S420_STEP" in
        407|417) exit 41 ;;
        408|419) exit 0 ;;
        418) return 0 ;;
        *) exit 87 ;;
    esac
}
