"""
cli.py — Command-line entry point for the llm_packman tool registry.

Usage (from the workspace root):
    python FloatingIdeas/llm_packman/cli.py <tool_name> '<json_args>'

Examples:
    python FloatingIdeas/llm_packman/cli.py get_workspace_snapshot '{}'
    python FloatingIdeas/llm_packman/cli.py open_dl_tar '{"tar_path": "FloatingIdeas/XPI-Neo-21.4.28.1-Test-260219.tar"}'
    python FloatingIdeas/llm_packman/cli.py list_dl_contents '{"dl_id": "XPI-Neo-21.4.28.1-Test-260219"}'
    python FloatingIdeas/llm_packman/cli.py find_file_in_bundles '{"filename": "CTLSCONFIG.INI"}'
    python FloatingIdeas/llm_packman/cli.py read_file '{"bundle_id": "zzNCR-FiservRC-Kiosk", "filename": "CTLSCONFIG.INI", "section": "Terminal"}'
    python FloatingIdeas/llm_packman/cli.py edit_ini_key '{"bundle_id": "zzNCR-FiservRC-Kiosk", "filename": "CTLSCONFIG.INI", "section": "Terminal", "key": "CountryCode", "value": "0840"}'

Output:
    JSON printed to stdout.
    Exit code 0 on success, 1 on error.

The workspace root is auto-detected as the parent of the FloatingIdeas/ directory
(i.e. the directory containing packman.py). WorkspaceState is loaded from the
persisted .bundle_index.json so that successive tool calls share workspace state
without needing to re-scan the filesystem each time.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def _workspace_root() -> str:
    """Resolve workspace root: parent of FloatingIdeas/ (= parent.parent of this file)."""
    here = Path(__file__).resolve()
    # cli.py is at FloatingIdeas/llm_packman/cli.py
    # workspace root is two levels up
    return str(here.parent.parent.parent)


def main() -> int:
    if len(sys.argv) < 2:
        print(json.dumps({
            "ok": False,
            "error": "Usage: cli.py <tool_name> ['{json_args}']",
            "available_tools": _tool_names(),
        }), flush=True)
        return 1

    tool_name = sys.argv[1]

    # Optional second argument: JSON args string (default to empty object)
    raw_args = sys.argv[2] if len(sys.argv) >= 3 else "{}"
    try:
        args = json.loads(raw_args)
    except json.JSONDecodeError as exc:
        print(json.dumps({
            "ok": False,
            "error": f"Invalid JSON args: {exc}",
            "received": raw_args,
        }), flush=True)
        return 1

    # Bootstrap path so llm_packman is importable regardless of cwd
    floating_ideas_dir = str(Path(__file__).resolve().parent.parent)
    if floating_ideas_dir not in sys.path:
        sys.path.insert(0, floating_ideas_dir)

    try:
        from llm_packman.workspace import WorkspaceState
        from llm_packman.tool_registry import dispatch
    except ImportError as exc:
        print(json.dumps({
            "ok": False,
            "error": f"Import failed: {exc}. Run from workspace root or add FloatingIdeas/ to PYTHONPATH.",
        }), flush=True)
        return 1

    # Load workspace state (uses persisted .bundle_index.json when available)
    ws = WorkspaceState(_workspace_root())
    ws.load_or_refresh()

    # Dispatch
    result = dispatch(ws, tool_name, args)

    print(json.dumps(result, indent=2, default=str), flush=True)
    return 0 if result.get("ok", False) else 1


def _tool_names() -> list[str]:
    """Return list of all registered tool names (best-effort, no import required)."""
    return [
        # Group A
        "open_dl_tar", "list_dl_contents", "find_file_in_dl",
        "find_key_in_dl", "extract_bundle_from_dl",
        # Group B
        "import_bundle_tar", "extract_bundle", "build_bundle",
        "validate_bundle", "sign_bundle", "gen_removal",
        # Group C
        "read_file", "read_manifest", "list_bundle_files",
        "edit_ini_key", "edit_ini_section", "edit_json_key",
        "edit_manifest", "diff_files", "get_config_summary",
        "compare_config_keys", "get_cert_info",
        # Group D
        "find_file_in_bundles", "find_key_in_bundles",
        "find_section_in_bundles", "get_workspace_snapshot",
    ]


if __name__ == "__main__":
    sys.exit(main())
