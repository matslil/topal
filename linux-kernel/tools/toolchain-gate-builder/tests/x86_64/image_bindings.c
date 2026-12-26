/* TK-DEC-659, TK-DEC-663. Private, unaligned metadata arrays only. */
#include "image_bindings.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef NDEBUG
#error binding comparisons require assertions
#endif

struct Control;
typedef uint64_t (*Entry)(struct Control *, uint64_t, uint64_t, const uint64_t *, uint64_t);
extern uint64_t topal_kernel_region_frame_image_binding_apply_v1(
    struct Control *, uint64_t, uint64_t, const uint64_t *, uint64_t);
struct Control {
    Entry code;
    uint64_t owner, generation, active;
    unsigned char *base;
    uint64_t count, writable, issued;
};
_Static_assert(sizeof(struct Control) == 64, "binding action control");

static _Alignas(16) unsigned char arena[65536];
static uint64_t cursor;
static unsigned accepted, refused;

_Noreturn void topal_kernel_region_frame_image_binding_abort_v1(void) {
    abort();
}

void *topal_kernel_region_frame_image_binding_allocate_v1(uint64_t bytes) {
    assert(cursor >= 32 && bytes && bytes <= sizeof arena);
    uint64_t start = cursor;
    cursor += (bytes + 7) & ~UINT64_C(7);
    assert(cursor <= BINDING_BOUND && cursor <= sizeof arena);
    return arena + start;
}

enum { ASSIGN, COMPARE, RETIRE };
enum { COUNT = 6, WORDS = 12, INPUTS = WORDS + 3, LENGTH = 8 * WORDS, CAPACITY = LENGTH + 3 };
struct Assignment {
    uint64_t fields[WORDS];
};
static unsigned char storage[COUNT][CAPACITY], expected[COUNT][CAPACITY];
static uint64_t generations[COUNT];
/* Preserve the request for comparison independently of the borrowed storage. */
static uint64_t requested[COUNT][3];

void initialize_image_bindings(void) {
    for (unsigned i = 0; i < COUNT; ++i) {
        memset(storage[i], 0xa5, CAPACITY);
        memset(storage[i] + 1, 0, LENGTH);
    }
    memcpy(expected, storage, sizeof storage);
}

static uint64_t check(unsigned slot, unsigned length, unsigned op, struct Assignment key,
                      uint64_t instance, uint64_t grant, uint64_t want) {
    assert(slot < COUNT && length <= CAPACITY - 2);
    uint64_t words[INPUTS] = {op};
    memcpy(words + 1, key.fields, sizeof key.fields);
    words[WORDS + 1] = instance;
    words[WORDS + 2] = grant;
    const uint64_t owner = 101 + slot;
    struct Control c = {.code = topal_kernel_region_frame_image_binding_apply_v1, .owner = owner,
                        .generation = generations[slot], .base = storage[slot] + 1,
                        .count = length, .writable = 1};
    const uint64_t epoch = ++generations[slot];
    cursor = 32;
    uint64_t result = c.code(&c, owner, epoch, words, INPUTS);
    memset(words, 0, sizeof words);
    memset(arena, 0, sizeof arena);
    cursor = 0;
    assert(!c.code && !c.owner && c.generation == epoch && !c.active && !c.base);
    assert(!c.count && !c.writable && !c.issued);
    assert(result == want);
    if (want && op == ASSIGN) {
        for (unsigned i = 0; i < LENGTH; ++i)
            expected[slot][1 + i] = (unsigned char)(key.fields[i / 8] >> (8 * (i % 8)));
    }
    if (want && op == RETIRE)
        memset(expected[slot] + 1, 0, LENGTH);
    assert(!memcmp(storage, expected, sizeof storage));
    if (want)
        ++accepted;
    else
        ++refused;
    return result;
}

static void exact(unsigned slot, unsigned op, struct Assignment key, uint64_t want) {
    check(slot, LENGTH, op, key, key.fields[6], key.fields[7], want);
}

enum BindingResult accept_image_binding(unsigned slot, const uint64_t offer[8],
                                        const uint64_t binding[4], const uint64_t rights[3]) {
    assert(slot < COUNT && offer[3] == slot);
    /* This fixture can represent only R, RW and RX. */
    if (rights[0] != 1 || rights[1] > 1 || rights[2] > 1 || rights[1] + rights[2] > 1)
        return UNSUPPORTED_RIGHTS;
    struct Assignment key = {{offer[0], offer[1], offer[2], offer[3], offer[4], offer[5],
                              binding[0], binding[1], offer[6], rights[0], rights[1], rights[2]}};
    unsigned op = offer[4] == offer[7] ? ASSIGN : COMPARE;
    /* Check the result independently. Only the returned Topal decision
       can advance the active reservation. The live grant stays pinned. */
    int same = op == ASSIGN || !memcmp(requested[slot], rights, sizeof requested[slot]);
    int live = binding[0] == binding[2] && binding[1] == binding[3];
    if (!check(slot, LENGTH, op, key, binding[2], binding[3], same && live))
        return REFUSED_BINDING;
    if (op == ASSIGN)
        memcpy(requested[slot], rights, sizeof requested[slot]);
    return BINDING_OK;
}

/* Read the six immutable words of the unaligned staging header.
   The latest transfer ticket and mutable progress do not belong here. */
static struct Assignment from_header(unsigned slot, const unsigned char header[48],
                                     uint64_t provider, uint64_t grant, uint64_t last) {
    struct Assignment key = {{0}};
    for (unsigned i = 0; i < 48; ++i)
        key.fields[i / 8] |= (uint64_t)header[i] << (8 * (i % 8));
    assert(slot < COUNT && key.fields[3] == slot);
    key.fields[6] = provider;
    key.fields[7] = grant;
    key.fields[8] = last;
    memcpy(key.fields + 9, requested[slot], sizeof requested[slot]);
    return key;
}

