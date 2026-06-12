import io
import json
import tarfile
from pathlib import PurePosixPath
from collections import OrderedDict

from . import about
from .executable import is_executable
from .node import DlfileMeta
from .nodehasher import NodeHasherCreator
from .nodesigner import NodeSignerCreator
from .entryhasher import EntryHasher
from .treeinternal import TreeInternal
from .treewalk import TreeWalker, Observer
from .validators.validator import Issue, CollapsedIssues
from .vhqmanifest import VHQManifest
from .vosconstants import CONTROL_DIR, POSSIBLE_CRT_DIRS, CRT_DIR, FILELIST_FILE, BLACKLISTS_SOURCE_RE, \
    VHQ_MANIFEST_PATH, VOS3_COMMON_DIRS, USR_USERS, VOS3_COMMON_DIRS_MODES, VOS3_DIFFERENTIAL_FILE, VOS3_VHQ_MANIFEST_FILE, VOS3_DEFAULT_UMASK
from .vosconstants import OPTIM_DIR, OPTIM_BLACKLISTS_DIR, TGZ_EXT, TAR_EXT
from .listing import Listing


class CompressionFixer(Observer):
    @staticmethod
    def __make_compressed(archive):
        archive.is_gzip = True
        archive.rename(PurePosixPath(archive.name).with_suffix(TGZ_EXT).name)

    @staticmethod
    def __make_uncompressed(archive):
        archive.is_gzip = False
        archive.rename(PurePosixPath(archive.name).with_suffix(TAR_EXT).name)

    def found_dlfile_cb(self, dlfile):
        if dlfile.get_platform().dlfile_compressed:
            self.__make_compressed(dlfile)
        else:
            self.__make_uncompressed(dlfile)

    def found_upfile_cb(self, upfile):
        self.__make_uncompressed(upfile)

    def found_bundle_cb(self, bundle):
        self.__make_compressed(bundle)

    def found_package_cb(self, package):
        if package.get_platform().package_compressed:
            self.__make_compressed(package)
        else:
            self.__make_uncompressed(package)

    def found_csd_cb(self, csd):
        self.__make_compressed(csd)

    def found_inf_cb(self, inf):
        self.__make_compressed(inf)


class FilelistFixer(Observer):
    @staticmethod
    def __fix_filelist(archive):
        # create filelist entry
        control_node = archive.find(CONTROL_DIR)
        if control_node and control_node.tarinfo.isdir():
            # create dummy entry first to get it in listing
            filelist_node = control_node.create_file(FILELIST_FILE)
            content = Listing.create_node_path_text(archive, max_depth=1, children_start=True)
            # then set content
            filelist_node.set_content(content.encode())

    def found_bundle_cb(self, bundle):
        self.__fix_filelist(bundle)

    def found_package_cb(self, package):
        self.__fix_filelist(package)


class NamingFixer(Observer):
    @staticmethod
    def __fix_signature_extension(node):
        if node.parent and (node.parent.is_bundle() or node.parent.is_dlfile()):
            node_name = PurePosixPath(node.name)
            ext = node.get_platform().sig_ext
            if node_name.suffix.lower() == ext and node_name.suffix != ext:
                node.rename(node_name.with_suffix(ext))

    @staticmethod
    def __fix_crt_dir(node):
        if node.parent and (node.parent.is_bundle() or node.parent.is_dlfile()):
            if node.name in POSSIBLE_CRT_DIRS and node.tarinfo.isdir():
                node.rename(CRT_DIR)

    @staticmethod
    def __fix_dot_dir(node):
        if node.tarinfo and node.tarinfo.isdir() and node.name == '.':
            for child in list(node.children.values()):
                child.move(node.parent)
            node.unlink()

    def found_node_cb(self, node):
        self.__fix_signature_extension(node)
        self.__fix_crt_dir(node)
        self.__fix_dot_dir(node)


class DepthFirstFixer(Observer):
    def found_node_cb(self, node):
        # depth first is resolved in tree implicitly when building tree
        # what remains to be done is fixing the marks
        node.implied_mark = False
        node.overwritten_mark = False


