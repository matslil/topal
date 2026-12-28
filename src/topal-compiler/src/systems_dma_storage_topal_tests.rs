// TOPAL-SYSTEMS-DMA-SPLIT-READ-001. Read semantic values directly. The
// kernel fixture and its enum spellings stay out of the object writer.
use topal_language::{Session, Value, modules::resolve_source_file};
use topal_semantics::{
    DmaClaim, DmaDirection, DmaOwner, DmaPlacement, DmaVisibilityPolicy, SplitReadRequest,
};

fn tuple<const N: usize>(value: &Value) -> &[Value; N] {
    let Value::Tuple(fields) = value else {
        panic!("expected tuple");
    };
    fields
        .as_slice()
        .try_into()
        .expect("expected exact row width")
}

fn some(value: &Value) -> &Value {
    let Value::Optional {
        payload: Some(inner),
        ..
    } = value
    else {
        panic!("missing request or placement")
    };
    inner
}

fn list(value: &Value) -> &[Value; 5] {
    let Value::List { entries, .. } = value else {
        panic!("expected list")
    };
    entries
        .as_slice()
        .try_into()
        .expect("expected five entries")
}

fn number(value: &Value) -> u64 {
    let Value::Int(n) = value else {
        panic!("expected integer")
    };
    n.try_into().expect("unsigned 64-bit field")
}

fn tag<'a>(value: &'a Value, expected: &str) -> &'a str {
    let Value::Enum {
        type_name,
        alternative,
        declaration: Some(_),
    } = value
    else {
        panic!("expected a declared enum")
    };
    assert_eq!(type_name, expected);
    alternative
}

fn owner(value: &Value) -> DmaOwner {
    let [device, lifetime, translation_domain] = tuple(value).each_ref().map(number);
    DmaOwner {
        device,
        lifetime,
        translation_domain,
    }
}

fn claim(value: &Value) -> DmaClaim {
    let [label, slot, byte_count, alignment] = tuple(value).each_ref().map(number);
    DmaClaim {
        label,
        slot,
        byte_count,
        alignment,
    }
}

fn placement(value: &Value) -> DmaPlacement {
    let [slot, byte_count, capacity, alignment] = tuple(value).each_ref().map(number);
    DmaPlacement {
        slot,
        byte_count,
        capacity,
        alignment,
    }
}

fn request(value: &Value) -> SplitReadRequest {
    let [intent, backing] = tuple(value);
    let [role, direction, source, reservation] = tuple(some(intent));
    SplitReadRequest {
        owner: owner(source),
        role: match tag(role, "Role") {
            "DescriptorTable" => SplitReadRole::DescriptorTable,
            "AvailableRing" => SplitReadRole::AvailableRing,
            "UsedRing" => SplitReadRole::UsedRing,
            "CommandHeader" => SplitReadRole::CommandHeader,
            "CommandReply" => SplitReadRole::CommandReply,
            _ => panic!("unexpected split read role"),
        },
        direction: match tag(direction, "Direction") {
            "MemoryToDevice" => DmaDirection::MemoryToDevice,
            "DeviceToMemory" => DmaDirection::DeviceToMemory,
            _ => panic!("unexpected split read direction"),
        },
        visibility: DmaVisibilityPolicy::ProviderManaged,
        claim: claim(reservation),
        placement: placement(some(backing)),
    }
}

fn topal_plan() -> SplitReadPlan {
    let input = include_str!("../../../linux-kernel/tools/block/x86_64/q35-backing.t");
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../linux-kernel/kernel");
    let mut trace = std::io::sink();
    let source = resolve_source_file(input, Some(&root), &mut trace).unwrap();
    let value = source.evaluate(&mut Session::new(), &mut trace).unwrap();
    let [full, empty, partial, foreign, returned, reused, proposals] = tuple(&value);
    for missing in [empty, partial, foreign, returned] {
        assert!(matches!(missing, Value::Optional { payload: None, .. }));
    }
    assert_eq!(full, reused);
    let [source, held, offers] = tuple(proposals);
    let owner = owner(source);
    assert_eq!(
        (owner.device, owner.lifetime, owner.translation_domain),
        (7, 3, 9)
    );
    let live = list(held).each_ref().map(claim);
    assert_eq!(live.map(|c| c.label), [31, 32, 33, 34, 35]);
    assert_eq!(live.map(|c| c.slot), [81, 37, 91, 63, 15]);
    assert_eq!(live.map(|c| c.alignment), [16, 2, 4, 8, 1]);
    let slots = list(some(full)).each_ref().map(placement);
    let offered = tuple::<5>(offers).each_ref().map(request);
    SplitReadPlan::check(owner, &live, &slots, &offered).unwrap()
}

