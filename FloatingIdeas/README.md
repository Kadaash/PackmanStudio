# 🧠 FloatingIdeas — AI-Driven Workflow Package Manager

> A sandbox for designing an LLM-powered layer on top of the existing `packman` toolchain.
> **Nothing here touches the existing workspace.**

---

## 📌 The Vision

You work at **two levels** simultaneously:

| Level | Object | Example | What You Do There |
|-------|--------|---------|-------------------|
| **Level 1 — Bundle** | Individual `zz*` bundle | `zzNCR-FiservRC-Kiosk` | Edit config files, update `manifest.json`, rebuild individual `.tar` |
| **Level 2 — DL Tar** | Final assembled delivery | `XPI-Neo-21.4.28.1-Test-260219.tar` | Inspect contents, check what bundles are inside, find duplicates, cross-bundle search |

The goal is a **prompt-driven application** where you can say:

> *"In zzNCR-FiservRC-Kiosk, change Mastercard CVMLimit to 000000020000"*  — Level 1 edit
> *"What bundles are inside XPI-Neo-21.4.28.1-Test?"*  — Level 2 inspect
> *"Does PREFERREDAIDS.INI appear in more than one bundle inside the DL tar?"*  — Level 2 cross-bundle search
> *"Which zz bundles have a CountryCode and what are their values?"*  — Level 1 cross-bundle query
> *"Add TIMEOUT=30 to every bundle with a [Terminal] section"*  — Level 1 bulk edit

The application provides **context, file access, indexing, and tools**. The **LLM provides reasoning and decisions**.

---

## 🏗️ Two-Level Object Model

```
Level 2 — DL Tar (assembled delivery)
├── XPI-Neo-21.4.28.1-Test-260219.tar
│   ├── [bundle] zzNCR-FiservRC-Kiosk          ← zz* user bundle inside DL
│   │   └── CTLSCONFIG.INI, CAPKDATA.INI...
│   ├── [bundle] zzNCR-EMV-cfgusr1             ← zz* user bundle inside DL
│   │   └── config.usr1
│   ├── [bundle] WFM-HTML-250401               ← base bundle inside DL
│   │   └── www/ html files...
│   └── [bundle] XPI-Neo-21.4.x.x              ← platform bundle inside DL
│       └── firmware / system files...
│
Level 1 — Individual Bundles (your authoring workspace)
├── newV5/zzNCR-EMV/zzNCR-FiservRC-Kiosk/     ← extracted, editable
├── newV5/zzNCR-EMV/zzNCR-EMV-cfgusr1/        ← extracted, editable
├── zzconfiguser1.tar                          ← packed, needs extraction to edit
├── zzWFM-BIN.tar                              ← packed
└── zzzNCR-BrookTest-BIN.tar                  ← packed
```

**Key insight**: The DL tar (Level 2) is the *final product you deliver*. The individual `zz*` bundles (Level 1) are the *components you author*. The AI needs to operate on **both** — and understand the relationship between them.

---

## 🏗️ Architecture — Three Layers

