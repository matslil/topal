//! Complete x86 exception-owner contents; constructing bytes activates nothing.
use crate::CompileError;

pub(crate) const SLOT_BYTES: u64 = 36864;
pub(crate) const EXCEPTION_OFFSET: u64 = 12288;
pub(crate) const EXCEPTION_BYTES: u64 = 24576;
pub(crate) const METADATA_BYTES: u64 = 12288;
pub(crate) const STACK_BYTES: u64 = 4096;

pub(crate) fn boot_gdt() -> [u64; 6] {
    // Derive the supported bootstrap layout from its actual builder rather
    // than maintaining an independently changing user-segment definition.
    let at = (super::super::GDT_ADDRESS - super::super::X86_PROTECTED_PAYLOAD_ADDRESS) as usize;
    let mut image = vec![0; at + 48];
    super::super::install_gdt(&mut image).unwrap();
    std::array::from_fn(|i| {
        u64::from_le_bytes(image[at + i * 8..at + i * 8 + 8].try_into().unwrap())
    })
}

fn put16(bytes: &mut [u8], at: usize, value: u16) {
    bytes[at..at + 2].copy_from_slice(&value.to_le_bytes());
}
fn put32(bytes: &mut [u8], at: usize, value: u32) {
    bytes[at..at + 4].copy_from_slice(&value.to_le_bytes());
}
fn put64(bytes: &mut [u8], at: usize, value: u64) {
    bytes[at..at + 8].copy_from_slice(&value.to_le_bytes());
}

pub(crate) fn stack_ranges(slot: u64) -> Result<[(u64, u64); 3], CompileError> {
    // IST1 notification, IST2 ordinary kernel fault, IST3 nested/double fault.
    let end = slot
        .checked_add(SLOT_BYTES)
        .filter(|end| slot % 4096 == 0 && slot >= 0x200000 && *end <= 1 << 30)
        .ok_or_else(|| CompileError::Tool("unqualified domain exception-stack owner".into()))?;
    Ok(std::array::from_fn(|i| {
        let top = end - i as u64 * STACK_BYTES;
        (top - STACK_BYTES, top)
    }))
}

pub(crate) fn exception_bytes(
    slot: u64,
    low: u64,
    vectors: u64,
    bsp_gdt: [u64; 6],
    bsp_idt: &[u8; 4096],
    bsp: bool,
    busy: bool,
) -> Result<Vec<u8>, CompileError> {
    let invalid = || {
        CompileError::Tool(
            "E-SYSTEMS-BOOT-DOMAIN-EXCEPTIONS: unqualified geometry or bootstrap layout".into(),
        )
    };
    if slot % 4096 != 0
        || slot < 0x200000
        || slot.checked_add(SLOT_BYTES).is_none_or(|end| end > 1 << 30)
        || low % 4096 != 0
        || low < 4096
        || low.checked_add(4096).is_none_or(|end| end > 0xa0000)
        || vectors % 32 != 0
        || vectors < 0x200000
        || vectors
            .checked_add(super::VECTORS * super::STRIDE)
            .is_none_or(|end| end > 1 << 30)
    {
        return Err(invalid());
    }
    if !(slot + SLOT_BYTES <= vectors || vectors + super::VECTORS * super::STRIDE <= slot) {
        return Err(invalid());
    }
    let bootstrap = boot_gdt();
    // Only descriptor accessed bits may differ from the actual boot builder.
    if bsp_gdt
        .iter()
        .zip(bootstrap)
        .enumerate()
        .any(|(i, (actual, wanted))| {
            let mask = if i == 0 { u64::MAX } else { !(1 << 40) };
            actual & mask != wanted & mask
        })
    {
        return Err(invalid());
    }
    let ex = slot + EXCEPTION_OFFSET;
    let tss = ex + 128;
    let stacks = stack_ranges(slot)?;
    let mut bytes = vec![0; EXCEPTION_BYTES as usize];
    let task_index = if bsp { 6 } else { 4 };
    if bsp {
        for (i, value) in bsp_gdt.into_iter().enumerate() {
            put64(&mut bytes, i * 8, value);
        }
    } else {
        for (i, value) in [
            (1, 0x00cf9b000000ffff),
            (2, 0x00af9b000000ffff),
            (3, 0x00cf93000000ffff),
        ] {
            put64(&mut bytes, i * 8, value);
        }
    }
    let descriptor = ((tss & 0xffffff) << 16)
        | ((tss & 0xff000000) << 32)
        | 0x890000000067
        | if busy { 1 << 41 } else { 0 };
    put64(&mut bytes, task_index * 8, descriptor);
    put64(&mut bytes, task_index * 8 + 8, tss >> 32);
    put64(&mut bytes, 128 + 4, slot + 8192);
    for (i, (_, end)) in stacks.into_iter().enumerate() {
        put64(&mut bytes, 128 + 36 + i * 8, end);
    }
    put16(&mut bytes, 128 + 102, 104);
    if bsp {
        bytes[8192..12288].copy_from_slice(bsp_idt);
    }
    for vector in 0..256usize {
        let real = ((low >> 4) << 16) | 0x1e0;
        put32(&mut bytes, 1024 + vector * 4, real as u32);
        let fault32 = low + 0x3e0;
        let gate32 = (fault32 & 0xffff) | ((fault32 & 0xffff0000) << 32) | (8 << 16) | (0x8e << 40);
        put64(&mut bytes, 4096 + vector * 8, gate32);
        // The BSP keeps every existing application/USER recovery gate. Only
        // the dedicated terminal notification and double-fault gates change.
        if !bsp || matches!(vector, 2 | 8) {
            let target = vectors + vector as u64 * super::STRIDE;
            let ist = if vector == 2 {
                1
            } else if vector == 8 {
                3
            } else {
                2
            };
            let gate = (target & 0xffff)
                | ((target & 0xffff0000) << 32)
                | (16 << 16)
                | (ist << 32)
                | (0x8e << 40);
            put64(&mut bytes, 8192 + vector * 16, gate);
            put64(&mut bytes, 8192 + vector * 16 + 8, target >> 32);
        }
    }
    for (at, limit, base, wide) in [
        (256, 4095, ex + 8192, true),
        (272, 2047, ex + 4096, false),
        (288, 1023, ex + 1024, false),
        (304, 63, ex, false),
        (312, 63, ex, true),
    ] {
        put16(&mut bytes, at, limit);
        if wide {
            put64(&mut bytes, at + 2, base);
        } else {
            put32(&mut bytes, at + 2, base as u32);
        }
    }
    Ok(bytes)
}
