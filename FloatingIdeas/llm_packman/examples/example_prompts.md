# Example Prompt Chains

Each example shows: user prompt → tool calls RooCode would make → the CLI commands it runs → reply.

All commands run from workspace root `c:/Copilot/New_Packman`.

---

## Example 1 — Edit a single bundle config (Level 1)

**You:** `Change Mastercard CVMLimit to 000000020000 in zzNCR-FiservRC-Kiosk`

```
RooCode →  find_section_in_bundles
$ python FloatingIdeas/llm_packman/cli.py find_section_in_bundles '{"section": "Mastercard.Config", "prefix_filter": "zz"}'
→ [{ "bundle_id": "zzNCR-FiservRC-Kiosk", "file": "CTLSCONFIG.INI", ... }]

RooCode →  read_file (section filter)
$ python FloatingIdeas/llm_packman/cli.py read_file '{"bundle_id": "zzNCR-FiservRC-Kiosk", "filename": "CTLSCONFIG.INI", "section": "Mastercard.Config"}'
→ "[Mastercard.Config]\nCVMLimit=000000010000\n..."

RooCode →  edit_ini_key
$ python FloatingIdeas/llm_packman/cli.py edit_ini_key '{"bundle_id": "zzNCR-FiservRC-Kiosk", "filename": "CTLSCONFIG.INI", "section": "Mastercard.Config", "key": "CVMLimit", "value": "000000020000"}'
→ { "ok": true, "old_value": "000000010000", "new_value": "000000020000" }

RooCode →  validate_bundle
$ python FloatingIdeas/llm_packman/cli.py validate_bundle '{"bundle_id": "zzNCR-FiservRC-Kiosk"}'
→ { "ok": true, "passed": true }

RooCode →  build_bundle
$ python FloatingIdeas/llm_packman/cli.py build_bundle '{"bundle_id": "zzNCR-FiservRC-Kiosk", "output_name": "zzNCR-FiservRC-Kiosk-updated.tar"}'
→ { "ok": true, "output_path": "c:/Copilot/New_Packman/zzNCR-FiservRC-Kiosk-updated.tar" }
```

**Reply:** Done. Changed CVMLimit from `000000010000` → `000000020000` in `[Mastercard.Config]` of `CTLSCONFIG.INI`. Rebuilt as `zzNCR-FiservRC-Kiosk-updated.tar`.

---

## Example 2 — Inspect the DL tar contents (Level 2)

**You:** `What bundles are inside XPI-Neo-21.4.28.1-Test-260219?`

```
RooCode →  open_dl_tar
$ python FloatingIdeas/llm_packman/cli.py open_dl_tar '{"tar_path": "FloatingIdeas/XPI-Neo-21.4.28.1-Test-260219.tar"}'
→ { "ok": true, "dl_id": "XPI-Neo-21.4.28.1-Test-260219", "bundle_count": 62 }

RooCode →  list_dl_contents
$ python FloatingIdeas/llm_packman/cli.py list_dl_contents '{"dl_id": "XPI-Neo-21.4.28.1-Test-260219"}'
→ { "ok": true, "bundle_count": 62, "bundles": [{ "name": "00removeall_usr1" }, { "name": "authman-userconf" }, ...] }
```

**Reply:** The DL tar contains 62 bundles including `00removeall_usr1`, `authman-userconf`, `FP`, `zXPI-HTML`, `zzNCR-FiservRC-Kiosk`, and 57 more. Two bundles have Level 1 matches in your workspace: `zXPI-HTML` and `zXPI-HTML_remove`.

---

## Example 3 — Cross-bundle search inside DL tar (Level 2)

**You:** `Does PREFERREDAIDS.INI appear in more than one bundle inside the DL tar?`

```
RooCode →  open_dl_tar  (if not already opened)
$ python FloatingIdeas/llm_packman/cli.py open_dl_tar '{"tar_path": "FloatingIdeas/XPI-Neo-21.4.28.1-Test-260219.tar"}'

RooCode →  find_file_in_dl
$ python FloatingIdeas/llm_packman/cli.py find_file_in_dl '{"dl_id": "XPI-Neo-21.4.28.1-Test-260219", "filename": "PREFERREDAIDS.INI"}'
→ { "ok": true, "count": 0, "results": [] }
```

