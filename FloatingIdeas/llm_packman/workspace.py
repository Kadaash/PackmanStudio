"""
workspace.py — Workspace State Manager

Single source of truth for the current session:
  - Holds the in-memory index (Level 1 + Level 2)
  - Persists the index to .bundle_index.json
  - Tracks session state: extracted bundles, recent edits, temp dirs
  - Provides lookup helpers consumed by all tool modules
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from .indexer import build_index, MANIFEST_FILE

INDEX_FILENAME = ".bundle_index.json"
MAX_RECENT_EDITS = 50


class WorkspaceState:
    """Central state object.  One instance lives for the duration of the session.

    Attributes:
        root          — absolute path to the workspace directory being managed
        index         — {"level1": {...}, "level2": {...}}
        recent_edits  — list of {ts, bundle_id, file, description}
        session_dirs  — temp dirs created this session (cleaned on close)
    """

    def __init__(self, workspace_root: str) -> None:
        self.root          = os.path.abspath(workspace_root)
        self.index: dict[str, Any]           = {"level1": {}, "level2": {}}
        self.recent_edits: list[dict]         = []
        self.session_dirs:  list[str]         = []

    # ──────────────────────────────────────────────────────────────
    # Index lifecycle
    # ──────────────────────────────────────────────────────────────

    def refresh(self) -> None:
        """(Re)scan the workspace and rebuild the index from scratch."""
        self.index = build_index(self.root)
        self._save_index()

    def load_or_refresh(self) -> None:
        """Load persisted index if available and fresh; otherwise rebuild."""
        index_path = self._index_path()
        if os.path.isfile(index_path):
            try:
                with open(index_path, encoding="utf-8") as fh:
                    self.index = json.load(fh)
                return
            except Exception:
                pass
        self.refresh()

    def _save_index(self) -> None:
        try:
            with open(self._index_path(), "w", encoding="utf-8") as fh:
                json.dump(self.index, fh, indent=2)
        except Exception:
            pass   # non-fatal — index is always in memory

    def _index_path(self) -> str:
        return os.path.join(self.root, INDEX_FILENAME)

    # ──────────────────────────────────────────────────────────────
    # Level 1 helpers
    # ──────────────────────────────────────────────────────────────

    def get_bundle(self, bundle_id: str) -> dict | None:
        """Return the Level 1 index entry for a bundle, or None."""
        return self.index["level1"].get(bundle_id)

    def all_bundles(self) -> dict[str, dict]:
        """Return all Level 1 bundle entries."""
        return self.index.get("level1", {})

    def bundle_path(self, bundle_id: str) -> str | None:
        """Return the filesystem path for a bundle (extracted dir or .tar)."""
        entry = self.get_bundle(bundle_id)
        return entry["path"] if entry else None

    def bundle_is_extracted(self, bundle_id: str) -> bool:
        entry = self.get_bundle(bundle_id)
        return bool(entry and entry.get("state") == "extracted")

    def find_file_path(self, bundle_id: str, filename: str) -> str | None:
        """Return the absolute filesystem path of *filename* inside a bundle.

        Searches the package subdirectories recursively.
        Matching is case-insensitive so that e.g. "camcore.ini" finds "CAMCORE.INI".
        Returns None if not found or bundle is packed.
        """
        entry = self.get_bundle(bundle_id)
        if not entry or entry.get("state") != "extracted":
            return None

        bundle_dir = entry["path"]
        filename_lower = filename.lower()
        for root, _dirs, files in os.walk(bundle_dir):
            for f in files:
                if f.lower() == filename_lower:
                    return os.path.join(root, f)
        return None

    def register_extracted_bundle(self, bundle_id: str, extract_dir: str) -> None:
        """Update the Level 1 index to reflect that a bundle is now extracted."""
        from .indexer import _index_extracted_bundle   # lazy import to avoid circularity
        self.index["level1"][bundle_id] = _index_extracted_bundle(extract_dir, bundle_id)
        self._save_index()

    # ──────────────────────────────────────────────────────────────
    # Level 2 helpers
    # ──────────────────────────────────────────────────────────────

    def get_dl(self, dl_id: str) -> dict | None:
        return self.index["level2"].get(dl_id)

    def all_dl_tars(self) -> dict[str, dict]:
        return self.index.get("level2", {})

    def register_dl_tar(self, dl_id: str, tar_path: str) -> None:
        """Add or refresh a Level 2 DL tar entry in the index."""
        from .indexer import _index_dl_tar
        level1_ids = set(self.index["level1"].keys())
        self.index["level2"][dl_id] = _index_dl_tar(tar_path, level1_ids)
        self._save_index()

    # ──────────────────────────────────────────────────────────────
    # Manifest helpers
    # ──────────────────────────────────────────────────────────────

    def get_manifest_path(self, bundle_id: str) -> str | None:
        """Return the path to manifest.json for an extracted bundle."""
        entry = self.get_bundle(bundle_id)
        if not entry or entry.get("state") != "extracted":
            return None
        mpath = os.path.join(entry["path"], MANIFEST_FILE)
        return mpath if os.path.isfile(mpath) else None

    def read_manifest(self, bundle_id: str) -> dict | None:
        """Return parsed manifest.json for a bundle."""
        path = self.get_manifest_path(bundle_id)
        if not path:
            # Fallback: use cached manifest from index
            entry = self.get_bundle(bundle_id)
            return entry.get("manifest") if entry else None
        try:
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return None

    def write_manifest(self, bundle_id: str, data: dict) -> bool:
        """Overwrite manifest.json for a bundle. Returns True on success."""
        path = self.get_manifest_path(bundle_id)
        if not path:
            return False
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2)
            # Refresh cached manifest in index
            entry = self.get_bundle(bundle_id)
            if entry:
                from .indexer import _read_manifest
                entry["manifest"] = _read_manifest(path)
            self._save_index()
            return True
        except Exception:
            return False

    # ──────────────────────────────────────────────────────────────
    # Temp directory management
    # ──────────────────────────────────────────────────────────────

    def make_temp_dir(self, prefix: str = "llm_packman_") -> str:
        """Create a managed temp directory. Cleaned up on session close."""
        td = tempfile.mkdtemp(prefix=prefix)
        self.session_dirs.append(td)
        return td

    def cleanup_session_dirs(self) -> None:
        """Remove all temp directories created during this session."""
        for d in self.session_dirs:
            if os.path.isdir(d):
                try:
                    shutil.rmtree(d, ignore_errors=True)
                except Exception:
                    pass
        self.session_dirs.clear()

    # ──────────────────────────────────────────────────────────────
    # Edit audit trail
    # ──────────────────────────────────────────────────────────────

    def record_edit(self, bundle_id: str, filename: str, description: str) -> None:
        self.recent_edits.append({
            "ts":          datetime.utcnow().isoformat(timespec="seconds") + "Z",
            "bundle_id":   bundle_id,
            "file":        filename,
            "description": description,
        })
        if len(self.recent_edits) > MAX_RECENT_EDITS:
            self.recent_edits = self.recent_edits[-MAX_RECENT_EDITS:]

    # ──────────────────────────────────────────────────────────────
    # Snapshot (for LLM context)
    # ──────────────────────────────────────────────────────────────

    def snapshot(self) -> dict:
        """Return a compact summary of the current workspace state.
        Passed to the LLM as context at the start of each session.
        """
        level1_summary = []
        for bid, entry in self.all_bundles().items():
            level1_summary.append({
                "id":      bid,
                "prefix":  entry.get("prefix", ""),
                "state":   entry.get("state", ""),
                "version": entry.get("manifest", {}).get("version", ""),
                "files":   entry.get("files", []),
            })

        level2_summary = []
        for did, entry in self.all_dl_tars().items():
            level2_summary.append({
                "id":           did,
                "bundle_count": entry.get("bundle_count", 0),
                "bundles":      [b["name"] for b in entry.get("bundles", [])],
                "has_level1_match": entry.get("has_level1_match", []),
            })

        return {
            "workspace_root": self.root,
            "level1_bundles": level1_summary,
            "level2_dl_tars": level2_summary,
            "recent_edits":   self.recent_edits[-10:],
        }