```
┌──────────────────────────────────────────────────────────────────────┐
│  LAYER 3 — Interaction                                               │
│  PyQt6 Prompt Panel  (new tab in Package_manager-251210.py)          │
│  - Type a prompt                                                     │
│  - Watch tool calls happen in real time                              │
│  - Get natural language response                                     │
└──────────────────────────────┬───────────────────────────────────────┘
                               │ prompt + workspace snapshot
┌──────────────────────────────▼───────────────────────────────────────┐
│  LAYER 2 — Intelligence                                              │
│  LLM Bridge  (OpenAI / Azure OpenAI / Ollama)                       │
│                                                                      │
│  Receives:  system prompt + workspace snapshot + user prompt         │
│  Decides:   which tool(s) to call and in what order                  │
│  Loop:      call tool → get result → decide next → repeat            │
│  Returns:   natural language summary of what was done                │
└──────────────────────────────┬───────────────────────────────────────┘
                               │ tool calls (JSON)
┌──────────────────────────────▼───────────────────────────────────────┐
│  LAYER 1 — Knowledge and Execution                                   │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │  Workspace Index  (built at startup, <1 sec)                │    │
│  │  Level 1: all z* bundles → files, INI sections, keys        │    │
│  │  Level 2: all DL tars → bundle list, bundle names           │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │  Tool Registry  (22 tools across 4 groups)                  │    │
│  │  Group A: DL Tar ops (Level 2)                              │    │
│  │  Group B: Bundle lifecycle (Level 1)                        │    │
│  │  Group C: File read/edit                                    │    │
│  │  Group D: Search and discovery (both levels)                │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  packmanlib/  +  packmancli/  +  Filesystem                          │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 🗃️ The Workspace Index

At startup the app scans the workspace and builds a two-part index in memory (also persisted as `.bundle_index.json`):

### Part A — Level 1 Index: Individual Bundles

One entry per `z*` bundle (extracted dir or packed `.tar`):

```json
{
  "id": "zzNCR-FiservRC-Kiosk",
  "path": "newV5/zzNCR-EMV/zzNCR-FiservRC-Kiosk",
  "state": "extracted",
  "prefix": "zz",
  "manifest": {
    "name": "zzNCR-FiservRC-Kiosk",
    "version": "25.4.30",
    "user": "usr1",
    "packages": ["zzNCR-FiservRC-Kiosk-250430"]
  },
  "files": [
    "CAPKDATA.INI", "CTLSCAPKDATA.INI", "CTLSCONFIG.INI",
    "EMVTABLES.INI", "ONLINEPIN.INI", "PDOL.INI", "PREFERREDAIDS.INI"
  ],
  "ini_sections": {
    "CTLSCONFIG.INI": [
      "Terminal", "SupportedSchemes",
      "Visa.Config", "Visa.AID",
      "VisaDebit.Config", "VisaDebit.AID",
      "Mastercard.Config", "Mastercard.AID",
      "Maestro.Config", "Maestro.AID",
      "Amex.Config", "Amex.AID",
      "Discover.Config", "Discover.AID",
      "UnionPay.Config", "UnionPay.AID",
      "JCB.Config", "JCB.AID"
    ]
  }
}
```

### Part B — Level 2 Index: DL Tars

One entry per DL `.tar` file. The file tree is built using `tarfile.getmembers()` — **no extraction needed**, just reads the tar's internal directory listing (fast):

```python
import tarfile
with tarfile.open("XPI-Neo-21.4.28.1-Test-260219.tar") as tf:
    all_paths = [m.name for m in tf.getmembers() if m.isfile()]
    # e.g. "zzNCR-FiservRC-Kiosk.csd/zzNCR-FiservRC-Kiosk-250430/CAPKDATA.INI"
    # e.g. "zzSomeCrypto.csd/zzSomeCrypto-data/camcrypto.json"
