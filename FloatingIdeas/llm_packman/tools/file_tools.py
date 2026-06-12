"""
file_tools.py — Group C: File Read and Edit Tools

Tools:
  read_file          — read any file (INI, JSON, text); optional section filter
  read_manifest      — return manifest.json as structured data
  list_bundle_files  — list all files inside a bundle
  edit_ini_key       — set/add/remove a key in one INI section (atomic)
  edit_ini_section   — replace an entire INI section
  edit_json_key      — edit a JSON file: set, append-to-array, or remove
  edit_manifest      — update a manifest.json field (version, user, signers…)
  diff_files         — unified diff of two files (across bundles or DL tars)
  get_config_summary — parse config.usr1, CAMCORE.INI, camcrypto.json across
                       all extracted bundles in one shot
"""

from __future__ import annotations

import configparser
import difflib
import io
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any

from ..indexer import INI_EXTENSIONS
from ..workspace import WorkspaceState


# ──────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────

def _is_ini_file(filename: str) -> bool:
    ext = Path(filename).suffix.lower()
    return ext in {e.lower() for e in INI_EXTENSIONS} or filename.lower().endswith(".usr1")


def _require_extracted(ws: WorkspaceState, bundle_id: str) -> tuple[bool, str]:
    """Return (ok, error_message). ok=True means bundle is extracted and path exists."""
    entry = ws.get_bundle(bundle_id)
    if entry is None:
        return False, f"Bundle '{bundle_id}' not found in workspace index."
    if entry.get("state") != "extracted":
        return False, (
            f"Bundle '{bundle_id}' is packed (.tar). "
            f"Call extract_bundle first before reading/editing files."
        )
    return True, ""


def _resolve_file(ws: WorkspaceState, bundle_id: str, filename: str) -> tuple[str | None, str]:
    """Return (absolute_filepath, error). Searches recursively in the bundle dir."""
    fpath = ws.find_file_path(bundle_id, filename)
    if fpath is None:
        return None, f"File '{filename}' not found in bundle '{bundle_id}'."
    return fpath, ""


# ──────────────────────────────────────────────────────────────
# read_file
# ──────────────────────────────────────────────────────────────

def read_file(
    ws: WorkspaceState,
    bundle_id: str,
    filename: str,
    section: str | None = None,
) -> dict[str, Any]:
    """Read any file from an extracted bundle.

    For INI files with *section* specified, returns only that section's content.
    For JSON files, returns parsed dict.
    For everything else, returns raw text.

    Returns:
        { "ok": bool, "content": str|dict|list, "error": str }
    """
    ok, err = _require_extracted(ws, bundle_id)
    if not ok:
        return {"ok": False, "content": None, "error": err}

    fpath, err = _resolve_file(ws, bundle_id, filename)
    if fpath is None:
        return {"ok": False, "content": None, "error": err}

    # Use the actual on-disk filename for type detection (handles case differences)
    actual_name = Path(fpath).name
    try:
        if _is_ini_file(actual_name):
            return _read_ini(fpath, section)
        elif Path(actual_name).suffix.lower() == ".json":
            return _read_json(fpath)
        else:
            with open(fpath, encoding="utf-8", errors="replace") as fh:
                return {"ok": True, "content": fh.read(), "error": ""}
    except Exception as exc:
        return {"ok": False, "content": None, "error": str(exc)}


def _read_ini(fpath: str, section: str | None) -> dict:
    try:
        cp = configparser.RawConfigParser(strict=False)
        cp.read(fpath, encoding="utf-8")
        if section:
            if not cp.has_section(section):
                return {"ok": False, "content": None,
                        "error": f"Section '[{section}]' not found in {Path(fpath).name}."}
            lines = [f"[{section}]"]
            for k, v in cp.items(section):
                lines.append(f"{k}={v}")
            return {"ok": True, "content": "\n".join(lines), "error": ""}
        else:
            # Return full file text
            with open(fpath, encoding="utf-8", errors="replace") as fh:
                return {"ok": True, "content": fh.read(), "error": ""}
    except Exception as exc:
        return {"ok": False, "content": None, "error": str(exc)}


