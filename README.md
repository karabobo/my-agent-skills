# Multi-Agent Skills Archive

This repository stores canonical skills once and renders agent-specific variants
for Google Antigravity, Codex, DeepSeek Harness, Cline, Cursor, Gemini CLI, pi,
and future agents.
It follows the bigpowers model: **edit `skills/` only; generated adapter output is
never hand-edited**.

## Policy

Archive only personal skills that were created or customized intentionally.

Do not archive:

- `.system` skills
- plugin cache folders
- generated runtime state
- credentials, tokens, browser profiles, or service account files
- large generated outputs unless they are deliberate templates or examples

## Structure

```text
skills/                        # canonical source (Codex-flavoured)
  ablesci-literature-assist/
  bibliographic-metadata-resolver/
  endnote-pdf-retrieval/
  excel-forest-plot/
  literature-source-archive/
  medical-pptx-writing/
  medical-reference-workflow/
  pdf-claim-highlighter/
  pptx-citation-inventory/
  selective-literature-highlight/
scripts/
  sync_from_codex_skills.sh    # pull new skills from ~/.codex/skills
  sync-skills.sh               # render; validate + index when the target is dsh/all
  sync_skills.py               # the renderer driver
  validate_dsh_skills.py       # DSH contract linter
  generate_skill_index.py      # writes SKILL-INDEX.md
  lib/skill_ir.py              # Parse -> IR (platform-neutral record)
  adapters/dsh.py              # IR -> DSH skill tree
  adapters/                    # one module per target + registry.py
tests/
  test_dsh_adapter.py
  test_medical_pptx.py
  test_skill_scripts.py
  test_target_adapters.py
.dsh/skills/                   # GENERATED — the DSH rendering (gitignored)
SKILL-INDEX.md                 # GENERATED — navigation index (gitignored)
skills-to-archive.txt
```

Each skill is a single document with a bilingual `description` (Chinese + English
triggers), a concise `## 中文摘要`, and an authoritative `## English` procedure,
serving both languages without `-zh`/`-en` duplicate files or full-body token
duplication. The medical-reference workflow resolves DOI
and bibliographic metadata after citation extraction, then
checks the named local EndNote library before online sources. Online retrieval
runs open access first, then user-authorized institutional access, and finally a
user-authorized Sci-Hub fallback driven by
`skills/literature-source-archive/scripts/scihub_fetch.mjs`. AbleSci is an
optional, separately authorized stage for English-language literature only;
`skills/ablesci-literature-assist/scripts/ablesci_batch.mjs` drives it headlessly
after a one-time interactive login, and never posts or accepts without
`--publish` / `--accept`.

Deck production lives in `medical-pptx-writing`, which carries the house rules
for editable output: no grouping locks on generated objects, and one bottom-left
reference text box in NLM short style without DOIs or access wording.
For multi-stage runs, each workflow entry point includes a handoff contract that
keeps publications, slide citations, and individual claims distinct without
requiring the user's existing spreadsheet to be rebuilt.

## Multi-Agent Rendering

Target definitions live in `config/targets.json`. The single driver reads that
file and dispatches each canonical `SkillIR` record to the named adapter.
Generated output directories are ignored by Git and should not be edited.

```bash
./scripts/sync-skills.sh --target dsh
./scripts/sync-skills.sh --target antigravity
./scripts/sync-skills.sh --target antigravity --install   # installs to ~/.gemini/config/skills
./scripts/sync-skills.sh --target codex
python3 scripts/sync_skills.py --target all
python3 scripts/sync_skills.py --target cursor --output /tmp/mycodex-cursor
```

Configured targets are Antigravity (`.agents/skills`, global `~/.gemini/config/skills`),
DSH, Codex, Cline, Cursor, Gemini CLI, and pi. Adding a
new agent means adding its output contract to `config/targets.json`, writing an
adapter under `scripts/adapters/`, registering it, and adding renderer tests;
the canonical skill bodies remain unchanged.

## Sync From Local Codex Skills

Edit `skills-to-archive.txt` and add one skill folder name per line.

Then run:

```bash
./scripts/sync_from_codex_skills.sh
```

The script copies listed skills from `${CODEX_HOME:-$HOME/.codex}/skills` into `skills/`.

## Rendering for DeepSeek Harness

