from pathlib import Path

from packmanlib.vosconstants import VOS3_DIFFERENTIAL_FILE, VOS3_DLFILE_META_FILE

from .validator import Validator, Issue

RES_DIR = Path(__file__).parent / 'res'
CHANGESET_SCHEMA = RES_DIR / 'changeset_schema.json'


class DifferentialValidator(Validator):

    def __init__(self, report):
        self.is_differential = False
        super().__init__(report, Issue.CATEGORY_DIFFERENTIAL)

    def found_inf_cb(self, inf):
        changeset_node = inf.changeset_node
        if changeset_node and changeset_node.is_differential():
            self.is_differential = True

    def end_cb(self, node):
        if not node.is_dlfile():
            return
        meta_differential_present = node.is_differential()

        if self.is_differential and not meta_differential_present:
            self._add_error(node, f"differential dlfile missing '{VOS3_DIFFERENTIAL_FILE}/{VOS3_DLFILE_META_FILE}'")

        if meta_differential_present and not self.is_differential:
            self._add_error(node, f"'{VOS3_DIFFERENTIAL_FILE}/{VOS3_DLFILE_META_FILE}' present but dlfile is not a differential")
