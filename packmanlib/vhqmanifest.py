import json
import re

from packmanlib.utils import extended_version

from .controlfile import *
from .platform import PLATFORM_VOS3
from .vosconstants import *
from .treeinfo import TreeInfo
from .treewalk import TreeWalker, Observer


class VOSVHQManifestLister(Observer):
    TRANSIENT_BUNDLES = {'by_name': ["checkinst",
                                     "pre-inst",
                                     "removeall",
                                     "zdsplash",  # OS-related list
                                     "usr1_sdicleaner",  # After sdicleaner has done the cleanup, it removes itself
                                     "swload"  # EMEASWISS-2791: EP2 transient bundle
                                     ],
                         'by_name_re': ["llayer.*"],
                         'by_path': ["CONTROL/siupdate"],
                         'by_type': []
                         }
    TRANSIENT_PACKAGES = {'by_name': [],
                         'by_name_re': [],
                         'by_path': [],
                         'by_type': ["lowlayers"]
                         }

    def __init__(self, content_dict):
        self.content_dict = content_dict
        self.treeinfo = None

    def __is_archive_transient(self, archive, rules):
        if archive.control[E_NAME] in rules['by_name']:
            return True
        for regex in rules['by_name_re']:
            if re.match(regex, archive.control[E_NAME]):
                return True
        for node_path in rules['by_path']:
            if archive.find(node_path) is not None:
                return True
        for archive_type in rules['by_type']:
            if archive.control[E_TYPE] == archive_type:
                return True
        return False

    def found_package_cb(self, package):
        package_type = 'permanent'
        # if bundle is transient then package is transient
        bundle = package.parent
        if bundle and bundle.is_bundle() and self.__is_archive_transient(bundle, self.TRANSIENT_BUNDLES):
            package_type = 'transient'
        if self.__is_archive_transient(package, self.TRANSIENT_PACKAGES):
            package_type = 'transient'

        package_dict = {'name': package.control[E_NAME],
                        'srcVersion': '',
                        'version': package.control['Version'],
                        'type': package_type,
                        }
        if 'SrcVersion' in package.control:
            package_dict['srcVersion'] = package.control['SrcVersion']
        # add to last bundle in list (traversal order)
        self.content_dict['bundles'][-1]['packages'].append(package_dict)

    def found_bundle_cb(self, bundle):
        bundle_type = 'permanent'
        if self.__is_archive_transient(bundle, self.TRANSIENT_BUNDLES):
            bundle_type = 'transient'
        bundle_dict = {'filename': bundle.name,
                       'name': bundle.control[E_NAME],
                       'packages': [],
                       'devices': self.treeinfo.get_bundle_device_list(bundle),
                       'srcVersion': '',
                       'version': bundle.control['Version'],
                       'type': bundle_type,
                       'user': bundle.control[E_USER]
                       }
        if 'SrcVersion' in bundle.control:
            bundle_dict['srcVersion'] = bundle.control['SrcVersion']
        self.content_dict['bundles'].append(bundle_dict)

    def found_dlfile_cb(self, dlfile):
        self.treeinfo = TreeInfo.get_treeinfo(dlfile)
        self.content_dict['bundles'] = []
        self.content_dict['schema'] = '1.1'
        # first if not forced, try to populate with current manifest values if there is one
        current_manifest = None
        manifest_node = dlfile.find(VHQ_MANIFEST_PATH)
        if manifest_node:
            current_manifest = json.loads(manifest_node.file_content.get_value_str())
        if current_manifest:
            # keep some information from original manifest
            for entry in ['models', 'name', 'tags', 'type', 'version']:
                if self.content_dict['info'] is None and current_manifest['info'][entry]:
                    self.content_dict['info'][entry] = current_manifest['info'][entry]
        # then if not already set, populate with defaults and guesses
        if self.content_dict['info']['models'] is None:
            self.content_dict['info']['models'] = []
        if self.content_dict['info']['name'] is None:
            self.content_dict['info']['name'] = dlfile.name
        if self.content_dict['info']['tags'] is None:
            self.content_dict['info']['tags'] = []
            if self.treeinfo.has_os():
                self.content_dict['info']['tags'].append("System Install")
        if self.content_dict['info']['type'] is None:
            self.content_dict['info']['type'] = ''
            if self.treeinfo.has_os():
                self.content_dict['info']['type'] = "OS"
        if self.content_dict['info']['version'] is None:
            self.content_dict['info']['version'] = ''
            self.content_dict['info']['version'] = self.treeinfo.get_adk_version()

        os_src_version = ''
        os_src_version_node = dlfile.find('osSrcVer')
        if os_src_version_node:
            os_src_version = os_src_version_node.file_content.get_value_str().strip()
        self.content_dict['osinfo'] = {'devices': self.treeinfo.get_full_device_list(),
                                       'srcVersion': os_src_version,
                                       'version': self.treeinfo.get_os_version()
                                       }


