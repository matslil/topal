//! Static boot-domain ownership, independent of ordinary frame issuers.
use super::*;

pub(crate) const ROOT_SYMBOL: &str = "topal_x86_participant_root_v1";
pub(crate) const SLOTS_SYMBOL: &str = "topal_x86_participant_slots_v1";
pub(crate) const JOURNAL_SYMBOL: &str = "topal_x86_participant_support_v1";
pub(crate) const CAPACITY: u64 = 16;
pub(crate) const SLOT_BYTES: u64 = 9 * 4096;
pub(crate) const ISSUER: u64 = u64::from_le_bytes(*b"SUPPORT1");

pub(crate) fn llvm(plan: &crate::systems_image_backing::Plan) -> Result<String, CompileError> {
    if !plan.has_participant_backing() || plan.participant_mutable().is_empty() {
        return Err(CompileError::Tool(
            "missing exact participant static image binding".into(),
        ));
    }
    let mut ranges = String::new();
    for (i, (start, end)) in plan.participant_mutable().iter().enumerate() {
        ranges += &format!(
            "  %lo{i} = icmp uge i64 %base,{start}\n  %hi{i} = icmp ule i64 %end,{end}\n  %in{i} = and i1 %lo{i},%hi{i}\n"
        );
        let previous = if i == 0 {
            "false".to_string()
        } else {
            format!("%any{}", i - 1)
        };
        ranges += &format!("  %any{i} = or i1 {previous},%in{i}\n");
    }
    ranges += &format!(
        "  call void @k.image.require(i1 %any{})\n",
        plan.participant_mutable().len() - 1
    );
    let mut facts = String::new();
    let values = [
        ISSUER.to_string(),
        "1".into(),
        "1".into(),
        "1".into(),
        "%root".into(),
        "16384".into(),
        "%slots".into(),
        (CAPACITY * SLOT_BYTES).to_string(),
        SLOT_BYTES.to_string(),
        CAPACITY.to_string(),
        "%count".into(),
        "%bsp".into(),
        "%boot".into(),
        "%reservation".into(),
        "%resource".into(),
        "%resource_end".into(),
        PAGE_TABLE_PML4_ADDRESS.to_string(),
        "12288".into(),
        LOCAL_APIC_PD_ADDRESS.to_string(),
        "4096".into(),
    ];
    for i in 1..32 {
        let value = values.get(i - 1).map(String::as_str).unwrap_or("0");
        facts += &format!(
            "  %j{i} = getelementptr [32 x i64],ptr @{JOURNAL_SYMBOL},i64 0,i64 {i}\n  call void @e.word(ptr %j{i},i64 {value},i1 %save)\n"
        );
    }
    let values = [
        "1",
        "1",
        "%uid",
        "%apic",
        "%kind",
        "%flags",
        "%slot",
        "%root",
        "%slotbase",
        "8192",
        "%mailbox",
        "4096",
        "%exceptions",
        "24576",
        "1",
        "0",
    ];
    let mut mailbox = String::new();
    for (i, value) in values.iter().enumerate() {
        mailbox += &format!(
            "  %m{i} = getelementptr i64,ptr %mb,i64 {i}\n  call void @e.word(ptr %m{i},i64 {value},i1 %save)\n"
        );
    }
    Ok(include_str!("runtime/kernel_participant_backing.ll")
        .replace("{{MUTABLE_RANGES}}", &ranges)
        .replace("{{OWNER_FACTS}}", &facts)
        .replace("{{MAILBOX_FACTS}}", &mailbox))
}

pub(crate) fn contract(
    kernel: &[u8],
    layout: &crate::SystemsKernelImageLayout,
) -> Result<serde_json::Value, CompileError> {
    if layout.kernel_sha256 != sha256(kernel) {
        return Err(CompileError::Tool(
            "static support requires the actual final image identity".into(),
        ));
    }
    let file = object::File::parse(kernel).map_err(|e| CompileError::Tool(e.to_string()))?;
    let mut regions = serde_json::Map::new();
    for (role, name, bytes, alignment) in [
        ("root", ROOT_SYMBOL, 16384, 4096),
        ("slots", SLOTS_SYMBOL, CAPACITY * SLOT_BYTES, 4096),
        ("journal", JOURNAL_SYMBOL, 256, 8),
    ] {
        let matches = file
            .symbols()
            .filter(|s| s.is_definition() && s.name().ok() == Some(name))
            .collect::<Vec<_>>();
        if matches.len() != 1 {
            return Err(CompileError::Tool(format!(
                "missing/ambiguous participant backing {name}"
            )));
        }
        let symbol = &matches[0];
        let start = symbol.address();
        let end = start
            .checked_add(bytes)
            .ok_or_else(|| CompileError::Tool("static extent overflow".into()))?;
        if symbol.kind() != SymbolKind::Data
            || symbol.size() != bytes
            || start % alignment != 0
            || !layout.spans.iter().any(|s| {
                s.role == crate::SystemsKernelImageRole::Mutable && s.start <= start && end <= s.end
            })
        {
            return Err(CompileError::Tool(format!(
                "participant backing lacks complete mutable region {name}"
            )));
        }
        regions.insert(
            role.into(),
            serde_json::json!({"symbol":name,"start":start,"bytes":bytes,"alignment":alignment}),
        );
    }
    Ok(
        serde_json::json!({"schema":"topal.boot-participant-backing.x86_64/1","kernel_sha256":sha256(kernel),
        "issuer":"linked-static-boot-domain","issuer_tag":ISSUER,"generation":1,"pins":1,"lifetime":"kernel",
        "regions":regions,"capacity":CAPACITY,"slot_bytes":SLOT_BYTES,"stack_bytes":8192,"mailbox_offset":8192,
        "mailbox_bytes":4096,"exception_offset":12288,"exception_bytes":24576,
        "bootstrap_root_backing":[[PAGE_TABLE_PML4_ADDRESS,12288],[LOCAL_APIC_PD_ADDRESS,4096]],
        "processor_startup":false,"participant_arrival":false,"root_activation":false,"protected_context":false,
        "production_qualified":false}),
    )
}

#[cfg(test)]
#[path = "systems_boot_participant_backing_tests.rs"]
mod tests;
