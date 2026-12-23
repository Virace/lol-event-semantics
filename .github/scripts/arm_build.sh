#!/usr/bin/env bash
set -euo pipefail
shopt -s nullglob
[[ "$(uname -m)" == arm64 && "$(git rev-parse HEAD)" == "$WORKFLOW_SHA" ]]
[[ "$RELEASE_SHA" =~ ^[0-9a-f]{40}$ ]]
root="$PWD"
export PATH="$HOME/.cargo/bin:$PATH"
export UV_PYTHON_PREFERENCE=only-managed
if ! command -v uv >/dev/null || [[ "$(uv --version)" != "uv 0.13.17"* ]]; then
  python3 -m venv .ci-uv
  .ci-uv/bin/python -m pip install --disable-pip-version-check uv==0.13.17
  export PATH="$root/.ci-uv/bin:$PATH"
fi
[[ "$(git rev-parse HEAD)" == "$RELEASE_SHA" ]]
if ! command -v cargo >/dev/null; then
  curl -fsSL --retry 2 -o rustup-init \
    https://static.rust-lang.org/rustup/archive/1.29.4/aarch64-apple-darwin/rustup-init
  echo "217d1f3386b158fa54c14e234bf59b060abfb955d511e2603e94ace0467796f8  rustup-init" | shasum -a 256 -c -
  chmod +x rustup-init
  ./rustup-init -y --profile minimal --no-modify-path --default-toolchain 1.99.1
fi
rustc -vV
cargo --version


uv run --no-project --python 3.15 --with maturin==1.17.0 \
  maturin build --manifest-path core/python/Cargo.toml --locked --release --out dist
wheels=(dist/lol_audio_event_semantics-"$RELEASE_VERSION"-cp310-abi3-macosx_*_arm64.whl)
[[ ${#wheels[@]} == 1 ]]
for py in 3.10 3.15; do
  uv run --no-project --isolated --python "$py" --with "./${wheels[0]}" \
    python -I -B core/tests/verify.py --python-only
done

# 两种构建机交回完全相同的归档结构，统一由 GitHub 核对。
cd dist
files=(*.whl)
[[ ${#files[@]} == 1 ]]
git rev-parse HEAD > source-commit.txt
shasum -a 256 "${files[@]}" > SHA256SUMS
zip -q -0 "$root/macos-arm-release.zip" "${files[@]}" source-commit.txt SHA256SUMS
