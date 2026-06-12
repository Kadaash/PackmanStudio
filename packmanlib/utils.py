import contextlib
import math
import shutil
import stat
import tempfile
import time

from packmanlib.basenode import NODE_TYPE_FILE
from packmanlib.treewalk import Observer


def first(s):
    """
    Retrieve first element from an ordered collection
    :param s: collection
    :return: first element
    """
    return next(iter(s), None)


def second(s):
    """
    Retrieve second element from an ordered collection
    :param s: collection
    :return: second element
    """
    c = iter(s)
    next(c, None)
    return next(c, None)


@contextlib.contextmanager
def make_temp_directory():
    temp_dir = tempfile.mkdtemp()
    try:
        yield temp_dir
    finally:
        # Windows with anti-virus/malware needs retries
        retry = 30
        while True:
            try:
                shutil.rmtree(temp_dir)
                return
            except Exception as e:
                retry -= 1
                if retry:
                    time.sleep(0.1)
                else:
                    # propagate exception if persisting
                    raise e

def human_size(size_bytes):
    if size_bytes == 0:        
        return "0 B"
    size_name = ("B", "KiB", "MiB", "GiB", "TiB", "PiB", "EiB", "ZiB", "YiB")
    i = int(math.floor(math.log(size_bytes, 1024)))
    power = math.pow(1024, i)
    size = round(size_bytes / power, 2)
    return f"{size} {size_name[i]}"

def version_compare(version_a: str, version_b: str) -> int:
    # returns >0 if a > b, <0 if a < b, 0 if a == b
    a = [ int(x) for x in version_a.split('.') ]
    b = [ int(x) for x in version_b.split('.') ]
    for va, vb in zip(a,b):
        diff = va - vb
        if diff != 0:
            return diff
    return len(a) - len(b)

def extended_version(version: str, version_extension: str) -> str:
    if not version_extension:
        return version
    return f"{version}_{version_extension}"

class FileNodeLister(Observer):
    def __init__(self, file_nodes):
        self.file_nodes = file_nodes
    
    def found_node_cb(self, node):
        entry_type = node.get_type_str()
        if entry_type == NODE_TYPE_FILE:
            self.file_nodes.append(node)

def file_mode_string_to_file_mode(s):
    """Convert a file mode string in octal or symbolic notation to its binary
    representation.
    """
    mode = 0
    if len(s) >= 3 and (not s.rstrip("01234567")):
        #octal notation:
        return int(s, 8)
    elif len(s) in (9, 10):
        #symbolic notation:
        if len(s) == 9:
            start_position = 1
        else:
            start_position = 0
        for (position, (symbol_at_position, filemode_table_for_position)) in enumerate(zip(s, stat._filemode_table[start_position:], strict=True)):
            for (mode_bits, symbol) in filemode_table_for_position:
                if symbol_at_position == symbol:
                    mode |= mode_bits
                    break
            else:
                if symbol_at_position != "-":
                    raise ValueError(f"Invalid symbol `{symbol_at_position}` at position {position} of the file mode string `{s}`.")
    else:
        raise ValueError(f"Invalid notation of the file mode string `{s}`.")
    return mode
