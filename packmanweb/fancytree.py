import stat
import base64
import hashlib

from packmanlib.controlfile import E_USER
from packmanlib.utils import human_size


def convertsize(size_bytes):
    return human_size(size_bytes)

def nodepath_to_key(node_path):
    h = hashlib.sha256(node_path.encode()).digest()[:6]
    return base64.urlsafe_b64encode(h).decode()


def node_to_key(node):
    return nodepath_to_key(node.get_path())


def node_to_keypath(node):
    keypath = node_to_key(node)
    node = node.parent
    while node:
        keypath = node_to_key(node) + '/' + keypath
        node = node.parent
    return '/' + keypath


def nodepath_to_keypath(node_path):
    keypath = []
    start = 0
    if node_path[0] == '/':
        keypath.append(nodepath_to_key(node_path[0]))
        node_path = node_path[1:]
    found = node_path.find('/', start)
    while found > 0:
        keypath.append(nodepath_to_key(node_path[:found]))
        start = found + 1
        found = node_path.find('/', start)
    if start < len(node_path):
        keypath.append(nodepath_to_key(node_path))
    return "/".join(keypath)


def fancytree_node(node):
    entry = {'title': node.name,
             'key': node_to_key(node),
             'data': {'mode': '',
                      'type': node.get_type_str(),
                      'size': '',
                      'user': '',
                      'auser': '',
                      'agroup': '',
                      'issues': [],
                      'writable': node.writable,
                      }
             }
    if hasattr(node, 'validation_issues'):
        for issue in node.validation_issues:
            entry['data']['issues'].append({'key': node_to_key(node),
                                            'severity': issue.severity,
                                            'category': issue.category,
                                            'text': issue.text})
    if node.is_archive() or node.tarinfo.isdir():
        entry['folder'] = True
        entry['lazy'] = True
    if node.is_archive() and node.control:
        entry['user'] = node.control[E_USER]
    if node.tarinfo:
        entry['data']['mode'] = stat.filemode(node.tarinfo.mode)[1:]
        entry['data']['size'] = convertsize(node.tarinfo.size)
        entry['data']['auser'] = node.tarinfo.uname
        entry['data']['agroup'] = node.tarinfo.gname
    return entry


def get_fancytree(node):
    children = []
    for child in node.children.values():
        children.append(fancytree_node(child))
    if not node.parent:
        entries = [fancytree_node(node)]
        entries[0]['children'] = children
        entries[0]['data']['platform'] = node.get_platform().name
        entries[0]['data']['writable'] = node.writable
        entries[0]['data']['signername'] = node.get_signer().get_name()
    else:
        entries = children
    return entries
