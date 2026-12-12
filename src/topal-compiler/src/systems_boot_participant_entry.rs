//! Explicit private terminal experiment, not public source initialization.
pub(crate) const DRIVER: &str = "topal_x86_boot_participant_experiment_v1";
pub(crate) const TARGET: &str = "topal_x86_boot_participant_target_v1";
pub(crate) const JOURNAL: &str = "topal_x86_entry_experiment_v1";
pub(crate) const ROLE: &str = "participant-entry";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(crate) enum Mode {
    Normal = 0,
    WithholdAcknowledgment = 1,
    LateAcknowledgment = 2,
}

#[path = "systems_boot_participant_entry_inspection.rs"]
mod inspection;
pub(crate) use inspection::inspect;
pub(crate) use inspection::inspect_continuation;
pub(crate) use inspection::inspect_domain;
pub(crate) use inspection::inspect_double_fault;
pub(crate) use inspection::inspect_returned_adoption;
pub(crate) use inspection::inspect_returned_content;
pub(crate) use inspection::inspect_entry_anchor;
pub(crate) use inspection::inspect_returned_rejection;
pub(crate) use inspection::inspect_user_domain;
#[path = "systems_boot_participant_entry_bindings.rs"]
mod bindings;
#[path = "systems_boot_participant_entry_contract.rs"]
mod contract;
pub(crate) use contract::contract;

#[derive(Clone, Debug, serde::Serialize)]
pub(crate) struct Fixup {
    pub offset: usize,
    pub bytes: usize,
    pub target: &'static str,
    pub addend: u64,
}

#[derive(Clone, Debug)]
pub(crate) struct Trampoline {
    pub bytes: Vec<u8>,
    pub fixups: Vec<Fixup>,
}

impl Trampoline {
    fn emit(&mut self, bytes: &[u8]) {
        self.bytes.extend_from_slice(bytes);
    }
    fn imm32(&mut self, value: u32) {
        self.emit(&value.to_le_bytes());
    }
    fn fix(&mut self, bytes: usize, target: &'static str, addend: u64) {
        self.fixups.push(Fixup {
            offset: self.bytes.len(),
            bytes,
            target,
            addend,
        });
        self.bytes.resize(self.bytes.len() + bytes, 0);
    }
    fn at(&mut self, offset: usize) {
        assert!(self.bytes.len() <= offset);
        self.bytes.resize(offset, 0);
    }
    fn fail32(&mut self, condition: u8) {
        self.emit(&[0x0f, condition]);
        let after = self.bytes.len() + 4;
        self.emit(&(0x3e0_i32 - after as i32).to_le_bytes());
    }
}

