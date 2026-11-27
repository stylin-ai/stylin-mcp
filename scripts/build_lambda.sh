#!/usr/bin/env bash
# Build the Lambda zip (arm64, Python 3.12) and, given a bucket, upload it.
#
#   scripts/build_lambda.sh                 # build dist/stylin-mcp-<sha>.zip only
#   scripts/build_lambda.sh <bucket>        # build and upload; prints the S3 key
#
# Dependencies are fetched as manylinux arm64 wheels, so this works from a Mac.
set -euo pipefail

cd "$(dirname "$0")/.."
SHA="$(git rev-parse --short HEAD 2>/dev/null || echo dev)"
NAME="stylin-mcp-${SHA}.zip"
BUILD="$(mktemp -d)"
trap 'rm -rf "$BUILD"' EXIT

python3.12 -m pip install --quiet \
  --platform manylinux2014_aarch64 --implementation cp --python-version 3.12 \
  --only-binary=:all: --target "$BUILD" .

mkdir -p dist
rm -f "dist/$NAME"
(cd "$BUILD" && zip -qr "$OLDPWD/dist/$NAME" . -x '*__pycache__*' '*.dist-info/RECORD')
echo "built dist/$NAME ($(du -h "dist/$NAME" | cut -f1))"

if [[ $# -ge 1 ]]; then
  KEY="stylin-mcp/$NAME"
  aws s3 cp --region eu-north-1 "dist/$NAME" "s3://$1/$KEY" >/dev/null
  echo "uploaded s3://$1/$KEY"
  echo "CodeKey=$KEY"
fi
