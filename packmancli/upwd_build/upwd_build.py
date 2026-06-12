from datetime import datetime, timezone
import json
import re
import subprocess
from pathlib import Path
from zipfile import ZipFile
from jsonschema.validators import validator_for

from packmancli.basecommand import BaseCommand
from packmancli.build import BuildCommand
from packmanlib.io import ArchiveWriter
from packmanlib.node import UPfile
from packmanlib.signers.apkdevsigner.apkdevsigner import ApkDevSigner
from packmanlib.signers.signerfactory import SignerFactory
from packmanlib.utils import make_temp_directory
from packmanlib.vosconstants import JSON_EXT, UP_TYPE_UPWD, PWD_EXT

BATCH_PASSWORD_CHANGE_SCHEMA = Path(__file__).parent / 'batch_password_change_schema.json'

CERT_BY_ENCRYPTER_TYPE = {
    'test': Path(__file__).parent / 'VerifoneTestUPWD.crt.pem',
}
OPENSSL_COMMAND = 'openssl'

ANDROID_MANIFEST_BINARY_PATH = Path(__file__).parent / 'AndroidManifest.xml.binary'
ANDROID_MANIFEST_FILE = 'AndroidManifest.xml'

COMMAND = 'upwd_build'


class UPWDBuildCommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='build unified password packaging archive')
        # disable 'prod' till we have the official key
        parser.add_argument('-e', '--encrypter', type=Path, required=True, help="pem encryption certificate path (or 'test')")
        self.parser_add_platform(parser, '3a')
        self.parser_add_signer(parser, required=True)
        self.parser_add_input_file(parser)
        self.parser_add_ouput(parser)
        return parser

    def get_example(self) -> (str, str):
        title = "Unified password packaging"
        description = (f"{self.program_name} {COMMAND} -t vos3 -s dev -e test -i password_changes.json -o file.upwd.tar\n"
                       f"{self.program_name} {COMMAND} -t vos3 -s dev -e encryption_cert.pem -i password_changes.json -o file.upwd.tar\n"
                       f"{self.program_name} {COMMAND} -t vaos -s dev -e encryption_cert.pem -i password_changes.json -o file.zip\n"
                       f"{self.program_name} {COMMAND} -t vaos -s dev -e encryption_cert.pem -i password_changes.json -o file.apk"
                       )
        return title, description

    def _add_timestamps(self, change_list):
        utc_timestamp = datetime.now(tz=timezone.utc).timestamp()
        utc_timestamp = int(utc_timestamp)
        for _, change in change_list:
            change['timestamp'] = utc_timestamp
            utc_timestamp += 1

    def run(self, args) -> int:
        platform = BaseCommand.get_platform(args)
        if not self.check_output(args.output, args):
            return 1
        if not self.check_input(args.inputfile, args):
            return 1
        # check output allowed extensions
        if platform.is_vaos():
            possible_endings = [ '.zip', '.apk' ]
        else:
            possible_endings = [ UPfile.build_ending(UP_TYPE_UPWD) ]
        base_output_name = None
        for ending in possible_endings:
            if args.output.name.endswith(ending):
                base_output_name = args.output.name[:-len(ending)]
        if not base_output_name:
            print(f"Error: '{args.output.name}' is not ending with [{', '.join(possible_endings)}]")
            return 1
        # parse json input file
        try:
            pwd_changes = json.loads(args.inputfile.read_text())
        except json.JSONDecodeError as e:
            print(f"Error: JSON parsing error on '{args.inputfile.name}' (line {e.lineno}, col {e.colno}) :  {e.msg}")
            return 1
        # validate json input file
        if not platform.vfi_nocheck:
            schema = json.loads(BATCH_PASSWORD_CHANGE_SCHEMA.read_text())
            validator_class = validator_for(schema)
            validator = validator_class(schema)
            errors = validator.iter_errors(pwd_changes)  # get all validation errors
            for e in errors:
                path = getattr(e, 'json_path', '')
                print(f"Error: JSON schema: {path[2:]}: {e.message}")
                return 1
        # setup signer
        signer = None
        if platform.is_vaos():
            if args.signer != 'dev':
                print(f"Error: vaos signing only supports 'dev'")
                return 1
            signer = ApkDevSigner()
        else:
            signer = SignerFactory.create(platform, args.signer)
            if args.signed_users:
                signer.set_allowed_users(args.signed_users)
            if args.cms_signer:
                signer.set_cms_signer(args.cms_signer)
        # setup encrypter cert path
        if str(args.encrypter) in CERT_BY_ENCRYPTER_TYPE:
            encrypter_path = CERT_BY_ENCRYPTER_TYPE[str(args.encrypter)]
        elif not args.encrypter.is_file():
            print(f"Error: encyption certificate '{args.encrypter}' not found")
            return 1
        else:
            encrypter_path = args.encrypter
        archive = UPfile.create_upfile(platform, base_output_name, UP_TYPE_UPWD)
        with make_temp_directory() as tmp_dir_path:
            tmp_dir_path = Path(tmp_dir_path)
            # assign file name for each json file separately
            change_list = []
            for i, change in enumerate(pwd_changes['password_changes']):
                sn_target = ""
                if 'target' in change and len(change['target']) == 1 and re.match(r'[0-9]{3}-[0-9]{3}-[0-9]{3}', change['target'][0]):
                        sn_target = f"_{change['target'][0]}"
                out_path = tmp_dir_path / f"{base_output_name}_{change['name']}_{i:04}{sn_target}{PWD_EXT}"
                change_list.append( (out_path, change) )
            # sort by file name
            change_list.sort(key=lambda tup: tup[0].name)
            # add timestamps
            self._add_timestamps( change_list )
            # encrypt & sign each change
            for out_path, change in change_list:
                with out_path.with_suffix(JSON_EXT).open('w') as out_fp:
                    json.dump(change, out_fp, indent=2)
                # encrypt each file
                result = subprocess.run([OPENSSL_COMMAND, 'cms', '-encrypt',
                                         '-in', str(out_path.with_suffix(JSON_EXT)),
                                         '-recip', str(encrypter_path),
                                         '-aes-256-cbc',
                                         '-aes256-wrap',
                                         '-outform', 'der',
                                         '-keyopt', 'ecdh_kdf_md:sha512',
                                         '-out', str(out_path),
                                         ])
                if result.returncode:
                    print(f"ERROR: '{' '.join(result.args)}'")
                    print(result.stderr.decode())
                    return 1
                out_path.with_suffix(JSON_EXT).unlink()
                # sign each file (except vaos)
                if not platform.is_vaos():
                    path_to_sign = out_path
                    with path_to_sign.open("rb") as to_sign_fp:
                        for n, signame in enumerate(platform.get_signature_names(path_to_sign.name)):
                            to_sign_fp.seek(0)
                            signature_value = signer.sign_fileobj(out_path.name, to_sign_fp, "usr1", n + 1)
                            dstpath = path_to_sign.parent / signame
                            dstpath.write_bytes(signature_value)
            print(f"Building archive '{args.output.name}'")
            if not BuildCommand.do_single_build(archive, args.output.name, tmp_dir_path):
                return 1

        print(f"Writing archive '{args.output.name}'")
        if platform.is_vaos():
            # handle android case: add manifest, zip, sign
            with make_temp_directory() as tmp_dir_path:
                upwd_path = Path(tmp_dir_path) / args.output.with_suffix('.upwd.tar')
                ArchiveWriter.write_file(archive, upwd_path)
                with ZipFile(args.output, mode='w') as ziparch:
                    ziparch.write(upwd_path, arcname=upwd_path.name)
                    ziparch.write(ANDROID_MANIFEST_BINARY_PATH, arcname=ANDROID_MANIFEST_FILE)
            try:
                if signer:
                    signer.sign_file(args.output)
            except:
                # remove output on error
                args.output.unlink()
                return 1
        else:
            ArchiveWriter.write_file(archive, args.output)
            if not platform.vfi_nocheck:
                report = archive.report.update()
                report.print_issues()
                if report.get_errors():
                    # remove output on error
                    args.output.unlink()
                    return 1
        return 0
