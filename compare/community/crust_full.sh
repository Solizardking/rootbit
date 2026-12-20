#!/usr/bin/env bash
# Offline replay. Prepare the three public checkouts and pinned Rust toolchain first.
set -euo pipefail
export LC_ALL=C
repo=$(git rev-parse --show-toplevel)
invocation_dir=$(pwd -P)
crust=$(realpath "${1:?clean Crust checkout}")
oracle=$(realpath "${2:?clean Lean-Rattle checkout}")
mkdir "${3:?new scratch directory}"
out=$(realpath "$3")
# Source revision is v2.9.0; the finance ELF and corpus are the v2.6 baseline.
rb_rev=44fa2cc344d14f4ffebe997105db7319d7735b48
crust_rev=23cb4c63e8771ab72f0831c5abf80c5bfe057e79
oracle_rev=d9db05979dbe443e50ad96aaa45c0f5a1b36365a
check_clean() {
    test "$(git -C "$1" rev-parse HEAD)" = "$2"
    test -z "$(git -C "$1" status --porcelain)"
}
check_clean "$crust" "$crust_rev"
check_clean "$oracle" "$oracle_rev"
mkdir "$out/rootbit"
git -C "$repo" archive "$rb_rev" | tar -x -C "$out/rootbit"
rb="$out/rootbit"
for impl in rootbit crust; do mkdir -p "$out/runs/$impl/bin/rootbit"; done
cd "$rb"
python3.12 compare/full.py "$oracle" > "$out/full.csv"
python3.12 rootbit.py --compact-errors compare/full.root -o "$out/runs/rootbit/bin/rootbit/full.so"
(cd "$crust" && python3.12 -m crustcli compile native/examples/finance_amm.crust --target sbpf-finance-full --out "$out/runs/crust/bin/rootbit/full.so")
(cd "$out" && sha256sum -c "$repo/compare/community/crust_full_inputs.sha256")
target_dir="${CARGO_TARGET_DIR:-$out/target}"
case "$target_dir" in
    /*) ;;
    *) target_dir="$invocation_dir/$target_dir" ;;
esac
export CARGO_TARGET_DIR="$target_dir"
rustc --version | grep -q "^rustc 1\.100\.1 "
cargo build --offline --locked --release --manifest-path suite/harness/Cargo.toml --bin decisions
for impl in rootbit crust; do
  cp "$out/full.csv" "$out/runs/$impl/"
  (cd "$out/runs/$impl" && "$CARGO_TARGET_DIR/release/decisions" --full rootbit >cases.csv)
done
python3.12 "$repo/compare/community/crust_full_report.py" "$out" > "$out/receipt.json"
cmp "$repo/compare/community/crust_full_receipt.json" "$out/receipt.json"
