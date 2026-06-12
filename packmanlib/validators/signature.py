from pathlib import PurePosixPath

from packmanlib.platform import MODE_APPDEV, MODE_OSDEV, MODE_PROD, Platform
from .validator import Validator, Issue
from ..asn1.cmssignature import CmsSignature
from ..vosconstants import VOS3_USER_SYS_PREFIX, USER_ROOT, VOS3_FILE_SIGNATURES_DIR

DEPRECATED_SIGNERS = ['SYSTEM', 'ADK', 'SDI']
VOS3_SIGNATURE_ALGORITHM_BY_INDEX = { '1': 'sha512_ecdsa',
                                      '2': 'rsassa_pss' }
VOS3_SIGNATURE_SYSTEM = "system"
VOS3_SIGNATURE_USER = "user"

VOS3_SIGNATURE_ISSUERS = {
    "VFI System Signing QA ECC CA":      { 'type':VOS3_SIGNATURE_SYSTEM, 'alg':'sha512_ecdsa', 'mode':MODE_OSDEV,  },
    "VFI System Signing Dev CA":         { 'type':VOS3_SIGNATURE_SYSTEM, 'alg':'rsassa_pss',   'mode':MODE_OSDEV,  },
    "VFI System Signing App Dev ECC CA": { 'type':VOS3_SIGNATURE_SYSTEM, 'alg':'sha512_ecdsa', 'mode':MODE_APPDEV, },
    "VFI System Signing App Dev CA":     { 'type':VOS3_SIGNATURE_SYSTEM, 'alg':'rsassa_pss',   'mode':MODE_APPDEV, },
    "VFI System Signing ECC CA":         { 'type':VOS3_SIGNATURE_SYSTEM, 'alg':'sha512_ecdsa', 'mode':MODE_PROD,   },
    "VFI System Signing CA v2":          { 'type':VOS3_SIGNATURE_SYSTEM, 'alg':'rsassa_pss',   'mode':MODE_PROD,   },
    "VFI Customer Dev ECC CA":           { 'type':VOS3_SIGNATURE_USER,   'alg':'sha512_ecdsa', 'mode':MODE_OSDEV,  },
    "VFI Customer Dev CA v2":            { 'type':VOS3_SIGNATURE_USER,   'alg':'rsassa_pss',   'mode':MODE_OSDEV,  },
    "VFI Customer ECC CA v2":            { 'type':VOS3_SIGNATURE_USER,   'alg':'sha512_ecdsa', 'mode':MODE_PROD,   },
    "VFI Customer CA v2":                { 'type':VOS3_SIGNATURE_USER,   'alg':'rsassa_pss',   'mode':MODE_PROD,   },
}

