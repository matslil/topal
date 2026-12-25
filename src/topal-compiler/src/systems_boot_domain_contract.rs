//! Final linked identities for the explicit retained-domain profile.
use super::*;
use crate::{CompileError, SystemsKernelImageLayout, SystemsKernelImageRole as Role};
use object::{Object, ObjectSection, ObjectSymbol, RelocationTarget, SectionKind, SymbolKind};

pub(crate) fn contract(
    kernel: &[u8],
    layout: &SystemsKernelImageLayout,
    mode: Mode,
) -> Result<serde_json::Value, CompileError> {
    contract_selected(kernel,layout,mode,false,false)
}

pub(crate) fn contract_anchored(
    kernel: &[u8],layout: &SystemsKernelImageLayout,mode: Mode,
) -> Result<serde_json::Value,CompileError> {
    contract_selected(kernel,layout,mode,true,false)
}

pub(crate) fn contract_retained(kernel: &[u8],layout: &SystemsKernelImageLayout,mode: Mode) -> Result<serde_json::Value,CompileError> {
    contract_selected(kernel,layout,mode,true,true)
}

fn contract_selected(
    kernel: &[u8],layout: &SystemsKernelImageLayout,mode: Mode,anchored: bool,retained: bool,
) -> Result<serde_json::Value,CompileError> {
    let invalid = || CompileError::Tool("incomplete final retained-domain binding".into());
    let continuation = super::super::participant_continuation::contract(
        kernel,
        layout,
        super::super::participant_entry::Mode::Normal,
    )?;
    let file = object::File::parse(kernel).map_err(|_| invalid())?;
    let mut regions = serde_json::Map::new();
    for (name, size, role, kind) in [
        (JOURNAL, Some(2048), Role::Mutable, SymbolKind::Data),
        (TABLE, Some(8192), Role::Code, SymbolKind::Text),
        (HANDLER, None, Role::Code, SymbolKind::Text),
        (ABORT, None, Role::Code, SymbolKind::Text),
        (
            "topal_x86_boot_domain_observe_v1",
            None,
            Role::Code,
            SymbolKind::Text,
        ),
        (
            "topal_x86_boot_domain_mode_v1",
            Some(8),
            Role::Immutable,
            SymbolKind::Data,
        ),
    ] {
        let definitions = file
            .symbols()
            .filter(|s| s.is_definition() && s.name().ok() == Some(name))
            .collect::<Vec<_>>();
        if definitions.len() != 1 {
            return Err(invalid());
        }
        let symbol = &definitions[0];
        let start = symbol.address();
        let bytes = symbol.size();
        let end = start.checked_add(bytes).ok_or_else(invalid)?;
        if bytes == 0
            || size.is_some_and(|n| n != bytes)
            || symbol.kind() != kind
            || !layout
                .spans
                .iter()
                .any(|s| s.role == role && s.start <= start && end <= s.end)
        {
            return Err(invalid());
        }
        let section = file
            .section_by_index(symbol.section_index().ok_or_else(invalid)?)
            .map_err(|_| invalid())?;
        if name == JOURNAL && (start % 8 != 0 || section.kind() != SectionKind::UninitializedData) {
            return Err(invalid());
        }
        regions.insert(
            name.into(),
            serde_json::json!({"start":start,"bytes":bytes,"role":role}),
        );
    }
    // Compare the complete relocated vector table, not merely its symbol size.
    let bytes = if retained {retained_entry::vectors()?} else if anchored {entry_anchor::vectors()?} else {vector_object()?};
    let handler_name=if retained {retained_entry::DISPATCH} else if anchored {entry_anchor::ENTRY} else {HANDLER};
    let source = object::File::parse(bytes.as_slice()).map_err(|_| invalid())?;
    let symbol = source.symbol_by_name(TABLE).ok_or_else(invalid)?;
    let section = source
        .section_by_index(symbol.section_index().ok_or_else(invalid)?)
        .map_err(|_| invalid())?;
    let mut expected = section.data().map_err(|_| invalid())?.to_vec();
    let table = file.symbol_by_name(TABLE).ok_or_else(invalid)?;
    let handler = file.symbol_by_name(handler_name).ok_or_else(invalid)?;
    for (offset, relocation) in section.relocations() {
        let RelocationTarget::Symbol(target) = relocation.target() else {
            return Err(invalid());
        };
        if source
            .symbol_by_index(target)
            .map_err(|_| invalid())?
            .name()
            .ok()
            != Some(handler_name)
        {
            return Err(invalid());
        }
        let relative = handler.address() as i128 + relocation.addend() as i128
            - (table.address() + offset) as i128;
        let relative = i32::try_from(relative).map_err(|_| invalid())?;
        expected[offset as usize..offset as usize + 4].copy_from_slice(&relative.to_le_bytes());
    }
    let section = file
        .section_by_index(table.section_index().ok_or_else(invalid)?)
        .map_err(|_| invalid())?;
    let offset = usize::try_from(
        table
            .address()
            .checked_sub(section.address())
            .ok_or_else(invalid)?,
    )
    .map_err(|_| invalid())?;
    if section
        .data()
        .map_err(|_| invalid())?
        .get(offset..offset + expected.len())
        != Some(expected.as_slice())
    {
        return Err(invalid());
    }
    if retained {
        for (name,size) in [(retained_entry::DISPATCH,35),(retained_entry::COPY,71),(retained_entry::STOP,4)] {
            let definitions=file.symbols().filter(|s|s.is_definition() && s.name().ok()==Some(name)).collect::<Vec<_>>();
            if definitions.len()!=1 {return Err(invalid());}
            let symbol=&definitions[0];let start=symbol.address();let end=start.checked_add(size).ok_or_else(invalid)?;
            if symbol.kind()!=SymbolKind::Text || symbol.size()!=size || !layout.spans.iter().any(|span|
                span.role==Role::Code && span.start<=start && end<=span.end) {return Err(invalid());}
            regions.insert(name.into(),serde_json::json!({"start":start,"bytes":size,"role":Role::Code}));
        }
        if file.symbol_by_name(retained_entry::STOP).ok_or_else(invalid)?.address()!=
            file.symbol_by_name(retained_entry::DISPATCH).ok_or_else(invalid)?.address().checked_add(31).ok_or_else(invalid)? {return Err(invalid());}
        for name in [retained_entry::DISPATCH,retained_entry::COPY] {
            let symbol=source.symbol_by_name(name).ok_or_else(invalid)?;
            let section=source.section_by_index(symbol.section_index().ok_or_else(invalid)?).map_err(|_|invalid())?;
            let mut expected=section.data().map_err(|_|invalid())?.to_vec();
            let actual=file.symbol_by_name(name).ok_or_else(invalid)?;
            for (at,r) in section.relocations() {
                let RelocationTarget::Symbol(index)=r.target() else {return Err(invalid());};
                let target=source.symbol_by_index(index).map_err(|_|invalid())?;
                let target_name=target.name().map_err(|_|invalid())?;
                if ![retained_entry::COPY,entry_anchor::ENTRY].contains(&target_name) {return Err(invalid());}
                let target=file.symbol_by_name(target_name).ok_or_else(invalid)?;
                let relative=i32::try_from(target.address() as i128+r.addend() as i128-(actual.address()+at) as i128).map_err(|_|invalid())?;
                expected.get_mut(at as usize..at as usize+4).ok_or_else(invalid)?.copy_from_slice(&relative.to_le_bytes());
            }
            let section=file.section_by_index(actual.section_index().ok_or_else(invalid)?).map_err(|_|invalid())?;
            let offset=usize::try_from(actual.address().checked_sub(section.address()).ok_or_else(invalid)?).map_err(|_|invalid())?;
            if section.data().map_err(|_|invalid())?.get(offset..offset+expected.len())!=Some(expected.as_slice()) {return Err(invalid());}
        }
    }
    let selected = file
        .symbol_by_name("topal_x86_boot_domain_mode_v1")
        .ok_or_else(invalid)?;
    let section = file
        .section_by_index(selected.section_index().ok_or_else(invalid)?)
        .map_err(|_| invalid())?;
    let offset = usize::try_from(
        selected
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
        "schema":"topal.boot-domain.x86_64/1","kernel_sha256":layout.kernel_sha256,
        "scope":"Private retained-domain image binding; native execution must be qualified separately",
        "regions":regions,"continuation":continuation,"required_members":2,"epoch":1,
        "hardware_error_vectors":ERROR_VECTORS,"bsp_task_selector":48,"ap_task_selector":32,
        "exception_stack_bytes":layout::STACK_BYTES,"retained_hpet":true,
        "mode":mode as u64,"native_execution":false,"public_source_initialization":false,"production_qualified":false,
        "context_words":context::WORDS,"context_record_fields":context::RECORD_FIELDS,
        "context_required_before_ack":true,"unqualified_root_probe":mode==Mode::UnqualifiedRoot,
    }))
}