```

```json
{
  "id": "XPI-Neo-21.4.28.1-Test-260219",
  "path": "FloatingIdeas/XPI-Neo-21.4.28.1-Test-260219.tar",
  "state": "packed",
  "platform": "vos3",
  "bundles": [
    { "name": "zzNCR-FiservRC-Kiosk", "version": "25.4.30", "user": "usr1" },
    { "name": "zzNCR-EMV-cfgusr1",    "version": "1.0.0",   "user": "usr1" }
  ],
  "bundle_count": 2,
  "has_level1_match": ["zzNCR-FiservRC-Kiosk", "zzNCR-EMV-cfgusr1"],
  "file_tree": [
    "zzNCR-FiservRC-Kiosk.csd/zzNCR-FiservRC-Kiosk-250430/CAPKDATA.INI",
    "zzNCR-FiservRC-Kiosk.csd/zzNCR-FiservRC-Kiosk-250430/CTLSCONFIG.INI",
    "zzNCR-EMV-cfgusr1.csd/zzNCR-EMV-cfgusr1/config.usr1"
  ]
}
```

`has_level1_match` links the DL tar's contents back to Level 1 bundle entries — so the AI knows *"this bundle inside the DL is the same one you have extracted in newV5/"*.

**Critical**: `file_tree` is what enables `find_file_in_dl()` to locate any file (INI, JSON, binary) inside a packed DL tar **without extracting it first**.

---

## 🧰 The Tool Registry — 22 Tools Across 4 Groups

### Group A — DL Tar Operations (Level 2) — 5 tools

| Tool | Args | Description |
|------|------|-------------|
| `open_dl_tar` | `tar_path` | Load a DL tar, read its bundle manifest list, add to Level 2 index |
| `list_dl_contents` | `dl_id` | List all bundles inside a DL tar with name, version, user |
| `find_file_in_dl` | `dl_id, filename` | Which bundle(s) inside a DL contain a given file |
| `find_key_in_dl` | `dl_id, key, section=None` | Which bundle(s) inside a DL contain an INI key |
| `extract_bundle_from_dl` | `dl_id, bundle_name, output_dir` | Pull one bundle out of the DL tar for Level 1 editing |

---

### Group B — Individual Bundle Lifecycle (Level 1) — 6 tools

| Tool | Args | Description |
|------|------|-------------|
| `import_bundle_tar` | `tar_path` | Extract a standalone `zz*` `.tar` into the workspace, add to Level 1 index |
| `extract_bundle` | `bundle_id` | Unpack a Level 1 bundle to editable working directory |
| `build_bundle` | `bundle_id, output_name` | Repack a bundle directory back to `.tar` using `packmancli/build/` |
| `validate_bundle` | `bundle_id` | Run packman validation; return errors/warnings |
| `sign_bundle` | `bundle_id, signer_type` | Sign with dev or prod certificates |
| `gen_removal` | `bundle_id` | Generate a `_remove` companion bundle |

---

### Group C — File Read and Edit — 8 tools

| Tool | Args | Description |
|------|------|-------------|
| `read_file` | `bundle_id, filename, section=None` | Read any file (INI, JSON, text); optionally filter to one INI section only |
| `read_manifest` | `bundle_id` | Return `manifest.json` as structured data |
| `list_bundle_files` | `bundle_id` | List all files inside a bundle |
| `edit_ini_key` | `bundle_id, filename, section, key, value` | Set/add/remove a key in one INI section |
| `edit_ini_section` | `bundle_id, filename, section, new_content` | Replace an entire INI section |
| `edit_json_key` | `bundle_id, filename, key_path, operation, value` | Edit a JSON file: set a key, append to an array, remove a value. `key_path` uses dot notation e.g. `"bin_ranges"` or `"config.timeout"`. `operation` is `set`, `append`, or `remove`. |
| `edit_manifest` | `bundle_id, field, value` | Update a manifest field (version, user, signers...) |
| `diff_files` | `bundle_id_a, filename_a, bundle_id_b, filename_b` | Unified diff of two files — across bundles or DL tars |

---

### Group D — Search and Discovery — 4 tools

These work across **all Level 1 bundles** OR **inside a single DL tar** depending on scope:

| Tool | Args | Description |
|------|------|-------------|
| `find_file_in_bundles` | `filename, prefix_filter=None` | Which Level 1 bundles contain a given filename |
| `find_key_in_bundles` | `key, section=None, prefix_filter=None` | All Level 1 bundles/files containing an INI key + their values |
| `find_section_in_bundles` | `section, prefix_filter=None` | All Level 1 bundles containing a given INI section |
| `get_workspace_snapshot` | `—` | Full summary: all Level 1 bundles + all Level 2 DL tars + recent edits |

---

## 🔄 Full Prompt Flow Examples

### Example 1 — Edit a single bundle config (Level 1)

```
You    →  "Change Mastercard CVMLimit to 000000020000 in zzNCR-FiservRC-Kiosk"

LLM    →  find_section_in_bundles(section="Mastercard.Config", prefix_filter="zz")
App    →  [{ bundle: "zzNCR-FiservRC-Kiosk", file: "CTLSCONFIG.INI" }]

LLM    →  read_file(bundle="zzNCR-FiservRC-Kiosk", file="CTLSCONFIG.INI", section="Mastercard.Config")
App    →  "[Mastercard.Config]\nCVMLimit=000000010000\n..."

LLM    →  edit_ini_key("zzNCR-FiservRC-Kiosk", "CTLSCONFIG.INI", "Mastercard.Config", "CVMLimit", "000000020000")
App    →  OK

LLM    →  validate_bundle("zzNCR-FiservRC-Kiosk")
App    →  No errors

LLM    →  build_bundle("zzNCR-FiservRC-Kiosk", "zzNCR-FiservRC-Kiosk-modified.tar")
App    →  Written to /output/

Reply  →  "Done. Changed CVMLimit from 000000010000 → 000000020000
           in [Mastercard.Config] of CTLSCONFIG.INI. Rebuilt as zzNCR-FiservRC-Kiosk-modified.tar."
```

---

### Example 2 — Inspect the DL tar contents (Level 2)

```
You    →  "What bundles are inside XPI-Neo-21.4.28.1-Test-260219?"

