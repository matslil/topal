//! Native terminal-entry building blocks; no public/native qualification yet.
use crate::CompileError;
use object::write::{Object, Relocation, Symbol, SymbolSection};
use object::{
    Architecture, BinaryFormat, Endianness, RelocationEncoding, RelocationFlags, RelocationKind,
    SectionKind, SymbolFlags, SymbolKind, SymbolScope,
};

pub(crate) const ROLE: &str = "boot-domain-fault-entry";
pub(crate) const TABLE: &str = "topal_x86_boot_domain_vectors_v1";
pub(crate) const HANDLER: &str = "topal_x86_boot_domain_fault_entry_v1";
pub(crate) const STRIDE: u64 = 32;
pub(crate) const VECTORS: u64 = 256;
pub(crate) const FRAME_WORDS: u64 = 7;
pub(crate) const ENTRY_STACK_BYTES: u64 = FRAME_WORDS * 8 + 15 + 8;

// Pinned QEMU 10.2.2 qemu64-v1 frame profile. Its exception_has_error_code
// supplies these seven cases. This is not a qualification of CET, #VC/#SX,
// arbitrary hardware, software INT entry, or other architectures.
pub(crate) const ERROR_VECTORS: [u64; 7] = [8, 10, 11, 12, 13, 14, 17];

pub(crate) const JOURNAL: &str = "topal_x86_boot_domain_failure_v1";
pub(crate) const RUNTIME_ROLE: &str = "boot-domain-runtime";
pub(crate) const ABORT: &str = "topal_x86_boot_domain_abort_v1";
pub(crate) const CONSTRUCTOR_ROLE: &str = "boot-domain-constructor";
pub(crate) const TABLE_ROLE: &str = "image-tables-domain";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(crate) enum Mode {
    Healthy = 0,
    KernelFault = 1,
    UserspaceFault = 2,
    UnqualifiedRoot = 3,
}

pub(crate) fn table_support(runtime: String) -> String {
    let range = "  call void @e.range(i64 %journal,i64 256)\n";
    let zero = "  call void @k.image.verify_zero(i64 %journal,i64 32)\n";
    assert_eq!(runtime.matches(range).count(), 1);
    assert_eq!(runtime.matches(zero).count(), 1);
    runtime.replacen(range, &format!("{range}  call void @e.range(i64 ptrtoint (ptr @{JOURNAL} to i64),i64 2048)\n"), 1)
        .replacen(zero, &format!("{zero}  call void @k.image.verify_zero(i64 ptrtoint (ptr @{JOURNAL} to i64),i64 256)\n"), 1)
        + &format!("\n@{JOURNAL} = global [256 x i64] zeroinitializer,align 8\n")
}

#[path = "systems_boot_domain_constructor.rs"]
pub(crate) mod constructor;

#[path = "systems_boot_domain_user_probe.rs"]
pub(crate) mod user_probe;

#[path = "systems_boot_domain_contract.rs"]
mod contract;
pub(crate) use contract::contract;
pub(crate) use contract::contract_anchored;
pub(crate) use contract::contract_retained;

#[path = "systems_boot_domain_inspection.rs"]
mod inspection;
pub(crate) use inspection::inspect_runtime;
pub(crate) use inspection::inspect_syscall_runtime;
pub(crate) use inspection::inspect_returned_writer_runtime;

#[path = "systems_boot_domain_context.rs"]
pub(crate) mod context;

#[path = "systems_boot_domain_syscall_context.rs"]
pub(crate) mod syscall_context;

#[path = "systems_boot_domain_returned_resource.rs"]
pub(crate) mod returned_resource;

#[path = "systems_boot_domain_returned_adoption.rs"]
pub(crate) mod returned_adoption;

#[path = "systems_boot_domain_returned_rejection.rs"]
pub(crate) mod returned_rejection;

#[path = "systems_boot_domain_returned_content.rs"]
pub(crate) mod returned_content;

#[path = "systems_boot_domain_returned_writers.rs"]
pub(crate) mod returned_writers;

#[path = "systems_boot_domain_entry_anchor.rs"]
pub(crate) mod entry_anchor;

#[path = "systems_boot_domain_returned_view.rs"]
pub(crate) mod returned_view;

#[path = "systems_boot_domain_normalized_view.rs"]
pub(crate) mod normalized_view;

#[path = "systems_boot_domain_phase_selection.rs"]
pub(crate) mod phase_selection;

#[path = "systems_boot_domain_returned_terminal.rs"]
pub(crate) mod returned_terminal;

#[path = "systems_boot_domain_terminal_reentry.rs"]
pub(crate) mod terminal_reentry;

#[path = "systems_boot_domain_record_reentry.rs"]
pub(crate) mod record_reentry;

#[path = "systems_boot_domain_retained_entry.rs"]
pub(crate) mod retained_entry;

#[path = "systems_boot_domain_retained_native.rs"]
pub(crate) mod retained_native;

#[cfg(test)]
#[path = "systems_boot_domain_double_fault.rs"]
pub(crate) mod double_fault;

#[cfg(test)]
#[path = "systems_boot_domain_double_native.rs"]
pub(crate) mod double_native;

#[cfg(test)]
#[path = "systems_boot_domain_returned_native.rs"]
pub(crate) mod returned_native;

pub(crate) fn runtime() -> String {
    runtime_for(None).unwrap()
}

