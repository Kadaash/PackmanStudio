import io
from elftools.elf.elffile import ELFFile
from elftools.elf.dynamic import DynamicSection

ELF32_SIG = b"\x7F\x45\x4C\x46\x01"
ELF64_SIG = b"\x7F\x45\x4C\x46\x02"
SH_SIG = "#!".encode('utf-8')


def is_elf32(content):
    return content[0:len(ELF32_SIG)] == ELF32_SIG

def is_elf64(content):
    return content[0:len(ELF64_SIG)] == ELF64_SIG

def is_elf(content):
    return is_elf32(content) or is_elf64(content)

def is_executable(content):
    return is_elf(content) or content[0:len(SH_SIG)] == SH_SIG


def get_so_name(content):
    fp = io.BytesIO(content)
    for section in ELFFile(fp).iter_sections():
        if not isinstance(section, DynamicSection):
            continue
        for tag in section.iter_tags():
            if tag.entry.d_tag == 'DT_SONAME':
                return tag.soname
    return None
