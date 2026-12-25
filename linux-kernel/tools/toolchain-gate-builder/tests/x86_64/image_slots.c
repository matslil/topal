/* TK-LINUX-ELF-SLOT-BYTES-001. Ordinary process arrays only. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "image_pages.h"
#include "image_bindings.h"

#ifdef NDEBUG
#error slot comparisons require assertions
#endif

struct Control;
typedef uint64_t (*Entry)(struct Control *, uint64_t, uint64_t, const uint64_t *, uint64_t);
extern uint64_t topal_kernel_region_frame_apply_v1(struct Control *, uint64_t, uint64_t,
                                                  const uint64_t *, uint64_t);
struct Control {
    Entry code;
    uint64_t owner, generation, active;
    unsigned char *base;
    uint64_t count, writable, issued;
};
_Static_assert(sizeof(struct Control) == 64, "framed action control");

static _Alignas(16) unsigned char arena[65536];
enum { SLOTS = 6 };
static uint64_t cursor, generations[SLOTS];
static unsigned accepted, refused;

_Noreturn void topal_kernel_region_frame_abort_v1(void) {
    abort();
}

void *topal_kernel_region_frame_allocate_v1(uint64_t bytes) {
    assert(cursor >= 32 && bytes && bytes <= sizeof arena);
    uint64_t start = cursor;
    cursor += (bytes + 7) & ~UINT64_C(7);
    assert(cursor <= SOURCE_BOUND && cursor <= sizeof arena);
    return arena + start;
}

enum { BEGIN, WRITE, VERIFY, COMPARE, ERASE };
struct Key {
    uint64_t life, generation, first, slot, page, base, width, ticket;
};

/* Deliberately unaligned. Check the entire surrounding array on every call. */
enum { CAPACITY = 1 + 64 + 4096 + 1 };
static unsigned char pages[SLOTS][CAPACITY], copies[SLOTS][CAPACITY];
static unsigned char *storage = pages[0], *expected = copies[0];
static uint64_t extent;
static unsigned selected;

static void select_slot(unsigned slot) {
    assert(slot < SLOTS);
    selected = slot;
    storage = pages[slot];
    expected = copies[slot];
}

static void reset(uint64_t width) {
    extent = 64 + width;
    assert(extent <= CAPACITY - 2);
    memset(storage, 0xa5, CAPACITY);
    memset(storage + 1, 0, extent);
    memcpy(expected, storage, CAPACITY);
}

static void encode(uint64_t offset, uint64_t value) {
    assert(offset + 8 <= extent);
    for (unsigned i = 0; i < 8; ++i)
        expected[1 + offset + i] = (unsigned char)(value >> (8 * i));
}

/* Compute the byte changes for known successes independently of admission. */
static void expect_change(struct Key k, unsigned op, uint64_t offset, uint64_t value) {
    switch (op) {
    case BEGIN:
        encode(0, k.life);
        encode(8, k.generation);
        encode(16, k.first);
        encode(24, k.slot);
        encode(32, k.page);
        encode(40, k.base);
        encode(48, k.ticket);
        encode(56, 0);
        break;
    case WRITE:
        encode(64 + offset, value);
        encode(56, offset + 8);
        break;
    case VERIFY:
        encode(56, k.width + offset + 8);
        break;
    case COMPARE:
        break;
    case ERASE:
        encode(64 + offset, 0);
        if (offset + 8 == k.width)
            memset(expected + 1, 0, 64);
        else
            encode(56, 2 * k.width + offset + 8);
        break;
    default:
        abort();
    }
}

