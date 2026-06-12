

class VOS3TargetLocations:

    def __init__(self, bundle_namespacing, only_installed):
        # use bundle name as namespace for all RW (data) and all hooks (tmpfs)
        self.bundle_namespacing = bundle_namespacing
        # return None if tmpfs
        self.only_installed = only_installed
        
        # usrX mapping
        self.usr_type_to_target_path = {
            "user_ro": "/home/{user}/",
            "font_ro": "/usr/share/fonts/",
            "versioned_data": "{bundle_namespace}/mnt/appdata/versioned/{user}/",
            "share_users_versioned_data": "{bundle_namespace}/mnt/appdata/versioned/share/",
            "share_all_versioned_data": "{bundle_namespace}/mnt/appdata/versioned/globalshare/",
            "data": "{bundle_namespace}/mnt/appdata/data/{user}/",
            "user_hook": "{bundle_namespace}/user_hook/",
        }
        # sys mapping
        self.sys_type_to_target_path = {
            "system_ro": "/",
            "user_ro": "/home/{user}/",
            "font_ro": "/usr/share/fonts/",
            "kernel_ro": "/mnt/kernel/",
            "cpapp_ro": "/home/sys_cp/",
            "versioned_data": "{bundle_namespace}/mnt/sysdata/versioned/{user}/",
            "share_system_versioned_data": "{bundle_namespace}/mnt/sysdata/versioned/share/",
            "share_all_versioned_data": "{bundle_namespace}/mnt/appdata/versioned/globalshare/",
            "data": "{bundle_namespace}/mnt/sysdata/data/{user}/",
            "installer_hook": "{bundle_namespace}/installer_hook/",
            "system_hook": "{bundle_namespace}/system_hook/",
            "instant_hook": "{bundle_namespace}/instant_hook/",
            "user_hook": "{bundle_namespace}/user_hook/"
        }

    def get_path(self, user, bundle_name, pkg_type):
        # apply namespacing
        if self.bundle_namespacing:
            bundle_namespace = f"[{bundle_name}] "
        else:
            bundle_namespace = ""
        
        # select mapping dict according to user
        if user.startswith("usr"):
            type_to_target_path = self.usr_type_to_target_path
        else:
            type_to_target_path = self.sys_type_to_target_path
        if pkg_type not in type_to_target_path:
            # target path invalid
            return None
        
        if self.only_installed and 'hook' in pkg_type:
            # return None if tmpfs
            return None

        return type_to_target_path[pkg_type].format(bundle_namespace=bundle_namespace, user=user)
        
        

