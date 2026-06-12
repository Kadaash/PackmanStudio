import tarfile

from packmanlib.validators.validator import Validator, Issue
from packmanlib.vosconstants import VOS3_COMMON_DIRS, VOS3_COMMON_DIRS_MODES


class PermissionValidator(Validator):
    def __init__(self, report):
        super().__init__(report, Issue.CATEGORY_PERMISSION)
        self.common_dir_nodes = []

    def found_inf_cb(self, inf):
        csd_node = inf.get_csd_node()
        if not csd_node:
            return
        manifest_node = inf.manifest_node
        # verify package is system_ro
        if 'packages' not in manifest_node.dict:
            return
        for p in manifest_node.dict['packages']:
            if p['type'] not in VOS3_COMMON_DIRS:
                continue
            for c in p['contents']:
                if not c['location'].endswith("/"):
                    continue
                location = c['location'][:-1]
                if location not in VOS3_COMMON_DIRS[p['type']]:
                    continue
                node = csd_node.find(f"{p['name']}/{location}")
                if node:
                    self.common_dir_nodes.append((node, p['type']))

    def end_cb(self, start_node):
        for node, pkg_type in self.common_dir_nodes:
            if not node.tarinfo or node.tarinfo.type != tarfile.DIRTYPE:
                self._add_error(node, f"Incorrect entry for common directory")
                continue
            if node.get_mode() != VOS3_COMMON_DIRS_MODES[pkg_type]:
                self._add_error(node, f"Incorrect mode '{oct(node.get_mode())[2:]}' for '{pkg_type}' common directory")
