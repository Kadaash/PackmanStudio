import shutil
import subprocess
from pathlib import Path

from asn1crypto import cms
from asn1crypto.core import SequenceOf, Integer, IA5String

from packmanlib.asn1.utils import FormattedCategoryDict
from packmanlib.signers.basesigner import SignatureError
from packmanlib.utils import make_temp_directory

OPENSSL_COMMAND = 'openssl'

class Strings(SequenceOf):
    _child_spec = IA5String

class CmsSignature(FormattedCategoryDict):
    def __init__(self):
        self._signer = None
        self._signature_algorithm = None
        self._platform = None
        self._sponsorid = None
        self._users = []
        self._is_sponsor = False
        self._issuer_common_name = None
        self._issuer_serial_number = None
        super().__init__()

    def _flatten_value(self, value, append_to=""):
        if isinstance(value, list):
            return ", ".join([ self._flatten_value(v) for v in value ])
        elif isinstance(value, dict):
            return ", ".join([ f"{k}={self._flatten_value(v)}" for k,v in value.items() ])
        return self.get_formatter().format(value)

    def _fill_siginfo(self, info):
        info = info.native
        content = info['content']
        digest_algorithms = content['digest_algorithms'][0]
        encap_content_info = content['encap_content_info']
        signer_infos = content['signer_infos'][0]
        signature_algorithm = signer_infos['signature_algorithm']

        self.add_category('============ Signature part ============')
        self.add_category('signature')
        self.add('pkcs7version', content['version'])
        self.add('cmsversion', signer_infos['version'])
        self.add('algorithm', signer_infos['signature_algorithm']['algorithm'])
        self._signature_algorithm = signer_infos['signature_algorithm']['algorithm']
        self.add('parameters', signer_infos['signature_algorithm']['parameters'])
        self.add('value', signer_infos['signature'])

        self.add_category('encapContentInfo')
        self.add('eContentType', encap_content_info['content_type'])
        self.add('eContent', encap_content_info['content'])

        self.add_category('signatureIssuer')
        if 'organizational_unit_name' in signer_infos['sid']['issuer']:
            self.add('organizationalUnitName', signer_infos['sid']['issuer']['organizational_unit_name'])
        self.add('organizationName', signer_infos['sid']['issuer']['organization_name'])
        self.add('commonName', signer_infos['sid']['issuer']['common_name'])
        self._issuer_common_name = signer_infos['sid']['issuer']['common_name']
        self._issuer_serial_number = self.get_formatter().int_to_bytes(signer_infos['sid']['serial_number'])
        self.add('serialNumber', self._issuer_serial_number)

        self.add_category('digestAlgorithm')
        self.add('algorithm', digest_algorithms['algorithm'])
        self.add('parameters', digest_algorithms['parameters'])

        self.add_category('signatureAlgorithm')
        self.add_subcategory('algorithm')
        self.add('algorithm', signature_algorithm['algorithm'])
        self.add_subcategory('parameters')
        if signature_algorithm['parameters']:
            for k, v in signature_algorithm['parameters'].items():
                self.add( k, self._flatten_value(v) )
                   
        self.add_category('signedAttrs')
        for e in signer_infos['signed_attrs']:
            self.add(e['type'], e['values'][0])

        if signer_infos['unsigned_attrs']:
            self.add_category('unsignedAttrs')
            for e in signer_infos['unsigned_attrs']:
                self.add(e['type'], e['values'][0])


    def _fill_cert(self, cert):
        tbs_certificate = cert['tbs_certificate'].native
        signature_value = cert['signature_value'].native
        signature = tbs_certificate['signature']
        issuer = tbs_certificate['issuer']
        subject = tbs_certificate['subject']
        subjectPKinfo = tbs_certificate['subject_public_key_info']
        extensions = tbs_certificate['extensions']
        
        self.add_category('============ Certificate part ============')
        self.add_category('certificate')
        self.add('version', tbs_certificate['version'])
        sn = self.get_formatter().int_to_bytes(tbs_certificate['serial_number'])
        self.add('serialNumber', sn)
        self.add('notBefore', tbs_certificate['validity']['not_before'])
        self.add('notAfter', tbs_certificate['validity']['not_after'])
        self.add('sha1_fingerprint', cert.sha1_fingerprint.lower())
        self.add('sha256_fingerPrint', cert.sha256_fingerprint.lower())

        self.add_category('signature')
        self.add('algorithm', signature['algorithm'])
        self.add('parameters', signature['parameters'])
        self.add('value', signature_value)

        self.add_category('issuer')
        self.add('organizationalUnitName', subject['organizational_unit_name'])
        self.add('organizationName', issuer['organization_name'])
        self.add('commonName', issuer['common_name'])

        self.add_category('subject')
        if 'organizational_unit_name' in subject:
            self.add('organizationalUnitName', subject['organizational_unit_name'])
        self.add('organizationName', subject['organization_name'])
        self.add('commonName', subject['common_name'])

        self.add_category('subjectPublicKeyInfo')
        self.add('algorithm', subjectPKinfo['algorithm']['algorithm'])
        self.add('parameters', subjectPKinfo['algorithm']['parameters'])
        if isinstance(subjectPKinfo['public_key'], dict):
            self.add('keyLength', self.get_formatter().int_bit_length(subjectPKinfo['public_key']['modulus']) )
            modulus = self.get_formatter().int_to_bytes(subjectPKinfo['public_key']['modulus'])
            self.add('subjectPublicKey', modulus )
        else:
            self.add('subjectPublicKey', subjectPKinfo['public_key'] )


        self.add_category('extensions')
        for e in extensions:
            self.add_subcategory(e['extn_id'])
            self.add('critical', e['critical'])
            if isinstance('extn_value', dict):
                for k, v in 'extn_value'.items():
                    self.add(k, self._flatten_value(v))
            else:
                subcat = self.get_current_subcategory()
                if subcat == 'vfiFileType':
                    values = Strings.load(e['extn_value']).native
                    if self._is_sponsor:
                        self._users = ','.join(values)
                        self.add('extn_value', self._users)
                    else:
                        self._signer = values[0]
                        self.add('extn_value', self._signer)
                elif subcat == 'vfiPlatform':
                    values = Strings.load(e['extn_value']).native
                    self._platform = ','.join(values)
                    self.add('extn_value', self._platform)
                elif subcat == 'vfiSponsor':
                    val = Integer.load(e['extn_value']).native
                    self._sponsorid = val.to_bytes(6,'little').decode('utf8')
                    self.add('extn_value', self._sponsorid)
                else:
                    self.add('extn_value', self._flatten_value(e['extn_value']))
            if e['extn_id'] == 'extended_key_usage':
                key_usage = e['extn_value']
                if '1.3.6.1.4.1.1236.5.2' in key_usage:
                    self._is_sponsor = True
                    self._signer = "SPONSOR"
                elif '1.3.6.1.4.1.1236.5.1' in key_usage:
                    self._is_sponsor = False
                else:
                    raise SignatureError(f"Unable to determine type of certificate")


    def parse(self, input):
        info = cms.ContentInfo.load(input)
        cert = info['content']['certificates'][0].chosen
        self._fill_siginfo(info)
        self._fill_cert(cert)

    def is_sponsor(self):
        return self._is_sponsor

    def get_signer(self):
        return self._signer

    def get_signature_algorithm(self):
        return self._signature_algorithm

    def get_issuer_common_name(self):
        return self._issuer_common_name

    def get_users(self):
        return self._users

    def get_platform(self):
        return self._platform

    def get_sponsorid(self):
        return self._sponsorid

    # not used, keep for reference
    def text_dump(self, fileobj):
        # write file in temporary directory
        with make_temp_directory() as tmp_dir_path:
            cms_file_path = Path(tmp_dir_path) / "tmpcms"
            with cms_file_path.open("wb") as dst:
                shutil.copyfileobj(fileobj, dst)
            result = subprocess.run([OPENSSL_COMMAND, 'cms', '-print',
                                 '-in', str(cms_file_path),
                                 '-inform','DER',
                                 '-cmsout',
                                 ], capture_output=True)
            if not result.returncode:
                return result.stdout.decode()
            else:
                return "Parsing error: " + result.stderr.decode()

if __name__ == "__main__":
    cmsinfo = CmsSignature()
    cmsinfo.parse(Path('usr_manifest.json.1.cms').read_bytes())
    result = cmsinfo.get_result()
    print(cmsinfo.get_signer())
    print(cmsinfo.get_platform())
