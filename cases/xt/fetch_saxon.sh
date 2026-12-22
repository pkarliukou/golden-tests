#!/bin/sh
# fetch_saxon.sh — Saxon-HE 13.0 on demand (E3: distribution is NOT in the repo).
# Downloads the official Java release zip into ./lib/ next to this script,
# verifies the pinned SHA-256, and unpacks it (jars at lib/*.jar + lib/lib/*.jar).
# Overrides: SAXON_HE_ZIP_URL, SAXON_HE_ZIP_SHA256 (empty = skip verification).
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
LIB="$HERE/lib"
JAR="$LIB/saxon-he-13.0.jar"
URL="${SAXON_HE_ZIP_URL:-https://github.com/Saxonica/Saxon-HE/releases/download/SaxonHE13-0/SaxonHE13-0J.zip}"
SHA256="${SAXON_HE_ZIP_SHA256-4a08ac02d8ea26b769bf14274bef27b3c8bbf2557b20b7e4258d172e99638163}"

if [ -f "$JAR" ]; then
  echo "fetch_saxon: $JAR already present, nothing to do"
  exit 0
fi
command -v unzip >/dev/null 2>&1 || { echo "fetch_saxon: unzip is required" >&2; exit 1; }
if command -v curl >/dev/null 2>&1; then
  DL="curl -fsSL -o"
elif command -v wget >/dev/null 2>&1; then
  DL="wget -q -O"
else
  echo "fetch_saxon: curl or wget is required" >&2; exit 1
fi

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT INT TERM
echo "fetch_saxon: downloading $URL"
$DL "$TMP/saxon.zip" "$URL"

if [ -n "$SHA256" ]; then
  if command -v sha256sum >/dev/null 2>&1; then
    echo "$SHA256  $TMP/saxon.zip" | sha256sum -c - >/dev/null
  elif command -v shasum >/dev/null 2>&1; then
    echo "$SHA256  $TMP/saxon.zip" | shasum -a 256 -c - >/dev/null
  else
    echo "fetch_saxon: no sha256sum/shasum to verify (set SAXON_HE_ZIP_SHA256= to skip)" >&2
    exit 1
  fi
  echo "fetch_saxon: sha256 OK"
fi

mkdir -p "$LIB"
unzip -q -o "$TMP/saxon.zip" -d "$LIB"
[ -f "$JAR" ] || { echo "fetch_saxon: expected $JAR after unpack — archive layout changed?" >&2; exit 1; }
echo "fetch_saxon: installed Saxon-HE 13.0 into $LIB"
