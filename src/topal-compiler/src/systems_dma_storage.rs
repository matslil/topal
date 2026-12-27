//! Private backing for an already selected provider. No addresses or device policy
//! cross the object boundary here. TOPAL-SYSTEMS-DMA-BUFFER-001.

use std::collections::BTreeSet;

use object::write::{Object, Symbol, SymbolSection};
use object::{SectionKind, SymbolFlags, SymbolKind, SymbolScope};
use topal_language::compiler::{CompilerDmaBufferRequest, CompilerDmaBufferRole};

use super::{
    X86_SYSTEMS_DMA_ENTROPY_PAYLOAD_SYMBOL, X86_SYSTEMS_DMA_STORAGE_SECTION,
    X86_SYSTEMS_DMA_VIRTQUEUE_CONTROL_SYMBOL,
};
use crate::CompileError;

#[derive(Clone, Copy)]
struct Slot {
    name: &'static str,
    usable_bytes: u64,
    capacity_bytes: u64,
    alignment: u64,
}

pub(super) fn append_initial(object: &mut Object<'_>) -> Result<(), CompileError> {
    let slots = CompilerDmaBufferRequest::INITIAL_Q35_VIRTIO_RNG.map(|request| Slot {
        name: match request.role {
            CompilerDmaBufferRole::VirtqueueControl => X86_SYSTEMS_DMA_VIRTQUEUE_CONTROL_SYMBOL,
            CompilerDmaBufferRole::EntropyPayload => X86_SYSTEMS_DMA_ENTROPY_PAYLOAD_SYMBOL,
        },
        usable_bytes: request.byte_count,
        capacity_bytes: request.byte_count,
        alignment: request.alignment_bytes,
    });
    append_storage(object, &slots, 8192, 4096)
}