class VOS3OwnerModeForcer(Observer):
    class _ApplyOwnerMode(Observer):
        def __init__(self, user, group, umask, collapsed_issues, pkg_type=''):
            self.user = user
            self.group = group
            self.umask = umask
            self.collapsed_issues = collapsed_issues
            self.pkg_type = pkg_type
        
        def _add_warning(self, node, text):
            if self.collapsed_issues.skip(node):
                return
            report = node.get_root_archive().report
            report.add_issue(Issue(Issue.SEVERITY_WARNING, Issue.CATEGORY_PERMISSION, node, True, text))

        def found_node_cb(self, node):
            if not node.tarinfo:
                return
            user = self.user
            group = self.group
            if node.tarinfo.issym():
                # linux supports only mode 777 on symlinks
                mode = 0o777
            else:
                mode = node.get_mode() & ~self.umask
            # specifics on system_ro
            if self.pkg_type == 'system_ro' and node.tarinfo.isdir():
                user = group = 'system'
            fullpath = PurePosixPath(node.get_path(within_archive=True))
            # skip package directory
            path = str(PurePosixPath(*fullpath.parts[1:]))
            # check if package type and location applicable for common directories
            if self.pkg_type in VOS3_COMMON_DIRS and path in VOS3_COMMON_DIRS[self.pkg_type]:
                if node.get_mode() != VOS3_COMMON_DIRS_MODES[self.pkg_type]:
                    self._add_warning(node, f"Incorrect mode '{oct(node.get_mode())[2:]}' for '{self.pkg_type}' common directory")
                    mode = VOS3_COMMON_DIRS_MODES[self.pkg_type]
            node.set_user_name(user)
            node.set_group_name(group)
            node.set_mode(mode)


    def __init__(self, platform):
        self.collapsed_issues = CollapsedIssues(platform.collapse_fixed_issues)

    def end_cb(self, node):
        text = self.collapsed_issues.get_text()
        if text:
            report = node.get_root_archive().report
            report.add_issue(Issue(Issue.SEVERITY_WARNING, Issue.CATEGORY_PERMISSION, node, True, text))

    def found_dlfile_cb(self, dlfile):
        TreeWalker.walk(dlfile, [self._ApplyOwnerMode('packman', 'packman', 0, self.collapsed_issues)],
                        max_arc_depth=1, children_start=True, writable_only=True)

    def found_meta_cb(self, meta):
        TreeWalker.walk(meta, [self._ApplyOwnerMode('packman', 'packman', 0, self.collapsed_issues)],
                        children_start=True, writable_only=True)

    def found_inf_cb(self, inf):
        TreeWalker.walk(inf, [self._ApplyOwnerMode('packman', 'packman', 0, self.collapsed_issues)],
                        children_start=True, writable_only=True)
        csd_node = inf.get_csd_node()
        TreeWalker.walk(csd_node, [self._ApplyOwnerMode('packman', 'packman', 0, self.collapsed_issues)],
                        max_arc_depth=1, children_start=True, writable_only=True)
        manifest_node = inf.manifest_node
        # apply on package content
        platform = inf.get_platform()
        user = manifest_node.dict['user']
        for p in manifest_node.dict['packages']:
            group = user
            umask = VOS3_DEFAULT_UMASK
            if p['type'] == 'system_ro':
                # system_ro umask default is 000
                umask = 0
            if 'umask' in p:
                umask = int(p['umask'], 8)
            if  platform.vfi_noumask:
                umask = 0
            if 'group' in p:
                group = p['group']
            pkg_node = csd_node.find(p['name'])
            TreeWalker.walk(pkg_node, [self._ApplyOwnerMode(user, group, umask, self.collapsed_issues, pkg_type=p['type'])],
                            children_start=True, writable_only=True)
class NonExecFilePermForcer(Observer):
    def __init__(self, platform):
        self.collapsed_issues = CollapsedIssues(platform.collapse_fixed_issues)

    def _add_warning(self, node, text):
        if self.collapsed_issues.skip(node):
            return
        report = node.get_root_archive().report
        report.add_issue(Issue(Issue.SEVERITY_WARNING, Issue.CATEGORY_PERMISSION, node, True, text))

    def end_cb(self, node):
        text = self.collapsed_issues.get_text()
        if text:
            report = node.get_root_archive().report
            report.add_issue(Issue(Issue.SEVERITY_WARNING, Issue.CATEGORY_PERMISSION, node, True, text))

    def found_node_cb(self, node):
        if not node.tarinfo or not node.file_content:
            return
        if node.tarinfo.type != tarfile.REGTYPE:
            return
        csd_node = node.get_parent_archive()
        # must be in csd
        if not csd_node.is_csd():
            return
        # test if executable permission set
        mode = node.get_mode()
        if mode & 0o111:
            if not is_executable(node.file_content.get_value()):
                self._add_warning(node, f"Incorrect mode '{oct(mode)[2:]}' for non-executable")
                # remove all executable permission bits
                mode -= mode & 0o111
                node.set_mode(mode)


