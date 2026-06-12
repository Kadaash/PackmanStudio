from pathlib import PurePosixPath
import re


class ContentType:
    ext_to_contenttype = {
        '.cms': 'cmss',
        '.pwd': 'cmse',
        '.p7s': 'p7s',
        '.png': 'png',
        '.jpeg': 'jpg',
        '.jpg': 'jpg',
        '.gif': 'gif',
        '.mft': 'raw',
        '.html': 'raw',
        '.css': 'raw',
        '.xml': 'raw',
        '.xsd': 'raw',
        '.conf': 'raw',
        '.cfg': 'raw',
        '.ini': 'raw',
        '.def': 'raw',
        '.cnf': 'raw',
        '.pem': 'raw',
        '.sys': 'raw',
        '.txt': 'raw',
        '.json': 'raw',
        '.sh': 'raw',
    }
    path_to_contenttype = {
        'CONTROL/start': 'raw',
        'CONTROL/control': 'raw',
        'CONTROL/filelist': 'raw',
        'CONTROL/siupdate': 'raw',
        'CONTROL/target': 'raw',
        'CONTROL/grsec': 'raw',
        'share/slp-adk': 'raw',
        'remove': 'raw',
    }
    re_to_contenttype = {
        r'(?i:CRT)/.*crt': 'crt',
        r'.*_blacklist': 'raw',
    }

    @staticmethod
    def get_contenttype(node):
        if not node.file_content:
            return None
        local_node_path = PurePosixPath(node.get_path(within_archive=True))
        ext = local_node_path.suffix.lower()
        local_node_path = str(local_node_path)
        if ext in ContentType.ext_to_contenttype:
            return ContentType.ext_to_contenttype[ext]
        if local_node_path in ContentType.path_to_contenttype:
            return ContentType.path_to_contenttype[local_node_path]
        for regex, contenttype in ContentType.re_to_contenttype.items():
            if re.match(regex, local_node_path):
                return contenttype
        return None