// Validate the complete layout before modifying the object. Reserve the section
// once so no unchecked per-slot rounding occurs in the object writer.
fn append_storage(
    object: &mut Object<'_>,
    slots: &[Slot],
    budget: u64,
    alignment_limit: u64,
) -> Result<(), CompileError> {
    if slots.is_empty() {
        return Err(CompileError::Tool("empty DMA storage plan".into()));
    }
    let mut names = BTreeSet::new();
    let mut offsets = Vec::with_capacity(slots.len());
    let mut size = 0_u64;
    let mut alignment = 1;
    for slot in slots {
        if slot.name.is_empty()
            || slot.name.contains('\0')
            || !names.insert(slot.name)
            || object.symbol_id(slot.name.as_bytes()).is_some()
        {
            return Err(CompileError::Tool(
                "invalid or duplicate DMA storage symbol".into(),
            ));
        }
        if slot.usable_bytes == 0
            || slot.usable_bytes > slot.capacity_bytes
            || !slot.alignment.is_power_of_two()
            || slot.alignment > alignment_limit
        {
            return Err(CompileError::Tool(
                "invalid DMA storage extent or alignment".into(),
            ));
        }
        let start = size
            .checked_next_multiple_of(slot.alignment)
            .ok_or_else(|| {
                CompileError::Tool("DMA storage alignment overflows the section".into())
            })?;
        size = start
            .checked_add(slot.capacity_bytes)
            .filter(|&end| end <= budget)
            .ok_or_else(|| CompileError::Tool("DMA storage exceeds the section budget".into()))?;
        offsets.push(start);
        alignment = alignment.max(slot.alignment);
    }

    let section = object.add_section(
        Vec::new(),
        X86_SYSTEMS_DMA_STORAGE_SECTION.as_bytes().to_vec(),
        SectionKind::UninitializedData,
    );
    object.append_section_bss(section, size, alignment);
    for (slot, offset) in slots.iter().zip(offsets) {
        object.add_symbol(Symbol {
            name: slot.name.as_bytes().to_vec(),
            value: offset,
            size: slot.usable_bytes,
            kind: SymbolKind::Data,
            scope: SymbolScope::Linkage,
            weak: false,
            section: SymbolSection::Section(section),
            flags: SymbolFlags::None,
        });
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use object::{
        Architecture, BinaryFormat, Endianness, Object as _, ObjectSection as _, ObjectSymbol as _,
    };

    use super::*;

    fn data_object() -> Object<'static> {
        Object::new(BinaryFormat::Elf, Architecture::X86_64, Endianness::Little)
    }

    #[test]
    fn initial_storage_preserves_both_page_symbols_byte_for_byte() {
        // Independent, fixed reference for the original two page reservations.
        let mut reference = data_object();
        let storage = reference.add_section(
            Vec::new(),
            b".bss.topal.dma".to_vec(),
            SectionKind::UninitializedData,
        );
        for name in [
            "topal_x86_systems_dma_virtqueue_control",
            "topal_x86_systems_dma_entropy_payload",
        ] {
            let value = reference.append_section_bss(storage, 4096, 4096);
            reference.add_symbol(Symbol {
                name: name.as_bytes().to_vec(),
                value,
                size: 4096,
                kind: SymbolKind::Data,
                scope: SymbolScope::Linkage,
                weak: false,
                section: SymbolSection::Section(storage),
                flags: SymbolFlags::None,
            });
        }
        let mut actual = data_object();
        append_initial(&mut actual).unwrap();
        assert_eq!(actual.write().unwrap(), reference.write().unwrap());
    }

    fn slot(name: &'static str, bytes: u64, alignment: u64) -> Slot {
        Slot {
            name,
            usable_bytes: bytes,
            capacity_bytes: bytes,
            alignment,
        }
    }

    // TK-DEC-866. Use the same typed transport and pool decisions as the
    // Topal tools. The fixture has no access to the private symbol names.
    fn topal_slots() -> [Slot; 5] {
        use topal_language::{Session, Value, modules::resolve_source_file};

        let input = include_str!("../../../linux-kernel/tools/block/x86_64/q35-backing.t");
        let root =
            std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../linux-kernel/kernel");
        let mut trace = std::io::sink();
        let source = resolve_source_file(input, Some(&root), &mut trace).unwrap();
        let Value::Tuple(cases) = source.evaluate(&mut Session::new(), &mut trace).unwrap() else {
            panic!("expected backing comparisons")
        };
        let [full, empty, partial, foreign, released, reused] = cases.as_slice() else {
            panic!("expected six cases")
        };
        for missing in [empty, partial, foreign, released] {
            assert!(matches!(missing, Value::Optional { payload: None, .. }));
        }
        assert_eq!(full, reused);
        let Value::Optional {
            payload: Some(plan),
            ..
        } = full
        else {
            panic!("expected a complete inventory")
        };
        let Value::List { entries, .. } = plan.as_ref() else {
            panic!("expected ordered slots")
        };
        let names = [
            (81, "table"),
            (37, "available"),
            (91, "used"),
            (63, "header"),
            (15, "reply"),
        ];
        assert_eq!(entries.len(), names.len());
        std::array::from_fn(|i| {
            let (expected, name) = names[i];
            let Value::Tuple(fields) = &entries[i] else {
                panic!("expected a slot")
            };
            let [
                Value::Int(id),
                Value::Int(length),
                Value::Int(capacity),
                Value::Int(alignment),
            ] = fields.as_slice()
            else {
                panic!("expected slot identity, length, capacity and alignment")
            };
            assert_eq!(id, &expected.into());
            Slot {
                name,
                usable_bytes: length.try_into().unwrap(),
                capacity_bytes: capacity.try_into().unwrap(),
                alignment: alignment.try_into().unwrap(),
            }
        })
    }

    #[test]
    fn padding_counts_toward_budget_but_is_outside_the_symbols() {
        let mut object = data_object();
        let slots = topal_slots().map(|slot| Slot {
            capacity_bytes: slot.usable_bytes,
            ..slot
        });
        rejected(&slots, 7200);
        append_storage(&mut object, &slots, 7201, 16).unwrap();
        let bytes = object.write().unwrap();
        let file = object::File::parse(bytes.as_slice()).unwrap();
        let section = file.section_by_name(".bss.topal.dma").unwrap();
        assert_eq!(section.kind(), SectionKind::UninitializedData);
        assert!(section.file_range().is_none());
        assert_eq!((section.size(), section.align()), (7201, 16));
        for (name, offset, length) in [
            ("table", 0, 4096),
            ("available", 4096, 518),
            ("used", 4616, 2054),
            ("header", 6672, 16),
            ("reply", 6688, 513),
        ] {
            let symbol = file.symbol_by_name(name).unwrap();
            assert_eq!(symbol.kind(), SymbolKind::Data);
            assert_eq!(symbol.section_index(), Some(section.index()));
            assert_eq!((symbol.address(), symbol.size()), (offset, length));
        }
    }

    #[test]
    fn private_slot_tail_stays_outside_the_usable_symbol() {
        let mut slots = topal_slots();
        assert_eq!(
            slots.map(|slot| slot.capacity_bytes),
            [4096, 518, 2054, 16, 4096]
        );
        assert_eq!(slots.map(|slot| slot.alignment), [16, 2, 4, 8, 16]);
        rejected(&slots, 10_783);
        let mut object = data_object();
        append_storage(&mut object, &slots, 10_784, 16).unwrap();
        let bytes = object.write().unwrap();
        let file = object::File::parse(bytes.as_slice()).unwrap();
        assert_eq!(
            file.section_by_name(".bss.topal.dma").unwrap().size(),
            10_784
        );
        let reply = file.symbol_by_name("reply").unwrap();
        assert_eq!((reply.address(), reply.size()), (6688, 513));
        slots[4].capacity_bytes = 512;
        rejected(&slots, 10_784);
    }

    #[test]
    fn start_alignment_is_independent_of_the_size_budget() {
        let mut object = data_object();
        let slots = [slot("status", 1, 4096)];
        assert!(append_storage(&mut object, &slots, 1, 2048).is_err());
        append_storage(&mut object, &slots, 1, 4096).unwrap();
        let bytes = object.write().unwrap();
        let file = object::File::parse(bytes.as_slice()).unwrap();
        let section = file.section_by_name(".bss.topal.dma").unwrap();
        assert_eq!((section.size(), section.align()), (1, 4096));
    }

    fn rejected(slots: &[Slot], budget: u64) {
        let mut object = data_object();
        let before = object.write().unwrap();
        assert!(append_storage(&mut object, slots, budget, 4096).is_err());
        assert_eq!(object.write().unwrap(), before);
    }

    #[test]
    fn invalid_or_overflowing_layout_leaves_no_partial_storage() {
        rejected(&[], 8192);
        for bad in [
            slot("", 1, 1),
            slot("broken\0suffix", 1, 1),
            slot("first", 1, 1),
            slot("empty", 0, 1),
            slot("zero", 1, 0),
            slot("odd", 1, 3),
            slot("large", 1, 16384),
        ] {
            rejected(&[slot("first", 1, 1), bad], 8192);
        }
        let first = slot("first", u64::MAX, 1);
        rejected(&[first, slot("padding", 1, 2)], u64::MAX);
        rejected(&[first, slot("extent", 1, 1)], u64::MAX);
    }

    #[test]
    fn existing_symbol_prevents_a_second_definition() {
        let mut object = data_object();
        append_initial(&mut object).unwrap();
        let before = object.write().unwrap();
        assert!(append_initial(&mut object).is_err());
        assert_eq!(object.write().unwrap(), before);
    }
}
