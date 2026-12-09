"""Generate a Linux x86-64 executable text section from the Dirt Devils CROM.

Every emitted entry is an instruction address in the ROM, also usable when
the bootloader copies that code to RAM. There is no run-time code generator.
Complex operations call the board's arithmetic/bus helpers directly.
"""
from pathlib import Path
import re
import struct
import sys
from zipfile import ZipFile
from zlib import crc32

root = Path(__file__).resolve().parent
hw = root / "hardware"
cpu = hw / "Src/CPU/PowerPC"
out = root / "private"
out.mkdir(exist_ok=True)
rom = bytearray(0x800000)
chips = [("epr-21065a.20", 0x3223db1a), ("epr-21064a.19", 0x2a01f9ad),
         ("epr-21063a.18", 0x6ab7eb32), ("epr-21062a.17", 0x64b55254)]
with ZipFile(sys.argv[1]) as z:
    for lane, (name, crc) in enumerate(chips):
        data = z.read(name)
        assert len(data) == 0x200000 and crc32(data) == crc
        rom[2*lane::8], rom[2*lane+1::8] = data[1::2], data[::2]

ops = {}
for code, ext, name in re.findall(r"\{\s*(\d+),\s*([-\d |]+),\s*(ppc_\w+)\s*\}", (cpu/"ppc_ops.h").read_text()):
    code = int(code)
    sub = 0
    for v in ext.split("|"):
        sub |= int(v)
    ops[code, sub if code in (19,31,59,63) else -1] = name
core = (cpu/"ppc.cpp").read_text()
for table, index, name in re.findall(r"optable(\d*)\[(\d+)\] = (ppc_\w+);", core):
    ops[(int(table),int(index)) if table else (int(index),-1)] = name
for table, index, name in re.findall(r"optable(\d+)\[i \* 32 \| (\d+)\] = (ppc_\w+);",core):
    for i in range(32):
        ops[int(table),i*32+int(index)] = name

def translate(w, name):
    op, rd, ra, rb = w>>26, (w>>21)&31, (w>>16)&31, (w>>11)&31
    imm = w & 65535
    if op in (14,15):
        n = (imm-65536 if imm>=32768 else imm) if op==14 else imm<<16
        if not ra:
            return f"movl ${n},{4*rd}(%r12)"
        return f"movl {4*ra}(%r12),%eax\naddl ${n},%eax\nmovl %eax,{4*rd}(%r12)"
    if op in (24,25,26,27):
        n = imm if op in (24,26) else imm<<16
        alu = "orl" if op in (24,25) else "xorl"
        return f"movl {4*rd}(%r12),%eax\n{alu} ${n},%eax\nmovl %eax,{4*ra}(%r12)"
    return f"movl ${w},%edi\ncall dd_{name}"

pages = {}
used = set()
words = 0
with (out/"game.S").open("w",newline="\n") as asm:
    def emit(s):
        asm.write(s+"\n")
    emit(".text\n.globl dd_run_native\ndd_run_native:\npush %r12\nmov %rsi,%r12\njmp *%rdi\n.Lleave:\npop %r12\nret")
    for start in range(0,len(rom),4096):
        page = rom[start:start+4096]
        if page in (bytes(4096),b"\xff"*4096):
            continue
        labels = []
        for n,(w,) in enumerate(struct.iter_unpack(">I",page)):
            op = w>>26
            name = ops.get((op, ((w>>1)&1023) if op in (19,31,59,63) else -1))
            if not name:
                labels.append("0")
                if n and labels[-2]!="0":emit("jmp .Lleave")
                continue
            label=f".Li{start//4+n}"
            labels.append(label+"-dd_run_native")
            used.add(name)
            emit(f"{label}:\nmovl ${w},%edi\ncall dd_begin\ntest %eax,%eax\njz .Lleave")
            if start + n * 4 == 0x18478:
                # Export Rev A: stfs f13,0x31c(r31), grounded contact torque.
                if w != 0xd1bf031c:
                    raise ValueError("Unexpected Dirt Devils yaw integrator instruction")
                emit("call dd_store_ground_yaw")
            else:
                emit(translate(w,name))
            emit("call dd_finish\ntest %eax,%eax\njz .Lleave")
            words+=1
        emit("jmp .Lleave")
        pages[start//4096]=labels
    emit(".section .rodata\n.balign 4\n.globl dd_page_map\ndd_page_map:")
    for p in range(2048):
        emit(".long "+(f".Lp{p}-dd_page_map" if p in pages else "0"))
    for p,labels in pages.items():
        emit(f".Lp{p}:")
        for n in range(0,len(labels),16):
            emit(".long "+",".join(labels[n:n+16]))
    emit('.section .note.GNU-stack,"",@progbits')

(out/"ops.inc").write_text("\n".join(
    f'extern "C" void dd_{n}(UINT32 w) {{ {n}(w); }}' for n in sorted(used)
))
print(f"{words} native entries in {len(pages)} mapped pages")
