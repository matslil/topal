//! TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-PHASE-001: inactive storage only.
//! A source/object/image descriptor creates no live owner or phase authority.
use crate::{CompileError, SystemsKernelImageLayout, SystemsKernelImageRole};
use object::{Object, ObjectSection, ObjectSegment, ObjectSymbol, SectionKind, SymbolKind};

pub(crate) const SYMBOL: &str = "topal_x86_returned_phase_storage_v1";
pub(crate) const WORDS: u64 = 32;
pub(crate) const BYTES: u64 = WORDS * 8;
pub(crate) const ALIGNMENT: u64 = 64;

fn invalid() -> CompileError {
    CompileError::Tool(
        "E-SYSTEMS-BOOT-DOMAIN: incomplete inactive returned-phase storage binding".into(),
    )
}

pub(crate) fn table_support(runtime: String) -> Result<String, CompileError> {
    let range = "  call void @e.range(i64 %journal,i64 256)\n";
    let zero = "  call void @k.image.verify_zero(i64 %journal,i64 32)\n";
    if runtime.matches(range).count() != 1
        || runtime.matches(zero).count() != 1
        || runtime.contains(SYMBOL)
    {
        return Err(invalid());
    }
    Ok(runtime
        .replacen(range, &format!("{range}  call void @e.range(i64 ptrtoint (ptr @{SYMBOL} to i64),i64 {BYTES})\n"), 1)
        .replacen(zero, &format!("{zero}  call void @k.image.verify_zero(i64 ptrtoint (ptr @{SYMBOL} to i64),i64 {WORDS})\n"), 1)
        + &format!("\n@{SYMBOL} = global [{WORDS} x i64] zeroinitializer,align {ALIGNMENT}\n"))
}

