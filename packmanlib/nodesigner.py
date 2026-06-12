import tarfile
from packmanlib.basenode import BaseNode
from packmanlib.controlfile import E_USER
from packmanlib.node import Signature
from packmanlib.treewalk import Observer


class NodeSigner:
    def __init__(self, signer):
        self.signer = signer

    def sign(self, node):
        if not hasattr(node, 'signing_user'):
            return
        user = node.signing_user
        del node.signing_user
        if user:
            # set signature value
            for n, sig_node in enumerate(node.signature_nodes):
                signature_value = self.signer.sign_fileobj(node.name, node.file_content.get_reader(), user, n+1)
                sig_node.set_content(signature_value)


class NodeSignerCreator(Observer):
    def __init__(self, signer, force_resign=False):
        self.signer = signer
        self.force_resign = force_resign
        self.node_signer = NodeSigner(signer)

    def __mark_to_sign(self, node, user):
        node.signing_user = user
        if not node.signature_nodes:
            sign_names = node.get_platform().get_signature_names(node.name)
            path_names = node.get_platform().get_signature_names(node.get_path(within_archive=True))
            for sig_name, path_name in zip(sign_names, path_names):
                tarinfo = BaseNode.create_tarinfo(path_name, tarfile.REGTYPE)
                signature_node = Signature(name=sig_name, tarinfo=tarinfo)
                signature_node.writable = True
                signature_node.set_content(b'')
                node.parent.add_child(signature_node)

    def __can_sign(self, user):
        return self.signer.can_sign(user)

    def __should_sign(self, node):
        if self.force_resign or node.modified:
            return True
        if not node.signature_nodes:
            return True
        return False

    def found_inf_cb(self, inf):
        user = inf.manifest_node.dict["user"]
        if self.__can_sign(user) and self.__should_sign(inf):
            self.__mark_to_sign(inf.manifest_node, user)

    def found_bundle_cb(self, bundle):
        user = bundle.control[E_USER]
        if self.__can_sign(user) and self.__should_sign(bundle):
            self.__mark_to_sign(bundle, user)

    def found_package_cb(self, package):
        user = package.control[E_USER]
        if self.__can_sign(user):
            if self.__should_sign(package):
                self.__mark_to_sign(package, user)
            # lower layer signing
            nodes_to_sign = []
            if package.name.startswith('llayer-common'):
                nodes_to_sign.append(package.find('uuImage'))
                nodes_to_sign.append(package.find('ext-initramfs.img'))
            elif package.name.startswith('llayer'):
                nodes_to_sign.extend(package.find_re(r'.*\.dtb'))
            elif package.name.startswith('secure-applets-ll'):
                nodes_to_sign.extend(package.find_re(r'.*\.bin'))
            elif package.name.startswith('secure-applets'):
                nodes_to_sign.extend(package.find_re(r'lib/firmware/secure-applets/.*\.bin'))
            for node in nodes_to_sign:
                if self.__should_sign(node):
                    self.__mark_to_sign(node, user)

    def get_node_signer(self):
        return self.node_signer
