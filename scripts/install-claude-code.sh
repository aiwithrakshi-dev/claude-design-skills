#!/usr/bin/env bash
# Install website-dev-skills into Claude Code (macOS / Linux / WSL).
#   bash scripts/install-claude-code.sh          -> installs every plugin (the ALL list below)
#   bash scripts/install-claude-code.sh gsap ui-polish   -> installs only those
set -euo pipefail
REPO="aiwithrakshi-dev/claude-design-skills"
MARKET="aiwithrakshi"
ALL="design-taste emil-motion gsap framer-motion motion-design ui-polish interface-guidelines ux-product oil-ui stageshow dimensional-drawing frontend-slides mengto-collection 21st shadcn-mcp"

if ! command -v claude >/dev/null 2>&1; then
  echo "Claude Code is not installed. Install it first: https://code.claude.com/docs" >&2
  exit 1
fi

# Accept "gsap" as well as the full name "website-dev-gsap", and check every name before anything is installed.
PICK=""
for p in ${*:-$ALL}; do
  p="${p#website-dev-}"
  case " $ALL " in
    *" $p "*) PICK="$PICK $p" ;;
    *)
      echo "Unknown plugin: $p" >&2
      echo "Usage: bash scripts/install-claude-code.sh [plugin ...]   (no names installs all)" >&2
      echo "Plugins: $ALL" >&2
      exit 1 ;;
  esac
done

echo "Adding the marketplace $REPO ..."
claude plugin marketplace add "$REPO" || claude plugin marketplace update "$MARKET" || {
  echo "Could not add or update the marketplace $REPO, so nothing was installed." >&2
  exit 1
}

for p in $PICK; do
  echo "Installing website-dev-$p ..."
  claude plugin install "website-dev-$p@$MARKET" || {
    echo "Could not install website-dev-$p (the message above says why). Plugins before it are installed; fix this and run the script again." >&2
    exit 1
  }
done
echo "Done. Start a new Claude Code session (or run /reload-plugins) to use the skills."
