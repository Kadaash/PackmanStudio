import argparse
import re
from pathlib import Path

from packmancli.basecommand import BaseCommand
from packmanlib.asn1.cmssignature import CmsSignature
from packmanlib.io import ArchiveWriter, ArchiveReader
from packmanlib.node import Dlfile
from packmanlib.treediff import TreeDiffWalker, DiffDetector
from packmanlib.vosconstants import CMS_EXT, MANIFEST_FILE

COMMAND = 'sponsor_change_merge'


def sponsor_regex_type(arg_value, pat=re.compile(r"^[0-9]{6}$")):
    if not pat.match(arg_value):
        raise argparse.ArgumentTypeError("invalid sponsor value")
    return arg_value


class SponsorMergeDiffDetector(DiffDetector):
    def is_diff(self, left_node, right_node):
        # skip files in meta
        if left_node.parent and left_node.parent.is_meta():
            return False
        # structure must be same
        if left_node.get_type_str() != right_node.get_type_str():
            return True
        if left_node.tarinfo and right_node.tarinfo:
            # verify file type
            if left_node.tarinfo.type != right_node.tarinfo.type:
                return True
            if left_node.file_content and right_node.file_content:
                # content value cannot be verified on archives themselves
                if left_node.is_archive() and right_node.is_archive():
                    return False
                # compare content value
                if left_node.file_content.get_value() != right_node.file_content.get_value():
                    return True
            elif not left_node.file_content and not right_node.file_content:
                pass
            else:
                return True
        elif not left_node.tarinfo and not right_node.tarinfo:
            pass
        else:
            return True
        return False

    def left_only_is_diff(self, left_node):
        # skip dlfile
        if left_node.is_dlfile():
            return False
        return True

    def right_only_is_diff(self, right_node):
        # same as for left
        return self.left_only_is_diff(right_node)


class SponsorChangeMergeCommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='merge two signed sponsor change dlfiles')
        parser.add_argument('-i', '--inputfiles', type=Path, nargs=2, help='the two input files', required=True)
        self.parser_add_platform(parser, '3')
        self.parser_add_ouput(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Merge two sponsor change dlfiles into 'dl.dlfile.tar'"
        description = f'{self.program_name} {COMMAND} -t vos3 -i dl.signed_current.tar dl.signed_new.tar -o dl.dlfile.tar'
        return title, description

    def run(self, args) -> int:
        platform = BaseCommand.get_platform(args)
        archive0 = Dlfile(platform)
        ArchiveReader.read_file(archive0, args.inputfiles[0])
        archive1 = Dlfile(platform)
        ArchiveReader.read_file(archive1, args.inputfiles[1])
        arch_path = args.output
        if not self.check_output(arch_path, args):
            return 1

        # check that both archives have no errors
        for arch in [archive0, archive1]:
            report = arch.report.update()
            if len(report.get_errors()) > 0:
                print(f"Error: archive '{archive0.name}' has errors, please run 'validate' on it")
                return 1

        # the two files must differ only by the two signatures on manifest
        same_dl = True
        left_only, right_only, diffs = TreeDiffWalker.diff(archive0, archive1, SponsorMergeDiffDetector())
        if left_only or right_only:
            same_dl = False
        for d in diffs:
            if d[0].name not in archive1.get_platform().get_signature_names(MANIFEST_FILE):
                same_dl = False
                break
        if not same_dl or len(diffs) > 2:
            print(f"Error: the two dlfiles provided are different")
            return 1
        if len(diffs) < 2:
            print(f"Error: the two dlfiles do not provide different signatures")
            return 1
        # ensure archives are sponsor changes with new sponsor provided
        # Just verify first one as we know they are equal now
        manifest_node = diffs[0][0].signed_node
        if 'sponsor_change' not in manifest_node.dict:
            print(f"Error: the two dlfiles provided don't have sponsor change")
            return 1
        if 'new_sponsor' not in manifest_node.dict['sponsor_change']:
            print(f"Error: the two dlfiles provided don't provide 'new_sponsor' thus can not be merged")
            return 1

        # sort by name (.1.cms before .2.cms) by swapping if necessary
        if diffs[0][0].name > diffs[1][0].name:
            diffs[0], diffs[1] = diffs[1], diffs[0]

        # retrieve sponsor information
        arch1_manifest_node = diffs[0][0].signed_node
        current_sponsor = arch1_manifest_node.dict['sponsor_change']['current_sponsor']
        new_sponsor = arch1_manifest_node.dict['sponsor_change']['new_sponsor']

        # build cms information for all 4 nodes
        cms = []
        for node0, node1 in diffs:
            cms0 = CmsSignature()
            cms1 = CmsSignature()
            cms0.parse(node0.file_content.get_value())
            cms1.parse(node1.file_content.get_value())
            cms.append((cms0, cms1))

        # look for which archive is current sponsor and ensure it in slot 0
        if cms[0][0].get_sponsorid() != current_sponsor:
            if cms[0][1].get_sponsorid() != current_sponsor:
                print(f"Error: none of the two dlfiles signs for current sponsor '{current_sponsor}'")
                return 1
            else:
                # swap to have current sponsor signed in slot 0
                diffs = [(d[1], d[0]) for d in diffs]
                cms = [(c[1], c[0]) for c in cms]

        # verify that new sponsor is signed with correct sponsor
        if cms[0][1].get_sponsorid() != new_sponsor:
            print(f"Error: none of the two dlfiles signs for new sponsor '{new_sponsor}'")
            return 1

        # rename signatures in slot 1 and move them to archive in slot 0
        parent_0 = diffs[0][0].parent
        for i, d in enumerate(diffs):
            sig_node_right = d[1]
            new_name = sig_node_right.name[:-6] + f".ns{i+1}{CMS_EXT}"
            new_node = sig_node_right.copy()
            new_node.writable = True
            new_node.rename(new_name)
            parent_0.add_child(new_node)

        out_archive = parent_0.get_root_archive()
        print(f"Writing archive '{arch_path.name}'")
        ArchiveWriter.write_file(out_archive, arch_path)

        if not platform.vfi_nocheck:
            report = out_archive.report.update()
            report.print_issues()
            if report.get_errors():
                # remove output on error
                arch_path.unlink()
                return 1
        return 0
