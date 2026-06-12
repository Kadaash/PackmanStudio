import copy
import json
import tarfile
from json import JSONDecodeError

from packmancli.basecommand import BaseCommand
from packmancli.merge import MergeCommand
from packmanlib.io import ArchiveBuilder, ArchiveWriter
from packmanlib.node import BundleInfo, ChangesetData, Manifest, Changeset, Archive
from packmanlib.vosconstants import MANIFEST_FILE, OPTIM_DIR, POSSIBLE_CRT_DIRS, CONTROL_DIR, TGZ_EXT, TAR_EXT, CMS_EXT, \
    VOS3_FILE_SIGNATURES_DIR

COMMAND = 'build'


class BuildCommand(BaseCommand):
    @staticmethod
    def __vos3_recursive_build_filter(archive, path):
        # exclude any signature
        if path.is_file() and path.suffix == CMS_EXT:
            return False
        return True

    @staticmethod
    def __recursive_build_filter(archive, path):
        # package is last level so include everything
        if archive.is_package():
            return True
        # exclude any signature
        if archive.is_signature():
            return False
        if path.is_dir():
            # exclude 0.optim directory
            if path.name == OPTIM_DIR:
                return False
            # control and crt dirs are kept
            if path.name == CONTROL_DIR or path.name in POSSIBLE_CRT_DIRS:
                return True
            # we have directory within dlfile or bundle
            # build respectively a bundle and package archives from it
            child_archive = archive.new_archive_child()
            # determine extension depending on platform
            ext = TGZ_EXT
            if child_archive.is_package() and not child_archive.get_platform().package_compressed:
                ext = TAR_EXT
            filter_path = BuildCommand.__recursive_build_filter
            if child_archive.is_package():
                filter_path = None
            arch_name = path.name + ext
            Archive.setup_archive(child_archive, arch_name)
            ArchiveBuilder.build_from_dircontent(child_archive, arch_name, path, filter_path=filter_path)
            Archive.setup_archive(child_archive, arch_name)
            archive.add_child(child_archive)
            return False
        return True

    @staticmethod
    def __get_input_manifest(dlfile):
        if MANIFEST_FILE not in dlfile.children:
            print(f"Error: '{MANIFEST_FILE}' is missing (hint: did you forget '-r' ?)")
            return None
        try:
            input_manifest = json.loads(dlfile.children[MANIFEST_FILE].file_content.get_value().decode())
        except JSONDecodeError as e:
            print(f"Error: json decode error in '{MANIFEST_FILE}':\n{e}")
            return None
        for field in ['name', 'version', 'user', 'packages']:
            if field not in input_manifest:
                print(f"Error: field '{field}' is missing in '{MANIFEST_FILE}'")
                return None
        if not isinstance(input_manifest['packages'], list):
            print(f"Error: 'packages' is not iterable in '{MANIFEST_FILE}'")
            return None
        for package in input_manifest['packages']:
            for field in ['name', 'type']:
                if field not in package:
                    print(f"Error: field '{field}' is missing in 'packages' of '{MANIFEST_FILE}'")
                    return None
            if package['name'] == VOS3_FILE_SIGNATURES_DIR:
                print(f"Error: '{package['name']}' is reserved and can not be used as package name")
        # remove node
        dlfile.children[MANIFEST_FILE].unlink()
        return input_manifest

    @staticmethod
    def __vos3_build_bundle(dlfile):
        platform = dlfile.get_platform()
        input_mft_dict = BuildCommand.__get_input_manifest(dlfile)
        if not input_mft_dict:
            return False
        dirname_set = set()
        for child in dlfile.children.values():
            if not child.is_manifest() and not child.is_signature():
                if child.tarinfo.type == tarfile.DIRTYPE:
                    dirname_set.add(child.name)
                else:
                    print(f"Error: unknown file '{child.name}'")
                    return False
        pkgname_set = set([p['name'] for p in input_mft_dict['packages']])
        diff = dirname_set ^ pkgname_set
        diff.discard(VOS3_FILE_SIGNATURES_DIR)
        if diff:
            print(f"Error: packages and directory do not match for {list(diff)}")
            return False

        csd_node = ChangesetData.create(platform, input_mft_dict['name'])
        dlfile.add_child(csd_node)
        inf_node = BundleInfo.create(platform, input_mft_dict['name'])
        dlfile.add_child(inf_node)
        # moving file_signatures dir to inf node
        if VOS3_FILE_SIGNATURES_DIR in dlfile.children:
            dlfile.children[VOS3_FILE_SIGNATURES_DIR].move(inf_node)

        # create manifest node
        mft_node = Manifest.create()
        mft_node.dict.update(input_mft_dict)
        mft_node.update_with_defaults()
        inf_node.add_child(mft_node)

        # create changeset node
        cs_node = Changeset.create()
        cs_node.update_with_defaults()
        inf_node.add_child(cs_node)

        for package in input_mft_dict['packages']:
            name = package['name']
            # move package directory to csd
            dlfile.children[name].move(csd_node)

        # update json file content from dictionary
        mft_node.set_jsoncontent_from_dict()
        cs_node.set_jsoncontent_from_dict()
        return True

    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='build archive from directory content')
        self.parser_add_signer(parser, required=False)
        self.parser_add_platform(parser)
        self.parser_add_type_group(parser, output=True)
        self.parser_add_input_dir(parser)
        self.parser_add_recurse(parser)
        self.parser_add_vhq_manifest_info(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Build dlfile"
        description = (f"{self.program_name} {COMMAND} -t vos2 -i input_dir -d dl.file.tgz\n"
                       f"{self.program_name} {COMMAND} -t vos3 -i input_dir -d dl.file.tar")
        return title, description

    @staticmethod
    def do_single_build(archive, name, inputdir, filter_path=None):
        platform = archive.get_platform()
        ArchiveBuilder.build_from_dircontent(archive, name, inputdir, filter_path=filter_path)
        if archive.is_upfile():
            return True
        # perform additional build step for vos3
        if platform.is_vos3():
            if not BuildCommand.__vos3_build_bundle(archive):
                print(f"Error: failed to build '{inputdir}'")
                return False
        return True

    def run(self, args) -> int:
        arch_path = self.get_archive_path(args)
        archive = self.get_archive(args)
        platform = archive.get_platform()
        if not self.check_output(arch_path, args):
            return 1
        if not self.check_input(args.inputdir, args, is_dir=True):
            return 1
        if not self.check_signer(archive, args):
            return 1
        self.set_signer(archive, args)

        # setup recursive building according to flag
        filter_path = None
        if args.recurse:
            filter_path = BuildCommand.__recursive_build_filter
            if platform.is_vos3():
                filter_path = BuildCommand.__vos3_recursive_build_filter
                # for vos3, recursive means that there is a list of bundle dirs, add all bundle dirs
                all_bundle_dirs = []
                for inputdir in args.inputdir:
                    for bundledir in inputdir.iterdir():
                        if bundledir.is_dir():
                            all_bundle_dirs.append(bundledir)
                args.inputdir = all_bundle_dirs

        # create as many archives as input dirs
        print(f"Building archive '{arch_path.name}'")
        archives = []
        for inputdir in args.inputdir:
            current_archive = copy.deepcopy(archive)
            if not BuildCommand.do_single_build(current_archive, arch_path.name, inputdir, filter_path=filter_path):
                return 1
            archives.append(current_archive)
        # then merge them all together
        if not MergeCommand.do_merge(archive, archives):
            return 1

        print(f"Writing archive '{arch_path.name}'")
        ArchiveWriter.write_file(archive, arch_path)

        if not platform.vfi_nocheck:
            report = archive.report.update()
            report.print_issues()
            if report.get_errors():
                # remove output on error
                arch_path.unlink()
                return 1
        return 0
