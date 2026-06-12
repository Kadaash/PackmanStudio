import tarfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from packmancli.basecommand import BaseCommand
from packmanlib.basenode import BaseNode
from packmanlib.io import ArchiveReader, ArchiveWriter
from packmanlib.node import Dlfile, Signature
from packmanlib.signers.signerfactory import SIGNER_TYPE_NO
from packmanlib.treewalk import Observer, TreeWalker
from packmanlib.vosconstants import TAR_EXT, CMS_EXT

COMMAND = 'zip_apply'


def zpath(path):
    return str(PurePosixPath(path))


class SignatureInserter(Observer):

    def __init__(self, zipin, zip_filename, prefix):
        self.zipin = zipin
        self.zip_filename = zip_filename
        self.namelist = zipin.namelist()
        self.prefix = prefix
        self.error = False

    def error_found(self):
        return self.error

    def found_inf_cb(self, inf):
        if self.error:
            return
        fullpath = self.prefix / inf.manifest_node.get_path()
        if zpath(fullpath) not in self.namelist:
            print(f"Error: path '{fullpath}' not found in '{self.zip_filename}'")
            self.error = True
            return
        # verify files are identical
        datazip = self.zipin.read(zpath(fullpath))
        data_in_archive = inf.manifest_node.file_content.get_value()
        if data_in_archive != datazip:
            print(f"Error: content of '{fullpath}' does not match content of '{self.zip_filename}'")
            self.error = True
            return
        for sig_name in inf.get_platform().get_signature_names(fullpath.name):
            fullsigpath = self.prefix / (inf.get_path() + "/" + sig_name)
            if zpath(fullsigpath) not in self.namelist:
                print(f"Error: signature '{fullsigpath}' not found in {self.zip_filename}'")
                self.error = True
                return
            # remove existing signatures if they exist
            previous_sig_node = inf.find(sig_name)
            if previous_sig_node:
                previous_sig_node.unlink()
            print(f"Adding '{fullsigpath}'")
            datazip = self.zipin.read(zpath(fullsigpath))
            tarinfo = BaseNode.create_tarinfo(sig_name, tarfile.REGTYPE)
            signature_node = Signature(name=sig_name, tarinfo=tarinfo)
            signature_node.writable = True
            signature_node.set_content(datazip)
            inf.add_child(signature_node)


class ZipApplyCommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='apply zip file signatures')
        parser.add_argument('-p', '--prefix', type=Path, default=Path(), help="directory prefix")
        self.parser_add_platform(parser, '3')
        self.parser_add_input_dir(parser)
        self.parser_add_type_group(parser, allowed='z')
        return parser

    def get_example(self) -> (str, str):
        title = "Apply zip file signed to directory"
        description = f"{self.program_name} {COMMAND} -t vos3 -i directory -z files_signed.zip"
        return title, description

    def run(self, args) -> int:
        platform = BaseCommand.get_platform(args)
        zip_path = self.get_archive_path(args)
        if not self.check_input(zip_path, args):
            return 1
        if not self.check_input(args.inputdir, args, is_dir=True):
            return 1

        print(f"Looking for files to apply")
        with ZipFile(zip_path) as zipin:
            for input_dir in args.inputdir:
                input_dir = Path(input_dir)
                for filepath in input_dir.rglob('*'):
                    # skip if not a file or it is a signature
                    if not filepath.is_file() or filepath.suffix == CMS_EXT:
                        continue
                    inzip_path = args.prefix / filepath.relative_to(input_dir.parent)
                    if filepath.suffix == TAR_EXT:
                        # assume tar files are archives
                        archive = Dlfile(platform)
                        ArchiveReader.read_file(archive, filepath)
                        inserter = SignatureInserter(zipin, zip_path, inzip_path)
                        TreeWalker.walk(archive, [inserter])
                        if inserter.error_found():
                            return 1
                        archive.set_signer(SIGNER_TYPE_NO)
                        ArchiveWriter.write_file(archive, filepath, fix=False, force_resign=False)
                        # perform check
                        if platform.vfi_nocheck:
                            report = archive.report.update()
                            report.print_issues()
                            if report.get_errors():
                                return 1
                    else:
                        # other files just need added signatures
                        if zpath(inzip_path) not in zipin.namelist():
                            print(f"Error: path '{inzip_path}' not found in '{zip_path}'")
                            return 1
                        # verify files are identical
                        datazip = zipin.read(zpath(inzip_path))
                        dataondisk = filepath.read_bytes()
                        if dataondisk != datazip:
                            print(f"Error: content of '{filepath}' does not match content in '{zip_path}'")
                            return 1
                        # add signatures
                        for signame in platform.get_signature_names(inzip_path.name):
                            inzip_sigpath = inzip_path.parent / signame
                            if zpath(inzip_sigpath) not in zipin.namelist():
                                print(f"Error: signature '{inzip_sigpath}' not found in {zip_path}'")
                                return 1
                            print(f"Adding '{inzip_sigpath}'")
                            datazip = zipin.read(zpath(inzip_sigpath))
                            dstpath = input_dir.parent / inzip_sigpath.relative_to(args.prefix)
                            dstpath.write_bytes(datazip)
        return 0
