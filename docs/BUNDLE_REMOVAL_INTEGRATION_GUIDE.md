# Bundle Removal Integration - User Guide

## Overview

The Bundle Removal functionality has been integrated directly into the **"Rename and Rebuild"** tab, allowing you to manage bundle removal lists seamlessly as part of your package modification workflow.

## Key Features

- **In-place editing**: Manage bundle removal lists directly from the Rename and Rebuild interface
- **Visual feedback**: See the count of bundles marked for removal in each `_remove` bundle box
- **Interactive editor**: Add, edit, or delete bundle names with an intuitive dialog interface
- **Final confirmation**: Review and confirm all changes before saving with checkboxes
- **Automatic updates**: Changes are saved to manifest.json immediately when confirmed

## When to Use

Use this feature when you need to:
- Update the list of bundles to be removed from a removal package
- Add new bundles to an existing removal list
- Edit or remove bundle names from the removal list
- Review what bundles are currently marked for removal

## How It Works

### Step 1: Load an Archive

1. Open the **"Rename and Rebuild"** tab
2. Click **Browse** to select an archive file (`.tar`, `.tgz`, etc.)
3. The archive will be extracted and bundles will be displayed in visual boxes

### Step 2: Identify Removal Bundles

Look for bundles that end with `_remove` (e.g., `zzNCR-EMV-cfgusr1_remove`). These bundles will show:
- **Type**: "Removal Bundle"
- **Removal Bundle Management** section with:
  - Current count: "Bundles to remove: X"
  - **Manage Removal Bundles** button

### Step 3: Manage Removal List

1. Click the **"Manage Removal Bundles"** button on a `_remove` bundle
2. A confirmation dialog appears: "Do you want to update the removal bundle list?"
3. Click **Yes** to proceed to the editor

### Step 4: Edit Bundle List

The Bundle Removal Editor dialog provides three sections:

#### Current Bundles Section
- Displays all bundles currently marked for removal
- Each bundle has:
  - **Edit** button: Click to modify the bundle name
  - **Delete** button: Remove the bundle from the list

#### Add New Bundle Section
- Enter a new bundle name in the text field
- Click **Add** or press Enter
- The bundle will be added to the list
- Duplicate checking prevents adding the same bundle twice

#### Final Confirmation Section
- Shows all bundles with checkboxes (all checked by default)
- Uncheck any bundles you want to exclude
- This is your final review before saving

### Step 5: Save Changes

1. Review the final bundle list
2. Click **Save** to update the manifest.json
3. Click **Cancel** to discard all changes

A success message confirms the update:
- "Successfully updated removal bundle list for '[bundle_name]'"
- "Total bundles marked for removal: X"

### Step 6: Build Package

1. Make any other needed changes (renaming bundles/packages)
2. Click **"Build Package"** when ready
3. The updated manifest.json files will be included in the rebuilt package

## Example Workflow

### Scenario: Update removal list for zzNCR-EMV-cfgusr1_remove

1. **Load Archive**: Select `WFM-configusr1-251204.tar`
2. **Find Bundle**: Locate `zzNCR-EMV-cfgusr1_remove` bundle box
3. **Check Count**: Shows "Bundles to remove: 3"
4. **Open Editor**: Click "Manage Removal Bundles" → Click "Yes"
5. **Current List Shows**:
   - zzNCR-EMV-cfgusr1
   - zzWFM-BIN
   - zXPI-HTML
6. **Add New Bundle**: Type "zzNewBundle" → Click "Add"
7. **Edit Existing**: Click "Edit" next to zzWFM-BIN → Change to "zzWFM-BIN-Updated"
8. **Review Final List**:
   - ☑ zzNCR-EMV-cfgusr1
   - ☑ zzWFM-BIN-Updated
   - ☑ zXPI-HTML
   - ☑ zzNewBundle
9. **Uncheck** zXPI-HTML (decided not to remove it)
10. **Save**: Click "Save" → Success message appears
11. **Build**: Click "Build Package" to create the updated archive

## Visual Guide

### Bundle Box with Removal Management

```
┌─────────────────────────────────────────────┐
│ Bundle: zzNCR-EMV-cfgusr1_remove           │
├─────────────────────────────────────────────┤
│ Type: Removal Bundle                        │
│ Manifest: Found                             │
│ Rename Bundle: [zzNCR-EMV-cfgusr1_remove]  │
│ Bundle Version (YYMMDD): [disabled]         │
├─────────────────────────────────────────────┤
│ Packages:                                   │
│ (package list shown here)                   │
├─────────────────────────────────────────────┤
│ Removal Bundle Management:                  │
│ Bundles to remove: 4                        │
│        [Manage Removal Bundles]             │
└─────────────────────────────────────────────┘
```

### Bundle Removal Editor Dialog

