import json
import shutil

from packmancli.basecommand import BaseCommand
from packmanlib.io import ArchiveReader, ArchiveExtractor
from packmanlib.signers.signerfactory import SIGNER_TYPE_DEV, SIGNER_TYPE_NO
from packmanlib.vosconstants import CHANGESET_FILE, CSD_EXT, INF_BASE, CSD_BASE, MANIFEST_FILE, META_BASE

COMMAND = 'extract'


class ExtractCommand(BaseCommand):
    def __vos3_strip_manifest(self, manifest_node):
        # strip non-user provided fields
        manifest_dict = manifest_node.dict
        for k in ['$schema', 'datetime', 'digest_algorithm', 'packager']:
            if k in manifest_dict:
                del manifest_dict[k]
        if 'packages' in manifest_dict:
            for pkg in manifest_dict['packages']:
                if 'contents' in pkg:
                    del pkg['contents']
        manifest_node.set_jsoncontent_from_dict()

    def __vos3_additional_processing(self, archive, strip=True):
        # use dev signer to allow modifications
        archive.set_signer(SIGNER_TYPE_DEV)
        for child in list(archive.children.values()):
            if child.is_meta() and strip:
                child.unlink()
            elif child.is_inf():
                csd_node = child.get_csd_node()
                for inf_child in list(child.children.values()):
                    if inf_child.is_manifest() and strip:
                        self.__vos3_strip_manifest(inf_child)
                    if not (inf_child.is_changeset() and strip):
                        # move content from inf into csd
                        inf_child.move(csd_node)
                # remove inf nodes
                child.unlink()
        # all is done, rename csd nodes
        for child in list(archive.children.values()):
            if child.is_csd():
                child.rename(child.name[:-len(CSD_EXT)])

    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='extract archive')
        parser.add_argument('--nostrip', dest='strip', action='store_false', help='do not strip manifest and changeset')
        self.parser_add_platform(parser)
        self.parser_add_type_group(parser)
        self.parser_add_ouput(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Extract dlfile"
        description = (f"{self.program_name} {COMMAND} -t vos2 -d dl.file.tgz -o ouputdir\n"
                       f"{self.program_name} {COMMAND} -t vos3 -d dl.file.tar -o ouputdir")
        return title, description

    def run(self, args) -> int:
        arch_path = self.get_archive_path(args)
        archive = self.get_archive(args)
        platform = archive.get_platform()
        if not self.check_input(arch_path, args):
            return 1
        if not self.check_outputdir(args.output, args):
            return 1
        print(f"Reading archive '{arch_path}'")
        ArchiveReader.read_file(archive, arch_path)
        if platform.is_vos3():
            if archive.is_dlfile() and archive.is_differential():
                print(f"Error: extracting differentials is not supported")
                return 1
            self.__vos3_additional_processing(archive, strip=args.strip)
        print(f"Extracting archive '{arch_path}' to '{args.output}'")
        ArchiveExtractor.extract_to_dir(archive, args.output)
        return 0
