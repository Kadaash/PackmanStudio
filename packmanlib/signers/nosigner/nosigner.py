from packmanlib.signers.basesigner import BaseSigner


class NoSigner(BaseSigner):
    def __init__(self):
        BaseSigner.__init__(self)

    def can_sign(self, user) -> bool:
        if self._supported_users and user in self._supported_users:
            return True
        return False

    def add_supported_users(self, supported_users):
        if not self._supported_users:
            self._supported_users = []
        self._supported_users.extend(supported_users)

