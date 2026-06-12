import base64
import hashlib

from packmanlib.treewalk import Observer


def compute_base64_sha512(value):
    m = hashlib.sha512(value)
    return base64.standard_b64encode(m.digest()).decode()


class NodeHasher:
    def hash(self, node):
        if not hasattr(node, 'update_digest_node'):
            return
        digest = compute_base64_sha512(node.file_content.get_value())
        if node.update_digest_node.is_changeset():
            node.update_digest_node.dict['csd_digest'] = digest
            node.update_digest_node.set_jsoncontent_from_dict()
            del node.update_digest_node


class NodeHasherCreator(Observer):
    def __init__(self):
        self.node_hasher = NodeHasher()

    def found_csd_cb(self, csd):
        inf_node = csd.get_inf_node()
        if inf_node and inf_node.changeset_node and inf_node.changeset_node.writable:
            csd.update_digest_node = inf_node.changeset_node

    def get_node_hasher(self):
        return self.node_hasher
