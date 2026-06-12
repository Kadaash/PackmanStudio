"""
dl_tools.py — Group A: DL Tar Operations (Level 2)

Tools:
  open_dl_tar            — load a DL tar, read its bundle list, add to Level 2 index
  list_dl_contents       — list all bundles inside a DL tar (name, version, user)
  find_file_in_dl        — which bundle(s) inside a DL contain a given filename
  find_key_in_dl         — which bundle(s) inside a DL contain an INI key
  extract_bundle_from_dl — pull one bundle out of a DL tar for Level 1 editing

All Level 2 operations work against the indexed file_tree (built via
tarfile.getmembers() at open time) — no full extraction is required for
open/list/find operations.  Only extract_bundle_from_dl shells out to
packman.py.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from ..workspace import WorkspaceState


# ──────────────────────────────────────────────────────────────
# Internal: packman.py runner
# ──────────────────────────────────────────────────────────────

def _packman_script() -> str:
    """Return the absolute path to packman.py (three levels up from this file)."""
    # dl_tools.py → tools/ → llm_packman/ → FloatingIdeas/ → workspace root
    here = Path(__file__).resolve()
    return str(here.parent.parent.parent.parent / "packman.py")


def _run_packman(args: list[str], use_winforce: bool = False) -> dict[str, Any]:
    """Run packman.py via subprocess.

    Returns:
        { "ok": bool, "returncode": int, "stdout": str, "stderr": str }
    """
    script = _packman_script()
    python = sys.executable
    cmd    = [python, script]
    if use_winforce:
        cmd.append("--winforce_permissions")
    cmd.extend(args)
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        return {
            "ok":         proc.returncode == 0,
            "returncode": proc.returncode,
            "stdout":     proc.stdout,
            "stderr":     proc.stderr,
        }
    except Exception as exc:
        return {"ok": False, "returncode": -1, "stdout": "", "stderr": str(exc)}


# ──────────────────────────────────────────────────────────────
# open_dl_tar
# ──────────────────────────────────────────────────────────────

def open_dl_tar(ws: WorkspaceState, tar_path: str) -> dict[str, Any]:
    """Load a DL tar into the Level 2 index.

    Reads the tar's member list via tarfile.getmembers() (no extraction).
    Derives bundle names from top-level *.csd.tgz / *.inf.tgz members.
    Adds the entry to ws.index["level2"] and persists the index.

    Args:
        ws:       workspace state
        tar_path: path to the DL tar file (absolute or relative to cwd)

    Returns:
        {
          "ok": bool,
          "dl_id": str,
          "bundle_count": int,
          "bundles": [str, ...],   # bundle names
          "error": str,
        }
    """
    abs_path = os.path.abspath(tar_path)
    if not os.path.isfile(abs_path):
        return {"ok": False, "dl_id": "", "bundle_count": 0, "bundles": [], "error": f"File not found: {abs_path}"}

    dl_id = Path(abs_path).stem
    ws.register_dl_tar(dl_id, abs_path)

    entry = ws.get_dl(dl_id)
    bundles = [b["name"] for b in (entry.get("bundles", []) if entry else [])]
    return {
        "ok":           True,
        "dl_id":        dl_id,
        "bundle_count": entry.get("bundle_count", 0) if entry else 0,
        "bundles":      bundles,
        "error":        "",
    }


# ──────────────────────────────────────────────────────────────
# list_dl_contents
# ──────────────────────────────────────────────────────────────

def list_dl_contents(ws: WorkspaceState, dl_id: str) -> dict[str, Any]:
    """List all bundles inside a DL tar with name, version, user.

    Args:
        ws:    workspace state
        dl_id: DL tar ID (filename stem without .tar)

    Returns:
        {
          "ok": bool,
          "dl_id": str,
          "bundle_count": int,
          "bundles": [{ "name": str, "version": str, "user": str }, ...],
          "has_level1_match": [str, ...],
          "error": str,
        }
    """
    entry = ws.get_dl(dl_id)
    if entry is None:
        return {
            "ok":      False,
            "dl_id":   dl_id,
            "bundle_count": 0,
            "bundles": [],
            "has_level1_match": [],
            "error":   f"DL tar '{dl_id}' not in index. Call open_dl_tar first.",
        }
    return {
        "ok":               True,
        "dl_id":            dl_id,
        "bundle_count":     entry.get("bundle_count", 0),
        "bundles":          entry.get("bundles", []),
        "has_level1_match": entry.get("has_level1_match", []),
        "error":            "",
    }


# ──────────────────────────────────────────────────────────────
# find_file_in_dl
# ──────────────────────────────────────────────────────────────

def find_file_in_dl(
    ws: WorkspaceState,
    dl_id: str,
    filename: str,
) -> dict[str, Any]:
    """Find which bundle(s) inside a DL tar contain a given filename.

    Uses the indexed file_tree (built at open_dl_tar time) — no extraction
    required.  Matching is case-insensitive.

    Args:
        ws:       workspace state
        dl_id:    DL tar ID
        filename: exact filename to search (e.g. "PREFERREDAIDS.INI")

    Returns:
        {
          "ok": bool,
          "dl_id": str,
          "filename": str,
          "results": [{ "bundle": str, "path": str }, ...],
          "count": int,
          "error": str,
        }
    """
    entry = ws.get_dl(dl_id)
    if entry is None:
        return {
            "ok": False, "dl_id": dl_id, "filename": filename,
            "results": [], "count": 0,
            "error": f"DL tar '{dl_id}' not in index. Call open_dl_tar first.",
        }

    filename_lower = filename.lower()
    results: list[dict] = []

    for path in entry.get("file_tree", []):
        if Path(path).name.lower() == filename_lower:
            # Derive the top-level bundle name from the first path component
            parts  = Path(path).parts
            bundle = parts[0] if parts else ""
            # Strip .csd / .csd.tgz suffix from bundle name if present
            bundle = _strip_csd_suffix(bundle)
            results.append({"bundle": bundle, "path": path})

    return {
        "ok":      True,
        "dl_id":   dl_id,
        "filename": filename,
        "results": results,
        "count":   len(results),
        "error":   "",
    }


# ──────────────────────────────────────────────────────────────
# find_key_in_dl
# ──────────────────────────────────────────────────────────────

def find_key_in_dl(
    ws: WorkspaceState,
    dl_id: str,
    key: str,
    section: str | None = None,
) -> dict[str, Any]:
    """Find which bundle(s) inside a DL tar contain a given INI key.

    Because DL tars are packed (nested .csd.tgz archives), we cannot read
    key *values* without full extraction.  This tool returns all INI-like
    files in the DL tar so the LLM knows which bundle to extract first.

    Args:
        ws:      workspace state
        dl_id:   DL tar ID
        key:     INI key name to look for (informational — listed in description)
        section: optional section name hint (informational)

    Returns:
        {
          "ok": bool,
          "dl_id": str,
          "key": str,
          "section": str|None,
          "results": [{ "bundle": str, "file": str, "path": str, "note": str }, ...],
          "warning": str,
          "error": str,
        }
    """
    entry = ws.get_dl(dl_id)
    if entry is None:
        return {
            "ok": False, "dl_id": dl_id, "key": key, "section": section,
            "results": [], "warning": "", "error": f"DL tar '{dl_id}' not in index.",
        }

    _INI_EXTS = {".ini", ".usr1", ".ctlg"}
    results: list[dict] = []

    for path in entry.get("file_tree", []):
        if Path(path).suffix.lower() in _INI_EXTS:
            parts  = Path(path).parts
            bundle = _strip_csd_suffix(parts[0]) if parts else ""
            fname  = Path(path).name
            results.append({
                "bundle": bundle,
                "file":   fname,
                "path":   path,
                "note":   "DL tar is packed — extract bundle to read key values",
            })

    return {
        "ok":      True,
        "dl_id":   dl_id,
        "key":     key,
        "section": section,
        "results": results,
        "warning": (
            "DL tar bundles are stored as nested compressed archives. "
            "Key values are not readable without first calling extract_bundle_from_dl."
        ),
        "error":   "",
    }


# ──────────────────────────────────────────────────────────────
# extract_bundle_from_dl
# ──────────────────────────────────────────────────────────────

def extract_bundle_from_dl(
    ws: WorkspaceState,
    dl_id: str,
    bundle_name: str,
    output_dir: str,
) -> dict[str, Any]:
    """Extract a single bundle from a DL tar to a local directory.

    Shells out to ``packman.py extract`` which handles the nested
    .csd.tgz format.  On success the extracted bundle is registered in
    the Level 1 index so it can be read/edited with file_tools.

    Args:
        ws:          workspace state
        dl_id:       DL tar ID
        bundle_name: name of the bundle to extract (e.g. "zzNCR-FiservRC-Kiosk")
        output_dir:  directory to extract into (created if necessary)

    Returns:
        {
          "ok": bool,
          "dl_id": str,
          "bundle_name": str,
          "output_dir": str,
          "bundle_dir": str,       # final extracted bundle directory
          "registered": bool,      # True if added to Level 1 index
          "returncode": int,
          "stdout": str,
          "stderr": str,
          "error": str,
        }
    """
    entry = ws.get_dl(dl_id)
    if entry is None:
        return {
            "ok": False, "dl_id": dl_id, "bundle_name": bundle_name,
            "output_dir": output_dir, "bundle_dir": "", "registered": False,
            "returncode": -1, "stdout": "", "stderr": "",
            "error": f"DL tar '{dl_id}' not in index. Call open_dl_tar first.",
        }

    tar_path = entry.get("path", "")
    if not os.path.isfile(tar_path):
        return {
            "ok": False, "dl_id": dl_id, "bundle_name": bundle_name,
            "output_dir": output_dir, "bundle_dir": "", "registered": False,
            "returncode": -1, "stdout": "", "stderr": "",
            "error": f"DL tar file not found on disk: {tar_path}",
        }

    # ── Early-return: skip extraction if bundle is already on disk ──────────
    # Check workspace index first (registered in a previous call), then fall
    # back to checking output_dir/<bundle_name> directly on disk.
    existing = ws.bundle_path(bundle_name)
    if existing and os.path.isdir(existing):
        # Make sure it is registered so file_tools can find it
        ws.register_extracted_bundle(bundle_name, existing)
        return {
            "ok":          True,
            "dl_id":       dl_id,
            "bundle_name": bundle_name,
            "output_dir":  output_dir,
            "bundle_dir":  existing,
            "registered":  True,
            "returncode":  0,
            "stdout":      "(already extracted — skipped packman)",
            "stderr":      "",
            "error":       "",
        }
    # Also check output_dir/<bundle_name> in case it exists but isn't indexed
    candidate_early = os.path.join(output_dir, bundle_name)
    if os.path.isdir(candidate_early):
        ws.register_extracted_bundle(bundle_name, candidate_early)
        return {
            "ok":          True,
            "dl_id":       dl_id,
            "bundle_name": bundle_name,
            "output_dir":  output_dir,
            "bundle_dir":  candidate_early,
            "registered":  True,
            "returncode":  0,
            "stdout":      "(already extracted — skipped packman)",
            "stderr":      "",
            "error":       "",
        }

    os.makedirs(output_dir, exist_ok=True)

    result = _run_packman([
        "extract", "-t", "vos3", "-d", tar_path, "-o", output_dir, "-f"
    ])

    bundle_dir = ""
    registered = False

    if result["ok"]:
        # packman extract puts each bundle in its own subdirectory
        # Try exact name first, then name-prefix match (handles .csd suffix variants)
        candidate_dir = os.path.join(output_dir, bundle_name)
        if os.path.isdir(candidate_dir):
            bundle_dir = candidate_dir
        else:
            try:
                for item in os.listdir(output_dir):
                    if item.startswith(bundle_name):
                        cpath = os.path.join(output_dir, item)
                        if os.path.isdir(cpath):
                            bundle_dir = cpath
                            break
            except OSError:
                pass

        if bundle_dir:
            ws.register_extracted_bundle(bundle_name, bundle_dir)
            registered = True

    return {
        "ok":          result["ok"],
        "dl_id":       dl_id,
        "bundle_name": bundle_name,
        "output_dir":  output_dir,
        "bundle_dir":  bundle_dir,
        "registered":  registered,
        "returncode":  result["returncode"],
        "stdout":      result["stdout"],
        "stderr":      result["stderr"],
        "error":       "" if result["ok"] else result["stderr"],
    }


# ──────────────────────────────────────────────────────────────
# Internal helpers
# ──────────────────────────────────────────────────────────────

import re as _re

_CSD_SUFFIX_RE = _re.compile(
    r"^(.+?)(?:\.csd(?:\.tgz)?|\.inf(?:\.tgz)?|\.tgz)$",
    _re.IGNORECASE,
)


def _strip_csd_suffix(name: str) -> str:
    """Remove .csd / .csd.tgz / .inf.tgz suffix from a bundle container name."""
    m = _CSD_SUFFIX_RE.match(name)
    return m.group(1) if m else name
