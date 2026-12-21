# Final register cleanup for the range profile

`--final-opt` is opt-in and implies `--range-opt`. Existing profiles are unchanged: the range binary keeps digest `d1e20cce…b88f` and every frozen receipt still matches. The new profile runs one more pass, [rb/final35.py](../rb/final35.py), after the last flow sweep.

| Profile | ELF bytes | sha256 |
|---|---:|---|
| `--compact-errors --range-opt` | 8,392 | `d1e20ccedc37100b888cd8b567b6b022b22f544f9a7afd63a4cc52106335b88f` |
| `--compact-errors --final-opt` | 8,224 | `2cf5a1f90ed3d47d88693c83767af9ba07d040f472d33d422eb7f4830f532cdc` |

The pass removes 21 instructions with three rewrites, each guarded by backward liveness:

- `mov rX, imm` followed by a store of rX, with rX dead afterwards, becomes one immediate store.
- `A op= B` followed by `mov B, A` for a commutative op, with A dead afterwards, becomes `B op= A`.
- `mov A, B` with B dead afterwards is a rename. When A's live range from that copy has no other entry, no call, exit or wide constant, and never touches B, the range is renamed to B and the copy is dropped.

The paired leaf and its local helper are byte-identical to the range build, and r1 is never renamed or written. Calls are treated as reading every register.

## Proof

~~~sh
python3 compare/proof34.py --final-opt | cmp - compare/final35-proof.json
python3 compare/proof34.py --range-opt | cmp - compare/range35-proof.json
~~~

All fourteen selectors prove against the new binary under the same assumptions as [RANGE35.md](RANGE35.md). The translation validator in `rb/branches.py` now models immediate stores: the sign-extended constant, truncated to the field, under the same base and field checks as register stores. That widens the trusted checker by one case. A test flips the constant in one immediate store and requires the proof to fail.

## Measurements

Solders 0.29.0 / LiteSVM, both binaries against a Python big-integer oracle, 56,000 fresh cases per seed for seeds 4242, 99 and 350035 (168,000 cases, of which 93,229 accept and 74,771 reject, including boundary values and unknown selectors). Both binaries had 0 mismatches and produced identical result digests on every seed. Mean CU over accepted cases, averaged over the three seeds:

| Operation | Range | Final | Saved |
|---|---:|---:|---:|
| Wallet | 56.668 | 56.197 | 0.471 |
| Claim | 110.270 | 110.270 | 0.000 |
| Swap (input fee) | 191.713 | 189.722 | 1.991 |
| Swap (output fee) | 194.193 | 192.202 | 1.991 |
| Add Liquidity | 260.669 | 259.669 | 1.000 |
| Remove Liquidity | 152.558 | 152.558 | 0.000 |
| Pump Curve | 308.936 | 299.936 | 9.000 |
| Fee Schedule | 156.137 | 154.137 | 2.000 |
| Vesting | 48.008 | 48.008 | 0.000 |
| Vault Coverage | 50.000 | 50.000 | 0.000 |
| Rent Transition | 59.209 | 57.934 | 1.275 |
| Compute Budget | 67.319 | 66.336 | 0.983 |
| Priority Cost | 86.496 | 86.496 | 0.000 |
| Block Fit | 53.602 | 53.012 | 0.590 |
| Equal-weight mean | 128.270 | 126.891 | 1.379 |

No operation is slower in mean or in maximum on any seed.

## Limits

- The inputs come from the Crust generator, not from `compare/full.py`, so the absolute means differ from RANGE35.md. Only the difference between the two binaries was measured. The Rust harness replay and the rejection lane have not been rerun for the new profile.
- Two instructions inside the paired helper are dead: the last remainder correction (`r9 -= r4`, `r8 += r0`) before `r2 += r7; exit`, since the local-call ABI restores r8 and r9. Removing them saves 16 bytes and needs a matching change in `rb/pairproof.py`, so it is left out here.
- The joint replay freeze in `freeze35.json` pins the range binary and is not affected.