void observe_image_binding(unsigned slot, const unsigned char header[48],
                           uint64_t provider, uint64_t grant, uint64_t last) {
    struct Assignment key = from_header(slot, header, provider, grant, last);
    check(slot, LENGTH, COMPARE, key, provider, grant + 1, 0);
    struct Assignment changed = key;
    /* Another representable request on the same live grant. */
    if (changed.fields[10])
        changed.fields[10] = 0;
    else
        changed.fields[11] ^= 1;
    exact(slot, COMPARE, changed, 0);
    exact(slot, COMPARE, key, 1);
    assert(fwrite(storage[slot] + 1, LENGTH, 1, stdout) == 1);
}

void retire_image_binding(unsigned slot, const unsigned char header[48],
                          uint64_t provider, uint64_t grant, uint64_t last) {
    exact(slot, RETIRE, from_header(slot, header, provider, grant, last), 1);
    memset(requested[slot], 0, sizeof requested[slot]);
}

void check_image_bindings(unsigned held, unsigned pieces, unsigned reads, unsigned rejections) {
    /* Each piece assigns or confirms. Only occupied slots retire. */
    assert(accepted == pieces + reads + held && refused == 2 * reads + rejections);
    for (unsigned slot = 0; slot < COUNT; ++slot) {
        assert(!requested[slot][0] && !requested[slot][1] && !requested[slot][2]);
        for (unsigned i = 1; i <= LENGTH; ++i)
            assert(storage[slot][i] == 0);
    }
}

int test_image_binding(void) {
    initialize_image_bindings();
    const struct Assignment key = {{31, 8, 11, 1, 12, 12288, 73, 17, 4095, 1, 0, 0}};
    exact(1, COMPARE, key, 0);
    exact(1, RETIRE, key, 0);
    check(1, LENGTH - 1, ASSIGN, key, 73, 17, 0);
    check(1, 72, ASSIGN, key, 73, 17, 0);
    check(1, LENGTH + 1, ASSIGN, key, 73, 17, 0);
    exact(1, 3, key, 0);
    /* No nonzero byte may be ignored on first assignment. */
    for (unsigned i = 1; i <= LENGTH; ++i) {
        storage[1][i] = expected[1][i] = 1;
        exact(1, ASSIGN, key, 0);
        storage[1][i] = expected[1][i] = 0;
    }
    const struct { unsigned field; uint64_t value; } invalid[] = {
        {0, 0}, {1, 0}, {2, 0}, {3, 0}, {3, UINT64_MAX}, {4, 11},
        {5, 12289}, {5, UINT64_MAX - 4095}, {6, 0}, {7, 0},
        {8, 3}, {8, 23}, {8, UINT64_MAX},
        {9, 2}, {10, 2}, {11, 2},
    };
    for (unsigned i = 0; i < sizeof invalid / sizeof invalid[0]; ++i) {
        struct Assignment wrong = key;
        wrong.fields[invalid[i].field] = invalid[i].value;
        exact(1, ASSIGN, wrong, 0);
    }
    check(1, LENGTH, ASSIGN, key, 74, 17, 0);
    check(1, LENGTH, ASSIGN, key, 73, 18, 0);
    /* Metadata can preserve all independent flags. Architecture
       admission is a separate responsibility of the owner. */
    for (unsigned bits = 0; bits < 8; ++bits) {
        struct Assignment candidate = key;
        candidate.fields[9] = bits >> 2;
        candidate.fields[10] = (bits >> 1) & 1;
        candidate.fields[11] = bits & 1;
        if ((bits & 3) == 3) {
            exact(1, ASSIGN, candidate, 0);
        } else {
            exact(1, ASSIGN, candidate, 1);
            exact(1, COMPARE, candidate, 1);
            exact(1, RETIRE, candidate, 1);
        }
    }
    struct Assignment overflow = key;
    overflow.fields[10] = UINT64_MAX;
    overflow.fields[11] = 1;
    exact(1, ASSIGN, overflow, 0);
    exact(1, ASSIGN, key, 1);
    exact(1, ASSIGN, key, 0);
    for (unsigned op = COMPARE; op <= RETIRE; ++op) {
        for (unsigned i = 0; i < WORDS; ++i) {
            struct Assignment wrong = key;
            wrong.fields[i] ^= 1;
            exact(1, op, wrong, 0);
        }
        check(1, LENGTH, op, key, 74, 17, 0);
        check(1, LENGTH, op, key, 73, 18, 0);
    }
    exact(1, 3, key, 0);
    exact(1, COMPARE, key, 1);

    /* The page width is metadata. Both loans remain exactly 96 bytes. */
    const uint64_t high = UINT64_C(1) << 62;
    const struct Assignment small = {{UINT64_MAX, 8, UINT64_MAX, 0, UINT64_MAX,
                                      UINT64_MAX - 15, 73, UINT64_MAX, 7, 1, 1, 0}};
    const struct Assignment large = {{31, 8, 11, 2, 19, high, 73, 211, high - 1, 1, 0, 1}};
    exact(0, ASSIGN, small, 1);
    exact(2, ASSIGN, large, 1);
    for (unsigned op = COMPARE; op <= RETIRE; ++op) {
        exact(0, op, large, 0);
        exact(2, op, small, 0);
        exact(0, op, small, 1);
        exact(2, op, large, 1);
    }
    exact(1, RETIRE, key, 1);
    exact(1, COMPARE, key, 0);
    exact(1, RETIRE, key, 0);
    printf("binding accepted=%u refused=%u\n", accepted, refused);
    return 0;
}
