from greenery import parse as greenparse

from packmanlib import PackmanError

TARGET_CATEGORIES = ['devices', 'dt_names', 'serial_numbers']

class Pattern:    
    def __init__(self, category, regexs):
        self.__category = category
        self.__regexs = []
        self.__pattern = None
        for r in regexs:
            gr = greenparse(r)
            self.__regexs.append(gr)
            if self.__pattern is None:
                self.__pattern = gr
            else:
                self.__pattern = self.__pattern.union(gr)

    @property
    def category(self):
        return self.__category

    @property
    def pattern(self):
        return self.__pattern

    def regexs(self):
        yield from self.__regexs

    @staticmethod
    def match_all(category):        
        return Pattern(category, [".*"])

    @staticmethod
    def match_none(category):        
        return Pattern(category, ["[]"])

    def is_empty(self):
        return self.pattern.empty()

    def is_all(self):
        return self.is_equivalent(Pattern.match_all(self.category))

    def is_disjoint(self, other):
        if self.category != other.category:
            return True
        return ( self.pattern & other.pattern ).empty()

    def is_equivalent(self, other):
        if self.category != other.category:
            return False
        return self.pattern.equivalent(other.pattern)

    def is_subset(self, other):
        if self.category != other.category:
            return False
        return (self.pattern - other.pattern).empty()

    def difference(self, other):
        if self.category != other.category:
            raise Exception("Attempted to diff patterns across different categories")
        ret = Pattern(self.category, [])
        ret.__pattern = self.pattern - other.pattern
        ret.__pattern.reduce()
        return ret
    
    def matches(self, value):
        return self.__pattern.matches(value)

    def empty(self):
        return self.__pattern.empty()

    def __str__(self):
        return f"{self.category}: {str(self.pattern)}"

class VOS3Target:
    def __init__(self, target_dict):
        self.target = { 'include': {}, 'exclude': {}, 'result': {}}

        for cat in TARGET_CATEGORIES:
            inc_present = 'include' in target_dict and cat in target_dict['include']
            exc_present = 'exclude' in target_dict and cat in target_dict['exclude']
            if not inc_present and not exc_present:
                self.target['include'][cat] = Pattern.match_none(cat)
                self.target['exclude'][cat] = Pattern.match_none(cat)
            if not inc_present and exc_present:
                self.target['include'][cat] = Pattern.match_all(cat)
                self.target['exclude'][cat] = Pattern(cat, target_dict['exclude'][cat])
            if inc_present and not exc_present:
                self.target['include'][cat] = Pattern(cat, target_dict['include'][cat])                
                self.target['exclude'][cat] = Pattern.match_none(cat)
            if inc_present and exc_present:
                self.target['include'][cat] = Pattern(cat, target_dict['include'][cat])                
                self.target['exclude'][cat] = Pattern(cat, target_dict['exclude'][cat])
       
        # compute resulting patterns: include - exclude
        for cat in TARGET_CATEGORIES:
            inc = self.target['include'][cat]
            exc = self.target['exclude'][cat]
            self.target['result'][cat] = inc.difference(exc)


    def include(self):
        return self.target['include']

    def exclude(self):
        return self.target['exclude']

    def result(self):
        return self.target['result']

    @staticmethod
    def categories():
        yield from TARGET_CATEGORIES

    def is_disjoint(self, other):
        # two targets are disjoint if all of the category are disjoint
        for cat in TARGET_CATEGORIES:
            a = self.target['result'][cat]
            b = other.target['result'][cat]
            if not a.is_disjoint(b):
                return False
        return True

    def is_subset(self, other):
        # targets is subset to other if all categories are subsets
        for cat in TARGET_CATEGORIES:
            a = self.target['result'][cat]
            b = other.target['result'][cat]
            if not a.is_subset(b):
                return False
        return True

    def matches( self, devices ) -> bool:
        # devices match if all non-empty categories match
        for cat in TARGET_CATEGORIES:
            values = devices.values(cat)
            if not values:
                continue
            ok = False
            for v in values:
                if self.target['result'][cat].empty() or self.target['result'][cat].matches( v ):
                    ok = True
                    break
            if not ok:
                return False
        return True

    def __str__(self):
        ret = []
        for cat in TARGET_CATEGORIES:
            ret.append(str(self.target['result'][cat]))        
        return ", ".join(ret)

class VOS3TargetDevices:
    def __init__(self):
        self.cat_values = {}
        for cat in TARGET_CATEGORIES:
            self.cat_values[cat] = []
    
    def add(self, category, values ):
        if category not in TARGET_CATEGORIES:
            raise PackmanError(f"'{category}' is not a supported category in {TARGET_CATEGORIES}")
        if not isinstance(values, list):
            values = [ values ]
        self.cat_values[category].extend(values)
    
    def values(self, cat):
        return self.cat_values[cat]

        