static void check(struct Key k, unsigned op, uint64_t offset, uint64_t prior, uint64_t value,
                  uint64_t want) {
    uint64_t words[] = {op, k.life, k.generation, k.first, k.slot, k.page, k.base,
                        k.width - 1, k.ticket, offset, prior, value};
    const uint64_t owner = 42 + selected;
    struct Control c = {.code = topal_kernel_region_frame_apply_v1, .owner = owner,
                        .generation = generations[selected], .base = storage + 1, .count = extent,
                        .writable = 1};
    cursor = 32;
    const uint64_t epoch = ++generations[selected];
    uint64_t result = c.code(&c, owner, epoch, words, sizeof words / sizeof words[0]);
    memset(words, 0, sizeof words);
    memset(arena, 0, sizeof arena);
    cursor = 0;
    assert(!c.code && !c.owner && c.generation == epoch && !c.active && !c.base);
    assert(!c.count && !c.writable && !c.issued);
    if (want) {
        expect_change(k, op, offset, value);
        ++accepted;
    } else {
        ++refused;
    }
    if (result != want || memcmp(pages, copies, sizeof pages)) {
        fprintf(stderr, "slot call %llu operation %u offset %llu expected %llu got %llu\n",
                (unsigned long long)epoch, op, (unsigned long long)offset,
                (unsigned long long)want, (unsigned long long)result);
        abort();
    }
}

static void retire(struct Key k, uint64_t start) {
    for (uint64_t i = start; i < k.width; i += 8)
        check(k, ERASE, i, 0, 0, 1);
    for (uint64_t i = 0; i < extent; ++i)
        assert(storage[1 + i] == 0);
    check(k, COMPARE, 0, 0, 0, 0);
}

static void split_file(void) {
    struct Key k = {31, 8, 21, 0, 21, 256, 128, 21};
    const uint64_t data = UINT64_C(0xff80706050403020);
    reset(k.width);
    check(k, BEGIN, 0, 0, 0, 1);
    check(k, BEGIN, 0, 0, 0, 0);
    check(k, WRITE, 8, 0, data, 0);
    check(k, WRITE, 1, 0, data, 0);
    check(k, WRITE, 0, 1, data, 0);
    check(k, VERIFY, 0, 0, 0, 0);
    for (uint64_t i = 0; i < k.width; i += 8)
        check(k, WRITE, i, 0, i == 0 ? data : 0, 1);
    check(k, WRITE, k.width, 0, 0, 0);
    check(k, VERIFY, 0, 0, data - 1, 0);
    check(k, VERIFY, 8, 0, 0, 0);
    check(k, COMPARE, 0, 0, data, 0);
    for (uint64_t i = 0; i < k.width; i += 8)
        check(k, VERIFY, i, 0, i == 0 ? data : 0, 1);
    check(k, COMPARE, 0, 0, data, 1);
    check(k, COMPARE, 0, 0, data - 1, 0);
    check(k, COMPARE, 0, 1, data, 0);
    check(k, 5, 0, 0, 0, 0);
    struct Key stale = k;
    stale.ticket = 23;
    check(stale, BEGIN, 0, 0, 0, 0);
    for (k.ticket = 22; k.ticket <= 23; ++k.ticket) {
        check(k, BEGIN, 0, 0, 0, 1);
        check(k, WRITE, 0, 0, data, 0);
        check(k, WRITE, 0, data, data, 1);
        /* Second read, then a zero fill which changes no bytes. */
        check(k, WRITE, 8, k.ticket == 22 ? 0 : UINT64_MAX, UINT64_MAX, 1);
        for (uint64_t i = 16; i < k.width; i += 8)
            check(k, WRITE, i, 0, 0, 1);
        for (uint64_t i = 0; i < k.width; i += 8)
            check(k, VERIFY, i, 0, i == 0 ? data : i == 8 ? UINT64_MAX : 0, 1);
    }
    k.ticket = 23;
    check(k, COMPARE, 8, 0, UINT64_MAX, 1);
    check(k, ERASE, 8, 0, 0, 0);
    check(k, ERASE, 0, 0, 0, 1);
    check(k, ERASE, 0, 0, 0, 0);
    check(k, COMPARE, 8, 0, UINT64_MAX, 0);
    check(k, WRITE, 8, UINT64_MAX, 0, 0);
    retire(k, 8);
}

