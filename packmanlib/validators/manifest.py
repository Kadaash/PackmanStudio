import collections
import json
import re
import tarfile
from pathlib import Path, PurePosixPath
from jsonschema.validators import validator_for
from greenery import parse as greenparse

from packmanlib.targeting import VOS3Target
from packmanlib.utils import version_compare

from .validator import Validator, Issue
from ..treeinfo import TreeInfo
from ..treewalk import Observer, TreeWalker
from ..vosconstants import VOS3_FILE_SIGNATURES_DIR, BS_EXT, CMS1_EXT, CMS2_EXT

# This module checks vos3 manifest files grammar and semantics

RES_DIR = Path(__file__).parent / 'res'
MANIFEST_SCHEMA = RES_DIR / 'manifest_schema.json'

ALLOWED_GROUPS_BY_USER_TYPE = {
    'usr':  r'users|share|usr([1-9]|1[0-6])sys',
    'sys':  r'system|share',
    'root': r'root|share'
}
# the following are "minimum" checks (best guess), the applicable "installation rules" will anyway apply on platform
# Note: when a first version of "installation rules" is available, packman should also check against it
ALLOWED_PACKAGE_TYPES_BY_USER_TYPE = {
    'usr':  [
             "user_ro",
             "font_ro",
             "versioned_data",
             "share_users_versioned_data",
             "share_all_versioned_data",
             "data",
             "user_hook"
            ],
    'sys':  [
            "system_ro",
            "user_ro",
            "font_ro",
            "kernel_ro",
            "cpapp_ro",
            "versioned_data",
            "share_system_versioned_data",
            "share_users_versioned_data",
            "share_all_versioned_data",
            "data",
            "installer_hook",
            "instant_hook",
            "user_hook"
        ],
    'root': [
        "system_ro",
        "font_ro",
        "kernel_ro",
        "versioned_data",
        "share_system_versioned_data",
        "share_users_versioned_data",
        "share_all_versioned_data",
        "data",
        "installer_hook",
        "system_hook",
    ]
}

NOT_ALLOWED_BUNDLE_NAMES = ['install_seal']
NOT_ALLOWED_SYSTEM_RO_PARENTS = ['home/', 'usr/share/fonts/']
NOT_ALLOWED_SYSTEM_RO_PATHS = ['etc/ld.so.conf',
                               'etc/ld.so.cache',
                               'etc/passwd',
                               'etc/group',
                               'etc/security/manifests_seal.json'
                               ]
NOT_ALLOWED_SYSTEM_RO_LIB_MODULES = ['modules.alias',
                                     'modules.alias.bin',
                                     'modules.builtin.alias.bin',
                                     'modules.builtin.bin',
                                     'modules.dep',
                                     'modules.dep.bin',
                                     'modules.devname',
                                     'modules.softdep',
                                     'modules.symbols',
                                     'modules.symbols.bin']
NOT_ALLOWED_USER_RO_PATHS = ['logs', 'flash', 'versioned_data']


