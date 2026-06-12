import argparse
from io import BytesIO
from bsdiff4 import core
from pathlib import Path

"""
	Streamable Bsdiff patch
	File format follows https://github.com/mendsley/bsdiff
	File format summary:
		0		16	"ENDSLEY/BSDIFF43" Magic
		16		8	new size
	[	24		8	diff len X
	    32		8	extra len Y
		40		8	old offset
		48		X	diff data
		48+X	Y	control block 
					repeated till end ]		
"""

EPSPATCH_MAGIC = b'ENDSLEY/BSDIFF43'

class SBsdiff:
    @staticmethod
    def diff(old, new):
        tcontrol, bdiff, bextra = core.diff(old, new)
        bdiff = memoryview(bdiff)
        bextra = memoryview(bextra)
        di = ei = 0
        patch = BytesIO()
        patch.write( EPSPATCH_MAGIC )
        patch.write( core.encode_int64(len(new)) )
        for c in tcontrol:
            # write control
            patch.write( core.encode_int64(c[0]) )
            patch.write( core.encode_int64(c[1]) )
            patch.write( core.encode_int64(c[2]) )
            # write diff
            patch.write( bdiff[di:di + c[0]] )
            di += c[0]
            # write extra
            patch.write( bextra[ei:ei + c[1]] )
            ei += c[1]
        return patch.getvalue()

    @staticmethod
    def patch(old, patch):
        patch = memoryview(patch)
        tcontrol = []
        bdiff = BytesIO()
        bextra = BytesIO()
        if patch[:len(EPSPATCH_MAGIC)] != EPSPATCH_MAGIC:
            return None
        newsize = core.decode_int64(bytes(patch[16:24]))
        i = 24
        while i < len(patch):
            # read control
            c = (core.decode_int64( bytes(patch[i:i+8]) ),
                core.decode_int64( bytes(patch[i+8:i+16]) ),
                core.decode_int64( bytes(patch[i+16:i+24]) ) )
            tcontrol.append(c)
            i += 24
            # write diff
            bdiff.write( patch[i:i+c[0]] )
            i += c[0]
            # write extra
            bextra.write( patch[i:i+c[1]] )
            i += c[1]
        return core.patch(old, newsize, tcontrol, bdiff.getvalue(), bextra.getvalue() )

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='sbsdiff')
    parser.add_argument('old_path', type=Path, help='old file')
    parser.add_argument('new_path', type=Path, help='new file')
    parser.add_argument('patch_path', type=Path, help='patch file')
    parser.add_argument('result_path', type=Path, help='patched file')
    args = parser.parse_args()
    old = args.old_path.read_bytes()
    new = args.new_path.read_bytes()

    print("Diffing...")
    patch = SBsdiff.diff(old, new)
    with args.patch_path.open("wb") as fp:
        fp.write(patch)
    
    print("Patching...")
    r = SBsdiff.patch(old, patch)
    with args.result_path.open("wb") as fp:
        fp.write(r)

    print("Verifying...")
    # content result_path MUST equal content of new_path
    if args.new_path.read_bytes() == args.result_path.read_bytes():
        print("Success")
    else:
        print("ERROR !!!")

