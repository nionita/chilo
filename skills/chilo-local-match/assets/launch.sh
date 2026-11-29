#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
state="$PWD/fastchess_state.json"

verify() {
    sha256sum --check --status SHA256SUMS
    test -x ./fastchess
    test -s fastchess.args
}

check_mode() {
    if [[ $1 == start ]]; then
        [[ ! -e $state && ! -e games.pgn ]]
    else
        test -s "$state"
    fi
}

case ${1:-} in
    verify)
        verify
        ;;
    start|resume)
        verify
        if ! check_mode "$1"; then
            printf 'Match files do not support %s. Inspect the PGN and autosave.\n' "$1" >&2
            exit 1
        fi
        if ! flock -n match.lock true; then
            printf 'Match lock is held. Check status before retrying.\n' >&2
            exit 1
        fi
        setsid --fork "$PWD/launch.sh" run "$1" < /dev/null >> launcher.log 2>&1
        ;;
    status)
        if [[ -s match.pid ]]; then
            ps -p "$(cat match.pid)" -o pid,ppid,sid,stat,etime,comm || true
        fi
        if flock -n match.lock true; then
            printf 'Match lock is free.\n'
        else
            printf 'Match lock is held.\n'
        fi
        if [[ -s launcher.log ]]; then
            tail -n 15 launcher.log
        fi
        ;;
    run)
        [[ ${2:-} == start || ${2:-} == resume ]]
        exec 9>>match.lock
        flock -n 9
        verify
        check_mode "$2"
        printf '%s\n' "$$" > match.pid
        if [[ $2 == resume ]]; then
            exec ./fastchess -config "file=$state" "outname=$state"
        fi
        mapfile -t args < fastchess.args
        exec ./fastchess "${args[@]}" -autosaveinterval 1 -config "outname=$state" \
            -pgnout "file=$PWD/games.pgn" notation=san nodes=true nps=true timeleft=true append=true \
            -log "file=$PWD/fastchess.log" level=warn engine=false append=true
        ;;
    *)
        printf 'Usage: %s {verify|start|resume|status}\n' "$0" >&2
        exit 2
        ;;
esac
