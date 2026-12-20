# Crust · full 14-operation community replay

Follow-up to the eight-operation [community comparison](README.md). This
adds one Crust ELF covering all fourteen finance operations. Thanks to the
Rootbit maintainers for making the harness and inputs reproducible.

| Artifact | Whole ELF | Mean CU | Lower-CU cases |
|---|---:|---:|---:|
| Rootbit 2.6 | 10,304 B | 232.7814 | 1 |
| Crust (#83) | 10,184 B | 154.4002 | 139,999 |

No ties. Rootbit's one win is Remove Liquidity, by 1 CU. Both artifacts
matched the output oracle on every one of 140,000 accepted cases.
The Rootbit checkout pinned by the runner, `44fa2cc344d14f4ffebe997105db7319d7735b48`, is a **v2.9.0 source revision**, not the v2.6.0 tag. “Rootbit 2.6” in the table names the benchmark baseline: maintainer SrMessiSOL [independently reported](https://github.com/SrMessiSOL/rootbit/pull/5#issuecomment-7896210395) that rebuilding **v2.6.0** yields the same finance ELF bytes and corpus manifest. This is not the earlier 2.5 sweep.
The Crust binary uses fixed lowerings; this does not establish all-input
equivalence, comparable rejection behavior, or a formal proof. The
leaderboard and original community replay are unchanged.

## Reproduce

Use Python 3.12, Rust 1.100.1, and isolated checkouts without credentials.
With those tools and Cargo.lock dependencies already cached, the replay
runs locally. If needed, prefetch with the pinned Rootbit checkout’s
`cargo +1.100.1 fetch --locked --manifest-path suite/harness/Cargo.toml`.

```sh
git checkout clawd/crust-full-community-replay
git -C /path/to/Crust checkout 23cb4c63e8771ab72f0831c5abf80c5bfe057e79
git -C /path/to/lean-rattle checkout d9db05979dbe443e50ad96aaa45c0f5a1b36365a
bash compare/community/crust_full.sh /path/to/Crust /path/to/lean-rattle /tmp/new-crust-full-replay
```

The script archives the exact Rootbit source revision above, uses the same
`decisions --full rootbit` slot in two scratch directories, and checks
the corpus and ELF hashes before running either artifact. No Crust
source or binary is redistributed. The output includes raw CSVs and a
[receipt](crust_full_receipt.json) pinned to their hashes.

## Independent review

See the [independent review guide and optional upgrades](CRUST-INDEPENDENT-REVIEW.md).
