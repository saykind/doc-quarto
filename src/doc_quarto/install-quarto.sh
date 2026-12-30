#!/usr/bin/env bash
# Install the pinned Quarto, on a CI runner or a clean machine. The one place
# its version is set; change it here to move to a newer one.
#
# From Quarto's GitHub releases. It is linked in beside uv, which is on the
# PATH. Does nothing when the quarto on the PATH already is that version.
set -euo pipefail

VERSION=1.10.18
DIR="$HOME/.local/quarto-$VERSION"

if [ "$(quarto --version 2>/dev/null)" = "$VERSION" ]; then
  echo "Quarto $VERSION is already installed ($(command -v quarto))"
  exit 0
fi

case "$(uname -s)-$(uname -m)" in
  Darwin-*) TARBALL=macos STRIP=0 ;;
  Linux-x86_64) TARBALL=linux-amd64 STRIP=1 ;;
  Linux-aarch64) TARBALL=linux-arm64 STRIP=1 ;;
  *) echo "error: no Quarto $VERSION build for $(uname -s) $(uname -m)" >&2; exit 1 ;;
esac

mkdir -p "$DIR"
curl -sSfL "https://github.com/quarto-dev/quarto-cli/releases/download/v$VERSION/quarto-$VERSION-$TARBALL.tar.gz" \
  | tar -xz -C "$DIR" --strip-components=$STRIP
ln -sf "$DIR/bin/quarto" "$(dirname "$(command -v uv)")/quarto"
quarto --version
