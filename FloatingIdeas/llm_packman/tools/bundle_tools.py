"""
bundle_tools.py — Group B: Individual Bundle Lifecycle (Level 1)

Tools:
  import_bundle_tar — extract a standalone zz* .tar into the workspace, add to Level 1 index
  extract_bundle    — unpack a packed Level 1 bundle to an editable working directory
  build_bundle      — repack a bundle directory back to .tar using packmancli/build/
  validate_bundle   — run packman validation; return errors/warnings
  sign_bundle       — sign with dev or prod certificates
  gen_removal       — generate a _remove companion bundle

All tools that shell out use packman.py (the CLI entry point at the workspace
root) via subprocess so that the correct Python environment and packmanlib
installation is used automatically.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from ..workspace import WorkspaceState


# ──────────────────────────────────────────────────────────────
# Internal: packman.py runner
# ──────────────────────────────────────────────────────────────

def _packman_script() -> str:
    """Return the absolute path to packman.py (three levels up from this file).

    Resolution: bundle_tools.py → tools/ → llm_packman/ → FloatingIdeas/ → workspace root
    """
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
# import_bundle_tar
# ──────────────────────────────────────────────────────────────

def import_bundle_tar(ws: WorkspaceState, tar_path: str) -> dict[str, Any]:
    """Extract a standalone zz* .tar bundle into the workspace.

    Creates a managed temp directory, calls ``packman.py extract``, then
    registers the result as a Level 1 extracted bundle so file_tools and
    search_tools can work on it immediately.

    Args:
        ws:       workspace state
        tar_path: path to the standalone bundle .tar file

    Returns:
        {
          "ok": bool,
          "bundle_id": str,    # derived from tar filename stem
          "output_dir": str,   # directory the bundle was extracted into
          "returncode": int,
          "stdout": str,
          "stderr": str,
          "error": str,
        }
    """
    abs_path = os.path.abspath(tar_path)
    if not os.path.isfile(abs_path):
        return {
            "ok": False, "bundle_id": "", "output_dir": "",
            "returncode": -1, "stdout": "", "stderr": "",
            "error": f"File not found: {abs_path}",
        }

    stem    = Path(abs_path).stem
    out_dir = ws.make_temp_dir(prefix=f"import_{stem}_")
    result  = _run_packman(["extract", "-t", "vos3", "-d", abs_path, "-o", out_dir, "-f"])

    if result["ok"]:
        # Register the extracted bundle directory in the Level 1 index.
        # packman extract may place files directly in out_dir or in a sub-dir.
        bundle_dir = out_dir
        maybe_sub  = os.path.join(out_dir, stem)
        if os.path.isdir(maybe_sub):
            bundle_dir = maybe_sub
        ws.register_extracted_bundle(stem, bundle_dir)

    return {
        "ok":         result["ok"],
        "bundle_id":  stem,
        "output_dir": out_dir,
        "returncode": result["returncode"],
        "stdout":     result["stdout"],
        "stderr":     result["stderr"],
        "error":      "" if result["ok"] else result["stderr"],
    }


# ──────────────────────────────────────────────────────────────
# extract_bundle
# ──────────────────────────────────────────────────────────────

def extract_bundle(ws: WorkspaceState, bundle_id: str) -> dict[str, Any]:
    """Unpack a packed Level 1 bundle to an editable working directory.

    If the bundle is already extracted this is a no-op (returns immediately
    with the existing path).

    Args:
        ws:        workspace state
        bundle_id: bundle ID (name without .tar suffix)

    Returns:
        {
          "ok": bool,
          "bundle_id": str,
          "output_dir": str,
          "already_extracted": bool,
          "returncode": int,
          "stdout": str,
          "stderr": str,
          "error": str,
        }
    """
    entry = ws.get_bundle(bundle_id)
    if entry is None:
        return {
            "ok": False, "bundle_id": bundle_id, "output_dir": "",
            "already_extracted": False,
            "returncode": -1, "stdout": "", "stderr": "",
            "error": f"Bundle '{bundle_id}' not found in workspace index.",
        }

    if entry.get("state") == "extracted":
        return {
            "ok":               True,
            "bundle_id":        bundle_id,
            "output_dir":       entry["path"],
            "already_extracted": True,
            "returncode":       0,
            "stdout":           "",
            "stderr":           "",
            "error":            "",
        }

    tar_path = entry.get("path", "")
    if not os.path.isfile(tar_path):
        return {
            "ok": False, "bundle_id": bundle_id, "output_dir": "",
            "already_extracted": False,
            "returncode": -1, "stdout": "", "stderr": "",
            "error": f"Tar file not found on disk: {tar_path}",
        }

    out_dir = ws.make_temp_dir(prefix=f"extract_{bundle_id}_")
    result  = _run_packman(["extract", "-t", "vos3", "-d", tar_path, "-o", out_dir, "-f"])

    if result["ok"]:
        ws.register_extracted_bundle(bundle_id, out_dir)

    return {
        "ok":               result["ok"],
        "bundle_id":        bundle_id,
        "output_dir":       out_dir,
        "already_extracted": False,
        "returncode":       result["returncode"],
        "stdout":           result["stdout"],
        "stderr":           result["stderr"],
        "error":            "" if result["ok"] else result["stderr"],
    }


# ──────────────────────────────────────────────────────────────
# build_bundle
# ──────────────────────────────────────────────────────────────

def build_bundle(
    ws: WorkspaceState,
    bundle_id: str,
    output_name: str,
) -> dict[str, Any]:
    """Repack an extracted bundle directory back to a .tar.

    Follows the 4-rule copy-first workflow:
      1. Check the workspace index — bundle must be in extracted state.
      2. Copy the bundle folder AND its ``<bundle_id>_remove`` companion
         (if present and extracted) into a fresh temporary parent directory.
      3. Edits were already made in the live extracted dir by file_tools; the
         copy captures that state.
      4. Build with ``-r -i <parent_dir>`` (same pattern as
         Package_manager-251210.py's ``rebuild_removal_tar_package``).

    The temporary parent directory is deleted after the build regardless of
    success/failure.

    Args:
        ws:          workspace state
        bundle_id:   bundle ID (must be in extracted state)
        output_name: output filename (e.g. "zzNCR-FiservRC-Kiosk-updated.tar").
                     Written to the workspace root directory.

    Returns:
        {
          "ok": bool,
          "bundle_id": str,
          "output_path": str,   # absolute path to the built .tar
          "returncode": int,
          "stdout": str,
          "stderr": str,
          "error": str,
          "copied_remove": bool,  # True if _remove companion was also copied
        }
    """
    # ── Rule 1: bundle must be extracted ──────────────────────────────────────
    entry = ws.get_bundle(bundle_id)
    if entry is None:
        return {
            "ok": False, "bundle_id": bundle_id, "output_path": "",
            "returncode": -1, "stdout": "", "stderr": "",
            "error": f"Bundle '{bundle_id}' not found in workspace index.",
            "copied_remove": False,
        }
    if entry.get("state") != "extracted":
        return {
            "ok": False, "bundle_id": bundle_id, "output_path": "",
            "returncode": -1, "stdout": "", "stderr": "",
            "error": (
                f"Bundle '{bundle_id}' is not in extracted state "
                f"(current state: '{entry.get('state', 'unknown')}')."
            ),
            "copied_remove": False,
        }

    src_dir     = entry["path"]
    output_path = os.path.join(ws.root, output_name)

    # ── Rule 2: copy bundle (+ _remove companion) to a temp parent dir ────────
    work_dir     = tempfile.mkdtemp(prefix=f"build_{bundle_id}_")
    copied_remove = False
    try:
        # Copy main bundle
        shutil.copytree(src_dir, os.path.join(work_dir, bundle_id))

        # Copy _remove companion — check index first, then filesystem fallback.
        # The _remove bundle may exist on disk (sibling of src_dir) even if it
        # was never registered as a standalone level1 entry.
        remove_id    = bundle_id + "_remove"
        remove_entry = ws.get_bundle(remove_id)
        if remove_entry and remove_entry.get("state") == "extracted":
            remove_src = remove_entry["path"]
        else:
            # Filesystem fallback: look for <parent_of_src_dir>/<bundle_id>_remove
            remove_src = os.path.join(os.path.dirname(src_dir), remove_id)
        if os.path.isdir(remove_src):
            shutil.copytree(remove_src, os.path.join(work_dir, remove_id))
            copied_remove = True

        # ── Rule 4: build with -r so packman recurses into each bundle subdir ─
        result = _run_packman(
            ["build", "-t", "vos3", "-s", "dev",
             "-r", "-i", work_dir, "-d", output_path, "-f"],
            use_winforce=True,
        )
    finally:
        # Always clean up the temporary parent directory
        shutil.rmtree(work_dir, ignore_errors=True)

    return {
        "ok":           result["ok"],
        "bundle_id":    bundle_id,
        "output_path":  output_path,
        "returncode":   result["returncode"],
        "stdout":       result["stdout"],
        "stderr":       result["stderr"],
        "error":        "" if result["ok"] else result["stderr"],
        "copied_remove": copied_remove,
    }


# ──────────────────────────────────────────────────────────────
# validate_bundle
# ──────────────────────────────────────────────────────────────

def validate_bundle(ws: WorkspaceState, bundle_id: str) -> dict[str, Any]:
    """Run packman validation on a bundle directory or .tar.

    Calls ``packman.py validate``.  Parses the output for error/warning
    indicators and sets ``passed`` accordingly.

    The LLM must check ``passed`` and show ``output`` to the user when
    ``passed`` is False.  Never call build_bundle if passed is False.

    Args:
        ws:        workspace state
        bundle_id: bundle ID

    Returns:
        {
          "ok": bool,          # subprocess succeeded
          "bundle_id": str,
          "passed": bool,      # True only if no errors found
          "output": str,       # full combined stdout + stderr
          "returncode": int,
          "error": str,
        }
    """
    entry = ws.get_bundle(bundle_id)
    if entry is None:
        return {
            "ok": False, "bundle_id": bundle_id, "passed": False,
            "output": "", "returncode": -1,
            "error": f"Bundle '{bundle_id}' not found in workspace index.",
        }

    target = entry["path"]
    result = _run_packman(["validate", "-t", "vos3", "-d", target])

    combined = (result["stdout"] + "\n" + result["stderr"]).strip()
    # Consider failed if subprocess returned non-zero OR output contains "error"
    passed = result["ok"] and "error" not in combined.lower()

    return {
        "ok":         result["ok"],
        "bundle_id":  bundle_id,
        "passed":     passed,
        "output":     combined,
        "returncode": result["returncode"],
        "error":      "" if result["ok"] else result["stderr"].strip(),
    }


# ──────────────────────────────────────────────────────────────
# sign_bundle
# ──────────────────────────────────────────────────────────────

def sign_bundle(
    ws: WorkspaceState,
    bundle_id: str,
    signer_type: str = "dev",
) -> dict[str, Any]:
    """Sign a bundle with dev or prod certificates.

    Calls ``packman.py sign``.  Valid signer_type values: "dev", "prod".
    Dev signing uses the development certificates bundled with packmanlib.

    Args:
        ws:          workspace state
        bundle_id:   bundle ID
        signer_type: "dev" (default) or "prod"

    Returns:
        {
          "ok": bool,
          "bundle_id": str,
          "signer_type": str,
          "output": str,
          "returncode": int,
          "error": str,
        }
    """
    entry = ws.get_bundle(bundle_id)
    if entry is None:
        return {
            "ok": False, "bundle_id": bundle_id, "signer_type": signer_type,
            "output": "", "returncode": -1,
            "error": f"Bundle '{bundle_id}' not found in workspace index.",
        }

    if signer_type not in ("dev", "prod"):
        return {
            "ok": False, "bundle_id": bundle_id, "signer_type": signer_type,
            "output": "", "returncode": -1,
            "error": f"Invalid signer_type '{signer_type}'. Use 'dev' or 'prod'.",
        }

    target = entry["path"]
    result = _run_packman(["sign", "-t", "vos3", "-s", signer_type, "-d", target])

    return {
        "ok":          result["ok"],
        "bundle_id":   bundle_id,
        "signer_type": signer_type,
        "output":      (result["stdout"] + "\n" + result["stderr"]).strip(),
        "returncode":  result["returncode"],
        "error":       "" if result["ok"] else result["stderr"].strip(),
    }


# ──────────────────────────────────────────────────────────────
# gen_removal
# ──────────────────────────────────────────────────────────────

def gen_removal(ws: WorkspaceState, bundle_id: str) -> dict[str, Any]:
    """Generate a _remove companion bundle for a given bundle.

    Calls ``packman.py gen_removal``.  The removal bundle is written
    alongside the source bundle and can be used to uninstall the bundle
    from a device.

    Args:
        ws:        workspace state
        bundle_id: bundle ID (extracted or packed)

    Returns:
        {
          "ok": bool,
          "bundle_id": str,
          "output": str,
          "returncode": int,
          "error": str,
        }
    """
    entry = ws.get_bundle(bundle_id)
    if entry is None:
        return {
            "ok": False, "bundle_id": bundle_id,
            "output": "", "returncode": -1,
            "error": f"Bundle '{bundle_id}' not found in workspace index.",
        }

    target = entry["path"]
    result = _run_packman(["gen_removal", "-t", "vos3", "-d", target])

    return {
        "ok":         result["ok"],
        "bundle_id":  bundle_id,
        "output":     (result["stdout"] + "\n" + result["stderr"]).strip(),
        "returncode": result["returncode"],
        "error":      "" if result["ok"] else result["stderr"].strip(),
    }
