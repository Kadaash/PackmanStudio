import base64
import hashlib
import tarfile
from pathlib import PurePosixPath


class EntryHasher:
    def __init__(self, manifest_dict, package_name):
        self.user = manifest_dict['user']
        self.package_dict = {}
        for p in manifest_dict['packages']:
            if p['name'] == package_name:
                self.package_dict = p
                break
        if self.package_dict:
            self.group = self.package_dict.get('group', self.user)
            self.package_type = self.package_dict['type']
            self.capabilities = {}
            # ignore capabilities in digest for installer hooks: see ADKPACK-112 & ADKPACK-113
            if self.package_type != 'installer_hook':
                # add capabilities
                for cap_field_name in ['capabilities', 'hook_capabilities']:
                    if cap_field_name in self.package_dict:
                        for entry in self.package_dict[cap_field_name]:
                            self.capabilities[entry['location']] = entry['fcaps']

    @staticmethod
    def __filetype_from_node(node):
        if node.tarinfo.type == tarfile.DIRTYPE:
            return 'Dir'
        elif node.tarinfo.type == tarfile.SYMTYPE:
            return 'Symlink'
        elif node.tarinfo.type == tarfile.REGTYPE:
            return 'File'
        else:
            # unsupported tar entry type: this is catched as an error by structure validation
            # here, we just create an invalid digest
            return "UNSUPPORTED_FILE_TYPE"

    def __do_hash(self, file_type, path, mode, link_name, file_content):
        if file_type == 'Dir':
            assert not file_content and not link_name
        elif file_type == 'Symlink':
            assert not file_content and link_name
        elif file_type == 'File':
            assert not link_name
        m = hashlib.sha512()
        user = self.user
        group = self.group
        # directories in system_ro are forced to be owned by system:system, adjust digest accordingly
        if file_type == 'Dir' and self.package_type == "system_ro":
            user = group = 'system'
        fcaps = ",".join(sorted(self.capabilities.get(path, [])))
        value_prefix = f"{file_type}:{path}:{user}:{group}:{fcaps}:{mode}:"
        if link_name:
            value_prefix += link_name
        m.update(value_prefix.encode())
        if file_content:
            m.update(file_content)
        digest = base64.standard_b64encode(m.digest()).decode()
        return digest

    def get_package_dict(self):
        return self.package_dict

    def get_node_hash(self, node):
        path = PurePosixPath(node.get_path(within_archive=True))
        # skip package directory
        path = str(PurePosixPath(*path.parts[1:]))
        if node.tarinfo.type == tarfile.DIRTYPE:
            path += '/'
        file_type = self.__filetype_from_node(node)
        mode = oct(node.tarinfo.mode)[2:]
        link_name = None
        if node.tarinfo.type == tarfile.SYMTYPE:
            link_name = node.tarinfo.linkname
        file_content = None
        if node.file_content:
            file_content = node.file_content.get_value()
        return self.__do_hash(file_type, path, mode, link_name, file_content)

