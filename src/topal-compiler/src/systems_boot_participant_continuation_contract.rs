//! Exact final-image identities for the private continuing fixture.
use super::{Mode, bridge, entry, state};
use crate::{CompileError, SystemsKernelImageLayout, SystemsKernelImageRole as Role};
use object::{Object, ObjectSection, ObjectSymbol, SectionKind, SymbolKind};

pub(crate) fn contract(
    kernel: &[u8],
    layout: &SystemsKernelImageLayout,
    mode: Mode,
) -> Result<serde_json::Value, CompileError> {
    let invalid = || CompileError::Tool("incomplete participant-continuation image binding".into());
    let mut value = entry::contract(kernel, layout, mode)?;
    let fields = value.as_object_mut().ok_or_else(invalid)?;
    fields.insert(
        "schema".into(),
        serde_json::json!("topal.boot-participant-continuation.x86_64/1"),
    );
    fields.insert(
        "scope".into(),
        serde_json::json!("Explicit private context-preserving continuation fixture"),
    );
    fields.insert("terminal".into(), serde_json::json!(false));
    fields.remove("source_continuation_executed");
    fields.insert(
        "source_continuation_expected".into(),
        serde_json::json!(mode == Mode::Normal),
    );
    fields.insert(
        "source_initialization_certified".into(),
        serde_json::json!(false),
    );
    let file = object::File::parse(kernel).map_err(|_| invalid())?;
    let mut regions = serde_json::Map::new();
    for (name, bytes, role, kind) in [
        (bridge::CALL, None, Role::Code, SymbolKind::Text),
        (bridge::VERIFY, None, Role::Code, SymbolKind::Text),
        (bridge::STATE, Some(128), Role::Mutable, SymbolKind::Data),
        (
            state::SNAPSHOT,
            Some(state::WORDS * 8),
            Role::Mutable,
            SymbolKind::Data,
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
        let length = symbol.size();
        let end = start.checked_add(length).ok_or_else(invalid)?;
        if length == 0
            || bytes.is_some_and(|n| n != length)
            || symbol.kind() != kind
            || !layout
                .spans
                .iter()
                .any(|s| s.role == role && s.start <= start && end <= s.end)
        {
            return Err(invalid());
        }
        if role == Role::Mutable {
            if start % 8 != 0 {
                return Err(invalid());
            }
            let section = file
                .section_by_index(symbol.section_index().ok_or_else(invalid)?)
                .map_err(|_| invalid())?;
            if section.kind() != SectionKind::UninitializedData {
                let offset = usize::try_from(start - section.address()).map_err(|_| invalid())?;
                let data = section.data().map_err(|_| invalid())?;
                let range = data
                    .get(offset..offset + length as usize)
                    .ok_or_else(invalid)?;
                if range.iter().any(|b| *b != 0) {
                    return Err(invalid());
                }
            }
        }
        regions.insert(
            name.into(),
            serde_json::json!({"start":start,"bytes":length,"role":role}),
        );
    }
    let returned = file.symbol_by_name(bridge::RETURN).ok_or_else(invalid)?;
    let call = &regions[bridge::CALL];
    let start = call["start"].as_u64().ok_or_else(invalid)?;
    if returned.kind() != SymbolKind::Text
        || returned.size() != 0
        || returned.address() < start
        || returned.address() >= start + call["bytes"].as_u64().ok_or_else(invalid)?
    {
        return Err(invalid());
    }
    fields.insert(
        "continuation_regions".into(),
        serde_json::Value::Object(regions),
    );
    fields.insert(
        "bridge_return".into(),
        serde_json::json!(returned.address()),
    );
    fields.insert("snapshot_words".into(), serde_json::json!(state::WORDS));
    fields.insert(
        "bridge_caller_stack_bytes".into(),
        serde_json::json!(bridge::CALLER_BYTES),
    );
    Ok(value)
}
