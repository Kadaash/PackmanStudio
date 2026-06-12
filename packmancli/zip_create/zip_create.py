from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from packmancli.basecommand import BaseCommand
from packmanlib.io import ArchiveReader
from packmanlib.node import Dlfile
from packmanlib.treewalk import Observer, TreeWalker
from packmanlib.vosconstants import TAR_EXT, CMS_EXT

COMMAND = 'zip_create'


def zpath(path):
    return str(PurePosixPath(path))


class ManifestExtractor(Observer):
    def __init__(self, ziparch, prefix):
        self.ziparch = ziparch
        self.prefix = prefix

    def found_inf_cb(self, inf):
        path = Path(inf.manifest_node.get_path())
        path = self.prefix / path
        print(f"Adding '{path}'")
        self.ziparch.writestr(zpath(path), inf.manifest_node.file_content.get_value())


class ZipCreateCommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='create zip file to sign from directory')
        parser.add_argument('-p', '--prefix', type=Path, default=Path(), help="directory prefix")
        self.parser_add_platform(parser, '3')
        self.parser_add_input_dir(parser)
        self.parser_add_ouput(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Create zip file to sign"
        description = f"{self.program_name} {COMMAND} -t vos3 -i directory -o files_to_sign.zip"
        return title, description

    def run(self, args) -> int:
        platform = BaseCommand.get_platform(args)
        if not self.check_output(args.output, args):
            return 1
        if not self.check_input(args.inputdir, args, is_dir=True):
            return 1

        print(f"Looking for files to add")
        with ZipFile(args.output, mode='w') as ziparch:
            for input_dir in args.inputdir:  # type: Path
                for filepath in input_dir.rglob('*'):
                    # skip if not a file or it is a signature
                    if not filepath.is_file() or filepath.suffix == CMS_EXT:
                        continue
                    if filepath.suffix == TAR_EXT:
                        # assume tar files are archives
                        archive = Dlfile(platform)
                        ArchiveReader.read_file(archive, filepath)
                        rel_path = args.prefix / filepath.relative_to(input_dir.parent)
                        manifest_extractor = ManifestExtractor(ziparch, rel_path)
                        TreeWalker.walk(archive, [manifest_extractor])
                    else:
                        # other files just need to be added
                        rel_path = args.prefix / filepath.relative_to(input_dir.parent)
                        print(f"Adding '{rel_path}'")
                        ziparch.write(zpath(filepath), arcname=rel_path)
            print(f"Writing '{args.output}'")

        return 0
