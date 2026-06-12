from packmanlib.utils import first, second
from packmanlib.vosconstants import CONTROL_DIR, POSSIBLE_CRT_DIRS, BLACKLISTS_SOURCE_RE, BLACKLISTS_DLOPTIM_RE, \
    FILELIST_PATH, OPTIM_DIR
from .validator import Validator, Issue
from packmanlib.listing import Listing


class OptimizationValidator(Validator):
    def __init__(self, report):
        super().__init__(report, Issue.CATEGORY_OPTIMIZATION)

    def __check_control_dir(self, archive):
        if not archive.get_platform().order_optim:
            return
        # check CONTROL directory first child
        first_child = first(archive.children.values())
        if not first_child or not first_child.tarinfo.isdir() or first_child.name != CONTROL_DIR:
            self._add_warning(archive, f"Archive does not have CONTROL dir first")

    def __check_crt_dir(self, archive):
        if not archive.get_platform().order_optim:
            return
        # check CRT directory second child if present
        crt_present = False
        for crt in POSSIBLE_CRT_DIRS:
            if crt in archive.children:
                crt_present = True
        if crt_present:
            second_child = second(archive.children.values())
            if not second_child or not second_child.tarinfo.isdir() or second_child.name not in POSSIBLE_CRT_DIRS:
                self._add_warning(archive, f"Archive does not have CRT dir second")

    def __check_filelist(self, archive):
        if not archive.get_platform().filelist_optim:
            return
        # check filelist
        filelist_node = archive.find(FILELIST_PATH)
        if not filelist_node:
            self._add_warning(archive, f"Missing CONTROL/filelist")
        else:
            # check filelist reflects archive content
            actual_filelist = Listing.create_node_path_text(archive, max_depth=1, children_start=True)
            actual_filelist = sorted(actual_filelist.splitlines())
            filelist = sorted(filelist_node.file_content.get_value_str().splitlines())
            # remove any trailing '/' (dirs)
            filelist = [e.rstrip('/') for e in filelist]
            if actual_filelist != filelist:
                self._add_error(archive, f"CONTROL/filelist does not list archive content correctly")

    def found_dlfile_cb(self, dlfile):
        if dlfile.get_platform().blacklist_optim:
            # check if 0.optim dir contains blacklists
            source_blacklists = dlfile.find_re(BLACKLISTS_SOURCE_RE)
            destination_blacklists = dlfile.find_re(BLACKLISTS_DLOPTIM_RE)
            if source_blacklists:
                source_blacklists = sorted([n.name for n in source_blacklists])
            if destination_blacklists:
                destination_blacklists = sorted([n.name for n in destination_blacklists])
            if source_blacklists != destination_blacklists:
                self._add_warning(dlfile, f"Dlfile does not contain '{OPTIM_DIR}' dir with blacklists")
            # check if 0.optim dir is first
            first_child = first(dlfile.children.values())
            if destination_blacklists and first_child.name != OPTIM_DIR:
                self._add_warning(dlfile, f"'{OPTIM_DIR}' dir is not first")

    def found_bundle_cb(self, bundle):
        self.__check_control_dir(bundle)
        self.__check_crt_dir(bundle)
        self.__check_filelist(bundle)

    def found_package_cb(self, package):
        self.__check_control_dir(package)
        self.__check_crt_dir(package)
        self.__check_filelist(package)
