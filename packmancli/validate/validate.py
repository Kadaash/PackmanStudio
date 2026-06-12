from packmancli.basecommand import BaseCommand
from packmanlib.diff.diff_restorer import DiffRestorer
from packmanlib.io import ArchiveReader
from packmanlib.validation import Report

COMMAND = 'validate'


class ValidateCommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='validate content of archive')
        self.parser_add_recurse(parser)
        self.parser_add_platform(parser)
        self.parser_add_type_group(parser, allowed='dbpu')
        return parser

    def get_example(self) -> (str, str):
        title = "Validate dlfile"
        description = (f"{self.program_name} {COMMAND} -t vos2 -d dl.file.tgz\n"
                       f"{self.program_name} {COMMAND} -t vos3 -d dl.file.tar")
        return title, description

    def run(self, args) -> int:
        arch_path = self.get_archive_path(args)
        archive = self.get_archive(args)
        if not self.check_input(arch_path, args):
            return 1
        ArchiveReader.read_file(archive, arch_path)
        max_depth = -1
        if not args.recurse:
            max_depth = 1
        allow_diff = False
        restore_errors = None
        if archive.is_dlfile() and archive.is_differential():
            archive, restore_errors = DiffRestorer.get_restored_copy( archive )
            allow_diff = True
        report = archive.report.update(allow_diff=allow_diff, restore_errors=restore_errors, max_depth=max_depth)
        report.print_issues()
        return 0
