import json
from pathlib import PurePosixPath
from packmanlib.db import VOS3DB
from packmanlib.diff.sbsdiff import SBsdiff
from packmanlib.signers.signerfactory import SIGNER_TYPE_DEV
from packmanlib.treeaction import TreeAction
from packmanlib.treewalk import Observer, TreeWalker
from packmanlib.vosconstants import CSD_EXT, SBSPATCH_EXT, VOS3_DIFFERENTIAL_FILE, VOS3_DLFILE_META_FILE


class DiffRestorer(Observer):
    def __init__(self):
        self.diff_infs = []
        self.diff_sources = {}
        self.missing_sources = []

    def __restore_node(self, csd_node, package_name, op):
        source = op.get('source')
        change = op.get('change')
        mode = op.get('mode')
        if not source or not change or not mode:
            return
        # retrieve source node in DB
        first_slash_pos = source.find('/')
        src = self.diff_sources.get(source[:first_slash_pos])
        if not src:
            return
        src_bundle = VOS3DB.get_bundle_archive( src['name'], src['digest'], src['version'] )
        if not src_bundle:
            self.missing_sources.append( f"Mising differential source {src['name']} {src['version']} {src['digest'][-8:]}" )
            return
        src_csd_node = src_bundle.find(src['name'] + CSD_EXT)
        if not src_csd_node:
            return
        src_node = src_csd_node.find(source[first_slash_pos+1:])
        if not src_node:
            return
        # restore content
        change_path = PurePosixPath(f"{package_name}/{change}")
        dst_parent = csd_node.find( str(change_path.parent) )
        if not dst_parent:
            return
        new_value = None
        child_name = None
        if op['operation'] == 'copy':
            child_name = change_path.name
            new_value = src_node.file_content.get_value()
        elif op['operation'] == 'sbspatch':
            if not change.endswith( SBSPATCH_EXT ):
                return
            child_name = change_path.with_suffix('').name
            patch_node = csd_node.find( str(change_path) )
            if not patch_node:
                return
            patch = patch_node.file_content.get_value()
            new_value = SBsdiff.patch(src_node.file_content.get_value(), patch)
            patch_node.unlink()
        if new_value is None or not child_name:
            return
        child = dst_parent.create_file(child_name)
        child.set_content( new_value )
        child.set_mode( int(mode, 8) )
        # mark node as diff restored
        child.diff_restored = True

    def found_inf_cb(self, inf):
        if inf.changeset_node and inf.changeset_node.is_differential():
            self.diff_infs.append(inf)

    def found_csd_cb(self, csd):
        # mark all csd as diff restored
        csd.diff_restored = True

    def found_meta_cb(self, meta):
        diff_meta_node = meta.children.get(VOS3_DIFFERENTIAL_FILE)
        if diff_meta_node:
            self.diff_meta = json.loads(diff_meta_node.file_content.get_value())
            if 'source' in self.diff_meta and 'bundles' in self.diff_meta['source']:
                for b in self.diff_meta['source']['bundles']:
                    self.diff_sources[b['name']] = b       

    def end_cb(self, node):
        if not self.diff_meta:
            return
        for inf in self.diff_infs:
            csd_node = inf.get_csd_node()
            if not csd_node:
                continue
            d = inf.changeset_node.dict
            if 'packages' not in d:
                continue
            for p in d['packages']:
                if any(f not in p for f in ['operations','name']):
                    continue
                if 'differential' not in p or not p['differential']:
                    continue
                # remove differential mark
                p['differential'] = False
                # restore each diff node
                for o in p['operations']:                
                    if o.get('operation') in ['copy', 'sbspatch']:
                        self.__restore_node( csd_node, p['name'], o)

    def get_errors(self):
        return self.missing_sources

    @staticmethod
    def get_restored_copy( dlfile ):
        platform = dlfile.get_platform()
        if not platform.is_vos3():
            return
        dlfile_copy = dlfile.copy()
        # use dev signer to allow modifications
        dlfile_copy.set_signer(SIGNER_TYPE_DEV)
        # restore individual files
        restorer = DiffRestorer()
        TreeWalker.walk(dlfile_copy, [restorer])
        # fix changesets and owner permissions
        TreeAction.force_owner_permissions( dlfile_copy )
        TreeAction.fix_changeset( dlfile_copy )
        # remove meta differential 
        meta = dlfile_copy.find(f"{VOS3_DLFILE_META_FILE}/{VOS3_DIFFERENTIAL_FILE}")
        if meta:
            meta.unlink()
        return dlfile_copy, restorer.get_errors()
