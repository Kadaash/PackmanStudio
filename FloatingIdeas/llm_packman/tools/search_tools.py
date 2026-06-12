"""
search_tools.py — Group D: Search and Discovery Tools

Tools:
  find_file_in_bundles   — which Level 1 bundles contain a given filename
  find_key_in_bundles    — all Level 1 bundles/files with an INI key + values
  find_section_in_bundles — all Level 1 bundles with a given INI section
  get_workspace_snapshot  — full summary of both levels + recent edits

All tools operate against the in-memory index (no live filesystem scan at call
time, except find_key_in_bundles which must open files to read key values).
"""

from __future__ import annotations

import configparser
import os
from pathlib import Path
from typing import Any

from ..indexer import INI_EXTENSIONS, _read_ini_section_with_keys
from ..workspace import WorkspaceState


# ──────────────────────────────────────────────────────────────
# find_file_in_bundles
# ──────────────────────────────────────────────────────────────

def find_file_in_bundles(
    ws: WorkspaceState,
    filename: str,
    prefix_filter: str | None = None,
) -> list[dict]:
    """Return the list of Level 1 bundles that contain *filename*.

    Args:
        ws:            workspace state
        filename:      exact filename to search (case-insensitive on Windows)
        prefix_filter: optional prefix ("z", "zz", "zzz") to narrow results

    Returns:
        [{ "bundle_id": str, "state": str, "path": str }, ...]
    """
    results = []
    filename_lower = filename.lower()

    for bid, entry in ws.all_bundles().items():
        if prefix_filter and entry.get("prefix", "") != prefix_filter:
            continue

        files_lower = [f.lower() for f in entry.get("files", [])]
        if filename_lower in files_lower:
            # Resolve actual path if extracted
            actual_path = None
            if entry.get("state") == "extracted":
                actual_path = ws.find_file_path(bid, filename)
                if actual_path is None:
                    # Try case-insensitive match
                    for f in entry.get("files", []):
                        if f.lower() == filename_lower:
                            actual_path = ws.find_file_path(bid, f)
                            break

            results.append({
                "bundle_id": bid,
                "state":     entry.get("state", ""),
                "bundle_path": entry.get("path", ""),
                "file_path": actual_path,
            })

    return results


# ──────────────────────────────────────────────────────────────
# find_key_in_bundles
# ──────────────────────────────────────────────────────────────

def find_key_in_bundles(
    ws: WorkspaceState,
    key: str,
    section: str | None = None,
    prefix_filter: str | None = None,
) -> list[dict]:
    """Return all Level 1 bundles/files containing an INI key, with their values.

    Only works for *extracted* bundles (packed bundles don't have indexed sections).
    For each match returns: bundle_id, file, section, key, value.

    Args:
        ws:            workspace state
        key:           INI key name (case-insensitive)
        section:       optional section filter (case-insensitive)
        prefix_filter: optional prefix filter

    Returns:
        [{ "bundle_id", "file", "section", "key", "value" }, ...]
    """
    results = []
    key_lower = key.lower()

    for bid, entry in ws.all_bundles().items():
        if prefix_filter and entry.get("prefix", "") != prefix_filter:
            continue
        if entry.get("state") != "extracted":
            continue

        ini_sections_map = entry.get("ini_sections", {})
        # ini_sections_map: { full_file_path: [section, ...], ... }
        for fpath, sections in ini_sections_map.items():
            fname = Path(fpath).name
            for sec in sections:
                if section and sec.lower() != section.lower():
                    continue
                kv = _read_ini_section_with_keys(fpath, sec)
                for k, v in kv.items():
                    if k.lower() == key_lower:
                        results.append({
                            "bundle_id": bid,
                            "file":      fname,
                            "section":   sec,
                            "key":       k,
                            "value":     v,
                        })

    return results


# ──────────────────────────────────────────────────────────────
# find_section_in_bundles
# ──────────────────────────────────────────────────────────────

def find_section_in_bundles(
    ws: WorkspaceState,
    section: str,
    prefix_filter: str | None = None,
) -> list[dict]:
    """Return all Level 1 bundles that contain a given INI section name.

    Works for extracted bundles only (sections are indexed at scan time).

    Args:
        ws:            workspace state
        section:       INI section name (case-insensitive)
        prefix_filter: optional prefix filter

    Returns:
        [{ "bundle_id": str, "file": str, "section": str }, ...]
    """
    results = []
    section_lower = section.lower()

    for bid, entry in ws.all_bundles().items():
        if prefix_filter and entry.get("prefix", "") != prefix_filter:
            continue

        ini_sections_map = entry.get("ini_sections", {})
        for fpath, sections in ini_sections_map.items():
            fname = Path(fpath).name
            for sec in sections:
                if sec.lower() == section_lower:
                    results.append({
                        "bundle_id": bid,
                        "file":      fname,
                        "section":   sec,
                        "file_path": fpath,
                    })

    return results


# ──────────────────────────────────────────────────────────────
# get_workspace_snapshot
# ──────────────────────────────────────────────────────────────

def get_workspace_snapshot(ws: WorkspaceState) -> dict[str, Any]:
    """Return a compact summary of the workspace suitable for LLM context.

    Returns:
        {
          "workspace_root": str,
          "level1_bundles": [{ "id", "prefix", "state", "version", "files" }, ...],
          "level2_dl_tars": [{ "id", "bundle_count", "bundles", "has_level1_match" }, ...],
          "recent_edits":   [last 10 edits],
        }
    """
    return ws.snapshot()
