import posixpath
import re
import tarfile
from pathlib import PurePosixPath
from packmanlib.asn1.cmssignature import CmsSignature
from packmanlib.target_locations import VOS3TargetLocations

from packmanlib.targeting import VOS3Target
from packmanlib.vosconstants import MANIFEST_FILE

from .validator import Validator, Issue
from ..nodehasher import compute_base64_sha512
from ..entryhasher import EntryHasher
from ..treeinfo import TreeInfo
from ..treewalk import Observer, TreeWalker
from ..executable import is_elf, get_so_name, is_elf64


class CSDPackageVerifier(Observer):
    # these are acceptable dangling symlink targets because of their volatile/pre-existing nature (mnt, run, a/b, persist)
    ACCEPTABLE_DANGLING_SYMLINKS_RE = [
        r'versioned_data/.fltk',
        r'/mnt/firmware/image',
        r'/mnt/firmware',
        r'/mnt/persist',
        r'/mnt/sysdata/versioned/share/localtime',
        r'/proc/mounts',
        r'/run/.*',
        r'/persist/.*',
        r'/home/.*/logs.*',
        r'/home/.*/versioned_data.*',
        r'/home/.*/flash.*'
    ]

    def __init__(self, validator, manifest_dict, package_name, vpaths, target_path):
        self.validator = validator
        self.vpaths = vpaths
        self.target_path = target_path
        self.hasher = EntryHasher(manifest_dict, package_name)
        self.is_usrx = manifest_dict['user'].startswith('usr')
        self.is_hook = 'hook' in manifest_dict

    def __check_so_name(self, node, vpath):
        if not node.tarinfo or node.tarinfo.type != tarfile.REGTYPE or not node.file_content:
            return
        file_content = node.file_content.get_value()
        # check if file is elf
        if not is_elf(file_content):
            return
        # forbid elf64 for users
        if self.is_usrx and is_elf64(file_content):
            self.validator._add_error(node, f"64 bits executables are not allowed for 'usrX'")
        so_name = get_so_name(file_content)
        # skip executables
        if not so_name:
            return
        # library name must start with so name
        if not node.name.startswith(so_name):
            self.validator._add_error(node, f"Wrong soname '{so_name}', file name must start with soname")
        # so name can be equal to filename
        if node.name == so_name:
            return
        # ldconfig will operate on a parent directory named "lib" (/lib /usr/lib ~/lib)
        if node.parent and node.parent.get_depth(within_archive=True) > 1 and node.parent.name == 'lib' and not self.is_hook:
            # compute vpath that ldconfig will create as a symlink
            symlink_vpath = str(PurePosixPath(vpath).parent / so_name)
            # node with same so name must not exist
            if symlink_vpath in self.vpaths:
                self.validator._add_error(node, f"Conflict detected on ldconfig symlink '{symlink_vpath}'")
            else:
                # add this "virtual" symlink to database to catch inter-symlink conflicts
                self.vpaths[symlink_vpath] = { 'digest': 'N/A', 'found_in_changeset': True, 'found_in_csd': True }

    def found_node_cb(self, node):
        path = node.get_path(within_archive=True)
        path = PurePosixPath(path)
        # skip package directories
        if len(path.parts) == 1:
            return
        path = str(PurePosixPath(*path.parts[1:]))
        if node.tarinfo.type == tarfile.DIRTYPE:
            path += '/'
        vpath = f"{self.target_path}{path}"
        if vpath not in self.vpaths:
            self.validator._add_error(node, f"CSD contains unknown entry: '{vpath}'")
            return
        # mark this vpath as found in csd
        self.vpaths[vpath]['found_in_csd'] = True
        # check present in changeset
        if not self.vpaths[vpath]['found_in_changeset']:
            self.validator._add_error(node, f"CSD entry '{vpath}' missing in changeset")
            return
        digest = self.hasher.get_node_hash(node)
        if digest != self.vpaths[vpath]['digest']:
            self.validator._add_error(node, f"CSD contains entry not matching manifest digest: '{vpath}'")
        # check dangling or incorrect symlinks (vos3)
        if node.tarinfo and node.tarinfo.issym():
            link_target = node.tarinfo.linkname
            target_path = posixpath.normpath(PurePosixPath(vpath).parent / link_target)
            if target_path not in self.vpaths and target_path + '/' not in self.vpaths:
                dangling = True
                for regex in CSDPackageVerifier.ACCEPTABLE_DANGLING_SYMLINKS_RE:
                    if re.match(regex, target_path):
                        dangling = False
                        break
                if dangling:
                    self.validator._add_warning(node, f"Potential dangling symlink -> '{link_target}' ('{target_path}')")
        # check virtual conflicts for so_name
        self.__check_so_name(node, vpath)


