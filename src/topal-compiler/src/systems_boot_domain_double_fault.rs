//! TOPAL-SYSTEMS-BOOT-DOMAIN-DOUBLE-FAULT-PROBE-001. Unselected guest diagnostic.
use crate::CompileError;
use object::write::{Object, StandardSection, Symbol, SymbolSection};
use object::{Architecture, BinaryFormat, Endianness, SectionKind, SymbolFlags, SymbolKind, SymbolScope};

pub(crate) const RULE: &str = "TOPAL-SYSTEMS-BOOT-DOMAIN-DOUBLE-FAULT-PROBE-001";
pub(crate) const ROLE: &str = "boot-domain-double-fault-probe";
pub(crate) const PROBE: &str = "topal_x86_boot_domain_double_fault_probe_v1";
pub(crate) const CODE: [u8; 12] = [
    0x0f, 0x01, 0x1f, // LIDT [RDI]: the qualified ten-byte operand.
    0xb8, 0xf8, 0xff, 0, 0, // MOV EAX,0xfff8: outside the admitted 63-byte GDT.
    0x8e, 0xd0, // MOV SS,AX: intended #GP, not a software INT.
    0x0f, 0x0b, // UD2: unreachable in the qualified provider; never return.
];

pub(crate) fn alternate_idt(slot: u64, low: u64, vectors: u64) -> Result<Vec<u8>, CompileError> {
    let bytes = super::layout::exception_bytes(
        slot,
        low,
        vectors,
        super::layout::boot_gdt(),
        &[0; 4096],
        false,
        true,
    )?;
    let mut idt = bytes[8192..12288].to_vec();
    idt[13 * 16 + 5] &= !0x80;
    Ok(idt)
}

pub(crate) fn probe() -> Result<Vec<u8>, CompileError> {
    let mut file = Object::new(BinaryFormat::Elf, Architecture::X86_64, Endianness::Little);
    let section = file.section_id(StandardSection::Text);
    file.append_section_data(section, &CODE, 16);
    file.add_symbol(Symbol {
        name: PROBE.as_bytes().to_vec(),
        value: 0,
        size: CODE.len() as u64,
        kind: SymbolKind::Text,
        scope: SymbolScope::Linkage,
        weak: false,
        section: SymbolSection::Section(section),
        flags: SymbolFlags::None,
    });
    file.add_section(Vec::new(), b".note.GNU-stack".to_vec(), SectionKind::Other);
    file.write().map_err(|e| CompileError::Tool(e.to_string()))
}

pub(crate) fn inspect_idt(
    bytes: &[u8], slot: u64, low: u64, vectors: u64,
) -> Result<serde_json::Value, CompileError> {
    if bytes != alternate_idt(slot, low, vectors)?.as_slice() {
        return Err(CompileError::Tool(
            "E-SYSTEMS-DOUBLE-FAULT-PROBE: changed alternate IDT".into(),
        ));
    }
    Ok(serde_json::json!({"schema":"topal.boot-domain.double-fault-idt.x86_64/1",
        "rule":RULE,"slot":slot,"low":low,"vectors":vectors,
        "sha256":crate::artifact::sha256(bytes),"bytes":4096,"gates":256,
        "changed_byte":213,"changed_mask":128,"owner_authority":false,
        "native_execution":false,"installed":false}))
}

pub(crate) fn contract() -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.double-fault-probe.x86_64/1",
        "rule":RULE,"role":ROLE,"probe":PROBE,"code_bytes":12,"idtr_argument":"rdi",
        "idt_bytes":4096,"changed_vector":13,"changed_bit":"present",
        "stack_selector":65528,"gdt_limit":63,"expected_vector":8,"expected_error":0,
        "expected_ist":3,"test_only":true,"image_selected":false,
        "owner_authority":false,"native_qualified":false,"public_initialization":false,
        "production_qualified":false})
}

pub(crate) fn inspect(bytes: &[u8]) -> Result<serde_json::Value, CompileError> {
    if bytes != probe()?.as_slice() {
        return Err(CompileError::Tool(
            "E-SYSTEMS-DOUBLE-FAULT-PROBE: changed closed diagnostic object".into(),
        ));
    }
    Ok(serde_json::json!({"role":ROLE,"object_sha256":crate::artifact::sha256(bytes),
        "double_fault_probe":contract(),"native_execution":false,
        "stack_accesses":0,"calls":0,"returns":0,"relocations":0,
        "shared_memory_stores":0,"actual_vm_runs":0}))
}

#[path = "systems_boot_domain_double_fault_tests.rs"]
mod tests;
