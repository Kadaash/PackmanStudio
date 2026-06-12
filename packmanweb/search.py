from packmanlib.treewalk import Observer, TreeWalker
from packmanweb.fancytree import nodepath_to_key, nodepath_to_keypath


class NodePathSearch(Observer):
    def __init__(self, text, result_nodes):
        self.text = text
        self.result_nodes = result_nodes

    def found_node_cb(self, node):
        path = node.get_path()
        if self.text in path:
            formatted_path = path.replace(self.text, f'<span class="fw-bold">{self.text}</span>')
            self.result_nodes.append((formatted_path, nodepath_to_key(path), nodepath_to_keypath('/'+path)))


def search_text(archive, text):
    result_nodes = []
    TreeWalker.walk(archive, [NodePathSearch(text, result_nodes)])
    return result_nodes
