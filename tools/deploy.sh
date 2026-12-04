#!/usr/bin/env bash
# Brings the Pi up to date with main, straight away. Run it on the Pi after a change has
# landed, from anywhere:
#
#     ~/smartthings-relay/tools/deploy.sh
#
# It pulls main, rebuilds and swaps the relay in. Nothing runs it on a schedule.
set -euo pipefail

# All of it in a function, which bash reads in full before running, because the merge
# below can rewrite this very file.
main() {
    cd "$(dirname "$0")/.."
    git fetch -q origin main
    git merge -q --ff-only origin/main
    docker compose up -d --build --remove-orphans
    echo "deployed $(git log -1 --format='%h %s')"
}

main "$@"
exit
