from packmanlib.basenode import NODE_TYPE_BUNDLE_INFO, NODE_TYPE_CHANGESET_DATA, NODE_TYPE_UPFILE
from .controlfile import E_USER
from .filecontent import FileContent
from .treewalk import TreeWalker, Observer


class SignatureLinker(Observer):
    def found_node_cb(self, node):
        if node.is_signature():
            # link signature that exists
            signed_node_name = node.get_platform().get_signed_node_name(node.name)
            if signed_node_name in node.parent.children:
                sig_nodes = node.parent.children[signed_node_name].signature_nodes
                # differentiate normal signature from additional signature
                if node.name not in node.get_platform().get_signature_names(signed_node_name):
                    sig_nodes = node.parent.children[signed_node_name].additional_signature_nodes
                if node not in sig_nodes:
                    sig_nodes.append(node)
                    node.signed_node = node.parent.children[signed_node_name]
        elif node.signature_nodes:
            # remove signature links that do not exist
            sig_list = []
            for sig_node in node.signature_nodes:
                if sig_node.name in node.parent.children:
                    sig_list.append(sig_node)
            node.signature_nodes = sig_list


class VOSWritableSetter(Observer):
    def __init__(self, signer):
        self.signer = signer

    def __is_writable(self, archive):
        # archives are writable if they have no signature or no control
        if not archive.signature_nodes or not archive.control:
            return True
        return self.signer.can_sign(archive.control[E_USER])

    def found_node_cb(self, node):
        node.writable = False
        if node.is_signature():
            parent_archive = node.get_parent_archive()
            if parent_archive and node.signed_node:
                if node.signed_node.is_package() or node.signed_node.is_bundle():
                    # signatures on archives are writable only if both parent and signed node are writable
                    node.writable = self.__is_writable(parent_archive) and self.__is_writable(node.signed_node)
                else:
                    node.writable = self.__is_writable(parent_archive)
        elif node.is_archive():
            if node.is_package() or node.is_bundle():
                node.writable = self.__is_writable(node)
            # archives are writable if they have no signature
            if not node.signature_nodes:
                node.writable = True
        else:
            # regular content nodes inherit from archive writable property (pre-order traversal is used)
            parent_archive = node.get_parent_archive()
            if parent_archive:
                node.writable = parent_archive.writable

    def found_archive_cb(self, archive):
        # root node is always writable
        if not archive.parent:
            archive.writable = True


class VOS3WritableSetter(Observer):
    # Normal: 
    #   - manifest can be signed: everything is writable
    #   - manifest can not be signed: csd & inf content are readonly except (changeset for csd digest)
    # Differential:
    #   - manifest can be signed or not: csd & inf content are writable except manifest & signatures

    def __init__(self, signer):
        self.signer = signer

    def _make_children_rec_readonly(self, node, children_start=False):
        class ReadOnlySetter(Observer):
            def found_node_cb(self, node):
                node.writable = False
        TreeWalker.walk(node, [ReadOnlySetter()], children_start=children_start)

    def found_node_cb(self, node):
        # traversal is done post_order
        # writable by default, then csd and inf callbacks will apply
        node.writable = True

    def found_csd_cb(self, csd):
        # force writable if marked as force rebuild
        if hasattr(csd, "force_rebuild"):
            return
        # retrieve associated manifest
        inf = csd.get_inf_node()
        if not inf:
            return
        manifest_node = inf.manifest_node
        if manifest_node and manifest_node.signature_nodes:
            if not self.signer.can_sign(manifest_node.dict['user']):
                # make csd content and archive read only
                self._make_children_rec_readonly(csd)

    def found_inf_cb(self, inf):
        # retrieve associated manifest
        manifest_node = inf.manifest_node
        if manifest_node and manifest_node.signature_nodes:
            if inf.changeset_node.is_differential():
                manifest_node.writable = False
                for sig_node in manifest_node.signature_nodes:
                    sig_node.writable = False
            elif not self.signer.can_sign(manifest_node.dict['user']):
                # make inf content read only except changeset (CSD update)
                self._make_children_rec_readonly(inf, True)
                inf.changeset_node.writable = True


class StorageSetter(Observer):
    def __init__(self, storage_path, destroy, db):
        self.storage_path = storage_path
        self.destroy = destroy
        self.db = db

    def found_node_cb(self, node):
        if node.file_content:
            value = node.file_content.get_value()
            if self.destroy:
                node.file_content.destroy()
            if self.db and node.get_type_str() in [ NODE_TYPE_BUNDLE_INFO, NODE_TYPE_CHANGESET_DATA, NODE_TYPE_UPFILE ]:
                # force in memory for rebuildable archives
                node.file_content = FileContent(value)
                return
            node.file_content = FileContent(value, storage_path=self.storage_path, hint_name=node.name, db=self.db)

class DropRebuildableFileContents(Observer):
    def found_upfile_cb(self, node):
        node.file_content = None

    def found_csd_cb(self, node):
        node.file_content = None

    def found_inf_cb(self, node):
        node.file_content = None


class TreeInternal:
    @staticmethod
    def link_signature(node, max_depth=-1):
        """
        Link signature nodes to the node they sign and vice-versa
        :param node: start traversal from this node
        :param max_depth: maximum recursion depth. 0 disables recursion, negative is infinite.
        """
        TreeWalker.walk(node, [SignatureLinker()], max_arc_depth=max_depth)

    @staticmethod
    def setup_writable(node, max_depth=-1):
        """
        Setup writable attribute to all nodes of archive according to current signer set on root node.
        Archive passed is always assumed writable
        :param archive: start traversal from this node
        :param max_depth: maximum recursion depth. 0 disables recursion, negative is infinite.
        """
        platform = node.get_platform()
        if platform.is_vos3():
            TreeWalker.walk(node, [VOS3WritableSetter(node.get_signer())], max_arc_depth=max_depth, post_order=True)
        else:
            TreeWalker.walk(node, [VOSWritableSetter(node.get_signer())], max_arc_depth=max_depth)

    @staticmethod
    def setup_filecontent_storage(node, storage_path, destroy=True, db=False):
        """
        Setup all file contents to be backed in filesystem or kept in memory.
        If changing from filesystem to memory, the file will be deleted
        :param node: start traversal from this node
        :param storage_path: path to directory to store file contents, None for in memory
        :param destroy: whether to destroy existing file contents
        """
        TreeWalker.walk(node, [StorageSetter(storage_path, destroy, db)])

    @staticmethod
    def setup_droppable_filecontent(node):
        """
        Setup all file contents to be None if rebuildable.
        This is used for reducing pickling size on nodes which are unsigned and rebuildable (vos3): csd, inf, upfile
        Upon unpickling, ArchiveReader.rebuild_internals() would restore those file contents.
        :param node: start traversal from this node
        """
        if node.get_platform().is_vos3():
            TreeWalker.walk(node, [DropRebuildableFileContents()])

