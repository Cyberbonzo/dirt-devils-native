/* Dirt Devils' native text has entry points for copied code as well as ROM.
 * The original instruction is checked only for identity, never decoded. */
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
extern "C" const int32_t dd_page_map[];
extern "C" void dd_run_native(void *entry, UINT32 *registers);

// The Export Rev A guest integrates its four wheel-contact moments at 0x1825C.
// The ground branch stores vertical angular velocity in rad/tick at 0x18478.
// The air branch stores at 0x18428. Heading later consumes this rate at 0x1D764.
static float dd_read_float(UINT32 address)
{
    FPR32 value;
    value.i = READ32(address);
    return value.f;
}

static float dd_ground_yaw(UINT32 car, float proposed)
{
    if (car < 0x1000 || car > 0x800000u - 0x600 ||
        READ32(0x224260) != car || READ8(car + 0x10) != 1 || READ8(car + 0x541))
        return proposed;

    const float forward = dd_read_float(car + 0x2FC);
    const float lateral = dd_read_float(car + 0x2F4);
    const float previous = dd_read_float(car + 0x31C);
    if (!std::isfinite(forward) || !std::isfinite(lateral) ||
        !std::isfinite(previous) || !std::isfinite(proposed))
        return proposed;

    // Dirt Devils' 0x1A5F4 multiplies speed by 21.6 to obtain km/h.
    const float kmh = forward * 21.6f;
    if (kmh <= 30.0f)
        return proposed;

    unsigned contacts = 0;
    for (unsigned wheel = 0; wheel < 4; ++wheel) {
        const UINT32 status = READ32(car + 0x58 + 12 * wheel);
        if (status > 3) return proposed;
        if (status != 3) ++contacts;
    }
    if (contacts < 2)
        return proposed;

    // The Sega Rally flat-road two-axle model uses S=km/h/216 and bounds
    // lateral acceleration by the available tire force. A reference mu of
    // 1.1 supplies an outer yaw envelope. The guest still calculates its
    // own per-wheel forces and moments for the current surface and car.
    const float speed = kmh / 216.0f;
    const float limit = 2.0f * 1.1f * 0.00280285714f * (1.0f + 0.3f * speed) / speed;
    const float slipRatio = std::fabs(lateral) / forward;
    const float slide = std::clamp((slipRatio - 0.08f) / 0.22f, 0.0f, 1.0f);
    // Rev A stores the signed, squared wheel command at car+0x54. Right
    // steering is positive and turns the chassis toward negative yaw.
    const int32_t wheel = static_cast<int32_t>(READ32(car + 0x54));
    float corner = 0.0f;
    if (wheel * proposed < 0.0f) {
        const float demand = std::fabs(static_cast<float>(wheel)) / 8192.0f;
        const float x = std::clamp((demand - 0.10f) / 0.68f, 0.0f, 1.0f);
        corner = x * x * (3.0f - 2.0f * x) * (1.0f - 0.70f * slide);
    }
    const float blend = std::clamp((kmh - 30.0f) / 30.0f, 0.0f, 1.0f) *
                        (contacts * 0.25f);
    // Keep this tick's tire torque. Dissipate only retained rotation, without
    // reversing the sign when the game's countersteer is already arresting it.
    float rate = proposed;
    if (previous * proposed > 0.0f) {
        const float damping = std::min(std::fabs(proposed),
            0.07f * (1.0f - 0.65f * corner) * std::fabs(previous) * blend);
        rate -= std::copysign(damping, proposed);
    }
    const float cornerLimit = limit * (1.0f + 0.55f * corner);
    const float excess = std::max(0.0f, std::fabs(rate) - cornerLimit);
    return rate - std::copysign(excess * blend * (0.60f + 0.40f * slide), rate);
}

extern "C" void dd_store_ground_yaw()
{
    // Replace exactly the guest store. The original floating-point register
    // remains live and unchanged across the instruction.
    const UINT32 car = ppc.r[31];
    FPR32 value;
    value.f = dd_ground_yaw(car, static_cast<float>(ppc.fpr[13].fd));
    WRITE32(car + 0x31C, value.i);
}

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
