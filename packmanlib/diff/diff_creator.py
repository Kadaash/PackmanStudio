from datetime import datetime, timezone
import gzip
from pathlib import PurePosixPath

from packmancli.filters import ArchiveFilter
from packmanlib import PackmanError, about
from packmanlib.basenode import NODE_TYPE_FILE
from packmanlib.db import VOS3DB
from packmanlib.filecontent import FileContent
from packmanlib.diff.sbsdiff import SBsdiff
from packmanlib.similarity import SimEntry
from packmanlib.targeting import VOS3Target
from packmanlib.treewalk import TreeWalker
from packmanlib.utils import FileNodeLister, first, version_compare
from packmanlib.vosconstants import SBSPATCH_EXT

INSTALLER_DIFF_MIN_VERSION = '1.3.0'

def diff_supported(version):
    return version_compare(version, INSTALLER_DIFF_MIN_VERSION) >= 0

def content_from_node( node ):
    return node.file_content.get_value()

def size_from_node( node ):
    return len(node.file_content.get_value())

class DiffCreator:
    def __init__(self):
        self.src_ro_dgfilenames_base = None
        self.src_ro_simentries_base = None
        self.src_targeted_infs = None
        self.src_installer_supports_diff = None
        self.dst_installer_hook_supports_diff = None
        self.stats = { 'add': [], 'diff':[] }

    def __pkg_type_is_ro(self, pkg_type):
        return pkg_type in [ "system_ro", "user_ro", "font_ro", "kernel_ro", "cpapp_ro" ]

    def __bundle_no_diff(self, inf):
        manifest_dict = inf.manifest_node.dict
        # specific transient bundles
        for field in ['bundle_remove', 'sponsor_change']:
            if field in manifest_dict:
                return True
        # installer hook
        if manifest_dict['name'].startswith('installer_hook'):
            return True
        return False

    def __matching_targeted_src_bundles(self, dst_inf):
        matching_infs = []
        dst_manifest_node = dst_inf.manifest_node
        for src_inf in self.src_targeted_infs:
            src_manifest_node = src_inf.manifest_node
            # source can be used only if destination target is a subset of source target
            if 'target' in dst_manifest_node.dict:
                target_src = VOS3Target(src_manifest_node.dict['target'])
                target_dst = VOS3Target(dst_manifest_node.dict['target'])
                if target_dst.is_subset(target_src):
                    matching_infs.append(src_inf)
        return matching_infs

    def __get_archives_from_db(self, upfiles, infs, ids, filter=ArchiveFilter()):
        # retrieve all dls
        filtered_dls = []
        for upfile in ids['upfiles']:
            archive = VOS3DB.get_upfile_archive( upfile['digest'] )
            if not archive:
                print(f"Error: archive not found in DB for upfile {upfile['digest']}")
                return False
            filtered = filter.get_filtered_nodes(archive)
            if filtered:
                filtered_dls.append( (upfile, archive) )
        for bundle in ids['bundles']:
            archive = VOS3DB.get_bundle_archive( bundle['name'], bundle['digest'], bundle['version'] )
            if not archive:
                print(f"Error: archive not found in DB for bundle {bundle['name']} {bundle['version']} {bundle['digest']}")
                return False
            filtered = filter.get_filtered_nodes(archive)
            if filtered:
                filtered_dls.append( (bundle, archive) )        
        # triage of archives
        for arch_id, dlfile in filtered_dls:
            found = False
            for child in dlfile.children.values():
                if child.is_upfile():
                    found = True
                    upfiles.append( (arch_id, child) )
                    break
                if child.is_inf():
                    found = True
                    infs.append( (arch_id, child) )
                    break
            if not found:
                print(f"Error: corrupted archive found in DB for digest '{dlfile.name}'")
                return False
        return True

    def __get_ro_dgfilenames_simentries(self, infs) -> set:
        # retrieve ro filenames for infs
        csd_ro_nodes = []
        for inf in infs:
            manifest_dict = inf.manifest_node.dict
            if 'packages' in manifest_dict:
                for pkg in manifest_dict['packages']:
                    if self.__pkg_type_is_ro(pkg['type']):
                        csd_ro_node = inf.get_csd_node().children.get( pkg['name'] )
                        csd_ro_nodes.append( csd_ro_node )
        ro_file_nodes = []
        lister = FileNodeLister(ro_file_nodes)
        TreeWalker.walk(csd_ro_nodes, [lister], children_start=True)
        dgfilenames = {}
        simentries = []
        for node in ro_file_nodes:
            filename, size = node.file_content.get_storage_info()
            dgfilenames[filename] = node
            simentries.append( SimEntry(node, content_from_node, size_from_node) )
        return dgfilenames, simentries

    def __setup_src(self, src_infs):
        # src ro files on bundles with no target will always be available
        self.src_targeted_infs = []
        no_target_infs = []
        for arch_id, candidate_inf in src_infs:
            # if target is not present, targeting always conflicts
            if 'target' not in candidate_inf.manifest_node.dict:
                no_target_infs.append(candidate_inf)
            else:
                self.src_targeted_infs.append(candidate_inf)
        self.src_ro_dgfilenames_base, self.src_ro_simentries_base = self.__get_ro_dgfilenames_simentries( no_target_infs )

    def __setup_diff_support(self, src_infs, dst_infs):
        # by default we assume differential is supported by source installer
        self.src_installer_supports_diff = True
        for arch_id, inf in src_infs:
            d = inf.manifest_node.dict
            if d['name'] == 'installer':
                self.src_installer_supports_diff = diff_supported(d['version'])
        # by default we assume differential is not supported by destination installer hook
        self.dst_installer_hook_supports_diff = False
        for arch_id, inf in dst_infs:
            d = inf.manifest_node.dict
            if d['name'] == 'installer_hook':
                self.dst_installer_hook_supports_diff = diff_supported(d['version'])

    def __get_gzip_size(self, value):
        return len(gzip.compress(value))

    def __get_targeted_src_ro(self, dst_inf):
        # initialize with base (no targeting src bundles)
        ro_dgfilenames = dict(self.src_ro_dgfilenames_base)
        ro_simentries = list(self.src_ro_simentries_base)
        # find matching targeted src bundles
        src_target_matching_infs = self.__matching_targeted_src_bundles(dst_inf)
        add_dgfilenames, add_simentries = self.__get_ro_dgfilenames_simentries(src_target_matching_infs)
        # merge both and return final list
        ro_dgfilenames.update( add_dgfilenames )
        ro_simentries.extend( add_simentries )
        return ro_dgfilenames, ro_simentries

    def create_diff_bundle(self, src_dgfilenames, src_simentries, dst_id, dst_inf):
        csd_node = dst_inf.get_csd_node()
        manifest_dict = dst_inf.manifest_node.dict
        changeset_dict = dst_inf.changeset_node.dict
        for mft_pkg in manifest_dict['packages']:
            # find corresponding package in changeset
            cs_pkg = first( [p for p in changeset_dict['packages'] if p['name'] == mft_pkg['name']] )
            if not cs_pkg:
                raise PackmanError(f"Package '{mft_pkg['name']}' was not found in changeset")
            for op in cs_pkg['operations']:
                # avoid looking for dirs
                if op['change'].endswith('/'):
                    continue
                dst_node = csd_node.find(f"{cs_pkg['name']}/{op['change']}")
                if dst_node.get_type_str() != NODE_TYPE_FILE:
                    continue
                # storage filename is <digest of content>.tgz
                filename, size = dst_node.file_content.get_storage_info()
                if filename in src_dgfilenames:
                    src_node = src_dgfilenames[filename]
                    # priority 3: 'Entry copy'
                    op['operation'] = 'copy'
                    # mark as differential
                    cs_pkg['differential'] = True
                    dst_node.unlink()
                else:                    
                    dst_simentries = [ SimEntry(dst_node, content_from_node, size_from_node) ]
                    candidates = SimEntry.find_similar(src_simentries, dst_simentries, 0, 0.7)
                    if candidates:
                        src_node = candidates[0]['src']
                        # priority 4: 'Entry bspatch'
                        src_bin = src_node.file_content.get_value()
                        dst_bin = dst_node.file_content.get_value()
                        sbspatch = SBsdiff.diff(src_bin, dst_bin)
                        # take best of gziped content vs gziped sbspatch
                        if self.__get_gzip_size(sbspatch) < size:
                            # sbspatch is better
                            op['operation'] = 'sbspatch'
                            # mark as differential
                            cs_pkg['differential'] = True
                            #print(f"sbspatch: {dst_node.name} {len(dst_bin)} - {src_node.name} {len(src_bin)} = {len(bspatch)}")
                            dst_node.file_content = FileContent(sbspatch)
                            dst_node.rename( dst_node.name + SBSPATCH_EXT )
                            op['change'] += SBSPATCH_EXT
                if op['operation'] in ['copy', 'sbspatch']:
                    # adjust for differential
                    src_file_location = PurePosixPath(*PurePosixPath(src_node.get_path()).parts[1:])
                    bundle_name = src_node.get_parent_archive().get_inf_node().manifest_node.dict['name']
                    op['source'] = f"{bundle_name}/{src_file_location}"
                    op['mode'] = oct(dst_node.tarinfo.mode)[2:]

        if dst_inf.changeset_node.is_differential():
            # if changeset was modified, update datetime & packager info
            self.stats['diff'].append(dst_id)
            changeset_dict['packager'] = {'name': "packman", 'version': f"{about.__version__}"}
            changeset_dict['datetime'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        else:
            # priority 5: 'Entry add'
            self.stats['add'].append(dst_id)
        # update changeset file content
        dst_inf.changeset_node.set_jsoncontent_from_dict()

    def create_diff(self, diff_archives, differentials, dst_filter):
        print(f"Computing differential")
        src_upfiles = []
        src_infs = []
        if not self.__get_archives_from_db(src_upfiles, src_infs, differentials['source']):
            return False
        # filtering on destination
        dst_upfiles = []
        dst_infs = []
        if not self.__get_archives_from_db(dst_upfiles, dst_infs, differentials['destination'], dst_filter):
            return False
        # check source vs destination installer diff support
        self.__setup_diff_support( src_infs, dst_infs )
        if not self.src_installer_supports_diff and not self.dst_installer_hook_supports_diff:
            # impossible
            print(f"Error: neither source nor destination installer support differentials")
            return False
        if not self.dst_installer_hook_supports_diff:
            # rely on source installer for diff: remove installer hook on destination
            dst_infs = [ (arch_id, inf) for arch_id, inf in dst_infs if inf.manifest_node.dict['name'] != 'installer_hook' ]
        
        # priority 0: 'upfile add'
        for dst_id, upfile in dst_upfiles:
            diff_archives.append( upfile )
        
        # setup src base ro filenames
        self.__setup_src(src_infs)

        # proceed dst bundle one by one
        for dst_id, dst_inf in dst_infs:
            # priority 1: 'Special bundle add'
            if self.__bundle_no_diff(dst_inf):
                self.stats['add'].append(dst_id)
                diff_archives.append( dst_inf.parent )
                continue
            src_dgfilenames, src_simentries = self.__get_targeted_src_ro(dst_inf)
            self.create_diff_bundle(src_dgfilenames, src_simentries, dst_id, dst_inf)
            diff_archives.append( dst_inf.parent )
        return True

    def print_stats(self, short=False):
        if short:
            print( ' '.join([ f"{cat}: {len(ids)}" for cat, ids in self.stats.items()]))
        else:
            for category, ids in self.stats.items():
                print(f"-> {category}:\n{', '.join([ i['name'] for i in ids ])}")
