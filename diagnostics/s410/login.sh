# Interactive ENV for the disposable child only.
case "${S410_PARENT:-}" in ''|*[!0-9]*) return 83 ;; esac
[ "$#" = 0 ] && [ "$0" = -sh ] && [ "$PPID" = "$S410_PARENT" ] || exit 83
unset HISTFILE ENV PROMPT_COMMAND IGNOREEOF
set +o history
PS1='S410> '
ok() {
    case "$-" in *i*) ;; *) exit 81 ;; esac
    [ "$#" = 0 ] && [ "$0" = -sh ] && shopt -qo posix &&
        shopt -q login_shell && [ "$PPID" = "$S410_PARENT" ] &&
        [ "$$" != "$PPID" ] && [ "$DYLD_LIBRARY_PATH" = /SaharaCompat07/patched ] ||
        exit 82
    printf 'S410 OK %s %s\n' "$$" "$PPID" || exit 84
    exit 41
}