class ManifestValidator(Validator):

    class ArchCounter(Observer):
        def __init__(self):
            self.bundle_count = 0
            self.upfile_count = 0

        def found_upfile_cb(self, upfile):
            self.upfile_count += 1

        def found_inf_cb(self, inf):
            self.bundle_count += 1

        def get_bundle_count(self):
            return self.bundle_count

        def get_upfile_count(self):
            return self.upfile_count

    class FileSignatureLister(Observer):
        def __init__(self, inf_node):
            self.sig_bs_paths = set()
            self.sig_cms1_paths = set()
            self.sig_cms2_paths = set()
            self.sig_other_paths = set()
            file_signatures_node = inf_node.children[VOS3_FILE_SIGNATURES_DIR]
            self.file_signature_path = PurePosixPath(file_signatures_node.get_path(within_archive=True))

        def found_node_cb(self, node):
            if node.tarinfo and node.tarinfo.type == tarfile.REGTYPE:
                rel_path = PurePosixPath(node.get_path(within_archive=True))
                rel_path = rel_path.relative_to(self.file_signature_path)
                if rel_path.name.endswith(BS_EXT):
                    self.sig_bs_paths.add(str(rel_path)[:-len(BS_EXT)])
                elif rel_path.name.endswith(CMS1_EXT):
                    self.sig_cms1_paths.add(str(rel_path)[:-len(CMS1_EXT)])
                elif rel_path.name.endswith(CMS2_EXT):
                    self.sig_cms2_paths.add(str(rel_path)[:-len(CMS2_EXT)])
                else:
                    self.sig_other_paths.add(str(rel_path))

        def get_sig_bs_paths(self):
            return self.sig_bs_paths

        def get_sig_cms1_paths(self):
            return self.sig_cms1_paths

        def get_sig_cms2_paths(self):
            return self.sig_cms2_paths

        def get_sig_other_paths(self):
            return self.sig_other_paths

    def __init__(self, report):
        self.bundle_count = None
        self.validator = None
        super().__init__(report, Issue.CATEGORY_MANIFEST)
    
    def __get_schema_validator(self):
        if not self.validator:
            schema = json.loads(MANIFEST_SCHEMA.read_text())
            validator_class = validator_for(schema)
            self.validator = validator_class(schema)
        return self.validator


    def __generic_location(self, location):
        # remove trailing / on location if present
        if location[-1] == '/':
            return location[:-1]
        return location

    def __check_bundle_name(self, manifest_node):
        manifest_dict = manifest_node.dict
        if manifest_dict['name'] in NOT_ALLOWED_BUNDLE_NAMES:
            self._add_error(manifest_node, f"Bunde name '{manifest_dict['name']}' not allowed")

    def __check_user_group(self, manifest_node):
        manifest_dict = manifest_node.dict
        user = manifest_dict['user']
        user_type = manifest_node.get_platform().user_type(user)
        regex = ALLOWED_GROUPS_BY_USER_TYPE[user_type]
        for p in manifest_dict['packages']:
            if 'group' in p:
                if not re.match(regex, p['group']):
                    self._add_error(manifest_node, f"Group '{p['group']}' not allowed for user '{user}'")
                if re.match(r'usr([1-9]|1[0-6])sys', p['group']):
                    if p['group'][:-3] != user:
                        self._add_error(manifest_node, f"Group '{p['group']}' not allowed for user '{user}'")

    def __check_loner_package_type(self, manifest_node):
        manifest_dict = manifest_node.dict
        # count only once
        if self.bundle_count is None:
            root_node = manifest_node.get_root_archive()
            if root_node.is_dlfile():
                arch_counter = self.ArchCounter()
                TreeWalker.walk(root_node, [arch_counter], max_depth=1)
                self.bundle_count = arch_counter.get_bundle_count()
                self.upfile_count = arch_counter.get_upfile_count()
        loner_in_bundle_types = ['installer_hook', 'system_hook', 'user_hook', 'instant_hook', 'cpapp_ro']
        loner_in_dlfile_types = ['instant_hook']
        for p in manifest_dict['packages']:
            if p['type'] in loner_in_bundle_types and len(manifest_dict['packages']) > 1:
                self._add_error(manifest_node, f"Package type '{p['type']}' not allowed with other packages")
            if p['type'] in loner_in_dlfile_types and self.bundle_count + self.upfile_count > 1:
                self._add_error(manifest_node, f"Package type '{p['type']}' not allowed with other bundles or upfiles")

    def __check_user_package_type(self, manifest_node):
        manifest_dict = manifest_node.dict
        user = manifest_dict['user']
        user_type = manifest_node.get_platform().user_type(user)
        allowed_package_types = ALLOWED_PACKAGE_TYPES_BY_USER_TYPE[user_type]
        for p in manifest_dict['packages']:
            if p['type'] not in allowed_package_types or (p['type'] == "instant_hook" and user not in ["sys_factory","sys_repair"]):
                self._add_error(manifest_node, f"Package type '{p['type']}' not allowed for user '{user}'")

    def __check_usrx_not_permitted(self, manifest_node):
        manifest_dict = manifest_node.dict
        user = manifest_dict['user']
        if manifest_node.get_platform().user_type(user) != 'usr':
            return
        for field in ['ar_counter', 'user_membership']:
            if field in manifest_dict:
                self._add_error(manifest_node, f"Field '{field}' is not allowed for user '{user}'")

    def __check_sponsor_change_bundles(self, manifest_node):
        manifest_dict = manifest_node.dict
        if 'sponsor_change' in manifest_dict:
            # no packages allowed
            if len(manifest_dict['packages']):
                self._add_error(manifest_node, f"Sponsor change bundle can not have packages")
            # bundle should be alone in dlfile
            if ( TreeInfo.get_treeinfo(manifest_node.get_root_archive()).nb_bundles() +
                 TreeInfo.get_treeinfo(manifest_node.get_root_archive()).nb_upfiles() ) != 1:
                self._add_error(manifest_node, f"Sponsor change bundle must be alone in dlfile")
            # user must be usr1
            if manifest_dict['user'] != 'usr1':
                self._add_error(manifest_node, f"Sponsor change bundle must be with 'usr1'")
            # no remove bundle allowed
            if 'bundle_remove' in manifest_dict:
                self._add_error(manifest_node, f"Sponsor change bundle can not have bundle remove")
            # at least one serial number must be targeted
            if ('target' not in manifest_dict or
               'include' not in manifest_dict['target'] or
               'serial_numbers' not in manifest_dict['target']['include'] or
               len(manifest_dict['target']['include']['serial_numbers']) == 0):
               self._add_error(manifest_node, f"Sponsor change bundle must target serial numbers")

    def __check_empty_and_mutually_exclusive(self, manifest_node):
        manifest_dict = manifest_node.dict
        already_found = None
        mutually_exclusive = ['bundle_remove', 'sponsor_change', 'owned_bundles', 'hook']
        for field in mutually_exclusive:
            if field in manifest_dict:
                if already_found:
                    self._add_error(manifest_node, f"'{already_found}' and '{field}' are mutually exclusive")
                already_found = field
        mandatory_empty_packages = ['bundle_remove', 'sponsor_change']
        empty_packages_mandatory = False
        for field in mandatory_empty_packages:
            if field in manifest_dict:
                empty_packages_mandatory = True
        allowed_empty_packages = list(mandatory_empty_packages) + ['owned_bundles']
        empty_packages_allowed = False
        for field in allowed_empty_packages:
            if field in manifest_dict:
                empty_packages_allowed = True
        if empty_packages_mandatory and len(manifest_dict['packages']):
            self._add_error(manifest_node, f"Bundle with '{already_found}' can not have packages")        
        if not empty_packages_allowed and not len(manifest_dict['packages']):
            self._add_error(manifest_node, f"Empty bundle: must at least have a package or {str(allowed_empty_packages)}")
        # packages must at least have one entry
        for p in manifest_dict['packages']:
            if not p['contents']:
                self._add_error(manifest_node, f"Empty package found: '{p['name']}'")

    def __check_system_ro_not_allowed(self, manifest_node):
        manifest_dict = manifest_node.dict
        for p in manifest_dict['packages']:
            if p['type'] != 'system_ro':
                continue
            for c in p['contents']:
                for not_allowed_parent in NOT_ALLOWED_SYSTEM_RO_PARENTS:
                    if not c['location'].startswith(not_allowed_parent):
                        continue
                    # only content inside directory is not allowed
                    if c['location'] != not_allowed_parent:
                        self._add_error(manifest_node, f"Package type '{p['type']}' can not install to '{c['location']}'")
                if self.__generic_location(c['location']) in NOT_ALLOWED_SYSTEM_RO_PATHS:
                    self._add_error(manifest_node, f"Package type '{p['type']}' forbidden to install to '{c['location']}'")
                if c['location'].startswith('lib/modules/'):
                    filename = PurePosixPath(c['location']).name
                    if filename in NOT_ALLOWED_SYSTEM_RO_LIB_MODULES:
                        self._add_error(manifest_node, f"Package type '{p['type']}' forbidden to install to '{c['location']}'")

    def __check_user_ro_not_allowed(self, manifest_node):
        manifest_dict = manifest_node.dict
        for p in manifest_dict['packages']:
            if p['type'] != 'user_ro':
                continue
            for c in p['contents']:
                for not_allowed in NOT_ALLOWED_USER_RO_PATHS:
                    if (c['location'].startswith(not_allowed+'/') or
                           self.__generic_location(c['location']) == not_allowed):
                        self._add_error(manifest_node, f"Package type '{p['type']}' forbidden to install to '{c['location']}'")

    def __check_font_ro_not_allowed(self, manifest_node):
        manifest_dict = manifest_node.dict
        for p in manifest_dict['packages']:
            if p['type'] != 'font_ro':
                continue
            for c in p['contents']:
                for not_allowed in ['fonts.dir', 'fonts.scale']:
                    if c['location'] != not_allowed:
                        continue
                    self._add_error(manifest_node, f"Entry '{not_allowed}' not allowed in font_ro package")
                # sub dirs are not allowed
                if c['location'].endswith('/'):
                    self._add_error(manifest_node, f"Sub-directory '{c['location']}' not allowed in font_ro package")

    def __check_kernel_ro_file_signatures(self, inf_node, manifest_node):
        file_signature_present = VOS3_FILE_SIGNATURES_DIR in inf_node.children
        file_signatures_no_ext = set()
        if file_signature_present:
            fs_lister = self.FileSignatureLister(inf_node)
            TreeWalker.walk(inf_node.children[VOS3_FILE_SIGNATURES_DIR], [fs_lister], children_start=True)
            # check wrong extensions
            if fs_lister.get_sig_other_paths():
                self._add_error(inf_node, f"Wrong extension for boot signature for '{fs_lister.get_sig_other_paths()}'")
            # check cms1 and cms2 are equal
            diff = fs_lister.get_sig_cms1_paths() ^ fs_lister.get_sig_cms2_paths()
            if diff:
                self._add_error(inf_node, f"Signatures '.1.cms' and '.2.cms' not matching for {diff}")
            # check it is either (cms1 and cms2) OR (bs)
            if fs_lister.get_sig_bs_paths():
                if fs_lister.get_sig_cms1_paths() or fs_lister.get_sig_cms2_paths():
                    self._add_error(inf_node, f"Mixed signatures '.bs' and '.1.cms', '.2.cms' in '{VOS3_FILE_SIGNATURES_DIR}")

            file_signatures_no_ext = fs_lister.get_sig_bs_paths()
            if not file_signatures_no_ext:
                # we only need one list as the other (cms2) must be equal
                file_signatures_no_ext = fs_lister.get_sig_cms1_paths()

        # find kernel ro packages entries
        kernel_ro_present = False
        kernel_ro_files = set()
        manifest_dict = manifest_node.dict
        for p in manifest_dict['packages']:
            if p['type'] == 'kernel_ro':
                kernel_ro_present = True
                for c in p['contents']:
                    if not c['location'].endswith('/'):
                        kernel_ro_files.add(f"{p['name']}/{c['location']}")
        if kernel_ro_present and not file_signature_present:
            self._add_error(inf_node, f"'kernel_ro' package mandates '{VOS3_FILE_SIGNATURES_DIR}' to be present")
        elif not kernel_ro_present and file_signature_present:
            self._add_error(inf_node, f"'{VOS3_FILE_SIGNATURES_DIR}' mandates a 'kernel_ro' package to be present")
        elif kernel_ro_present:
            diff = kernel_ro_files ^ file_signatures_no_ext
            if diff:
                self._add_error(inf_node,
                                f"'{VOS3_FILE_SIGNATURES_DIR}' and manifest are not matching for {diff}")

    def __check_capabilities(self, manifest_node):
        manifest_dict = manifest_node.dict
        for p in manifest_dict['packages']:
            caps_to_check = None
            # check that capabilities match the package type
            if 'capabilities' in p:
                caps_to_check = p['capabilities']
                if 'hook' in p['type']:
                    self._add_error(manifest_node, f"'capabilities' not allowed for package type '{p['type']}', use 'hook_capabilities' instead")
            if 'hook_capabilities' in p:
                caps_to_check = p['hook_capabilities']
                if 'hook' not in p['type']:
                    self._add_error(manifest_node, f"'hook_capabilities' not allowed for package type '{p['type']}', use 'capabilities' instead")
            # skip if no capabilities to check
            if not caps_to_check:
                continue
            # get all locations of contents
            content_locations = {c['location'] for c in p['contents']}
            for caps in caps_to_check:
                if caps['location'] not in content_locations:
                    self._add_error(manifest_node, f"Capability location '{caps['location']}' is not in package")

    def __check_hooks(self, manifest_node):
        is_installer_hook = False
        manifest_dict = manifest_node.dict
        if 'hook' in manifest_dict:
            # there is always only one package for hooks (see __check_loner_package_type())
            p = manifest_dict['packages'][0]
            # if 'hook' field present, package must be a hook
            if not p['type'].endswith('hook'):
                self._add_error(manifest_node, f"'hook' field used but package type '{p['type']}' is not a hook")
            is_installer_hook = p['type'] == 'installer_hook'
            # check location matches existing location in package
            executable_location = manifest_dict['hook']['executable']
            found = False
            for c in p['contents']:
                if c['location'] == executable_location:
                    found = True
            if not found:
                self._add_error(manifest_node, f"hook executable '{executable_location}' not found in package")
            # check fields only allowed for system_hook and user_hooks
            if not p['type'] in ['system_hook', 'user_hook']:
                for field in ['keep_manifest', 'timeout']:
                    if field in manifest_dict['hook']:
                        self._add_error(manifest_node, f"'{field}' not allowed for {p['type']}")
        installer_hook_name = manifest_dict['name'].startswith('installer_hook')
        if is_installer_hook and not installer_hook_name:
            self._add_error(manifest_node, f"Installer hook bundle name must start with 'installer_hook'")
        if installer_hook_name and not is_installer_hook:
            self._add_error(manifest_node, f"Bundle name starting with 'installer_hook' is reserved for installer hooks")


    def __check_targeting(self, manifest_node):
        manifest_dict = manifest_node.dict
        if 'target' not in manifest_dict:
            return
        target_dict = manifest_dict['target']
        # there must be at least an include or an exclude
        if 'include' not in target_dict and 'exclude' not in target_dict:
            self._add_error(manifest_node, f"Missing both 'include' and 'exclude' in target")
            return
        # check regex are supported
        for i_or_e in ['include', 'exclude']:
            if i_or_e not in target_dict:
                continue
            # there must be at least one criteria
            if not target_dict[i_or_e]:
                self._add_error(manifest_node, f"Missing a criteria in target" )
            for cat, regexs in target_dict[i_or_e].items():
                for r in regexs:
                    if r.startswith("^") or r.endswith("$"):
                        self._add_error(manifest_node, f"Unsupported regular expression '{r}': start '^' and end '$' are implied" )
                    try:
                        greenparse(r)
                    except Exception as e:
                        self._add_error(manifest_node, f"Unsupported regular expression '{r}': {e}")
        if self._has_errors():
            return
        target = VOS3Target(manifest_dict['target'])

        # check if patterns are redundant
        for i_or_e, inc_exc in enumerate([target.include(), target.exclude()]):
            if i_or_e:
                str_i_or_e = 'include'
            else:
                str_i_or_e = 'exclude'
            for cat in VOS3Target.categories():
                regexs = [ x for x in inc_exc[cat].regexs() ]
                n = len(regexs)
                for i in range(n):
                    for j in range(i+1,n):
                        if (regexs[j] - regexs[i]).empty() or (regexs[i] - regexs[j]).empty():
                            self._add_error(manifest_node, f"Redundant regex found for '{str_i_or_e}' '{cat}': '{str(regexs[i])}' vs '{str(regexs[j])}'")

        # check if any of the include is subset of one of the exclude
        for cat, exc in target.exclude().items():
            inc = target.include()[cat]
            for e in exc.regexs():
                for i in inc.regexs():
                    if not i.empty() and ( i - e ).empty():
                        self._add_error(manifest_node, f"Exclude '{cat}' pattern '{str(e)}' invalidates include pattern '{str(i)}'")
        
        # check if global result is valid: not nothing, not all
        empty = True
        for res in target.result().values():
            if res.is_all():
                self._add_error(manifest_node, f"Targeting result for '{res.category}' is to include all devices")
            if not res.is_empty():
                empty = False
        if empty:
            self._add_error(manifest_node, f"Targeting result is to skip all devices")

    def __check_requires(self, manifest_node):
        manifest_dict = manifest_node.dict
        if 'requires' not in manifest_dict:
            return
        requires_list = manifest_dict['requires']
        ranges_by_bundle = {}
        # if version ranges are included, there must be at least a start or an end
        for req in requires_list:
            if 'bundle' in req:
                if req['bundle']['name'] not in ranges_by_bundle:
                    ranges_by_bundle[req['bundle']['name']] = []
                if 'version_ranges' in req['bundle']:
                    ranges = req['bundle']['version_ranges']
                    for range in ranges:
                        start = range.get('version_start')
                        end = range.get('version_end')
                        if not start and not end:
                            self._add_error(manifest_node, f"version ranges must specify at least 'version_start' or 'version_end'")
                        else:
                            ranges_by_bundle[req['bundle']['name']].append((start, end))
                        # if both are present, check start <= end
                        if start and end and version_compare(start, end) > 0:
                            self._add_error(manifest_node, f"wrong version range: start={start} end={end}")
                else:
                    ranges_by_bundle[req['bundle']['name']].append((None, None))
        
        # check for duplicate bundle dependencies
        for name, ranges in ranges_by_bundle.items():
            duplicates = [item for item, count in collections.Counter(ranges).items() if count > 1]
            if duplicates:
                for dup in duplicates:
                    self._add_error(manifest_node, f"duplicate dependencies on bundle '{name}': start={dup[0]} end={dup[1]}")

    def __check_sys_signers(self, manifest_node):
        manifest_dict = manifest_node.dict
        user = manifest_dict['user']
        if manifest_node.get_platform().user_type(user) == 'usr':
            return
        if 'signers' not in manifest_dict or not manifest_dict['signers']:
            self._add_error(manifest_node, f"Missing signers list")
            return
        if len(manifest_dict['signers']) == 1:
            self._add_warning(manifest_node, f"Bundle for user '{user}' should have more than 1 signers")

    def found_inf_cb(self, inf):
        try:
            inf.manifest_node.set_dict_from_jsoncontent()
        except Exception as e:
            self._add_error(inf.manifest_node, f"JSON Schema: '{e.message}'")
            return

        validator = self.__get_schema_validator()
        errors = validator.iter_errors(inf.manifest_node.dict)  # get all validation errors
        for e in errors:
            path = getattr(e, 'json_path', '')
            self._add_error(inf.manifest_node, f"JSON Schema: {path[2:]}: {e.message}")

        if self._has_errors():
            return

        self.__check_bundle_name(inf.manifest_node)
        self.__check_user_group(inf.manifest_node)
        self.__check_user_package_type(inf.manifest_node)
        self.__check_usrx_not_permitted(inf.manifest_node)
        self.__check_sponsor_change_bundles(inf.manifest_node)
        self.__check_empty_and_mutually_exclusive(inf.manifest_node)
        self.__check_system_ro_not_allowed(inf.manifest_node)
        self.__check_user_ro_not_allowed(inf.manifest_node)
        self.__check_font_ro_not_allowed(inf.manifest_node)
        self.__check_kernel_ro_file_signatures(inf, inf.manifest_node)
        self.__check_sys_signers(inf.manifest_node)
        self.__check_loner_package_type(inf.manifest_node)
        self.__check_capabilities(inf.manifest_node)
        self.__check_targeting(inf.manifest_node)
        self.__check_requires(inf.manifest_node)
        self.__check_hooks(inf.manifest_node)

    def end_cb(self, inf):
        # clear validator when validation ends (breaks pickle)
        self.validator = None
