//! TOPAL-SYSTEMS-BOOT-DOMAIN-RETAINED-ENTRY-001. Unselected provider component.
use crate::CompileError;
use object::write::{Object, Relocation, Symbol, SymbolSection};
use object::{
    Architecture, BinaryFormat, Endianness, RelocationEncoding, RelocationFlags, RelocationKind,
    SectionKind, SymbolFlags, SymbolKind, SymbolScope,
};

pub(crate) const ROLE: &str = "boot-domain-retained-fault-entry";
pub(crate) const COPY: &str = "topal_x86_boot_domain_retain_frame_v1";
pub(crate) const DISPATCH: &str = "topal_x86_boot_domain_retained_dispatch_v1";
pub(crate) const STOP: &str = "topal_x86_boot_domain_retained_stop_v1";
pub(crate) const RULE: &str = "TOPAL-SYSTEMS-BOOT-DOMAIN-RETAINED-ENTRY-001";
pub(crate) const LANDING_BYTES: u64 = 128;

// Private ABI: RSI is the normalized owned landing frame, RDI is the vector.
// Return RAX = retained frame, or zero for an unsupported nested source SS.
// Only RCX and RAX are clobbered. No stack-relative access, push or call occurs.
pub(super) fn copy_code() -> Vec<u8> {
    let mut code = vec![
        0x48, 0x83, 0x7e, 0x30, 0x00, // cmpq $0,48(%rsi)
        0x74, 0x00, // je rejected; filled below
        0x48, 0x8d, 0x46, 0x80,
    ]; // lea -128(%rsi),%rax
    for offset in (0..56u8).step_by(8) {
        code.extend_from_slice(&[0x48, 0x8b, 0x4e, offset]); // mov offset(%rsi),%rcx
        code.extend_from_slice(&[0x48, 0x89, 0x48, offset]); // mov %rcx,offset(%rax)
    }
    code.push(0xc3);
    code[6] = u8::try_from(code.len() - 7).unwrap();
    code.extend_from_slice(&[0x31, 0xc0, 0xc3]); // rejected: xor %eax,%eax; ret
    code
}

fn symbol(
    file: &mut Object<'_>,
    name: &str,
    section: SymbolSection,
    value: u64,
    size: u64,
    scope: SymbolScope,
) -> object::write::SymbolId {
    file.add_symbol(Symbol {
        name: name.as_bytes().to_vec(),
        value,
        size,
        kind: SymbolKind::Text,
        scope,
        weak: false,
        section,
        flags: SymbolFlags::None,
    })
}

fn relative(
    file: &mut Object<'_>,
    section: object::write::SectionId,
    offset: u64,
    target: object::write::SymbolId,
) -> Result<(), CompileError> {
    file.add_relocation(
        section,
        Relocation {
            offset,
            symbol: target,
            addend: -4,
            flags: RelocationFlags::Generic {
                kind: RelocationKind::PltRelative,
                encoding: RelocationEncoding::X86Branch,
                size: 32,
            },
        },
    )
    .map_err(|error| CompileError::Tool(error.to_string()))
}

