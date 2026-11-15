/* TK-DEC-312: ordinary host control-flow evidence only.
 * All view/owner/CPU/route predicates are explicit assumptions here.
 * No privileged instruction, guest execution or live authority is tested.
 */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

extern uint64_t topal_x86_returned_phase_storage_v1[32];
extern void topal_x86_returned_terminal_entry_v1(uint64_t, uint64_t, uint64_t)
    __attribute__((noreturn));
void topal_x86_returned_process_return_v1(void) {}

static unsigned mode, views, owners, captures, snapshots;
static unsigned fallback, rejected, publication, checks_failed;
static uint64_t frame[7];
static const uint64_t root = 0x10000, stack_end = 1572864;

static void require(bool condition) {
    if (!condition) ++checks_failed;
}

bool view(uint64_t, uint64_t, uint64_t)
    __asm__("topal_x86_returned_entry_view_v1");
bool view(uint64_t vector, uint64_t address, uint64_t anchor) {
    require(vector == 6 && address == (uintptr_t)frame && anchor == root);
    ++views;
    return mode != 1 && !(mode == 15 && views == 2);
}

void header(void) __asm__("v.header");
void header(void) {} /* Assumed full header: not a native validator. */
void owner_view(uint64_t, uint64_t *) __asm__("e.owners");
void owner_view(uint64_t anchor, uint64_t *out) {
    require(anchor == root);
    ++owners;
    for (unsigned i = 0; i < 5; ++i) out[i] = 1000 + i;
}
void quiescent(uint64_t, uint64_t) __asm__("v.quiescent");
void quiescent(uint64_t anchor, uint64_t process) {
    require(anchor == root && process == 1001);
}
uint64_t local(const uint64_t *, uint64_t) __asm__("d.local");
uint64_t local(const uint64_t *base, uint64_t index) { return base[index]; }
uint64_t read_word(uint64_t) __asm__("d.read");
uint64_t read_word(uint64_t address) {
    require(address == (uintptr_t)&frame[5]);
    return frame[5];
}
uint64_t word(uint64_t) __asm__("v.word");
uint64_t word(uint64_t index) {
    switch (index) {
    case 21: return __atomic_load_n(&topal_x86_returned_phase_storage_v1[21], __ATOMIC_ACQUIRE);
    case 22: return mode == 4 || (mode == 16 && owners == 2) ? 2 : 1;
    case 25: return (uintptr_t)topal_x86_returned_process_return_v1 + (mode == 5);
    case 27: return stack_end + (mode == 6 ? 8 : 0);
    case 28: return root + (mode == 8 ? 4096 : 0);
    case 31: return mode == 9 ? 0 : 1;
    default: require(false); return 0;
    }
}

bool cache_ready(void) __asm__("d.cache_ready");
bool cache_ready(void) { return mode != 10; }
uint64_t apic(void) __asm__("d.apic");
uint64_t apic(void) { return 17; }
uint64_t slot(uint64_t) __asm__("d.slot");
uint64_t slot(uint64_t identity) {
    require(identity == 17);
    return mode == 11 ? 1 : mode == 12 ? UINT64_MAX : 0;
}
bool route_ready(uint64_t) __asm__("d.route_ready");
bool route_ready(uint64_t member) { require(member == 0); return mode != 13; }
bool frame_ready(uint64_t, uint64_t, uint64_t) __asm__("d.frame");
bool frame_ready(uint64_t member, uint64_t vector, uint64_t address) {
    require(member == 0 && vector == 6 && address == (uintptr_t)frame);
    return mode != 14;
}
void capture(uint64_t *) __asm__("d.capture");
void capture(uint64_t *out) {
    ++captures;
    for (unsigned i = 0; i < 12; ++i) out[i] = 100 + i;
    if (mode == 18) ++out[4];
    /* Word 12 is deliberately left uninitialized for the real component. */
}
bool snapshot(uint64_t, uint64_t, uint64_t, const uint64_t *) __asm__("e.snapshot");
bool snapshot(uint64_t vector, uint64_t address, uint64_t anchor, const uint64_t *out) {
    require(vector == 6 && address == (uintptr_t)frame && anchor == root);
    ++snapshots;
    for (unsigned i = 0; i < 12; ++i) if (out[i] != 100 + i) return false;
    return mode != 17;
}
void local_put(uint64_t *, uint64_t, uint64_t) __asm__("d.local_put");
void local_put(uint64_t *out, uint64_t index, uint64_t value) {
    require(index == 12 && value == 5 && captures == 1 && snapshots == 1);
    out[index] = value;
}

