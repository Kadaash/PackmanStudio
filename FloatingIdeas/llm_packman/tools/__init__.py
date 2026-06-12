"""
tools sub-package — all four tool groups.

Group A — dl_tools.py      : DL tar operations (Level 2)
Group B — bundle_tools.py  : Bundle lifecycle (Level 1)
Group C — file_tools.py    : File read and edit
Group D — search_tools.py  : Search and discovery
"""

# ── Group A ──────────────────────────────────────────────────
from .dl_tools import (
    open_dl_tar,
    list_dl_contents,
    find_file_in_dl,
    find_key_in_dl,
    extract_bundle_from_dl,
)

# ── Group B ──────────────────────────────────────────────────
from .bundle_tools import (
    import_bundle_tar,
    extract_bundle,
    build_bundle,
    validate_bundle,
    sign_bundle,
    gen_removal,
)

# ── Group C ──────────────────────────────────────────────────
from .file_tools import (
    read_file,
    read_manifest,
    list_bundle_files,
    edit_ini_key,
    edit_ini_section,
    edit_json_key,
    edit_manifest,
    diff_files,
)

# ── Group D ──────────────────────────────────────────────────
from .search_tools import (
    find_file_in_bundles,
    find_key_in_bundles,
    find_section_in_bundles,
    get_workspace_snapshot,
)

__all__ = [
    # Group A
    "open_dl_tar",
    "list_dl_contents",
    "find_file_in_dl",
    "find_key_in_dl",
    "extract_bundle_from_dl",
    # Group B
    "import_bundle_tar",
    "extract_bundle",
    "build_bundle",
    "validate_bundle",
    "sign_bundle",
    "gen_removal",
    # Group C
    "read_file",
    "read_manifest",
    "list_bundle_files",
    "edit_ini_key",
    "edit_ini_section",
    "edit_json_key",
    "edit_manifest",
    "diff_files",
    # Group D
    "find_file_in_bundles",
    "find_key_in_bundles",
    "find_section_in_bundles",
    "get_workspace_snapshot",
]
