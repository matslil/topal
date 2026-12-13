//! LK-X64-STAT-DEVICE-001, TOPAL-SYSTEMS-USER-FSTAT-001.

// The provider starts with a cleared 144-byte record. Keep the containing
// device at offset zero clear. Other owners supply their own device/inode.
// Group equal values so the reusable provider loads each only once.
pub(crate) const DEFAULTS: &[(u32, &[u8])] = &[(1, &[8, 16]), (4096, &[56])];
pub(crate) const CHARACTER: &[(u32, &[u8])] = &[
    (0o20600, &[24]),
    (topal_semantics::LINUX_X86_64_TTYS0_RDEV as u32, &[40]),
];

pub(crate) fn fields() -> impl Iterator<Item = (u8, u32)> {
    DEFAULTS
        .iter()
        .chain(CHARACTER)
        .flat_map(|&(value, offsets)| offsets.iter().map(move |&offset| (offset, value)))
}

#[cfg(test)]
mod tests {
    use topal_language::compiler::{
        CompilerSystemsDisposition, CompilerSystemsTargetSelection, analyze_systems_for_compiler,
    };

    const CURRENT: &str = include_str!("../../../linux-kernel/kernel/arch/x86_64/toolchain-gate.t");

    #[test]
    fn console_record_uses_native_device_fields() {
        // Independent LP64 bytes, including every reserved byte.
        let mut expected = [0_u8; 144];
        expected[8] = 1;
        expected[16] = 1;
        expected[24..26].copy_from_slice(&[0x80, 0x21]);
        expected[40..42].copy_from_slice(&[64, 4]);
        expected[57] = 16;
        let mut staged = [0_u8; 144];
        for (offset, value) in super::fields() {
            let start = usize::from(offset);
            assert_eq!(start % 8, 0);
            assert_eq!(&staged[start..start + 8], &[0; 8]);
            staged[start..start + 8].copy_from_slice(&u64::from(value).to_le_bytes());
        }
        assert_eq!(staged, expected);
    }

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
            assert_eq!(
                (console_device, console_inode, console_mode),
                (0, 1, 0o20600)
            );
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