/// Call only after complete fresh reconstruction. Even a successful result is
/// descriptive and cannot substitute for native adoption/current interpretation.
pub(crate) fn contract(
    kernel: &[u8],
    layout: &SystemsKernelImageLayout,
    component: &[u8],
    linked: &serde_json::Value,
) -> Result<serde_json::Value, CompileError> {
    if layout.kernel_sha256 != crate::artifact::sha256(kernel) {
        return Err(invalid());
    }
    let source = object::File::parse(component).map_err(|_| invalid())?;
    let file = object::File::parse(kernel).map_err(|_| invalid())?;
    let source_defs = source
        .symbols()
        .filter(|s| s.is_definition() && s.name().ok() == Some(SYMBOL))
        .collect::<Vec<_>>();
    let final_defs = file
        .symbols()
        .filter(|s| s.is_definition() && s.name().ok() == Some(SYMBOL))
        .collect::<Vec<_>>();
    if source_defs.len() != 1 || final_defs.len() != 1 {
        return Err(invalid());
    }
    let (original, symbol) = (&source_defs[0], &final_defs[0]);
    if original.kind() != SymbolKind::Data
        || symbol.kind() != SymbolKind::Data
        || original.size() != BYTES
        || symbol.size() != BYTES
    {
        return Err(invalid());
    }
    let source_section = source
        .section_by_index(original.section_index().ok_or_else(invalid)?)
        .map_err(|_| invalid())?;
    let final_section = file
        .section_by_index(symbol.section_index().ok_or_else(invalid)?)
        .map_err(|_| invalid())?;
    if source_section.kind() != SectionKind::UninitializedData
        || final_section.kind() != SectionKind::UninitializedData
        || source_section.align() < ALIGNMENT
        || final_section.align() < source_section.align()
        || !matches!(source_section.flags(), object::SectionFlags::Elf { sh_flags, .. } if sh_flags.0 == 3)
        || !matches!(final_section.flags(), object::SectionFlags::Elf { sh_flags, .. } if sh_flags.0 == 3)
        || original.address() % ALIGNMENT != 0
    {
        return Err(invalid());
    }
    let inputs = linked.as_array().ok_or_else(invalid)?;
    let owners = inputs
        .iter()
        .filter(|row| row["role"] == super::TABLE_ROLE)
        .collect::<Vec<_>>();
    if owners.len() != 1 || owners[0]["sha256"] != crate::artifact::sha256(component) {
        return Err(invalid());
    }
    let allocations = owners[0]["sections"].as_array().ok_or_else(invalid)?;
    let linked_name = source_section.name().map_err(|_| invalid())?;
    let contributions = allocations
        .iter()
        .filter(|row| {
            row["marker"]
                .as_str()
                .is_some_and(|marker| linked_name == format!(".bss.{marker}"))
        })
        .collect::<Vec<_>>();
    if contributions.len() != 1
        || contributions[0]["bytes"] != source_section.size()
        || contributions[0]["alignment"] != source_section.align()
        || contributions[0]["zero"] != true
        || contributions[0]["flags"] != 3
    {
        return Err(invalid());
    }
    let source_name = contributions[0]["name"].as_str().ok_or_else(invalid)?;
    let marker = contributions[0]["marker"].as_str().ok_or_else(invalid)?;
    if !marker.starts_with("topal.tail-inputs.image-tables-domain.") {
        return Err(invalid());
    }
    let markers = file
        .symbols()
        .filter(|s| s.is_definition() && s.name().ok() == Some(format!("{marker}.begin").as_str()))
        .collect::<Vec<_>>();
    let ends = file
        .symbols()
        .filter(|s| s.is_definition() && s.name().ok() == Some(format!("{marker}.end").as_str()))
        .collect::<Vec<_>>();
    if markers.len() != 1
        || ends.len() != 1
        || markers[0].kind() != SymbolKind::Unknown
        || ends[0].kind() != SymbolKind::Unknown
        || markers[0].size() != 0
        || ends[0].size() != 0
        || markers[0].section_index() != symbol.section_index()
        || ends[0].section_index() != symbol.section_index()
        || markers[0].address().checked_add(source_section.size()) != Some(ends[0].address())
    {
        return Err(invalid());
    }
    let offset = original
        .address()
        .checked_sub(source_section.address())
        .ok_or_else(invalid)?;
    if offset
        .checked_add(BYTES)
        .is_none_or(|end| end > source_section.size())
    {
        return Err(invalid());
    }
    let start = symbol.address();
    let end = start.checked_add(BYTES).ok_or_else(invalid)?;
    let section_end = final_section
        .address()
        .checked_add(final_section.size())
        .ok_or_else(invalid)?;
    if start < final_section.address() || end > section_end {
        return Err(invalid());
    }
    if markers[0].address().checked_add(offset) != Some(start)
        || start % ALIGNMENT != 0
        || start < 0x200000
        || end > 1 << 30
        || layout
            .spans
            .iter()
            .filter(|span| {
                span.role == SystemsKernelImageRole::Mutable
                    && span.start <= start
                    && end <= span.end
            })
            .count()
            != 1
    {
        return Err(invalid());
    }
    let reservation = file
        .symbol_by_name("topal_x86_kernel_reservation_end_v1")
        .ok_or_else(invalid)?
        .address();
    if end > reservation {
        return Err(invalid());
    }
    let loads = file
        .segments()
        .filter(|segment| {
            let Some(limit) = segment.address().checked_add(segment.size()) else {
                return false;
            };
            segment.address() <= start
                && end <= limit
                && matches!(segment.flags(), object::SegmentFlags::Elf { p_flags, p_type }
                    if p_flags.0 == 6 && p_type == object::elf::PT_LOAD)
        })
        .collect::<Vec<_>>();
    if loads.len() != 1 {
        return Err(invalid());
    }
    let initialized =
        u64::try_from(loads[0].data().map_err(|_| invalid())?.len()).map_err(|_| invalid())?;
    if loads[0]
        .address()
        .checked_add(initialized)
        .is_none_or(|data_end| start < data_end)
    {
        return Err(invalid());
    }
    for other in file.symbols().filter(|s| {
        s.is_definition()
            && s.kind() == SymbolKind::Data
            && s.size() != 0
            && s.name().ok() != Some(SYMBOL)
    }) {
        let other_end = other
            .address()
            .checked_add(other.size())
            .ok_or_else(invalid)?;
        if !(end <= other.address() || other_end <= start) {
            return Err(invalid());
        }
    }
    Ok(serde_json::json!({
        "schema":"topal.boot-domain.returned-storage.x86_64/1",
        "kernel_sha256":layout.kernel_sha256,"component_sha256":crate::artifact::sha256(component),
        "region":{"symbol":SYMBOL,"start":start,"bytes":BYTES,"words":WORDS,"alignment":ALIGNMENT},
        "allocation":{"role":super::TABLE_ROLE,"marker":marker,"source_section":source_name,"source_offset":offset},
        "provenance":{"kind":"linked-static-boot-domain","issuer_tag":super::super::participant_backing::ISSUER,
            "generation":1,"pins":1,"lifetime":"kernel","reservation_end":reservation},
        "initial_words":vec![0_u64;WORDS as usize],"descriptive_only":true,
        "native_execution":false,"live_ownership_certified":false,"phase_initialized":false,
        "writers_qualified":false,"current_mapping_qualified":false,"runtime_qualified":false,
        "remaining":"Native image/session adoption, complete phase content ABI, writers and lifetime; no returned purpose is activated"
    }))
}

#[cfg(test)]
#[path = "systems_boot_domain_returned_resource_tests.rs"]
pub(crate) mod tests;
