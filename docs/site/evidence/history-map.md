# History map: revisions before the November 2026 rewrite

`main` was force-updated once, between the merge of [#235](https://github.com/rafatahmed/Flahax/pull/235)
(2026-11-07) and the merge of [#239](https://github.com/rafatahmed/Flahax/pull/239) (2026-11-08), to
remove personal filesystem paths from the retained PHREEQC fixture outputs and benchmark records
(the aim of [#236](https://github.com/rafatahmed/Flahax/pull/236), closed the same day). Commits
up to 2026-09-27 ("Connect catalogue doses to mixed equilibrium") keep their IDs, the commits from
then through #235 were re-created, and the commits from #239 onward keep the IDs recorded when
they were merged.
This page says what changed, what did not, and maps every revision the documentation or a
merged pull request cites by its old ID to its counterpart in `main`.

## What changed and what did not

- **Changed:** the commit IDs; the personal paths in 93 to 117 retained files per release (a
  `Database file:` line that named a temporary folder under the user's profile now names
  `reference/merged.dat`); and the SHA-256 manifests of those files, which follow from the new
  content. Nothing else differs between an old commit and its counterpart: this was checked for
  the 97 merge commits below and the five release commits, and every changed line is either a path or
  one of those hashes.
- **Not changed:** the source code, the tests, the documentation text, and every number the
  releases report. The published distributions (PyPI 0.3.0 to 0.6.0) and the archived releases
  were built from the old commits and stay as released; any retained fixture output they
  contain is the old version.
- **Tags:** the remote tags `v0.3.0` to `v0.6.0` were moved to the new commits, and all of them
  are in `main`. `v0.1.0`, `v0.2.0`, `v0.7.0` and `v0.7.1` were not affected.

## If your clone is older than 2026-11-08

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

## Merged pull requests

All 157 merged pull requests have their merge commit in `main`. For 97 of them the merge
commit was re-created; the table gives the old ID, which issues and pull requests quote ("merged
as ..."), and the new one. The other 60 kept their ID:
#239, #243, #247, #250, #258, #259, #260, #261, #262, #263, #264, #266, #270, #275, #279, #281, #283, #284, #286, #292, #298, #302, #306, #310, #313, #315, #317, #319, #321, #324, #326, #328, #330, #331, #333, #336, #338, #340, #341, #343, #349, #350, #351, #352, #353, #354, #355, #361, #362, #363, #364, #365, #366, #368, #370, #372, #374, #376, #378, #381.

| Pull request | Merged | Old merge commit | Merge commit in `main` |
|---|---|---|---|
| #2 | 2026-09-27 | `33febd41e` | `dee8413ed` |
| #3 | 2026-09-27 | `44464b324` | `193b8e4dd` |
| #4 | 2026-09-27 | `25bfcb397` | `f034d1851` |
| #5 | 2026-10-02 | `d970213d7` | `cbeb85ecc` |
| #6 | 2026-10-02 | `410665e20` | `95b3b3439` |
| #7 | 2026-10-16 | `2e257d534` | `d092f67d9` |
| #8 | 2026-10-17 | `037674c99` | `8be2ee280` |
| #9 | 2026-10-17 | `dd414c307` | `a5fab855f` |
| #10 | 2026-10-17 | `586eddb88` | `7deb80721` |
| #11 | 2026-10-17 | `c5c7dc421` | `af8afdc89` |
| #12 | 2026-10-17 | `bc64cc7d7` | `6663b6574` |
| #13 | 2026-10-17 | `35ca03b0f` | `bb09b31d9` |
| #14 | 2026-10-17 | `ad36f6e20` | `261b563c9` |
| #15 | 2026-10-17 | `00d855a7e` | `17569412e` |
| #16 | 2026-10-17 | `b6cec2978` | `dafd681cf` |
| #17 | 2026-10-17 | `3b3f6ee9c` | `9f2ace96d` |
| #18 | 2026-10-17 | `3610a59a3` | `cf11fa534` |
| #19 | 2026-10-17 | `c027bb8ab` | `f4660e88b` |
| #20 | 2026-10-17 | `085b112d0` | `be1033173` |
| #21 | 2026-10-19 | `d9284b62b` | `c11059911` |
| #22 | 2026-10-19 | `5b490f355` | `0ba1249af` |
| #23 | 2026-10-19 | `0bc05afda` | `70affb545` |
| #24 | 2026-10-19 | `67ea733c6` | `c590ca9e3` |
| #25 | 2026-10-18 | `da46b9670` | `f9ed4b9a9` |
| #26 | 2026-10-19 | `66141738c` | `a4e6aed28` |
| #27 | 2026-10-19 | `3d00cd65c` | `39f50011a` |
| #28 | 2026-10-19 | `57c422af1` | `0da90b5ac` |
| #29 | 2026-10-19 | `b6967c387` | `10e8ee83a` |
| #30 | 2026-10-19 | `5af539291` | `0622cf486` |
| #31 | 2026-10-19 | `b21b6d21b` | `f094bad42` |
| #32 | 2026-10-20 | `1acaf215b` | `afcaf8b81` |
| #33 | 2026-10-20 | `e592e21e6` | `d9a7fc77d` |
| #34 | 2026-10-20 | `4c0ea9c7f` | `97df2bc4d` |
| #35 | 2026-10-20 | `3b6d30421` | `5137a5335` |
| #43 | 2026-10-20 | `21f5103d4` | `ffe6387e0` |
| #50 | 2026-10-20 | `a628be747` | `479954890` |
| #51 | 2026-10-20 | `a1e965948` | `684709885` |
| #53 | 2026-10-20 | `e56075554` | `66c2106fe` |
| #57 | 2026-10-20 | `0aacd275e` | `ee2e77b99` |
| #58 | 2026-10-20 | `2e9d1d115` | `e4496b824` |
| #60 | 2026-10-20 | `50751e430` | `741bfa000` |
| #62 | 2026-10-20 | `06b0fce78` | `be919c253` |
| #63 | 2026-10-20 | `61dda094c` | `4c782e63e` |
| #65 | 2026-10-20 | `4dffdf864` | `8bc47232e` |
| #67 | 2026-10-20 | `9bea54a85` | `bf080abc0` |
| #69 | 2026-10-20 | `df0d30bf4` | `c9b2c5304` |
| #70 | 2026-10-20 | `692108b7a` | `38bdbfb15` |
| #72 | 2026-10-20 | `d9b416aa5` | `c145fc8de` |
| #73 | 2026-10-21 | `8195e998f` | `a4bfeb3e0` |
| #81 | 2026-10-22 | `d3a045639` | `062769e95` |
| #82 | 2026-10-22 | `5c325b167` | `e8fee30b3` |
| #83 | 2026-10-22 | `a07aab68f` | `40a552ccf` |
| #85 | 2026-10-22 | `76d104463` | `3773a068b` |
| #87 | 2026-10-22 | `96981ed95` | `cb8466e12` |
| #88 | 2026-10-22 | `7535cd78c` | `7d805a553` |
| #89 | 2026-10-22 | `5651e1602` | `67f55a876` |
| #90 | 2026-10-22 | `a4483c172` | `3f0f853c1` |
| #94 | 2026-10-22 | `2e0545fb0` | `da670a1b3` |
| #95 | 2026-10-23 | `a88f4d877` | `5e1bc4332` |
| #96 | 2026-10-22 | `e1b77d0e1` | `5b21924a7` |
| #97 | 2026-10-23 | `1eee48207` | `804a6b09a` |
| #101 | 2026-10-23 | `a9bbf9754` | `688ffd372` |
| #103 | 2026-10-23 | `4b5fe846d` | `b9b5f4074` |
| #104 | 2026-10-23 | `e50b9d3ad` | `c4726ad2b` |
| #106 | 2026-10-23 | `aac999376` | `24b2237fc` |
| #111 | 2026-10-23 | `bf03a6463` | `d165ab34c` |
| #115 | 2026-10-23 | `7ec320297` | `ee46a13d4` |
| #116 | 2026-10-23 | `4e7442fc0` | `8efea42d5` |
| #118 | 2026-10-23 | `fccba9088` | `6ef9c8a3b` |
| #119 | 2026-10-23 | `ff675b2a5` | `c65cea46e` |
| #120 | 2026-10-23 | `bc656f6e3` | `0a46b67ed` |
| #121 | 2026-10-23 | `131d750e0` | `c70e882bf` |
| #122 | 2026-10-23 | `b42f121a9` | `f3cb77680` |
| #123 | 2026-10-23 | `616c63b00` | `6b4ef8930` |
| #124 | 2026-10-23 | `ac68c0145` | `f03b6918d` |
| #133 | 2026-10-23 | `887846d4d` | `c5f009ac3` |
| #136 | 2026-10-23 | `c6b3f2e04` | `109765d13` |
| #148 | 2026-10-23 | `97fe32edf` | `b3882a625` |
| #152 | 2026-10-23 | `93966bc40` | `e90ac2519` |
| #153 | 2026-10-23 | `3160a9fc3` | `804ee013a` |
| #154 | 2026-10-23 | `37fb4e6c4` | `37cdd5f0c` |
| #155 | 2026-10-23 | `c8be32c50` | `1808586ca` |
| #156 | 2026-10-23 | `03e03ef69` | `2b5706e1d` |
| #157 | 2026-10-23 | `8d6279eb2` | `cf951785a` |
| #196 | 2026-10-28 | `f0775f43b` | `1d7d6810b` |
| #205 | 2026-10-29 | `33c5df2f2` | `296b0c769` |
| #207 | 2026-10-30 | `984ea1b8d` | `968a4c6fe` |
| #213 | 2026-10-30 | `3eef2521b` | `e1ded2c65` |
| #217 | 2026-11-05 | `809e7b698` | `12a8a9e65` |
| #218 | 2026-11-05 | `12abaa2b1` | `6ff1c4be5` |
| #219 | 2026-11-05 | `641e12597` | `5d540421a` |
| #223 | 2026-11-05 | `976864aae` | `dedb5d0e0` |
| #225 | 2026-11-06 | `f6bbb758e` | `32ae92ee3` |
| #228 | 2026-11-06 | `5ed52d666` | `2c251852a` |
| #230 | 2026-11-06 | `be38e1673` | `de50f8963` |
| #232 | 2026-11-07 | `c233edaa7` | `fef6895d6` |
| #235 | 2026-11-07 | `1914034b4` | `2c62fe01b` |

## Revisions cited in the documentation

The release evidence, the benchmark and comparison records and the static evidence files cite
revisions by their old ID. Each is matched to the commit in `main` with the same author date and
subject. Most differ because of the rewrite; the commits made on a branch after the rewrite
and later rebased onto `main` differ because their tree was replayed on a newer base, not
because of the rewrite.

| Old revision | In `main` | Date | Subject | Cited in | Why the ID differs |
|---|---|---|---|---|---|
| `20c41c43f` | `6efe05a03` | 2026-09-27 | Complete coupled chemistry and PHREEQC acceptance evidence | docs/implementation-roadmap.md | history rewrite |
| `25bfcb397` | `f034d1851` | 2026-09-27 | Merge pull request #4 from rafatahmed/codex/package-verification-deliv | docs/release-readiness.md | history rewrite |
| `33febd41e` | `dee8413ed` | 2026-09-27 | Merge pull request #2 from rafatahmed/p2p3-chemistry-completion | evidence/release-evidence.md | history rewrite |
| `96ce35ce1` | `88dd7355b` | 2026-09-27 | Authorize 0.3.0 publication using verified local evidence | docs/release-readiness.md, releases/0.3.0.md | history rewrite |
| `00d855a7e` | `17569412e` | 2026-10-17 | Merge pull request #15 from rafatahmed/feature/measured-ph-water | docs/release-readiness.md, evidence/release-evidence.md | history rewrite |
| `122a94288` | `9034c4aef` | 2026-10-17 | Reframe README for PyPI, harden git config, mark 0.3.1 released | evidence/release-evidence.md | history rewrite |
| `2e257d534` | `d092f67d9` | 2026-10-17 | Merge pull request #7 from rafatahmed/release/0.3.1-documentation | docs/development-roadmap.md, evidence/release-evidence.md | history rewrite |
| `3610a59a3` | `cf11fa534` | 2026-10-17 | Merge pull request #18 from rafatahmed/release/0.4.0-final | docs/release-readiness.md, evidence/release-evidence.md | history rewrite |
| `586eddb88` | `7deb80721` | 2026-10-17 | Merge pull request #10 from rafatahmed/release/0.3.1-publish | docs/publishing.md, evidence/release-evidence.md | history rewrite |
| `7d4ef1532` | `b0c493b43` | 2026-10-17 | Exclude the YaraVita guide from Git and the sdist; update 0.3.1 status | evidence/release-evidence.md | history rewrite |
| `2340a19ce` | `440094f21` | 2026-10-20 | fix: retain complete benchmark machine and environment metadata | 2026-10-20-linux-2340a19/baseline.json | history rewrite |
| `6373d2345` | `65a491b77` | 2026-10-20 | fix: use supported ASV existing-environment command | 2026-10-20-windows-6373d23/baseline.json, evidence/benchmark-results-windows.md, evidence/benchmark-results.md | history rewrite |
| `4dffdf864` | `8bc47232e` | 2026-10-21 | Merge pull request #65 from rafatahmed/fix/asv-discovery | evidence/benchmark-results.md | history rewrite |
| `61dda094c` | `4c782e63e` | 2026-10-21 | Merge pull request #63 from rafatahmed/benchmark/competitor-comparison | evidence/benchmark-results.md | history rewrite |
| `692108b7a` | `38bdbfb15` | 2026-10-21 | Merge pull request #70 from rafatahmed/release/0.5.0 | docs/publishing.md, docs/release-readiness.md, evidence/release-evidence.md | history rewrite |
| `9bea54a85` | `bf080abc0` | 2026-10-21 | Merge pull request #67 from rafatahmed/docs/benchmark-results-4dffdf8 | docs/release-readiness.md, evidence/release-evidence.md | history rewrite |
| `df0d30bf4` | `c9b2c5304` | 2026-10-21 | Merge pull request #69 from rafatahmed/fix/ammonium-ceiling-speed | 2026-10-20-linux-df0d30b/baseline.json, CHANGELOG.md, evidence/benchmark-results.md, evidence/release-evidence.md, releases/0.5.0.md | history rewrite |
| `ed568c5a7` | `0590241be` | 2026-10-21 | Document and pin the #40 competitor harness; test its offline parts | 2026-10-21-competitors-ed568c5/README.txt, 2026-10-21-competitors-ed568c5/environment.json, evidence/competitor-comparison.md, evidence/release-evidence.md | history rewrite |
| `1ade5b666` | `71540c7ae` | 2026-10-22 | Benchmark the authors' Irriblend-DSW optimiser, now MIT-licensed (#40) | 2026-10-22-competitors-1ade5b6/README.txt, 2026-10-22-competitors-1ade5b6/environment.json, evidence/competitor-comparison.md, releases/0.6.0.md | history rewrite |
| `03e03ef69` | `2b5706e1d` | 2026-10-24 | Merge pull request #156 from rafatahmed/release/0.6.0-finalize | docs/publishing.md, evidence/release-evidence.md | history rewrite |
| `12afceece` | `933f2bd53` | 2026-10-28 | test: preserve exact prompt spacing in menu fixture | docs/catalogue-phase-audit-2026-10-29.md | history rewrite |
| `33c5df2f2` | `296b0c769` | 2026-10-29 | Merge pull request #205 from rafatahmed/fix/ci-optional-audit-dependen | agronomist/formula-and-products.md, releases/development-before-0.7.0.md | history rewrite |
| `5154c4386` | `d7a260611` | 2026-11-24 | fix: preserve search provenance during dose reassessment | 2026-11-25-contract-remediation-session/README.md | rebased onto `main` |
| `c62e4cffa` | `7a7ece109` | 2026-11-24 | perf: remove three repeated computations that made the full suite take | 2026-11-25-contract-remediation-session/README.md | rebased onto `main` |

## Revisions of other projects

Five cited revisions belong to projects FlahaX only benchmarks or imports from, so they are not
FlahaX commits and have no counterpart here: the Irriblend-DSW optimiser (commit `a046d5c`, code
`197d650`), the HydroBuddy formulation file (blob `5232e894`) and Horticalc (v0.6.7, commit
`db4e68c`).

At the time of writing GitHub still serves the old FlahaX commits by their ID.
