# Dependency compatibility patch

Source: crates.io `wasmtime-internal-cache` 36.0.24.
Published archive SHA-256: `42b07ff99a0f031b093f3c5932f23054d3b530d84afbcca8fa51d227a9035580` (verified against the crates.io index checksum in `Cargo.lock`).

Executable source, tests, fixtures and licenses are byte-for-byte upstream.
Only the normalized Cargo.toml dependency requirement changes:
`zstd` from `0.13.0` to `0.14.3`, retaining the upstream feature selection.
Registry bookkeeping, the nested lockfile, the unconsumed original manifest
and upstream CI files are omitted. No advisory suppression is added.

This preserves the parent API while selecting the patched registry dependency.
Remove this override when a compatible parent release includes the fixed dependency.

History: moved from 36.0.21 on 2026-12-04 so that Wasmtime could take the
36.0.24 patch release, which fixes the nine Wasmtime advisories published
that day (RUSTSEC-2026-0633/0634/0637/0638/0639/0640/0642/0646/0648).
The executable source, tests and license are byte-identical between 36.0.21
and 36.0.24 (checked with `diff -r` against the downloaded archive); only the
version line of the manifest differs from the previous copy.
