/* TK-LINUX-ELF-FRAME-BYTES-001. A separate Topal instance owns the
   page action. Only ordinary arrays are lent to this test object. */
#include "image_pages.h"
#include "image_bindings.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef NDEBUG
#error page comparisons require assertions
#endif

struct Control;
typedef uint64_t (*Entry)(struct Control *, uint64_t, uint64_t, const uint64_t *, uint64_t);
extern uint64_t topal_kernel_region_frame_image_page_apply_v1(
    struct Control *, uint64_t, uint64_t, const uint64_t *, uint64_t);
struct Control {
    Entry code;
    uint64_t owner, generation, active;
    unsigned char *base;
    uint64_t count, writable, issued;
};
_Static_assert(sizeof(struct Control) == 64, "page action control");

static _Alignas(16) unsigned char arena[65536];
static uint64_t cursor;
static unsigned accepted, refused;

_Noreturn void topal_kernel_region_frame_image_page_abort_v1(void) {
    abort();
}

void *topal_kernel_region_frame_image_page_allocate_v1(uint64_t bytes) {
    assert(cursor >= 32 && bytes && bytes <= sizeof arena);
    uint64_t start = cursor;
    cursor += (bytes + 7) & ~UINT64_C(7);
    assert(cursor <= PAGE_BOUND && cursor <= sizeof arena);
    return arena + start;
}

enum { CLEAR, COMPARE, REPLACE };
enum { COUNT = 6, WIDTH = 4096, CAPACITY = 1 + WIDTH + 1 };
struct Binding {
    uint64_t provider, grant;
};
struct Page {
    struct Binding held;
    uint64_t epoch, extent;
    unsigned char bytes[CAPACITY];
};
static struct Page pages[COUNT];
static unsigned char expected[COUNT][CAPACITY];
static struct Binding observed[COUNT];

static void initialize(unsigned slot, uint64_t extent, struct Binding held) {
    assert(slot < COUNT && extent > 0 && extent <= WIDTH);
    struct Page *p = &pages[slot];
    p->held = held;
    p->extent = extent;
    memset(p->bytes, 0xa5, CAPACITY);
    memcpy(expected[slot], p->bytes, CAPACITY);
}

static void check(unsigned slot, struct Binding current, unsigned op, uint64_t last,
                  uint64_t offset, uint64_t prior, uint64_t value, uint64_t want) {
    assert(slot < COUNT);
    struct Page *p = &pages[slot];
    uint64_t words[] = {op, p->held.provider, p->held.grant, current.provider,
                        current.grant, last, offset, prior, value};
    const uint64_t owner = 81 + slot;
    struct Control c = {.code = topal_kernel_region_frame_image_page_apply_v1, .owner = owner,
                        .generation = p->epoch, .base = p->bytes + 1, .count = p->extent,
                        .writable = 1};
    cursor = 32;
    const uint64_t epoch = ++p->epoch;
    uint64_t result = c.code(&c, owner, epoch, words, sizeof words / sizeof words[0]);
    memset(words, 0, sizeof words);
    memset(arena, 0, sizeof arena);
    cursor = 0;
    assert(!c.code && !c.owner && c.generation == epoch && !c.active && !c.base);
    assert(!c.count && !c.writable && !c.issued);
    assert(result == want);
    if (want && (op == CLEAR || op == REPLACE)) {
        assert(offset <= WIDTH - 8);
        for (unsigned i = 0; i < 8; ++i)
            expected[slot][1 + offset + i] = (unsigned char)(value >> (8 * i));
    }
    for (unsigned i = 0; i < COUNT; ++i)
        assert(!memcmp(pages[i].bytes, expected[i], CAPACITY));
    if (want)
        ++accepted;
    else
        ++refused;
}

static void clear_page(unsigned slot) {
    for (unsigned i = 0; i < WIDTH; i += 8)
        check(slot, observed[slot], CLEAR, WIDTH - 1, i, 0, 0, 1);
    for (unsigned i = 0; i < WIDTH; i += 8)
        check(slot, observed[slot], COMPARE, WIDTH - 1, i, 0, 0, 1);
}

void apply_image_page(unsigned slot, const uint64_t binding[4], const uint64_t *triples) {
    static const uint64_t grants[COUNT] = {401, 17, 211, 32, 803, 71};
    assert(slot < COUNT);
    struct Binding held = {binding[0], binding[1]};
    struct Binding live = {binding[2], binding[3]};
    assert(live.provider == 73 && live.grant == grants[slot]);
    assert(held.provider == live.provider && held.grant == live.grant);
    if (!pages[slot].extent) {
        initialize(slot, WIDTH, held);
        observed[slot] = live;
        clear_page(slot);
    } else {
        assert(pages[slot].held.provider == held.provider && pages[slot].held.grant == held.grant);
        assert(observed[slot].provider == live.provider && observed[slot].grant == live.grant);
    }

    /* Check every old word before modifying any part of the page. */
    for (unsigned i = 0; i < WIDTH / 8; ++i) {
        const uint64_t *word = triples + 3 * i;
        assert(word[0] == 8 * i);
        check(slot, live, COMPARE, WIDTH - 1, word[0], 0, word[1], 1);
    }
    for (unsigned i = 0; i < WIDTH / 8; ++i) {
        const uint64_t *word = triples + 3 * i;
        check(slot, live, REPLACE, WIDTH - 1, word[0], word[1], word[2], 1);
    }
}

