//! Repeat exact owner facts at the private ready-to-entry boundary.
pub(super) fn llvm() -> String {
    let mut facts = String::new();
    let issuer = super::super::participant_backing::ISSUER.to_string();
    let support = [
        "3",
        &issuer,
        "1",
        "1",
        "1",
        "%root",
        "16384",
        "%slots",
        "589824",
        "36864",
        "16",
        "2",
        "0",
        "%boot",
        "%reservation",
        "%resource",
        "%resource_end",
        "1052672",
        "12288",
        "1077248",
        "4096",
    ];
    let seed = super::super::startup::SEED.to_string();
    let stride = super::super::startup::STRIDE.to_string();
    let mask = super::super::startup::MASK.to_string();
    let startup = [
        "5",
        "%boot",
        "%low",
        "4096",
        "8192",
        "1",
        "1",
        "0",
        "%e820",
        "%ebda",
        "%cmd",
        "1052672",
        "%reservation",
        "%resource",
        "%resource_end",
        &seed,
        &stride,
        &mask,
        "1",
        "1",
    ];
    for (base, values) in [
        ("%support", support.as_slice()),
        ("%startup", startup.as_slice()),
    ] {
        for index in 0..32 {
            let value = values.get(index).copied().unwrap_or("0");
            facts += &format!("  call void @p.expect(i64 {base},i64 {index},i64 {value})\n");
        }
    }
    let mailbox = [
        "1",
        "1",
        "%uid",
        "%apic",
        "%kind",
        "1",
        "%slot",
        "%root",
        "%base",
        "8192",
        "%mailbox",
        "4096",
        "%exceptions",
        "24576",
        "1",
        "0",
    ];
    let mut member = String::new();
    for (i, value) in mailbox.iter().enumerate() {
        member += &format!("  call void @p.expect(i64 %mailbox,i64 {i},i64 {value})\n");
    }
    include_str!("runtime/kernel_participant_entry_bindings.ll")
        .replace("{{ENTRY_OWNER_FACTS}}", &facts)
        .replace("{{ENTRY_MAILBOX_FACTS}}", &member)
        .replace("{{ENTRY_SEED}}", &seed)
        .replace("{{ENTRY_STRIDE}}", &stride)
}
