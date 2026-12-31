#!/bin/sh
# Compiles the page reader (and the test document maker). Writes only inside this folder.
set -e
cd "$(dirname "$0")"
mkdir -p bin .build Inbox
trap 'rm -rf .build' EXIT
export TMPDIR="$PWD/.build"
swiftc -O -module-cache-path .build/cache src/pagetool.swift -o bin/pagetool
swiftc -O -module-cache-path .build/cache tests/makedoc.swift -o bin/makedoc
# Apple's text reader keeps a compiled copy of its own model. Make it here once, from a made-up page, so
# that live runs need no file writes. Rerun build.sh after a macOS update.
rm -rf .ocr-cache; mkdir .ocr-cache
printf '{"format":"png","pages":[[{"t":"Warm up","s":20}]]}' | bin/makedoc |
  env -i HOME="$PWD/.ocr-cache" CFFIXED_USER_HOME="$PWD/.ocr-cache" TMPDIR="$PWD/.ocr-cache" PATH=/usr/bin \
  sandbox-exec -p "(version 1)(allow default)(deny network*)(deny file-write*)(allow file-write* (subpath \"$PWD/.ocr-cache\"))" \
  bin/pagetool png 3 1568 50000000 >/dev/null
echo built
