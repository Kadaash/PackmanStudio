"""
indexer.py -- Workspace Index Builder

Scans the workspace and builds a two-part in-memory index:
  Part A -- Level 1: individual z*/zz*/zzz* bundles (extracted dirs + packed .tar)
  Part B -- Level 2: DL tar files (assembled delivery packages)

VOS3 DL tar format reality: bundles are packed as flat top-level entries:
  <bundle_name>.csd.tgz  -- bundle content (tar-within-tar, compressed)
  <bundle_name>.inf.tgz  -- bundle metadata/manifest (tar-within-tar, compressed)
Bundle names are therefore derived from the member filenames, not from manifest.json
(which would require decompressing nested tgz archives).

The full file tree for Level 2 is built using tarfile.getmembers() -- no full
extraction needed. INI section names for Level 1 are read at index time for fast
cross-bundle search.
"""

from __future__ import annotations

import configparser
import json
import os
import re
import tarfile
from pathlib import Path
from typing import Any

# ----------------------------------------------------------
# Constants
# ----------------------------------------------------------

BUNDLE_PREFIXES = ("zzz", "zz", "z")          # order matters: longest first
MANIFEST_FILE   = "manifest.json"
INI_EXTENSIONS  = {".ini", ".usr1", ".ctlg"}  # lower-cased for comparison


def _get_prefix(name: str) -> str | None:
    """Return the bundle prefix (zzz/zz/z) or None for vendor bundles."""
    for p in BUNDLE_PREFIXES:
        if name.startswith(p):
            return p
    return None


def _is_user_bundle(name: str) -> bool:
    return _get_prefix(name) is not None


# ----------------------------------------------------------
# INI helpers
# ----------------------------------------------------------

