import json
from pathlib import Path
from jsonschema import validate, ValidationError

from .validator import Validator, Issue

RES_DIR = Path(__file__).parent / 'res'
CHANGESET_SCHEMA = RES_DIR / 'changeset_schema.json'


class ChangesetValidator(Validator):

    def __init__(self, report):
        super().__init__(report, Issue.CATEGORY_CHANGESET)

    def found_inf_cb(self, inf):
        schema = json.loads(CHANGESET_SCHEMA.read_text())
        try:
            validate(instance=inf.changeset_node.dict, schema=schema)
        except ValidationError as e:
            self._add_error(inf.changeset_node, f"JSON Schema: '{e.message}'")
