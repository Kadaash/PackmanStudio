import io
import shutil
import subprocess
from pathlib import Path

from packmanlib.asn1.certificate import Certificate
from packmanlib.signers.basesigner import BaseSigner, SignatureError
from packmanlib.utils import make_temp_directory
from packmanlib.vosconstants import P7S_EXT

SIGNER_COMMAND = 'filesignature'
FILETYPE_TO_USER = {
    '0': 'root'
}
for x in range(1, 17):
    FILETYPE_TO_USER[str(x)] = f'usr{x}'
    FILETYPE_TO_USER[f'S{x}'] = f'sys{x}'


class LocalSigner(BaseSigner):
    def __init__(self):
        BaseSigner.__init__(self)
        dummy_fileobj = io.BufferedReader(io.BytesIO('dummy'.encode()))
        certif_value, _ = self.__do_sign("dummy", dummy_fileobj)
        cert = Certificate()
        cert.parse( certif_value )
        cert_users = cert.get_users()
        self._supported_users = []
        self._allowed_users = []
        for filetype in cert_users:
            user = FILETYPE_TO_USER.get(filetype)
            if user:
                self._supported_users.append(user)
                self._allowed_users.append(user)

    def __do_sign(self, filename, fileobj):
        certif_value = None
        signature_value = None
        # write file in temporary directory
        with make_temp_directory() as tmp_dir_path:
            certif_file_path = Path(tmp_dir_path) / "Certif.crt"
            tmp_file_path = Path(tmp_dir_path) / filename
            with tmp_file_path.open("wb") as dst:
                shutil.copyfileobj(fileobj, dst)
            result = subprocess.run([SIGNER_COMMAND, '-C', str(certif_file_path), '-SM', '-F', str(tmp_file_path)],
                                    capture_output=True)
            if result.returncode:
                print(f"ERROR: '{' '.join(result.args)}'")
                print(result.stderr.decode())
                raise SignatureError(f"Local signer error '{result.stderr.decode()}'")
            sig_path = tmp_file_path.parent / (tmp_file_path.name + P7S_EXT)
            if sig_path.exists():
                with sig_path.open("rb") as src:
                    content = io.BytesIO()
                    signature_fileobj = io.BufferedRandom(content)
                    shutil.copyfileobj(src, signature_fileobj)
                    signature_fileobj.flush()
                    signature_value = content.getvalue()
            certif_value = certif_file_path.read_bytes()
        return certif_value, signature_value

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
        _, signature_value = self.__do_sign(filename, fileobj)
        return signature_value
