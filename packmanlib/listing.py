from .treewalk import TreeWalker, Observer


def node_type_str(node):
    if node.is_archive():
        if node.is_package():
            return 'Package'
        elif node.is_bundle():
            return 'Bundle'
        elif node.is_dlfile():
            return 'Dlfile'
        elif node.is_csd():
            return 'CSD'
        elif node.is_inf():
            return 'INF'
    elif node.is_signature():
        return 'Signature'
    elif node.is_manifest():
        return 'Manifest'
    elif node.is_changeset():
        return 'Changeset'
    else:
        if node.tarinfo.issym():
            return 'Symlink'
        elif node.tarinfo.isdir():
            return 'Dir'
        else:
            if node.tarinfo.name == 'Engage.mft':
                return 'VHQ_Manifest'
            else:
                return 'File'
    return ''


class PrettyTextLister(Observer):
    INDENT = "   "

    def __init__(self, lines):
        self.lines = lines

    def _add_line(self, line):
        self.lines.append(line)

    def found_node_cb(self, node):
        indent = node.get_depth() * PrettyTextLister.INDENT
        if node.is_archive():
            self._add_line(f"{indent}{node_type_str(node)} {node.name}")
        elif node.is_signature():
            self._add_line(f"{indent}{node_type_str(node)} {node.name} {node.tarinfo.linkname}")
        else:
            if node.tarinfo.issym():
                self._add_line(f"{indent}{node_type_str(node)} {node.name} {node.tarinfo.linkname}")
            elif node.tarinfo.isdir():
                self._add_line(f"{indent}{node_type_str(node)} {node.name}/")
            else:
                self._add_line(f"{indent}{node_type_str(node)} {node.name}")


class NodePathLister(Observer):
    def __init__(self, lines, include_root, within_archive):
        self.lines = lines
        self.include_root = include_root
        self.within_archive = within_archive

    def _add_line(self, line):
        self.lines.append(line)

    def found_node_cb(self, node):
        path = node.get_path(include_root=self.include_root, within_archive=self.within_archive)
        self._add_line(path)


class Listing:
    def __init__(self):
        self.lines = []
        self.content_list = []

    @staticmethod
    def create_pretty_text(node, max_depth=-1, children_start=False):
        listing = Listing()
        TreeWalker.walk(node, [PrettyTextLister(listing.lines)],
                        max_arc_depth=max_depth, children_start=children_start)
        return '\n'.join(listing.lines)

    @staticmethod
    def create_node_path_text(node, max_depth=-1, children_start=False, include_root=False, within_archive=True):
        listing = Listing()
        TreeWalker.walk(node, [NodePathLister(listing.lines, include_root, within_archive)],
                        max_arc_depth=max_depth, children_start=children_start)
        return '\n'.join(listing.lines)
