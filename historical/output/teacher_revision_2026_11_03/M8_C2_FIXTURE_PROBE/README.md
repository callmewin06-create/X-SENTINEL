# Two benign arithmetic fixtures: saved evidence

This directory contains the eight original allowlisted benign fixture variants,
their locked manifest and producer/runner source, and the original Wine/Mono
runtime observations. These are arithmetic test programs, not malware samples.
No binary was executed, rebuilt or rescored for this publication update.

`c2_wine_results` records 20 cases under Wine 10.0;
`c2_mono_results` records 20 cases under Mono 6.14.1. Each runtime covers four
variants with five predefined cases. The original input, expected/actual output,
exit status and raw streams are distributed. The two independent base programs
and these runtime cases do not establish general Windows compatibility or
malware-function preservation.

`manifest.json` binds the exact eight binary hashes. `run_functionality.py` is
the original hash-pinned runner; intentional runtime reproduction must use its
explicit controlled-VM acknowledgement. This runner was not invoked during
packaging. `prepare_c2_fixture_probe.py` is the original producer snapshot; use
`historical/research/scripts/prepare_benign_fixtures.py` for the distributed
directory layout and an explicitly new output directory.

`sources/` contains supplied C/C# source and a build script for inspection.
It is not established that compiling those sources in a different environment
produces the historical binaries byte-for-byte. The native-source author comment
and private execution command paths were removed for anonymous review.
`PUBLICATION_PROVENANCE.json` at repository root records original/published hashes
and the narrow changes; runtime measurements and fixture identities are unchanged.

The target-verification report retains the original hash of the separate
`../M8_C2_TARGET_AUDIT_MANIFEST.json`, not the fixture runtime manifest. The
distributed audit manifest is a declared path-only derivative: use the root
publication-binding resolver to check its published hash and original identity
separately. The original recorded audit-manifest SHA256 is preserved. The
attribution scores/arrays are under
`historical/outputs/jstis_revision_2026_11_09/c2_attribution/`; the two saved
classifier checkpoints are included at their recorded historical paths.
