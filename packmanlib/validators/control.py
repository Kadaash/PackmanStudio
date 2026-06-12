from packmanlib.controlfile import E_USER
from packmanlib.vosconstants import VALID_USERS
from .validator import Validator, Issue


class ControlValidator(Validator):

    def __init__(self, report):
        super().__init__(report, Issue.CATEGORY_CONTROL)

    def found_bundle_cb(self, bundle):
        # check valid effective user
        if bundle.control[E_USER] not in VALID_USERS:
            self._add_error(bundle.control_node, f"Bundle is using unknown user '{bundle.control[E_USER]}'")

        # check if bundle is using 'Package' key
        if 'Package' in bundle.control:
            self._add_error(bundle.control_node, f"Bundle is using 'Package' instead of 'Name'")

    def found_package_cb(self, package):
        # check valid effective user
        if package.control[E_USER] not in VALID_USERS:
            self._add_error(package.control_node, f"Bundle is using unknown user '{package.control[E_USER]}'")

        # check same effective user as bundle
        bundle = package.get_parent_archive()
        if bundle:
            puser = package.control[E_USER]
            buser = bundle.control[E_USER]
            if puser != buser:
                self._add_error(package.control_node, f"Package and parent bundle have different users '{puser}' and '{buser}'")

        # check if bundle is using 'Package' key
        if 'Name' in package.control:
            self._add_error(bundle.control_node, f"Package is using 'Name' instead of 'Package'")

