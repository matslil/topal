#ifndef TOPAL_TEST_IMAGE_BINDINGS_H
#define TOPAL_TEST_IMAGE_BINDINGS_H

#include <stdint.h>

int test_image_binding(void);
void initialize_image_bindings(void);
enum BindingResult { BINDING_OK = 0, UNSUPPORTED_RIGHTS = 2, REFUSED_BINDING = 3 };
enum BindingResult accept_image_binding(unsigned slot, const uint64_t offer[8],
                                        const uint64_t binding[4], const uint64_t rights[3]);
void observe_image_binding(unsigned slot, const unsigned char header[48],
                           uint64_t provider, uint64_t grant, uint64_t last);
void retire_image_binding(unsigned slot, const unsigned char header[48],
                          uint64_t provider, uint64_t grant, uint64_t last);
void check_image_bindings(unsigned held, unsigned pieces, unsigned reads, unsigned rejections);

#endif
