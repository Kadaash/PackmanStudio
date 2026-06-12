import json
from collections import OrderedDict
from json import JSONDecodeError
from pathlib import Path
from zipfile import ZipFile

from packmancli.basecommand import BaseCommand
from packmancli.build import BuildCommand
from packmanlib.io import ArchiveReader, ArchiveWriter
from packmanlib.node import Dlfile
from packmanlib.utils import make_temp_directory
from packmanlib.vosconstants import MANIFEST_FILE

COMMAND = 'cpapp_convert'

SPONSORA_ID = '010245'  # usr1, usr2, usr3
SPONSORB_ID = '090319'  # usr2, usr3
SPONSORC_ID = '098765'  # usr1, usr2, usr3

DEFAULT_SPONSOR_LIST = [ SPONSORA_ID, SPONSORB_ID, SPONSORC_ID ]

CPAPP_TYPE_PRODUCTION = 'prod'
CPAPP_TYPE_APPDEV = 'appdev'
CPAPP_TYPES = [CPAPP_TYPE_PRODUCTION, CPAPP_TYPE_APPDEV]

class CPAppConvertCommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='convert unsigned cp app zip file to dlfile')
        self.parser_add_platform(parser, '3')
        self.parser_add_signer(parser, required=False)
        parser.add_argument('--cpapp_type', type=str, choices=CPAPP_TYPES, default=CPAPP_TYPE_PRODUCTION,
                            help=f'cpapp type')
        parser.add_argument('--target_sponsors', nargs='+', default=DEFAULT_SPONSOR_LIST, action='extend', help='target sponsors')
        self.parser_add_type_group(parser, allowed='dz')
        self.parser_add_ouput(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Convert CP application"
        description = (f'{self.program_name} {COMMAND} -t vos3 -s dev -z cpapp-123345678.zip -o dl.dlfile.tar\n'
                       f'{self.program_name} {COMMAND} -t vos3 -s dev --cpapp_type appdev -d dl.cpapp_prod.tar -o dl.cpapp_appdev.tar\n')
        return title, description

    def _build_from_zip(self, archive, zip_path, out_arch_path):
        with ZipFile(zip_path) as zipin:
            member_list = zipin.namelist()
            manifests = []
            for m in member_list:
                # cp manifest file is *.mft at root of zip
                if '/' not in m and m.endswith('.mft'):
                    manifests.append(m)
            if len(manifests) == 0:
                print(f"Error: '{zip_path}' does not contain any cp app manifest")
                return False
            elif len(manifests) > 1:
                print(f"Error: '{zip_path}' contains more than one cp app manifest")
                return False
            mft = Path(manifests[0])
            cpapp_name = mft.stem
            # at least one entry should start with cp app name with some content
            cpapp_content_list = []
            for m in member_list:
                if m.startswith(cpapp_name + '/'):
                    cpapp_content_list.append(m)
            if not cpapp_content_list:
                print(f"Error: found manifest '{mft}' but no corresponding directory entry for '{cpapp_name}'")
                return False

            with make_temp_directory() as tmp_dir_path:
                tmp_dir_path = Path(tmp_dir_path)
                bundle_dir = tmp_dir_path / cpapp_name
                bundle_dir.mkdir()
                pkg_dir = bundle_dir / 'cpapp'
                pkg_dir.mkdir()
                cpapps_dir = pkg_dir / 'cpapps'
                cpapps_dir.mkdir()
                cp_dir = cpapps_dir / 'cp'
                # extract manifest to cp dir
                zipin.extract(str(mft), cp_dir)
                # extract all content of cp app to cp dir
                zipin.extractall(cp_dir, cpapp_content_list)
                # parse cp manifest file
                mft_file = cp_dir / mft
                try:
                    mft_content = json.loads(mft_file.read_text())
                except JSONDecodeError as error:
                    print(f"Error: could not parse '{mft}':")
                    print(str(error))
                    return False
                if 'application' not in mft_content:
                    print(f"Error: could not find 'application' in '{mft}'")
                    return 1
                if 'id' not in mft_content['application']:
                    print(f"Error: could not find 'application/id' in '{mft}'")
                    return 1
                if 'version' not in mft_content['application']:
                    print(f"Error: could not find 'application/version' in '{mft}'")
                    return 1
                if mft_content['application']['id'] != cpapp_name:
                    print(f"Error: 'application/id' does not match filename '{mft}'")
                    return False

                # create bundle manifest
                manifest_dict = OrderedDict({
                    'name': mft_content['application']['id'],
                    'version': mft_content['application']['version'],
                    'user': 'sys_cp',
                    'requires': [],
                    'packages': [
                        {
                            'name': 'cpapp',
                            'type': 'cpapp_ro',
                        }
                    ],
                    'signers': ''
                })
                with (bundle_dir / MANIFEST_FILE).open('w') as fp:
                    json.dump(manifest_dict, fp, indent=2)
                # build archive
                print(f"Building archive '{out_arch_path.name}'")
                if not BuildCommand.do_single_build(archive, out_arch_path.name, bundle_dir):
                    return False
        return True

    def _finalize_to_cppapp_type(self, args, dlfile):
            # find inf node
            inf_node = None
            for node in dlfile.children.values():
                if node.is_inf():
                    # check there is only one
                    if inf_node:
                        print(f"Error: found multiple bundles")
                        return False
                    inf_node = node
            manifest_node = inf_node.manifest_node
            d = manifest_node.dict
            # minimal check it is a cpapp
            if len(d['packages']) != 1:
                print(f"Error: more than one package found for cpapp")
                return False
            if not d['packages'][0]['type'] in ['cpapp_ro', 'share_all_versioned_data']:
                print(f"Error: bundle provided is not a cp app, package type '{d['packages'][0]['type']}' found")
                return False
            d['requires'] = [ {
                'sponsors': args.target_sponsors
            } ]
            if args.cpapp_type == CPAPP_TYPE_PRODUCTION:
                d['user'] = 'sys_cp'
                d['packages'][0]['type'] = 'cpapp_ro'
                d['packages'][0]['group'] = 'share'
                d['signers'] = ['SYSALL', 'CP']
            elif args.cpapp_type == CPAPP_TYPE_APPDEV:
                d['user'] = 'usr1'
                d['packages'][0]['type'] = 'share_all_versioned_data'
                d['packages'][0]['group'] = 'share'
                d['signers'] = ['SPONSOR']
            manifest_node.set_jsoncontent_from_dict()
            return True

    def run(self, args) -> int:
        platform = BaseCommand.get_platform(args)
        in_arch_path = self.get_archive_path(args)
        if not self.check_input(in_arch_path, args):
            return 1
        out_dlfile = Dlfile(platform)
        out_arch_path = args.output
        if not self.check_output(out_arch_path, args):
            return 1
        if not self.check_signer(out_dlfile, args):
            return 1
        # either zip file or dlfile, not both
        if args.dlfile and args.zipfile:
            print(f"Error: either zipfile or dlfile must be used, not both")
            return 1

        if args.zipfile:
            print(f"Converting from zip")
            # from zip file
            if not self._build_from_zip(out_dlfile, in_arch_path, out_arch_path):
                return 1
        elif args.dlfile:
            print(f"Reading archive")
            ArchiveReader.read_file(out_dlfile, in_arch_path)
            # from dlfile file
            if not platform.vfi_nocheck:
                report = out_dlfile.report.update()
                if report.get_errors():
                    report.print_issues()
                    print(f"Error: aborting, found invalid input archive")
                    return 1

        self.set_signer(out_dlfile, args)
        # from here we have cpapp dlfile in 'out_dlfile'
        # perform adaptation to cpapp_type
        if not self._finalize_to_cppapp_type(args, out_dlfile):
            return 1

        print(f"Writing archive '{out_arch_path.name}'")
        ArchiveWriter.write_file(out_dlfile, out_arch_path)

        if not platform.vfi_nocheck:
            report = out_dlfile.report.update()
            report.print_issues()
            if report.get_errors():
                # remove output on error
                out_arch_path.unlink()
                return 1
        return 0
