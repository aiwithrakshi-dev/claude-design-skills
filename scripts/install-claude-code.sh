#!/usr/bin/env bash
# Install website-dev-skills into Claude Code (macOS / Linux / WSL).
#   bash scripts/install-claude-code.sh          -> installs every plugin (the ALL list below)
#   bash scripts/install-claude-code.sh gsap ui-polish   -> installs only those
#   bash scripts/install-claude-code.sh --help   -> prints the usage and the plugin names
set -euo pipefail
REPO="aiwithrakshi-dev/claude-design-skills"
MARKET="aiwithrakshi"
ALL="design-taste emil-motion gsap framer-motion motion-design ui-polish interface-guidelines ux-product oil-ui stageshow dimensional-drawing frontend-slides mengto-collection 21st shadcn-mcp"

usage() {
  echo "Usage: bash scripts/install-claude-code.sh [plugin ...]   (no names installs all)"
  echo "Plugins: $ALL"
}

# --help works without Claude Code installed (and is not mistaken for a plugin name below).
for a in "$@"; do
  case "$a" in -h|--help) usage; exit 0 ;; esac
done

if ! command -v claude >/dev/null 2>&1; then
  echo "Claude Code is not installed. Install it first: https://code.claude.com/docs" >&2
  exit 1
fi

# `install-claude-code.sh "$PLUGIN"` with PLUGIN unset used to install every plugin: only no arguments at all means that. An empty
# name among good ones (`gsap "$PLUGIN"`) used to be dropped without a word, installing the others: any empty name is an error.
for a in "$@"; do
  if [ -z "${a//[[:space:]]/}" ]; then
    echo "A plugin name given is empty, so nothing was installed." >&2
    usage >&2
    exit 1
  fi
done

# Accept "gsap" as well as the full name "website-dev-gsap", and check every name before anything is installed.
# A name given twice is installed once, and set -f stops a name such as '*' from expanding to the files in this folder.
PICK=""
set -f
for given in ${*:-$ALL}; do
  p="${given#website-dev-}"
  case " $ALL " in
    *" $p "*) case "$PICK " in *" $p "*) ;; *) PICK="$PICK $p" ;; esac ;;
    *)
      echo "Unknown plugin: $given" >&2   # as typed, not with website-dev- cut off
      usage >&2
      exit 1 ;;
  esac
done

echo "Adding the marketplace $REPO ..."
# `marketplace add` exits 0 without fetching anything when the marketplace is already added (Claude Code 2.1.358 says "already on
# disk"), so the update is a step of its own: after `add || update` it never ran and a marketplace added on an earlier day was never
# refreshed. A failed add is not the end by itself (the update below says whether the marketplace is there), and the update also
# refreshes a marketplace that was just added, which costs one more fetch.
claude plugin marketplace add "$REPO" || true
claude plugin marketplace update "$MARKET" || {
  echo "Could not add or update the marketplace $REPO, so nothing was installed." >&2
  exit 1
}

done_count=0
for p in $PICK; do
  echo "Installing website-dev-$p ..."
  claude plugin install "website-dev-$p@$MARKET" || {
    # "before it" is only true when something came before it
    if [ "$done_count" -gt 0 ]; then state="Plugins before it are installed"; else state="Nothing was installed"; fi
    echo "Could not install website-dev-$p (the message above says why). $state; fix this and run the script again." >&2
    exit 1
  }
  done_count=$((done_count + 1))
done
echo "Done. Start a new Claude Code session (or run /reload-plugins) to use the skills."
