# History map: revisions before the 2026-11-12 rewrite

`main` was force-updated once, first seen on 2026-11-12, to remove personal filesystem paths
from the retained PHREEQC fixture outputs and benchmark records (the aim of
[#236](https://github.com/rafatahmed/Flahax/pull/236)). Commits up to 2026-09-27 ("Connect
catalogue doses to mixed equilibrium") keep their IDs; every later commit received a new one. This page says what changed, what did not, and maps the revisions the
documentation cites by their old ID to their counterpart in `main`.

## What changed and what did not

- **Changed:** the commit IDs; the personal paths in 93 to 117 retained files per release
  (a `Database file:` line that named a temporary folder under the user's profile now names `reference/merged.dat`);
  and the SHA-256 manifests of those files, which follow from the new content. Nothing else
  differs between an old release commit and its counterpart: every changed line (159, 177, 177,
  886 and 886 for 0.3.0, 0.3.1, 0.4.0, 0.5.0 and 0.6.0) is either a path or one of those hashes.
- **Not changed:** the source code, the tests, the documentation text, and every number the
  releases report. The published distributions (PyPI 0.3.0 to 0.6.0) and the archived releases
  were built from the old commits and stay as released; any retained fixture output they
  contain is the old version.
- **Tags:** the remote tags `v0.3.0` to `v0.6.0` were moved to the new commits, and all of them
  are in `main`. `v0.1.0`, `v0.2.0`, `v0.7.0` and `v0.7.1` were not affected.

## If your clone is older than 2026-11-12

Your tags still name the old commits, so Git reports them as outside `main`. Refresh them (this
changes tags in your clone only, not any file you have changed):

```powershell
git fetch origin --tags --force
```

## Release tags

| Tag | Old commit | Commit in `main` | Date | Files that differ |
|---|---|---|---|---|
| v0.3.0 | `96ce35ce1` | `88dd7355b` | 2026-09-27 | 93 |
| v0.3.1 | `586eddb88` | `7deb80721` | 2026-10-17 | 107 |
| v0.4.0 | `3610a59a3` | `cf11fa534` | 2026-10-17 | 107 |
| v0.5.0 | `692108b7a` | `38bdbfb15` | 2026-10-21 | 117 |
| v0.6.0 | `03e03ef69` | `2b5706e1d` | 2026-10-24 | 117 |

## Revisions cited in the documentation

The release evidence and the benchmark and comparison records cite revisions by their old ID.
Each is matched to the commit in `main` with the same author date and subject. Revisions of other
projects that the competitor comparison cites (for example the optimiser's own commits) are not
FlahaX commits and are not listed.

| Old revision | In `main` | Date | Subject | Cited in |
|---|---|---|---|---|
| `20c41c43f` | `6efe05a03` | 2026-09-27 | Complete coupled chemistry and PHREEQC acceptance evidence | implementation-roadmap.md |
| `25bfcb397` | `f034d1851` | 2026-09-27 | Merge pull request #4 from rafatahmed/codex/package-verification-deliv | release-readiness.md |
| `33febd41e` | `dee8413ed` | 2026-09-27 | Merge pull request #2 from rafatahmed/p2p3-chemistry-completion | release-evidence.md |
| `96ce35ce1` | `88dd7355b` | 2026-09-27 | Authorize 0.3.0 publication using verified local evidence | 0.3.0.md, release-readiness.md |
| `00d855a7e` | `17569412e` | 2026-10-17 | Merge pull request #15 from rafatahmed/feature/measured-ph-water | release-evidence.md, release-readiness.md |
| `122a94288` | `9034c4aef` | 2026-10-17 | Reframe README for PyPI, harden git config, mark 0.3.1 released | release-evidence.md |
| `2e257d534` | `d092f67d9` | 2026-10-17 | Merge pull request #7 from rafatahmed/release/0.3.1-documentation | development-roadmap.md, release-evidence.md |
| `3610a59a3` | `cf11fa534` | 2026-10-17 | Merge pull request #18 from rafatahmed/release/0.4.0-final | release-evidence.md, release-readiness.md |
| `586eddb88` | `7deb80721` | 2026-10-17 | Merge pull request #10 from rafatahmed/release/0.3.1-publish | publishing.md, release-evidence.md |
| `7d4ef1532` | `b0c493b43` | 2026-10-17 | Exclude the YaraVita guide from Git and the sdist; update 0.3.1 status | release-evidence.md |
| `6373d2345` | `65a491b77` | 2026-10-20 | fix: use supported ASV existing-environment command | benchmark-results-windows.md, benchmark-results.md |
| `4dffdf864` | `8bc47232e` | 2026-10-21 | Merge pull request #65 from rafatahmed/fix/asv-discovery | benchmark-results.md |
| `61dda094c` | `4c782e63e` | 2026-10-21 | Merge pull request #63 from rafatahmed/benchmark/competitor-comparison | benchmark-results.md |
| `692108b7a` | `38bdbfb15` | 2026-10-21 | Merge pull request #70 from rafatahmed/release/0.5.0 | publishing.md, release-evidence.md, release-readiness.md |
| `9bea54a85` | `bf080abc0` | 2026-10-21 | Merge pull request #67 from rafatahmed/docs/benchmark-results-4dffdf8 | release-evidence.md, release-readiness.md |
| `df0d30bf4` | `c9b2c5304` | 2026-10-21 | Merge pull request #69 from rafatahmed/fix/ammonium-ceiling-speed | 0.5.0.md, CHANGELOG.md, benchmark-results.md, release-evidence.md |
| `ed568c5a7` | `0590241be` | 2026-10-21 | Document and pin the #40 competitor harness; test its offline parts | competitor-comparison.md, release-evidence.md |
| `1ade5b666` | `71540c7ae` | 2026-10-22 | Benchmark the authors' Irriblend-DSW optimiser, now MIT-licensed (#40) | 0.6.0.md, competitor-comparison.md |
| `03e03ef69` | `2b5706e1d` | 2026-10-24 | Merge pull request #156 from rafatahmed/release/0.6.0-finalize | publishing.md, release-evidence.md |
| `12afceece` | `933f2bd53` | 2026-10-28 | test: preserve exact prompt spacing in menu fixture | catalogue-phase-audit-2026-10-29.md |
| `33c5df2f2` | `296b0c769` | 2026-10-29 | Merge pull request #205 from rafatahmed/fix/ci-optional-audit-dependen | development-before-0.7.0.md, formula-and-products.md |
| `5154c4386` | `d7a260611` | 2026-11-24 | fix: preserve search provenance during dose reassessment | README.md |
| `c62e4cffa` | `7a7ece109` | 2026-11-24 | perf: remove three repeated computations that made the full suite take | README.md |

The old commits can still be opened on GitHub through the pull request that contained them.
