import argparse
import json
import re
from pathlib import Path

from packmancli.basecommand import BaseCommand
from packmancli.build import BuildCommand
from packmanlib.io import ArchiveWriter
from packmanlib.node import Dlfile
from packmanlib.utils import make_temp_directory
from packmanlib.vosconstants import MANIFEST_FILE

COMMAND = 'sponsor_change_create'


def sponsor_regex_type(arg_value, pat=re.compile(r"^[0-9]{6}$")):
    if not pat.match(arg_value):
        raise argparse.ArgumentTypeError("invalid sponsor value")
    return arg_value


class SponsorChangeCreateCommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='create a sponsor change dlfile')
        self.parser_add_signer(parser, required=False)
        parser.add_argument('--current_sponsor', type=sponsor_regex_type, required=True, help='current sponsor ID')
        parser.add_argument('--new_sponsor', type=sponsor_regex_type, help='new sponsor ID')
        parser.add_argument('--replayable', action='store_true', help='make replayable (test sponsors only)')
        parser.add_argument('--serial_numbers', nargs='+', type=str, required=True, action='extend', 
                            help='serial numbers or serial number regular expressions')
        self.parser_add_platform(parser, '3')
        self.parser_add_ouput(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Create a sponsor change into 'dl.dlfile.tar'"
        description = f'{self.program_name} {COMMAND} -t vos3 -s dev --current_sponsor 123456 --serial_numbers "123-456-789" -o dl.dlfile.tar'
        return title, description

    def run(self, args) -> int:
        platform = BaseCommand.get_platform(args)
        archive = Dlfile(platform)
        arch_path = args.output
        if not self.check_output(arch_path, args):
            return 1
        if not self.check_signer(archive, args):
            return 1

        manifest_dict = {
            'name': 'sponsor_change',
            'version': '1.0.0',
            'user': 'usr1',
            'sponsor_change': {
                "current_sponsor": args.current_sponsor,
            },
            'target': {
                'include':
                    {
                        'serial_numbers': []
                    }
            },
            'packages': [],
            'signers': ['SPONSOR']
        }
        if args.replayable:
            manifest_dict['sponsor_change']['replayable'] = True
        if args.new_sponsor:
            manifest_dict['sponsor_change']['new_sponsor'] = args.new_sponsor
        for sn in args.serial_numbers:
            manifest_dict['target']['include']['serial_numbers'].append(sn)

        with make_temp_directory() as tmp_dir_path:
            tmp_dir_path = Path(tmp_dir_path)
            bundle_dir = tmp_dir_path / "sponsor_change"
            bundle_dir.mkdir()
            with (bundle_dir / MANIFEST_FILE).open('w') as fp:
                json.dump(manifest_dict, fp, indent=2)
            print(f"Building archive '{arch_path.name}'")
            if not BuildCommand.do_single_build(archive, arch_path.name, bundle_dir):
                return 1

        self.set_signer(archive, args)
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
