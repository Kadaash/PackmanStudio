import stat
from packmanweb.fancytree import node_to_key, fancytree_node, nodepath_to_key


class FancyTreeOperation:
    def __init__(self, archive):
        self.archive = archive
        self.archive.ft_operations = self
        self.operations = []
        self.active_operations = 0

    @staticmethod
    def get_operations_info(archive):
        d = {'nb_operations': 0, 'active_operations': 0}
        if hasattr(archive, "ft_operations"):
            d['nb_operations'] = len(archive.ft_operations.operations)
            d['active_operations'] = archive.ft_operations.active_operations
        return d

    def __add_operation(self, new_operation):
        # destroy stacked operation that can't be used anymore
        self.operations = self.operations[:self.active_operations]
        self.operations.append(new_operation)
        self.active_operations += 1

    def __get_result(self, operation, success, message=''):
        operation_result = {'success': success,
                            'effects': [],
                            'message': message,
                            }
        operation_result.update(self.get_operations_info(self.archive))
        if not success:
            return operation_result
        already_added = []
        for action, info in operation:
            if 'parent_path' in info:
                if info['parent_path'] == '/':
                    nodepath = info['node'].name
                else:
                    nodepath = f"{info['parent_path']}/{info['node'].name}"
            else:
                nodepath = info['node'].get_path()
            if action == 'unlink':
                operation_result['effects'].append({'name': 'delete', 'key': nodepath_to_key(nodepath)})
            elif action == 'add':
                node = self.archive.find(nodepath)
                # for fancytree lazyload, filter out node if an ancestors was already added
                ancestor_already_added = False
                for added in already_added:
                    if node.has_ancestor(added):
                        ancestor_already_added = True
                if not ancestor_already_added:
                    already_added.append(node)
                    operation_result['effects'].append({'name': 'add',
                                                        'parent_key': node_to_key(node.parent),
                                                        'index': node.get_index(),
                                                        'node': fancytree_node(node),
                                                        })
            elif action == 'chmod':
                node = self.archive.find(nodepath)
                operation_result['effects'].append({'name': 'chmod', 'key': nodepath_to_key(nodepath), 'mode': stat.filemode(info['newmode'])[1:]})
        return operation_result

    @staticmethod
    def is_project(archive):
        return hasattr(archive, "ft_operations")

    def delete(self, node_paths):
        nodes = [self.archive.find(node_path) for node_path in node_paths]
        self.archive.start_trace_actions()
        for node in reversed(nodes):
            node.unlink()
        operation = self.archive.get_trace_actions()
        self.archive.stop_trace_actions()
        self.__add_operation(operation)
        return self.__get_result(operation, True)

    def rename(self, node_path, newname):
        operation = None
        success = True
        message = ''
        node = self.archive.find(node_path)
        self.archive.start_trace_actions()
        if not node:
            success = False
            message = f"'{node_path}' not found"
        elif node.parent and newname in node.parent.children:
            if newname != node_path.name:            
                success = False
                message = f"'{newname}' already exists"
        else:
            node.rename(newname)
            operation = self.archive.get_trace_actions()
            self.__add_operation(operation)
        self.archive.stop_trace_actions()
        return self.__get_result(operation, success, message)

    def move(self, node_path, dst_node_path):
        operation = None
        success = True
        message = ''
        node = self.archive.find(node_path)
        dst_node = self.archive.find(dst_node_path)
        self.archive.start_trace_actions()
        if not node:
            success = False
            message = f"'{node_path}' not found"
        elif not dst_node:
            success = False
            message = f"'{dst_node_path}' not found"
        elif node.name in dst_node.children:
            success = False
            message = f"'{node.name}' already exists"
        else:
            node.move(dst_node)
            operation = self.archive.get_trace_actions()
        self.archive.stop_trace_actions()
        self.__add_operation(operation)
        return self.__get_result(operation, success, message)

    def add(self, filename, dst_node_path, filecontent):
        operation = None
        success = True
        message = ''
        dst_node = self.archive.find(dst_node_path)
        self.archive.start_trace_actions()
        if not dst_node:
            success = False
            message = f"'{dst_node_path}' not found"
        elif filename in dst_node.children:
            success = False
            message = f"'{filename}' already exists"
        else:
            dst_node.create_file(filename, filecontent)            
            operation = self.archive.get_trace_actions()
        self.archive.stop_trace_actions()
        self.__add_operation(operation)
        return self.__get_result(operation, success, message)


    def copy(self, src_archive, node_path, dst_node_path):
        operation = None
        success = True
        message = ''
        node = src_archive.find(node_path)
        dst_node = self.archive.find(dst_node_path)
        self.archive.start_trace_actions()
        if not node:
            success = False
            message = f"'{node_path}' not found"
        elif not dst_node:
            success = False
            message = f"'{dst_node_path}' not found"
        elif node.name in dst_node.children:
            success = False
            message = f"'{node.name}' already exists"
        else:
            node_copy = node.copy()
            dst_node.add_child(node_copy)
            operation = self.archive.get_trace_actions()
        self.archive.stop_trace_actions()
        self.__add_operation(operation)
        return self.__get_result(operation, success, message)

    def newdir(self, node_path, newdirname):
        operation = None
        success = True
        message = ''
        node = self.archive.find(node_path)
        self.archive.start_trace_actions()
        if not node:
            success = False
            message = f"'{node_path}' not found"
        elif newdirname in node.children:
            success = False
            message = f"'{node.name}' already exists"
        else:
            node.create_dir(newdirname)
            operation = self.archive.get_trace_actions()
        self.archive.stop_trace_actions()
        self.__add_operation(operation)
        return self.__get_result(operation, success, message)

    def chmod(self, node_path, newmode):
        operation = None
        success = True
        message = ''
        dst_node = self.archive.find(node_path)
        self.archive.start_trace_actions()
        if not dst_node:
            success = False
            message = f"'{node_path}' not found"
        elif dst_node.tarinfo.mode == newmode:
            success = False
            message = f"no changes to mode"
        else:
            dst_node.set_mode(newmode)
            operation = self.archive.get_trace_actions()
        self.archive.stop_trace_actions()
        self.__add_operation(operation)
        return self.__get_result(operation, success, message)

    def undo(self):
        if self.active_operations == 0:
            return self.__get_result(None, False)
        self.active_operations -= 1
        operation_to_revert = self.operations[self.active_operations]
        self.archive.start_trace_actions()
        for action, info in reversed(operation_to_revert):
            if action == 'unlink':
                # add back the node
                parent = self.archive.find(info['parent_path'])
                parent.add_child(info['node'], index=info['index'])
            elif action == 'add':
                # remove the node
                node = self.archive.find(f"{info['parent_path']}/{info['node'].name}")
                node.unlink()
            elif action == 'chmod':
                # set old mode
                info['node'].set_mode(info['oldmode'])
        operation = self.archive.get_trace_actions()
        self.archive.stop_trace_actions()
        return self.__get_result(operation, True)

    def redo(self):
        if self.active_operations == len(self.operations):
            return self.__get_result(None, False)
        operation_to_redo = self.operations[self.active_operations]
        self.active_operations += 1
        self.archive.start_trace_actions()
        for action, info in operation_to_redo:
            if action == 'unlink':
                # remove the node
                node = self.archive.find(f"{info['parent_path']}/{info['node'].name}")
                node.unlink()
            elif action == 'add':
                # add node
                parent = self.archive.find(info['parent_path'])
                parent.add_child(info['node'], index=info['index'])
            elif action == 'chmod':
                # set new mode
                info['node'].set_mode(info['newmode'])
        operation = self.archive.get_trace_actions()
        self.archive.stop_trace_actions()
        return self.__get_result(operation, True)
