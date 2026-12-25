//! Bind the explicit experiment to the complete final linked image.
use super::*;
use crate::{CompileError, SystemsKernelImageLayout, SystemsKernelImageRole as Role};
use object::{Object, ObjectSection, ObjectSymbol, SymbolKind};

pub(crate) fn contract(
    kernel: &[u8],
    layout: &SystemsKernelImageLayout,
    mode: Mode,
) -> Result<serde_json::Value, CompileError> {
    let invalid = || CompileError::Tool("incomplete final participant-entry binding".into());
    if layout.kernel_sha256 != crate::artifact::sha256(kernel) {
        return Err(invalid());
    }
    let backing = super::super::participant_backing::contract(kernel, layout)?;
    let file = object::File::parse(kernel).map_err(|_| invalid())?;
    let mut regions = serde_json::Map::new();
    for (name, role, kind, size, alignment) in [
        (DRIVER, Role::Code, SymbolKind::Text, None, 1),
        (TARGET, Role::Code, SymbolKind::Text, None, 1),
        (
            "topal_x86_entry_experiment_fault_v1",
            Role::Code,
            SymbolKind::Text,
            None,
            1,
        ),
        (
            "topal_x86_entry_experiment_observe_v1",
            Role::Code,
            SymbolKind::Text,
            None,
            1,
        ),
        (
            "topal_x86_participant_trampoline_template_v1",
            Role::Immutable,
            SymbolKind::Data,
            Some(2048),
            16,
        ),
        (JOURNAL, Role::Mutable, SymbolKind::Data, Some(1024), 8),
        (
            "topal_x86_entry_experiment_mode_v1",
            Role::Immutable,
            SymbolKind::Data,
            Some(8),
            8,
        ),
    ] {
        let candidates = file
            .symbols()
            .filter(|s| s.is_definition() && s.name().ok() == Some(name))
            .collect::<Vec<_>>();
        if candidates.len() != 1 {
            return Err(invalid());
        }
        let symbol = &candidates[0];
        let start = symbol.address();
        let bytes = symbol.size();
        let end = start.checked_add(bytes).ok_or_else(invalid)?;
        if symbol.kind() != kind
            || bytes == 0
            || size.is_some_and(|n| n != bytes)
            || start % alignment != 0
            || !layout
                .spans
                .iter()
                .any(|s| s.role == role && s.start <= start && end <= s.end)
        {
            return Err(invalid());
        }
        if name == "topal_x86_participant_trampoline_template_v1" {
            let section = file
                .section_by_index(symbol.section_index().ok_or_else(invalid)?)
                .map_err(|_| invalid())?;
            let offset = usize::try_from(start.checked_sub(section.address()).ok_or_else(invalid)?)
                .map_err(|_| invalid())?;
            let data = section.data().map_err(|_| invalid())?;
            if data.get(offset..offset + 2048) != Some(trampoline().bytes.as_slice()) {
                return Err(invalid());
            }
        }
        regions.insert(
            name.into(),
            serde_json::json!({"start":start,"bytes":bytes,"role":role}),
        );
    }
    let mode_symbol = file
        .symbol_by_name("topal_x86_entry_experiment_mode_v1")
        .ok_or_else(invalid)?;
    let section = file
        .section_by_index(mode_symbol.section_index().ok_or_else(invalid)?)
        .map_err(|_| invalid())?;
    let offset = usize::try_from(
        mode_symbol
            .address()
            .checked_sub(section.address())
            .ok_or_else(invalid)?,
    )
    .map_err(|_| invalid())?;
    if section
        .data()
        .map_err(|_| invalid())?
        .get(offset..offset + 8)
        != Some((mode as u64).to_le_bytes().as_slice())
    {
        return Err(invalid());
    }
    Ok(serde_json::json!({
        "schema":"topal.boot-participant-entry-experiment.x86_64/1",
        "kernel_sha256":layout.kernel_sha256,"scope":"Explicit terminal native experiment",
        "regions":regions,"backing":backing,"trampoline_fixups":trampoline().fixups,
        "startup_code_bytes":2048,"early_stack_offset":2048,"early_stack_bytes":128,
        "low_lookup":{"offset":256,"bytes":128,"record_bytes":8},
        "low_gdt":{"offset":384,"bytes":32},"low_gdtr":{"offset":432,"bytes":6},
        "low_idtr":{"offset":448,"bytes":6},"low_real_idt":{"offset":1024,"bytes":1024},
        "capacity":16,"required_members":2,"epoch":1,"terminal":true,
        "mode":mode as u64,
        "source_continuation_executed":false,"public_source_initialization":false,
        "production_qualified":false,
    }))
}
