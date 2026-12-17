#!/bin/sh
set -eu
# Keep POSIX sh compatibility on shells that do not support pipefail.
# shellcheck disable=SC3040
if (set -o pipefail) 2>/dev/null; then
    # shellcheck disable=SC3040
    set -o pipefail
fi

die() {
    printf 'install.sh: %s\n' "$*" >&2
    exit 1
}

case ${HOME:-} in
    /*) ;;
    *) die 'HOME must be set to an absolute directory path.' ;;
esac
destination=${HOME%/}/.dotfiles

if [ -e "$destination" ] || [ -L "$destination" ]; then
    die "destination already exists: $destination"
fi

for tool in git make; do
    command -v "$tool" >/dev/null 2>&1 || die "required command not found: $tool"
done

git clone --depth 1 -- https://github.com/conao3/dotfiles.git "$destination"
CDPATH='' cd -P "$destination"
make
