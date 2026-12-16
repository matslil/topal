/* TK-DEC-319 host data only. No kernel object or instruction probe is linked. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#ifdef NDEBUG
#error The host fixture requires assertions
#endif

enum { SOURCE = 57344, VIEW = 73728, SIZE = 8192, POOL = 16 * 36864 };
_Alignas(4096) unsigned char topal_x86_participant_slots_v1[POOL];
_Alignas(32) unsigned char topal_x86_boot_domain_vectors_v1[8192];
static unsigned char expected[POOL];
static unsigned phase, copies, stores, reads;
static unsigned expected_valid = 1;

extern void prepare(void);
extern unsigned constructor_check(void);
extern unsigned runtime_check(void);

static uintptr_t address(unsigned offset) {
    assert(offset < POOL);
    return (uintptr_t)&topal_x86_participant_slots_v1[offset];
}

/* These model the snapshot and zero checks. The snapshot is assumed valid. */
void snapshot(unsigned save) {
    assert(!save && phase == 0);
    phase = 1;
}

void check_zero(uint64_t base, uint64_t count) {
    assert(phase == 1 && base == address(VIEW) && count == SIZE / 8);
    for (unsigned i = VIEW; i < VIEW + SIZE; ++i)
        assert(topal_x86_participant_slots_v1[i] == 0);
    phase = 2;
}

uint64_t read_word(uint64_t at) {
    unsigned offset;
    if (phase == 2 && copies < 512) {
        assert(copies == stores);
        offset = SOURCE + 8 * copies++;
    } else {
        assert(phase >= 2 && stores == 514 && reads < 1024);
        offset = VIEW + 8 * reads++;
    }
    assert(at == address(offset));
    uint64_t value;
    memcpy(&value, topal_x86_participant_slots_v1 + offset, sizeof value);
    return value;
}

void write_word(uint64_t at, uint64_t value) {
    assert(phase == 2 && stores < 514 && (stores >= 512 || copies == stores + 1));
    unsigned offset = VIEW + 8 * stores++;
    assert(at == address(offset));
    memcpy(topal_x86_participant_slots_v1 + offset, &value, sizeof value);
}

void require_view(unsigned valid, uint64_t reason) {
    assert(phase == 2 && valid == expected_valid && reason == 621 && reads == 1024);
    phase = 3;
}

static void check_both(unsigned valid) {
    reads = 0;
    assert(constructor_check() == valid && reads == 1024);
    reads = 0;
    assert(runtime_check() == valid && reads == 1024);
}

int main(void) {
    unsigned char *pool = topal_x86_participant_slots_v1;
    memset(pool, 0x5a, VIEW);
    for (unsigned i = 0; i < 256; ++i) {
        unsigned char *gate = pool + SOURCE + i * 16;
        uint64_t target = (uintptr_t)&topal_x86_boot_domain_vectors_v1[i * 32];
        memcpy(gate, &target, 2);
        gate[2] = 16;
        gate[3] = 0;
        gate[4] = i == 2 ? 1 : i == 8 ? 3 : 2;
        gate[5] = 0x8e;
        memcpy(gate + 6, (unsigned char *)&target + 2, 6);
        memset(gate + 12, 0, 4);
    }
    memcpy(expected, pool, POOL);
    memcpy(expected + VIEW, pool + SOURCE, 4096);
    expected[VIEW + 13 * 16 + 5] = 0x0e;
    expected[VIEW + 4096] = 0xff;
    expected[VIEW + 4097] = 0x0f;
    uint64_t base = address(VIEW);
    memcpy(expected + VIEW + 4098, &base, 8);

    prepare();
    assert(phase == 3 && copies == 512 && stores == 514);
    assert(memcmp(pool, expected, POOL) == 0);
    check_both(1);
    for (unsigned i = 0; i < 8 * SIZE; ++i) {
        unsigned char mask = 1u << (i % 8);
        pool[VIEW + i / 8] ^= mask;
        check_both(0);
        pool[VIEW + i / 8] ^= mask;
    }
    check_both(1);
    assert(memcmp(pool, expected, POOL) == 0);
    /* A stale source gate must reach the failed requirement. This stub only
       observes its argument. It does not model a terminal failure handler. */
    phase = copies = stores = reads = 0;
    expected_valid = 0;
    memset(pool + VIEW, 0, SIZE);
    pool[SOURCE + 8 * 16 + 4] ^= 1;
    prepare();
    assert(phase == 3 && copies == 512 && stores == 514);
    check_both(0);
    puts("complete pool matched, both checks rejected 65536 bit changes and a stale source");
    return 0;
}
