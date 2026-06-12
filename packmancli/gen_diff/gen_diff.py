from datetime import datetime, timezone
import hashlib
import json
from jsonschema.validators import validator_for
from pathlib import Path

from packmancli.basecommand import BaseCommand
from packmancli.db_add.db_add import DBAddCommand
from packmancli.filters import ArchiveFilter
from packmanlib.diff.diff_creator import DiffCreator
from packmancli.merge.merge import MergeCommand
from packmanlib import about
from packmanlib.diff.diff_restorer import DiffRestorer
from packmanlib.io import ArchiveReader, ArchiveWriter
from packmanlib.node import Dlfile
from packmanlib.signers.signerfactory import SIGNER_TYPE_DEV, SIGNER_TYPE_NO
from packmanlib.treeinternal import TreeInternal

COMMAND = 'gen_diff'

DIFFERENTIAL_SCHEMA = Path(__file__).parent / 'differential_schema.json'


class GenDiffCommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='generate differential dlfile')
        self.parser_add_platform(parser)
        parser.add_argument('--force_register', action='store_true', help='force registration')
        parser.add_argument('--diff', type=Path, help='differential description file')
        parser.add_argument('--src', nargs='+', type=Path, action='extend', help='source dlfiles')
        parser.add_argument('--dst', nargs='+', type=Path, action='extend', help='destination dlfiles')
        self.parser_add_ouput(parser)
        self.parser_add_bundle_filter(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Generate differential dlfile"
        description = f"{self.program_name} {COMMAND} -t vos3 --src dl.source.tar --dst dl.destination.tar -o dl.differential.tar"
        return title, description

    @staticmethod
    def _db_register( arch_paths, ids, platform, force):
        for arch_path in arch_paths:
            if not arch_path.is_file():
                print(f"Error: could not find {arch_path}")
                return False
            arch_ids = DBAddCommand.do_db_register(arch_path, platform, force)
            if arch_ids is None:
                return False
            ids['bundles'].extend(arch_ids['bundles'])
            ids['upfiles'].extend(arch_ids['upfiles'])
        return True

    def update_differential(self, differential):
        update = {
            '$schema': "https://www.verifone.com/json_schemas/vos/packaging/1.0.0/differential_schema.json",
            'datetime': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'digest_algorithm': 'sha256',
            'packager': { 'name': "packman", 'version': f"{about.__version__}" },
        }        
        differential.update(update)

    def update_validate_differential(self, platform, differential):
        self.update_differential(differential)
        # validate json input file
        if not platform.vfi_nocheck:
            schema = json.loads(DIFFERENTIAL_SCHEMA.read_text())
            validator_class = validator_for(schema)
            validator = validator_class(schema)
            errors = validator.iter_errors(differential)  # get all validation errors
            for e in errors:
                path = getattr(e, 'json_path', '')
                print(f"Error: JSON schema: {path[2:]}: {e.message}")
                return False
        return True

    def get_dl_info(self, dl_path):
        return {'name': dl_path.name,
                'size': dl_path.stat().st_size,
                'digest': hashlib.sha256( dl_path.read_bytes() ).hexdigest() }

    def run(self, args) -> int:
        print(f"Warning: the '{COMMAND}' command is experimental")
        platform = BaseCommand.get_platform(args)
        if not platform.is_vos3():
            print(f"Error: platform '{platform.name}' is not supported for this operation")
            return 1
        args_error = False
        if args.diff and ( args.src or args.dst ):
            args_error = True
        if (args.src and not args.dst) or (not args.src and args.dst):
            args_error = True
        if args_error:
            print(f"Error: either use --diff or use --src together with --dst")
            return 1
        archive = Dlfile(platform)
        archive.set_signer(SIGNER_TYPE_NO)
        if not self.check_output(args.output, args):
            return 1
        arch_path = args.output
        differential = None
        if args.diff:
            # parse json
            try:
                differential = json.loads(args.diff.read_text())
            except json.JSONDecodeError as e:
                print(f"Error: JSON parsing error on '{args.diff}' (line {e.lineno}, col {e.colno}) :  {e.msg}")
                return 1
        else:
            # construct differential from dlfiles
            differential = {'source': {'dlfiles':[], 'bundles':[], 'upfiles':[]},
                            'destination': {'dlfiles':[], 'bundles':[], 'upfiles':[]} }
            if not GenDiffCommand._db_register( args.src, differential['source'], platform, args.force_register):
                return 1
            if not GenDiffCommand._db_register( args.dst, differential['destination'], platform, args.force_register):
                return 1
            for dl_path in args.src:
                differential['source']['dlfiles'].append( self.get_dl_info(dl_path) )
            for dl_path in args.dst:
                differential['destination']['dlfiles'].append( self.get_dl_info(dl_path) )
      
        # update and validate differential
        if not self.update_validate_differential( platform, differential ):
            return 1

        # create destination filter
        dst_filter = ArchiveFilter(args)

        # create list of archives
        diff_archives = []
        diff_creator = DiffCreator()
        if not diff_creator.create_diff(diff_archives, differential, dst_filter):
            return 1
        diff_creator.print_stats(short=True)
        
        # merge all resulting archives (passes filters from args)
        MergeCommand.do_merge(archive, diff_archives)
        # add differential information to root (to be added in meta in json form)
        archive.differential = differential
        TreeInternal.setup_filecontent_storage(archive, None, destroy=False)
        # do not allow modifications
        archive.set_signer( SIGNER_TYPE_NO )

        print(f"Writing archive '{arch_path.name}'")
        ArchiveWriter.write_file(archive, arch_path)

        if not platform.vfi_nocheck:
            allow_diff = False
            restore_errors = None
            if archive.is_dlfile() and archive.is_differential():
                archive, restore_errors = DiffRestorer.get_restored_copy( archive )
                allow_diff = True
            report = archive.report.update(allow_diff=allow_diff, restore_errors=restore_errors)
            report.print_issues()
            if report.get_errors():
                # remove output on error
                arch_path.unlink()
                return 1

        return 0
