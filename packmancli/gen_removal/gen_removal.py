from packmancli.basecommand import BaseCommand
from packmancli.filters import ArchTypeFilter, BaseRegexFilter, ArchiveFilter
from packmanlib.io import ArchiveWriter, ArchiveReader
from packmanlib.node import BundleInfo, Changeset, ChangesetData, Dlfile, Manifest

COMMAND = 'gen_removal'

REMOVE_BUNDLE_VERSION = 'bundle_version'
REMOVE_BUNDLE = 'bundle'
REMOVE_USER = 'user'

REMOVE_TYPES = [REMOVE_BUNDLE_VERSION, REMOVE_BUNDLE, REMOVE_USER]


class CheckRemovableFilter(BaseRegexFilter):
    def __init__(self):
        super().__init__()
    
    def accept(self, inf_node):
        d = inf_node.manifest_node.dict
        # remove bundles can not be removed
        if 'bundle_remove' in d:
            return False
        # sponsor change bundles can not be removed
        if 'sponsor_change' in d:
            return False
        # hook bundles can not be removed except user hooks
        for p in d['packages']:
            if 'hook' in p['type'] and p['type'] != 'user_hook':
                return False
        return True

class GenRemovalCommand(BaseCommand):

    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='generate removal bundles')
        parser.add_argument('--remove_type', choices=REMOVE_TYPES, default=REMOVE_BUNDLE_VERSION, help='type of removal bundle')
        self.parser_add_signer(parser, required=False)
        self.parser_add_platform(parser, '3')
        self.parser_add_type_group(parser, allowed='d')
        self.parser_add_ouput(parser)
        self.parser_add_bundle_filter(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Generate removal dlfile"
        description = f"{self.program_name} {COMMAND} -t vos3 -s dev -d dl.file.tar -o dl.file_remove.tar"
        return title, description

    def _add_bundle(self, dlfile, mft_dict):
        platform = dlfile.get_platform()
        csd_node = ChangesetData.create(platform, mft_dict['name'])
        inf_node = BundleInfo.create(platform, mft_dict['name'])

        mft_node = Manifest.create()
        mft_node.dict.update(mft_dict)
        mft_node.update_with_defaults()
        inf_node.add_child(mft_node)

        # create changeset node
        cs_node = Changeset.create()
        cs_node.update_with_defaults()
        inf_node.add_child(cs_node)

        dlfile.add_child(csd_node)
        dlfile.add_child(inf_node)


    def _add_removal_bundle(self, dlfile, user, inf_nodes, version = False ):
        if len(inf_nodes) == 1:
            d = inf_nodes[0].manifest_node.dict
            bundle_name = f"{d['name']}_remove"
        else:
            bundle_name = f"{user}_bundles_remove"
        bundles_value = []
        for inf_node in inf_nodes:
            d = inf_node.manifest_node.dict
            entry = {'name': d['name'] }
            if version:
                entry['version'] = d['version']
            bundles_value.append( entry )
        platform = dlfile.get_platform()
        mft_dict = {
            'software_platforms': [platform.name],
            'name': bundle_name,
            'version': '1.0.0',
            'user': user,
            'signers' : inf_nodes[0].manifest_node.dict['signers'],
            'bundle_remove': {
                'bundles' : bundles_value
            },
            'packages': []
        }
        self._add_bundle(dlfile, mft_dict)

    def _add_removal_bundle_user(self, dlfile, user, inf_nodes):
        bundle_name = f"{user}_remove"
        platform = dlfile.get_platform()
        mft_dict = {
            'software_platforms': [platform.name],
            'name': bundle_name,
            'version': '1.0.0',
            'user': user,
            'signers' : inf_nodes[0].manifest_node.dict['signers'],
            'bundle_remove': {
                'users' : [ user ]
            },
            'packages': []
        }
        self._add_bundle(dlfile, mft_dict)

    def run(self, args) -> int:
        in_arch_path = self.get_archive_path(args)
        in_dlfile = self.get_archive(args)
        platform = in_dlfile.get_platform()
        if not self.check_input(in_arch_path, args):
            return 1
        out_arch_path = args.output
        if not self.check_output(out_arch_path, args):
            return 1
        if not self.check_signer(in_dlfile, args):
            return 1
        ArchiveReader.read_file(in_dlfile, in_arch_path)
        # perform validation on input archive
        if not platform.vfi_nocheck:
            print(f"Validating archive")
            report = in_dlfile.report.update()
            if report.get_errors():
                report.print_issues()
                print(f"Error: aborting, found invalid input archive")
                return 1

        out_dlfile = Dlfile(platform)
        self.set_signer(out_dlfile, args)

        # generate removal archive
        print(f"Generating removal archive")
        filter = ArchiveFilter(args,add_arch_filters=[ArchTypeFilter(include=['inf'])],
                                    add_bundle_filters=[CheckRemovableFilter()])
        filtered_nodes = filter.get_filtered_nodes(in_dlfile)
        by_user = {}
        for inf_node in filtered_nodes:
            d = inf_node.manifest_node.dict
            if d['user'] not in by_user:
                by_user[d['user']] = []
            by_user[d['user']].append(inf_node)
        for user, inf_nodes in by_user.items():
            if args.remove_type == REMOVE_USER:
                self._add_removal_bundle_user(out_dlfile, user, inf_nodes)
            elif args.remove_type == REMOVE_BUNDLE_VERSION:
                self._add_removal_bundle(out_dlfile, user, inf_nodes, version = True)              
            elif args.remove_type == REMOVE_BUNDLE:
                self._add_removal_bundle(out_dlfile, user, inf_nodes, version = False)               

        print(f"Writing archive '{args.output.name}'")
        ArchiveWriter.write_file(out_dlfile, args.output)

        if not platform.vfi_nocheck:
            report = out_dlfile.report.update()
            report.print_issues()
            if report.get_errors():
                # remove output on error
                args.output.unlink()
                return 1
        return 0

