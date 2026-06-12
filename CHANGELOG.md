# Packman changelog

## 1.9.3
* ADKPACK-218: vos3: add new common dir /etc/launcher.env

## 1.9.2
* ADKPACK-216: support replayable sponsor change
* ADKPACK-217: add exception for dangling on preexisting directories

## 1.9.1
* ADKPACK-215: fix targeting rules with dst target must be subset of src

## 1.9.0
* ADKPACK-207: vos3: add "per device mode" validation
* ADKPACK-210: vos3: allow but warn on dlfiles with prod signed system and osdev signed user
* ADKPACK-211: fix password documentation from "characters" to "digits"
* ADKPACK-212: add sn to pwd file names if target sn is single device sn
* ADKPACK-213: extend list on repeated command line options

## 1.8.1
* ADKPACK-205: vos3: make strict signature algorithm checks on cms
* ADKPACK-206: vos3: check and forbid sub-directories for "font_ro" package type
* ADKPACK-209: vos3: allow without warning dangling link targeting /persist/* (Neo2)

## 1.8.0
* ADKPACK-30: add ui inline editing
* ADKPACK-38: add version and executable details on capabilities for security listing
* ADKPACK-95: vos3 detect wrong usage of 'hook' field in manifest if no hook package present in manifest
* ADKPACK-110: vos3 skip ldconfig symlink check on hook packages
* ADKPACK-186: check signature algorithm and prod/dev mismatchs on vos3
* ADKPACK-187: improve build command documentation for vos3
* ADKPACK-198: prevent elf64 in user bundles
* ADKPACK-199: detect differential and display error when using extract
* ADKPACK-202: fix dox for sponsor_change_create example
* ADKPACK-203: add packman version to error/warning line

## 1.7.2
* ADKPACK-195: support version_extension in manifest, use extended_version for vhq manifest
* ADKPACK-196: detect 64 bits elf files
* ADKPACK-197: support apk+zip format with Android manifest for upwd

## 1.7.1
* ADKPACK-188: do not deploy README.md
* ADKPACK-189: vos3: improve error message for differential not supported
* ADKPACK-190: support neo2 hw platform name
* ADKPACK-191: vos3: add new property "timeout" in manifest under hook object
* ADKPACK-192: add bsdiff4 license and create toc of licenses
* ADKPACK-193: fix diff wrong bundle signature
* ADKPACK-194: fix validation on missing changeset entry + test

## 1.7.0
* ADKPACK-156: dlfile database + differential operations
* ADKPACK-184: vos3: add helper for file dev cms signature (internal only)

## 1.6.5
* ADKPACK-179: sort capabilities in listing for report type 'target'
* ADKPACK-181: check manifest coherency for installer_hook and naming
* ADKPACK-182: add ui info for cms encryption (pwd)
  - `packmanlib.asn1.cmsinfo.CmsInfo` renamed to`packmanlib.asn1.cmssignature.CmsSignature`
* ADKPACK-183: change cwd in vfisigner call to workaround filepath on Windows

## 1.6.4
* ADKPACK-176 vaos: add upwd creation for vaos platform

## 1.6.3
* ADKPACK-178: revert to compatible usage of the class VOSVHQManifestLister

## 1.6.2
* ADKPACK-177: vos3: allow merge of upwd and uvrk to dlfiles

## 1.6.1
* ADKPACK-173: fix group in target report listing
* ADKPACK-174: vos3: update & rename test encryption cert/public key (upwd)
* ADKPACK-175: vos3: make cpapp_ro readable for apm config service (user app)

## 1.6.0
* ADKPACK-162: support custom UPWD custom encryption certificates

## 1.5.8
* ADKPACK-166: vos3: prevent "install_seal" bundle in dlfile
* ADKPACK-167: add targeting to bundle filters (and list "target" report)
* ADKPACK-168: vos3: (target listing) force symlinks mode to 777 and system:system for dirs in system_ro
* ADKPACK-169: fix no umask option
* ADKPACK-170: fix tgz in csd
* ADKPACK-171: parse SponsorCertif.crt
* ADKPACK-172: vos3: detect missing CSD entries (vs manifest)

## 1.5.7
* ADKPACK-160: vos3: check version range start > end
* ADKPACK-161: vos3: report missing criteria in targets
* ADKPACK-163: vos3: show ownership and sponsor dependencies in report
* ADKPACK-165: vos3: fix coherency check on targeting conflicts

## 1.5.6
* ADKPACK-32: make version range start & end optional
* ADKPACK-153: fix extract for bundle names with a dot
* ADKPACK-154: remove any reference to unsigned data for vos3, warning for
* ADKPACK-155: improve hook executable in manifest schema
* ADKPACK-157: add serial numbers dependency
* ADKPACK-158: use fixed path for uploads in ui
* ADKPACK-159: add bundle ownership + test on ownership and dependencies

## 1.5.5
* ADKPACK-152: reduce minimal numpy version to 1.21.5

## 1.5.4
* ADKPACK-149: add an experimental similarity report
* ADKPACK-150: fix missing directories in "target" report
* ADKPACK-151: update licenses

## 1.5.3
* ADKPACK-144: Improve merge documentation
* ADKPACK-145: vos3: add a report type listing on-platform file list
* ADKPACK-146: avoid windows AV issues with retries on remove dir and in memory extract prepare
* ADKPACK-147: fix ui preview and add support for .conf preview
* ADKPACK-148: new_cp_structure

## 1.5.2
* ADKPACK-142: set system group for cpapp_ro package
* ADKPACK-143: fix ui issue when pickling archive

## 1.5.1
* ADKPACK-141: transform targeting for sponsor into dependency for sponsor

## 1.5.0
* ADKPACK-67: system hook only for root
* ADKPACK-99: build_cpapp
* ADKPACK-104: use asn1crypto instead of openssl for cmsinfo
* ADKPACK-105: force optim dir first and ignore it when rebuilding
* ADKPACK-127: vos1/2 use asn1crypto for certificates
* ADKPACK-128: use asn1crypto for signatures, remove dependency on pyasn1, avoid using openssl dump for better cert information
* ADKPACK-129: add sponsor for targeting
* ADKPACK-130 align rsa parameters with signing portal
* ADKPACK-131 add gen removal
* ADKPACK-132 generate activation
* ADKPACK-133 avoid subprocess call in autotest
* ADKPACK-134 selective merge
* ADKPACK-136: reorganize test_resources
* ADKPACK-137: fix nocheck option, harmonize usage of platform
* ADKPACK-139: add keep_manifest, remove vrk2_payload package type
* ADKPACK-140: add cpapp_convert for appdev

## 1.4.0
* ADKPACK-122: add packmancli directory to MANIFEST.in
* ADKPACK-123: vos1&2 prevent flash dir in root of user packages
* ADKPACK-124: add kernelfs cert keys
* ADKPACK-125: ensure sponsor id coherency
* ADKPACK-126: add stat command

## 1.3.0
* ADKPACK-17: add support for vos3 targeting
* ADKPACK-119: add dependency report type to list command
* ADKPACK-120: remove documentation on API and platform vos2_legacy

## 1.2.3
* ADKPACK-117: upwd support with official dev key
* ADKPACK-116: fix detection of wrong dlfile naming when merging
* ADKPACK-115: avoid merge prevalidation if vfi_nocheck is used

## 1.2.2
* ADKPACK-114: vos3: restore hidden "up_build" command for backward compatibility

## 1.2.1
* ADKPACK-112: vos3: ignore caps in installer hook digests

## 1.2.0
* ADKPACK-98: Conflicting directory entry observed in Vegas BSP
* ADKPACK-102: vos3: add support for "tamper" access group
* ADKPACK-100: fix empty info version in vos3 adk dl manifest file
* ADKPACK-103: fix packman merge (-t vos3) allows merge of uvrk (special) dl with install dl
* ADKPACK-106: vos3: remove support for "tamper" access group
* ADKPACK-101: vos3: creation of password change packages (upwd)
* ADKPACK-108: vos3: support capabilities on hooks
* ADKPACK-109: vos3: Fix digest for hook_capabilities
* ADKPACK-111: vos3: Mark upwd command as experimental

## 1.1.1
* ADKPACK-96: extend VOS3_COMMON_DIRS

## 1.1.0
* ADKPACK-81: support file signatures in extract and build
* ADKPACK-88: check system dynamic entries
* ADKPACK-89: fix wrong conflict on data
* ADKPACK-90: forbid user_ro symlink overwrite
* ADKPACK-91: verifone rebranding
* ADKPACK-92: provide location of failed build and add hint for '-r'
* ADKPACK-93: ui basic json & cms view

## 1.0.1
* ADKPACK-25: vos1: fix writable attribute of signed node
* ADKPACK-84: vos3: be more restrictive on shared object validation
* ADKPACK-85: vos3: prevent empty bundles
* ADKPACK-86: vos3: prevent empty packages
* ADKPACK-87: vos3: Detect and forbid shipping of fonts.dir and fonts.scale

## 1.0.0
* ADKPACK-72: fix wrong conflict reported among hooks
* ADKPACK-61: vos3: support sponsor ID removal & change
* ADKPACK-71: fix installation guide inconsistency
* ADKPACK-46: simplify packman.py launch
* ADKPACK-75: allow higher versions for python dependencies
* ADKPACK-76: set VHQ metadata
* ADKPACK-80: fix issue during validation on windows systems
* ADKPACK-77: support uvrk
* ADKPACK-82: fix manifest_schema.json
* ADKPACK-83: do not warn for dangling symlinks on volatile locations

## 1.0.0-beta15
* ADKPACK-69: vos3: fix merge CSD digest and add CSD digest check on validation

## 1.0.0-beta14
* VOSTINS-12: Installer hooks should not be alone in dlfile
* ADKPACK-57: vos3: avoid calling interpreter in keywrap
* ADKPACK-58: vos3: check shared objects vs ldconfig
* ADKPACK-60: danglink symlinks
* ADKPACK-62: clear validation report before updating
* ADKPACK-63: report error fcaps location
* ADKPACK-64: fix wrong dangling symlink warning on dirs
* ADKPACK-65: remove /run/qcomdata warning on symlink
* ADKPACK-66: allow user hooks for sys users
* ADKPACK-68: vos3: csd & inf content readonly if manifest can't be signed
* new dependency: pyelftools
* removed toplevel about.py

## 1.0.0-beta13
* ADKPACK-55: vos3: deprecate signers SYSTEM,ADK,CP,SDI in favor of SECURITY,MW
* ADKPACK-54: vos3: support vrk2_payload and test
* ADKPACK-49: vos3: add packager name and version to manifest

## 1.0.0-beta12
* ADKPACK-56: vos3: for symlinks mode to 777

## 1.0.0-beta11
* ADKPACK-53 vos3: fix dlfile merge with meta files
* VOSTINS-140 vos3: fix user_hook package type for usrX

## 1.0.0-beta10
* ADKPACK-15 vos3: generation of VHQ manifest
* ADKPACK-45 vos3: addition of help examples
* ADKPACK-51 vos3: do not change manifest file when applying signature files
* VOSTINS-82 vos3: instant_hook package type for factory and repair centers

## 1.0.0-beta9
* ADKPACK-44 Option to force permissions on windows
    * vos3: keep permissions on extract
    * vos3: add option to force permissions on windows
    * vos3: fix test on force permissions on windows

## 1.0.0-beta8
* ADKPACK-35 security audit
    * vos3: add security audit listing
    * vos3: check explicitly report types in list
* ADKPACK-39 vos3: no smime cap in signatures
* ADKPACK-37 force permission dir rework
    * vos3: ignore pre-existing cms signatures on build
    * vos3: warning on fixed permissions + collapsing
    * vos3: check additional coherency of manifest content
    * added more common dirs:
        * /etc/rcX.d
        * /etc/default
* ADKPACK-42 fix permissions non exec
* VOSTINS-83: Fixed usr package signing with SPONSORA and SPONSORB
* script to generate iss samples
* Fix bug in zip create
### Incompatible change:
* report is now a member of node:
  replace `Report.create(archive)` with `archive.report.update()`

## 1.0.0-beta7
* ADKPACK-36 vos3: force common directories to have 755 permissions
* vos3: new parameter for cli `extract`:
  `--nostrip`:  do not strip manifest and changeset
* vos3: provide additional info on conflicts

## 1.0.0-beta6
* ADKPACK-22 vos3: add new cli commands:
    * zip_create
    * zip_sign
    * zip_apply
* ADKPACK-33 secondary RSA signature
* change interface of `SignerFactory`

## 1.0.0-beta5
* ADKPACK-21 vos2: remove migration license support
* ADKPACK-27 vos3: added CMS signature generation
* ADKPACK-31 vos3: added double CMS signatures
* vos3: Remove hard coded date in documentation
* vos3: manifest schema:
   * added anti-rollback counter
   * added wildcards for users for bundle remove
   * updated access group names

## 1.0.0-beta4
* ADKPACK-23 Add the displaying of .TXT and .SYS
* ADKPACK-21 Remove UI item for migrationlicense
* vos3 changes:
    * removed lowlayer_hook and added content to files in test packages
    * renamed all "fallback" to "versioned_data"
    * merged versioned_data and data package types (by user now)
    * sys users must start with 'sys_' to avoid conflicts

## 1.0.0-beta / 1.0.0-beta-3
* ADKPACK-9 Fix output message
* ADKPACK-11 pack-unpack roundtrip
* ADKPACK-12 Manifest: mark secure-applets-ll as transient
* ADKPACK-18 jsonschema 3.2 compatibility
* ADKPACK-19 Update vos3 manifest grammar (sha512 + updates)
* ADKPACK-24 create adk-style full.zip including versioninfo.txt

## 1.0.0-beta.1
* Added setup for installation
* Added local signer user selection
* Added merge of archives and multiple inputs to build
* Prototype support for vos3

## 1.0.0-alpha.1
- First alpha version
