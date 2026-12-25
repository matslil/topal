/* Ordinary USER stack publication for TOPAL-SYSTEMS-BOOT-DOMAIN-FAILURE-001.
 * The low stack page belongs to the unchanged two-page fixture stack mapping.
 * The AP reads it through the actual retained whole stack owner. */
typedef unsigned long word;

long topal_user_extent_boot_domain_cases(void) {
    __atomic_store_n((word *)0x7fe000,0x544f50414c554d32UL,__ATOMIC_RELEASE);
    for (volatile word guard=0;guard<100000000UL;++guard) {
        /* Stay in ordinary userspace until the real terminal notification. */
    }
    return 29901;
}
