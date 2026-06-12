import re
import tarfile

from .validator import Validator, Issue
from ..vosconstants import UP_FILE_EXTS, UP_TYPE_UVRK, UP_TYPE_UPWD


class UPackageValidator(Validator):
    def __init__(self, report):
        super().__init__(report, Issue.CATEGORY_UPACKAGE)

    def validate_uvrk_content(self, upfile):
        supported_endings = [
            r"^.*_[0-9]{3}-[0-9]{3}-[0-9]{3}.vrk2.json$"
        ]
        for child in upfile.children.values():
            re_ok = False
            for ending in supported_endings:
                if re.match(ending, child.name):
                    re_ok = True
                    break
            if not re_ok:
                self._add_error(child, f"file name is not compliant for 'uvrk' content")

    def validate_upwd_content(self, upfile):
        supported_endings = [
            r"^.*.pwd$",
            r"^.*.pwd.1.cms$",
            r"^.*.pwd.2.cms$",
        ]
        base_names = [set() for i in range(3)]
        for child in upfile.children.values():
            re_ok = False
            for i, ending in enumerate(supported_endings):
                if re.match(ending, child.name):
                    re_ok = True
                    # store base names for each ending
                    base_names[i].add(child.name[:child.name.rfind('.pwd')])
                    break
            if not re_ok:
                self._add_error(child, f"file name is not compliant for 'upwd' content")
        if base_names[0] - base_names[1]:
            self._add_error(upfile, f"missing signature file '1.cms' for '{base_names[0] - base_names[1]}'")
        if base_names[0] - base_names[2]:
            self._add_error(upfile, f"missing signature file '2.cms' for '{base_names[0] - base_names[2]}'")
        if base_names[1] - base_names[0]:
            self._add_error(upfile, f"'missing signed file '{base_names[1] - base_names[0]}' ")
        if base_names[2] - base_names[0]:
            self._add_error(upfile, f"missing signed file '{base_names[2] - base_names[0]}' ")


    def found_upfile_cb(self, upfile):
        # upfile must be root archive or children of dlfile
        if upfile.get_root_archive() != upfile and not upfile.parent.is_dlfile():
            self._add_error(upfile, f"'{upfile.name}' must be root archive or direct child of dlfile")
        # verify name ending
        if not upfile.name.endswith(UP_FILE_EXTS):
            self._add_error(upfile, f"ending '{upfile.ending}' is not supported")
        # verify there is at least on child
        if len(upfile.children) < 1:
            self._add_error(upfile, f"there must be at least one entry")
        # verify all children are regular files
        for child in upfile.children.values():
            if child.tarinfo.type != tarfile.REGTYPE:
                self._add_error(child, f"only regular files are supported")
        # launch specific validation based on utype
        if upfile.uptype == UP_TYPE_UVRK:
            self.validate_uvrk_content(upfile)
        if upfile.uptype == UP_TYPE_UPWD:
            self.validate_upwd_content(upfile)

