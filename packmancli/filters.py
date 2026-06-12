import re
from packmanlib import PackmanError
from packmanlib.targeting import VOS3Target, VOS3TargetDevices
from packmanlib.treewalk import Observer, TreeWalker
from packmanlib.vosconstants import UPWD_EXT, UVRK_EXT

class BaseRegexFilter:
    def __init__(self):
        self.patterns_in = []
        self.patterns_ex = []
    
    def _get_pattern(self, glob):
        return re.compile( f"^{glob.replace('*', '.*')}$" ) 
    
    def add_include_globs(self, globs):
        if not isinstance(globs, list):
            globs = [ globs ]
        for g in globs:
            self.patterns_in.append(self._get_pattern(g))

    def add_exclude_globs(self, globs):
        if not isinstance(globs, list):
            globs = [ globs ]
        for g in globs:
            self.patterns_ex.append(self._get_pattern(g))

    def accept(self, value):
        # check for includes
        if not self.patterns_in:
            result = True
        else:
            result = False
            for pat in self.patterns_in:
                if pat.match(value):
                    result = True
                    break
        if not result:
            return result
        # check for excludes
        if not self.patterns_ex:
            return result
        else:
            for pat in self.patterns_ex:
                if pat.match(value):
                    result = False
                    break
        return result
       

class ManifestFieldFilter(BaseRegexFilter):
    def __init__(self, field):
        self.field = field
        super().__init__()
    
    def accept(self, inf_node):
        manifest_node = inf_node.manifest_node
        return super().accept(manifest_node.dict[self.field])


class ArchTypeFilter():
    def __init__(self, include=[], exclude=[]):
        self.types_in = set(include)
        self.types_ex = set(exclude)

    def __get_type_set(self, node):
        if node.is_inf():
            return {'inf', 'bundle'}
        if node.is_csd():
            return {'csd', 'bundle'}
        if node.is_upfile():
            if node.name.endswith(UVRK_EXT):
                return {'uvrk', 'upfile'}
            if node.name.endswith(UPWD_EXT):
                return {'upwd', 'upfile'}
        return {'unknown'}

    def add_include(self, types):
        if not isinstance(types, list):
            types = [ types ]
        self.types_in.update(types)

    def add_exclude(self, types):
        if not isinstance(types, list):
            types = [ types ]
        self.types_ex.update(types)

    def accept(self, node):
        typeset = self.__get_type_set(node)
        # check for includes
        if not self.types_in:
            result = True
        else:
            # accept if intersection is not empty
            result = bool(typeset & self.types_in)
        if not result:
            return result
        # check for excludes
        if not self.types_ex:
            return result
        else:
            # accept if intersection is empty
            result = not bool(typeset & self.types_ex)
        return result

class TargetingFilter():
    def __init__(self):
        self.devices = VOS3TargetDevices()
    
    def add(self, category, values):
        self.devices.add(category, values)
    
    def accept(self, inf_node):
        manifest_node = inf_node.manifest_node
        if 'target' not in manifest_node.dict:
            return True
        target = VOS3Target(manifest_node.dict['target'])
        return target.matches(self.devices)

class FilterList:
    def __init__(self):
        self.filters = []

    def add_filter(self, filter):
        self.filters.append(filter)
    
    def accept(self, value):
        for filter in self.filters:
            if not filter.accept(value):
                return False
        return True

class ArchiveFiltering(Observer):
    def __init__(self, arch_filter, bundle_filter, upfile_filter):
        self.arch_filter = arch_filter
        self.bundle_filter = bundle_filter
        self.upfile_filter = upfile_filter
        self.nodes = []

    def found_upfile_cb(self, upfile):
        if self.arch_filter.accept(upfile) and self.bundle_filter.accept(upfile):
            self.nodes.append(upfile)

    def found_inf_cb(self, inf):
        if self.arch_filter.accept(inf) and self.bundle_filter.accept(inf):
            self.nodes.append(inf)

    def get_nodes(self):
        # add csd nodes for each inf
        for node in self.nodes:
            if node.is_inf() and self.arch_filter.accept(node.get_csd_node()):
                self.nodes.append(node.get_csd_node())
        return self.nodes

    def clear(self):
        self.nodes = []


class ArchiveFilter:
    def __init__(self, args = None, add_arch_filters=[], add_bundle_filters=[], add_upfile_filters=[]):
        arch_filters = FilterList()
        bundle_filters = FilterList()
        upfile_filters = FilterList()

        if args:
            if args.include_bundle_name or args.exclude_bundle_name:
                filter = ManifestFieldFilter('name')
                filter.add_include_globs(args.include_bundle_name)
                filter.add_exclude_globs(args.exclude_bundle_name)
                bundle_filters.add_filter(filter)

            if args.include_bundle_user or args.exclude_bundle_user:
                filter = ManifestFieldFilter('user')
                filter.add_include_globs(args.include_bundle_user)
                filter.add_exclude_globs(args.exclude_bundle_user)
                bundle_filters.add_filter(filter)

            if args.include_tgt_devices or args.include_tgt_dt_names or args.include_tgt_serial_numbers:
                filter = TargetingFilter()
                filter.add('devices', args.include_tgt_devices)
                filter.add('dt_names', args.include_tgt_dt_names)
                filter.add('serial_numbers', args.include_tgt_serial_numbers)
                bundle_filters.add_filter(filter)

            if args.include_arch_type or args.exclude_arch_type:
                filter = ArchTypeFilter()
                filter.add_include( args.include_arch_type )
                filter.add_exclude( args.exclude_arch_type )
                arch_filters.add_filter(filter)

        for filter in add_arch_filters:
            arch_filters.add_filter(filter)

        for filter in add_bundle_filters:
            bundle_filters.add_filter(filter)

        for filter in add_upfile_filters:
            upfile_filters.add_filter(filter)

        self.arch_filtering = ArchiveFiltering(arch_filters, bundle_filters, upfile_filters)

    def get_filtered_nodes(self, dlfiles):
        self.arch_filtering.clear()
        TreeWalker.walk(dlfiles, [self.arch_filtering], max_depth=1, children_start=True)
        return self.arch_filtering.get_nodes()
