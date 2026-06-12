"""
tool_registry.py — All LLM Tools Defined + Central Dispatcher

Provides two things:
  1. TOOL_SCHEMAS  — list of OpenAI-compatible function definitions (the
                     "tools" parameter for chat completions with tool_use)
  2. dispatch()    — executes a tool call by name, routes to the right module,
                     and returns a JSON-serialisable result dict

Tool groups:
  Group A — dl_tools.py      : open_dl_tar, list_dl_contents,
                                find_file_in_dl, find_key_in_dl,
                                extract_bundle_from_dl
  Group B — bundle_tools.py  : import_bundle_tar, extract_bundle,
                                build_bundle, validate_bundle,
                                sign_bundle, gen_removal
  Group C — file_tools.py    : read_file, read_manifest, list_bundle_files,
                                edit_ini_key, edit_ini_section, edit_json_key,
                                edit_manifest, diff_files, get_config_summary,
                                compare_config_keys, get_cert_info
  Group D — search_tools.py  : find_file_in_bundles, find_key_in_bundles,
                                find_section_in_bundles, get_workspace_snapshot
"""

from __future__ import annotations

from typing import Any

from .workspace import WorkspaceState

# ── Group A ──────────────────────────────────────────────────
from .tools.dl_tools import (
    open_dl_tar,
    list_dl_contents,
    find_file_in_dl,
    find_key_in_dl,
    extract_bundle_from_dl,
)

# ── Group B ──────────────────────────────────────────────────
from .tools.bundle_tools import (
    import_bundle_tar,
    extract_bundle,
    build_bundle,
    validate_bundle,
    sign_bundle,
    gen_removal,
)

# ── Group C ──────────────────────────────────────────────────
from .tools.file_tools import (
    read_file,
    read_manifest,
    list_bundle_files,
    edit_ini_key,
    edit_ini_section,
    edit_json_key,
    edit_manifest,
    diff_files,
    get_config_summary,
    compare_config_keys,
    get_cert_info,
)

# ── Group D ──────────────────────────────────────────────────
from .tools.search_tools import (
    find_file_in_bundles,
    find_key_in_bundles,
    find_section_in_bundles,
    get_workspace_snapshot,
)


# ──────────────────────────────────────────────────────────────
# Central dispatcher
# ──────────────────────────────────────────────────────────────

def dispatch(ws: WorkspaceState, tool_name: str, args: dict) -> dict:
    """Route an LLM tool call to the appropriate implementation.

    All handlers return a JSON-serialisable dict.
    Unknown tool names return { "ok": False, "error": "..." }.
    """
    try:
        # ── Group A ──────────────────────────────────────────
        if tool_name == "open_dl_tar":
            return open_dl_tar(ws, args["tar_path"])

        elif tool_name == "list_dl_contents":
            return list_dl_contents(ws, args["dl_id"])

        elif tool_name == "find_file_in_dl":
            return find_file_in_dl(ws, args["dl_id"], args["filename"])

        elif tool_name == "find_key_in_dl":
            return find_key_in_dl(ws, args["dl_id"], args["key"], args.get("section"))

        elif tool_name == "extract_bundle_from_dl":
            return extract_bundle_from_dl(
                ws, args["dl_id"], args["bundle_name"], args["output_dir"]
            )

        # ── Group B ──────────────────────────────────────────
        elif tool_name == "import_bundle_tar":
            return import_bundle_tar(ws, args["tar_path"])

        elif tool_name == "extract_bundle":
            return extract_bundle(ws, args["bundle_id"])

        elif tool_name == "build_bundle":
            return build_bundle(ws, args["bundle_id"], args["output_name"])

        elif tool_name == "validate_bundle":
            return validate_bundle(ws, args["bundle_id"])

        elif tool_name == "sign_bundle":
            return sign_bundle(ws, args["bundle_id"], args.get("signer_type", "dev"))

        elif tool_name == "gen_removal":
            return gen_removal(ws, args["bundle_id"])

        # ── Group C ──────────────────────────────────────────
        elif tool_name == "read_file":
            return read_file(ws, args["bundle_id"], args["filename"], args.get("section"))

        elif tool_name == "read_manifest":
            return read_manifest(ws, args["bundle_id"])

        elif tool_name == "list_bundle_files":
            return list_bundle_files(ws, args["bundle_id"])

        elif tool_name == "edit_ini_key":
            return edit_ini_key(
                ws, args["bundle_id"], args["filename"],
                args["section"], args["key"], args.get("value")
            )

        elif tool_name == "edit_ini_section":
            return edit_ini_section(
                ws, args["bundle_id"], args["filename"],
                args["section"], args["new_content"]
            )

        elif tool_name == "edit_json_key":
            return edit_json_key(
                ws, args["bundle_id"], args["filename"],
                args["key_path"], args["operation"], args.get("value")
            )

        elif tool_name == "edit_manifest":
            return edit_manifest(ws, args["bundle_id"], args["field"], args["value"])

        elif tool_name == "diff_files":
            return diff_files(
                ws,
                args["bundle_id_a"], args["filename_a"],
                args["bundle_id_b"], args["filename_b"],
            )

        elif tool_name == "get_config_summary":
            return get_config_summary(ws, args.get("bundle_ids"))

        elif tool_name == "compare_config_keys":
            return compare_config_keys(
                ws,
                args["bundle_id_a"], args["filename_a"],
                args["bundle_id_b"], args["filename_b"],
            )

        elif tool_name == "get_cert_info":
            return get_cert_info(ws, args.get("bundle_id"))

        # ── Group D ──────────────────────────────────────────
        elif tool_name == "find_file_in_bundles":
            return {"ok": True, "results": find_file_in_bundles(
                ws, args["filename"], args.get("prefix_filter")
            ), "error": ""}

        elif tool_name == "find_key_in_bundles":
            return {"ok": True, "results": find_key_in_bundles(
                ws, args["key"], args.get("section"), args.get("prefix_filter")
            ), "error": ""}

        elif tool_name == "find_section_in_bundles":
            return {"ok": True, "results": find_section_in_bundles(
                ws, args["section"], args.get("prefix_filter")
            ), "error": ""}

        elif tool_name == "get_workspace_snapshot":
            return {"ok": True, "snapshot": get_workspace_snapshot(ws), "error": ""}

        else:
            return {"ok": False, "error": f"Unknown tool: '{tool_name}'"}

    except KeyError as exc:
        return {"ok": False, "error": f"Missing required argument: {exc}"}
    except Exception as exc:
        return {"ok": False, "error": f"Tool '{tool_name}' raised: {exc}"}


