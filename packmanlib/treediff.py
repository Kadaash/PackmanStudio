class DiffDetector:
    def is_diff(self, left_node, right_node):
        """! Callback for all nodes visited
        @param left_node: node on left tree
        @param right_node: on right tree
        @return: True if different, False otherwise
        """
        pass

    def left_only_is_diff(self, left_node):
        """! Callback for all nodes visited
        @param left_node: node on left tree
        @return: True if different, False otherwise
        """
        pass

    def right_only_is_diff(self, right_node):
        """! Callback for all nodes visited
        @param right_node: node on right tree
        @return: True if different, False otherwise
        """
        pass


class TreeDiffWalker:
    def __init__(self, detector, max_arc_depth, max_depth, writable_only):
        self.detector = detector
        self.max_arc_depth = max_arc_depth
        self.max_depth = max_depth
        self.writable_only = writable_only
        self.left_only = []
        self.right_only = []
        self.differences = []

    def __walk_children(self, left_node, right_node, arc_depth=1, depth=1):
        left_children = set(left_node.children.keys())
        right_children = set(right_node.children.keys())
        for child_name in left_children.difference(right_children):
            node = left_node.children[child_name]
            if self.detector.left_only_is_diff(node):
                self.left_only.append(node)

        for child_name in right_children.difference(left_children):
            node = right_node.children[child_name]
            if self.detector.right_only_is_diff(node):
                self.right_only.append(node)

        for child_name in left_children.intersection(right_children):
            self.__walk(left_node.children[child_name], right_node.children[child_name], arc_depth, depth)

    def __walk(self, left_node, right_node, arc_depth=0, depth=0):
        if 0 <= self.max_arc_depth < arc_depth:
            return
        if 0 <= self.max_depth < depth:
            return

        if self.detector.is_diff(left_node, right_node):
            self.differences.append((left_node, right_node))

        if left_node.is_archive() and right_node.is_archive():
            self.__walk_children(left_node, right_node, arc_depth + 1, depth + 1)
        else:
            self.__walk_children(left_node, right_node, arc_depth, depth + 1)

    @staticmethod
    def diff(left_node, right_node, detector, max_arc_depth=-1, max_depth=-1, children_start=False, writable_only=False):
        """!
        Performs a difference walk through two node trees
        @param left_node: start traversal from this node on left tree
        @param right_node: start traversal from this node on right tree
        @param detector: difference detection object
        @param max_arc_depth: maximum archive recursion depth, negative is infinite
        @param max_depth: maximum recursion depth, negative is infinite
        @param children_start: start with node's children instead of node itself
        @param writable_only: call observers only on writable nodes
        @return: 3 lists: left only, right only and 2-tuple on left/right different nodes
        """
        treediffwalker = TreeDiffWalker(detector, max_arc_depth, max_depth, writable_only)
        if children_start:
            treediffwalker.__walk_children(left_node, right_node)
        else:
            treediffwalker.__walk(left_node, right_node)
        return treediffwalker.left_only, treediffwalker.right_only, treediffwalker.differences