static void stack_page(void) {
    struct Key k = {31, 8, 11, 3, 15, 61440, 4096, 15};
    reset(k.width);
    check(k, BEGIN, 0, 0, 0, 1);
    for (uint64_t i = 0; i < k.width; i += 8)
        check(k, WRITE, i, 0, i + 1, 1);
    for (uint64_t i = 0; i < k.width; i += 8)
        check(k, VERIFY, i, 0, i + 1, 1);
    for (uint64_t i = 0; i < k.width; i += 8)
        check(k, COMPARE, i, 0, i + 1, 1);
    struct Key changed[] = {
        {32, 8, 11, 3, 15, 61440, 4096, 15}, {31, 9, 11, 3, 15, 61440, 4096, 15},
        {31, 8, 12, 3, 15, 61440, 4096, 15}, {31, 8, 11, 2, 15, 61440, 4096, 15},
        {31, 8, 11, 3, 14, 61440, 4096, 15}, {31, 8, 11, 3, 15, 65536, 4096, 15},
        {31, 8, 11, 3, 15, 61440, 2048, 15}, {31, 8, 11, 3, 15, 61440, 4096, 16}
    };
    for (size_t j = 0; j < sizeof changed / sizeof changed[0]; ++j) {
        check(changed[j], COMPARE, 0, 0, 1, 0);
        check(changed[j], ERASE, 0, 0, 0, 0);
    }
    retire(k, 0);
}

static void interrupted_page(void) {
    struct Key k = {31, 8, 21, 1, 24, 384, 128, 24};
    reset(k.width);
    check(k, BEGIN, 0, 0, 0, 1);
    check(k, WRITE, 0, 0, UINT64_MAX, 1);
    check(k, COMPARE, 0, 0, UINT64_MAX, 0);
    struct Key next = k;
    ++next.ticket;
    check(next, BEGIN, 0, 0, 0, 0);
    retire(k, 0);

    /* Reject dirty header and payload independently. */
    next.page = next.ticket;
    storage[1 + 56] = expected[1 + 56] = 8;
    check(next, BEGIN, 0, 0, 0, 0);
    storage[1 + 56] = expected[1 + 56] = 0;
    storage[1 + 64] = expected[1 + 64] = 9;
    check(next, BEGIN, 0, 0, 0, 1);
    check(next, WRITE, 0, 9, 0, 0);
    check(next, WRITE, 0, 0, 0, 0);
    retire(next, 0);
}

static void boundaries(void) {
    struct Key invalid[] = {
        {0, 8, 21, 0, 21, 0, 8, 21}, {31, 0, 21, 0, 21, 0, 8, 21},
        {31, 8, 0, 0, 0, 0, 8, 0}, {31, 8, 21, 0, 22, 0, 8, 22},
        {31, 8, 21, 2, 22, 0, 8, 22}, {31, 8, 21, 0, 21, 1, 8, 21},
        {31, 8, 21, 0, 21, UINT64_MAX - 7, 8, 21},
        {31, 8, 21, 0, 21, 0, 0, 21}, {31, 8, 21, 0, 21, 0, 4, 21},
        {31, 8, 21, 0, 21, 0, 24, 21}
    };
    for (size_t j = 0; j < sizeof invalid / sizeof invalid[0]; ++j) {
        reset(invalid[j].width);
        check(invalid[j], BEGIN, 0, 0, 0, 0);
    }
    struct Key k = {UINT64_MAX, 1, UINT64_MAX, 0, UINT64_MAX, 0, 8, UINT64_MAX};
    reset(7);
    check(k, BEGIN, 0, 0, 0, 0);
    reset(9);
    check(k, BEGIN, 0, 0, 0, 0);
    reset(8);
    check(k, BEGIN, 0, 0, 1, 0);
    check(k, BEGIN, 0, 0, 0, 1);
    check(k, WRITE, 0, 0, 0, 1);
    check(k, VERIFY, 0, 0, 0, 1);
    check(k, COMPARE, 0, 0, 0, 1);
    retire(k, 0);
}

static void retire_loader(const struct Key last[2]) {
    for (unsigned slot = 0; slot < 2; ++slot) {
        select_slot(slot);
        retire(last[slot], 0);
    }
}

/* The integration case supplies only typed scalar data from slot-offers.t.
   The test fixes the number of transfers, extents and operation order. */
