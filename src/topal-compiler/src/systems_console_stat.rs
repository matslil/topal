//! LK-X64-STAT-DEVICE-001, TOPAL-SYSTEMS-USER-FSTAT-001.

#[cfg(test)]
mod tests {
    use topal_language::compiler::{
        CompilerSystemsDisposition, CompilerSystemsTargetSelection, analyze_systems_for_compiler,
    };

    const CURRENT: &str = include_str!("../../../linux-kernel/kernel/arch/x86_64/toolchain-gate.t");

    #[test]
    fn console_identity_matches_every_checked_root() {
        let target = CompilerSystemsTargetSelection::initial_x86_64_qemu();
        for source in [
            CURRENT,
            include_str!("../../../linux-kernel/labs/qemu/x86_64/pre-frame-kernel-root.t"),
            include_str!("../../../linux-kernel/labs/qemu/x86_64/tail-kernel-root.t"),
        ] {
            let program = analyze_systems_for_compiler(source, &target).unwrap();
            let CompilerSystemsDisposition::DispatchInitialUserSyscall {
                console_device,
                console_inode,
                console_mode,
                console_special_device,
                ..
            } = program.user_syscall.handler.disposition
            else {
                panic!("missing initial syscall policy");
            };
            assert_eq!((console_device, console_inode, console_mode), (0, 1, 0o20600));
            assert_eq!(console_special_device, 0x0440);
        }
    }

    #[test]
    fn stale_device_identity_is_rejected_at_both_boundaries() {
        let target = CompilerSystemsTargetSelection::initial_x86_64_qemu();
        let stale = CURRENT.replace(
            "console-special-device is 1088,",
            "console-special-device is 17408,",
        );
        assert_ne!(stale, CURRENT);
        let error = analyze_systems_for_compiler(&stale, &target).unwrap_err();
        assert_eq!(error.code, "E-SYSTEMS-USER-CONTEXT");

        let mut program = analyze_systems_for_compiler(CURRENT, &target).unwrap();
        topal_semantics::validate_systems_program(&program).unwrap();
        let CompilerSystemsDisposition::DispatchInitialUserSyscall {
            console_special_device,
            ..
        } = &mut program.user_syscall.handler.disposition
        else {
            panic!("missing initial syscall policy");
        };
        *console_special_device = 0x4400;
        let error = topal_semantics::validate_systems_program(&program).unwrap_err();
        assert_eq!(error.code, "E-SYSTEMS-USER-CONTEXT");
    }
}
