from packmancli.basecommand import BaseCommand
from packmanlib.db import VOS3DB
from packmanlib.io import ArchiveReader
from packmanlib.node import Dlfile
from packmanlib.platform import Platform

COMMAND = 'db_add'


class DBAddCommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='add dlfile bundles to database')
        parser.add_argument('--force_register', action='store_true', help='force registration')
        self.parser_add_platform(parser)
        self.parser_add_type_group(parser, multiple=True, allowed='d')
        return parser

    def get_example(self) -> (str, str):
        title = "Add bundles to database"
        description = f"{self.program_name} {COMMAND} -t vos3 -d dl.file.tar"
        return title, description

    @staticmethod
    def do_db_register(arch_path, platform, force):
        dlfile = Dlfile( platform )
        print(f"Registering from '{arch_path.name}'")
        ArchiveReader.read_file(dlfile, arch_path)
        # validation on input archives
        if not platform.vfi_nocheck:
            report = dlfile.report.update()
            if report.get_errors():
                report.print_issues()
                print(f"Error: aborting, found invalid input archive")
                return None
        return VOS3DB.register(dlfile, force)

    def run(self, args) -> int:
        print(f"Warning: the '{COMMAND}' command is experimental")
        arch_path = self.get_archive_path(args)
        platform = BaseCommand.get_platform(args)
        if not platform.is_vos3():
            print(f"Error: platform '{platform.name}' is not supported for this operation")
            return 1

        for arch_path in args.dlfile:
            if not DBAddCommand.do_db_register(arch_path, platform, args.force_register):
                return 1
        return 0