LLM    →  list_dl_contents("XPI-Neo-21.4.28.1-Test-260219")
App    →  [
            { name: "zzNCR-FiservRC-Kiosk", version: "25.4.30", user: "usr1" },
            { name: "zzNCR-EMV-cfgusr1",    version: "1.0.0",   user: "usr1" }
          ]

Reply  →  "The DL tar contains 2 bundles:
           - zzNCR-FiservRC-Kiosk v25.4.30 (user: usr1)
           - zzNCR-EMV-cfgusr1 v1.0.0 (user: usr1)"
```

---

### Example 3 — Cross-bundle search inside DL tar (Level 2 search)

```
You    →  "Does PREFERREDAIDS.INI appear in more than one bundle in the DL tar?"

LLM    →  find_file_in_dl("XPI-Neo-21.4.28.1-Test-260219", "PREFERREDAIDS.INI")
App    →  [{ bundle: "zzNCR-FiservRC-Kiosk", path: "zzNCR-FiservRC-Kiosk-250430/PREFERREDAIDS.INI" }]

Reply  →  "No duplicates — PREFERREDAIDS.INI appears in exactly one bundle: zzNCR-FiservRC-Kiosk."
```

---

### Example 4 — Cross-bundle key query across Level 1 workspace

```
You    →  "Which zz bundles have a CountryCode setting and what are their values?"

LLM    →  find_key_in_bundles(key="CountryCode", prefix_filter="zz")
App    →  [
            { bundle: "zzNCR-FiservRC-Kiosk", file: "CTLSCONFIG.INI", section: "Terminal",       value: "0840" },
            { bundle: "zzNCR-FiservRC-Kiosk", file: "CTLSCONFIG.INI", section: "Visa.Config",    value: "0840" },
            { bundle: "zzNCR-FiservRC-Kiosk", file: "CTLSCONFIG.INI", section: "Mastercard.Config", value: "0840" }
          ]

Reply  →  "Found CountryCode in 1 bundle (zzNCR-FiservRC-Kiosk) across 3 sections of CTLSCONFIG.INI:
           [Terminal]=0840, [Visa.Config]=0840, [Mastercard.Config]=0840"
```

---

### Example 5 — Bulk edit + rebuild across bundles (Level 1)

```
You    →  "Add TIMEOUT=30 under [Terminal] in every zz bundle that has that section"

LLM    →  find_section_in_bundles(section="Terminal", prefix_filter="zz")
App    →  ["zzNCR-FiservRC-Kiosk", "zzNCR-WP-EBT-Standard"]

LLM    →  (for each) read_file → edit_ini_key → validate_bundle → build_bundle

Reply  →  "Done. Added TIMEOUT=30 to [Terminal] in 2 bundles:
           - zzNCR-FiservRC-Kiosk → zzNCR-FiservRC-Kiosk-modified.tar
           - zzNCR-WP-EBT-Standard → zzNCR-WP-EBT-Standard-modified.tar"
```

---

### Example 6 — Pull a bundle from DL tar, edit it, put it back (spanning both levels)

```
You    →  "Extract zzNCR-EMV-cfgusr1 from the DL tar, set EMVCFGDONE=1, rebuild and merge back"

LLM    →  extract_bundle_from_dl("XPI-Neo-21.4.28.1-Test-260219", "zzNCR-EMV-cfgusr1", "/tmp/edit/")
App    →  Extracted to /tmp/edit/zzNCR-EMV-cfgusr1/

LLM    →  read_file("zzNCR-EMV-cfgusr1", "config.usr1")
App    →  "[reg]\nEMVCFGDONE=0\n"

LLM    →  edit_ini_key("zzNCR-EMV-cfgusr1", "config.usr1", "reg", "EMVCFGDONE", "1")
App    →  OK

LLM    →  validate_bundle("zzNCR-EMV-cfgusr1")
App    →  No errors

LLM    →  build_bundle("zzNCR-EMV-cfgusr1", "zzNCR-EMV-cfgusr1-v2.tar")
App    →  Written

Reply  →  "Done. Set EMVCFGDONE=0 → 1 in config.usr1 and rebuilt as zzNCR-EMV-cfgusr1-v2.tar.
           You can now merge this back into your DL tar using the Package Manager Merge tool."
```

---

### Example 7 — Find and edit a JSON file inside a packed DL tar

```
You    →  "Update camcrypto.json with new bin ranges 46179701, 55673562"

