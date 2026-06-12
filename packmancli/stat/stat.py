import hashlib
from packmancli.basecommand import BaseCommand
from packmanlib.asn1.cmssignature import CmsSignature
from packmanlib.io import ArchiveReader
from packmanlib.vosconstants import MANIFEST_FILE
from packmanlib.treewalk import TreeWalker, Observer

COMMAND = 'stat'

PROP_NAME = "name"
PROP_ARCHIVE_TYPE = "archive_type"
PROP_PLATFORM = "platform"
PROP_SIZE = "size"
PROP_SHA256 = "hash_sha256"
PROP_BUNDLE_COUNT = "bundle_count"
PROP_UPFILE_COUNT = "upfile_count"
PROP_SPONSORID = "sponsor_id"

PROPERTIES_ORDER = [
    PROP_NAME,
    PROP_ARCHIVE_TYPE,
    PROP_PLATFORM,
    PROP_SIZE,
    PROP_SHA256,
    PROP_BUNDLE_COUNT,
    PROP_UPFILE_COUNT,
    PROP_SPONSORID,
]


class StatExtractor(Observer):
    def __init__(self):
        self.properties = {
            PROP_BUNDLE_COUNT: 0,
            PROP_UPFILE_COUNT: 0,
            PROP_SPONSORID: "None",
        }

    def get_properties(self):
        return self.properties

    def found_node_cb(self, node):
        platform = node.get_platform()
        if platform.is_vos3() and self.properties[PROP_SPONSORID] == "None":
            if node.is_signature() and node.name in node.get_platform().get_signature_names(MANIFEST_FILE):
                cmsinfo = CmsSignature()
                cmsinfo.parse(node.file_content.get_value())
                if cmsinfo.is_sponsor():
                    self.properties[PROP_SPONSORID] = cmsinfo.get_sponsorid()

    def found_bundle_cb(self, bundle):
        self.properties[PROP_BUNDLE_COUNT] += 1

    def found_upfile_cb(self, upfile):
        self.properties[PROP_UPFILE_COUNT] += 1

    def found_inf_cb(self, inf):
        self.properties[PROP_BUNDLE_COUNT] += 1

class StatCommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='general information on an archive')
        self.parser_add_platform(parser)
        self.parser_add_type_group(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Output information on dlfile"
        description = (f"{self.program_name} {COMMAND} -t vos2 -d dlfile.tgz\n"
                       f"{self.program_name} {COMMAND} -t vos3 -d dl.file.tar")
        return title, description

    def run(self, args) -> int:
        arch_path = self.get_archive_path(args)
        archive = self.get_archive(args)
        if not self.check_input(arch_path, args):
            return 1
        ArchiveReader.read_file(archive, arch_path)

        # validate first
        if not archive.get_platform().vfi_nocheck:
            report = archive.report.update()
            if report.get_errors():
                print(f"Error: file does not pass validation, please fix it first")
                report.print_issues()
                return 1

        stat_extractor = StatExtractor()
        TreeWalker.walk(archive, [stat_extractor])

        properties = stat_extractor.get_properties()
        properties[PROP_NAME] = archive.name
        properties[PROP_PLATFORM] = archive.get_platform().name
        properties[PROP_SIZE] = arch_path.stat().st_size
        # compute sha256, equivalent output to sha256sum command output
        properties[PROP_SHA256] = hashlib.sha256(arch_path.read_bytes()).hexdigest()
        properties[PROP_ARCHIVE_TYPE] = archive.get_type_str()

        for k in PROPERTIES_ORDER:
            print(f"{k} = {properties[k]}")

        return 0

