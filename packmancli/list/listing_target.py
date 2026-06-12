from pathlib import PurePosixPath
import hashlib
from packmanlib.basenode import NODE_TYPE_DIR, NODE_TYPE_FILE, NODE_TYPE_SYMLINK
from packmanlib.signers.signerfactory import SIGNER_TYPE_DEV
from packmanlib.target_locations import VOS3TargetLocations
from packmanlib.treeaction import TreeAction
from packmanlib.treewalk import TreeWalker, Observer
from packmanlib.vosconstants import VOS3_DEFAULT_UMASK


class PackageContentLister(Observer):
    def __init__(self, dirs_done):
        self.entries = {}
        self.dirs_done = dirs_done
    
    def found_node_cb(self, node):
        entry_type = node.get_type_str()
        path = node.get_path(include_root=False, within_archive=True)
        path = str(PurePosixPath(*PurePosixPath(path).parts[1:]))
        if entry_type == NODE_TYPE_DIR and path in self.dirs_done:
            # skip duplicate dir entries
            return
        self.entries[path] = { 'type': entry_type,
                               'user': node.tarinfo.uname,
                               'group': node.tarinfo.gname,
                               'mode': node.tarinfo.mode,
                               'linkname': '-',
                               'size': '-',
                               'sha1': '-'
                               }
        if entry_type == NODE_TYPE_SYMLINK:
            self.entries[path]['linkname'] = node.tarinfo.linkname
        elif entry_type == NODE_TYPE_FILE:
            if node.file_content:
                self.entries[path]['size'] = len(node.file_content.get_value())
                self.entries[path]['sha1'] = hashlib.sha1(node.file_content.get_value()).hexdigest()
            else:
                self.entries[path]['size'] = 0
        elif entry_type == NODE_TYPE_DIR:
            self.dirs_done.add(path)

    def get_entries(self):
        return self.entries


class TargetLister(Observer):
    def __init__(self, lines):
        self.lines = lines
        self.vos3locations = VOS3TargetLocations(bundle_namespacing=False, only_installed=True)
        self.dirs_done = set()

    def _add_line(self, line):
        self.lines.append(line)

    def found_node_cb(self, node):
        if node.is_manifest():
            name = node.dict['name']
            fcaps = {}
            for p in node.dict['packages']:
                if 'capabilities' in p:
                    for loc in p['capabilities']:
                        if loc['location'] not in fcaps:
                            fcaps[loc['location']] = set()
                        for cap in loc['fcaps']:
                            fcaps[loc['location']].add(cap)
                if 'contents' in p:
                    # retrieve information in csd
                    csd_node = node.parent.get_csd_node()
                    if p['name'] not in csd_node.children:
                        continue
                    pkg_node = csd_node.children[p['name']]
                    lister = PackageContentLister(self.dirs_done)
                    TreeWalker.walk(pkg_node, [lister], children_start=True)
                    csd_entries = lister.get_entries()
                    # go through each location in contents
                    for c in p['contents']:
                        caps = '-'
                        if c['location'] in fcaps:
                            caps = ",".join(sorted(fcaps[c['location']]))
                        user = node.dict['user']
                        target_location = self.vos3locations.get_path(user, name, p['type'])
                        if not target_location:
                            continue
                        location = c['location'].rstrip('/')
                        target_location = PurePosixPath(target_location) / location
                        group = p.get('group', user)
                        if location not in csd_entries:
                            continue
                        ce = csd_entries[location]
                        self._add_line(f"{target_location} {ce['type']} {ce['size']} {ce['linkname']} {ce['user']} {ce['group']} {ce['mode']:o} {caps} {ce['sha1']}")

class TargetListing:
    @staticmethod
    def list(nodes, max_depth=-1, children_start=False):
        lines = []
        TreeWalker.walk(nodes, [TargetLister(lines)],
                        max_arc_depth=max_depth, children_start=children_start)
        return '\n'.join(sorted(lines))