LLM    →  get_workspace_state()
App    →  { level2: ["XPI-Neo-21.4.28.1-Test-260219"], level1: [] }

LLM    →  find_file_in_dl("XPI-Neo-21.4.28.1-Test-260219", "camcrypto.json")
           (uses file_tree from tarfile.getmembers — no extraction needed)
App    →  [{ bundle: "zzSomeCrypto", path: "zzSomeCrypto.csd/data/camcrypto.json" }]

LLM    →  extract_bundle_from_dl("XPI-Neo-21.4.28.1-Test-260219", "zzSomeCrypto", "/tmp/edit/")
           (runs: packman.py extract -t vos3 -d XPI-Neo....tar -o /tmp/edit/ -f)
App    →  Extracted to /tmp/edit/zzSomeCrypto/

LLM    →  read_file("zzSomeCrypto", "camcrypto.json")
App    →  { "bin_ranges": ["12345678", "98765432"], "version": "1.0" }

LLM    →  edit_json_key("zzSomeCrypto", "camcrypto.json",
                         key_path="bin_ranges", operation="append",
                         value=["46179701", "55673562"])
App    →  OK - bin_ranges now contains 4 entries

LLM    →  validate_bundle("zzSomeCrypto")
App    →  No errors

LLM    →  build_bundle("zzSomeCrypto", "zzSomeCrypto-updated.tar")
           (runs: packman.py --winforce_permissions build -t vos3 -s dev -r -i /tmp/edit/ -d zzSomeCrypto-updated.tar -f)
App    →  Written

Reply  →  "Done. Appended 2 new bin ranges to camcrypto.json:
           bin_ranges now: [12345678, 98765432, 46179701, 55673562]
           Bundle rebuilt as zzSomeCrypto-updated.tar. Ready to merge back into your DL tar."
```

> **How the LLM knew to use `edit_json_key` instead of `edit_ini_key`**: After calling
> `read_file`, the content was JSON (`{...}`), not INI (`[section]`). The LLM selected
> the correct tool based on the file content it observed — no file extension guessing needed.

---

## 🧩 The System Prompt — Your Driving Force

```
You are an expert assistant for VOS3 bundle and DL tar management using the packman toolchain.

TWO-LEVEL WORKSPACE:
- Level 1: individual z*/zz*/zzz* bundles (your authored components)
- Level 2: final DL tar files (assembled deliveries containing many bundles)

RULES:
- Bundles with z*, zz*, zzz* prefix are user-authored and primary edit targets
- Non-prefixed bundles (WFM-*, XPI-*) are vendor/platform bundles — inspect only unless told otherwise
- Always call get_workspace_snapshot first if you are unsure what is loaded
- For edits: always read_file first, then edit, then validate_bundle, then build_bundle
- For search: use find_* tools to narrow scope before reading any files
- When working across multiple bundles, process one at a time and confirm each
- After any edit, report old value → new value explicitly
- If validation reports errors, show them and do NOT build
- VERSION FORMAT: When a "current date" version is requested, always call read_manifest first to detect
  the existing format (YY.M.DD / YY.MM.DD / 1.0.0 / YYMMDD) and match it exactly — never assume a format
- CONVERSATION CONTEXT: If a bundle was extracted in a prior turn of this conversation, use it directly
  without re-scanning. Only call get_workspace_snapshot or find_* tools when starting a new topic or
  the user references a different bundle than the one already in context
```

---

## 📁 Proposed File Structure

```
FloatingIdeas/
├── README.md                          ← This file
├── XPI-Neo-21.4.28.1-Test-260219.tar  ← Example DL tar (Level 2 test input)
├── .bundle_index.json                 ← Auto-generated index (not committed)
├── _verify.py                         ← End-to-end smoke test script
└── llm_packman/
    ├── __init__.py
    ├── cli.py                         ← CLI entry point (fallback): tool_name + JSON → stdout
    ├── mcp_server.py                  ← MCP server entry point (alternative to cli.py)
    ├── mcp_schema.py                  ← Converts TOOL_SCHEMAS → MCP Tool definitions
    ├── tool_registry.py               ← All 28 tools defined + central dispatcher (shared)
    ├── workspace.py                   ← Workspace state + index management
    ├── indexer.py                     ← Level 1 + Level 2 index builder
    ├── tools/
    │   ├── __init__.py                ← Exports all 28 tools across all 4 groups
    │   ├── dl_tools.py                ← Group A: DL tar open, list, find, extract-bundle
    │   ├── bundle_tools.py            ← Group B: import, extract, build, validate, sign
    │   ├── file_tools.py              ← Group C: read, edit_ini_key, edit_manifest, diff
    │   └── search_tools.py            ← Group D: find_file, find_key, find_section, snapshot
    └── examples/
        ├── system_prompt.txt          ← Paste into AI assistant custom mode to activate
        ├── example_prompts.md         ← All 7 example prompt chains with actual CLI commands
        └── mcp_config.json            ← Ready-to-paste MCP config for Claude Desktop / VS Code