```
┌──────────────────────────────────────────────┐
│ Edit Removal Bundle List - [bundle_name]    │
├──────────────────────────────────────────────┤
│ Current bundles marked for removal:          │
│ ┌──────────────────────────────────────────┐ │
│ │ [zzNCR-EMV-cfgusr1]  [Edit]  [Delete]   │ │
│ │ [zzWFM-BIN]          [Edit]  [Delete]   │ │
│ └──────────────────────────────────────────┘ │
│                                              │
│ Add new bundle to removal list:             │
│ ┌──────────────────────────────────────────┐ │
│ │ [Enter bundle name...]         [Add]    │ │
│ └──────────────────────────────────────────┘ │
│ ──────────────────────────────────────────── │
│ Final bundle removal list (uncheck to       │
│ exclude):                                    │
│ ┌──────────────────────────────────────────┐ │
│ │ ☑ zzNCR-EMV-cfgusr1                     │ │
│ │ ☑ zzWFM-BIN                             │ │
│ │ ☑ zzNewBundle (newly added)             │ │
│ └──────────────────────────────────────────┘ │
│                                              │
│            [Save]        [Cancel]            │
└──────────────────────────────────────────────┘
```

## Important Notes

### Manifest Structure

The feature works with the standard manifest.json structure:

```json
{
  "name": "zzNCR-EMV-cfgusr1_remove",
  "version": "251204.0.0",
  "bundle_remove": {
    "bundles": [
      {"name": "zzNCR-EMV-cfgusr1"},
      {"name": "zzWFM-BIN"},
      {"name": "zXPI-HTML"}
    ]
  }
}
```

### Bundle Naming

- Bundle names should match exactly the name of the bundle to be removed
- Names are case-sensitive
- No special validation is performed on bundle names (assumes you know what to remove)

### When to Use vs. Bundle Removal Tool Tab

**Use Rename and Rebuild Integration when**:
- You're already working in the Rename and Rebuild workflow
- You need to update removal lists as part of renaming bundles
- You want to see the removal count alongside other bundle information

**Use Bundle Removal Tool Tab when**:
- You need to process a standalone removal package
- You want to update multiple `_remove` bundles in batch
- You have a `.tar` file specifically for bundle removal

### Workflow Integration

The bundle removal updates integrate seamlessly with other Rename and Rebuild operations:

1. **Extract** → Bundles displayed with removal management
2. **Manage Removals** → Update bundle lists as needed
3. **Rename Bundles** → Use "Save All Renames" if needed
4. **Build Package** → All changes (removals + renames) included

### Console Log

All operations are logged to the console pane:
- ✅ Green text: Successful operations
- ⚠️ Orange text: Warnings
- ❌ Red text: Errors

Example log output:
```
Successfully updated removal bundle list in manifest.json
Updated removal list for zzNCR-EMV-cfgusr1_remove: 4 bundle(s)
```

## Troubleshooting

### "Manifest Not Found" Warning

**Problem**: Clicked "Manage Removal Bundles" but got a warning about missing manifest.json

**Solution**: 
- The bundle must have a manifest.json file
- If missing, the bundle cannot be managed
- Check if the archive extracted correctly

### "Duplicate Bundle" Warning

**Problem**: Trying to add a bundle name that already exists

**Solution**:
- The bundle is already in the list
- Use the Edit button to modify the existing entry instead

### Changes Not Reflected in Built Package

**Problem**: Updated removal list but changes not in final package

**Solution**:
- Ensure you clicked "Save" in the editor dialog
- Check console log for success message
- Verify "Build Package" was clicked after saving changes

### Empty Bundle Name Error

**Problem**: Tried to add an empty bundle name

**Solution**:
- Enter a valid bundle name before clicking "Add"
- Bundle names cannot be empty or whitespace-only

## Technical Details

### File Modifications

When you save changes, the system:
1. Reads the current manifest.json
2. Updates the `bundle_remove.bundles` array
3. Writes the modified JSON back to the file
4. Preserves all other manifest fields

### Error Handling

- JSON parsing errors are caught and logged
- File I/O errors are handled gracefully
- Invalid operations show user-friendly error messages
- All operations are logged for troubleshooting

### Performance

- Reading bundle lists is instantaneous
- Editor dialog loads current state efficiently
- Save operations are atomic (all-or-nothing)
- No impact on overall build time

## Best Practices

1. **Review Before Saving**: Always check the final checklist before clicking Save
2. **Use Descriptive Names**: Ensure bundle names match the actual bundles to remove
3. **Check Logs**: Monitor console output for confirmation of operations
4. **Test Builds**: After major changes, test the built package to verify removals
5. **Keep Backups**: Maintain backup copies of important removal packages

## Support

For issues or questions:
- Check console log for detailed error messages
- Verify manifest.json structure is correct
- Ensure bundle names are valid
- Review this guide for correct usage patterns

---

**Version**: 1.0  
**Last Updated**: December 11, 2025  
**Compatible With**: Package Manager v251210 and later