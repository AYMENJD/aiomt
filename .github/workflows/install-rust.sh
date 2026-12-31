#!/usr/bin/env bash
set -euo pipefail
toolchain="$(sed -n 's/^channel = "\([^"]*\)"/\1/p' aiomt/rust/rust-toolchain.toml)"
if ! command -v rustup >/dev/null; then
  curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain none
fi
export PATH="${CARGO_HOME:-$HOME/.cargo}/bin:$PATH"
rustup toolchain install "$toolchain" --profile minimal
rustup default "$toolchain"
rustc --version
