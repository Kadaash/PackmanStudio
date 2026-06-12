from packmanlib.about import __version__
from packmanlib.controlfile import E_USER
from packmanlib.validators.changeset import ChangesetValidator
from packmanlib.validators.cpapp import CPAppValidator
from packmanlib.validators.differential import DifferentialValidator
from packmanlib.validators.manifest import ManifestValidator
from packmanlib.validators.permission import PermissionValidator
from packmanlib.validators.upackage import UPackageValidator
from packmanlib.validators.validator import Issue
from packmanlib.validators.structure import StructureValidator
from packmanlib.validators.control import ControlValidator
from packmanlib.validators.signature import SignatureValidator
from packmanlib.validators.optimization import OptimizationValidator
from packmanlib.validators.coherency import CoherencyValidator
from packmanlib.treewalk import TreeWalker
from packmanlib.vosconstants import USR_USERS


class Report:
    def __init__(self, archive):
        self.issues = {Issue.SEVERITY_ERROR: [],
                       Issue.SEVERITY_WARNING: []}
        self.archive = archive
        self._reset_validators()

    def _reset_validators(self):
        self.validators = [StructureValidator(self),
                           ControlValidator(self),
                           ManifestValidator(self),
                           ChangesetValidator(self),
                           SignatureValidator(self),
                           OptimizationValidator(self),
                           CoherencyValidator(self),
                           PermissionValidator(self),
                           UPackageValidator(self),
                           CPAppValidator(self),
                           DifferentialValidator(self)
                           ]

    def add_issue(self, issue):
        if issue.severity not in self.issues:
            self.issues[issue.severity] = []
        # filter issues for internal use
        if not self.archive.get_platform().vfi_internal:
            archive = issue.node
            if not archive.is_archive():
                archive = archive.get_parent_archive()
            if archive and archive.control:
                if archive.control[E_USER] not in USR_USERS:
                    return
        self.issues[issue.severity].append(issue)

    def clear(self):
        self._reset_validators()
        for _, issues in self.issues.items():
            issues.clear()

    def update(self, allow_diff=False, restore_errors=None, max_depth=-1):
        self.clear()
        if self.archive.is_dlfile() and self.archive.is_differential():
            diff_validator = DifferentialValidator(self)
            if not allow_diff:
                diff_validator._add_error(self.archive, "differential not allowed for this operation")
            if restore_errors:
                for error in restore_errors:
                    diff_validator._add_error(self.archive, error)
            # avoid further validation if restore has errors
            if self.get_errors():
                return self
        TreeWalker.walk(self.archive, self.validators, max_arc_depth=max_depth)
        return self

    def add_to_nodes(self):
        self.archive.nberrors = len(self.issues[Issue.SEVERITY_ERROR])
        self.archive.nbwarnings = len(self.issues[Issue.SEVERITY_WARNING])
        for severity, issues in self.issues.items():
            for issue in issues:
                if not hasattr(issue.node, 'validation_issues'):
                    issue.node.validation_issues = []
                issue.node.validation_issues.append(issue)

    def remove_from_nodes(self):
        for severity, issues in self.issues.items():
            for issue in issues:
                if hasattr(issue.node, 'validation_issues'):
                    del issue.node.validation_issues

    def get_all_issues(self):
        issues = []
        for severity in [Issue.SEVERITY_ERROR, Issue.SEVERITY_WARNING]:
            issues.extend(self.get_issues(severity))
        return issues

    def get_issues(self, severity):
        if severity in self.issues:
            return self.issues[severity]
        return []

    def get_errors(self):
        return self.get_issues(Issue.SEVERITY_ERROR)

    def get_warnings(self):
        return self.get_issues(Issue.SEVERITY_WARNING)

    def print_issues(self):
        if not self.issues:
            print(f"Validation OK")
            return
        summary = ""
        for severity in [Issue.SEVERITY_ERROR, Issue.SEVERITY_WARNING]:
            issues = self.get_issues(severity)
            for issue in issues:
                print(issue)
            summary += f"{severity}s: {len(issues)} "
        summary += f"  (v{__version__})"
        print(summary)
