
#Verifone specific oids
from collections import OrderedDict


VFI_OIDS = {
    "2.16.840.1.200000.1.1.1": "vfiFileType",
    "2.16.840.1.200000.1.1.2": "vfiKeyWidth",
    "2.16.840.1.200000.1.1.3": "vfiKeyUseCounter",
    "2.16.840.1.200000.1.1.4": "vfiInheritanceType",
    "2.16.840.1.200000.1.1.5": "vfiReplaceCertificate",
    "2.16.840.1.200000.1.2.1": "vfiSubjectKeyId",
    "2.16.840.1.200000.1.2.2": "vfiEncapsulatedContentInfo",
    "1.3.6.1.4.1.1236.1.1": "vfiFileType",
    "1.3.6.1.4.1.1236.1.6": "vfiPlatform",
    "1.3.6.1.4.1.1236.1.7": "vfiSponsor",
    "1.3.6.1.4.1.1236.5.1": "vfiSystemApplicationSigning",
    "1.3.6.1.4.1.1236.5.2": "vfiCustomerApplicationSigning",
    "1.3.6.1.4.1.1236.3.5": "vfiTerminalPolicyV1"
}
MISC_OIDS = {
    "1.3.132.1.11.3": "dhSinglePass-stdDH-sha512kdf-scheme",
    "2.16.840.1.101.3.4.1.45": "id-aes256-wrap"
}

class ValueFormatter:
    def int_to_str_revert_ascii(self, i):
        return i.to_bytes(self.int_length(i), byteorder='little').decode('utf8')

    def int_to_bytes(self, i):
        return i.to_bytes(self.int_length(i), byteorder='big').hex(sep=' ')

    def int_length(self, i):
        return (i.bit_length() + 7) // 8

    def int_bit_length(self, i):
        return 8*self.int_length(i)

    def format(self, value):
        if isinstance(value, set):
            return ','.join(value)
        if isinstance(value, bytes):
            return value.hex(sep=' ')
        if isinstance(value, str):
            if value in VFI_OIDS:
                return VFI_OIDS[value]
            if value in MISC_OIDS:
                return MISC_OIDS[value]
        return value

class FormattedCategoryDict:
    def __init__(self):
        self.category_dicts = OrderedDict()
        self.formatter = ValueFormatter()
        self.current_category = None
        self.current_subcategory = None

    def add_category(self, category):
        category = self.formatter.format(category)
        self.category_dicts[category] = OrderedDict()
        self.current_category = category
        self.current_subcategory = None

    def add_subcategory(self, subcategory):
        subcategory = self.formatter.format(subcategory)
        self.category_dicts[self.current_category][subcategory] = OrderedDict()
        self.current_subcategory = subcategory

    def add(self, key, value):
        key = self.formatter.format(key)
        value = self.formatter.format(value)
        if self.current_subcategory:
            self.category_dicts[self.current_category][self.current_subcategory][key] = value
        else:
            self.category_dicts[self.current_category][key] = value

    def get_formatter(self):
        return self.formatter

    def get_result(self):
        return self.category_dicts

    def get_current_category(self):
        return self.current_category

    def get_current_subcategory(self):
        return self.current_subcategory
