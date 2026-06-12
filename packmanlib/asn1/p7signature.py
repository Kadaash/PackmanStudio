from collections import OrderedDict
from pathlib import Path
from asn1crypto import algos, cms
from asn1crypto.core import Sequence, SequenceOf, IA5String, ObjectIdentifier, OctetString, SetOf, Any

from packmanlib.asn1.utils import FormattedCategoryDict, ValueFormatter

class VfiDigestAlgorithms(SequenceOf):
    _child_spec = cms.DigestAlgorithm

class VfiEncapContentInfo(Sequence):
    _fields = [
        ('oid', ObjectIdentifier),
        ('filename', IA5String, {'tag_type': 'explicit', 'tag': 0})
    ]

class VfiCmsAttributes(SequenceOf):
    _child_spec = cms.CMSAttribute


class VfiCmsAttributesSequence(SequenceOf):
    _child_spec = VfiCmsAttributes

class VfiSignerInfo(Sequence):
    _fields = [
        ('version', cms.CMSVersion),
        ('sid', cms.SignerIdentifier),
        ('digest_algorithm', algos.DigestAlgorithm),
        ('signed_attrs', VfiCmsAttributesSequence, {'tag_type': 'implicit', 'tag': 2, 'optional': True}),
        ('signature_algorithm', cms.SignedDigestAlgorithm),
        ('signature', OctetString),
        ('unsigned_attrs', VfiCmsAttributes, {'tag_type': 'implicit', 'tag': 3, 'optional': True}),
]

class VfiSignerInfos(SequenceOf):
    _child_spec = VfiSignerInfo

class VfiSignedData(Sequence):
    _fields = [
        ('version', cms.CMSVersion),
        ('digest_algorithms', VfiDigestAlgorithms),
        ('encap_content_info', VfiEncapContentInfo),
        ('signer_infos', VfiSignerInfos)
    ]

class VfiContentInfo(Sequence):
    _fields = [
        ('content_type', ObjectIdentifier),
        ('content', VfiSignedData, {'tag_type': 'explicit', 'tag': 0})
    ]

class P7Signature(FormattedCategoryDict):
    def __init__(self):
        super().__init__()

    def parse(self, input):
        info = VfiContentInfo.load(input).native
        content = info['content']
        digest_algorithms = content['digest_algorithms'][0]
        encap_content_info = content['encap_content_info']
        signer_infos = content['signer_infos'][0]

        self.add_category('signature')
        self.add('pkcs7version', content['version'])
        self.add('cmsversion', signer_infos['version'])
        self.add('algorithm', signer_infos['signature_algorithm']['algorithm'])
        self.add('parameters', signer_infos['signature_algorithm']['parameters'])
        self.add('value', signer_infos['signature'])

        self.add_category('encapContentInfo')
        self.add('eContentType', encap_content_info['oid'])
        self.add('eContent', encap_content_info['filename'])

        self.add_category('signatureIssuer')
        self.add('organizationalUnitName', signer_infos['sid']['issuer']['organizational_unit_name'])
        self.add('organizationName', signer_infos['sid']['issuer']['organization_name'])
        self.add('commonName', signer_infos['sid']['issuer']['common_name'])
        self.add('uniqueIdentifier', signer_infos['sid']['issuer']['unique_identifier'])
        sn = self.get_formatter().int_to_str_revert_ascii(signer_infos['sid']['serial_number'])
        self.add('serialNumber', sn)

        self.add_category('digestAlgorithm')
        self.add('algorithm', digest_algorithms['algorithm'])
        self.add('parameters', digest_algorithms['parameters'])

        self.add_category('signedAttrs')
        for e in signer_infos['signed_attrs'][0]:
            self.add(e['type'], e['values'][0])

        self.add_category('unsignedAttrs')
        for e in signer_infos['unsigned_attrs']:
            self.add(e['type'], e['values'][0])


if __name__ == "__main__":
    sig = P7Signature()
    sig.parse(Path('sample.p7s').read_bytes())
    cat_dicts = sig.get_category_dicts()
