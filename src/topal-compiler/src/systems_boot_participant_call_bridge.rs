//! Fixed private stack loan. This object alone certifies no native execution.
use crate::CompileError;
use object::write::{Object, Relocation, Symbol, SymbolSection};
use object::{
    Architecture, BinaryFormat, Endianness, RelocationEncoding, RelocationFlags, RelocationKind,
    SectionKind, SymbolFlags, SymbolKind, SymbolScope,
};

pub(crate) const CALL: &str = "topal_x86_participant_continuation_call_v1";
pub(crate) const RETURN: &str = "topal_x86_participant_continuation_return_v1";
pub(crate) const STATE: &str = "topal_x86_participant_continuation_bridge_v1";
pub(crate) const VERIFY: &str = "topal_x86_participant_continuation_verify_v1";
pub(crate) const ROLE: &str = "participant-continuation-bridge";
pub(crate) const CALLER_BYTES: u64 = 64; // return + six saves + temporary flags

#[derive(Default)]
struct Code {
    bytes: Vec<u8>,
    references: Vec<(u64, &'static str, i64, bool)>,
    failures: Vec<usize>,
}

impl Code {
    fn emit(&mut self, bytes: &[u8]) {
        self.bytes.extend_from_slice(bytes);
    }
    fn reference(&mut self, op: &[u8], name: &'static str, addend: i64, branch: bool) {
        self.emit(op);
        self.references
            .push((self.bytes.len() as u64, name, addend, branch));
        self.emit(&[0; 4]);
    }
    fn deny(&mut self, condition: u8) {
        self.emit(&[0x0f, condition]);
        self.failures.push(self.bytes.len());
        self.emit(&[0; 4]);
    }
    fn stack_bounds(&mut self, saved: bool) {
        // R11 names the preserved caller, never a serialized source pointer.
        self.emit(&[0x49, 0x81, 0xfb]);
        self.emit(&(if saved { 0x109048_u32 } else { 0x109078_u32 }).to_le_bytes());
        self.deny(0x82);
        self.emit(&[0x49, 0x81, 0xfb]);
        self.emit(&(if saved { 0x17ffc8_u32 } else { 0x17fff8_u32 }).to_le_bytes());
        self.deny(0x87);
    }
}

fn code() -> (Code, u64) {
    let mut c = Code::default();
    c.emit(&[0x49, 0x89, 0xe3]);
    c.stack_bounds(false); // validate the complete caller extent before writes
    // SysV callee registers remain on their original retained caller stack.
    c.emit(&[0x53, 0x55, 0x41, 0x54, 0x41, 0x55, 0x41, 0x56, 0x41, 0x57]);
    c.emit(&[0x49, 0x89, 0xe3]); // R11=RSP after six saves
    c.stack_bounds(true);
    c.emit(&[0x48, 0x83, 0xff, 1]);
    c.deny(0x87); // only init0 / verify1
    c.emit(&[0x9c, 0x58, 0xa9]);
    c.emit(&1792_u32.to_le_bytes());
    c.deny(0x85);
    c.reference(&[0x48, 0x8d, 0x15], STATE, 0, false);
    c.emit(&[0x48, 0x83, 0x7a, 8, 0]);
    c.deny(0x85); // exclusive loan
    c.emit(&[0x4c, 0x89, 0x1a]); // saved caller RSP
    c.emit(&[0x48, 0xc7, 0x42, 8, 1, 0, 0, 0]);
    c.emit(&[0x48, 0x89, 0x7a, 16]); // operation
    c.reference(
        &[0x48, 0x8d, 0x25],
        "topal_x86_participant_slots_v1",
        8192,
        false,
    );
    c.emit(&[0x31, 0xed, 0x48, 0x85, 0xff, 0x0f, 0x85]);
    let to_verify = c.bytes.len();
    c.emit(&[0; 4]);
    c.reference(&[0xe8], super::entry::DRIVER, 0, true);
    c.emit(&[0xe9]);
    let to_return = c.bytes.len();
    c.emit(&[0; 4]);
    let verify = c.bytes.len();
    c.reference(&[0xe8], VERIFY, 0, true);
    let completed = c.bytes.len();
    c.bytes[to_verify..to_verify + 4]
        .copy_from_slice(&((verify as i32) - (to_verify as i32 + 4)).to_le_bytes());
    c.bytes[to_return..to_return + 4]
        .copy_from_slice(&((completed as i32) - (to_return as i32 + 4)).to_le_bytes());
    c.emit(&[0x48, 0x83, 0xf8, 1]);
    c.deny(0x85);
    c.reference(&[0x48, 0x8d, 0x15], STATE, 0, false);
    c.emit(&[0x48, 0x83, 0x7a, 8, 1]);
    c.deny(0x85);
    c.emit(&[0x4c, 0x8b, 0x1a]);
    c.stack_bounds(true);
    // Clear live stack references before giving the same stack back. The
    // bridge owner itself stays pinned; no backing is erased or reclaimed.
    c.emit(&[0x48, 0xc7, 0x02, 0, 0, 0, 0]);
    c.emit(&[0x48, 0xc7, 0x42, 8, 0, 0, 0, 0]);
    c.emit(&[0x48, 0x83, 0x42, 24, 1, 0x4c, 0x89, 0xdc]);
    for pop in [
        &[0x41, 0x5f][..],
        &[0x41, 0x5e],
        &[0x41, 0x5d],
        &[0x41, 0x5c],
        &[0x5d],
        &[0x5b],
    ] {
        c.emit(pop);
        c.emit(&[0x48, 0xc7, 0x44, 0x24, 0xf8, 0, 0, 0, 0]);
    }
    let returned = c.bytes.len() as u64;
    c.emit(&[0xc3]);
    let failed = c.bytes.len();
    for offset in &c.failures {
        c.bytes[*offset..*offset + 4]
            .copy_from_slice(&((failed as i32) - (*offset as i32 + 4)).to_le_bytes());
    }
    // A bad bridge can never return or rearm a domain. No stack is needed for
    // this monotonic poison and the existing terminal fatal disposition.
    c.reference(&[0xf0, 0x48, 0x81, 0x0d], super::entry::JOURNAL, -4, false);
    c.emit(&256_u32.to_le_bytes());
    c.reference(&[0xe9], "topal_x86_systems_fatal", 0, true);
    (c, returned)
}

pub(crate) fn object() -> Result<Vec<u8>, CompileError> {
    let (code, returned) = code();
    let mut file = Object::new(BinaryFormat::Elf, Architecture::X86_64, Endianness::Little);
    let text = file.add_section(
        Vec::new(),
        b".text.topal.participant.continuation.bridge".to_vec(),
        SectionKind::Text,
    );
    file.append_section_data(text, &code.bytes, 16);
    file.add_section(Vec::new(), b".note.GNU-stack".to_vec(), SectionKind::Other);
    for (name, value, size) in [(CALL, 0, code.bytes.len() as u64), (RETURN, returned, 0)] {
        file.add_symbol(Symbol {
            name: name.as_bytes().to_vec(),
            value,
            size,
            kind: SymbolKind::Text,
            scope: SymbolScope::Linkage,
            weak: false,
            section: SymbolSection::Section(text),
            flags: SymbolFlags::None,
        });
    }
    for (offset, name, addend, branch) in code.references {
        let symbol = file.symbol_id(name.as_bytes()).unwrap_or_else(|| {
            file.add_symbol(Symbol {
                name: name.as_bytes().to_vec(),
                value: 0,
                size: 0,
                kind: if [super::entry::DRIVER, VERIFY, "topal_x86_systems_fatal"].contains(&name) {
                    SymbolKind::Text
                } else {
                    SymbolKind::Data
                },
                scope: SymbolScope::Unknown,
                weak: false,
                section: SymbolSection::Undefined,
                flags: SymbolFlags::None,
            })
        });
        file.add_relocation(
            text,
            Relocation {
                offset,
                symbol,
                addend: addend - 4,
                flags: RelocationFlags::Generic {
                    kind: if branch {
                        RelocationKind::PltRelative
                    } else {
                        RelocationKind::Relative
                    },
                    encoding: if branch {
                        RelocationEncoding::X86Branch
                    } else {
                        RelocationEncoding::Generic
                    },
                    size: 32,
                },
            },
        )
        .map_err(|e| CompileError::Tool(e.to_string()))?;
    }
    file.write().map_err(|e| CompileError::Tool(e.to_string()))
}

pub(crate) fn inspect(bytes: &[u8]) -> Result<serde_json::Value, CompileError> {
    use object::{Object as _, ObjectSymbol as _};
    if bytes != object()?.as_slice() {
        return Err(CompileError::Tool(
            "E-SYSTEMS-PARTICIPANT-BRIDGE: changed compiler bridge object".into(),
        ));
    }
    let file = object::File::parse(bytes).map_err(|e| CompileError::Tool(e.to_string()))?;
    let imports = file
        .symbols()
        .filter(|s| s.is_undefined())
        .filter_map(|s| s.name().ok())
        .filter(|s| !s.is_empty())
        .collect::<std::collections::BTreeSet<_>>();
    Ok(
        serde_json::json!({"scope":"Private native stack bridge, object evidence only",
        "role":ROLE,"object_sha256":crate::artifact::sha256(bytes),"imports":imports,"caller_stack_bytes":CALLER_BYTES,
        "borrowed_stack_bytes":8192,"saved_registers":["rbx","rbp","r12","r13","r14","r15"],
        "live_stack_reference_cleared":true,"production_qualified":false}),
    )
}
