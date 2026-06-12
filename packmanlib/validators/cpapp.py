import json
from pathlib import PurePosixPath
from packmanlib.executable import is_executable
from packmanlib.treewalk import Observer, TreeWalker
from packmanlib.utils import first

from .validator import Validator, Issue

class CPAppValidator(Validator):
    class _CheckCPAppExecutable(Observer):
        def __init__(self, validator):
            self.validator = validator

        def found_node_cb(self, node):
            if node.tarinfo and node.tarinfo.isfile():
                # executable files are not allowed
                if is_executable(node.file_content.get_value()):
                    self.validator._add_error(node, f"executable file in 'cpapp_ro' package are not allowed")
                # executables permissions are not allowed
                mode = node.get_mode()
                if mode & 0o111:
                    self.validator._add_error(node, f"executable permission '{oct(mode)[2:]}' in 'cpapp_ro' package are not allowed")


    def __init__(self, report):
        super().__init__(report, Issue.CATEGORY_CPAPP)

    def found_inf_cb(self, inf):
        csd_node = inf.get_csd_node()
        manifest_node = inf.manifest_node
        manifest_node.set_dict_from_jsoncontent()
        cpapp_id = manifest_node.dict['name']
        cpapp_version = manifest_node.dict['version']
        # verify package is cpapp_ro
        for p in manifest_node.dict['packages']:
            if p['type'] != 'cpapp_ro':
                # other packages must not use sys_cp user
                if manifest_node.dict['user'] == 'sys_cp':
                    self._add_error(inf.manifest_node, f"User 'sys_cp' not allowed for '{p['type']}' package")
                continue
            # only one package is allowed in bundle for a cpapp (checked in manifest validator)
            # cpapp bundle must have sys_cp user
            if manifest_node.dict['user'] != 'sys_cp':
                self._add_error(inf.manifest_node, f"User '{manifest_node.dict['user']}' not allowed for 'cpapp_ro' package")
            # check package group is share
            if 'group' not  in p or p['group'] != 'share':
                self._add_error(manifest_node, f"'cpapp_ro' package must be 'share' group")
            # cpapp bundle must depend on at least one sponsor
            sponsors_present = False
            if 'requires' in manifest_node.dict:
                for req in manifest_node.dict['requires']:
                    if 'sponsors' in req and req['sponsors']:
                        sponsors_present = True
            if not sponsors_present:
                self._add_error(inf.manifest_node, f"bundle with 'cpapp_ro' package must depend on sponsors")
            pkg_node = csd_node.find(p['name'])
            # cpapp_ro package must have 'cpapps' directory only
            if len(pkg_node.children) != 1 or first(pkg_node.children.values()).name  != 'cpapps':
                self._add_error(csd_node, f"'cpapp_ro' package must have 'cpapps' directory only")
                continue
            cpapps_node = first(pkg_node.children.values())
            # cpapps must have 'cp' directory only
            if len(cpapps_node.children) != 1 or first(cpapps_node.children.values()).name  != 'cp':
                self._add_error(csd_node, f"'cpapps' dir must have 'cp' directory only")
                continue
            cp_node = first(cpapps_node.children.values())
            # cp dir must have directory and manifest only
            if len(cp_node.children) != 2:
                self._add_error(csd_node, f"'cp' dir must have manifest and cpapp directory only")
                continue
            if cpapp_id not in cp_node.children:
                self._add_error(csd_node, f"'cp' dir missing '{cpapp_id}' directory")
                continue
            if f"{cpapp_id}.mft" not in cp_node.children:
                self._add_error(csd_node, f"'cp' dir missing manifest '{cpapp_id}.mft'")
                continue
            # check cpapp manifest
            cpmft_node = cp_node.children[f"{cpapp_id}.mft"]
            try:
                mft_content = json.loads(cpmft_node.file_content.get_value())
            except json.JSONDecodeError as error:
                self._add_error(cpmft_node, f"unparsable cpapp manifest")
                continue
            if 'application' not in mft_content:
                self._add_error(cpmft_node, f"could not find 'application'")
            elif 'id' not in mft_content['application']:
                self._add_error(cpmft_node, f"could not find 'application/id'")
            elif 'version' not in mft_content['application']:
                self._add_error(cpmft_node, f"could not find 'application/version'")
            elif mft_content['application']['id'] != cpapp_id:
                self._add_error(cpmft_node, f"'application/id' does not match bundle name")
            elif mft_content['application']['version'] != cpapp_version:
                self._add_error(cpmft_node, f"'application/version' does not match bundle version")

            TreeWalker.walk(csd_node, [CPAppValidator._CheckCPAppExecutable(self)], children_start=True)
