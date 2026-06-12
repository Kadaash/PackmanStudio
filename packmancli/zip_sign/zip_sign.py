import io
import json
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from packmancli.basecommand import BaseCommand
from packmanlib.signers.signerfactory import SignerFactory
from packmanlib.vosconstants import MANIFEST_FILE

COMMAND = 'zip_sign'


def zpath(path):
    return str(PurePosixPath(path))


class ZipSignCommand(BaseCommand):

    def __get_user_from_manifest(self, reader):
        manifest_dict = json.load(reader)
        return manifest_dict.get('user')

    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='sign content of zip file')
        self.parser_add_platform(parser, '3')
        self.parser_add_signer(parser, required=True)
        self.parser_add_type_group(parser, allowed='z')
        self.parser_add_ouput(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Sign content of zip"
        description = f"{self.program_name} {COMMAND} -t vos3 -s dev -c EMV -z files.zip -o files_signed.zip"
        return title, description

    def run(self, args) -> int:
        platform = BaseCommand.get_platform(args)
        zip_path = self.get_archive_path(args)
        if not self.check_input(zip_path, args):
            return 1
        if not self.check_output(args.output, args):
            return 1

        signer = SignerFactory.create(platform, args.signer)
        if args.signed_users:
            signer.set_allowed_users(args.signed_users)
        if args.cms_signer:
            signer.set_cms_signer(args.cms_signer)

        print(f"Signing files in '{zip_path}'")
        with ZipFile(zip_path) as zipin:
            with ZipFile(args.output, mode='w') as ziparch:
                for in_filepath in zipin.namelist():
                    inpath = Path(in_filepath)
                    print(f"Adding '{inpath}'")
                    data = zipin.read(zpath(inpath))
                    ziparch.writestr(zpath(inpath), data)
                    reader = io.BufferedReader(io.BytesIO(data))
                    user = 'SYSALL'
                    if inpath.name == MANIFEST_FILE:
                        user = self.__get_user_from_manifest(reader)
                        reader.seek(0)
                    for n, signame in enumerate(platform.get_signature_names(inpath.name)):
                        signature_value = signer.sign_fileobj(signame, reader, user, n+1)
                        dstpath = inpath.parent / signame
                        print(f"Adding '{dstpath}'")
                        ziparch.writestr(zpath(dstpath), signature_value)
            print(f"Writing '{args.output}'")
        return 0