pub(crate) fn runtime_for(
    owners: Option<&crate::systems_user_extent::Owners>,
) -> Result<String, CompileError> {
    Ok(include_str!("runtime/kernel_boot_domain_failure.ll").to_owned() + &context::llvm(owners)?)
}

#[path = "systems_boot_domain_exception_layout.rs"]
pub(crate) mod layout;

pub(crate) fn vector_name(vector: u64) -> String {
    format!("topal_x86_boot_domain_vector_{vector}_v1")
}

pub(crate) fn vector_object() -> Result<Vec<u8>, CompileError> {
    vector_object_selected(HANDLER, false)
}

pub(super) fn anchored_vector_object() -> Result<Vec<u8>, CompileError> {
    vector_object_selected(entry_anchor::ENTRY, true)
}

fn vector_object_selected(handler_name: &str, root_anchor: bool) -> Result<Vec<u8>, CompileError> {
    let invalid = |error: String| CompileError::Tool(error);
    let mut file = Object::new(BinaryFormat::Elf, Architecture::X86_64, Endianness::Little);
    let text = file.add_section(
        Vec::new(),
        b".text.topal.boot.domain.vectors".to_vec(),
        SectionKind::Text,
    );
    let handler = file.add_symbol(Symbol {
        name: handler_name.as_bytes().to_vec(),
        value: 0,
        size: 0,
        kind: SymbolKind::Text,
        scope: SymbolScope::Unknown,
        weak: false,
        section: SymbolSection::Undefined,
        flags: SymbolFlags::None,
    });
    file.add_section(Vec::new(), b".note.GNU-stack".to_vec(), SectionKind::Other);
    let mut code = Vec::new();
    let mut calls = Vec::new();
    for vector in 0..VECTORS {
        let start = code.len();
        // Every caller has the selected hardware IST owner. No user-stack
        // access, TLS, SWAPGS, floating point, or ordinary return is admitted.
        code.extend_from_slice(&[0xfc, 0xfa]); // establish DF/IF before compiled code
        if !ERROR_VECTORS.contains(&vector) {
            code.extend_from_slice(&[0x6a, 0]); // synthetic error word
        }
        code.push(0x68);
        code.extend_from_slice(&(vector as u32).to_le_bytes());
        code.extend_from_slice(&[0x48, 0x89, 0xe6]); // RSI -> vector,error,RIP,CS,RFLAGS,RSP,SS
        code.push(0xbf);
        code.extend_from_slice(&(vector as u32).to_le_bytes());
        if root_anchor {
            // Preserve interrupted R15 before the first compiled instruction
            // can allocate it for another purpose. This raw value is no owner.
            code.extend_from_slice(&[0x4c, 0x89, 0xfa]); // RDX <- R15
        }
        code.extend_from_slice(&[0x48, 0x83, 0xe4, 0xf0, 0xe8]);
        calls.push(code.len() as u64);
        code.extend_from_slice(&[0; 4]);
        code.extend_from_slice(&[0x0f, 0x0b]); // a miscompiled returning handler cannot resume the caller
        assert!(code.len() - start <= STRIDE as usize);
        code.resize(start + STRIDE as usize, 0x90);
        file.add_symbol(Symbol {
            name: vector_name(vector).into_bytes(),
            value: start as u64,
            size: STRIDE,
            kind: SymbolKind::Text,
            scope: SymbolScope::Linkage,
            weak: false,
            section: SymbolSection::Section(text),
            flags: SymbolFlags::None,
        });
    }
    file.append_section_data(text, &code, STRIDE);
    file.add_symbol(Symbol {
        name: TABLE.as_bytes().to_vec(),
        value: 0,
        size: VECTORS * STRIDE,
        kind: SymbolKind::Text,
        scope: SymbolScope::Linkage,
        weak: false,
        section: SymbolSection::Section(text),
        flags: SymbolFlags::None,
    });
    for offset in calls {
        file.add_relocation(
            text,
            Relocation {
                offset,
                symbol: handler,
                addend: -4,
                flags: RelocationFlags::Generic {
                    kind: RelocationKind::PltRelative,
                    encoding: RelocationEncoding::X86Branch,
                    size: 32,
                },
            },
        )
        .map_err(|e| invalid(e.to_string()))?;
    }
    file.write().map_err(|e| invalid(e.to_string()))
}

pub(crate) fn inspect_vectors(bytes: &[u8]) -> Result<serde_json::Value, CompileError> {
    if bytes != vector_object()?.as_slice() {
        return Err(CompileError::Tool(
            "E-SYSTEMS-BOOT-DOMAIN-FAULT: changed compiler vector object".into(),
        ));
    }
    Ok(serde_json::json!({
        "role":ROLE,"object_sha256":crate::artifact::sha256(bytes),
        "scope":"Pinned-frame compiler object evidence; no native exception or domain qualification",
        "frame_profile":"qemu-10.2.2/qemu64-v1/long-mode-hardware-interrupt",
        "vectors":VECTORS,"stride":STRIDE,"hardware_error_vectors":ERROR_VECTORS,
        "normalized_frame_words":["vector","error","rip","cs","rflags","rsp","ss"],
        "entry_stack_bytes":ENTRY_STACK_BYTES,"handler":HANDLER,
        "public_source_initialization":false,"native_execution":false,"production_qualified":false,
    }))
}

#[cfg(test)]
#[path = "systems_boot_domain_failure_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "systems_boot_domain_native_tests.rs"]
mod native_tests;

#[cfg(test)]
#[path = "systems_boot_participant_source_lowering.rs"]
mod source_lowering;
