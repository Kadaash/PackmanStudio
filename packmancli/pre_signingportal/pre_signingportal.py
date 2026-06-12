import io
import shutil

from packmancli.basecommand import BaseCommand
from pathlib import Path
from packmanlib.io import ArchiveReader, ArchiveWriter
from packmanlib.signers.signerfactory import SIGNER_TYPE_NO
from packmanlib.vosconstants import USR_USERS

COMMAND = 'pre_signingportal'


class PreSigningPortalCommand(BaseCommand):

    @staticmethod
    def do_command(archive, fileobj, output_filename=None):
        optim_dir_node = archive.find("0.optim")
        if optim_dir_node:
            print("Removing '0.optim' directory")
            optim_dir_node.unlink()
        if not output_filename:
            output_filename = archive.name
        print(f"Writing archive '{output_filename}'")
        # disable optim dir creation
        archive.get_platform().blacklist_optim = False
        # this will allow modification of user packages but no signature will be issued
        archive.set_signer(SIGNER_TYPE_NO)
        archive.get_signer().add_supported_users(USR_USERS)
        # apply standard fixes
        ArchiveWriter.write_fileobj(archive, fileobj)

    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND,
                                       description="preprocess dlfile for Signing Portal or Package Manager")
        parser.add_argument('-d', '--dlfile', type=Path, help='dlfile path', required=True)
        self.parser_add_platform(parser)
        self.parser_add_ouput(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Preprocess dlfile for Signing Portal or Package Manager"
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
        PreSigningPortalCommand.do_command(archive, fileobj, output_filename=args.output.name)
        fileobj.seek(0)
        with Path(args.output).open("wb") as dst_fileobj:
            shutil.copyfileobj(fileobj, dst_fileobj)
        return 0

