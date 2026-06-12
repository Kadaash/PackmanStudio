import io
import shutil
import subprocess
from pathlib import Path

from packmanlib.signers.basesigner import SignatureError

SIGNER_COMMAND = 'apksigner'
KEYSTORE_PATH = Path(__file__).parent / 'debug.keystore'

class ApkDevSigner:
    def __init__(self):
        if not shutil.which(SIGNER_COMMAND):
            raise SignatureError(f"ERROR: {SIGNER_COMMAND} could not be found on system, please install")

    def sign_file(self, path):
        # dev apk sign
        command = [SIGNER_COMMAND, 'sign',
                                    '--ks', str(KEYSTORE_PATH),
                                    '--ks-pass', 'pass:android',
                                    '--min-sdk-version', str(24),
                                    str(path)]
        result = subprocess.run(command, capture_output=True)
        if result.returncode:
            print(f"ERROR: apksigner failed with '{result.stderr.decode()}'")
            raise SignatureError(f"Could not sign '{path.name}'")