```

---

## 🚦 Implementation Phases

### Phase 1 — Indexer (Foundation) ✅
- [x] `indexer.py`: scan Level 1 `z*` dirs and `.tar` files → `files`, `ini_sections`
- [x] `indexer.py`: scan Level 2 DL tars → bundle list from tar member listing
- [x] Link Level 2 bundle names to Level 1 index entries (`has_level1_match`)
- [x] Persist index as `.bundle_index.json`

### Phase 2 — Search Tools (Group D) ✅
- [x] `find_file_in_bundles` — uses Level 1 index `files`
- [x] `find_key_in_bundles` — uses Level 1 index `ini_sections`, reads files on demand
- [x] `find_section_in_bundles` — uses Level 1 index `ini_sections`
- [x] `get_workspace_snapshot` — summary of both levels

### Phase 3 — DL Tar Tools (Group A) ✅ `tools/dl_tools.py`
- [x] `open_dl_tar` — reads bundle structure via `tarfile.getmembers()`, no extraction needed
- [x] `list_dl_contents` — returns bundle list + `has_level1_match` from Level 2 index
- [x] `find_file_in_dl` — case-insensitive filename scan of `file_tree`
- [x] `find_key_in_dl` — lists INI-like files in DL tar (values need extraction first)
- [x] `extract_bundle_from_dl` — shells out to `packman.py extract`, registers result in Level 1

### Phase 4 — File Edit Tools (Group C) ✅ `tools/file_tools.py`
- [x] `read_file` with optional INI section filter; auto-detects JSON vs INI vs text
- [x] `edit_ini_key` — surgical in-place key edit; preserves comments and ordering
- [x] `edit_ini_section` — replace entire INI section
- [x] `edit_json_key` — set / append-to-array / remove with dot-notation path
- [x] `edit_manifest` — update any manifest.json field
- [x] `diff_files` — unified diff across any two bundle files

### Phase 5 — Bundle Lifecycle Tools (Group B) ✅ `tools/bundle_tools.py`
- [x] `import_bundle_tar` — extract standalone `zz*` tar, register as Level 1
- [x] `extract_bundle` — unpack packed Level 1 bundle to temp dir
- [x] `build_bundle` → `packman.py --winforce_permissions build -t vos3 -s dev`
- [x] `validate_bundle` → `packman.py validate -t vos3`
- [x] `sign_bundle` → `packman.py sign -t vos3 -s dev|prod`
- [x] `gen_removal` → `packman.py gen_removal -t vos3`

### Phase 6 — AI Assistant Integration ✅ (replaces original bridge.py plan)
- [x] `cli.py` — thin CLI entry point: `tool_name + JSON args → dispatch() → stdout JSON`
- [x] `examples/system_prompt.txt` — paste into AI assistant custom mode to activate
- [x] `examples/example_prompts.md` — 7 worked examples with actual CLI commands

**How it works:** An AI coding assistant (e.g. VS Code Copilot or any IDE AI integration) IS the LLM bridge. Paste `system_prompt.txt`
into a custom AI assistant mode. The AI assistant reasons about what tools to call, runs
`python FloatingIdeas/llm_packman/cli.py <tool> '<args_json>'` via `execute_command`,
reads the JSON output, and replies in natural language. No separate LLM subscription,
no `bridge.py`, no MCP server required.

### Phase 6b — MCP Server ✅ (optional parallel integration)
- [x] `mcp_server.py` — stdio MCP server exposing all 28 tools natively
- [x] `mcp_schema.py` — one-time conversion of `TOOL_SCHEMAS` → MCP `Tool` objects
- [x] `examples/mcp_config.json` — ready config snippets for Claude Desktop, VS Code, Cursor

**How it works:** See [MCP Server Setup](#-mcp-server-setup-optional) section below.

### Phase 7 — UI Integration
- [ ] "AI Assistant" tab added to `Package_manager-251210.py`
- [ ] Prompt input + scrollable conversation history
- [ ] Live tool call trace display

---

## 🔗 Relationship to Existing Workspace

```
c:/Copilot/New_Packman/                ← Existing workspace — NEVER modified here
├── packman.py                         ← Existing CLI entry point
├── packmanlib/                        ← Core library — imported as read-only dependency
├── packmancli/                        ← CLI commands — wrapped by tool registry
├── Package_manager-251210.py          ← Existing GUI — Phase 7 adds one tab only
├── newV5/zzNCR-EMV/...                ← Level 1 extracted bundles (read + edit)
└── FloatingIdeas/                     ← THIS PROJECT — fully sandboxed
    ├── README.md
    ├── XPI-Neo-21.4.28.1-Test-260219.tar   ← Level 2 DL tar (test input)
    └── llm_packman/