class WindowsExecFilePermForcer(Observer):
    def found_node_cb(self, node):
        if not node.tarinfo or not node.file_content:
            return
        if node.tarinfo.type != tarfile.REGTYPE:
            return
        csd_node = node.get_parent_archive()
        # must be in csd
        if not csd_node.is_csd():
            return
        # must be detected as executable
        if not is_executable(node.file_content.get_value()):
            return
        manifest_node = csd_node.get_inf_node().manifest_node
        # ensure package is usrx
        if manifest_node.dict['user'] not in USR_USERS:
            return
        # add executable bits if read bit is present
        mode = node.get_mode()
        mode |= (mode & 0o444) >> 2
        node.set_mode(mode)


class OrderFixer(Observer):
    def found_node_cb(self, node):
        result_children = OrderedDict()
        sorted_name_list = sorted(node.children.keys())
        platform = node.get_platform()
        if not platform.is_vos3():
            # bring 0.optim dir first
            if OPTIM_DIR in sorted_name_list and node.children[OPTIM_DIR].tarinfo.isdir():
                result_children[OPTIM_DIR] = node.children[OPTIM_DIR]
                sorted_name_list.remove(OPTIM_DIR)
            # bring CONTROL dir first
            if CONTROL_DIR in sorted_name_list and node.children[CONTROL_DIR].tarinfo.isdir():
                result_children[CONTROL_DIR] = node.children[CONTROL_DIR]
                sorted_name_list.remove(CONTROL_DIR)
            # bring CRT dir forward
            for crt_dir in POSSIBLE_CRT_DIRS:
                if crt_dir in sorted_name_list and node.children[crt_dir].tarinfo.isdir():
                    result_children[crt_dir] = node.children[crt_dir]
                    sorted_name_list.remove(crt_dir)
        # add remaining nodes
        for child_name in sorted_name_list:
            result_children[child_name] = node.children[child_name]
        node.children = result_children


class ControlFixer(Observer):
    def _replace(self, archive, oldkey, newkey):
        if not archive.control or oldkey not in archive.control:
            return
        new_content = ''
        with io.StringIO(archive.control_node.file_content.get_value().decode()) as file:
            for line in file:
                parts = line.split(':')
                parts = [x.strip() for x in parts]
                if len(parts) == 2:
                    k, v = tuple(parts)
                    k = k.lower().capitalize()
                    if k == oldkey:
                        line = f"{newkey}: {v}\n"
                new_content += line
            archive.control_node.set_content(new_content.encode())

    def found_bundle_cb(self, bundle):
        self._replace(bundle, "Package", "Name")

    def found_package_cb(self, package):
        self._replace(package, "Name", "Package")


class ChangesetOperationsSetter(Observer):
    def __init__(self, changeset_operations):
        self.changeset_operations = changeset_operations

    def found_node_cb(self, node):
        path = PurePosixPath(node.get_path(within_archive=True))
        path = str(PurePosixPath(*path.parts[1:]))
        if node.tarinfo.type == tarfile.DIRTYPE:
            path += '/'
        instruction = OrderedDict()
        self.changeset_operations.append(instruction)
        instruction['operation'] = "add"
        instruction['change'] = path


class ManifestPackageContentsSetter(Observer):
    def __init__(self, manifest_dict, package_name):
        self.hasher = EntryHasher(manifest_dict, package_name)

    def found_node_cb(self, node):
        path = PurePosixPath(node.get_path(within_archive=True))
        path = str(PurePosixPath(*path.parts[1:]))
        if node.tarinfo.type == tarfile.DIRTYPE:
            path += '/'
        contents = OrderedDict()
        self.hasher.get_package_dict()["contents"].append(contents)
        contents['location'] = path
        contents['digest'] = self.hasher.get_node_hash(node)


