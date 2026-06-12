from packmanlib.signers.cmsdevsigner.cmsdevsigner import CmsDevSigner
from packmanlib.signers.devsigner.devsigner import DevSigner
from packmanlib.signers.localsigner.localsigner import LocalSigner
from packmanlib.signers.nosigner.nosigner import NoSigner

SIGNER_TYPE_NO = 'no'
SIGNER_TYPE_DEV = 'dev'
SIGNER_TYPE_LOCAL = 'local'

ACTIVE_SIGNER_TYPES = [SIGNER_TYPE_DEV, SIGNER_TYPE_LOCAL]
ALL_SIGNER_TYPES = [SIGNER_TYPE_NO] + ACTIVE_SIGNER_TYPES


class SignerFactory:
    @staticmethod
    def create(platform, signer_type):
        signer = None
        if signer_type == SIGNER_TYPE_NO:
            signer = NoSigner()
        elif signer_type == SIGNER_TYPE_DEV:
            if platform.is_vos3():
                signer = CmsDevSigner()
            else:
                signer = DevSigner()
        elif signer_type == SIGNER_TYPE_LOCAL:
            signer = LocalSigner()
        if signer:
            signer.set_name(signer_type)
        return signer
