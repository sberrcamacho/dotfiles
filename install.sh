#!/usr/bin/env bash
# Install the repo dotfiles into $HOME (repo -> system).
# Replaced files are backed up to ~/.dotfiles-backup/<date>/.
#
#   ./install.sh            copy files to $HOME (recommended)
#   ./install.sh --link     create per-file symlinks into the repo;
#                           Noctalia state is always copied because Noctalia rewrites it
#   ./install.sh --dry-run  show what it would do without changing anything
set -euo pipefail
cd "$(dirname "$0")"
REPO="$PWD"

LINK=0
DRY=0
for a in "$@"; do
    case "$a" in
        --link) LINK=1 ;;
        --dry-run) DRY=1 ;;
        -h|--help)
            sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'
            exit 0
            ;;
        *) echo "unknown option: $a" >&2; exit 1 ;;
    esac
done

BACKUP="$HOME/.dotfiles-backup/$(date +%Y%m%d-%H%M%S)"
installed=0
backed_up=0

install_entry() {
    local rel="$1"                    # path relative to $HOME
    local src="$REPO/home/$rel"
    local dst="$HOME/$rel"

    [[ -e "$src" || -L "$src" ]] || return 0

    local use_link=$LINK
    case "$rel" in
        .local/state/*) use_link=0 ;;   # Noctalia rewrites these files
    esac

    # Already a correct symlink to the repo: nothing to do.
    if [[ $use_link == 1 && -L "$dst" && "$(readlink "$dst")" == "$src" ]]; then
        return 0
    fi

    if [[ $DRY == 1 ]]; then
        if [[ $use_link == 1 ]]; then
            printf 'link  ~/%s -> %s\n' "$rel" "$src"
        else
            printf 'copy  ~/%s\n' "$rel"
        fi
        return 0
    fi

    if [[ -e "$dst" || -L "$dst" ]]; then
        mkdir -p "$BACKUP/$(dirname "$rel")"
        mv "$dst" "$BACKUP/$rel"
        backed_up=$((backed_up + 1))
    fi

    mkdir -p "$(dirname "$dst")"
    if [[ $use_link == 1 ]]; then
        ln -s "$src" "$dst"
    else
        cp -a "$src" "$dst"
    fi
    installed=$((installed + 1))
}

while IFS= read -r p; do
    [[ -z "$p" || "$p" == \#* ]] && continue
    src="$REPO/home/$p"
    if [[ ! -e "$src" && ! -L "$src" ]]; then
        echo "missing in repo: home/$p" >&2
        continue
    fi

    if [[ -d "$src" && ! -L "$src" ]]; then
        while IFS= read -r -d '' f; do
            rel="${f#"$REPO/home/"}"
            install_entry "$rel"
        done < <(find "$src" \( -type f -o -type l \) -print0)
    else
        install_entry "$p"
    fi
    printf 'OK ~/%s\n' "$p"
done < files.txt

if [[ $DRY == 1 ]]; then
    echo "Dry run finished; nothing was modified."
else
    echo "Installed: $installed files. Backed up: $backed_up."
    [[ $backed_up -gt 0 ]] && echo "Backup of replaced files: $BACKUP"
fi