pub(crate) fn trampoline() -> Trampoline {
    let mut t = Trampoline {
        bytes: Vec::new(),
        fixups: Vec::new(),
    };
    // Real mode accesses only CS-relative data within this low page. Full
    // retained mailboxes become addressable after the flat protected-mode jump.
    t.emit(&[0xfa, 0xfc, 0x31, 0xc0, 0x8e, 0xd8, 0x8e, 0xc0, 0x66, 0xb8]);
    t.imm32(1);
    t.emit(&[
        0x66, 0x31, 0xc9, 0x0f, 0xa2, 0x66, 0xc1, 0xeb, 24, 0x66, 0x89, 0xda, 0xbf, 0, 1, 0x66,
        0xb9,
    ]);
    t.imm32(16);
    let walk = t.bytes.len();
    t.emit(&[0x2e, 0x66, 0x3b, 0x15]);
    t.emit(&[0x74, 0]);
    let found_fix = t.bytes.len() - 1;
    t.emit(&[0x83, 0xc7, 8, 0x49, 0x75]);
    t.emit(&[(walk as isize - (t.bytes.len() + 1) as isize) as i8 as u8]);
    t.emit(&[0xe9]);
    let after = t.bytes.len() + 2;
    t.emit(&(0x1e0_i16 - after as i16).to_le_bytes());
    let found = t.bytes.len();
    t.bytes[found_fix] = (found - found_fix - 1) as u8;
    t.emit(&[0x66, 0xbe]);
    t.imm32(16);
    t.emit(&[
        0x66, 0x29, 0xce, 0x2e, 0x66, 0x8b, 0x7d, 4, 0x66, 0x89, 0xf0, 0x66, 0x40, 0x66, 0xc1,
        0xe0, 7, 0x66, 0x05,
    ]);
    t.imm32(2048);
    t.emit(&[0x8c, 0xca, 0x8e, 0xd2, 0x89, 0xc4]);
    for (op, offset) in [(0x1e, 0x1c0_u16), (0x16, 0x1b0_u16)] {
        t.emit(&[0x2e, 0x66, 0x0f, 0x01, op]);
        t.emit(&offset.to_le_bytes());
    }
    // Keep caches disabled, clear NW, then enter the owned 32-bit descriptor.
    t.emit(&[0x0f, 0x20, 0xc0, 0x66, 0x25]);
    t.imm32(0xdfffffff);
    t.emit(&[0x66, 0x83, 0xc8, 1, 0x0f, 0x22, 0xc0, 0x66, 0xea]);
    t.fix(4, "startup", 0x200);
    t.emit(&[8, 0]);
    t.at(0x100);
    t.bytes.resize(0x180, 0); // Sixteen checked (APIC ID, slot base) pairs.
    for descriptor in [
        0,
        0x00cf_9b00_0000_ffff_u64,
        0x00af_9b00_0000_ffff,
        0x00cf_9300_0000_ffff,
    ] {
        t.emit(&descriptor.to_le_bytes());
    }
    t.at(0x1b0);
    t.emit(&31_u16.to_le_bytes());
    t.fix(4, "startup", 0x180);
    t.at(0x1c0);
    t.emit(&1023_u16.to_le_bytes());
    t.fix(4, "startup", 0x400);
    t.at(0x1e0);
    t.emit(&[0xfa, 0xf4, 0xeb, 0xfd]);
    t.at(0x200);
    t.emit(&[0x66, 0xb8, 0x18, 0, 0x8e, 0xd8, 0x8e, 0xc0, 0x8d, 0xaf]);
    t.imm32(8192);
    t.emit(&[0x8e, 0xd0, 0x89, 0xec, 0x0f, 0x01, 0x9f]);
    t.imm32(12288 + 272);
    t.emit(&[0xb8]);
    t.imm32(1);
    t.emit(&[0x31, 0xc9, 0x0f, 0xa2, 0x89, 0xd0, 0x25]);
    t.imm32(70248);
    t.emit(&[0x3d]);
    t.imm32(70248);
    t.fail32(0x85);
    t.emit(&[0xb8]);
    t.imm32(0x80000000);
    t.emit(&[0x31, 0xc9, 0x0f, 0xa2, 0x3d]);
    t.imm32(0x80000001);
    t.fail32(0x82);
    t.emit(&[0xb8]);
    t.imm32(0x80000001);
    t.emit(&[0x31, 0xc9, 0x0f, 0xa2, 0x89, 0xd0, 0x25]);
    t.imm32(0x20100000);
    t.emit(&[0x3d]);
    t.imm32(0x20100000);
    t.fail32(0x85);
    t.emit(&[0xb8]);
    t.imm32(32);
    t.emit(&[0x0f, 0x22, 0xe0, 0xb8]);
    t.fix(4, "root", 0);
    t.emit(&[0x0f, 0x22, 0xd8, 0xb9]);
    t.imm32(0xc0000080);
    t.emit(&[0x0f, 0x32, 0x85, 0xc0]);
    t.fail32(0x85);
    t.emit(&[0x85, 0xd2]);
    t.fail32(0x85);
    t.emit(&[0x0d]);
    t.imm32(0x100);
    t.emit(&[0x0f, 0x30, 0x0f, 0x20, 0xc0, 0x0d]);
    t.imm32(0x80010000);
    t.emit(&[0x0f, 0x22, 0xc0, 0xea]);
    t.fix(4, "startup", 0x300);
    t.emit(&[0x10, 0]);
    t.at(0x300);
    t.emit(&[
        0x66, 0xb8, 0x18, 0, 0x8e, 0xd8, 0x8e, 0xc0, 0x8e, 0xd0, 0x48, 0x8d, 0xa7,
    ]);
    t.imm32(8192);
    t.emit(&[0x6a, 0, 0x0f, 0x01, 0x97]);
    t.imm32(12288 + 312);
    t.emit(&[0x66, 0xb8, 0x20, 0, 0x0f, 0x00, 0xd8, 0x0f, 0x01, 0x9f]);
    t.imm32(12288 + 256);
    t.emit(&[0x48, 0xb8]);
    t.fix(8, "target", 0);
    t.emit(&[0xff, 0xe0]);
    t.at(0x3e0);
    t.emit(&[0xfa, 0xf4, 0xeb, 0xfd]);
    t.at(2048);
    t
}