pub(crate) fn vectors() -> Result<Vec<u8>, CompileError> {
    let mut file = Object::new(BinaryFormat::Elf, Architecture::X86_64, Endianness::Little);
    let text = file.add_section(
        Vec::new(),
        b".text.topal.boot.domain.retained.vectors".to_vec(),
        SectionKind::Text,
    );
    let dispatch = file.add_section(
        Vec::new(),
        b".text.topal.boot.domain.retained.dispatch".to_vec(),
        SectionKind::Text,
    );
    let copy = file.add_section(
        Vec::new(),
        b".text.topal.boot.domain.retained.copy".to_vec(),
        SectionKind::Text,
    );
    file.add_section(Vec::new(), b".note.GNU-stack".to_vec(), SectionKind::Other);
    let entry = symbol(
        &mut file,
        super::entry_anchor::ENTRY,
        SymbolSection::Undefined,
        0,
        0,
        SymbolScope::Unknown,
    );
    let common = symbol(
        &mut file,
        DISPATCH,
        SymbolSection::Section(dispatch),
        0,
        35,
        SymbolScope::Linkage,
    );
    let copier = copy_code();
    let retain = symbol(
        &mut file,
        COPY,
        SymbolSection::Section(copy),
        0,
        copier.len() as u64,
        SymbolScope::Linkage,
    );
    let mut code = Vec::new();
    let mut jumps = Vec::new();
    for vector in 0..super::VECTORS {
        let start = code.len();
        code.extend_from_slice(&[0xfc, 0xfa]); // DF/IF; hardware interrupt gate also clears IF.
        if !super::ERROR_VECTORS.contains(&vector) {
            code.extend_from_slice(&[0x6a, 0]);
        }
        code.push(0x68);
        code.extend_from_slice(&(vector as u32).to_le_bytes());
        code.extend_from_slice(&[0x48, 0x89, 0xe6, 0xbf]); // RSI = normalized landing; EDI = vector
        code.extend_from_slice(&(vector as u32).to_le_bytes());
        code.extend_from_slice(&[0x4c, 0x89, 0xfa, 0xe9]); // preserve interrupted R15, jump without another stack word
        jumps.push(code.len() as u64);
        code.extend_from_slice(&[0; 4]);
        assert!(code.len() - start <= super::STRIDE as usize);
        code.resize(start + super::STRIDE as usize, 0x90);
        symbol(
            &mut file,
            &super::vector_name(vector),
            SymbolSection::Section(text),
            start as u64,
            super::STRIDE,
            SymbolScope::Linkage,
        );
    }
    symbol(
        &mut file,
        super::TABLE,
        SymbolSection::Section(text),
        0,
        code.len() as u64,
        SymbolScope::Linkage,
    );
    file.append_section_data(text, &code, super::STRIDE);
    // The sole temporary call word is inside the 128-byte hardware landing.
    // Rejection reaches STOP before any pivot, compiled code or retained store.
    let common_code = [
        0xe8, 0, 0, 0, 0, 0x48, 0x85, 0xc0, 0x74, 0x15, 0x48, 0x89, 0xc6, 0x48, 0x89, 0xc4, 0x48,
        0x83, 0xe4, 0xf0, 0xe8, 0, 0, 0, 0, 0x0f, 0x0b, 0x90, 0x90, 0x90, 0x90, 0xfa, 0xf4, 0xeb,
        0xfd,
    ];
    symbol(
        &mut file,
        STOP,
        SymbolSection::Section(dispatch),
        31,
        4,
        SymbolScope::Linkage,
    );
    file.append_section_data(dispatch, &common_code, 16);
    file.append_section_data(copy, &copier, 16);
    for offset in jumps {
        relative(&mut file, text, offset, common)?;
    }
    relative(&mut file, dispatch, 1, retain)?;
    relative(&mut file, dispatch, 21, entry)?;
    file.write()
        .map_err(|error| CompileError::Tool(error.to_string()))
}

pub(crate) fn contract() -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.retained-entry.x86_64/1","rule":RULE,
        "role":ROLE,"table":super::TABLE,"dispatch":DISPATCH,"copy":COPY,"stop":STOP,
        "entry":super::entry_anchor::ENTRY,"vectors":256,"stride":32,
        "hardware_error_vectors":super::ERROR_VECTORS,"landing_bytes":LANDING_BYTES,
        "landing_used_bytes":64,"retained_frame_words":7,"retained_frame_below_top":184,
        "retained_stack_available_bytes":4096-LANDING_BYTES,"raw_anchor_register":"r15",
        "raw_anchor_argument":"rdx","nested_source_ss":0,"nested_action":"local-nonreturning-stop",
        "record_or_ack_on_rejection":false,"test_only":true,"image_selected":false,
        "native_qualified":false,"pre_copy_asynchronous_reentry_qualified":false,
        "public_initialization":false,"production_qualified":false})
}

pub(crate) fn inspect(bytes: &[u8]) -> Result<serde_json::Value, CompileError> {
    if bytes != vectors()?.as_slice() {
        return Err(CompileError::Tool(
            "E-SYSTEMS-RETAINED-ENTRY: changed closed entry object".into(),
        ));
    }
    Ok(
        serde_json::json!({"role":ROLE,"object_sha256":crate::artifact::sha256(bytes),
        "retained_entry":contract(),"scope":"Unselected closed entry component, not hardware execution",
        "copy_shared_references":0,"copy_stack_writes":0,"copy_calls":0,
        "compiled_calls_before_retention":0,"entry_call_after_complete_copy":true,
        "nested_retained_writes":0,"nested_compiled_calls":0,
        "native_execution":false,"public_source_initialization":false,"production_qualified":false}),
    )
}

#[cfg(test)]
#[path = "systems_boot_domain_retained_entry_tests.rs"]
mod tests;
