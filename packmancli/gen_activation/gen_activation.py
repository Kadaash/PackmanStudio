import json
from pathlib import Path
import shutil

from packmancli.basecommand import BaseCommand
from packmancli.build.build import BuildCommand
from packmancli.filters import ArchTypeFilter, BaseRegexFilter, ArchiveFilter
from packmanlib.io import ArchiveWriter, ArchiveReader
from packmanlib.node import Dlfile
from packmanlib.utils import make_temp_directory
from packmanlib.vosconstants import JSON_EXT, MANIFEST_FILE

COMMAND = 'gen_activation'

class CheckActivableFilter(BaseRegexFilter):
    def __init__(self):
        super().__init__()
    
    def accept(self, inf_node):
        d = inf_node.manifest_node.dict
        # bundles with cpapp_ro package can be activated
        for p in d['packages']:
            if p['type'] == 'cpapp_ro':
                return True
        return False

class GenActivationCommand(BaseCommand):

    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='generate activation bundles')
        self.parser_add_signer(parser, required=False)
        self.parser_add_platform(parser)
        self.parser_add_type_group(parser, allowed='d')
        self.parser_add_ouput(parser)
        self.parser_add_bundle_filter(parser)
        parser.add_argument('-i', '--inputdir', type=Path, help='additional content directory path')
        return parser

    def get_example(self) -> (str, str):
        title = "Generate activation dlfile"
        description = f"{self.program_name} {COMMAND} -t vos3 -s dev -d dl.file.tar -o dl.file_activate.tar"
        return title, description

    def _add_activation_bundle(self, dlfile, inf_node, content_path):
        with make_temp_directory() as tmp_dir_path:
            tmp_dir_path = Path(tmp_dir_path)
            d = inf_node.manifest_node.dict
            platform = inf_node.get_platform()
            activation_type = ''
            # bundles with cpapp_ro package can be activated
            for p in d['packages']:
                if p['type'] == 'cpapp_ro':
                    activation_type = 'cp'
            if activation_type == 'cp':
                cpapp_id = d['name']
                bundle_name = f"{cpapp_id}_activate"
                package_name = bundle_name
                activation_dir_path = tmp_dir_path / bundle_name / package_name / 'activation' / 'cp' / cpapp_id
                activation_dir_path.mkdir(parents=True)
                activation_file_path = (activation_dir_path / cpapp_id ).with_suffix(JSON_EXT)
                activate_dict = {
                    'id': cpapp_id,
                    'active': True
                }
                with activation_file_path.open('w') as fp:
                    json.dump(activate_dict, fp, indent=2)
                # copy additional content
                if content_path:
                    for src in content_path.iterdir():                        
                        if src.is_dir():
                            shutil.copytree(src, activation_dir_path / src.name)
                        else:
                            shutil.copy(src, activation_dir_path / src.name)

            # create bundle manifest
            mft_dict = {
                'software_platforms': [platform.name],
                'name': bundle_name,
                'version': '1.0.0',
                'user': 'usr1',
                'signers' : ['SPONSOR'],
                'packages': [
                    {
                        'name': bundle_name,
                        'type': 'user_ro',
                        'group': 'usr1sys'
                    }
                ]
            }
            bundle_dir_path = tmp_dir_path / bundle_name
            with (bundle_dir_path / MANIFEST_FILE).open('w') as fp:
                json.dump(mft_dict, fp, indent=2)

            # build archive
            return BuildCommand.do_single_build(dlfile, dlfile.name, bundle_dir_path)


    def run(self, args) -> int:
        in_arch_path = self.get_archive_path(args)
        in_dlfile = self.get_archive(args)
        platform = in_dlfile.get_platform()
        if not platform.is_vos3():
            print(f"Error: platform '{platform.name}' is not supported for this operation")
            return 1
        if not self.check_input(in_arch_path, args):
            return 1
        out_arch_path = args.output
        if not self.check_output(out_arch_path, args):
            return 1
        if not self.check_signer(in_dlfile, args):
            return 1
        if args.inputdir and not args.inputdir.is_dir():
            print(f"Error: '{args.inputdir}' directory not found")
            return 1
        ArchiveReader.read_file(in_dlfile, in_arch_path)
        # perform validation on input archive
        if not platform.vfi_nocheck:
            print(f"Validating archive")
            report = in_dlfile.report.update()
            if report.get_errors():
                report.print_issues()
                print(f"Error: aborting, found invalid input archive")
                return 1

        out_dlfile = Dlfile(platform)

        # generate activation archive
        print(f"Generating activation archive")
        filter = ArchiveFilter(args, add_arch_filters=[ArchTypeFilter(include=['inf'])],
                                     add_bundle_filters=[CheckActivableFilter()])
        inf_nodes = filter.get_filtered_nodes(in_dlfile)
        if not inf_nodes:
            print(f"Error: no activable bundle found")
            return 1
        for inf_node in inf_nodes:
            if not self._add_activation_bundle(out_dlfile, inf_node, args.inputdir):
                return 1

        self.set_signer(out_dlfile, args)
        print(f"Writing archive '{args.output.name}'")
        ArchiveWriter.write_file(out_dlfile, args.output)

        if not platform.vfi_nocheck:
            report = out_dlfile.report.update()
            report.print_issues()
            if report.get_errors():
                # remove output on error
                args.output.unlink()
                return 1
        return 0

