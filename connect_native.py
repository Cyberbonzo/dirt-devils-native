"""Connect the precompiled game to the hardware implementation."""
from pathlib import Path
import sys
root = Path(sys.argv[1])
cpu = root/"Src/CPU/PowerPC"
source = cpu/"ppc603.c"
s=source.read_text()
if "dd_dispatch_native();" not in s:
    pos=s.index("int ppc_execute(int cycles)")
    s=s[:pos]+'#include "native.inc"\n\n'+s[pos:]
    pos=s.index("\twhile( ppc.icount > 0")
    end=s.index("// Update timebase and decrementer",pos)
    s=s[:pos]+"\twhile (ppc.icount > 0 && !ppc.fatalError) dd_dispatch_native();\n\n\t"+s[end:]
    source.write_text(s)
source=cpu/"ppc.cpp"
s=source.read_text()
if '#include "ops.inc"' not in s:
    source.write_text(s+'\n#include "ops.inc"\n')
