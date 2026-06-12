import io
import shutil

from packmancli.basecommand import BaseCommand
from pathlib import Path
from packmanlib.io import ArchiveReader, ArchiveWriter
from packmanlib.treeaction import TreeAction

COMMAND = 'post_signingportal'


class PostSigningPortalCommand(BaseCommand):
    @staticmethod
    def do_command(archive, fileobj, output_filename=None):
        blacklists_re = f"OS.pre-inst.*tgz/pre-inst.*tgz/.*_blacklist"
        blacklists = archive.find_re(blacklists_re)
        if not blacklists:
            print(f"Blacklists was not found at '{blacklists_re}'")
        else:
            # optimization for optim dir is on by default, 0.optim will be created
            print("Adding '0.optim' directory")
        if not output_filename:
            output_filename = archive.name
        print(f"Writing archive '{output_filename}'")
        TreeAction.fix_all(archive)
        ArchiveWriter.write_fileobj(archive, fileobj)

    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description="postprocess dlfile after Signing Portal or Package Manager")
        parser.add_argument('-d', '--dlfile', type=Path, help='dlfile path', required=True)
        self.parser_add_platform(parser)
        self.parser_add_ouput(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Postprocess dlfile after Signing Portal or Package Manager"
        description = f"{self.program_name} {COMMAND} -t vos2 -d dlfile.tgz -o output.tgz"
        return title, description

    def run(self, args) -> int:
        arch_path = self.get_archive_path(args)
        archive = self.get_archive(args)
        if not self.check_input(arch_path, args):
            return 1
        if not self.check_output(args.output, args):
            return 1
        ArchiveReader.read_file(archive, arch_path)
        fileobj = io.BufferedRandom(io.BytesIO())
        PostSigningPortalCommand.do_command(archive, fileobj, output_filename=args.output.name)
        fileobj.seek(0)
        with Path(args.output).open("wb") as dst_fileobj:
            shutil.copyfileobj(fileobj, dst_fileobj)
        return 0
