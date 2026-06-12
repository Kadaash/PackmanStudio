from pathlib import Path
from typing import List

from packmanlib import PackmanError
from packmanlib.vosconstants import USER_USR_PREFIX, USER_SYS_PREFIX


class SignatureError(PackmanError):
    pass


class BaseSigner:
    def __init__(self):
        self.name = ''
        self._supported_users = None
        self._allowed_users = None
        self._forbidden_users = None

    def set_name(self, name):
        self.name = name

    def get_name(self) -> str:
        return self.name

    def set_allowed_users(self, allowed_users):
        """
        Restrict the users that this signer can sign
        Typically, the resulting users list will be the intersection of the supported users and the allowed users
        :param allowed_users: list of allowed users, None means all
        """
        self._allowed_users = allowed_users

    def get_supported_users(self) -> List[str]:
        """
        Retrieve the list of users supported for this signer
        :return list of supported users
        """
        return self._supported_users

    def get_users(self) -> List[str]:
        """
        Retrieve the consolidated list of users.
        Typically, this is the intersection of the supported users and the allowed users
        :return list of supported users
        """
        return self._users

    def can_sign(self, user) -> bool:
        """
        Returns if user can be signed with this signer.
        Typically, this is the intersection of the supported users and the allowed users
        :return True is signer can sign for this user
        """
        return False

    def get_users_prefixmap(self) -> dict:
        """
        Retrieve list of supported users by prefix with indication of allowed or not.
        Example: dictionary['usr'] == [ { 'user': 'usr1', 'allowed': True } ]
        :return dictionary
        """
        result = {USER_USR_PREFIX: [], USER_SYS_PREFIX: [], 'other': []}
        if self._supported_users:
            for user in self._supported_users:
                allowed = []
                if self._allowed_users:
                    allowed = user in self._allowed_users
                entry = {'user': user, 'allowed': allowed}
                found = False
                for prefix in result.keys():
                    if user.startswith(prefix):
                        found = True
                        result[prefix].append(entry)
                if not found:
                    result['other'].append(entry)
        return result

    def sign_fileobj(self, filename, fileobj, user, n) -> bytes:
        return b''