```

---

---

## 🔌 MCP Server Setup (Optional)

The MCP server is an **alternative** to the CLI bridge (`cli.py`). Both use the same
`tool_registry.py` and `workspace.py` underneath. Use whichever your org allows.

### When to use MCP vs CLI bridge

| | CLI bridge (`cli.py`) | MCP server (`mcp_server.py`) |
|--|--|--|
| Works with IDE AI integration / VS Code Copilot | ✅ via `execute_command` | ✅ via native MCP tool calling |
| Works with Claude Desktop | ❌ | ✅ |
| Works with Cursor | ❌ | ✅ |
| Requires `mcp` package | ❌ | ✅ |
| Workspace state persisted across calls | ❌ (each call loads index from file) | ✅ (in-memory for full session) |
| Fallback if MCP blocked by org | — | Yes — delete `mcp_server.py`, use `cli.py` |

---

### Step 1 — Install the MCP package

```bash
pip install mcp
```

> If `pip install mcp` fails due to org proxy/firewall, stop here and use the CLI bridge instead.

---

### Step 2 — Test the server starts

```bash
python FloatingIdeas/llm_packman/mcp_server.py
```

Expected: the process starts and waits (no output — it's listening on stdin for JSON-RPC).
Press `Ctrl+C` to stop.

If you see `ERROR: The 'mcp' package is not installed` — go back to Step 1.

---

### Step 3 — Configure your LLM host

Copy the relevant block from [`examples/mcp_config.json`](llm_packman/examples/mcp_config.json):

#### Claude Desktop

Edit `%APPDATA%\Claude\claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "packman": {
      "command": "python",
      "args": ["FloatingIdeas/llm_packman/mcp_server.py"],
      "cwd": "C:/Copilot/New_Packman"
    }
  }
}
```

Restart Claude Desktop. The 28 packman tools will appear in the tool panel.

#### VS Code (GitHub Copilot / Copilot Chat with MCP support)

Create `.vscode/mcp.json` in the workspace root:

```json
{
  "servers": {
    "packman": {
      "type": "stdio",
      "command": "python",
      "args": ["FloatingIdeas/llm_packman/mcp_server.py"],
      "cwd": "${workspaceFolder}"
    }
  }
}
```

#### Cursor

Edit `~/.cursor/mcp.json` (global) or `<project>/.cursor/mcp.json` (project-level):

```json
{
  "mcpServers": {
    "packman": {
      "command": "python",
      "args": ["FloatingIdeas/llm_packman/mcp_server.py"],
      "cwd": "C:/Copilot/New_Packman"
    }
  }
}
```

---

### Step 4 — Verify tool listing

Once connected, ask your LLM host:

> *"What packman tools are available?"*

It should list all 28 tools across Groups A–D without you doing anything else.

---

### Rollback

If MCP doesn't work in your org environment:

1. Delete `FloatingIdeas/llm_packman/mcp_server.py` and `mcp_schema.py` (optional cleanup)
2. Switch back to the CLI bridge in your AI assistant:
   ```bash
   python FloatingIdeas/llm_packman/cli.py get_workspace_snapshot '{}'
   ```
3. Paste `examples/system_prompt.txt` into your AI assistant custom mode — everything works as before.

**Nothing else changes.** `tool_registry.py`, `workspace.py`, and all `tools/*.py` are untouched by the MCP addition.

---

*Last updated: 2026-03-13*