class VOS3VHQManifestLister(Observer):
    def __init__(self, content_dict):
        self.content_dict = content_dict

    def found_inf_cb(self, inf):
        d = inf.manifest_node.dict
        bundle_dict = {'filename': inf.name,
                       'name': d['name'],
                       'packages': [],
                       'devices': [],
                       'srcVersion': '',
                       'version': extended_version(d['version'], d.get('version_extension')),
                       'type': 'permanent',
                       'user': d['user']
                       }
        # remove bundles are transient
        if 'bundle_remove' in d:
            bundle_dict['type'] = 'transient'
        # sponsor change are transient
        if 'sponsor_change' in d:
            bundle_dict['type'] = 'transient'
        for p in d['packages']:
            bundle_dict['packages'].append(
                {
                    'name': p['name'],
                    'srcVersion': '',
                    'version': '',
                    'type': ''
                }
            )
            # check additional cases of transient
            if p['type'] in ['installer_hook', 'instant_hook']:
                bundle_dict['type'] = 'transient'
        self.content_dict['bundles'].append(bundle_dict)

    def found_upfile_cb(self, upfile):
        upfile_dict = { 'filename': upfile.name }
        self.content_dict['upfiles'].append(upfile_dict)

    def found_dlfile_cb(self, dlfile):
        self.treeinfo = TreeInfo.get_treeinfo(dlfile)
        self.content_dict['bundles'] = []
        self.content_dict['upfiles'] = []
        self.content_dict['schema'] = '2.0'
        self.content_dict['info']['softwarePlatforms'] = [PLATFORM_VOS3]
        # first if not forced, try to populate with current manifest values if there is one
        current_manifest = None
        manifest_node = dlfile.find(VOS3_VHQ_MANIFEST_PATH)
        if manifest_node:
            current_manifest = json.loads(manifest_node.file_content.get_value_str())
        if current_manifest:
            # keep some information from original manifest
            for entry in ['models', 'name', 'tags', 'type', 'version']:
                if self.content_dict['info'] is None and current_manifest['info'][entry]:
                    self.content_dict['info'][entry] = current_manifest['info'][entry]
        # then if not already set, populate with defaults and guesses
        if self.content_dict['info']['models'] is None:
            self.content_dict['info']['models'] = []
        if self.content_dict['info']['name'] is None:
            self.content_dict['info']['name'] = dlfile.name
        if self.content_dict['info']['tags'] is None:
            self.content_dict['info']['tags'] = []
            if self.treeinfo.has_adk():
                self.content_dict['info']['tags'].append("System Install")
            if self.treeinfo.has_user_bundle():
                self.content_dict['info']['tags'].append("Application Install")
        if self.content_dict['info']['type'] is None:
            self.content_dict['info']['type'] = ''
            if self.treeinfo.has_adk():
                self.content_dict['info']['type'] = "OS"
        if self.content_dict['info']['version'] is None:
            self.content_dict['info']['version'] = ''
            self.content_dict['info']['version'] = self.treeinfo.get_adk_version()

        self.content_dict['osinfo'] = {'devices': [],
                                       'srcVersion': "",
                                       'version': self.treeinfo.get_adk_version()
                                       }


class VHQManifest:
    @staticmethod
    def create(dlfile):
        platform = dlfile.get_platform()
        content_dict = {'info': platform.vhq_force_info}
        if platform.is_vos3():
            lister = VOS3VHQManifestLister(content_dict)
        else:
            lister = VOSVHQManifestLister(content_dict)
        TreeWalker.walk(dlfile, [lister])
        return json.dumps(content_dict, indent=4, sort_keys=True)
