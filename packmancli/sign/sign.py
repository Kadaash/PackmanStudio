from packmancli.basecommand import BaseCommand
from packmanlib.io import ArchiveWriter, ArchiveReader

COMMAND = 'sign'


class SignCommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='(re)sign archive')
        parser.add_argument('-r', '--resign', action='store_true', help='resign if signature already present')
        self.parser_add_signer(parser)
        self.parser_add_platform(parser)
        self.parser_add_type_group(parser)
        self.parser_add_ouput(parser)
        self.parser_add_vhq_manifest_info(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Sign dlfile"
        description = (f"{self.program_name} {COMMAND} -t vos2 -s dev -d dl.file.tgz -o dl.file_signed.tgz\n"
                       f"{self.program_name} {COMMAND} -t vos3 -s dev -d dl.file.tar -o dl.file_signed.tar")
        return title, description

    def run(self, args) -> int:
        arch_path = self.get_archive_path(args)
        archive = self.get_archive(args)
        platform = archive.get_platform()
        if not self.check_input(arch_path, args):
            return 1
        if not self.check_output(args.output, args):
            return 1
        print(f"Reading archive '{arch_path}'")
        ArchiveReader.read_file(archive, arch_path)
        self.set_signer(archive, args)

        print(f"Signing and writing archive '{args.output}'")
        ArchiveWriter.write_file(archive, args.output, force_resign=args.resign)

        if not platform.vfi_nocheck:
            report = archive.report.update()
            report.print_issues()
            if report.get_errors():
                # remove output on error
                args.output.unlink()
                return 1
        return 0

