# escape-the-valley: how it works

Mapped at 2026-12-02 from commit 236b5c3 by Atlas 1.27.0.

## What this is

10 parts, mostly Python (74 files), shell (13), CSS (2), JavaScript (2), TypeScript (2) and HTML (1). Work enters through 8 doors; CI and Release each reach 4 parts, and CI is followed because a pull request goes through it. It publishes to npm and PyPI. It deploys a site to GitHub Pages. People run escape-the-valley and trail.

## What changed since 2026-12-02 (18f9a9d)

- scripts/ledger_proof.py is now also read by tests/test_stage_d_scripts.py.
- scripts/sim_skilled.py is now also read by tests/test_stage_d_scripts.py.
- 2 files added and 23 changed content, across 5 parts.

## What comes in

1. **CI.** On a pull request; on a push touching 13 paths; on a `workflow_call` event; or by hand. Runs scripts/gen_third_party_notices.py and tests/; checks scripts/ and src/.
2. **Release.** When a tag matching `v*` is pushed; or by hand. Runs scripts/gen_third_party_notices.py and tests/; checks scripts/ and src/.
3. **Release Binaries.** When a release is published; when the workflow Release completes; or by hand. Runs scripts/check_glibc_floor.py, scripts/gen_third_party_notices.py and scripts/smoke_test_binary.py; builds src/escape_the_valley/__main__.py.
4. **Deploy site to GitHub Pages.** On a push to main touching 2 paths; or by hand. Runs site/astro.config.mjs and site/src/.
5. **Publish to PyPI.** When a release is published; when the workflow Release completes; or by hand. Checks src/escape_the_valley/.
6. **escape-the-valley** (a command people run). Runs bin/escape-the-valley.js.
7. **trail** (a command people run, from package.json). Runs bin/escape-the-valley.js.
8. **trail** (a command people run, from pyproject.toml). Runs src/escape_the_valley/cli.py.

## What happens through CI

1. The workflow runs scripts/gen_third_party_notices.py in scripts and tests/ in tests; it checks scripts/ in scripts and src/ in src.
2. That reaches agents (1 file).
3. It uploads coverage to Codecov.

## Who reads the results

CI writes nothing this map can see.

## The other doors

**Release** runs scripts/gen_third_party_notices.py and tests/, checks scripts/ and src/, reaches agents, uploads coverage to Codecov, publishes to npm, and creates a GitHub release.

**Release Binaries** runs scripts/check_glibc_floor.py, scripts/gen_third_party_notices.py and scripts/smoke_test_binary.py, creates a GitHub release, and builds src/escape_the_valley/__main__.py into binaries for darwin-arm64, linux-x64 and win-x64 and uploads them to the release.

**Deploy site to GitHub Pages** runs site/astro.config.mjs and site/src/, and deploys the site.

**Publish to PyPI** checks src/escape_the_valley/ and publishes to PyPI.

**escape-the-valley** (a command people run) runs bin/escape-the-valley.js.

**trail** (a command people run, from package.json) runs bin/escape-the-valley.js.

**trail** (a command people run, from pyproject.toml) runs src/escape_the_valley/cli.py.

## What breaks what

- **src** is imported by 2 parts (agents, scripts), and by 1 more only from tests; it sits on the path of 5 doors.
- **agents** is imported by 1 part (scripts), and by 1 more only from tests; it sits on the path of 2 doors.
- **scripts** is imported only from tests, by 1 part (tests), and sits on the path of 3 doors.
- **bin** is imported by no other part and sits on the path of 2 doors.
- **tests** is imported by no other part and sits on the path of 2 doors.

## What tends to change together

- **src/escape_the_valley/engine.py** and **src/escape_the_valley/step_engine.py** changed together in 16 of 24 commits, inside the src part.
- **src/escape_the_valley/tui_app.py** and **tests/test_tui_smoke.py** changed together in 13 of 21 commits, and the tests part imports the src part.
- **tests/test_adapter.py** and **tests/test_tui_smoke.py** changed together in 8 of 15 commits, inside the tests part.
- **src/escape_the_valley/backpack_ui.py** and **tests/test_backpack.py** changed together in 11 of 21 commits, and the tests part imports the src part.
- **src/escape_the_valley/engine.py** and **tests/test_step_engine.py** changed together in 14 of 27 commits, and the tests part imports the src part.

7 files changed together with their own tests, as expected.

Confidence is low: fewer than 25 source files reach 10 revisions in the window.

Window: 180 days; a pair counts from 3 shared commits, since 14 source files reach 10 revisions; the floor rises to 10 when 25 do.

## What no test touches

- **bin** is imported by no test.

## Written but never read

Every written place has a reader.

## Helpers that look duplicated

No two parts export a helper that looks alike.

## Generated, never hand-edited

Every tracked place code writes here is edited by people too; see Hand-authored.

## Hand-authored

People write .github/, docs/, the repository root and site/. The data in assets/ is written by no code this map names; 3 writes with paths built at run time may land here.

- **src/escape_the_valley/data/event_skeletons.json** is written by scripts/yaml_to_json.py from inputs this repository does not keep, and by people.

## Where to start

.github/workflows/ci.yml → scripts/gen_third_party_notices.py → src/escape_the_valley/notices.py

Read those in order to follow one pull request end to end.

## What this map cannot see

- 3 imports could not be resolved: `src/escape_the_valley/notices.py` imports a path built at run time; `tests/test_smoke_test_binary.py` imports a path built at run time; `tests/test_stage_d_scripts.py` imports a path built at run time.
- 3 writes and 7 reads use paths built at run time and are not named here.
- 3 writes and 21 reads go to a path their caller passes, not to this repository.
- 5 writes go to the directory the command is run in (.trail/) or a path their caller passes, not to this repository.
- Statistics confidence is low: fewer than 25 source files reach 10 revisions in the window.

Regenerate with `npx --yes @dogfood-lab/atlas map`.
