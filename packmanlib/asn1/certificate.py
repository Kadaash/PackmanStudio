import shutil
import subprocess
from pathlib import Path

from asn1crypto import x509
from asn1crypto.core import Sequence, SequenceOf, IA5String, Boolean

from packmanlib.asn1.utils import FormattedCategoryDict
from packmanlib.utils import make_temp_directory

OPENSSL_COMMAND = 'openssl'

class Strings(SequenceOf):
    _child_spec = IA5String

class Filetype(Sequence):
    _fields = [
        ( 'checkFile', Boolean ),
        ( 'userList', Strings)
    ]

class Certificate(FormattedCategoryDict):
    def __init__(self):
        self.users = []
        super().__init__()

    def parse(self, input):
        cert = x509.Certificate.load(input)
        tbs_certificate = cert['tbs_certificate'].native
        signature_value = cert['signature_value'].native
        signature = tbs_certificate['signature']
        issuer = tbs_certificate['issuer']
        subject = tbs_certificate['subject']
        subjectPKinfo = tbs_certificate['subject_public_key_info']
        extensions = tbs_certificate.get('extensions', {})
        
        self.add_category('certificate')
        self.add('version', tbs_certificate['version'])
        sn = self.get_formatter().int_to_str_revert_ascii(tbs_certificate['serial_number'])
        self.add('serialNumber', sn)
        self.add('notBefore', tbs_certificate['validity']['not_before'])
        self.add('notAfter', tbs_certificate['validity']['not_after'])
        self.add('sha1_fingerprint', cert.sha1_fingerprint.lower())
        self.add('sha256_fingerprint', cert.sha256_fingerprint.lower())

        self.add_category('signature')
        self.add('algorithm', signature.get('algorithm'))
        self.add('parameters', signature.get('parameters'))
        self.add('value', signature_value)

        self.add_category('issuer')
        self.add('organizationalUnitName', issuer.get('organizational_unit_name'))
        self.add('organizationName', issuer.get('organization_name'))
        self.add('commonName', issuer.get('common_name'))
        self.add('uniqueIdentifier', issuer.get('unique_identifier'))

        self.add_category('subject')
        self.add('organizationalUnitName', subject.get('organizational_unit_name'))
        self.add('organizationName', subject.get('organization_name'))
        self.add('commonName', subject.get('common_name'))
        self.add('title', subject.get('title'))

        self.add_category('subjectPublicKeyInfo')
        self.add('algorithm', subjectPKinfo['algorithm']['algorithm'])
        self.add('parameters', subjectPKinfo['algorithm']['parameters'])
        self.add('keyLength', self.get_formatter().int_bit_length(subjectPKinfo['public_key']['modulus']) )
        modulus = self.get_formatter().int_to_bytes(subjectPKinfo['public_key']['modulus'])
        self.add('subjectPublicKey', modulus )

        self.add_category('extensions')
        for e in extensions:
            self.add_subcategory(e['extn_id'])
            self.add('critical', e.get('critical'))
            if isinstance(e.get('extn_value'), dict):
                for k,v in e['extn_value'].items():
                    self.add(k, v)
            else:
                if self.get_current_subcategory() == 'vfiFileType':
                    ft = Filetype.load(e.get('extn_value')).native
                    #sequence of users
                    self._users = ','.join(ft.get('userList'))
                    self.add('extn_value', self._users)
                else:
                    self.add('extn_value', e.get('extn_value'))
    
    def get_users(self):
        return self._users
 

    # not used, keep for reference
    def text_dump(self, fileobj):
        # write file in temporary directory
        with make_temp_directory() as tmp_dir_path:
            crt_file_path = Path(tmp_dir_path) / "tmpcrt"
            with crt_file_path.open("wb") as dst:
                shutil.copyfileobj(fileobj, dst)
            result = subprocess.run([OPENSSL_COMMAND, 'x509',
                                    '-inform','DER',
                                    '-noout',
                                    '-certopt', 'ext_parse',
                                    '-in', str(crt_file_path),
                                    '-text',
                                    ], capture_output=True)
            if not result.returncode:
                return result.stdout.decode()
            else:
                return "Parsing error: " + result.stderr.decode()


if __name__ == "__main__":
    cert = Certificate()
    cert.parse(Path('Certif.crt').read_bytes())
    users = cert.get_users()
