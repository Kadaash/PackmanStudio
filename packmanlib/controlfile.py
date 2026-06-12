import io
from collections import OrderedDict

from packmanlib.vosconstants import USER_ROOT

E_USER = 'E_User'
E_TYPE = 'E_Type'
E_NAME = 'E_Name'


class ControlFile(OrderedDict):

    def read(self, raw):
        self.clear()
        with io.StringIO(raw.decode()) as file:
            for line in file:
                if not line:
                    continue
                parts = line.split(':')
                parts = [x.strip() for x in parts]
                if len(parts) == 2:
                    k, v = tuple(parts)
                    k = k.lower().capitalize()
                    self[k] = v
        # transform 'os' user to 'root'
        if 'User' in self:
            self[E_USER] = self['User'].lower()
            if self[E_USER].lower() == 'os':
                self[E_USER] = USER_ROOT
        # handle the four possible combinations of user/type presence
        if 'User' not in self:
            if 'Type' not in self:
                # neither user nor type were provided
                self[E_USER] = USER_ROOT
                self[E_TYPE] = 'os'
            else:
                # no user was provided but type was provided
                if self['Type'] in ['os', 'osflash', 'lowlayers']:
                    self[E_USER] = USER_ROOT
                else:
                    self[E_USER] = 'usr1'
                self[E_TYPE] = self['Type']
        else:
            if 'Type' not in self:
                # user was provided but no type was provided
                if self[E_USER].lower() == USER_ROOT:
                    self[E_TYPE] = 'os'
                else:
                    self[E_TYPE] = 'user'
            else:
                # user and type were provided
                self[E_TYPE] = self['Type']

        # find effective name
        for key in ['Package', 'Bundle', 'Name']:
            if key in self:
                self[E_NAME] = self[key]
                break
