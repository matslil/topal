//! LK-X64-UNAME-001, TOPAL-SYSTEMS-STATIC-PROCESS-UNAME-001.
//! Pure data for the sealed initial and prepared-process adapters.
use crate::CompileError;
use topal_semantics::{LINUX_NEW_UTSNAME_BYTES, LINUX_NEW_UTSNAME_FIELD_BYTES, LinuxUtsName};

// Check the target layout against the extent consumed by the model.
const WIDTH: u16 = 65;
const COUNT: u16 = 6 * WIDTH;
const _: () = assert!(WIDTH as u64 == LINUX_NEW_UTSNAME_FIELD_BYTES);
const _: () = assert!(COUNT as u64 == LINUX_NEW_UTSNAME_BYTES);
pub(crate) const COUNT_LE: [u8; 4] = (COUNT as u32).to_le_bytes();
type Record = [u8; COUNT as usize];

pub(crate) fn initial_bytes() -> Result<Record, CompileError> {
    encode(&LinuxUtsName::initial())
}

fn encode(view: &LinuxUtsName) -> Result<Record, CompileError> {
    let mut record = [0; COUNT as usize];
    for (slot, field) in record.chunks_exact_mut(usize::from(WIDTH)).zip([
        &view.sysname,
        &view.nodename,
        &view.release,
        &view.version,
        &view.machine,
        &view.domainname,
    ]) {
        let bytes = field.as_bytes();
        if bytes.len() >= slot.len() || bytes.contains(&0) {
            return Err(CompileError::Tool(
                "invalid guest uname field length or embedded terminator".into(),
            ));
        }
        slot[..bytes.len()].copy_from_slice(bytes);
    }
    Ok(record)
}

#[cfg(test)]
mod tests {
    use super::*;
    use topal_language::compiler::{
        CompilerSystemsDisposition, CompilerSystemsTargetSelection, analyze_systems_for_compiler,
    };

    const SOURCE: &str = include_str!("../../../linux-kernel/kernel/arch/x86_64/toolchain-gate.t");

    #[test]
    fn guest_identity_uses_all_six_native_slots() {
        let mut expected = [0; 390];
        expected[..5].copy_from_slice(b"Linux");
        expected[65..70].copy_from_slice(b"topal");
        expected[130..141].copy_from_slice(b"7.2.9-topal");
        expected[195..203].copy_from_slice(b"#1 Topal");
        expected[260..266].copy_from_slice(b"x86_64");
        expected[325..331].copy_from_slice(b"(none)");
        assert_eq!(initial_bytes().unwrap(), expected);
        assert_eq!(u32::from_le_bytes(COUNT_LE), 390);
    }

    #[test]
    fn every_field_needs_room_for_its_own_terminator() {
        let mut view = LinuxUtsName::initial();
        view.domainname = "é".repeat(32);
        let bytes = encode(&view).unwrap();
        assert_eq!(&bytes[325..389], view.domainname.as_bytes());
        assert_eq!(bytes[389], 0);
        view.domainname.push('x');
        assert!(encode(&view).is_err());
        view.domainname.clear();
        assert_eq!(&encode(&view).unwrap()[325..], &[0; 65]);
        view.nodename = "a\0b".into();
        assert!(encode(&view).is_err());
    }

    #[test]
    fn profile_checks_each_source_and_model_field_before_encoding() {
        // Only parse and validate data. Do not generate a provider or a guest.
        let target = CompilerSystemsTargetSelection::initial_x86_64_qemu();
        let program = analyze_systems_for_compiler(SOURCE, &target).unwrap();
        topal_semantics::validate_systems_program(&program).unwrap();
        for (index, (name, value)) in [
            ("sysname", "Linux"),
            ("nodename", "topal"),
            ("release", "7.2.9-topal"),
            ("version", "#1 Topal"),
            ("machine", "x86_64"),
            ("domainname", "(none)"),
        ]
        .into_iter()
        .enumerate()
        {
            let field = format!("uname-{name} is \"{value}\"");
            assert_eq!(SOURCE.matches(&field).count(), 1);
            let changed = SOURCE.replace(&field, &format!("uname-{name} is \"other\""));
            let error = analyze_systems_for_compiler(&changed, &target).unwrap_err();
            assert_eq!(error.code, "E-SYSTEMS-USER-CONTEXT", "{name}");

            let mut changed = program.clone();
            let CompilerSystemsDisposition::DispatchInitialUserSyscall {
                uname_sysname,
                uname_nodename,
                uname_release,
                uname_version,
                uname_machine,
                uname_domainname,
                ..
            } = &mut changed.user_syscall.handler.disposition
            else {
                panic!("missing guest identity");
            };
            let fields = [
                uname_sysname,
                uname_nodename,
                uname_release,
                uname_version,
                uname_machine,
                uname_domainname,
            ];
            assert_eq!(fields[index], value);
            fields[index].push('x');
            let error = topal_semantics::validate_systems_program(&changed).unwrap_err();
            assert_eq!(error.code, "E-SYSTEMS-USER-CONTEXT", "{name}");
        }
    }
}