class CoherencyValidator(Validator):
    def __init__(self, report):
        super().__init__(report, Issue.CATEGORY_COHERENCY)
        self.inf_by_bundle = {}
        self.csd_by_bundle = {}
        self.changeset_by_bundle = {}
        self.manifest_by_bundle = {}
        self.upfiles = []

        self.csd_paths = {}
        self.changeset_paths = {}
        self.manifest_paths = {}

        self.all_filepaths = {}
        
        self.targeting_conflict_cache = {}
        self.sponsorid = None

        self.vos3locations = VOS3TargetLocations(bundle_namespacing=True, only_installed=False)

    def __check_ownership(self):
        current_cyclic_index = -1
        current_cyclic_stack = []
        def rec_cyclic_check(entry):
            manifest_dict = entry['node'].dict
            current_cyclic_stack.append(manifest_dict['name'])
            if entry['cyclic_index'] == current_cyclic_index:
                self._add_error(manifest_node, f"cyclical ownership found for {current_cyclic_stack}")
                current_cyclic_stack.pop()
                return
            entry['cyclic_index'] = current_cyclic_index
            if 'owned_bundles' in manifest_dict:
                for owned_name in manifest_dict['owned_bundles']:
                    if owned_name in self.manifest_by_bundle:
                        rec_cyclic_check(self.manifest_by_bundle[owned_name])
            current_cyclic_stack.pop()

        # check rules for the ownerships
        for name, entry in self.manifest_by_bundle.items():
            # initialize cyclical check index
            entry['cyclic_index'] = current_cyclic_index
            manifest_node = entry['node']
            manifest_dict = manifest_node.dict
            if 'owned_bundles' in manifest_dict:
                platform = manifest_node.get_platform()
                user = manifest_dict['user']
                owned_bundles = set()
                for owned_name in manifest_dict['owned_bundles']:
                    # check there is no duplicate
                    if owned_name in owned_bundles:
                        self._add_error(manifest_node, f"ownership of '{owned_name}' declared multiple times")
                        continue
                    # check it does not own itself
                    if owned_name == name:
                        self._add_error(manifest_node, f"bundle '{owned_name}' owns itself: ")
                        continue
                    owned_bundles.add(owned_name)
                    # further checks can only be done if owned bundle is present
                    if owned_name in self.manifest_by_bundle:
                        owned_entry = self.manifest_by_bundle[owned_name]
                        owned_dict = owned_entry['node'].dict
                        # check user is allowed to own
                        owned_user = owned_dict['user']
                        if not platform.can_remove(user, owned_user):
                            self._add_error(manifest_node, f"user '{user}' not allowed to own '{owned_name}' of user '{owned_user}'")
                        # check rule of single ownership
                        if 'owned_by' in owned_entry:
                            # bundle was already owned
                            self._add_error(manifest_node, f"bundle '{owned_name}' is already owned by '{owned_entry['owned_by']}'")
                        owned_entry['owned_by'] = name
        # check cyclical
        if not self._has_errors():
            for entry in self.manifest_by_bundle.values():
                current_cyclic_index += 1
                rec_cyclic_check(entry)


    def __bundle_targeting_conflict(self, manifest_node_a, manifest_node_b):
        key = tuple( sorted([ manifest_node_a.dict['name'], manifest_node_b.dict['name'] ]) )
        # try out cache first
        if key not in self.targeting_conflict_cache:
            # if target is not present, targeting always conflicts
            if 'target' not in manifest_node_a.dict or 'target' not in manifest_node_b.dict :
                self.targeting_conflict_cache[key] = True
            else:
                # for two targeted bundles, the matter becomes more serious...
                target_a = VOS3Target(manifest_node_a.dict['target'])
                target_b = VOS3Target(manifest_node_b.dict['target'])
                self.targeting_conflict_cache[key] = not target_a.is_disjoint(target_b)
        return self.targeting_conflict_cache[key]

    def found_node_cb(self, node):
        # check that only one sponsor is used
        platform = node.get_platform()
        if platform.is_vos3():
            if node.is_signature() and node.name in node.get_platform().get_signature_names(MANIFEST_FILE):
                cmsinfo = CmsSignature()
                cmsinfo.parse(node.file_content.get_value())
                if cmsinfo.is_sponsor():
                    sponsorid = cmsinfo.get_sponsorid()
                    if not self.sponsorid:
                        self.sponsorid = sponsorid
                    elif sponsorid != self.sponsorid:
                        self._add_error(node, f"Found multiple different sponsors: '{sponsorid}' vs '{self.sponsorid}'")

        # TODO: this check is producing too many false positives, it must take blacklists and targeting into account
        """
        # check if two filepaths are targeting same location
        parent_archive = node.get_parent_archive()
        if parent_archive and parent_archive.is_package():
            # skip if node is not a file
            if node.tarinfo.type != REGTYPE:
                return
            # skip if in CONTROL or CRT dir
            if node.tarinfo.name == CONTROL_DIR or node.tarinfo.name.startswith(CONTROL_DIR + '/'):
                return
            if node.tarinfo.name.upper() == CRT_DIR or node.tarinfo.name.upper().startswith(CRT_DIR + '/'):
                return
            # use effective User and Type to differentiate installation locations
            control = parent_archive.control
            unique_file_path = f"{control[E_USER]}//{control[E_TYPE]}//{node.tarinfo.name}"
            if unique_file_path not in self.all_filepaths:
                self.all_filepaths[unique_file_path] = [node]
            else:
                self.all_filepaths[unique_file_path].append(node)
                conflicting_node_paths = [n.get_path() for n in self.all_filepaths[unique_file_path][:-1]]
                self._add_error(node, f"Same location for '{conflicting_node_paths}'")
        """

    def found_dlfile_cb(self, dlfile):
        # this test is for internal purposes
        if not dlfile.get_platform().vfi_internal:
            return
        if dlfile.get_platform().blacklist_optim:
            # check if blacklists have bundles that are blacklisted for all products
            treeinfo = TreeInfo.get_treeinfo(dlfile)
            blacklists = treeinfo.get_blacklists()
            # create full set
            all_blacklisted = set()
            for bundle_set in blacklists.values():
                all_blacklisted |= bundle_set
            # create intersection with all sets
            always_blacklisted = all_blacklisted
            for bundle_set in blacklists.values():
                always_blacklisted &= bundle_set
            # if intersection is not empty, we have some bundles always blacklisted
            for bundle_prefix in always_blacklisted:
                self._add_error(dlfile, f"Bundle '{bundle_prefix}' is always blacklisted")

    def found_upfile_cb(self, upfile):
        self.upfiles.append(upfile)
    
    def found_csd_cb(self, csd):
        bundle_name = csd.get_base_name()
        # check duplicate csd
        if bundle_name in self.csd_by_bundle:
            self._add_error(csd, f"Duplicate CSD '{bundle_name}'")
            return
        packages = {}
        self.csd_by_bundle[bundle_name] = {"node": csd, "packages": packages}
        for child in csd.children.values():
            # check duplicate package
            if child.name in packages:
                self._add_error(csd, f"Duplicate package entry in CSD: '{child.name}'")
            packages[child.name] = {}

    def found_inf_cb(self, inf):
        bundle_name = inf.get_base_name()
        # manifest part ==============================================
        packages = {}
        if bundle_name in self.manifest_by_bundle:
            self._add_error(inf, f"Duplicate INF '{bundle_name}'")
            return
        manifest_node = inf.manifest_node
        self.manifest_by_bundle[bundle_name] = {"node": manifest_node, "packages": packages}
        for p in manifest_node.dict['packages']:
            # check duplicate package
            if p['name'] in packages:
                self._add_error(manifest_node, f"Duplicate package entry: '{p['name']}'")
            packages[p['name']] = {}
        # changeset part ==============================================
        packages = {}
        changeset_node = inf.changeset_node
        self.changeset_by_bundle[bundle_name] = {"node": changeset_node, "packages": packages }
        for p in changeset_node.dict['packages']:
            # check duplicate package
            if p['name'] in packages:
                self._add_error(changeset_node, f"Duplicate package entry: '{p['name']}'")
            packages[p['name']] = {}
        # verify CSD digest (if not a restored diff)
        csd_node = inf.get_csd_node()
        if csd_node and not hasattr(csd_node, "diff_restored"):
            computed_digest = compute_base64_sha512(csd_node.file_content.get_value())
            if computed_digest != changeset_node.dict['csd_digest']:
                self._add_error(changeset_node, f"CSD digest does not match CSD")

    def end_cb(self, node):
        platform = node.get_platform()
        if not platform.is_vos3():
            return
        if node.is_dlfile() and len(self.manifest_by_bundle) == 0 and len(self.upfiles) == 0:
            # warn if there are no bundles nor upfiles in a dlfile
            self._add_warning(node, f"archive has no bundles and no upfiles")
        changeset_bundles = set(self.changeset_by_bundle.keys())
        manifest_bundles = set(self.manifest_by_bundle.keys())
        csd_bundles = set(self.csd_by_bundle.keys())

        # all bundles with changeset must have a manifest
        if not changeset_bundles.issubset(manifest_bundles):
            diffs = changeset_bundles.difference(manifest_bundles)
            self._add_error(node, f"Changesets bundles not declared in manifests: '{diffs}'")

        # all bundles with csd must have a changeset
        if not csd_bundles.issubset(changeset_bundles):
            diffs = csd_bundles.difference(changeset_bundles)
            self._add_error(node, f"CSD bundles not declared in changesets: '{diffs}'")

        # store target paths for all (bundle_name,package_name) tuples
        target_paths = {}
        # check there is no conflicting entries except directories with same mode
        vpaths_by_bundle = {}
        manifest_vpath_to_digest = {}
        originals = {}
        for bundle_name, bundle in self.manifest_by_bundle.items():
            if bundle_name not in vpaths_by_bundle:
                vpaths_by_bundle[bundle_name] = {}
            manifest_node = bundle['node']
            for package in manifest_node.dict['packages']:
                # virtual paths are [target_path]/[relative_path]
                bdl_pkg = (bundle_name, package['name'])
                user = manifest_node.dict['user']
                target_paths[bdl_pkg] = self.vos3locations.get_path(user, bundle_name, package['type'])
                if not target_paths[bdl_pkg]:
                    self._add_error(manifest_node,
                                    f"Target path unknown for user '{user}' and package type '{package['type']}'")
                target_path = target_paths[bdl_pkg]
                for content in package['contents']:
                    vpath = f"{target_path}{content['location']}"
                    if vpath in manifest_vpath_to_digest:
                        # conflict detected
                        if not vpath.endswith('/'):
                            if self.__bundle_targeting_conflict(originals[vpath], manifest_node):
                                self._add_error(manifest_node, f"Conflicting manifest entry : '{vpath}' ({originals[vpath].get_path()})")
                        elif manifest_vpath_to_digest[vpath] != content['digest']:
                            if self.__bundle_targeting_conflict(originals[vpath], manifest_node):
                                self._add_error(manifest_node, f"Conflicting directory entry : '{vpath}' ({originals[vpath].get_path()})")
                    manifest_vpath_to_digest[vpath] = content['digest']
                    # store digest for CSD check
                    vpaths_by_bundle[bundle_name][vpath] = { 'digest': content['digest'], 'found_in_changeset': False, 'found_in_csd': False }
                    originals[vpath] = manifest_node

        # check all changeset locations have manifest entry
        for bundle_name, bundle in self.changeset_by_bundle.items():
            changeset_node = bundle['node']
            if changeset_node.is_differential():
                # error on differentials (should be restored first)
                self._add_error(changeset_node, f"Unable to validate differential bundle '{bundle_name}'")
                continue
            for package in changeset_node.dict['packages']:
                # virtual paths are [target_path]/[relative_path]
                bdl_pkg = (bundle_name, package['name'])
                if bdl_pkg not in target_paths:
                    self._add_error(changeset_node, f"Unknown package '{bundle_name}' for bundle '{package['name']}'")
                    return
                target_path = target_paths[bdl_pkg]
                for operation in package['operations']:
                    vpath = f"{target_path}{operation['change']}"
                    if vpath not in manifest_vpath_to_digest:
                        self._add_error(changeset_node, f"Changeset contains unknown entry: '{vpath}'")
                        continue
                    vpaths_by_bundle[bundle_name][vpath]['found_in_changeset'] = True

        # check all entries in csd are covered by changeset entries and matching manifest digests
        for bundle_name, bundle in self.csd_by_bundle.items():
            csd_node = bundle['node']
            if bundle_name not in self.manifest_by_bundle:
                # this error is treated in structure validation
                continue
            manifest_node = self.manifest_by_bundle[bundle_name]['node']
            # skip differentials
            if manifest_node.parent.changeset_node.is_differential():
                continue
            for package_dir in csd_node.children.values():
                # virtual paths are [target_path]/[relative_path]
                bdl_pkg = (bundle_name, package_dir.name)
                if bdl_pkg not in target_paths:
                    self._add_error(csd_node, f"Unknown package '{package_dir.name}' for bundle '{bundle_name}'")
                    return
                target_path = target_paths[bdl_pkg]
                # iterate package through directory
                TreeWalker.walk(package_dir,
                                [CSDPackageVerifier(self, manifest_node.dict, package_dir.name,
                                             vpaths_by_bundle[bundle_name], target_path)],
                                children_start=True)
        # check that all entries in manifest were covered by csd entries
        for bundle_name, bundle_vpaths in vpaths_by_bundle.items():
            csd_node = self.csd_by_bundle[bundle_name]['node']
            # skip differentials
            if csd_node.get_inf_node().changeset_node.is_differential():
                continue
            for bundle_vpath, vpath_entry in bundle_vpaths.items():
                if not vpath_entry['found_in_csd']:
                    self._add_error(csd_node, f"Entry '{bundle_vpath}' for bundle '{bundle_name}' missing in csd")
        # check ownership rules
        self.__check_ownership()
