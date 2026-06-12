import argparse
import shutil
import platform
from argparse import ArgumentParser
from pathlib import Path

from packmanlib.node import Dlfile, Bundle, Package, Archive, UPfile
from packmanlib.platform import MODE_ANY, PLATFORM_VAOS, PLATFORM_VOS1, PLATFORM_VOS2, PLATFORM_VOS3, Platform
from packmanlib.signers.cmsdevsigner.cmsdevsigner import CMS_SIGNERS
from packmanlib.signers.signerfactory import ACTIVE_SIGNER_TYPES, SIGNER_TYPE_NO

class BaseCommand:
    def __init__(self, program_name):
        self.program_name = program_name

    @staticmethod
    def parser_add_common(parser):
        parser.add_argument('--exectime', action='store_true', help=argparse.SUPPRESS)
        parser.add_argument('--vfi_internal', action='store_true', help=argparse.SUPPRESS)
        parser.add_argument('--vfi_nocheck', action='store_true', help=argparse.SUPPRESS)
        parser.add_argument('--vfi_noumask', action='store_true', help=argparse.SUPPRESS)
        parser.add_argument('--show_all', action='store_true', help="do not collapse issues")
        parser.add_argument('--winforce_permissions', action='store_true', help="force usrX exec permissions on windows")

    @staticmethod
    def parser_add_type_group(parser, output=False, multiple=False, exclusive=True, allowed='dbp') -> None:
        nargs, action = ('+', 'extend') if multiple else (None, 'store')
        if exclusive:
            type_group = parser.add_mutually_exclusive_group(required=True)
        else:
            type_group = parser
        if 'd' in allowed:
            type_group.add_argument('-d', '--dlfile', nargs=nargs, type=Path, action=action, help='dlfile path')
        if 'b' in allowed:
            type_group.add_argument('-b', '--bundle', nargs=nargs, type=Path, action=action, help='bundle path')
        if 'p' in allowed:
            type_group.add_argument('-p', '--package', nargs=nargs, type=Path, action=action, help='package path')
        if 'u' in allowed:
            type_group.add_argument('-u', '--upfile', nargs=nargs, type=Path, action=action, help='unified package path')
        if 'z' in allowed:
            type_group.add_argument('-z', '--zipfile', nargs=nargs, type=Path, action=action, help='zip file path')
        if output:
            parser.add_argument('-f', '--force', action='store_true', help='force overwriting')

    @staticmethod
    def parser_add_platform(parser, allowed='123') -> None:
        supported = []
        if '1' in allowed:
            supported.append( PLATFORM_VOS1 )
        if '2' in allowed:
            supported.append( PLATFORM_VOS2 )
        if '3' in allowed:
            supported.append( PLATFORM_VOS3 )
        if 'a' in allowed:
            supported.append( PLATFORM_VAOS )
        parser.add_argument('-t', '--platform', choices=supported, help='target platform', required=True)
        if PLATFORM_VOS3 in supported:
            parser.add_argument('--mode', default=MODE_ANY, choices=Platform.MODES, help='target vos3 device mode')

    @staticmethod
    def parser_add_vhq_manifest_info(parser) -> None:
        parser.add_argument('--vhq_models', default=None, nargs='+', action='extend', help="vhq manifest info 'models' list")
        parser.add_argument('--vhq_name', default=None, help="vhq manifest info 'name'")
        parser.add_argument('--vhq_tags', default=None, nargs='+', action='extend', help="vhq manifest info 'tags' list")
        parser.add_argument('--vhq_type', default=None, help="vhq manifest info 'type'")
        parser.add_argument('--vhq_version', default=None, help="vhq manifest info 'version'")

    @staticmethod
    def parser_add_input_dir(parser) -> None:
        parser.add_argument('-i', '--inputdir', type=Path, nargs='+', action='extend', help='input path', required=True)

    @staticmethod
    def parser_add_input_file(parser, multiple=False) -> None:
        nargs, action = ('+', 'extend') if multiple else (None, 'store')
        parser.add_argument('-i', '--inputfile', nargs=nargs, type=Path, action=action, help='input file', required=True)

    @staticmethod
    def parser_add_ouput(parser, dlwrap=False) -> None:
        parser.add_argument('-o', '--output', type=Path, help='output path', required=True)
        parser.add_argument('-f', '--force', action='store_true', help='force overwriting output')
        if dlwrap:
            parser.add_argument('--dlwrap', action='store_true', help='force dlfile wrapping')

    @staticmethod
    def parser_add_recurse(parser) -> None:
        parser.add_argument('-r', '--recurse', action='store_true', help="act recursively")

    @staticmethod
    def parser_add_signer(parser, required=False) -> None:
        parser.add_argument('-s', '--signer', type=str, choices=ACTIVE_SIGNER_TYPES, default=SIGNER_TYPE_NO,
                            help='signer type', required=required)
        parser.add_argument('-c', '--cms_signer', type=str, choices=CMS_SIGNERS,
                            help='cms signer name')
        parser.add_argument('--signed_users', type=str, nargs='+', action='extend', help='allowed signed users: ie. usrX, sysX, root')

    @staticmethod
    def parser_add_bundle_filter(parser) -> None:
        parser.add_argument('--include_bundle_name',        nargs='+', default=[], action='extend', help='include bundle with name (* glob) listed')
        parser.add_argument('--exclude_bundle_name',        nargs='+', default=[], action='extend', help='exclude bundle with name (* glob) listed')
        parser.add_argument('--include_bundle_user',        nargs='+', default=[], action='extend', help='include bundle with user (* glob) listed')
        parser.add_argument('--exclude_bundle_user',        nargs='+', default=[], action='extend', help='exclude bundle with user (* glob) listed')
        parser.add_argument('--include_tgt_devices',        nargs='+', default=[], action='extend', help='include bundle targeting device model listed')
        parser.add_argument('--include_tgt_dt_names',       nargs='+', default=[], action='extend', help='include bundle targeting dt_name listed')
        parser.add_argument('--include_tgt_serial_numbers', nargs='+', default=[], action='extend', help='include bundle targeting serial_number listed')
        parser.add_argument('--include_arch_type',          nargs='+', default=[], action='extend', choices=['bundle', 'upfile', 'uvrk', 'upwd'], help='include archive types listed')
        parser.add_argument('--exclude_arch_type',          nargs='+', default=[], action='extend', choices=['bundle', 'upfile', 'uvrk', 'upwd'], help='exclude archive types listed')

    @staticmethod
    def args_consolidate(args):
        # consolidate to None potentially missing args content
        for a in ['dlfile', 'bundle', 'package', 'upfile', 'zipfile']:
            if not hasattr(args, a):
                setattr(args, a, None)

    @staticmethod
    def check_signer(archive, args) -> bool:
        platform = archive.get_platform()
        if args.signed_users:
            # check user names are valid
            for user in args.signed_users:
                if not platform.user_is_valid(user):
                    print(f"Error: '{user}' is not a valid user name for platform '{platform.name}'")
                    return False
        if not platform.is_vos3():
            if args.cms_signer:
                print(f"Error: 'cms_signer' not supported for platform '{platform.name}'")
                return False
        return True

    @staticmethod
    def set_signer(archive, args) -> bool:
        if args.signer:
            archive.set_signer(args.signer)
            if args.signed_users:
                archive.get_signer().set_allowed_users(args.signed_users)
            if args.cms_signer:
                archive.get_signer().set_cms_signer(args.cms_signer)

    @staticmethod
    def check_input(paths, args, is_dir=False) -> bool:
        if not isinstance(paths, list):
            paths = [paths]
        for path in paths:
            if not path.exists():
                print(f"Error: '{str(path)}' does not exist")
                return False
            if is_dir and not path.is_dir():
                print(f"Error: '{str(path)}' is not a directory")
                return False
            if not is_dir and path.is_dir():
                print(f"Error: '{str(path)}' is not a file")
                return False
        return True

    @staticmethod
    def check_output(path, args) -> bool:
        if path.exists() and not args.force:
            print(f"Error: '{str(path)}' exists. Use -f to force overwriting.")
            return False
        return True

    @staticmethod
    def check_outputdir(path, args) -> bool:
        if not path.exists():
            if not args.force:
                print(f"Error: '{str(path)}' does not exist. Use -f to force creation.")
                return False
            else:
                path.mkdir(parents=True)
        else:
            if any(path.iterdir()):
                if not args.force:
                    print(f"Error: '{str(path)}' is not empty. Use -f to force clearing.")
                    return False
                else:
                    shutil.rmtree(path)
                    path.mkdir(parents=True)
        return True

    @staticmethod
    def check_archive_types(args, platform) -> bool:
        if platform.is_vos3():
            if args.package:
                print(f"Error: '{platform.name}' does not support package archives")
                return False
            if args.bundle:
                print(f"Error: '{platform.name}' does not support bundle archives")
                return False
        return True

    @staticmethod
    def get_archive(args) -> Archive:
        platform = BaseCommand.get_platform(args)
        BaseCommand.check_archive_types(args, platform)
        archive = None
        if args.dlfile:
            archive = Dlfile(platform)
        elif args.bundle:
            archive = Bundle(platform)
        elif args.package:
            archive = Package(platform)
        elif args.upfile:
            archive = UPfile(platform)
        return archive

    @staticmethod
    def get_archive_path(args) -> Path:
        arch_path = None
        if args.dlfile:
            arch_path = args.dlfile
        elif args.bundle:
            arch_path = args.bundle
        elif args.package:
            arch_path = args.package
        elif args.upfile:
            arch_path = args.upfile
        elif args.zipfile:
            arch_path = args.zipfile
        return arch_path

    @staticmethod
    def get_platform(args) -> Platform:
        p = Platform.get(args.platform)
        # set vos3 target mode
        if p.is_vos3():
            p.mode = args.mode
        # print special running options
        d = vars(args)
        for option in ['vfi_internal', 'vfi_nocheck', 'vfi_noumask']:
            if d[option]:
                print(f"Note: running with '--{option}'")
                setattr(p, option, d[option])
        # collapse fixed issues
        if args.show_all:
            p.collapse_fixed_issues = False
        # Windows force permissions
        if args.winforce_permissions:
            if platform.system() == 'Windows':
                p.windows_force_permissions = True
            else:
                print("Note: ignoring '--winforce_permissions'")
        # VHQ force info
        for option in ['vhq_models', 'vhq_name', 'vhq_tags', 'vhq_type', 'vhq_version']:
            if option in d:
                field = option[4:]  # remove the prefix 'vhq_'
                p.vhq_force_info[field] = d[option]
        return p

    # Each command need to override this class and provide implementation
    # of the below methods
    def add_subparser(self, subparsers) -> ArgumentParser:
        """ Add a subparser for this command.
        Subclass is expected to use subparsers.add_parser() and return the created subparser
        :param subparsers: subparsers to add subparser to
        :return: created subparser
        """
        pass

    def get_example(self) -> (str, str):
        """ Return example strings.
        Subclass is expected to return title and description strings for how to use command
        :return: tuple (title, description) as strings
        """
        pass

    def run(self, args) -> int:
        """ Perform command
        Subclass is expected to perform command
        :param args: parsed arguments from command line
        :return: exit_code value (0 is success)
        """
        pass
