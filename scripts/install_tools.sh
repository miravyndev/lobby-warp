#!/usr/bin/env bash
# Install the pinned CLI tools the pipeline needs into ./bin, verifying each
# download against a SHA-256 digest.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$ROOT/bin"
mkdir -p "$BIN"

SING_BOX_VERSION="1.14.10"
SING_BOX_SHA256="735c69efe07748af75f29ab5cb6c75b233980cc8591cb8439b037e2d1d1d00ef"
SING_BOX_URL="https://github.com/SagerNet/sing-box/releases/download/v${SING_BOX_VERSION}/sing-box-${SING_BOX_VERSION}-linux-amd64.tar.gz"

WGCF_VERSION="2.3.1"
WGCF_SHA256="4fb7a136aa470ece11d17949c7db07b040ec9c604742dc8680bcf1889f85d0c8"
WGCF_URL="https://github.com/ViRb3/wgcf/releases/download/v${WGCF_VERSION}/wgcf_${WGCF_VERSION}_linux_amd64"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "==> sing-box ${SING_BOX_VERSION}"
curl -fsSL --retry 3 -o "$TMP/sing-box.tar.gz" "$SING_BOX_URL"
echo "${SING_BOX_SHA256}  ${TMP}/sing-box.tar.gz" | sha256sum -c -
tar -xzf "$TMP/sing-box.tar.gz" -C "$TMP"
install -m 755 "$TMP/sing-box-${SING_BOX_VERSION}-linux-amd64/sing-box" "$BIN/sing-box"

echo "==> wgcf ${WGCF_VERSION}"
curl -fsSL --retry 3 -o "$TMP/wgcf" "$WGCF_URL"
echo "${WGCF_SHA256}  ${TMP}/wgcf" | sha256sum -c -
install -m 755 "$TMP/wgcf" "$BIN/wgcf"

echo "==> installed"
"$BIN/sing-box" version | head -n 2
"$BIN/wgcf" --help | head -n 2