pub(crate) fn llvm(mode: Mode) -> String {
    let t = trampoline();
    let encoded = t
        .bytes
        .iter()
        .map(|b| format!("\\{b:02X}"))
        .collect::<String>();
    let mut fixups = String::new();
    let mut verification = String::new();
    let mut skip = String::new();
    for (i, f) in t.fixups.iter().enumerate() {
        let value = match f.target {
            "slots" => "ptrtoint (ptr @topal_x86_participant_slots_v1 to i64)".to_string(),
            "root" => "ptrtoint (ptr @topal_x86_participant_root_v1 to i64)".into(),
            "target" => format!("ptrtoint (ptr @{TARGET} to i64)"),
            "startup" => "%base".into(),
            _ => unreachable!(),
        };
        fixups += &format!(
            "  %fix_value{i} = add i64 {value},{}\n  %fix_at{i} = add i64 %base,{}\n  %fix_ptr{i} = inttoptr i64 %fix_at{i} to ptr\n",
            f.addend, f.offset
        );
        if f.bytes == 4 {
            fixups += &format!(
                "  %fix_small{i} = trunc i64 %fix_value{i} to i32\n  store volatile i32 %fix_small{i},ptr %fix_ptr{i},align 1\n"
            );
            verification += &format!(
                "  %fix_actual{i} = load volatile i32,ptr %fix_ptr{i},align 1\n  %fix_equal{i} = icmp eq i32 %fix_actual{i},%fix_small{i}\n"
            );
        } else {
            fixups += &format!("  store volatile i64 %fix_value{i},ptr %fix_ptr{i},align 1\n");
            verification += &format!(
                "  %fix_actual{i} = load volatile i64,ptr %fix_ptr{i},align 1\n  %fix_equal{i} = icmp eq i64 %fix_actual{i},%fix_value{i}\n"
            );
        }
        verification += &format!("  call void @p.require(i1 %fix_equal{i},i64 92)\n");
        skip += &format!(
            "  %skip_lo{i} = icmp uge i64 %verify_i,{}\n  %skip_hi{i} = icmp ult i64 %verify_i,{}\n  %skip_in{i} = and i1 %skip_lo{i},%skip_hi{i}\n",
            f.offset,
            f.offset + f.bytes
        );
        let previous = if i == 0 {
            "false".into()
        } else {
            format!("%skip_any{}", i - 1)
        };
        skip += &format!("  %skip_any{i} = or i1 {previous},%skip_in{i}\n");
    }
    skip += &format!(
        "  %fixed_byte = or i1 %skip_any{},false\n",
        t.fixups.len() - 1
    );
    skip += "  %lookup_lo = icmp uge i64 %verify_i,256\n  %lookup_hi = icmp ult i64 %verify_i,384\n  %lookup_byte = and i1 %lookup_lo,%lookup_hi\n  %idt_lo = icmp uge i64 %verify_i,1024\n  %idt_hi = icmp ult i64 %verify_i,2048\n  %idt_byte = and i1 %idt_lo,%idt_hi\n  %dynamic_byte = or i1 %lookup_byte,%idt_byte\n  %fixup_byte = or i1 %fixed_byte,%dynamic_byte\n";
    let text = include_str!("runtime/kernel_participant_entry.ll")
        .replace("{{TRAMPOLINE_BYTES}}", &encoded)
        .replace("{{TRAMPOLINE_FIXUPS}}", &(fixups + &verification))
        .replace("{{TRAMPOLINE_VERIFY_SKIP}}", &skip)
        .replace("{{GDT32}}", &0x00cf_9b00_0000_ffff_u64.to_string())
        .replace("{{GDT64}}", &0x00af_9b00_0000_ffff_u64.to_string())
        .replace("{{GDTDATA}}", &0x00cf_9300_0000_ffff_u64.to_string());
    let text = text.replace("{{ENTRY_MODE}}", &(mode as u64).to_string());
    text + &bindings::llvm() + include_str!("runtime/kernel_participant_low_tables.ll")
}

#[cfg(test)]
#[path = "systems_boot_participant_entry_tests.rs"]
mod tests;
