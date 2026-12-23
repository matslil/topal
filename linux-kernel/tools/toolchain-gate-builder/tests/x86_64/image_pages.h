#ifndef TOPAL_TEST_IMAGE_PAGES_H
#define TOPAL_TEST_IMAGE_PAGES_H

#include <stdint.h>

int test_image_page(void);
void apply_image_page(unsigned slot, const uint64_t binding[4], const uint64_t *triples);
void observe_image_page(unsigned slot, const uint64_t *staged);
void release_image_page(unsigned slot);
void check_image_page_counts(void);

#endif
