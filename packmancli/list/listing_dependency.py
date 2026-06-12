from packmanlib.treewalk import TreeWalker, Observer


class DependencyLister(Observer):
    def __init__(self, lines):
        self.lines = lines
        self._add_line(f"{'<Bundle>':<30} {'<hw_platforms>':<16} {'<target_include>':<20} {'<target_exclude>':<20} {'<owned>':<20} {'<bundle_deps>':<20} {'<sponsor_deps>':<20} {'<sn_deps>':<20}")

    def _add_line(self, line):
        self.lines.append(line)
    
    def __dash_empty_list(self, l: list ) -> str:
        if not l:
            l.append('-')
        return ",".join( l )


    def found_node_cb(self, node):
        if node.is_manifest():
            name = node.dict['name']
            hw_platforms = node.dict.get('hardware_platforms', '-')
            hw_platforms = ",".join(hw_platforms)
            bundle_deps=[]
            sponsor_deps=[]
            sn_deps=[]
            owned=node.dict.get("owned_bundles", [])
            owned = self.__dash_empty_list(owned)
            if 'requires' in node.dict:
                for req in node.dict['requires']:
                    if 'bundle' in req and 'name' in req['bundle']:
                        if 'version_ranges' in req['bundle']:
                            for range in req['bundle']['version_ranges']:                            
                                vstart=range.get('version_start', '')
                                vend=range.get('version_end', '')
                                if 'version_start' in range or 'version_end' in range:
                                    bundle_deps.append(f"{req['bundle']['name']}[{vstart},{vend}]")
                        else:
                            bundle_deps.append(f"{req['bundle']['name']}")
                    if 'sponsors' in req:
                        sponsor_deps = req['sponsors']
                    if 'serial_numbers' in req:
                        sn_deps = req['serial_numbers']
            bundle_deps = self.__dash_empty_list(bundle_deps)
            sponsor_deps = self.__dash_empty_list(sponsor_deps)
            sn_deps = self.__dash_empty_list(sn_deps)

            target = { "include":[], "exclude":[] }
            if 'target' in node.dict:
                for inc_ex in ['include', 'exclude']:
                    if inc_ex not in node.dict['target']:
                        continue
                    statement = []
                    s = node.dict['target'][inc_ex]
                    if 'devices' in s:
                        for model in s['devices']:
                            statement.append(f"mod={model}")
                    if 'dt_names' in s:
                        for dtn in s['dt_names']:
                            statement.append(f"dt={dtn}")
                    if 'serial_numbers' in s:
                        for sn in s['serial_numbers']:
                            statement.append(f"sn={sn}")
                    target[inc_ex].append(f"[{','.join(statement)}]")
            target_include = self.__dash_empty_list( target['include'] )
            target_exclude = self.__dash_empty_list( target['exclude'] )
            self._add_line(f"{name:<30} {hw_platforms:<16} {target_include:<20} {target_exclude:<20} {owned:<20} {bundle_deps:<20} {sponsor_deps:<20} {sn_deps:<20}")


class DependencyListing:
    @staticmethod
    def list(nodes, max_depth=-1, children_start=False):
        lines = []
        TreeWalker.walk(nodes, [DependencyLister(lines)],
                        max_arc_depth=max_depth, children_start=children_start)
        return '\n'.join(sorted(lines))