DSH discovers a skill at `<root>/<name>/SKILL.md` (a directory bundle) or
`<root>/<name>.md` (flat). Nested `**/SKILL.md` is **not** discovered. Its
frontmatter contract differs from Codex in four ways that matter:

| Concern | Codex | DeepSeek Harness | What the adapter does |
| --- | --- | --- | --- |
| Frontmatter keys | accepts `disableModelInvocation`, `modelInvocable`, `userInvocable` | **rejects** them (throws) | drops them, emits kebab-case `disable-model-invocation` / `user-invocable` |
| Description length | unbounded | catalog truncates at 500 normalized chars | rebalances so the scope clause survives |
| Trigger hint | `whenToUse` unused | `whenToUse` rendered in the catalog | carried through |
| Codex artifacts | `agents/openai.yaml` used | ignored | not copied |

The description case is the one that bites. A description whose negative scope
clause would be cut off by DSH's own truncation at 500 normalized characters
would lose the sentence that tells the model when *not* to use the skill, so
the adapter trims the positive clause instead and keeps the negative clause
whole. The split is driven by the English markers `do not use`, `don't use`,
`not for`, `not use`; a bilingual description written with Chinese-only
markers (`不适用` / `不负责`) is not split, and falls back to plain truncation.
The current corpus fits under the cap (longest `description` is 318 chars), so
the rebalance path only fires when a future skill grows past it.

### Usage

```bash
./scripts/sync-skills.sh              # render .dsh/skills, validate, reindex
./scripts/sync-skills.sh --install    # also install into ~/.dsh/skills
./scripts/sync-skills.sh --check      # parse canonical skills only, render nothing
```

Install roots, in the order DSH resolves duplicates (lower rank wins):

| Rank | Root | Scope |
| --- | --- | --- |
| 100 | `<project>/.dsh/skills` | this project |
| 200 | `<project>/.agents/skills` | this project (agents convention) |
| 300 | `Config.customSkillDirs` | custom directories |
| 400 | `~/.dsh/skills` | this user |
| 500 | `~/.agents/skills` | this user (agents convention) |
| 600 | bundled | shipped with DSH |

`--install` writes to `~/.dsh/skills` (rank 400) unless `--install-root`
overrides it. To scope the install to a single project instead, point it at
`<project>/.dsh/skills` (rank 100) — that wins over the user-level copy.

### Validation

`scripts/validate_dsh_skills.py` encodes the DSH loading rules and fails on
anything that would silently break a skill:

| Rule | Check |
| --- | --- |
| R1 | no nested `SKILL.md` (DSH does not discover it) |
| R2 | `name` matches `^[a-z0-9]+(?:-[a-z0-9]+)*$` and equals the directory name |
| R3 | `name` and `description` present |
| R4 | `description` ≤ 500 normalized characters |
| R5 | no legacy frontmatter keys |
| R6 | invocation-policy fields are booleans |
| R7 | relative paths referenced in the body resolve inside the skill |
| R8 | no leftover `agents/openai.yaml` (warning) |

### Tests

```bash
python3 -m unittest discover -s tests -v
```

Run from the repository root — `unittest discover` refuses a relative start
directory otherwise. Requires Python 3.9+ (no third-party dependencies).

### Architecture

The pipeline follows the bigpowers pattern: **Parse → IR → Render**.

- `scripts/lib/skill_ir.py` parses each `SKILL.md` into a `SkillIR` record —
  a platform-neutral dataclass. Frontmatter parsing is a minimal flat-YAML
  reader so the repo needs no dependencies.
- `scripts/adapters/` contains one renderer per agent target: `dsh.py` (DeepSeek Harness rules), `codex.py`, `cursor.py`, `antigravity.py`, `cline.py`, `gemini.py` and `pi.py`, with `target.py` shared helpers and `registry.py` selecting a named adapter. Each target is adapted once and future syncs regenerate it instead of repeatedly editing skill bodies.
- Select a target explicitly: `./scripts/sync-skills.sh --target dsh` or `./scripts/sync-skills.sh --target codex --output .agents/codex/skills`. Adding a new agent means adding one adapter module and registering it; the canonical skills and parser remain unchanged.

## Privacy

This repository is public. Keep client names, local paths, credentials, and
unpublished work products out of it. Use a separate private repository for
skills that contain work-specific procedures or internal templates.