**Reply:** `PREFERREDAIDS.INI` is not visible in the DL tar's top-level file tree. The DL tar stores each bundle as a compressed archive (`.csd.tgz`); to search inside a specific bundle's files, use `extract_bundle_from_dl` first. Based on your Level 1 workspace, `PREFERREDAIDS.INI` lives in `zzNCR-FiservRC-Kiosk`. If that bundle is in the DL tar, you would need to extract it first.

---

## Example 4 — Cross-bundle key query across Level 1 workspace

**You:** `Which zz bundles have a CountryCode setting and what are their values?`

```
RooCode →  find_key_in_bundles
$ python FloatingIdeas/llm_packman/cli.py find_key_in_bundles '{"key": "CountryCode", "prefix_filter": "zz"}'
→ [
    { "bundle_id": "zzNCR-FiservRC-Kiosk", "file": "CTLSCONFIG.INI", "section": "Terminal",          "value": "0840" },
    { "bundle_id": "zzNCR-FiservRC-Kiosk", "file": "CTLSCONFIG.INI", "section": "Visa.Config",       "value": "0840" },
    { "bundle_id": "zzNCR-FiservRC-Kiosk", "file": "CTLSCONFIG.INI", "section": "Mastercard.Config", "value": "0840" }
  ]
```

**Reply:** Found `CountryCode` in 1 bundle (`zzNCR-FiservRC-Kiosk`) across 3 sections of `CTLSCONFIG.INI`: `[Terminal]=0840`, `[Visa.Config]=0840`, `[Mastercard.Config]=0840`.

---

## Example 5 — Bulk edit across multiple bundles (Level 1)

**You:** `Add TIMEOUT=30 under [Terminal] in every zz bundle that has that section`

```
RooCode →  find_section_in_bundles
$ python FloatingIdeas/llm_packman/cli.py find_section_in_bundles '{"section": "Terminal", "prefix_filter": "zz"}'
→ [{ "bundle_id": "zzNCR-FiservRC-Kiosk", "file": "CTLSCONFIG.INI" }]

# For each bundle found:
RooCode →  read_file
$ python FloatingIdeas/llm_packman/cli.py read_file '{"bundle_id": "zzNCR-FiservRC-Kiosk", "filename": "CTLSCONFIG.INI", "section": "Terminal"}'
→ current section content (no TIMEOUT key present)

RooCode →  edit_ini_key
$ python FloatingIdeas/llm_packman/cli.py edit_ini_key '{"bundle_id": "zzNCR-FiservRC-Kiosk", "filename": "CTLSCONFIG.INI", "section": "Terminal", "key": "TIMEOUT", "value": "30"}'
→ { "ok": true, "old_value": null, "new_value": "30" }

RooCode →  validate_bundle
$ python FloatingIdeas/llm_packman/cli.py validate_bundle '{"bundle_id": "zzNCR-FiservRC-Kiosk"}'
→ { "ok": true, "passed": true }

RooCode →  build_bundle
$ python FloatingIdeas/llm_packman/cli.py build_bundle '{"bundle_id": "zzNCR-FiservRC-Kiosk", "output_name": "zzNCR-FiservRC-Kiosk-timeout.tar"}'
→ { "ok": true }
```

**Reply:** Done. Added `TIMEOUT=30` to `[Terminal]` in 1 bundle: `zzNCR-FiservRC-Kiosk` → rebuilt as `zzNCR-FiservRC-Kiosk-timeout.tar`.

---

## Example 6 — Pull a bundle from DL tar, edit it, rebuild (spanning both levels)

**You:** `Extract zzNCR-EMV-cfgusr1 from the DL tar, set EMVCFGDONE=1, rebuild`

