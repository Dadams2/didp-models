#!/usr/bin/env bash
# Script to download all files from the OR-Library “files” directory

DEST_DIR="./orlib_files"
BASE_URL="https://people.brunel.ac.uk/~mastjjb/jeb/orlib/files/"
LISTING_URL="${BASE_URL}"

mkdir -p "$DEST_DIR" || { echo "Failed to create directory $DEST_DIR" >&2; exit 1; }

echo "Fetching directory listing from $LISTING_URL …"
FILENAMES=$(curl -s "$LISTING_URL" \
             | grep 'href="' \
             | sed -E 's/.*href="([^"]+)".*/\1/' \
             | grep -E '\.(txt|gz|zip|dat|dat\.gz)$' \
             | sort -u)

if [ -z "$FILENAMES" ]; then
  echo "No files found in listing. Exiting." >&2
  exit 1
fi

echo "Found $(echo "$FILENAMES" | wc -l) files. Starting download …"

for fname in $FILENAMES; do
  URL="${BASE_URL}${fname}"
  TARGET="${DEST_DIR}/${fname}"
  if [ -f "$TARGET" ]; then
    echo "Skipping existing file: $TARGET"
  else
    echo "Downloading $URL → $TARGET"
    curl -# -f -o "$TARGET" "$URL" || {
      echo "  * ERROR downloading $URL" >&2
    }
  fi
done

echo "Done. Files saved in $DEST_DIR"
