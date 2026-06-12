from pathlib import Path

from asn1crypto import cms
from asn1crypto.core import SequenceOf, IA5String

from packmanlib.asn1.utils import FormattedCategoryDict

OPENSSL_COMMAND = 'openssl'

class Strings(SequenceOf):
    _child_spec = IA5String

class CmsEncryption(FormattedCategoryDict):
    def __init__(self):
        self._signer = None
        self._platform = None
        self._sponsorid = None
        self._users = []
        self._is_sponsor = False
        super().__init__()

    def _flatten_value(self, value, append_to=""):
        if isinstance(value, list):
            return ", ".join([ self._flatten_value(v) for v in value ])
        elif isinstance(value, dict):
            return ", ".join([ f"{k}={self._flatten_value(v)}" for k,v in value.items() ])
        return self.get_formatter().format(value)

    def _fill_recipient_infos(self, info):
        info = info.native
        recipient_infos = info['content']['recipient_infos'][0]
        self.add_category('============ Recipient infos part ============')
        self.add('version', recipient_infos['version'])
        self.add_category('originator')
        originator = recipient_infos['originator']
        self.add('algorithm', originator['algorithm']['algorithm'])
        self.add('public_key', originator['public_key'])
        key_encryption_algorithm = recipient_infos['key_encryption_algorithm']
        self.add('key_encryption_algorithm', self.get_formatter().format(key_encryption_algorithm['algorithm']))
        self.add('key_encryption_parameters', self.get_formatter().format(self._flatten_value(key_encryption_algorithm['parameters'])))
        self.add_category('recipient_encrypted_keys')
        recipient_encrypted_keys = recipient_infos['recipient_encrypted_keys'][0]
        self.add('issuer_organization_name', recipient_encrypted_keys['rid']['issuer']['organization_name'])
        self.add('issuer_common_name', recipient_encrypted_keys['rid']['issuer']['common_name'])
        sn = self.get_formatter().int_to_bytes(recipient_encrypted_keys['rid']['serial_number'])
        self.add('serial_number', sn)
        self.add('encrypted_key', recipient_encrypted_keys['encrypted_key'])

    def _fill_encrypted_content_info(self, info):
        info = info.native
        encrypted_content_info = info['content']['encrypted_content_info']
        self.add_category('============ Encrypted content info part ============')
        self.add('content_type', encrypted_content_info['content_type'])
        self.add_category('content_encryption_algorithm')
        content_encryption_algorithm = encrypted_content_info['content_encryption_algorithm']
        self.add('algorithm', content_encryption_algorithm['algorithm'])
        self.add('parameters', content_encryption_algorithm['parameters'])
        self.add_category('encrypted_content')
        self.add('enrypted_content', encrypted_content_info['encrypted_content'])

    def parse(self, input):
        info = cms.ContentInfo.load(input)
        import pprint
        pprint.pp(info.native)
        self._fill_recipient_infos(info)
        self._fill_encrypted_content_info(info)

if __name__ == "__main__":
    cmsinfo = CmsEncryption()
    cmsinfo.parse(Path('pwd.pwd').read_bytes())
    result = cmsinfo.get_result()
