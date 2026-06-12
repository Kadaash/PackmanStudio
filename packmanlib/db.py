import hashlib
from pathlib import Path

from packmanlib.io import ArchiveReader, ArchiveWriter
from packmanlib.node import Dlfile, UPfile
from packmanlib.platform import PLATFORM_VOS3, Platform
from packmanlib.signers.signerfactory import SIGNER_TYPE_DEV, SIGNER_TYPE_NO
from packmanlib.treeinternal import TreeInternal
from packmanlib.treewalk import Observer, TreeWalker
from packmanlib.vosconstants import PGZ_EXT, TAR_EXT

DB_FOLDER = Path.home() / '.packman' / 'db'
BUNDLES_DB_FOLDER = DB_FOLDER / 'bundles'
UPFILES_DB_FOLDER = DB_FOLDER / 'upfiles'
CONTENT_DB_FOLDER = DB_FOLDER / 'contents'
DB_FOLDER.mkdir(parents=True, exist_ok=True)


def inf_digest(inf):
    # compute digest over: manifest.json + manifest.json.1.cms + manifest.json.2.cms
    m = hashlib.sha256()
    children_names = [ inf.manifest_node.name ]
    sign_names = inf.get_platform().get_signature_names( inf.manifest_node.name )
    children_names.extend( sign_names )
    for name in children_names:
        m.update( inf.children[name].file_content.get_value() )
    return m.hexdigest()

def upfile_digest(upfile):
    # compute digest over name and content
    m = hashlib.sha256()
    m.update( upfile.name.encode() )
    m.update( upfile.file_content.get_value() )
    return m.hexdigest()


class DlfileRegister(Observer):
    def __init__(self, force):
        self.nb_add = 0
        self.nb_present = 0
        self.nb_skip = 0
        self.force = force
        self.ids = {'bundles':[], 'upfiles':[]}

    def __is_relevant(self, inf):
        return not inf.changeset_node.is_differential()

    def __add_id(self, node_type, name, digest, version=None ):
        if node_type == 'bundle':
            self.ids[node_type+'s'].append( { 'name': name, 'version': version, 'digest': digest } )
        if node_type == 'upfile':
            self.ids[node_type+'s'].append( { 'name': name, 'digest': digest } )

    def found_upfile_cb(self, upfile):
        upfile_dir = UPFILES_DB_FOLDER
        upfile_dir.mkdir(parents=True, exist_ok=True)
        digest = upfile_digest( upfile )
        upfile_dl_path = ( upfile_dir / digest ).with_suffix( PGZ_EXT )
        self.__add_id('upfile', upfile.name, digest)
        if upfile_dl_path.is_file() and not self.force:
            self.nb_present += 1
            return
        upfile_dl = Dlfile( upfile.get_platform() )
        # allow modification for storing
        upfile_dl.set_signer( SIGNER_TYPE_DEV )
        # move upfile node
        upfile.move( upfile_dl )
        # store all file content in db
        TreeInternal.setup_filecontent_storage(upfile_dl, CONTENT_DB_FOLDER, destroy=self.force, db=True)
        TreeInternal.setup_droppable_filecontent(upfile_dl)
        ArchiveWriter.write_pickled_file(upfile_dl, upfile_dl_path, gz=True)
        self.nb_add += 1

    def found_inf_cb(self, inf):
        if not self.__is_relevant(inf):
            self.nb_skip += 1
            return
        # add relevant bundles
        d = inf.manifest_node.dict
        bundle_dir = BUNDLES_DB_FOLDER / d['name'] / d['version']
        bundle_dir.mkdir(parents=True, exist_ok=True)
        digest = inf_digest( inf )
        bundle_dl_path = ( bundle_dir / digest ).with_suffix( PGZ_EXT )
        self.__add_id('bundle', d['name'], digest, d['version'])
        if bundle_dl_path.is_file() and not self.force:
            self.nb_present += 1
            return
        bundle_dl = Dlfile( inf.get_platform() )
        # allow modification for storing
        bundle_dl.set_signer( SIGNER_TYPE_DEV )
        csd_node = inf.get_csd_node()
        # move inf & csd nodes
        csd_node.move( bundle_dl )
        inf.move( bundle_dl )
        # store all file content in db
        TreeInternal.setup_filecontent_storage(bundle_dl, CONTENT_DB_FOLDER, destroy=self.force, db=True)
        TreeInternal.setup_droppable_filecontent(bundle_dl)
        ArchiveWriter.write_pickled_file(bundle_dl, bundle_dl_path, gz=True)
        self.nb_add += 1
    
    def stats(self):
        return self.nb_add, self.nb_present, self.nb_skip

    def ids(self):
        return self.ids

class VOS3DB:
    @staticmethod
    def get_bundle_archive( name, digest, version ):
        path = (BUNDLES_DB_FOLDER / name / version / digest ).with_suffix( PGZ_EXT )
        if not path.is_file():
            return None
        archive = ArchiveReader.read_pickled_file(path, gz=True)
        # force rebuild of file content on inf and csd
        for child in archive.children.values():
            child.force_rebuild = True
        return archive

    @staticmethod
    def get_upfile_archive( digest ):
        path = (UPFILES_DB_FOLDER / digest).with_suffix( PGZ_EXT )
        if not path.is_file():
            return None
        archive = ArchiveReader.read_pickled_file(path, gz=True)
        return archive

    @staticmethod
    def register(dlfile, force):
        dlfile_adder = DlfileRegister(force)
        # store each bundle in db
        TreeWalker.walk(dlfile, [dlfile_adder], max_depth=1, children_start=True)
        nb_add, nb_present, nb_skip = dlfile_adder.stats()
        print( f"DB add: {nb_add}  present: {nb_present}  skip: {nb_skip}" )
        return dlfile_adder.ids
