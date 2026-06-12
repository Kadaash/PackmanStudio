from packmanlib.treewalk import Observer


class Issue:
    SEVERITY_ERROR = "error"
    SEVERITY_WARNING = "warning"
    CATEGORY_STRUCTURE = "structure"
    CATEGORY_CONTROL = "control"
    CATEGORY_MANIFEST = "manifest"
    CATEGORY_CHANGESET = "changeset"
    CATEGORY_SIGNATURE = "signature"
    CATEGORY_OPTIMIZATION = "optimization"
    CATEGORY_COHERENCY = "coherency"
    CATEGORY_PERMISSION = "permission"
    CATEGORY_CONTENT = "content"
    CATEGORY_UPACKAGE = "upackage"
    CATEGORY_CPAPP = "cpapp"
    CATEGORY_DIFFERENTIAL = "differential"

    def __init__(self, severity, category, node, fixed, text):
        self.severity = severity
        self.category = category
        self.node = node
        self.node_path = node.get_path()
        self.fixed = fixed
        self.text = text

    def __str__(self):
        ret = f"{self.severity.upper()} "
        if self.fixed:
            ret += " FIXED "
        node_prefix = ""
        if hasattr(self.node, 'diff_restored'):
            node_prefix = "[diff] "
        ret += f" ({self.category}) - {node_prefix}{self.node_path} : {self.text}"
        return ret


class CollapsedIssues:
    def __init__(self, collapse_fixed_issues, limit=3):
        self.limit = limit
        self.count = 0
        self.always_add_issue = False
        self.never_add_issue = False
        self.collapsed = False
        self.collapse_fixed_issues = collapse_fixed_issues

    def skip(self, node):
        self.count += 1
        if self.always_add_issue:
            return False
        if self.never_add_issue:
            return True
        if not self.collapse_fixed_issues:
            self.always_add_issue = True
            return False
        if self.count > self.limit:
            self.collapsed = True
            self.never_add_issue = True
            return True
        return False

    def get_text(self):
        if self.collapsed:
            nb_more = self.count - self.limit
            return f"[ ... Skipped {nb_more} more as {self.limit} previous (--show_all to expand) ... ]"
        return None


class Validator(Observer):
    def __init__(self, report, category):
        self.report = report
        self.category = category
        self.nb_errors = 0

    def _add_error(self, node, text):
        self.nb_errors += 1
        self.report.add_issue(Issue(Issue.SEVERITY_ERROR, self.category, node, False, text))

    def _add_warning(self, node, text):
        self.report.add_issue(Issue(Issue.SEVERITY_WARNING, self.category, node, False, text))

    def _has_errors(self):
        return self.nb_errors > 0
