from packmancli.basecommand import BaseCommand
from packmancli.filters import ArchiveFilter
from packmanlib.io import ArchiveWriter, ArchiveReader
from packmanlib.node import Dlfile, Bundle, Package, UPfile
from packmanlib.platform import PLATFORM_VOS3
from packmanlib.vosconstants import VHQ_MANIFEST_FILE

COMMAND = 'merge'


class MergeCommand(BaseCommand):

    @staticmethod
    def do_merge(merged_archive, archives, args = None):
        for archive in archives:
            if archive.is_dlfile():
                if archive.get_platform().name == PLATFORM_VOS3:
                    filter = ArchiveFilter(args)
                    children = filter.get_filtered_nodes(archive)
                else:
                    # skip VHQ manifest (vos2)
                    children = [ c for c in archive.children.values() if c.name != VHQ_MANIFEST_FILE ]
            elif merged_archive.is_dlfile() and archive.is_upfile():
                # upfile is merged by inserting it in dlfile
                children = [ archive ]
            else:
                children = list(archive.children.values())
            for child in children:
                # merging children of same name is not allowed
                if child.name in merged_archive.children:
                    print(f"Error: content conflict, '{child.name}' is present in more than one archive")
                    return False
                child.move(merged_archive)
        return True

    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='merge or filter archives')
        self.parser_add_signer(parser, required=False)
        self.parser_add_platform(parser)
        self.parser_add_type_group(parser, multiple=True, exclusive=False, allowed='dbpu')
        self.parser_add_ouput(parser, dlwrap=True)
        self.parser_add_vhq_manifest_info(parser)
        self.parser_add_bundle_filter(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Merge or filter dlfile"
        description = (f"{self.program_name} {COMMAND} -t vos2 -d dl.file1.tgz dl.file2.tgz -o dl.file_merged.tgz\n"
                       f"{self.program_name} {COMMAND} -t vos3 -d dl.file1.tar dl.file2.tar -o dl.file_merged.tar")
        return title, description

    def run(self, args) -> int:
        type_count = 0
        for arch_paths in [args.dlfile, args.upfile, args.bundle, args.package]:
            if arch_paths:
                type_count += 1
        if type_count > 1 :            
            # only case multiple types can be merged is for upfiles with dlfiles
            if not (type_count == 2 and args.dlfile and args.upfile):
                print(f"Error: input archive files are not of same type")
                return 1
        if not self.check_output(args.output, args):
            return 1
        if not self.check_input(self.get_archive_path(args), args):
            return 1
        platform = BaseCommand.get_platform(args)
        BaseCommand.check_archive_types(args, platform)
        archives = []
        if args.dlwrap:
            if not platform.is_vos3():
                print(f"Error: dlwrap can only be used on for vos3 platform")
                return 1
            merged_archive = Dlfile(platform)
        else:
            merged_archive = None
        if args.dlfile:
            merged_archive = Dlfile(platform)
            for arch_path in args.dlfile:
                archive = Dlfile(platform)
                ArchiveReader.read_file(archive, arch_path)
                archives.append(archive)
        if args.upfile:
            if not merged_archive:
                merged_archive = UPfile(platform)
            for arch_path in args.upfile:
                archive = UPfile(platform)
                ArchiveReader.read_file(archive, arch_path)
                archives.append(archive)
        if args.bundle:
            merged_archive = Bundle(platform)
            for arch_path in args.bundle:
                archive = Bundle(platform)
                ArchiveReader.read_file(archive, arch_path)
                archives.append(archive)
        if args.package:
            merged_archive = Package(platform)
            for arch_path in args.package:
                archive = Package(platform)
                ArchiveReader.read_file(archive, arch_path)
                archives.append(archive)
        # perform superficial validation on input archives
        if not platform.vfi_nocheck:
            print(f"Validating archives")
            for archive in archives:
                report = archive.report.update(max_depth=1)
                if report.get_errors():
                    report.print_issues()
                    print(f"Error: aborting, found invalid input archive")
                    return 1
        self.set_signer(merged_archive, args)
        # merge all
        print(f"Merging archives")
        if not MergeCommand.do_merge(merged_archive, archives, args):
            return 1
        print(f"Writing archive '{args.output.name}'")
        ArchiveWriter.write_file(merged_archive, args.output)

        if not platform.vfi_nocheck:
            report = merged_archive.report.update()
            report.print_issues()
            if report.get_errors():
                # remove output on error
                args.output.unlink()
                return 1
        return 0

