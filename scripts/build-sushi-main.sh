#!/bin/zsh
# Build sushi from its main branch, pinned to the commit measured here (59c28a5, 1.9.3-dev2). It already has
# 8 SSD readers (PR #763) and newer Qwen4 kernels: on the author's M6 16 GB, about +6% decode and +2-3% prefill
# over 1.9.2 with 8 readers, same tool and code scores. Not needed once Homebrew's sushi is 1.9.3 or newer.
# Needs Xcode with its Metal toolchain and about 2 GB of disk; takes about 5 minutes. No patch is applied.
#   DEST=~/src/sushi-main (default); serve-qwen4-4bpw.sh then uses $DEST/zig-out/bin/sushi.
#   REF=<commit or tag> builds another revision.
set -e
xcrun -sdk macosx metal --version >/dev/null 2>&1 || {
  echo "The Metal compiler is missing. It comes with Xcode, not with the command-line tools alone:" >&2
  echo "install Xcode, then run: xcodebuild -downloadComponent MetalToolchain" >&2
  exit 1
}
DEST=${DEST:-$HOME/src/sushi-main}
REF=${REF:-59c28a5}
git clone https://github.com/beamivalice/sushi "$DEST"
cd "$DEST"
git checkout --quiet "$REF"
./scripts/fetch-zig.sh
# sushi 2.0 dropped MLX, and with it the submodules and this step.
if [[ -f scripts/build-mlx.sh ]]; then
  git submodule update --init --depth 1
  ./scripts/build-mlx.sh
fi
./compile.sh
./zig-out/bin/sushi --version
