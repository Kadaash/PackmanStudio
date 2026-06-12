from packmancli.basecommand import BaseCommand
from packmancli.filters import ArchiveFilter
from packmancli.list.listing_dependency import DependencyListing
from packmancli.list.listing_security import SecurityListing
from packmancli.list.listing_similarity import SimilarityListing
from packmancli.list.listing_target import TargetListing
from packmanlib.io import ArchiveReader
from packmanlib.listing import Listing
from packmanlib.platform import PLATFORM_VOS1, PLATFORM_VOS2, PLATFORM_VOS3
from packmanlib.signers.signerfactory import SIGNER_TYPE_DEV
from packmanlib.treeaction import TreeAction

COMMAND = 'list'

LISTING_REPORT_CONTENT = "content"
LISTING_REPORT_SECURITY = "security"
LISTING_REPORT_DEPENDENCY = "dependency"
LISTING_REPORT_TARGET = "target"
LISTING_REPORT_SIMILARITY = "similarity"
LISTING_REPORTS_BY_PLATFORM = {
    PLATFORM_VOS1 : {LISTING_REPORT_CONTENT},
    PLATFORM_VOS2 : {LISTING_REPORT_CONTENT},
    PLATFORM_VOS3 : {LISTING_REPORT_CONTENT, LISTING_REPORT_SECURITY, LISTING_REPORT_DEPENDENCY, LISTING_REPORT_TARGET, LISTING_REPORT_SIMILARITY}
}
LISTING_REPORTS = set.union(*LISTING_REPORTS_BY_PLATFORM.values())
LISTING_REPORTS_FILTERS_ALLOWED = [ LISTING_REPORT_SECURITY, LISTING_REPORT_DEPENDENCY, LISTING_REPORT_TARGET ]

class ListCommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='list content of archive')
        parser.add_argument('--report_type', type=str, choices=LISTING_REPORTS, default=LISTING_REPORT_CONTENT,
                            help=f'report type: '
                                 f'vos1:{LISTING_REPORTS_BY_PLATFORM[PLATFORM_VOS1]} '
                                 f'vos2:{LISTING_REPORTS_BY_PLATFORM[PLATFORM_VOS2]} '
                                 f'vos3:{LISTING_REPORTS_BY_PLATFORM[PLATFORM_VOS3]} ')
        self.parser_add_recurse(parser)
        self.parser_add_platform(parser)
        self.parser_add_type_group(parser)
        self.parser_add_bundle_filter(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "List content of 'dlfile.tgz"
        description = (f"{self.program_name} {COMMAND} -t vos2 -d dlfile.tgz\n"
                       f"{self.program_name} {COMMAND} -t vos3 -d dl.file.tar")
        return title, description

    def run(self, args) -> int:
        arch_path = self.get_archive_path(args)
        archive = self.get_archive(args)
        platform = archive.get_platform()
        if not self.check_input(arch_path, args):
            return 1
        if args.report_type not in LISTING_REPORTS_BY_PLATFORM[platform.name]:
            print(f"Error: report type '{args.report_type}' not available for '{platform.name}'")
            return 1

        ArchiveReader.read_file(archive, arch_path)
        nodes = [ archive ]
        if not args.recurse:
            max_depth = 1
        else:
            max_depth = -1
            if args.report_type in LISTING_REPORTS_FILTERS_ALLOWED:
                filter = ArchiveFilter(args)
                nodes = filter.get_filtered_nodes(archive)
        if args.report_type == LISTING_REPORT_CONTENT:
            out_list = Listing.create_pretty_text(nodes, max_depth=max_depth)
        elif args.report_type == LISTING_REPORT_SECURITY:
            out_list = SecurityListing.list(nodes, max_depth=max_depth)
        elif args.report_type == LISTING_REPORT_DEPENDENCY:
            out_list = DependencyListing.list(nodes, max_depth=max_depth)
        elif args.report_type == LISTING_REPORT_TARGET:
            # use dev signer to allow modifications
            archive.set_signer(SIGNER_TYPE_DEV)
            # update owner/permission on all csd entries
            TreeAction.force_owner_permissions(archive)
            out_list = TargetListing.list(nodes, max_depth=max_depth)
        elif args.report_type == LISTING_REPORT_SIMILARITY:
            out_list = SimilarityListing.list(nodes, max_depth=max_depth)
        else:
            return 1
        print(out_list)
        return 0

