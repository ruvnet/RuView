# Dependency compatibility patch

Source: crates.io `wasmtime-internal-cache` 36.0.25.
Published archive SHA-256: `c0d3f33a9b116e8163736bccd8f62d8da5944d2633044d47deabaf05a1aad90d` (verified against the crates.io index checksum in `Cargo.lock`).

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

Moved from 36.0.24 on 2026-12-19 so that Wasmtime could take the 36.0.25
patch release, which fixes the two Wasmtime advisories published on
2026-12-17 (RUSTSEC-2026-0691 and RUSTSEC-2026-0693). The executable source,
tests and license are byte-identical between 36.0.24 and 36.0.25 (checked
with `diff -r` against both downloaded archives); only the version line of
the manifest differs from the previous copy.
