import shutil
from pathlib import Path

from packmancli.basecommand import BaseCommand
from packmancli.build import BuildCommand
from packmanlib.io import ArchiveWriter
from packmanlib.node import UPfile
from packmanlib.utils import make_temp_directory
from packmanlib.vosconstants import UP_TYPE_UVRK

COMMAND = 'uvrk_build'


class UVRKBuildCommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='build unified VRK packaging archive')
        self.parser_add_platform(parser, '3')
        self.parser_add_input_file(parser, multiple=True)
        self.parser_add_ouput(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Unified VRK packaging into 'file.uvrk.tar'"
        description = f"{self.program_name} {COMMAND} -t vos3 -i payload_123-456-789.vrk2.json -o file.uvrk.tar"
        return title, description

    def run(self, args) -> int:
        platform = BaseCommand.get_platform(args)
        if not self.check_output(args.output, args):
            return 1
        if not self.check_input(args.inputfile, args):
            return 1
        expected_ending = UPfile.build_ending(UP_TYPE_UVRK)
        if not args.output.name.endswith(expected_ending):
            print(f"Error: '{args.output.name}' is not ending with {expected_ending}")
            return 1

        archive = UPfile.create_upfile(platform, args.output.name[:-len(expected_ending)], UP_TYPE_UVRK)
        with make_temp_directory() as tmp_dir_path:
            tmp_dir_path = Path(tmp_dir_path)
            for file in args.inputfile:
                shutil.copy(file, tmp_dir_path / file.name)
            print(f"Building archive '{args.output.name}'")
            if not BuildCommand.do_single_build(archive, args.output.name, tmp_dir_path):
                return 1

        print(f"Writing archive '{args.output.name}'")
        ArchiveWriter.write_file(archive, args.output)

        if not platform.vfi_nocheck:
            report = archive.report.update()
            report.print_issues()
            if report.get_errors():
                # remove output on error
                args.output.unlink()
                return 1
        return 0
