from pathlib import PurePosixPath
import tarfile
from packmanlib.controlfile import E_TYPE

from packmanlib.vosconstants import TARFILE_EXT_LIST, TAR_EXT, TGZ_EXT, UP_FILE_EXTS
from .validator import Validator, Issue


class StructureValidator(Validator):
    BAD_TAR_TYPES = {
        tarfile.LNKTYPE: "hardlink",
        tarfile.CHRTYPE: "character special device",
        tarfile.BLKTYPE: "block special device",
        tarfile.FIFOTYPE: "fifo special device",
        tarfile.CONTTYPE: "contiguous file",
    }
    NODE_PATH_MAX_LENGTH = 230
    BUNDLE_PACKAGE_FILENAME_MAX_LENGTH = 48

    def __init__(self, report):
        super().__init__(report, Issue.CATEGORY_STRUCTURE)

    def found_node_cb(self, node):
        if not node.name:
            self._add_error(node, f"Name is not set")
        else:
            # check space in name
            if ' ' in node.name:
                self._add_error(node, f"Name contains space ' ' character")

        # skip rest of validators if node is not a tar entry
        if not node.tarinfo:
            return

        # check there is no pax headers
        if node.tarinfo.pax_headers:
            self._add_error(node, f"Archive contains pax headers")

        # check valid entry types (file, dir and symlinks)
        bad_types = StructureValidator.BAD_TAR_TYPES
        if node.tarinfo.type in bad_types:
            error_text = f"Invalid tar entry type '{bad_types[node.tarinfo.type]}' for '{node.tarinfo.name}'"
            self._add_error(node, error_text)

        # check dot dir entries
        if node.tarinfo.isdir() and node.tarinfo.name == '.':
            self._add_warning(node, f"Superfluous '.' directory")

        # check absolute path
        if node.tarinfo.name.startswith('/'):
            self._add_error(node, f"Absolute path used")

        # check path length
        if len(node.tarinfo.name) > self.NODE_PATH_MAX_LENGTH:
            self._add_error(node, f"Path length too long (max {self.NODE_PATH_MAX_LENGTH})")

        # check missing entries, duplicate entries and depth-first break
        if node.implied_mark:
            if node.overwritten_mark:
                self._add_error(node, f"Depth-first tar entries broken")
            else:
                self._add_error(node, f"Missing entry (implied)")
        else:
            if node.overwritten_mark:
                self._add_error(node, f"Duplicate tar entry")

        # check dangling or incorrect symlinks (vos1/vos2)
        platform = node.get_platform()
        if node.tarinfo.issym() and not platform.is_vos3():
            link_target = node.tarinfo.linkname
            if not link_target.startswith('/'):
                if not node.parent.find(link_target):
                    self._add_warning(node, f"Potential dangling symlink -> '{link_target}'")

    def found_archive_cb(self, archive):
        if not archive.name:
            self._add_error(archive, f"Name is not set")
        else:
            # check for correct tar extensions
            ext = PurePosixPath(archive.name).suffix
            if ext not in TARFILE_EXT_LIST:
                self._add_error(archive, f"Invalid tar filename extension '{ext}'")

            # check for matching extension with compression
            ext = ext.lower()
            if ext == TAR_EXT and archive.is_gzip:
                self._add_error(archive, f"Archive is compressed but extension is '{ext}'")
            if ext == TGZ_EXT and not archive.is_gzip:
                self._add_error(archive, f"Archive is not compressed but extension is '{ext}'")

        # check there is no pax headers
        if archive.pax_headers_found:
            self._add_error(archive, f"Archive contains pax headers")

    def found_csd_cb(self, csd):
        # check csd compression
        if not csd.is_gzip:
            self._add_error(csd, f"CSD is not compressed")
        # all csd must have a corresponding inf
        if not csd.get_inf_node():
            self._add_error(csd, f"CSD has no corresponding INF archive")
        # all csd children must be directories (corresponds to packages)
        for child in csd.children.values():
            if child.tarinfo.type != tarfile.DIRTYPE:
                self._add_error(csd, f"CSD contains root entry which not a directory: '{child.name}'")

    def found_inf_cb(self, inf):
        # check inf compression
        if not inf.is_gzip:
            self._add_error(inf, f"INF is not compressed")
        # manifest node must be present
        manifest_node = inf.manifest_node
        if not manifest_node:
            self._add_error(inf, f"INF does not contain manifest file")
        # base name must correspond to manifest's bundle name
        if manifest_node.dict['name'] != inf.get_base_name():
            self._add_error(inf, f"INF name different from manifest's bundle name '{manifest_node.dict['name']}'")

    def found_dlfile_cb(self, dlfile):
        # check dlfile is compression
        if not dlfile.get_platform().dlfile_compressed and dlfile.is_gzip:
            self._add_error(dlfile, f"dlfile is compressed")
        if dlfile.get_platform().dlfile_compressed and not dlfile.is_gzip:
            self._add_error(dlfile, f"dlfile is not compressed")
        # prevent dlfile from conflicting with unified packaging naming
        if dlfile.name.endswith(UP_FILE_EXTS):
            self._add_error(dlfile, f"dlfile name '{dlfile.name}' is reserved for unified packaging")

    def found_bundle_cb(self, bundle):
        # bundles are direct children of a dlfile
        if bundle.parent and not bundle.parent.is_dlfile():
            self._add_error(bundle, f"Bundle is not at root of dlfile")

        # check bundle is compressed
        if not bundle.is_gzip:
            self._add_error(bundle, f"Bundle is not compressed")

        # check bundle name too long
        if len(bundle.name) > self.BUNDLE_PACKAGE_FILENAME_MAX_LENGTH:
            self._add_error(bundle, f"Bundle filename too long (max {self.BUNDLE_PACKAGE_FILENAME_MAX_LENGTH})")

        # warn if unsigned package found (unsigned packages are at bundle level)
        if bundle.control and bundle.control[E_TYPE].lower() == 'unsigned':
            self._add_warning(bundle, f"'unsigned' package type is discouraged and will only install on legacy releases")


    def found_package_cb(self, package):
        # package are direct children of a bundle
        if package.parent and not package.parent.is_bundle():
            self._add_error(package, f"Package is not at root of bundle")

        # check package is compressed according to platform
        if not package.get_platform().package_compressed and package.is_gzip:
            self._add_error(package, f"Package is compressed")
        if package.get_platform().package_compressed and not package.is_gzip:
            self._add_error(package, f"Package is not compressed")

        # check package name too long
        if len(package.name) > self.BUNDLE_PACKAGE_FILENAME_MAX_LENGTH:
            self._add_error(package, f"Package filename too long (max {self.BUNDLE_PACKAGE_FILENAME_MAX_LENGTH})")

        # check forbidden sub-directories
        if package.control and package.control[E_TYPE] == 'user':
            for forbidden in ['flash', 'logs']:
                if forbidden in package.children:
                    self._add_error(package.children[forbidden], f"Entry '{forbidden}' is not allowed at root of a 'user' package")
