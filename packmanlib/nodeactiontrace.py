from .basenode import BaseNode


class NodeActionTraceMixin(BaseNode):
    def start_trace_actions(self):
        """ Start tracing actions
        """
        root = self.get_root_archive()
        if root:
            root.trace_actions_stack = []

    def stop_trace_actions(self):
        """ Stop tracing actions
        """
        root = self.get_root_archive()
        if root:
            del root.trace_actions_stack

    def get_trace_actions(self):
        """ Get tracing actions
        """
        root = self.get_root_archive()
        if root and hasattr(root, 'trace_actions_stack'):
            return root.trace_actions_stack
        return None

    def trace_actions_active(self):
        """ Return whether action tracing is active or not
        """
        return self.get_trace_actions() is not None

    def trace_unlink(self):
        """ Trace unlink of node
        """
        stack = self.get_trace_actions()
        if stack is not None:
            action = ('unlink', {'parent_path': self.parent.get_path(), 'index': self.get_index(), 'node': self})
            stack.append(action)

    def trace_add(self):
        """ Trace addition of node
        """
        stack = self.get_trace_actions()
        if stack is not None:
            action = ('add', {'parent_path': self.parent.get_path(), 'index': self.get_index(), 'node': self})
            stack.append(action)

    def trace_chmod(self, oldmode, newmode):
        """ Trace chmod of node
        """
        stack = self.get_trace_actions()
        if stack is not None:
            action = ('chmod', {'oldmode': oldmode, 'newmode': newmode, 'node': self})
            stack.append(action)
