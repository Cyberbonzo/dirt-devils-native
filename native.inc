/* Dirt Devils' native text has entry points for copied code as well as ROM.
 * The original instruction is checked only for identity, never decoded. */
#include <cstdint>
#include <cstdio>
#include <cstdlib>
extern "C" const int32_t dd_page_map[];
extern "C" void dd_run_native(void *entry, UINT32 *registers);

extern "C" int dd_begin(UINT32 expected)
{
    if (*ppc.op != expected)
        return 0;
    ppc.pc = ppc.npc;
    ppc.npc += 4;
    ++ppc.op;
    return 1;
}

extern "C" int dd_finish()
{
    --ppc.icount;
    if (ppc.icount <= ppc.dec_trigger_cycle) {
        ppc.dec_trigger_cycle = DEC_TRIGGER_NONE;
        ppc.interrupt_pending |= 2;
        ppc603_check_interrupts();
    }
    return ppc.icount > 0 && !ppc.fatalError && ppc.npc == ppc.pc + 4;
}

static int32_t dd_entry_offset(UINT32 word)
{
    const auto page = dd_page_map[word / 1024];
    if (!page) return 0;
    const auto *table = reinterpret_cast<const int32_t *>(
        reinterpret_cast<const char *>(dd_page_map) + page);
    return table[word % 1024];
}

static void dd_dispatch_native()
{
    // Find the executable ROM mapping by its address, independent of ordering.
    static UINT32 *rom;
    if (!rom) {
        for (auto *f = ppc.fetch; f->ptr; ++f)
            if (f->start == 0xff800000u) rom = f->ptr;
        if (!rom) std::abort();
        std::fprintf(stderr, "Dirt Devils: native x86-64 CROM, reset PC %08x\n", ppc.npc);
    }
    constexpr unsigned count = 0x800000 / 4;
    unsigned index = (ppc.npc & 0x7fffff) / 4;
    static int32_t deltas[2048] = {};
    int32_t offset = 0;
    if (rom[index] == *ppc.op) offset = dd_entry_offset(index);
    if (!offset) {
        unsigned slot = index / 1024;
        unsigned mapped = (index + deltas[slot]) & (count - 1);
        if (rom[mapped] == *ppc.op) offset = dd_entry_offset(mapped);
        if (!offset) {
            // Boot code may copy an instruction sequence to a different RAM
            // address. Resolve against *already built* text, including its tail.
            const unsigned remain = (ppc.cur_fetch.end - ppc.npc) / 4 + 1;
            const unsigned check = remain > 4 ? 4 : remain;
            for (unsigned i = 0; i + check <= count; ++i) {
                if (rom[i] != *ppc.op || memcmp(rom+i, ppc.op, check*4)) continue;
                offset = dd_entry_offset(i);
                if (offset) { deltas[slot] = int32_t(i)-int32_t(index); break; }
            }
        }
    }
    if (!offset) {
        std::fprintf(stderr,"Dirt Devils: missing native entry pc=%08x word=%08x\n",
                     ppc.npc,*ppc.op);
        ppc.fatalError = true;
        return;
    }
    dd_run_native(reinterpret_cast<void *>(reinterpret_cast<uintptr_t>(dd_run_native)+offset),ppc.r);
}