#[test]
fn private_slot_tail_stays_outside_the_usable_symbol() {
    let plan = topal_plan();
    let slots = split_slots(&plan);
    assert_eq!(
        slots.map(|slot| slot.capacity_bytes),
        [4096, 518, 2054, 16, 4096]
    );
    assert_eq!(slots.map(|slot| slot.alignment), [16, 2, 4, 8, 16]);
    assert!(emit_x86_64_split_read_storage(&plan, 10_783, 16).is_err());
    assert!(emit_x86_64_split_read_storage(&plan, 10_784, 8).is_err());
    let bytes = emit_x86_64_split_read_storage(&plan, 10_784, 16).unwrap();
    let file = object::File::parse(bytes.as_slice()).unwrap();
    assert_eq!(file.architecture(), Architecture::X86_64);
    assert_eq!(file.kind(), object::ObjectKind::Relocatable);
    assert!(!file.sections().any(|s| s.kind() == SectionKind::Text));
    let section = file.section_by_name(".bss.topal.dma").unwrap();
    assert_eq!(section.kind(), SectionKind::UninitializedData);
    assert!(section.file_range().is_none());
    assert_eq!((section.size(), section.align()), (10_784, 16));
    let reply = file.symbol_by_name("topal_x86_split_reply").unwrap();
    assert_eq!((reply.address(), reply.size()), (6688, 513));
    assert_eq!(
        file.symbols()
            .filter(|s| s.kind() == SymbolKind::Data)
            .count(),
        5
    );
    assert!(
        file.sections()
            .all(|section| section.relocations().next().is_none())
    );
    let mut short = slots;
    short[4].capacity_bytes = 512;
    rejected(&short, 10_784);
}

#[test]
fn provider_order_moves_backing_without_changing_transport_roles() {
    // This fixture starts in transport order. Give the reply the first
    // slot and check that its private tail moves with the usable extent.
    let rows = *topal_plan().in_storage_order();
    let claims = rows.map(|row| row.claim);
    let mut inventory = rows.map(|row| row.placement);
    inventory.rotate_right(1);
    let plan = SplitReadPlan::check(rows[0].owner, &claims, &inventory, &rows).unwrap();
    let bytes = emit_x86_64_split_read_storage(&plan, 10_784, 16).unwrap();
    let file = object::File::parse(bytes.as_slice()).unwrap();
    for (name, offset, length) in [
        ("topal_x86_split_reply", 0, 513),
        ("topal_x86_split_table", 4096, 4096),
        ("topal_x86_split_available", 8192, 518),
        ("topal_x86_split_used", 8712, 2054),
        ("topal_x86_split_header", 10768, 16),
    ] {
        let symbol = file.symbol_by_name(name).unwrap();
        assert_eq!((symbol.address(), symbol.size()), (offset, length));
    }
}

#[test]
fn padding_counts_toward_budget_but_is_outside_the_symbols() {
    let mut object = data_object();
    let slots = split_slots(&topal_plan()).map(|slot| Slot {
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
        ("topal_x86_split_table", 0, 4096),
        ("topal_x86_split_available", 4096, 518),
        ("topal_x86_split_used", 4616, 2054),
        ("topal_x86_split_header", 6672, 16),
        ("topal_x86_split_reply", 6688, 513),
    ] {
        let symbol = file.symbol_by_name(name).unwrap();
        assert_eq!(symbol.kind(), SymbolKind::Data);
        assert_eq!(symbol.section_index(), Some(section.index()));
        assert_eq!((symbol.address(), symbol.size()), (offset, length));
    }
}