class SignatureValidator(Validator):
    def __init__(self, report):
        self.sig_issuers = {VOS3_SIGNATURE_SYSTEM:{}, VOS3_SIGNATURE_USER:{}}
        super().__init__(report, Issue.CATEGORY_SIGNATURE)

    def _register_issuer(self, node, cmsinfo):
        name = cmsinfo.get_issuer_common_name()
        if name not in VOS3_SIGNATURE_ISSUERS:
            self._add_error(node, f"Unknown signature issuer '{name}'")
        else:
            issuer = VOS3_SIGNATURE_ISSUERS[name]
            self.sig_issuers[issuer['type']][issuer['mode']] = node

    def _check_osdev(self, create_errors=True):
        for where in [VOS3_SIGNATURE_SYSTEM, VOS3_SIGNATURE_USER]:
            for mode, node in self.sig_issuers[where].items():
                if mode == MODE_PROD:
                    if create_errors:
                        self._add_error(node, f"Signature issuer '{mode}' not allowed for mode '{MODE_OSDEV}'")
                    return False
        return True

    def _check_appdev(self, create_errors=True):
        for mode, node in self.sig_issuers[VOS3_SIGNATURE_SYSTEM].items():
            if mode != MODE_APPDEV:
                if create_errors:
                    self._add_error(node, f"Signature issuer '{mode}' not allowed for mode '{MODE_APPDEV}'")
                return False
        for mode, node in self.sig_issuers[VOS3_SIGNATURE_USER].items():
            if mode != MODE_OSDEV:
                if create_errors:
                    self._add_error(node, f"Signature issuer '{mode}' not allowed for mode '{MODE_APPDEV}'")
                return False
        return True

    def _check_prod(self, create_errors=True):
        for where in [VOS3_SIGNATURE_SYSTEM, VOS3_SIGNATURE_USER]:
            for mode, node in self.sig_issuers[where].items():
                if mode != MODE_PROD:
                    if create_errors:
                        self._add_error(node, f"Signature issuer '{mode}' not allowed for mode '{MODE_PROD}'")
                    return False
        return True

    def _check_mixed_sysprod_usrosdev(self, **kwargs):
        for mode, node in self.sig_issuers[VOS3_SIGNATURE_SYSTEM].items():
            if mode != MODE_PROD:
                return False
        for mode, node in self.sig_issuers[VOS3_SIGNATURE_USER].items():
            if mode != MODE_PROD:
                self._add_warning(node, f"Mixed prod (system) and osdev (user) signatures: resigning user to '{MODE_PROD}' is needed")
        return True

    def _check_any(self, node, create_errors=True):        
        for check in [self._check_osdev, self._check_appdev, self._check_prod, self._check_mixed_sysprod_usrosdev]:
            if check(create_errors=False):
                return True
        if create_errors:
            self._add_error(node, f"Signatures are not matching any modes: {','.join(Platform.MODES)}")
            for check in [self._check_osdev, self._check_appdev, self._check_prod]:
                check()
        return False

    def found_node_cb(self, node):
        # check signature has its corresponding file
        if node.is_signature() and not node.signed_node:
            # ignore vos3 file signatures
            if VOS3_FILE_SIGNATURES_DIR not in node.get_path(within_archive=True):
                # if a patch exists, it is not an error
                patch_name = PurePosixPath(node.name).with_suffix('.patch').name
                if patch_name not in node.parent.children:
                    self._add_error(node, f"Missing signed file '{PurePosixPath(node.name).stem}'")

    def found_inf_cb(self, inf):
        # vos3 only
        node = inf.manifest_node
        if node.parent and not node.signature_nodes:
            self._add_error(node, f"Manifest missing signature file")
        # check number of signatures
        if node.get_platform().signature_count != len(node.signature_nodes):
            self._add_error(node, f"Manifest has wrong number of signature files")
        # check signatures
        for sig_node in node.signature_nodes:
            strindex = node.get_platform().get_signature_strindex(sig_node.name)
            cmsinfo = CmsSignature()
            cmsinfo.parse(sig_node.file_content.get_value())
            # check deprecated signer
            manifest_dict = node.dict
            allowed_signers = manifest_dict['signers']
            for signer in allowed_signers:
                if signer in DEPRECATED_SIGNERS:
                    self._add_warning(node, f"Signer '{signer}' is deprecated")
            # check signature algorithm
            if VOS3_SIGNATURE_ALGORITHM_BY_INDEX[strindex] != cmsinfo.get_signature_algorithm():
                self._add_error(node, f"Expecting signature algorithm '{VOS3_SIGNATURE_ALGORITHM_BY_INDEX[strindex]}' in '{sig_node.name}' but found '{cmsinfo.get_signature_algorithm()}'")
            if cmsinfo.get_signer() not in allowed_signers:
                self._add_error(node, f"Signer '{cmsinfo.get_signer()}' of cms is not in "
                                        f"manifest signers: {allowed_signers}")
            # check platform
            if cmsinfo.get_platform() != 'VOS3':
                self._add_error(node, f"Platform '{cmsinfo.get_platform()}' is not supported")
            # register signature issuer
            self._register_issuer(sig_node, cmsinfo)
            # check user of manifest vs signature
            if cmsinfo.is_sponsor():
                # sponsor signature has user list
                if manifest_dict['user'] not in cmsinfo.get_users():
                    self._add_error(node, f"Signature users '{cmsinfo.get_users()}' "
                                            f"does not support manifest user '{manifest_dict['user']}'")
                # check change sponsor
                if 'sponsor_change' in manifest_dict:
                    # sponsor id must match current_sponsor
                    cms_sponsor = cmsinfo.get_sponsorid()
                    current_sponsor = manifest_dict['sponsor_change']['current_sponsor']
                    if cms_sponsor != current_sponsor:
                        self._add_warning(node, f"Signature sponsor '{cms_sponsor}' does not match "
                                f"sponsor change's current sponsor '{current_sponsor}', resigning or merge needed.")
            else:
                # system signature has root or wildcard
                if not manifest_dict['user'].startswith(VOS3_USER_SYS_PREFIX) and manifest_dict['user'] != USER_ROOT:
                    self._add_error(node, f"Signature for '{cmsinfo.get_signer()}' "
                                            f"does not support manifest user '{manifest_dict['user']}'")

    def found_bundle_cb(self, bundle):
        # check bundle is signed
        if bundle.parent and not bundle.signature_nodes:
            self._add_error(bundle, f"Bundle missing signature file")

    def found_package_cb(self, package):
        # check package is signed
        if package.parent and not package.signature_nodes:
            self._add_error(package, f"Package missing signature file")
        # check 'internally' signed files
        if package.name.startswith("llayer"):
            for path in [r'ext-initramfs\.img', r'uuImage', r'.*\.dtb']:
                nodelist = package.find_re(path)
                if nodelist and len(nodelist) == 1 and not nodelist[0].signature_nodes:
                    self._add_error(nodelist[0], f"Missing signature file")
        elif package.name.startswith("secure-applets"):
            for path in [r'lib/firmware/secure-applets/.*\.bin', r'.*\.bin']:
                nodelist = package.find_re(path)
                if nodelist and len(nodelist) == 1 and not nodelist[0].signature_nodes:
                    self._add_error(nodelist[0], f"Missing signature file")

    def end_cb(self, node):
        # check signature issuers against mode
        target_mode = node.get_platform().get_mode()
        if target_mode == MODE_OSDEV:
            self._check_osdev()
        elif target_mode == MODE_APPDEV:
            self._check_appdev()
        elif target_mode == MODE_PROD:
            self._check_prod()
        else:
            self._check_any(node)
