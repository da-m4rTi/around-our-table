#!/bin/sh
set -eu
umask 077
dir="${SECRET_DIR:-$HOME/.config/around-our-table}"
case "$dir" in /*) ;; *) echo "Use an absolute private directory" >&2; exit 1 ;; esac
mkdir -p "$dir"
[ "$(stat -c %u "$dir")" = "$(id -u)" ] && [ "$(stat -c %a "$dir")" = 700 ] || { echo "Use a dedicated private directory with mode 0700" >&2; exit 1; }
for key in django postgres setup; do
    if [ ! -e "$dir/$key" ]; then
        (set -C; openssl rand -hex 48 > "$dir/$key")
        # A non-root container receives each file, never the containing directory.
        chmod 444 "$dir/$key"
    fi
done
printf 'Private files in %s. Retrieve setup locally for first use.\n' "$dir"