def _read_ini_sections(filepath: str) -> list[str]:
    """Return a list of section names found in an INI-style file.
    Uses strict=False to handle duplicate keys common in EMV configs."""
    try:
        cp = configparser.RawConfigParser(strict=False)
        cp.read(filepath, encoding="utf-8")
        return list(cp.sections())
    except Exception:
        try:
            # fallback: manual section header scan
            sections: list[str] = []
            with open(filepath, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    m = re.match(r"^\[([^\]]+)\]", line.strip())
                    if m:
                        sec = m.group(1)
                        if sec not in sections:
                            sections.append(sec)
            return sections
        except Exception:
            return []


def _read_ini_section_with_keys(filepath: str, section: str) -> dict[str, str]:
    """Return {key: value} for a specific section."""
    try:
        cp = configparser.RawConfigParser(strict=False)
        cp.read(filepath, encoding="utf-8")
        if cp.has_section(section):
            return dict(cp.items(section))
    except Exception:
        pass
    return {}


# ----------------------------------------------------------
# Level 1 -- individual bundle indexer
# ----------------------------------------------------------

def _index_extracted_bundle(bundle_dir: str, bundle_name: str) -> dict[str, Any]:
    """Build a Level 1 index entry for an *extracted* bundle directory."""
    entry: dict[str, Any] = {
        "id":           bundle_name,
        "path":         bundle_dir,
        "state":        "extracted",
        "prefix":       _get_prefix(bundle_name),
        "manifest":     {},
        "files":        [],
        "ini_sections": {},
    }

    try:
        for item in os.scandir(bundle_dir):
            if item.is_dir():
                _collect_files_from_package_dir(item.path, entry)
            elif item.is_file():
                if item.name == MANIFEST_FILE:
                    entry["manifest"] = _read_manifest(item.path)
                else:
                    _register_file(item.path, item.name, entry)
    except PermissionError:
        pass

    # manifest.json lives directly in bundle_dir
    manifest_path = os.path.join(bundle_dir, MANIFEST_FILE)
    if os.path.isfile(manifest_path):
        entry["manifest"] = _read_manifest(manifest_path)

    return entry


def _collect_files_from_package_dir(pkg_dir: str, entry: dict) -> None:
    """Recurse into a package subdirectory and register all data files."""
    for root, _dirs, files in os.walk(pkg_dir):
        for fname in files:
            fpath = os.path.join(root, fname)
            _register_file(fpath, fname, entry)


def _register_file(fpath: str, fname: str, entry: dict) -> None:
    """Add a file to the index entry. Parse INI sections if applicable."""
    if fname not in entry["files"]:
        entry["files"].append(fname)

    ext = Path(fname).suffix.lower()
    if ext in INI_EXTENSIONS or fname.lower().endswith(".usr1"):
        sections = _read_ini_sections(fpath)
        if sections:
            entry["ini_sections"][fpath] = sections


def _read_manifest(manifest_path: str) -> dict:
    """Read and return manifest.json as a dict."""
    try:
        with open(manifest_path, encoding="utf-8") as fh:
            data = json.load(fh)
        return {
            "name":     data.get("name", ""),
            "version":  data.get("version", ""),
            "user":     data.get("user", ""),
            "signers":  data.get("signers", []),
            "packages": [p.get("name", "") for p in data.get("packages", [])],
        }
    except Exception:
        return {}


def _index_packed_bundle_tar(tar_path: str) -> dict[str, Any]:
    """Build a Level 1 index entry for a *packed* bundle .tar.
    Does NOT extract -- uses tarfile.getmembers() to read the member list."""
    bundle_name = Path(tar_path).stem
    entry: dict[str, Any] = {
        "id":           bundle_name,
        "path":         tar_path,
        "state":        "packed",
        "prefix":       _get_prefix(bundle_name),
        "manifest":     {},
        "files":        [],
        "ini_sections": {},   # cannot index sections without extraction
    }

    try:
        with tarfile.open(tar_path, "r:*") as tf:
            for m in tf.getmembers():
                if not m.isfile():
                    continue
                fname = Path(m.name).name
                if fname and fname not in entry["files"]:
                    entry["files"].append(fname)

                if fname == MANIFEST_FILE:
                    try:
                        fobj = tf.extractfile(m)
                        if fobj:
                            data = json.load(fobj)
                            entry["manifest"] = {
                                "name":     data.get("name", ""),
                                "version":  data.get("version", ""),
                                "user":     data.get("user", ""),
                                "signers":  data.get("signers", []),
                                "packages": [p.get("name", "") for p in data.get("packages", [])],
                            }
                    except Exception:
                        pass
    except Exception:
        pass

    return entry


# ----------------------------------------------------------
# Level 2 -- DL tar indexer
# ----------------------------------------------------------

# VOS3 DL tar member suffixes to strip when deriving bundle name
_CSD_SUFFIX_RE = re.compile(
    r"^(.+?)(?:\.csd(?:\.tgz)?|\.inf(?:\.tgz)?|\.tgz)$",
    re.IGNORECASE,
)


def _bundle_name_from_dl_member(member_name: str) -> str | None:
    """Extract bundle name from a top-level DL tar member filename.

    VOS3 DL tars store each bundle as:
      <bundle_name>.csd.tgz   -- bundle content archive
      <bundle_name>.inf.tgz   -- bundle manifest archive
      <bundle_name>.csd       -- unpacked variant

    A member with path separators is *not* a top-level bundle entry.
    """
    # Skip nested paths
    if "/" in member_name or "\\" in member_name:
        return None
    m = _CSD_SUFFIX_RE.match(member_name)
    if m:
        return m.group(1)
    # No known suffix -- return the name as-is (could be a plain file)
    return member_name if member_name else None


def _index_dl_tar(tar_path: str, level1_ids: set[str]) -> dict[str, Any]:
    """Build a Level 2 index entry for a DL tar.

    VOS3 DL tars pack each bundle as a pair of top-level .csd.tgz/.inf.tgz
    entries (compressed tar-within-tar). We derive bundle names from these
    filenames using tarfile.getmembers() -- no extraction or nested decompression.

    Links to Level 1 entries via has_level1_match.
    """
    dl_name = Path(tar_path).stem
    entry: dict[str, Any] = {
        "id":               dl_name,
        "path":             tar_path,
        "state":            "packed",
        "platform":         "vos3",
        "bundles":          [],
        "bundle_count":     0,
        "has_level1_match": [],
        "file_tree":        [],
    }

    seen_bundle_names: set[str] = set()

    try:
        with tarfile.open(tar_path, "r:*") as tf:
            for m in tf.getmembers():
                entry["file_tree"].append(m.name)

                # Derive bundle name from member filename (top-level only)
                member_filename = Path(m.name).name
                bname = _bundle_name_from_dl_member(member_filename)
                if bname and bname not in seen_bundle_names:
                    seen_bundle_names.add(bname)
                    entry["bundles"].append({
                        "name":    bname,
                        "version": "",   # not available without nested extraction
                        "user":    "",
                    })
                    if bname in level1_ids:
                        entry["has_level1_match"].append(bname)

    except Exception:
        return entry

    entry["bundle_count"] = len(entry["bundles"])
    return entry


# ----------------------------------------------------------
# Top-level workspace scanner
# ----------------------------------------------------------

def _is_dl_tar(tar_stem: str) -> bool:
    """A tar is a DL tar if its stem does NOT start with a user-bundle prefix."""
    return not _is_user_bundle(tar_stem)


def build_index(workspace_root: str) -> dict[str, Any]:
    """Scan *workspace_root* and return the full two-part index.

    Returns:
        {
          "level1": { bundle_id: entry_dict, ... },
          "level2": { dl_id: entry_dict, ... },
        }
    """
    level1: dict[str, Any] = {}
    level2: dict[str, Any] = {}

    # Directories to always skip during os.walk
    SKIP_DIRS = {
        ".git", "__pycache__", "build",
        "FloatingIdeas", "llm_packman",
        "vfi_packman.egg-info", "packmanlib", "packmancli",
        "packmanweb", "docs", "plans", "logs", "oldV5",
    }

    # -- Pass 1: Level 1 extracted bundles (have manifest.json in their dir) --
    for dirpath, dirnames, filenames in os.walk(workspace_root):
        dirnames[:] = [d for d in dirnames
                       if not d.startswith(".") and d not in SKIP_DIRS]

        dname = os.path.basename(dirpath)
        if not _is_user_bundle(dname):
            continue

        manifest_here = os.path.join(dirpath, MANIFEST_FILE)
        if os.path.isfile(manifest_here) and dname not in level1:
            level1[dname] = _index_extracted_bundle(dirpath, dname)

    # -- Pass 2: Level 1 packed .tar files (z*/zz*/zzz* stems) --
    for dirpath, dirnames, filenames in os.walk(workspace_root):
        dirnames[:] = [d for d in dirnames
                       if not d.startswith(".") and d not in SKIP_DIRS]
        for fname in filenames:
            if not fname.endswith(".tar"):
                continue
            stem = Path(fname).stem
            if _is_user_bundle(stem) and stem not in level1:
                level1[stem] = _index_packed_bundle_tar(os.path.join(dirpath, fname))

    level1_ids = set(level1.keys())

    # -- Pass 3: Level 2 DL tar files (non-user-bundle stems) --
    for dirpath, dirnames, filenames in os.walk(workspace_root):
        dirnames[:] = [d for d in dirnames
                       if not d.startswith(".") and d not in SKIP_DIRS]
        for fname in filenames:
            if not fname.endswith(".tar"):
                continue
            stem = Path(fname).stem
            if _is_dl_tar(stem) and stem not in level2:
                level2[stem] = _index_dl_tar(os.path.join(dirpath, fname), level1_ids)

    return {"level1": level1, "level2": level2}
