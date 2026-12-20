# Independent review: Rootbit × Crust

This is an invitation to reproduce the comparison, not an audit finding,
endorsement, or leaderboard change. No access to a private repository,
wallet, E2B account, or operator credential is needed.

## Reproduce the finance comparison

Use the **Reproduce** instructions in [CRUST-FULL.md](CRUST-FULL.md). In a
reviewer-controlled disposable VM, fetch the pinned public source, review
the replay script, install the pinned toolchains and cache the locked Cargo
dependencies. Then disable network access and run the comparison against the
same accepted corpus and unmodified harness. Keep host wallets, API tokens,
production config and repository write credentials out of the VM.

Check both ELF hashes and the corpus hash against
[the manifest](crust_full_inputs.sha256). Compare the independently produced
receipt with [the recorded receipt](crust_full_receipt.json). Record the
source revisions, toolchain, host, hashes, mismatches, wins, ties and losses.
The accepted-corpus lane does not establish rejection parity or universal
equivalence. Rootbit wins one case by one CU; retain it in the report.

## Independently review Crust

If the maintainers are interested in a separate proof review, start at
[Crust review revision 2345bcd](https://github.com/Solizardking/Crust/tree/2345bcda58620082a3b9cd96cdd43a7cbfd4ac36).
The [offline practice lab](https://github.com/Solizardking/Crust/tree/2345bcda58620082a3b9cd96cdd43a7cbfd4ac36/examples/solana-practice)
replays a 3,312-byte native CTC1 lifecycle. The separate Lean certificate
checks the exact 880-byte CTC1 transfer artifact under a scoped instruction
model, not the finance ELF, full lifecycle, on-chain deployment, or loader.
After installing the pinned Lean and replay dependencies, build and check
the transfer artifact from the Crust repository root:

```sh
OUT=$(mktemp -d)
python3 -m crustcli compile stdlib/token.crust --target sbpf-token --out "$OUT/transfer.so"
bash native/check_ctc1_certificate.sh stdlib/token.crust "$OUT/transfer.so" "$OUT/proof"
```

The transfer ELF digest should be
`3dcd429c04de41885be6747ee3b79aa0c55a5a2dd14e0aae2d3753dea1f20793`.
Record the actual statement, trusted assumptions, toolchain and result; don't
treat a digest match alone as a proof. Keep suspected security findings,
raw logs with sensitive information and any private material out of the
public PR. For Crust, follow its [private reporting policy](https://github.com/Solizardking/Crust/blob/2345bcda58620082a3b9cd96cdd43a7cbfd4ac36/SECURITY.md).
Agree on disclosure and attribution before publishing findings.

## Optional upgrades we can work on together

1. **Portable replay.** The script now resolves a relative Cargo target
   directory against the invocation directory. Next, pin container and
   toolchain digests in a shared offline runner, with an opt-in CI lane.
2. **Receipts a second team can verify.** Record source, corpus, oracle and
   ELF digests, runner version, exact commands and raw-output digests.
   Keep accepted and rejected cases separate; only compare matching
   guard and state-update semantics.
3. **Maintainer-selected held-out inputs.** Select the host and seeds up
   front. Keep all ties, losses and mismatches. Preserve the existing
   leaderboard and require maintainer agreement before changing metrics.
4. **One exact-artifact proof pilot.** Select a small operation and agree on
   an independent spec, the bytecode it covers and the trust boundary.
   Report test agreement and proof evidence as distinct results.

Would you be up for choosing the first lane? We can start with just the
joint replay and keep the proof review optional.
