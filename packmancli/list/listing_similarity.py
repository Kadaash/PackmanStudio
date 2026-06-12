from packmanlib.basenode import NODE_TYPE_FILE
from packmanlib.similarity import SimEntry
from packmanlib.treewalk import TreeWalker, Observer

from packmanlib.utils import FileNodeLister, human_size


class CSDFileNodeLister(Observer):
    def __init__(self, csd_file_nodes):
        self.csd_file_nodes = csd_file_nodes

    def found_csd_cb(self, csd):
        lister = FileNodeLister(self.csd_file_nodes)
        TreeWalker.walk(csd, [lister], children_start=True)


def content_from_node( node ):
    return node.file_content.get_value()

def size_from_node( node ):
    return len(node.file_content.get_value())

class SimilarityListing:
    @staticmethod
    def list(nodes, max_depth=-1, children_start=False):
        # retrieve all csd file nodes
        csd_file_nodes = []
        lister = CSDFileNodeLister(csd_file_nodes)
        TreeWalker.walk(nodes, [lister], max_arc_depth=1, children_start=children_start)
        
        # compute similarities
        sim_entries = [ SimEntry(node, content_from_node, size_from_node) for node in csd_file_nodes ]
        candidates = SimEntry.find_similar(sim_entries, sim_entries, 0, 0.7)

        # list results
        lines = []
        for x in candidates:
            if x['equal']:
                simpart = " == "
            else:
                simpart = str(x['sim'])[:4]
            line = f"{simpart}: {x['src'].get_path()} ({human_size(size_from_node(x['src']))}) -> {x['dst'].get_path()} ({human_size(size_from_node(x['dst']))})"
            lines.append( line )

        return '\n'.join(lines)
