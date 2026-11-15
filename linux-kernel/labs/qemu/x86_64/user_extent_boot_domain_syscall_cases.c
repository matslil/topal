/* TOPAL-SYSTEMS-BOOT-DOMAIN-PROVIDER-FATAL-001.
 * An ordinary getpid request reaches the compiler-owned kernel failure probe.
 * This application writes no signal/global state and patches no instruction.
 * Any syscall return is unexpected in the selected fatal qualification case. */
typedef unsigned long word;
extern long topal_test_syscall3(word,word,word,word);

long topal_user_extent_boot_domain_syscall_cases(void) {
    long pid=topal_test_syscall3(39,0,0,0);
    return pid>0 ? 29902 : 29903;
}

/* The existing direct-entry adapter calls this symbol before the synthetic
 * ABI startup sequence. Do not let an unexpected return fall into that prefix
 * and supply a later, unrelated getpid call as the test's evidence. */
long topal_process_exec_entry(const word *initial) {
    (void)initial;
    long status=topal_user_extent_boot_domain_syscall_cases();
    topal_test_syscall3(231,(word)status,0,0);
    for (;;) {
        /* Returning from exit_group is also a failed application disposition. */
    }
}
