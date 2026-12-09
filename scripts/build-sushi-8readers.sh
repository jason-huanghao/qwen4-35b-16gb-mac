#!/bin/zsh
# Build sushi 1.9.2 from source with one change: SUSHI_FILL_WORKERS sets how many threads read experts from the SSD
# (the release hard-codes 4). Needs the Xcode command-line tools and about 2 GB of disk; takes about 5 minutes.
#   DEST=~/src/sushi (default); serve-qwen4-4bpw.sh then uses $DEST/zig-out/bin/sushi with 8 readers.
set -e
DEST=${DEST:-$HOME/src/sushi}
PATCH=${0:a:h}/../patches/sushi-1.9.2-fill-workers.patch
git clone --branch v1.9.2 --depth 1 https://github.com/beamivalice/sushi "$DEST"
cd "$DEST"
git submodule update --init --depth 1
git apply "$PATCH"
./scripts/fetch-zig.sh
./scripts/build-mlx.sh
./compile.sh
./zig-out/bin/sushi --version
