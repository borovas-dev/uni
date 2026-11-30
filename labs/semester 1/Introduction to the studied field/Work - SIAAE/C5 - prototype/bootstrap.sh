#!/usr/bin/env bash
# One-line installer for macOS / Linux:
#   curl -fsSL "https://raw.githubusercontent.com/borovas-dev/uni/master/labs/semester%201/Introduction%20to%20the%20studied%20field/Work%20-%20SIAAE/C5%20-%20prototype/bootstrap.sh" | bash
# Downloads the latest C5 prototype to ~/siaae-c5 (override with C5_HOME=...), keeps your data/ on update,
# and runs install.sh. Requires: curl, tar, Python >= 3.10.
set -euo pipefail
REPO="borovas-dev/uni"; BRANCH="${C5_BRANCH:-master}"
SUBDIR="labs/semester 1/Introduction to the studied field/Work - SIAAE/C5 - prototype"
TARGET="${C5_HOME:-$HOME/siaae-c5}"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

echo ">> Downloading C5 prototype ($REPO@$BRANCH) ..."
curl -fsSL "https://codeload.github.com/$REPO/tar.gz/refs/heads/$BRANCH" -o "$TMP/src.tgz"
TOP="${REPO#*/}-${BRANCH//\//-}"   # GitHub archives unpack to <repo>-<branch>
tar -xzf "$TMP/src.tgz" -C "$TMP" "$TOP/$SUBDIR"
SRC="$TMP/$TOP/$SUBDIR"

mkdir -p "$TARGET"
if [ -d "$TARGET/data" ]; then
  echo ">> Existing installation found – updating code, keeping your data/ folder."
  mv "$TARGET/data" "$TMP/keep_data"
fi
cp -R "$SRC/." "$TARGET/"
if [ -d "$TMP/keep_data" ]; then rm -rf "$TARGET/data"; mv "$TMP/keep_data" "$TARGET/data"; fi

bash "$TARGET/install.sh"

# Optional global command
if [ -d "$HOME/.local/bin" ] && echo ":$PATH:" | grep -q ":$HOME/.local/bin:"; then
  printf '#!/usr/bin/env bash\nexec "%s/c5" "$@"\n' "$TARGET" > "$HOME/.local/bin/c5"
  chmod +x "$HOME/.local/bin/c5"
  echo ">> 'c5' is now available from any terminal (c5 gui, c5 --help)."
else
  echo ">> Installed in $TARGET  →  run:  \"$TARGET/c5\" gui"
fi
