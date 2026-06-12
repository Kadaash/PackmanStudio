from packmanlib.treewalk import TreeWalker, Observer


class SecurityLister(Observer):
    def __init__(self, lines):
        self.lines = lines
        self._add_line(f"{'<Bundle>':<22} {'<Version>':<10} {'<User>':<16} {'<Signers>':<20} {'<Access groups>':<15} {'<File caps>':<30}")

    def _add_line(self, line):
        self.lines.append(line)

    def found_node_cb(self, node):
        if node.is_manifest():
            name = node.dict['name']
            version = node.dict['version']
            user = node.dict['user']
            access_groups = "-"
            if 'user_membership' in node.dict:
                access_groups = ",".join(node.dict['user_membership'])
            signers = ",".join(node.dict.get('signers', ['SPONSOR']))
            fcaps = {}
            for p in node.dict['packages']:
                if 'capabilities' in p:
                    for c in p['capabilities']:
                        if c['location'] not in fcaps:
                            fcaps[c['location']] = set()
                        fcaps[c['location']].update(c['fcaps'])
            fcaps_str = "-"
            if fcaps:
                fcaps_str = ""
                for loc, caps in fcaps.items():
                    if fcaps_str:
                        fcaps_str+= "; "
                    fcaps_str += f"{loc}({','.join(caps)})"
            self._add_line(f"{name:<22} {version:<10} {user:<16} {signers:<20} {access_groups:<15} {fcaps_str:<30}")


class SecurityListing:
    @staticmethod
    def list(nodes, max_depth=-1, children_start=False):
        lines = []
        TreeWalker.walk(nodes, [SecurityLister(lines)],
                        max_arc_depth=max_depth, children_start=children_start)
        return '\n'.join(sorted(lines))