def _read_json(fpath: str) -> dict:
    try:
        with open(fpath, encoding="utf-8") as fh:
            data = json.load(fh)
        return {"ok": True, "content": data, "error": ""}
    except Exception as exc:
        return {"ok": False, "content": None, "error": str(exc)}


# ──────────────────────────────────────────────────────────────
# read_manifest
# ──────────────────────────────────────────────────────────────

def read_manifest(ws: WorkspaceState, bundle_id: str) -> dict[str, Any]:
    """Return manifest.json for a bundle as structured data.

    Returns:
        { "ok": bool, "manifest": dict|None, "error": str }
    """
    entry = ws.get_bundle(bundle_id)
    if entry is None:
        return {"ok": False, "manifest": None, "error": f"Bundle '{bundle_id}' not found."}

    data = ws.read_manifest(bundle_id)
    if data is None:
        return {"ok": False, "manifest": None,
                "error": f"Could not read manifest.json for '{bundle_id}'."}
    return {"ok": True, "manifest": data, "error": ""}


# ──────────────────────────────────────────────────────────────
# list_bundle_files
# ──────────────────────────────────────────────────────────────

def list_bundle_files(ws: WorkspaceState, bundle_id: str) -> dict[str, Any]:
    """List all files inside a bundle.

    Returns:
        { "ok": bool, "files": [str, ...], "state": str, "error": str }
    """
    entry = ws.get_bundle(bundle_id)
    if entry is None:
        return {"ok": False, "files": [], "state": "", "error": f"Bundle '{bundle_id}' not found."}
    return {
        "ok":    True,
        "files": entry.get("files", []),
        "state": entry.get("state", ""),
        "error": "",
    }


# ──────────────────────────────────────────────────────────────
# edit_ini_key  (atomic: read → patch section → write back)
# ──────────────────────────────────────────────────────────────

def edit_ini_key(
    ws: WorkspaceState,
    bundle_id: str,
    filename: str,
    section: str,
    key: str,
    value: str | None,   # None = delete the key
) -> dict[str, Any]:
    """Set, update or remove a single key in one INI section.

    Does a surgical in-place edit: only the target key line is changed;
    all other lines (including comments and ordering) are preserved.

    Args:
        value: new value string, or None to delete the key.

    Returns:
        { "ok": bool, "old_value": str|None, "new_value": str|None, "error": str }
    """
    ok, err = _require_extracted(ws, bundle_id)
    if not ok:
        return {"ok": False, "old_value": None, "new_value": None, "error": err}

    fpath, err = _resolve_file(ws, bundle_id, filename)
    if fpath is None:
        return {"ok": False, "old_value": None, "new_value": None, "error": err}

    try:
        old_value, new_content = _patch_ini_key(fpath, section, key, value)
        _write_file_safe(fpath, new_content)
        ws.record_edit(bundle_id, filename,
                       f"[{section}] {key}: {old_value!r} → {value!r}")
        return {"ok": True, "old_value": old_value, "new_value": value, "error": ""}
    except Exception as exc:
        return {"ok": False, "old_value": None, "new_value": None, "error": str(exc)}