static int loader_pages(void) {
    uint64_t offers[4][8 + 16 * 3];
    struct Key last[2];
    select_slot(1);
    reset(128);
    select_slot(0);
    reset(128);
    for (unsigned piece = 0; piece < 4; ++piece) {
        /* Wait for the next loader decision before touching either page. */
        if (fread(offers[piece], sizeof offers[piece], 1, stdin) != 1) {
            if (piece) {
                select_slot(0);
                retire(last[0], 0);
            }
            return 1;
        }
        const uint64_t *p = offers[piece];
        assert(p[0] == 31 && p[1] == 8 && p[2] == 21 && p[3] == (piece == 3));
        assert(p[4] == (piece == 3 ? 24 : 21) && p[5] == (piece == 3 ? 384 : 256));
        assert(p[6] == 127 && p[7] == 21 + piece);
        struct Key k = {p[0], p[1], p[2], p[3], p[4], p[5], p[6] + 1, p[7]};
        select_slot((unsigned)k.slot);
        last[k.slot] = k;
        check(k, BEGIN, 0, 0, 0, 1);
        for (unsigned op = WRITE; op <= COMPARE; ++op) {
            for (unsigned i = 0; i < 16; ++i) {
                const uint64_t *word = p + 8 + 3 * i;
                assert(word[0] == 8 * i);
                check(k, op, word[0], op == WRITE ? word[1] : 0, word[2], 1);
            }
        }
        assert(fwrite(storage + 1, extent, 1, stdout) == 1);
        assert(fflush(stdout) == 0);
    }
    /* A request must match both held slots before either is returned. */
    uint64_t request[5];
    if (fread(request, sizeof request, 1, stdin) != 1) {
        retire_loader(last);
        return 1;
    }
    for (unsigned slot = 0; slot < 2; ++slot) {
        const struct Key k = last[slot];
        if (request[0] != k.life || request[1] != k.generation || request[2] != k.first ||
            request[3] != 2 || request[4] != k.width || k.slot != slot) {
            retire_loader(last);
            return 2;
        }
    }
    /* Recheck the first page after the second is fully stored. */
    for (unsigned slot = 0; slot < 2; ++slot) {
        select_slot(slot);
        check(last[1 - slot], COMPARE, 0, 0, offers[2 + slot][10], 0);
        for (unsigned i = 0; i < 16; ++i)
            check(last[slot], COMPARE, 8 * i, 0, offers[2 + slot][8 + 3 * i + 2], 1);
        assert(fwrite(storage + 1, extent, 1, stdout) == 1);
    }
    /* Hold both slots through the independent inventory comparison. */
    assert(fflush(stdout) == 0);
    assert(getchar() == EOF && !ferror(stdin));
    retire_loader(last);
    assert(accepted == 260 && refused == 4);
    return 0;
}

/* TK-DEC-651. One private reservation for the program, interpreter
   and initial stack. All sizes, operations and indexes are fixed here. */
enum { WORDS = 512 };
static uint64_t contents[SLOTS][WORDS];
static struct Key current[SLOTS];

static void inventory(unsigned start) {
    for (unsigned slot = start; slot < start + 3; ++slot) {
        select_slot(slot);
        check(current[start + (slot - start + 1) % 3], COMPARE, 0, 0, contents[slot][0], 0);
        for (unsigned i = 0; i < WORDS; ++i)
            check(current[slot], COMPARE, 8 * i, 0, contents[slot][i], 1);
        assert(fwrite(storage + 1, extent, 1, stdout) == 1);
        observe_image_page(slot, contents[slot], storage + 1);
    }
}