uint64_t poison(uint64_t, uint64_t) __asm__("d.poison");
uint64_t poison(uint64_t member, uint64_t reason) {
    require(mode == 0 && member == 0 && reason == 4102 && publication == 0);
    require(views == 2 && owners == 2 && captures == 1 && snapshots == 1);
    publication = 1;
    return ((uint64_t)1 << 32) | reason;
}
void record(uint64_t, uint64_t, uint64_t, uint64_t, const uint64_t *) __asm__("d.record");
void record(uint64_t member, uint64_t vector, uint64_t address, uint64_t first, const uint64_t *out) {
    require(publication == 1 && member == 0 && vector == 6 && address == (uintptr_t)frame);
    require(first == (((uint64_t)1 << 32) | 4102) && out[12] == 5);
    for (unsigned i = 0; i < 12; ++i) require(out[i] == 100 + i);
    publication = 2;
}
uint64_t acknowledge(uint64_t, uint64_t) __asm__("d.or");
uint64_t acknowledge(uint64_t index, uint64_t bit) {
    require(index == 7 && bit == 1 && publication == 2);
    publication = 3;
    return 0;
}
void topal_x86_boot_domain_observe_v1(uint64_t stage, uint64_t member) {
    require(member == 0 && ((stage == 2 && publication == 2) || (stage == 3 && publication == 3)));
}
void notify(uint64_t) __asm__("d.notify_and_wait");
void notify(uint64_t member) { require(member == 0 && publication == 3); publication = 4; }
void topal_x86_boot_domain_context_rejected_v1(uint64_t member, uint64_t vector, uint64_t address) {
    require(member == 0 && vector == 6 && address == (uintptr_t)frame);
    ++rejected;
}

void park(void) __asm__("d.park") __attribute__((noreturn));
void park(void) {
    uint64_t phase = __atomic_load_n(&topal_x86_returned_phase_storage_v1[21], __ATOMIC_ACQUIRE);
    if (mode == 0) {
        require(publication == 4 && fallback == 0 && rejected == 0 && phase == 6);
    } else if (mode <= 9) {
        require(fallback == 1 && rejected == 0 && publication == 0 && views == 1);
        require(phase == (mode == 2 ? 5 : mode == 3 ? 6 : 4));
        if (mode == 1) require(owners == 0);
    } else {
        require(fallback == 0 && rejected == 1 && publication == 0 && phase == 6);
        if (mode <= 14) require(views == 1 && captures == 0);
        if (mode == 15 || mode == 16) require(captures == 0);
    }
    if (checks_failed) fprintf(stderr, "case %u: %u failed checks\n", mode, checks_failed);
    exit(checks_failed ? 1 : 0);
}
void topal_x86_boot_domain_fault_entry_v1(uint64_t, uint64_t) __attribute__((noreturn));
void topal_x86_boot_domain_fault_entry_v1(uint64_t vector, uint64_t address) {
    require(vector == 6 && address == (uintptr_t)frame);
    ++fallback;
    park();
}

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    mode = (unsigned)strtoul(argv[1], NULL, 10);
    if (mode > 18) return 2;
    frame[5] = stack_end + (mode == 7 ? 8 : 0);
    __atomic_store_n(&topal_x86_returned_phase_storage_v1[21], mode == 2 ? 5 : mode == 3 ? 6 : 4,
                     __ATOMIC_RELEASE);
    topal_x86_returned_terminal_entry_v1(6, (uintptr_t)frame, root);
}