void observe_image_page(unsigned slot, const uint64_t *staged, const unsigned char header[48]) {
    assert(slot < COUNT && pages[slot].extent == WIDTH);
    struct Binding crossed = {observed[slot].provider, observed[slot].grant + 1};
    check(slot, crossed, COMPARE, WIDTH - 1, 0, 0, staged[0], 0);
    for (unsigned i = 0; i < WIDTH / 8; ++i)
        check(slot, observed[slot], COMPARE, WIDTH - 1, 8 * i, 0, staged[i], 1);
    assert(fwrite(pages[slot].bytes + 1, WIDTH, 1, stdout) == 1);
    observe_image_binding(slot, header, observed[slot].provider, observed[slot].grant, WIDTH - 1);
}

void release_image_page(unsigned slot, const unsigned char header[48]) {
    assert(slot < COUNT && pages[slot].extent == WIDTH);
    clear_page(slot);
    retire_image_binding(slot, header, observed[slot].provider, observed[slot].grant, WIDTH - 1);
    pages[slot].extent = 0;
    pages[slot].held = observed[slot] = (struct Binding){0};
}

void check_image_pages(unsigned held, unsigned pieces, unsigned reads) {
    /* Two passes each to prepare, retire and write. Each read also
       includes a single comparison against the wrong grant. */
    assert(accepted == (held * 4 + pieces * 2 + reads) * (WIDTH / 8) && refused == reads);
    for (unsigned slot = 0; slot < COUNT; ++slot) {
        assert(!pages[slot].extent && !pages[slot].held.grant && !observed[slot].grant);
        assert(!pages[slot].held.provider && !observed[slot].provider);
        for (unsigned i = 1; i <= WIDTH; ++i)
            assert(pages[slot].bytes[i] == 0);
    }
}

int test_image_page(void) {
    const struct Binding live = {UINT64_MAX, 101}, other = {UINT64_MAX, 102};
    const struct Binding stale = {7, 101}, missing = {0, 101}, empty = {1, 0};
    const uint64_t data = UINT64_C(0xff80706050403020);
    initialize(0, 16, live);
    initialize(1, 16, other);
    initialize(2, 24, live);
    initialize(3, 4, live);
    initialize(4, 8, missing);
    initialize(5, 8, empty);
    check(0, live, CLEAR, 15, 0, 0, 0, 1);
    check(0, live, CLEAR, 15, 8, 0, 0, 1);
    check(0, live, COMPARE, 15, 0, 0, 0, 1);
    check(0, live, COMPARE, 15, 8, 0, 0, 1);
    check(0, live, REPLACE, 15, 8, 0, data, 1);
    check(0, live, COMPARE, 15, 8, 0, data, 1);
    check(0, other, CLEAR, 15, 8, 0, 0, 0);
    check(0, stale, REPLACE, 15, 8, data, 0, 0);
    check(1, live, COMPARE, 15, 8, 0, UINT64_C(0xa5a5a5a5a5a5a5a5), 0);
    check(0, live, REPLACE, 15, 8, data - 1, 0, 0);
    check(0, live, COMPARE, 15, 8, 0, data - 1, 0);
    check(0, live, COMPARE, 15, 8, 1, data, 0);
    check(0, live, CLEAR, 15, 8, 1, 0, 0);
    check(0, live, CLEAR, 15, 8, 0, 1, 0);
    check(0, live, 3, 15, 8, data, 0, 0);
    check(0, live, CLEAR, 15, 1, 0, 0, 0);
    check(0, live, CLEAR, 15, 16, 0, 0, 0);
    check(0, live, CLEAR, 15, UINT64_MAX - 7, 0, 0, 0);
    check(0, live, CLEAR, 7, 0, 0, 0, 0);
    check(2, live, CLEAR, 23, 0, 0, 0, 0);
    check(3, live, CLEAR, 3, 0, 0, 0, 0);
    check(4, missing, CLEAR, 7, 0, 0, 0, 0);
    check(5, empty, CLEAR, 7, 0, 0, 0, 0);
    check(0, live, REPLACE, 15, 8, data, UINT64_MAX, 1);
    check(0, live, COMPARE, 15, 8, 0, UINT64_MAX, 1);
    check(0, live, CLEAR, 15, 8, 0, 0, 1);
    check(0, live, COMPARE, 15, 8, 0, 0, 1);
    printf("page accepted=%u refused=%u\n", accepted, refused);
    return 0;
}