# ──────────────────────────────────────────────────────────────
# OpenAI-compatible tool schemas
# ──────────────────────────────────────────────────────────────

TOOL_SCHEMAS: list[dict] = [

    # ── Group A ──────────────────────────────────────────────
    {
        "type": "function",
        "function": {
            "name": "open_dl_tar",
            "description": (
                "Load a DL tar file into the Level 2 index. "
                "Call this first when the user provides a DL tar path. "
                "Reads the bundle list without extracting the tar."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "tar_path": {
                        "type": "string",
                        "description": "Path to the DL tar file (absolute or relative)"
                    }
                },
                "required": ["tar_path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_dl_contents",
            "description": (
                "List all bundles inside a DL tar with name, version, user. "
                "Requires open_dl_tar to have been called first."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "dl_id": {
                        "type": "string",
                        "description": "DL tar ID (filename stem without .tar)"
                    }
                },
                "required": ["dl_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "find_file_in_dl",
            "description": (
                "Find which bundle(s) inside a DL tar contain a given filename. "
                "Uses the indexed file tree — no extraction needed. "
                "Case-insensitive match."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "dl_id":    {"type": "string", "description": "DL tar ID"},
                    "filename": {"type": "string", "description": "Filename to search for (e.g. PREFERREDAIDS.INI)"}
                },
                "required": ["dl_id", "filename"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "find_key_in_dl",
            "description": (
                "Find which bundle(s) inside a DL tar contain an INI key. "
                "Returns INI file paths only — actual key values require "
                "extract_bundle_from_dl first (DL bundles are stored compressed)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "dl_id":   {"type": "string"},
                    "key":     {"type": "string", "description": "INI key name"},
                    "section": {"type": "string", "description": "Optional INI section filter"}
                },
                "required": ["dl_id", "key"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "extract_bundle_from_dl",
            "description": (
                "Extract one bundle from a DL tar to a local directory using "
                "packman.py extract. The bundle is registered in the Level 1 index "
                "so file_tools can read and edit it. Required before editing any "
                "file that lives inside a DL tar."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "dl_id":       {"type": "string", "description": "DL tar ID"},
                    "bundle_name": {"type": "string", "description": "Bundle name to extract (e.g. zzNCR-FiservRC-Kiosk)"},
                    "output_dir":  {"type": "string", "description": "Directory to extract into (created if needed)"}
                },
                "required": ["dl_id", "bundle_name", "output_dir"]
            }
        }
    },

    # ── Group B ──────────────────────────────────────────────
    {
        "type": "function",
        "function": {
            "name": "import_bundle_tar",
            "description": (
                "Extract a standalone zz* .tar bundle into the workspace and "
                "register it in the Level 1 index so it can be read and edited."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "tar_path": {
                        "type": "string",
                        "description": "Path to the standalone bundle .tar file"
                    }
                },
                "required": ["tar_path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "extract_bundle",
            "description": (
                "Unpack a packed Level 1 bundle to a working directory so its "
                "files can be read and edited. No-op if already extracted."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id": {
                        "type": "string",
                        "description": "Bundle ID (name without .tar suffix)"
                    }
                },
                "required": ["bundle_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "build_bundle",
            "description": (
                "Repack an extracted bundle directory back to a .tar using "
                "packman.py build with dev signing. "
                "ALWAYS call validate_bundle first — do NOT build if it reports errors."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id":   {
                        "type": "string",
                        "description": "Bundle ID to build (must be in extracted state)"
                    },
                    "output_name": {
                        "type": "string",
                        "description": "Output .tar filename (e.g. zzNCR-FiservRC-Kiosk-updated.tar)"
                    }
                },
                "required": ["bundle_id", "output_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "validate_bundle",
            "description": (
                "Run packman validation on a bundle. Call this after any edit "
                "and before build_bundle. Check the 'passed' field — show 'output' "
                "to the user when passed=false and do NOT proceed to build."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id": {"type": "string"}
                },
                "required": ["bundle_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "sign_bundle",
            "description": "Sign a bundle with dev (default) or prod certificates using packman.py sign.",
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id":   {"type": "string"},
                    "signer_type": {
                        "type": "string",
                        "enum": ["dev", "prod"],
                        "description": "Signer type. Default: dev"
                    }
                },
                "required": ["bundle_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "gen_removal",
            "description": (
                "Generate a _remove companion bundle for the given bundle using "
                "packman.py gen_removal. The removal bundle can uninstall the "
                "bundle from a device."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id": {"type": "string"}
                },
                "required": ["bundle_id"]
            }
        }
    },

    # ── Group C ──────────────────────────────────────────────
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "Read any file from an extracted bundle. "
                "For INI files, optionally filter to one section. "
                "Returns parsed JSON for .json files, raw text otherwise. "
                "Always call this before editing."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id": {"type": "string"},
                    "filename":  {
                        "type": "string",
                        "description": "Exact filename (e.g. CTLSCONFIG.INI, camcrypto.json)"
                    },
                    "section":   {
                        "type": "string",
                        "description": "Optional INI section name to filter output (without brackets)"
                    }
                },
                "required": ["bundle_id", "filename"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_manifest",
            "description": (
                "Return manifest.json for a bundle as structured data. "
                "Call this when you need version, user, signers, or package names. "
                "REQUIRED before updating version to 'current date' — detect existing format first."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id": {"type": "string"}
                },
                "required": ["bundle_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_bundle_files",
            "description": "List all files inside a bundle (works for both extracted and packed bundles).",
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id": {"type": "string"}
                },
                "required": ["bundle_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "edit_ini_key",
            "description": (
                "Set, update, or delete a single key in one INI section. "
                "Preserves all other lines including comments and ordering. "
                "Pass value=null to delete the key."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id": {"type": "string"},
                    "filename":  {"type": "string"},
                    "section":   {
                        "type": "string",
                        "description": "INI section name (without brackets)"
                    },
                    "key":       {"type": "string", "description": "Key name"},
                    "value":     {
                        "description": "New value string, or null to delete the key"
                    }
                },
                "required": ["bundle_id", "filename", "section", "key"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "edit_ini_section",
            "description": (
                "Replace an entire INI section with new content. "
                "Provide only the key=value lines (no [section] header). "
                "Section is appended if it does not exist."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id":   {"type": "string"},
                    "filename":    {"type": "string"},
                    "section":     {"type": "string"},
                    "new_content": {
                        "type": "string",
                        "description": "Replacement content for the section — key=value lines only, no [header]"
                    }
                },
                "required": ["bundle_id", "filename", "section", "new_content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "edit_json_key",
            "description": (
                "Edit a JSON file in a bundle. "
                "Supports set (overwrite), append (add to array), or remove operations. "
                "Use dot notation for nested keys (e.g. 'config.timeout'). "
                "Use this instead of edit_ini_key when read_file returns JSON ({...})."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id": {"type": "string"},
                    "filename":  {"type": "string"},
                    "key_path":  {
                        "type": "string",
                        "description": "Dot-notation path to the target key (e.g. 'bin_ranges'). Empty string = root object."
                    },
                    "operation": {
                        "type": "string",
                        "enum": ["set", "append", "remove"],
                        "description": "set=overwrite value, append=add to array, remove=delete from array or key"
                    },
                    "value":     {
                        "description": "Value to set/append/remove. Can be string, number, list, or null (for remove)."
                    }
                },
                "required": ["bundle_id", "filename", "key_path", "operation"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "edit_manifest",
            "description": "Update a top-level field in manifest.json. Common fields: version, user, signers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id": {"type": "string"},
                    "field":     {
                        "type": "string",
                        "description": "Field name (e.g. 'version', 'user', 'signers')"
                    },
                    "value":     {"description": "New value for the field"}
                },
                "required": ["bundle_id", "field", "value"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "diff_files",
            "description": (
                "Show a unified diff between two files. "
                "Files can be in different bundles. "
                "Returns identical=true when the files are byte-for-byte the same."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id_a": {"type": "string", "description": "First bundle ID"},
                    "filename_a":  {"type": "string", "description": "First filename"},
                    "bundle_id_b": {"type": "string", "description": "Second bundle ID"},
                    "filename_b":  {"type": "string", "description": "Second filename"}
                },
                "required": ["bundle_id_a", "filename_a", "bundle_id_b", "filename_b"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_config_summary",
            "description": (
                "Parse the three most frequently-changed config files "
                "(config.usr1, CAMCORE.INI, camcrypto.json) across all extracted "
                "bundles in a single call. Returns structured data with highlighted "
                "key values so you can inspect them without calling read_file three "
                "times. Call this right after extracting a build to get a quick overview."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": (
                            "Optional list of bundle IDs to restrict the scan. "
                            "Omit (or pass an empty list) to scan ALL extracted bundles."
                        )
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "compare_config_keys",
            "description": (
                "Compare INI keys between two config files (in any two bundles). "
                "Returns three groups: keys common to both (with values), keys only "
                "in file A, keys only in file B, and a subset of common keys where "
                "the values differ. Use this instead of manual read_file + analysis "
                "when asked 'what keys are shared / different between X and Y'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id_a": {"type": "string", "description": "First bundle ID"},
                    "filename_a":  {"type": "string", "description": "First INI filename (e.g. config.usr1)"},
                    "bundle_id_b": {"type": "string", "description": "Second bundle ID"},
                    "filename_b":  {"type": "string", "description": "Second INI filename (e.g. CAMCORE.INI)"},
                },
                "required": ["bundle_id_a", "filename_a", "bundle_id_b", "filename_b"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_cert_info",
            "description": (
                "Parse the CMS signature certificates (manifest.json.1.cms / "
                "manifest.json.2.cms) from one or all extracted bundles and return "
                "cert details: subject CN, issuer CN, signature algorithm, signer type, "
                "platform, sponsor ID, and a PASS/FAIL status. "
                "FAIL means the issuer contains 'Customer Dev' — a dev-only cert "
                "that must NOT appear in production builds. "
                "Use this when asked: 'tell me about the certs', 'who signed this bundle', "
                "'validate the certs', 'is this production-signed', etc."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "bundle_id": {
                        "type": "string",
                        "description": (
                            "Optional. If given, inspect only that bundle. "
                            "If omitted, all extracted bundles are scanned."
                        )
                    }
                },
                "required": []
            }
        }
    },

    # ── Group D ──────────────────────────────────────────────
    {
        "type": "function",
        "function": {
            "name": "find_file_in_bundles",
            "description": (
                "Find which Level 1 bundles contain a given filename. "
                "Use this before read_file when you don't know which bundle has the file."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "filename":      {"type": "string"},
                    "prefix_filter": {
                        "type": "string",
                        "description": "Optional prefix to narrow results: 'z', 'zz', or 'zzz'"
                    }
                },
                "required": ["filename"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "find_key_in_bundles",
            "description": (
                "Find all Level 1 bundles and INI files that contain a given key, "
                "with their current values. Only works for extracted bundles."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "key":           {"type": "string", "description": "INI key name"},
                    "section":       {"type": "string", "description": "Optional section filter"},
                    "prefix_filter": {"type": "string", "description": "Optional prefix filter"}
                },
                "required": ["key"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "find_section_in_bundles",
            "description": "Find all Level 1 bundles that contain a given INI section name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "section":       {
                        "type": "string",
                        "description": "INI section name (without brackets)"
                    },
                    "prefix_filter": {"type": "string", "description": "Optional prefix filter"}
                },
                "required": ["section"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_workspace_snapshot",
            "description": (
                "Return a full summary of the workspace: all Level 1 bundles, "
                "all Level 2 DL tars, and recent edits. "
                "Call this if you are unsure what is currently loaded."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
]