class TreeAction:
    @staticmethod
    def fix_naming(archive, max_depth=-1):
        """
        Fix naming of writable archives for CRT dir, ps7 files, archive extension (tar/tgz), remove '.' dir
        :param archive: start traversal from this archive node
        :param max_depth: maximum recursion depth. 0 disables recursion, negative is infinite.
        """
        if not archive.get_platform().naming:
            return
        TreeWalker.walk(archive, [NamingFixer()], max_arc_depth=max_depth, writable_only=True, post_order=True)

    @staticmethod
    def fix_order(archive, max_depth=-1):
        """
        Sort children of writable archives in alphanumeric order and make CONTROL dir first, CRT dir second
        :param archive: start traversal from this archive node
        :param max_depth: maximum recursion depth. 0 disables recursion, negative is infinite.
        """
        if not archive.get_platform().order_optim:
            return
        TreeWalker.walk(archive, [OrderFixer()], max_arc_depth=max_depth, writable_only=True)

    @staticmethod
    def fix_filelist(archive, max_depth=-1):
        """
        Fix CONTROL/filelist content for writable archives
        :param archive: start traversal from this archive node
        :param max_depth: maximum recursion depth. 0 disables recursion, negative is infinite.
        """
        if not archive.get_platform().filelist_optim:
            return
        TreeWalker.walk(archive, [FilelistFixer()], max_arc_depth=max_depth, writable_only=True)

    @staticmethod
    def fix_compression(archive, max_depth=-1):
        """
        Fix compression for writable archives
        :param archive: start traversal from this archive node
        :param max_depth: maximum recursion depth. 0 disables recursion, negative is infinite.
        """
        TreeWalker.walk(archive, [CompressionFixer()], max_arc_depth=max_depth, writable_only=True)

    @staticmethod
    def fix_blacklist_optim(dlfile):
        """
        Fix blacklist content optimization for dlfile
        :param dlfile: start traversal from this archive node
        """
        if not dlfile.get_platform().blacklist_optim:
            return
        if dlfile.is_dlfile() and dlfile.writable:
            blacklists = dlfile.find_re(BLACKLISTS_SOURCE_RE)
            if blacklists:
                optim_dir = dlfile.create_dir(OPTIM_DIR)
                blacklist_dir = optim_dir.create_dir(OPTIM_BLACKLISTS_DIR)
                for blacklist in blacklists:
                    blacklist_dir.add_child(blacklist.copy())

    @staticmethod
    def fix_depthfirst(archive, max_depth=-1):
        """
        Fix depth first for writable archives
        :param archive: start traversal from this archive node
        :param max_depth: maximum recursion depth. 0 disables recursion, negative is infinite.
        """
        TreeWalker.walk(archive, [DepthFirstFixer()], max_arc_depth=max_depth, writable_only=True)

    @staticmethod
    def fix_dl_meta(dlfile):
        """
        Fix vhq manifest and add differential
        :param dlfile: dlfile node
        """
        if not dlfile.is_dlfile():
            return
        content = VHQManifest.create(dlfile)
        platform = dlfile.get_platform()
        if platform.is_vos3():
            meta_node = DlfileMeta.create(platform)
            meta_node.create_file(VOS3_VHQ_MANIFEST_FILE, content.encode())
            if hasattr(dlfile, 'differential'):
                json_content = json.dumps(dlfile.differential, indent=4, sort_keys=True)
                meta_node.create_file(VOS3_DIFFERENTIAL_FILE, json_content.encode())
            dlfile.add_child(meta_node)
        else:
            dlfile.create_file(VHQ_MANIFEST_PATH, content.encode())

    @staticmethod
    def fix_control_file(archive, max_depth=-1):
        """
        Fix control file
        Bundles use 'Name', packages use 'Package'
        """
        TreeWalker.walk(archive, [ControlFixer()], max_arc_depth=max_depth, writable_only=True)

    @staticmethod
    def force_owner_permissions(dlfile):
        """
        Force owner (user:group) and permissions (vos3 only)
        :param dlfile: dlfile node
        """
        platform = dlfile.get_platform()
        if not platform.is_vos3():
            return
        TreeWalker.walk(dlfile, [VOS3OwnerModeForcer(platform)], writable_only=True)

    @staticmethod
    def force_nonexec_permissions(dlfile):
        """
        Force non executable files to drop exec permissions (vos3 only)
        :param dlfile: dlfile node
        """
        platform = dlfile.get_platform()
        if not platform.is_vos3():
            return
        TreeWalker.walk(dlfile, [NonExecFilePermForcer(platform)], writable_only=True)

    @staticmethod
    def force_windows_exec_permissions(dlfile):
        """
        Force exec permissions to executable files (vos3 only)
        :param dlfile: dlfile node
        """
        platform = dlfile.get_platform()
        if not platform.is_vos3() or not platform.windows_force_permissions:
            return
        TreeWalker.walk(dlfile, [WindowsExecFilePermForcer()], writable_only=True)

    @staticmethod
    def fix_changeset(dlfile):
        """
        Fix changeset files according to csd content
        (vos3 only)
        :param dlfile: dlfile node
        """
        platform = dlfile.get_platform()
        if not platform.is_vos3():
            return
        for csd_node in dlfile.children.values():
            if not csd_node.is_csd():
                continue
            inf_node = csd_node.get_inf_node()
            changeset_node = inf_node.changeset_node
            # avoid changing anything if not writable or differential
            if not changeset_node.writable or changeset_node.is_differential():
                continue

            # force packager name and version
            changeset_node.dict['packager'] = {'name': "packman", 'version': f"{about.__version__}"}
            changeset_packages = changeset_node.dict['packages'] = []

            for package in csd_node.children.values():
                changeset_packages.append({'name': package.name, 'operations': []})
                cs_pkg_operations = changeset_packages[-1]['operations']
                TreeWalker.walk(package, [ChangesetOperationsSetter(cs_pkg_operations)
                                         ], children_start=True)
            changeset_node.set_jsoncontent_from_dict()


    @staticmethod
    def fix_manifest(dlfile):
        """
        Fix manifest files according to csd content
        (vos3 only)
        :param dlfile: dlfile node
        """
        platform = dlfile.get_platform()
        if not platform.is_vos3():
            return
        for csd_node in dlfile.children.values():
            if not csd_node.is_csd():
                continue
            inf_node = csd_node.get_inf_node()
            manifest_node = inf_node.manifest_node
            # avoid changing anything if not writable
            if not manifest_node.writable:
                continue
            # force packager name and version
            manifest_node.dict['packager'] = {'name': "packman", 'version': f"{about.__version__}"}
            manifest_packages_map = {p['name']: p for p in manifest_node.dict['packages']}
            manifest_packages = manifest_node.dict['packages'] = []

            for package in csd_node.children.values():
                manifest_packages.append(manifest_packages_map[package.name])
                manifest_packages[-1]['contents'] = []
                TreeWalker.walk(package, [ManifestPackageContentsSetter(manifest_node.dict, package.name)],
                                        children_start=True, writable_only=True)
            manifest_node.set_jsoncontent_from_dict()


    @staticmethod
    def fix_all(node, max_depth=-1):
        """
        Performs all fixes on tree in order
        Note that if signing is required, prepare_sign must be called before doing these fixes
        :param node: start traversal from this archive node
        :param max_depth: maximum recursion depth. 0 disables recursion, negative is infinite
        """
        TreeInternal.link_signature(node, max_depth=max_depth)
        TreeAction.fix_depthfirst(node, max_depth=max_depth)
        TreeAction.fix_compression(node, max_depth=max_depth)
        TreeAction.fix_naming(node, max_depth=max_depth)
        TreeAction.fix_filelist(node, max_depth=max_depth)
        TreeAction.fix_blacklist_optim(node)
        TreeAction.fix_order(node, max_depth=max_depth)
        TreeAction.fix_dl_meta(node)
        TreeAction.fix_control_file(node, max_depth=max_depth)
        TreeAction.force_windows_exec_permissions(node)
        TreeAction.force_nonexec_permissions(node)
        TreeAction.force_owner_permissions(node)
        TreeAction.fix_manifest(node)
        TreeAction.fix_changeset(node)

    @staticmethod
    def create_node_signer(archive, signer, max_depth=-1, force_resign=False):
        """
        Create a node signer for the archive by traversing the tree to create empty signature nodes in
        writable archives and gathering the list of nodes to be signed.
        This allows to perform fixes (filelist, child order,...) while keeping modifications prior to signing
        :param archive: start traversal from this node
        :param signer: devsigner object. If prepare_sign was used, this devsigner object should be equivalent
        :param max_depth: maximum recursion depth. 0 disables recursion, negative is infinite
        :param force_resign: whether to force resigning when not modified
        :return a node signer instance
        """
        node_signer_creator = NodeSignerCreator(signer, force_resign=force_resign)
        TreeWalker.walk(archive, [node_signer_creator], max_arc_depth=max_depth, writable_only=True)
        return node_signer_creator.get_node_signer()

    @staticmethod
    def create_node_hasher(archive, max_depth=-1):
        """
        Create a node hasher for the archive by traversing the tree to mark nodes to be hashed.
        This allows to perform fixes (child order,...) while keeping modifications prior to hashing
        :param archive: start traversal from this node
        :param max_depth: maximum recursion depth. 0 disables recursion, negative is infinite
        :return a node hasher instance
        """
        node_hasher_creator = NodeHasherCreator()
        TreeWalker.walk(archive, [node_hasher_creator], max_arc_depth=max_depth, writable_only=True)
        return node_hasher_creator.get_node_hasher()
