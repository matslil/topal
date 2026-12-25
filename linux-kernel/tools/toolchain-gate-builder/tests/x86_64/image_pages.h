#ifndef TOPAL_TEST_IMAGE_PAGES_H
#define TOPAL_TEST_IMAGE_PAGES_H

#include <stdint.h>

int test_image_page(void);
void apply_image_page(unsigned slot, const uint64_t binding[4], const uint64_t *triples);
void observe_image_page(unsigned slot, const uint64_t *staged, const unsigned char header[48]);
void release_image_page(unsigned slot, const unsigned char header[48]);
void check_image_pages(unsigned held, unsigned pieces, unsigned reads);

#endif
