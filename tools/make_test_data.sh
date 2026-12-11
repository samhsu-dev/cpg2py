#!/bin/sh
# Regenerate the Joern 4 test samples of tests/data from tests/data/tiny-src:
#   tests/data/tiny-fg.bin                 flatgraph file (joern-parse)
#   tests/data/tiny-exp/neo4jcsv/          joern-export --format neo4jcsv
#   tests/data/tiny-exp/graphml/export.xml joern-export --format graphml
#   tests/data/tiny-exp/graphson/export.json joern-export --format graphson
#
# Usage: JOERN=<joern-cli folder of Joern 4.0.655> tools/make_test_data.sh
#
# The source is copied to a fixed folder under /tmp first, so that the
# META_DATA ROOT property of the samples names no developer folder.
set -eu

: "${JOERN:?set JOERN to the joern-cli folder of Joern 4.0.655}"
root=$(cd "$(dirname "$0")/.." && pwd)
data="$root/tests/data"
work=/tmp/cpg2py-tiny

rm -rf "$work"
mkdir -p "$work"
trap 'rm -rf "$work"' EXIT

# The Joern launch scripts call greadlink on macOS; readlink -f of
# macOS 12.3 and later does the same.
if [ "$(uname -s)" = Darwin ] && ! command -v greadlink >/dev/null 2>&1; then
    mkdir "$work/bin"
    printf '#!/bin/sh\nexec readlink "$@"\n' >"$work/bin/greadlink"
    chmod +x "$work/bin/greadlink"
    PATH="$work/bin:$PATH"
    export PATH
fi

cp -R "$data/tiny-src" "$work/tiny-src"
(cd "$work" && "$JOERN/joern-parse" --language php -o cpg.bin tiny-src)
cp "$work/cpg.bin" "$data/tiny-fg.bin"

rm -rf "$data/tiny-exp"
mkdir -p "$data/tiny-exp"
for fmt in neo4jcsv graphml graphson; do
    "$JOERN/joern-export" --repr all --format "$fmt" \
        -o "$data/tiny-exp/$fmt" "$data/tiny-fg.bin"
done