static void clear_image(unsigned count, unsigned pieces, unsigned rejections) {
    /* Each completed piece returns a read. Once both files are in
       place, each decision reads all three file slots again. */
    static const unsigned reads[] = {0, 1, 2, 3, 7, 11, 15, 22};
    assert(pieces <= 7 && count == pieces - (pieces >= 4));
    for (unsigned slot = 0; slot < count; ++slot) {
        select_slot(slot);
        /* Verify both erasures before retiring the first assignment. */
        unsigned char header[48];
        memcpy(header, storage + 1, sizeof header);
        retire(current[slot], 0);
        release_image_page(slot, header);
    }
    for (unsigned slot = 0; slot < SLOTS; ++slot)
        for (unsigned i = 1; i <= extent; ++i)
            assert(pages[slot][i] == 0);
    unsigned repeated = reads[pieces] - pieces;
    assert(accepted == pieces * (1 + 3 * WORDS) + (repeated + count) * WORDS);
    assert(refused == repeated + count);
    check_image_pages(count, pieces, reads[pieces]);
    check_image_bindings(count, pieces, reads[pieces], rejections);
}

static int withdraw_image(unsigned held, unsigned piece, int reason) {
    clear_image(held, piece, reason == REFUSED_BINDING);
    fprintf(stderr, "retired %u slots after %u transfers\n", held, piece);
    return reason;
}

static int paired_pages(void) {
    const unsigned slots[] = {0, 1, 2, 2, 3, 4, 5};
    const uint64_t bases[] = {12288, 20480, 28672, 53248, 57344, 61440};
    const uint64_t first[] = {11, 12, 13, 15, 16, 17};
    unsigned held = 0;
    initialize_image_bindings();
    for (unsigned slot = 0; slot < SLOTS; ++slot) {
        select_slot(slot);
        reset(4096);
    }
    for (unsigned piece = 0; piece < 7; ++piece) {
        uint64_t p[8 + 3 * WORDS], binding[4], rights[3];
        if (fread(p, sizeof p, 1, stdin) != 1 ||
            fread(binding, sizeof binding, 1, stdin) != 1 ||
            fread(rights, sizeof rights, 1, stdin) != 1)
            return withdraw_image(held, piece, 1);
        unsigned slot = slots[piece];
        assert(p[0] == 31 && p[1] == 8 && p[2] == 11 && p[3] == slot);
        assert(p[4] == first[slot] && p[5] == bases[slot]);
        assert(p[6] == 4095 && p[7] == 11 + piece);
        /* Until the binding is accepted even cleanup must use the previous ticket. */
        enum BindingResult result = accept_image_binding(slot, p, binding, rights);
        if (result != BINDING_OK)
            return withdraw_image(held, piece, result);
        struct Key k = {p[0], p[1], p[2], p[3], p[4], p[5], p[6] + 1, p[7]};
        select_slot(slot);
        current[slot] = k;
        held = slot + 1;
        check(k, BEGIN, 0, 0, 0, 1);
        for (unsigned i = 0; i < WORDS; ++i) {
            const uint64_t *word = p + 8 + 3 * i;
            assert(word[0] == 8 * i && word[1] == contents[slot][i]);
            check(k, WRITE, word[0], word[1], word[2], 1);
            contents[slot][i] = word[2];
        }
        for (unsigned op = VERIFY; op <= COMPARE; ++op)
            for (unsigned i = 0; i < WORDS; ++i)
                check(k, op, 8 * i, 0, contents[slot][i], 1);
        apply_image_page(slot, binding, p + 8);
        assert(fwrite(storage + 1, extent, 1, stdout) == 1);
        observe_image_page(slot, contents[slot], storage + 1);
        if (piece >= 3)
            inventory(0);
        if (piece == 6)
            inventory(3);
        assert(fflush(stdout) == 0);
    }
    assert(getchar() == EOF && !ferror(stdin));
    clear_image(held, 7, 0);
    assert(accepted == 21511 && refused == 21);
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "binding"))
        return test_image_binding();
    if (argc == 2 && !strcmp(argv[1], "page"))
        return test_image_page();
    if (argc == 2 && !strcmp(argv[1], "paired"))
        return paired_pages();
    if (argc == 2 && !strcmp(argv[1], "loader"))
        return loader_pages();
    assert(argc == 1);
    split_file();
    stack_page();
    interrupted_page();
    boundaries();
    printf("accepted=%u refused=%u\n", accepted, refused);
    return 0;
}