```
RooCode →  open_dl_tar
$ python FloatingIdeas/llm_packman/cli.py open_dl_tar '{"tar_path": "FloatingIdeas/XPI-Neo-21.4.28.1-Test-260219.tar"}'

RooCode →  extract_bundle_from_dl
$ python FloatingIdeas/llm_packman/cli.py extract_bundle_from_dl '{"dl_id": "XPI-Neo-21.4.28.1-Test-260219", "bundle_name": "zzNCR-EMV-cfgusr1", "output_dir": "c:/Copilot/New_Packman/tmp/edit"}'
→ { "ok": true, "bundle_dir": "c:/Copilot/New_Packman/tmp/edit/zzNCR-EMV-cfgusr1", "registered": true }

RooCode →  read_file
$ python FloatingIdeas/llm_packman/cli.py read_file '{"bundle_id": "zzNCR-EMV-cfgusr1", "filename": "config.usr1"}'
→ "[reg]\nEMVCFGDONE=0\n"

RooCode →  edit_ini_key
$ python FloatingIdeas/llm_packman/cli.py edit_ini_key '{"bundle_id": "zzNCR-EMV-cfgusr1", "filename": "config.usr1", "section": "reg", "key": "EMVCFGDONE", "value": "1"}'
→ { "ok": true, "old_value": "0", "new_value": "1" }

RooCode →  validate_bundle
$ python FloatingIdeas/llm_packman/cli.py validate_bundle '{"bundle_id": "zzNCR-EMV-cfgusr1"}'
→ { "ok": true, "passed": true }

RooCode →  build_bundle
$ python FloatingIdeas/llm_packman/cli.py build_bundle '{"bundle_id": "zzNCR-EMV-cfgusr1", "output_name": "zzNCR-EMV-cfgusr1-v2.tar"}'
→ { "ok": true, "output_path": "c:/Copilot/New_Packman/zzNCR-EMV-cfgusr1-v2.tar" }
```

**Reply:** Done. Set `EMVCFGDONE`: `0` → `1` in `[reg]` of `config.usr1`. Rebuilt as `zzNCR-EMV-cfgusr1-v2.tar`. You can now merge this back into your DL tar using the Package Manager Merge tool.

---

## Example 7 — Find and edit a JSON file

**You:** `Update camcrypto.json in zzSomeCrypto with new bin ranges 46179701, 55673562`

```
RooCode →  get_workspace_snapshot  (to confirm zzSomeCrypto is loaded)
$ python FloatingIdeas/llm_packman/cli.py get_workspace_snapshot '{}'

RooCode →  find_file_in_bundles
$ python FloatingIdeas/llm_packman/cli.py find_file_in_bundles '{"filename": "camcrypto.json"}'
→ [{ "bundle_id": "zzSomeCrypto", "state": "extracted" }]

RooCode →  read_file
$ python FloatingIdeas/llm_packman/cli.py read_file '{"bundle_id": "zzSomeCrypto", "filename": "camcrypto.json"}'
→ { "bin_ranges": ["12345678", "98765432"], "version": "1.0" }
  (content starts with { → JSON, so use edit_json_key)

RooCode →  edit_json_key
$ python FloatingIdeas/llm_packman/cli.py edit_json_key '{"bundle_id": "zzSomeCrypto", "filename": "camcrypto.json", "key_path": "bin_ranges", "operation": "append", "value": ["46179701", "55673562"]}'
→ { "ok": true, "old_value": ["12345678", "98765432"], "new_value": ["12345678", "98765432", "46179701", "55673562"] }

RooCode →  validate_bundle
$ python FloatingIdeas/llm_packman/cli.py validate_bundle '{"bundle_id": "zzSomeCrypto"}'

RooCode →  build_bundle
$ python FloatingIdeas/llm_packman/cli.py build_bundle '{"bundle_id": "zzSomeCrypto", "output_name": "zzSomeCrypto-updated.tar"}'
```

**Reply:** Done. Appended 2 new bin ranges to `camcrypto.json`. `bin_ranges` now contains 4 entries: `[12345678, 98765432, 46179701, 55673562]`. Bundle rebuilt as `zzSomeCrypto-updated.tar`.

> **Why `edit_json_key` and not `edit_ini_key`?** After `read_file` returned content starting with `{`, the LLM identified it as JSON and selected the correct tool — no file extension guessing needed.

---

## How to activate this in RooCode

1. Open RooCode settings (gear icon)
2. Create a new custom mode called **"📦 Packman Assistant"**
3. Paste the contents of [`system_prompt.txt`](system_prompt.txt) into the **System Prompt** field
4. Set **Allowed Tools**: `execute_command` (required to run the CLI commands above)
5. Save and switch to the new mode
6. Type any of the example prompts above

RooCode will call `python FloatingIdeas/llm_packman/cli.py ...` for each tool, read the JSON output, reason about what to do next, and give you a natural language reply — exactly as shown in these examples.