def _patch_ini_key(fpath: str, section: str, key: str, value: str | None) -> tuple[str | None, str]:
    """Low-level INI patcher that preserves file formatting.

    Reads the file line by line, locates the target section, then:
    - Updates the key=value line if found
    - Appends key=value before the next section if not found (and value is not None)
    - Deletes the key line if value is None

    Returns (old_value, new_file_content).
    """
    with open(fpath, encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()

    in_target_section = False
    key_lower          = key.lower()
    section_lower      = section.lower()
    old_value: str | None = None
    key_found          = False
    new_lines: list[str] = []

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Detect section header
        m = re.match(r"^\[([^\]]+)\]", stripped)
        if m:
            sec = m.group(1)
            if in_target_section and not key_found and value is not None:
                # Key not found before section ended → append it
                new_lines.append(f"{key}={value}\n")
                key_found = True
            in_target_section = (sec.lower() == section_lower)
            new_lines.append(line)
            i += 1
            continue

        if in_target_section:
            # Check if this line is the key we want
            kv_match = re.match(r"^([^=\s][^=]*?)\s*=\s*(.*)", stripped)
            if kv_match and kv_match.group(1).lower() == key_lower:
                old_value = kv_match.group(2)
                key_found = True
                if value is not None:
                    # Replace with new value, preserving line ending
                    new_lines.append(f"{key}={value}\n")
                # else: delete (don't append the line)
                i += 1
                continue

        new_lines.append(line)
        i += 1

    # Section was the last one and key not found
    if in_target_section and not key_found and value is not None:
        new_lines.append(f"{key}={value}\n")

    # If section itself wasn't found, add it at the end
    if old_value is None and not key_found and value is not None:
        # Check if section exists at all
        has_section = any(
            re.match(r"^\[" + re.escape(section) + r"\]", l.strip(), re.IGNORECASE)
            for l in lines
        )
        if not has_section:
            new_lines.append(f"\n[{section}]\n{key}={value}\n")

    return old_value, "".join(new_lines)


# ──────────────────────────────────────────────────────────────
# edit_ini_section
# ──────────────────────────────────────────────────────────────

def edit_ini_section(
    ws: WorkspaceState,
    bundle_id: str,
    filename: str,
    section: str,
    new_content: str,
) -> dict[str, Any]:
    """Replace an entire INI section with new content.

    *new_content* should be the key=value lines only (no [section] header).

    Returns:
        { "ok": bool, "error": str }
    """
    ok, err = _require_extracted(ws, bundle_id)
    if not ok:
        return {"ok": False, "error": err}

    fpath, err = _resolve_file(ws, bundle_id, filename)
    if fpath is None:
        return {"ok": False, "error": err}

    try:
        with open(fpath, encoding="utf-8", errors="replace") as fh:
            lines = fh.readlines()

        section_lower   = section.lower()
        in_target       = False
        new_lines: list[str] = []
        section_written = False

        for line in lines:
            stripped = line.strip()
            m = re.match(r"^\[([^\]]+)\]", stripped)
            if m:
                sec = m.group(1)
                if in_target:
                    # Leaving target section — write it now
                    new_lines.append(f"[{section}]\n")
                    for kv_line in new_content.splitlines():
                        new_lines.append(kv_line + "\n")
                    new_lines.append("\n")
                    section_written = True
                    in_target       = False
                if sec.lower() == section_lower:
                    in_target = True
                    continue   # skip the old header — we'll write new one above
            if not in_target:
                new_lines.append(line)

        # Handle section at end-of-file
        if in_target and not section_written:
            new_lines.append(f"[{section}]\n")
            for kv_line in new_content.splitlines():
                new_lines.append(kv_line + "\n")
            section_written = True

        # Section didn't exist → append it
        if not section_written:
            new_lines.append(f"\n[{section}]\n")
            for kv_line in new_content.splitlines():
                new_lines.append(kv_line + "\n")

        _write_file_safe(fpath, "".join(new_lines))
        ws.record_edit(bundle_id, filename, f"Replaced section [{section}]")
        return {"ok": True, "error": ""}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ──────────────────────────────────────────────────────────────
# edit_json_key
# ──────────────────────────────────────────────────────────────

def edit_json_key(
    ws: WorkspaceState,
    bundle_id: str,
    filename: str,
    key_path: str,
    operation: str,
    value: Any,
) -> dict[str, Any]:
    """Edit a JSON file.

    Args:
        key_path:  dot-notation path to the target key, e.g. "bin_ranges" or "config.timeout".
                   Use empty string "" to target the root object.
        operation: one of:
                     "set"    — set key_path to value (creates if missing)
                     "append" — append value (or extend if list) to the array at key_path
                     "remove" — remove value from the array at key_path,
                                or delete the key if value is None

    Returns:
        { "ok": bool, "old_value": Any, "new_value": Any, "error": str }
    """
    ok, err = _require_extracted(ws, bundle_id)
    if not ok:
        return {"ok": False, "old_value": None, "new_value": None, "error": err}

    fpath, err = _resolve_file(ws, bundle_id, filename)
    if fpath is None:
        return {"ok": False, "old_value": None, "new_value": None, "error": err}

    try:
        with open(fpath, encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as exc:
        return {"ok": False, "old_value": None, "new_value": None, "error": str(exc)}

    try:
        old_value, data = _apply_json_operation(data, key_path, operation, value)
    except Exception as exc:
        return {"ok": False, "old_value": None, "new_value": None, "error": str(exc)}

    try:
        _write_file_safe(fpath, json.dumps(data, indent=2) + "\n")
    except Exception as exc:
        return {"ok": False, "old_value": None, "new_value": None, "error": str(exc)}

    # Resolve new value for reporting
    try:
        new_value = _json_get(data, key_path)
    except Exception:
        new_value = value

    ws.record_edit(bundle_id, filename,
                   f"JSON {operation} [{key_path}]: {old_value!r} → {new_value!r}")
    return {"ok": True, "old_value": old_value, "new_value": new_value, "error": ""}


def _json_get(data: Any, key_path: str) -> Any:
    """Navigate dot-notation key_path in nested dict/list and return value."""
    if not key_path:
        return data
    parts = key_path.split(".")
    node  = data
    for p in parts:
        if isinstance(node, dict):
            node = node[p]
        else:
            raise KeyError(f"Cannot navigate into {type(node).__name__} with key '{p}'")
    return node


def _json_set(data: Any, key_path: str, value: Any) -> Any:
    """Set value at dot-notation key_path, creating intermediate dicts as needed."""
    if not key_path:
        return value
    parts  = key_path.split(".")
    node   = data
    for p in parts[:-1]:
        if not isinstance(node, dict):
            raise ValueError(f"Path '{p}' does not point to a dict.")
        if p not in node:
            node[p] = {}
        node = node[p]
    if not isinstance(node, dict):
        raise ValueError(f"Final container is not a dict.")
    node[parts[-1]] = value
    return data


def _apply_json_operation(
    data: Any, key_path: str, operation: str, value: Any
) -> tuple[Any, Any]:
    """Apply operation and return (old_value, updated_data)."""
    operation = operation.lower()

    if operation == "set":
        try:
            old_value = _json_get(data, key_path)
        except (KeyError, TypeError):
            old_value = None
        data = _json_set(data, key_path, value)
        return old_value, data

    elif operation == "append":
        try:
            target = _json_get(data, key_path)
        except (KeyError, TypeError):
            target = []

        old_value = list(target) if isinstance(target, list) else target

        if not isinstance(target, list):
            raise ValueError(
                f"Cannot append: value at '{key_path}' is {type(target).__name__}, not a list."
            )
        if isinstance(value, list):
            target.extend(value)
        else:
            target.append(value)
        data = _json_set(data, key_path, target)
        return old_value, data

    elif operation == "remove":
        try:
            target = _json_get(data, key_path)
        except (KeyError, TypeError):
            return None, data

        old_value = list(target) if isinstance(target, list) else target

        if value is None:
            # Delete the key entirely
            parts = key_path.split(".")
            if len(parts) == 1:
                if isinstance(data, dict):
                    data.pop(parts[0], None)
            else:
                parent = _json_get(data, ".".join(parts[:-1]))
                if isinstance(parent, dict):
                    parent.pop(parts[-1], None)
        elif isinstance(target, list):
            if isinstance(value, list):
                for v in value:
                    while v in target:
                        target.remove(v)
            else:
                while value in target:
                    target.remove(value)
            data = _json_set(data, key_path, target)
        else:
            raise ValueError(
                f"Cannot remove from {type(target).__name__} at '{key_path}'."
            )
        return old_value, data

    else:
        raise ValueError(f"Unknown operation '{operation}'. Use 'set', 'append', or 'remove'.")


# ──────────────────────────────────────────────────────────────
# edit_manifest
# ──────────────────────────────────────────────────────────────

def edit_manifest(
    ws: WorkspaceState,
    bundle_id: str,
    field: str,
    value: Any,
) -> dict[str, Any]:
    """Update a top-level field in manifest.json.

    Common fields: "version", "user", "signers", "name".

    Returns:
        { "ok": bool, "old_value": Any, "new_value": Any, "error": str }
    """
    ok, err = _require_extracted(ws, bundle_id)
    if not ok:
        return {"ok": False, "old_value": None, "new_value": None, "error": err}

    data = ws.read_manifest(bundle_id)
    if data is None:
        return {"ok": False, "old_value": None, "new_value": None,
                "error": f"Could not read manifest.json for '{bundle_id}'."}

    old_value = data.get(field)
    data[field] = value

    if not ws.write_manifest(bundle_id, data):
        return {"ok": False, "old_value": old_value, "new_value": None,
                "error": "Failed to write manifest.json."}

    ws.record_edit(bundle_id, "manifest.json",
                   f"manifest.{field}: {old_value!r} → {value!r}")
    return {"ok": True, "old_value": old_value, "new_value": value, "error": ""}


# ──────────────────────────────────────────────────────────────
# diff_files
# ──────────────────────────────────────────────────────────────

def diff_files(
    ws: WorkspaceState,
    bundle_id_a: str,
    filename_a: str,
    bundle_id_b: str,
    filename_b: str,
) -> dict[str, Any]:
    """Return a unified diff between two files (which may be in different bundles).

    Returns:
        { "ok": bool, "diff": str, "identical": bool, "error": str }
    """
    def _get_lines(bid: str, fname: str) -> tuple[list[str] | None, str]:
        ok, err = _require_extracted(ws, bid)
        if not ok:
            return None, err
        fpath, err = _resolve_file(ws, bid, fname)
        if fpath is None:
            return None, err
        try:
            with open(fpath, encoding="utf-8", errors="replace") as fh:
                return fh.readlines(), ""
        except Exception as exc:
            return None, str(exc)

    lines_a, err = _get_lines(bundle_id_a, filename_a)
    if lines_a is None:
        return {"ok": False, "diff": "", "identical": False, "error": err}

    lines_b, err = _get_lines(bundle_id_b, filename_b)
    if lines_b is None:
        return {"ok": False, "diff": "", "identical": False, "error": err}

    label_a = f"{bundle_id_a}/{filename_a}"
    label_b = f"{bundle_id_b}/{filename_b}"

    diff_lines = list(difflib.unified_diff(
        lines_a, lines_b,
        fromfile=label_a,
        tofile=label_b,
        lineterm="",
    ))

    diff_text = "\n".join(diff_lines)
    return {
        "ok":        True,
        "diff":      diff_text,
        "identical": len(diff_lines) == 0,
        "error":     "",
    }


# ──────────────────────────────────────────────────────────────
# get_config_summary
# ──────────────────────────────────────────────────────────────

_CONFIG_TARGETS: list[dict] = [
    {
        "key":      "config_usr1",
        "filename": "config.usr1",
        "mode":     "ini_all_sections",
    },
    {
        "key":      "camcore_ini",
        "filename": "CAMCORE.INI",
        "mode":     "ini_all_sections",
    },
    {
        "key":      "camcrypto_json",
        "filename": "camcrypto.json",
        "mode":     "json",
    },
]


def _parse_ini_all_sections(fpath: str) -> dict[str, dict[str, str]]:
    """Parse every section of an INI file into {section: {key: value}}."""
    cp = configparser.RawConfigParser(strict=False)
    cp.read(fpath, encoding="utf-8")
    result: dict[str, dict[str, str]] = {}
    for section in cp.sections():
        result[section] = dict(cp.items(section))
    return result


def get_config_summary(
    ws: WorkspaceState,
    bundle_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Parse frequently-changed config files across all (or selected) extracted bundles.

    Scans for:
      • ``config.usr1``   — all INI sections returned as ``{section: {key: value}}``
      • ``CAMCORE.INI``   — all INI sections returned as ``{section: {key: value}}``
      • ``camcrypto.json``— full JSON object

    Args:
        bundle_ids: Optional list of bundle IDs to restrict the scan.
                    If omitted or empty, all extracted bundles are scanned.

    Returns::

        {
          "ok": True,
          "summary": {
            "config_usr1": {
              "bundle_id": "...",
              "version":   "...",
              "path":      "...",
              "sections":  { "<section>": { "<key>": "<value>", ... }, ... }
            },
            "camcore_ini":   { ... same shape ... },
            "camcrypto_json": {
              "bundle_id": "...",
              "version":   "...",
              "path":      "...",
              "data":      { ... }
            },
            "not_found": ["camcrypto_json"]   # keys whose file was not in any bundle
          },
          "error": ""
        }
    """
    # Determine candidate bundles
    all_bundles = ws.all_bundles()
    if bundle_ids:
        candidates = {bid: all_bundles[bid] for bid in bundle_ids if bid in all_bundles}
    else:
        candidates = {bid: entry for bid, entry in all_bundles.items()
                      if entry.get("state") == "extracted"}

    summary: dict[str, Any] = {}
    not_found: list[str] = []

    for target in _CONFIG_TARGETS:
        result_key = target["key"]
        filename   = target["filename"]
        mode       = target["mode"]

        # Collect all bundles that have this file, then pick the best one.
        # "Best" for INI = bundle with most total keys (richest config wins).
        matches: list[tuple[str, str, dict]] = []   # (bid, fpath, manifest)
        for bid, entry in candidates.items():
            if entry.get("state") != "extracted":
                continue
            fpath = ws.find_file_path(bid, filename)
            if fpath is None:
                continue
            manifest = ws.read_manifest(bid) or {}
            matches.append((bid, fpath, manifest))

        if not matches:
            not_found.append(result_key)
            continue

        # Rank: for INI prefer the bundle with the most key/value pairs.
        def _rank(m: tuple) -> int:
            _bid, _fpath, _manifest = m
            if mode != "ini_all_sections":
                return 0
            try:
                secs = _parse_ini_all_sections(_fpath)
                return -sum(len(v) for v in secs.values())
            except Exception:
                return 0

        matches.sort(key=_rank)
        bid, fpath, manifest = matches[0]
        version = manifest.get("version", "")

        try:
            if mode == "ini_all_sections":
                sections = _parse_ini_all_sections(fpath)
                summary[result_key] = {
                    "bundle_id": bid,
                    "version":   version,
                    "path":      fpath,
                    "sections":  sections,
                }
            elif mode == "json":
                with open(fpath, encoding="utf-8") as fh:
                    data = json.load(fh)
                summary[result_key] = {
                    "bundle_id": bid,
                    "version":   version,
                    "path":      fpath,
                    "data":      data,
                }
        except Exception as exc:
            summary[result_key] = {
                "bundle_id": bid,
                "version":   version,
                "path":      fpath,
                "error":     str(exc),
            }

    return {
        "ok":      True,
        "summary": {**summary, "not_found": not_found},
        "error":   "",
    }


# ──────────────────────────────────────────────────────────────
# Internal helpers
# ──────────────────────────────────────────────────────────────

def _write_file_safe(fpath: str, content: str) -> None:
    """Write content to file atomically (write to .tmp then rename)."""
    tmp_path = fpath + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as fh:
            fh.write(content)
        shutil.move(tmp_path, fpath)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


# ──────────────────────────────────────────────────────────────
# compare_config_keys
# ──────────────────────────────────────────────────────────────

def compare_config_keys(
    ws: WorkspaceState,
    bundle_id_a: str,
    filename_a: str,
    bundle_id_b: str,
    filename_b: str,
) -> dict[str, Any]:
    """Compare INI keys between two config files across any two bundles.

    Returns three groups (all key comparisons are case-insensitive):
      - ``common``       — keys present in both files, with both values
      - ``only_in_a``    — keys only in file A (with value)
      - ``only_in_b``    — keys only in file B (with value)
      - ``value_differs``— subset of common where the values differ

    Args:
        bundle_id_a / filename_a: first  bundle + filename (INI)
        bundle_id_b / filename_b: second bundle + filename (INI)

    Returns::

        {
          "ok": true,
          "file_a": "<bundle_id_a>/<filename_a>",
          "file_b": "<bundle_id_b>/<filename_b>",
          "common":        { "<key>": {"a": "<val>", "b": "<val>"}, ... },
          "value_differs": { "<key>": {"a": "<val>", "b": "<val>"}, ... },
          "only_in_a":     { "<key>": "<val>", ... },
          "only_in_b":     { "<key>": "<val>", ... },
          "error": ""
        }
    """
    def _load_ini_flat(bundle_id: str, filename: str) -> tuple[dict[str, str] | None, str]:
        """Load an INI file from a bundle into a flat {key_lower: value} dict."""
        ok, err = _require_extracted(ws, bundle_id)
        if not ok:
            return None, err
        fpath, err = _resolve_file(ws, bundle_id, filename)
        if fpath is None:
            return None, err
        try:
            secs = _parse_ini_all_sections(fpath)
            flat: dict[str, str] = {}
            for sec_data in secs.values():
                for k, v in sec_data.items():
                    flat[k.lower()] = v
            return flat, ""
        except Exception as exc:
            return None, str(exc)

    flat_a, err = _load_ini_flat(bundle_id_a, filename_a)
    if flat_a is None:
        return {"ok": False, "error": f"{bundle_id_a}/{filename_a}: {err}"}

    flat_b, err = _load_ini_flat(bundle_id_b, filename_b)
    if flat_b is None:
        return {"ok": False, "error": f"{bundle_id_b}/{filename_b}: {err}"}

    keys_a = set(flat_a)
    keys_b = set(flat_b)

    common: dict[str, dict] = {}
    value_differs: dict[str, dict] = {}
    for k in sorted(keys_a & keys_b):
        entry = {"a": flat_a[k], "b": flat_b[k]}
        common[k] = entry
        if flat_a[k] != flat_b[k]:
            value_differs[k] = entry

    only_in_a = {k: flat_a[k] for k in sorted(keys_a - keys_b)}
    only_in_b = {k: flat_b[k] for k in sorted(keys_b - keys_a)}

    return {
        "ok":           True,
        "file_a":       f"{bundle_id_a}/{filename_a}",
        "file_b":       f"{bundle_id_b}/{filename_b}",
        "common":       common,
        "value_differs": value_differs,
        "only_in_a":    only_in_a,
        "only_in_b":    only_in_b,
        "error":        "",
    }


# ──────────────────────────────────────────────────────────────────────────────
# get_cert_info
# ──────────────────────────────────────────────────────────────────────────────

def _parse_cms_file(cms_path: str) -> dict:
    """Parse a single .cms DER file.  Returns a dict with subject_cn, issuer_cn,
    signature_algorithm, signer_type, platform, sponsor_id, status, and error."""
    result: dict = {
        "cms_file":           cms_path,
        "subject_cn":         None,
        "issuer_cn":          None,
        "signature_algorithm": None,
        "signer_type":        None,
        "platform":           None,
        "sponsor_id":         None,
        "status":             "UNKNOWN",
        "error":              "",
    }
    try:
        from packmanlib.asn1.cmssignature import CmsSignature
        raw = open(cms_path, "rb").read()
        cmsobj = CmsSignature()
        cmsobj.parse(raw)

        result["subject_cn"]          = cmsobj.get_subject_common_name() or ""
        result["issuer_cn"]           = cmsobj.get_issuer_common_name()  or ""
        result["signature_algorithm"] = str(cmsobj.get_signature_algorithm() or "")
        result["platform"]            = str(cmsobj.get_platform() or "")
        result["sponsor_id"]          = str(cmsobj.get_sponsorid() or "")
        result["signer_type"]         = "SPONSOR" if cmsobj.is_sponsor() else str(cmsobj.get_signer() or "")

        # FAIL = dev-only "Customer Dev" issuer must not appear in production
        ic = result["issuer_cn"]
        result["status"] = "FAIL" if ic and "Customer Dev" in ic else "PASS"

    except Exception as exc:
        result["error"]  = str(exc)
        result["status"] = "ERROR"

    return result


def get_cert_info(
    ws,
    bundle_id: str | None = None,
) -> dict:
    """Scan extracted bundle(s) for ``manifest.json.1.cms`` and ``manifest.json.2.cms``
    files and return parsed certificate details for each.

    Args:
        bundle_id: If given, scan only that bundle.  If ``None`` (or omitted),
                   scan **all** currently extracted bundles.

    Returns a dict::

        {
          "ok": true,
          "certs": [
            {
              "bundle_id": "zzNCR-configusr1",
              "cms_file":  "manifest.json.1.cms",
              "subject_cn": "...",
              "issuer_cn":  "...",
              "signature_algorithm": "...",
              "signer_type": "...",
              "platform": "...",
              "sponsor_id": "...",
              "status": "PASS",   // "PASS" | "FAIL" | "ERROR"
              "error": ""
            },
            ...
          ],
          "summary": {
            "total": 4,
            "pass":  4,
            "fail":  0,
            "error": 0
          },
          "error": ""
        }
    """
    import os

    # Resolve the set of bundle_ids to scan
    if bundle_id:
        ids_to_scan = [bundle_id]
    else:
        ids_to_scan = list(ws.all_bundles().keys())

    if not ids_to_scan:
        return {"ok": False, "certs": [], "summary": {}, "error": "No extracted bundles found in workspace."}

    certs: list[dict] = []

    for bid in sorted(ids_to_scan):
        bpath = ws.bundle_path(bid)
        if not bpath or not os.path.isdir(bpath):
            # Bundle not extracted — skip silently unless explicitly requested
            if bundle_id:
                return {
                    "ok": False,
                    "certs": [],
                    "summary": {},
                    "error": f"Bundle '{bid}' is not extracted. Run extract_bundle first.",
                }
            continue

        # Walk only the top-level bundle directory for the two known .cms files
        for cms_name in ("manifest.json.1.cms", "manifest.json.2.cms"):
            cms_path = os.path.join(bpath, cms_name)
            if not os.path.isfile(cms_path):
                continue

            parsed = _parse_cms_file(cms_path)
            # Store only the filename, not the full path, to keep output concise
            parsed["bundle_id"] = bid
            parsed["cms_file"]  = cms_name
            certs.append(parsed)

    total = len(certs)
    pass_n  = sum(1 for c in certs if c["status"] == "PASS")
    fail_n  = sum(1 for c in certs if c["status"] == "FAIL")
    error_n = sum(1 for c in certs if c["status"] == "ERROR")

    return {
        "ok":      True,
        "certs":   certs,
        "summary": {"total": total, "pass": pass_n, "fail": fail_n, "error": error_n},
        "error":   "",
    }
