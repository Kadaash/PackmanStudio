import io
import os
import shutil
import subprocess
from pathlib import Path

from packmanlib.signers.basesigner import BaseSigner, SignatureError
from packmanlib.utils import make_temp_directory
from packmanlib.vosconstants import VALID_USERS, P7S_EXT

CERTS_BY_USER = {
    'root': {'cert': 'ossigner1.crt',
             'key': 'ossigner1.key',
             'sponsorcrt': '',
             'addcrt': []},
    'osca': {'cert': '',
             'key': '',
             'sponsorcrt': '',
             'addcrt': ['vs200389-VFIEngageCustomerQACA.crt',
                        'vs200350-vficustomersigningca.crt',
                        'vs200344-customerpartition.crt']},
    'sys':  {'cert': 'sysappsign1.crt',
             'key': 'sysappsign1.key',
             'sponsorcrt': '',
             'addcrt': []},
    'usr':  {'cert': 'appsignerA1.crt',
             'key': 'appsignerA1.key',
             'sponsorcrt': 'appsponA.crt',
             'addcrt': ['customerSignerDualExt.crt']},
    'tok':  {'cert': 'fet_2048testsig1.crt',
             'key': 'fet_2048testsig1.key',
             'sponsorcrt': 'fet_2048testsig1.crt',
             'addcrt': ['vcasignerca.crt']}
    }

BIN_DIR = Path(__file__).parent / 'bin'
SIGNER_COMMAND = 'vfisigner'
CERT_DIR = Path(__file__).parent / 'dev_certskeys'


class DevSigner(BaseSigner):
    def __init__(self):
        BaseSigner.__init__(self)
        # add executable to the end of the PATH environment variable
        path_list = os.environ['PATH'].split(os.pathsep)
        if str(BIN_DIR) not in path_list:
            os.environ['PATH'] += os.pathsep + str(BIN_DIR)
        self._supported_users = []
        self._supported_users.extend(VALID_USERS)
        self._allowed_users = []
        self._allowed_users.extend(VALID_USERS)

    def __get_cert_key_paths(self, user):
        if user.startswith('usr'):
            user = 'usr'
        elif user.startswith('sys'):
            user = 'sys'
        crtpath = CERT_DIR / CERTS_BY_USER[user]['cert']
        keypath = CERT_DIR / CERTS_BY_USER[user]['key']
        return crtpath, keypath

    def can_sign(self, user) -> bool:
        if self._forbidden_users and user in self._forbidden_users:
            return False
        if self._supported_users and user not in self._supported_users:
            return False
        if self._allowed_users and user not in self._allowed_users:
            return False
        return True

    def sign_fileobj(self, filename, fileobj, user, n) -> bytes:
        if not self.can_sign(user):
            return b''
        # write file in temporary directory
        with make_temp_directory() as tmp_dir_path:
            tmp_file_path = Path(tmp_dir_path) / filename
            with tmp_file_path.open("wb") as dst:
                shutil.copyfileobj(fileobj, dst)
            crtpath, keypath = self.__get_cert_key_paths(user)
            result = subprocess.run([SIGNER_COMMAND, '--alg', 'sha256', '--cert', str(crtpath), '--key', str(keypath),
                                     str(tmp_file_path.name)], cwd=tmp_dir_path, capture_output=True)
            if result.returncode:
                print(f"ERROR: '{' '.join(result.args)}'")
                print(result.stderr.decode())
                raise SignatureError(f"Could not sign '{tmp_file_path.name}'")
            sig_path = tmp_file_path.parent / (tmp_file_path.name + P7S_EXT)
            if not sig_path.exists():
                raise SignatureError(f"Could not sign '{tmp_file_path.name}'")
            with sig_path.open("rb") as src:
                content = io.BytesIO()
                signature_fileobj = io.BufferedRandom(content)
                shutil.copyfileobj(src, signature_fileobj)
                signature_fileobj.flush()
                value = content.getvalue()
                return value
