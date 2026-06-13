# PackmanStudio — VOS3 Bundle & DL Tar Management Toolchain

![Version](https://img.shields.io/badge/version-1.9.3-blue)
![Python](https://img.shields.io/badge/python-%3E%3D3.8-brightgreen)
![License](https://img.shields.io/badge/license-Proprietary-red)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-lightgrey)

A professional toolchain for authoring, packaging, signing, validating, and delivering **VOS3 bundles and DL tar files**. Packman covers the full bundle lifecycle — from individual config edits and differential builds through to signed delivery tars — and exposes all operations via a CLI, a Flask web UI, and an MCP server for AI-assisted workflows.

---

## Features

### CLI Commands
- **`build`** — Pack a bundle directory into a signed `.tar` (VOS3 format)
- **`validate`** — Schema and structural validation of a bundle before signing
- **`sign`** — CMS/APK dev or prod signing of a bundle tar
- **`list`** — List contents of a bundle or DL tar
- **`stat`** — Display metadata and signing status of a bundle
- **`extract`** — Extract one or all bundles from a DL tar
- **`merge`** — Merge updated bundles back into an existing DL tar
- **`gen_diff`** — Generate a differential (patch) bundle between two versions
- **`gen_removal`** — Generate a `_remove` companion bundle for clean uninstall
- **`index`** — Build or refresh the workspace bundle index (`.bundle_index.json`)
- **`ui`** — Launch the Flask web UI

### Web UI (Flask)
- Browser-based interface for bundle browsing, building, signing, and DL tar inspection
- Accessible at `http://localhost:5000` after running `python packman.py ui`

### Dev Signing
- CMS signing for VOS3 bundles
- APK signing support
- Dev and production certificate paths configurable per project

### MCP Server — AI-Assisted Workflows
- Full Model Context Protocol server exposing **28 packman tools** to any MCP-capable LLM host (Claude Desktop, VS Code Copilot, Cursor)
- Enables natural-language commands: *"Change Mastercard CVMLimit to 000000020000 in zzNCR-FiservRC-Kiosk"*, *"What bundles are inside this DL tar?"*, *"Which bundles contain CountryCode and what are their values?"*
- Operates at two levels: **individual bundles** (Level 1) and **assembled DL tar deliveries** (Level 2)

---

## Requirements

- **Python ≥ 3.8**

### Core dependencies

| Package | Min version |
|---|---|
| `jsonschema` | ≥ 3.2.0 |
| `pyelftools` | ≥ 0.27 |
| `greenery` | ≥ 4.1.0 |
| `asn1crypto` | ≥ 1.4.0 |
| `numpy` | ≥ 1.21.5 |
| `bsdiff4` | ≥ 1.2.4 |

### Optional — Web UI

| Package | Min version |
|---|---|
| `Flask` | ≥ 2.0.2 |
| `Werkzeug` | ≥ 2.0.2 |

### Optional — MCP Server

| Package | Notes |
|---|---|
| `mcp` | Install via `pip install mcp`; required only for the AI integration layer |

---

## Installation

### Core toolchain

```bash
pip install -e .
```

### With Web UI

```bash
pip install -e ".[ui]"
```

### With MCP Server (AI integration)

```bash
pip install -e ".[ui]"
pip install mcp
```

---

## CLI Usage

```bash
python packman.py <command> -h
```

### Available commands

| Command | Description |
|---|---|
| `build` | Pack a bundle directory into a VOS3-format `.tar` |
| `validate` | Validate bundle structure and schema |
| `sign` | Sign a bundle tar (dev or prod) |
| `list` | List contents of a bundle or DL tar |
| `stat` | Show metadata and signing status |
| `extract` | Extract bundle(s) from a DL tar |
| `merge` | Merge updated bundles into a DL tar |
| `gen_diff` | Generate a differential/patch bundle |
| `gen_removal` | Generate a removal companion bundle |
| `index` | Build or refresh the workspace index |
| `ui` | Launch the Flask web UI |

### Examples

```bash
# Validate a bundle directory
python packman.py validate -t vos3 -i newV5/zzNCR-EMV/zzNCR-FiservRC-Kiosk

# Build and sign with dev certificate
python packman.py build -t vos3 -s dev -i newV5/zzNCR-EMV/zzNCR-FiservRC-Kiosk -d output/zzNCR-FiservRC-Kiosk.tar

# Extract a specific bundle from a DL tar
python packman.py extract -t vos3 -d MyDelivery.tar -o ./extracted/ -f

# Generate a removal bundle
python packman.py gen_removal -t vos3 -i newV5/zzNCR-EMV/zzNCR-FiservRC-Kiosk -d output/

# Generate a differential bundle
python packman.py gen_diff -t vos3 -b old_bundle.tar -n new_bundle.tar -d output/
```

---

## Web UI

Launch the Flask-based web interface:

```bash
python packman.py ui
```

Then open `http://localhost:5000` in your browser. The UI provides:

- Bundle browser and inspector
- One-click build, validate, and sign operations
- DL tar inspection and bundle extraction
- Merge workflow for updating bundles inside a delivery tar

> Requires the `[ui]` extras: `pip install -e ".[ui]"`

---

## MCP Server — AI Integration

The MCP server (`FloatingIdeas/llm_packman/mcp_server.py`) exposes the full packman toolchain to any MCP-compatible LLM host. The server runs over **stdio** and registers **28 tools** across four groups.

### Available MCP Tools

| Tool | Group | Description |
|---|---|---|
| `open_dl_tar` | DL Tar | Load a DL tar and read its bundle list |
| `list_dl_contents` | DL Tar | List all bundles inside a DL tar |
| `extract_bundle_from_dl` | DL Tar | Pull one bundle out of a DL tar for editing |
| `read_manifest` | File | Return `manifest.json` as structured data |
| `list_bundle_files` | File | List all files inside a bundle |
| `read_file` | File | Read any file (INI, JSON, text); optional section filter |
| `edit_ini_key` | File | Set/add/remove a key in one INI section |
| `edit_manifest` | File | Update a manifest field (version, user, signers…) |
| `get_cert_info` | Sign | Show certificate details for a signed bundle |
| `sign_bundle` | Bundle | Sign a bundle with dev or prod certificate |
| `gen_removal` | Bundle | Generate a `_remove` companion bundle |
| `find_key_in_bundles` | Search | Find an INI key across all Level 1 bundles with values |

> The full set of 28 tools also includes: `find_file_in_dl`, `find_key_in_dl`, `import_bundle_tar`, `extract_bundle`, `build_bundle`, `validate_bundle`, `edit_ini_section`, `edit_json_key`, `diff_files`, `find_file_in_bundles`, `find_section_in_bundles`, `get_workspace_snapshot`.

### Configuration in `.kitpilot/mcp.json`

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

### Configuration for Claude Desktop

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

### Configuration for VS Code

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

### Example AI Prompt Flow

```
You:     "Change Mastercard CVMLimit to 000000020000 in zzNCR-FiservRC-Kiosk"

AI  →    find_key_in_bundles {"key": "CVMLimit", "prefix_filter": "zz"}
         read_file {"bundle_id": "zzNCR-FiservRC-Kiosk", "filename": "CTLSCONFIG.INI", "section": "Mastercard.Config"}
         edit_ini_key {"bundle_id": "zzNCR-FiservRC-Kiosk", "filename": "CTLSCONFIG.INI",
                       "section": "Mastercard.Config", "key": "CVMLimit", "value": "000000020000"}
         validate_bundle {"bundle_id": "zzNCR-FiservRC-Kiosk"}
         build_bundle {"bundle_id": "zzNCR-FiservRC-Kiosk", "output_name": "zzNCR-FiservRC-Kiosk-updated.tar"}

Reply:   "Done. Changed CVMLimit from 000000010000 → 000000020000 in [Mastercard.Config]
          of CTLSCONFIG.INI. Rebuilt as zzNCR-FiservRC-Kiosk-updated.tar."
```

For the full set of worked examples, see [`FloatingIdeas/llm_packman/examples/example_prompts.md`](FloatingIdeas/llm_packman/examples/example_prompts.md).

---

## Project Structure

```
PackmanStudio/
├── packman.py                    ← CLI entry point
├── packmanlib/                   ← Core library (signing, validation, packaging)
├── packmancli/                   ← CLI command implementations
├── packmanweb/                   ← Flask web UI
├── setup.py                      ← Package metadata and dependencies
├── FloatingIdeas/
│   └── llm_packman/
│       ├── mcp_server.py         ← MCP server entry point
│       ├── tool_registry.py      ← 28 tools + central dispatcher
│       ├── workspace.py          ← Workspace state and index management
│       ├── tools/
│       │   ├── dl_tools.py       ← Group A: DL tar operations
│       │   ├── bundle_tools.py   ← Group B: Bundle lifecycle
│       │   ├── file_tools.py     ← Group C: File read/edit
│       │   └── search_tools.py   ← Group D: Search and discovery
│       └── examples/
│           ├── example_prompts.md
│           └── mcp_config.json
└── README.md                     ← This file
```

---

## License

### Packman Engine
Proprietary — Copyright Verifone, Inc. All rights reserved.

The core packman engine (`packman.py`, `packmanlib/`, `packmancli/`, `packmanweb/`) is proprietary software owned by Verifone, Inc. Unauthorized copying, modification, distribution, or use of this software, in whole or in part, is strictly prohibited without the express written consent of Verifone, Inc.

### MCP Server & AI Integration Layer
Copyright © 2025 Prashant Tewari. All rights reserved.

The MCP server and AI integration layer (`FloatingIdeas/llm_packman/`) was independently developed by Prashant Tewari and is not affiliated with or endorsed by Verifone, Inc.
