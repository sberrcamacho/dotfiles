#!/usr/bin/env bash
# Copy the current system configuration into the repo (system -> repo).
# Usage: ./sync.sh and then review `git status` / `git diff` before committing.
set -euo pipefail
cd "$(dirname "$0")"

command -v rsync >/dev/null || { echo "missing rsync" >&2; exit 1; }

# Security exclusions: never copy secrets or junk into the repo.
COMMON_EXCLUDES=(
    --exclude 'service.json'
    --exclude '.env'
    --exclude '.env.*'
    --exclude '*.pem'
    --exclude '*.key'
    --exclude '*.crt'
    --exclude 'id_rsa*'
    --exclude 'id_ed25519*'
    --exclude '__pycache__/'
    --exclude '*.pyc'
    --exclude '*.swp'
    --exclude '*.swo'
    --exclude '*~'
    --exclude '.DS_Store'
    --exclude '*.bak'
    --exclude '*.bak*'
    --exclude '*.backup'
)

while IFS= read -r p; do
    [[ -z "$p" || "$p" == \#* ]] && continue
    src="$HOME/$p"
    [[ -e "$src" || -L "$src" ]] || { echo "missing: ~/$p" >&2; continue; }
    mkdir -p "home/$(dirname "$p")"
    extra_excludes=()
    case "$p" in
        .config/umbriel) extra_excludes+=(--exclude 'noctalia.toml') ;;
    esac
    if [[ -d "$src" && ! -L "$src" ]]; then
        mkdir -p "home/$p"
        rsync -a --delete "${COMMON_EXCLUDES[@]}" "${extra_excludes[@]}" "$src/" "home/$p/"
    else
        rsync -a "${COMMON_EXCLUDES[@]}" "${extra_excludes[@]}" "$src" "home/$p"
    fi
    echo "OK ~/$p"
done < files.txt

# Final cleanup of files that must never be versioned.
rm -f home/.config/umbriel/noctalia.toml home/.config/opencode/service.json
find home -type d -name __pycache__ -prune -exec rm -rf {} +

echo "Done. Review: git status && git diff"
