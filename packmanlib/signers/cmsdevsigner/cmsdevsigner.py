import io
import shutil
import subprocess
from pathlib import Path

from packmanlib.signers.basesigner import BaseSigner, SignatureError
from packmanlib.utils import make_temp_directory
from packmanlib.vosconstants import CMS_EXT

SIGNER_COMMAND = 'openssl'
CERT_DIR_BASE = Path(__file__).parent / 'dev_certskeys'
CERT_DIRS = [
    None,
    CERT_DIR_BASE / 'ECC',
    CERT_DIR_BASE / 'RSA'
]
CERT_SUFFIX = [
    None,
    "_Dev_ECC_Signer",
    "_Dev_RSA_Signer",
]
DIGEST_ALGORITHMS = [
    None,
    "sha512",
    "sha256",
]
SIGN_OPTIONS = [
    [(None, None)],
    [('', '')],
    [('-keyopt', 'rsa_padding_mode:pss'), ('-keyopt', 'rsa_pss_saltlen:digest')]
]

CMS_SIGNERS = []
for keyfile in CERT_DIRS[1].glob("*.key.pem"):
    split = keyfile.name.split('_')
    if len(split) > 3:
        CMS_SIGNERS.append(split[2])
CMS_SIGNERS.sort()


class CmsDevSigner(BaseSigner):
    def __init__(self):
        BaseSigner.__init__(self)
        self._cms_signer = None
        if not shutil.which(SIGNER_COMMAND):
            raise SignatureError(f"ERROR: 'openssl' could not be found on system, please install")

    def __get_cert_key_paths(self, user, n):
        cms_signer = self._cms_signer
        if not cms_signer:
            if user.startswith('usr'):
                cms_signer = "SPONSOR"
            else:
                cms_signer = "SYSALL"
        elif user.startswith('usr') and not cms_signer.startswith('SPONSOR'):
            raise SignatureError(f"Signer '{cms_signer}' can not sign bundle with user '{user}'")
        crtpath = CERT_DIRS[n] / f"VFI_VOS3_{cms_signer}{CERT_SUFFIX[n]}.crt.pem"
        keypath = CERT_DIRS[n] / f"VFI_VOS3_{cms_signer}{CERT_SUFFIX[n]}.key.pem"
        return crtpath, keypath

    def can_sign(self, user) -> bool:
        if self._forbidden_users and user in self._forbidden_users:
            return False
        if self._allowed_users and user not in self._allowed_users:
            return False
        cms_signer = self._cms_signer
        if not cms_signer:
            # if no signer is specified, we sign usrX with SPONSOR and the rest with SYSALL
            return True
        if user.startswith('usr') and not cms_signer.startswith('SPONSOR'):
            raise SignatureError(f"Signer '{cms_signer}' can not sign bundle with user '{user}'")
        return True

    def set_cms_signer(self, cms_signer):
        self._cms_signer = cms_signer

    def sign_fileobj(self, filename, fileobj, user, n) -> bytes:
        # write file in temporary directory
        with make_temp_directory() as tmp_dir_path:
            tmp_file_path = Path(tmp_dir_path) / filename
            with tmp_file_path.open("wb") as dst:
                shutil.copyfileobj(fileobj, dst)
            crtpath, keypath = self.__get_cert_key_paths(user, n)
            command = f"{SIGNER_COMMAND} cms -sign -nosmimecap -md {DIGEST_ALGORITHMS[n]} "
            command += f"-inkey {str(keypath)} -binary -signer {str(crtpath)} "
            for option in SIGN_OPTIONS[n]:
                command += f"{option[0]} {option[1]} "
            command += f"-in {str(tmp_file_path)} -outform DER -out {str(tmp_file_path)+CMS_EXT}"
            result = subprocess.run(command.split(), capture_output=True)
            if result.returncode:
                print(f"ERROR: '{' '.join(result.args)}'")
                print(result.stderr.decode())
                raise SignatureError(f"Could not sign '{tmp_file_path.name}'")
            sig_path = tmp_file_path.parent / (tmp_file_path.name + CMS_EXT)
            if not sig_path.exists():
                raise SignatureError(f"Could not sign '{tmp_file_path.name}'")
            with sig_path.open("rb") as src:
                content = io.BytesIO()
                signature_fileobj = io.BufferedRandom(content)
                shutil.copyfileobj(src, signature_fileobj)
                signature_fileobj.flush()
                value = content.getvalue()
                return value

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='cms dev sign a file')
    parser.add_argument('path', type=Path, help='file to sign')
    parser.add_argument('user', type=str, help='user to sign for')
    args = parser.parse_args()
    signer = CmsDevSigner()
    path = args.path
    for n in range(1, 3):
        with path.open("rb") as fr:
            value = signer.sign_fileobj(path.name, fr, args.user, n)
            sig_path = path.parent / (path.name + f".{n}.cms")
            with sig_path.open("wb") as fw:
                print(f"Writing {sig_path.name}")
                fw.write(value)
