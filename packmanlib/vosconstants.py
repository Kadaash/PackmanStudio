TAR_EXT = '.tar'
TGZ_EXT = '.tgz'
GZ_EXT = '.gz'
PGZ_EXT = '.pgz'
TOK_EXT = '.tok'
P7S_EXT = '.p7s'
CMS_EXT = '.cms'
JSON_EXT = '.json'
CMS1_EXT = f'.1{CMS_EXT}'
CMS2_EXT = f'.2{CMS_EXT}'
PWD_EXT = '.pwd'
BS_EXT = '.bs'
SBSPATCH_EXT = '.sbspatch'
CSD_BASE = '.csd'
INF_BASE = '.inf'
META_BASE = '.meta'
CSD_EXT = f'{CSD_BASE}{TGZ_EXT}'
INF_EXT = f'{INF_BASE}{TGZ_EXT}'
META_EXT = f'{META_BASE}{TGZ_EXT}'
TARFILE_EXT_LIST = [TAR_EXT, TGZ_EXT]
TOKFILE_EXT_LIST = [TOK_EXT]
SIGFILE_EXT_LIST = [P7S_EXT, CMS_EXT]
CONTROL_DIR = "CONTROL"
CONTROL_FILE = "control"
CONTROL_PATH = CONTROL_DIR + "/" + CONTROL_FILE
PREMISSIVE_CONTROL_PATH_RE = r"(\./)?" + CONTROL_PATH
TARGET_FILE = "target"
TARGET_PATH = CONTROL_DIR + "/" + TARGET_FILE
FILELIST_FILE = "filelist"
CRT_DIR = "CRT"
POSSIBLE_CRT_DIRS = [CRT_DIR, CRT_DIR.lower()]
OPTIM_DIR = "0.optim"
OPTIM_BLACKLISTS_DIR = "blacklists"
BLACKLISTS_SOURCE_RE = r"OS\.pre-inst.*/pre-inst.*/.*_blacklist"
BLACKLISTS_DLOPTIM_RE = r"0\.optim/blacklists/.*_blacklist"
ADK_VERSION_RE = r"slp-adk-.*/pkg.slp-adk.*/share/slp-adk"
OS_VERSION_RE = r"OS\.rfsbundle_.*/skeletonfs_.*/etc/rel_ver"
OS_PRESENT_RE = r"OS\.rfsbundle_.*tgz"
LLAYERS_RE = r"OS.llayer\-.*tgz"
FILELIST_PATH = CONTROL_DIR + "/filelist"
VHQ_MANIFEST_FILE = "Engage.mft"
VHQ_MANIFEST_PATH = VHQ_MANIFEST_FILE
MANIFEST_FILE = "manifest.json"
CHANGESET_FILE = "changeset.json"
USER_USR_PREFIX = 'usr'
USER_SYS_PREFIX = 'sys'
USER_ROOT = 'root'
USR_USERS = [USER_USR_PREFIX+str(x) for x in range(1, 17)]
SYS_USERS = [USER_SYS_PREFIX+str(x) for x in range(1, 17)]
VALID_USERS = USR_USERS + SYS_USERS + [USER_ROOT]
VOS3_DLFILE_META_FILE = "dlfile.meta.tgz"
VOS3_DIFFERENTIAL_FILE = "differential.json"
VOS3_VHQ_MANIFEST_FILE = "dlfile_mft.json"
VOS3_VHQ_MANIFEST_PATH = VOS3_DLFILE_META_FILE + '/' + VOS3_VHQ_MANIFEST_FILE
VOS3_FILE_SIGNATURES_DIR = "file_signatures"
VOS3_ADK_VERSION_RE = r"((slp)|(SLP))(?!.*remove.*).*\.csd\.tgz/.*/share/adk_versions.json"
VOS3_BUNDLE_VERSION_RE = r"^(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*)){2,}$"
VOS3_USER_SYS_PREFIX = 'sys_'
VOS3_DEFAULT_UMASK = 0o027
VOS3_COMMON_DIRS_MODES = {
    'cpapp_ro':  0o750,
    'system_ro': 0o755,
}
VOS3_COMMON_DIRS = {
    'cpapp_ro': { 
        'cpapps', 
        'cpapps/cp', 
        'cpapps/mp' 
    },
    'system_ro': {
        "bin",
        "etc",
        "etc/config",
        "etc/default",
        "etc/init.d",
        "etc/launcher.d",
        "etc/launcher.env",
        "etc/modprobe.d",
        "etc/start.d",
        "etc/network",
        "etc/network/if-down.d", "etc/network/if-up.d", "etc/network/if-post-down.d", "etc/network/if-pre-up.d",
        "etc/rc0.d", "etc/rc1.d", "etc/rc2.d", "etc/rc3.d", "etc/rc4.d", "etc/rc5.d", "etc/rc6.d", "etc/rcS.d",
        "etc/security",
        "etc/udev",
        "etc/udev/rules.d",
        "lib",
        "lib/firmware",
        "lib/modules",
        "sbin",
        "usr",
        "usr/bin",
        "usr/lib",
        "usr/sbin",
        "usr/share",
        "var",
        "var/lib"}
    }
UP_TYPE_UVRK = "uvrk"
UP_TYPE_UPWD = "upwd"
UP_TYPES = [ UP_TYPE_UVRK, UP_TYPE_UPWD]
UPWD_EXT = f'.{UP_TYPE_UPWD}{TAR_EXT}'
UVRK_EXT = f'.{UP_TYPE_UVRK}{TAR_EXT}'
UP_FILE_EXTS = (UPWD_EXT, UVRK_EXT)
