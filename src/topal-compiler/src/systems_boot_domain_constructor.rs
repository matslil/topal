//! Domain-lifetime integration of the previously qualified private constructor.
//! Building this component neither activates it nor qualifies a native session.
use super::super::{participant_continuation as continuation, participant_entry::Mode};

fn replace(text: String, from: &str, to: &str) -> String {
    assert_eq!(
        text.matches(from).count(),
        1,
        "domain constructor template changed"
    );
    text.replacen(from, to, 1)
}

pub(crate) fn llvm(mode: super::Mode) -> String {
    let mut text = continuation::llvm(Mode::Normal);
    let fail = text.find("define internal void @p.fail(").unwrap();
    let end = fail + text[fail..].find("\n}\n").unwrap() + 3;
    text.replace_range(fail..end, &format!(
        "define internal void @p.fail(i64 %reason) nounwind noinline noreturn noredzone noimplicitfloat {{\n  call void @{}(i64 %reason)\n  unreachable\n}}\n", super::ABORT));
    text = replace(
        text,
        "  %low = call i64 @p.inputs()\n",
        "  %low = call i64 @p.inputs()\n  call void @p.domain.prepare()\n",
    );
    text = replace(
        text,
        "configure:\n  %cr0 = call i64 @p.cr0()",
        "configure:\n  call void @p.domain.adopt()\n  %cr0 = call i64 @p.cr0()",
    );
    text = replace(
        text,
        "  call void @p.delay(i64 100)\n  call void @p.snapshot(i64 0)",
        "  call void @p.delay(i64 100)\n  call void @p.domain.put(i64 12,i64 1)\n  call void @p.snapshot(i64 0)\n  call void @p.domain.ready(i64 0)",
    );
    text = replace(
        text,
        "  call void @p.snapshot(i64 %slot)\n  call void @p.mb",
        "  call void @p.snapshot(i64 %slot)\n  call void @p.domain.ready(i64 %slot)\n  call void @p.mb",
    );
    text = replace(
        text,
        "  call void @p.put(i64 6,i64 %cfg)\n",
        "  call void @p.put(i64 6,i64 %cfg)\n  call void @p.domain.put(i64 17,i64 %cfg)\n",
    );
    let restore = text.find("  %prior_cfg = call i64 @p.j(i64 6)").unwrap();
    let after = restore
        + text[restore..]
            .find("  call void @p.c.snapshot(i1 true)")
            .unwrap();
    text.replace_range(restore..after, "  call void @p.domain.live()\n");
    // Historical boot facts stay unchanged. Current descriptors are instead
    // bound to this slot's adopted GDT/IDT and the correct local task selector.
    let current = text.find("  %initial = icmp eq i64 %slot,0\n").unwrap();
    let end = current
        + text[current..]
            .find("  %data = icmp eq i16 %ds,24")
            .unwrap();
    text.replace_range(current..end,
        "  %initial = icmp eq i64 %slot,0\n  %wanted_tr = select i1 %initial,i64 48,i64 32\n  %same_g = icmp eq i64 %gb,%ex\n  %same_d = icmp eq i64 %db,%idt\n  %limit_g = icmp eq i16 %gl,63\n  %limit_d = icmp eq i16 %dl,4095\n  %task = icmp eq i64 %tr64,%wanted_tr\n");
    // Late retained validation must also sample the domain, not just the
    // preceding constructor's immutable owner snapshot.
    text = replace(
        text,
        "define internal void @p.c.complete() nounwind noinline noredzone noimplicitfloat {\n",
        "define internal void @p.c.complete() nounwind noinline noredzone noimplicitfloat {\n  call void @p.domain.live()\n",
    );
    text = replace(
        text,
        "  call void @topal_x86_entry_experiment_observe_v1(i64 4,i64 %slot)\n  call void @p.park()\n",
        "  call void @topal_x86_entry_experiment_observe_v1(i64 4,i64 %slot)\n  call void @p.domain.secondary()\n",
    );
    text = replace(
        text,
        "  call void @p.c.snapshot(i1 true)\n  call void @topal_x86_entry_experiment_observe_v1(i64 5,i64 0)\n",
        "  call void @p.c.snapshot(i1 true)\n  call void @p.domain.probe()\n  call void @topal_x86_entry_experiment_observe_v1(i64 5,i64 0)\n",
    );
    text = descriptors(text);
    text + &helpers(mode)
}

fn descriptors(mut text: String) -> String {
    text = replace(
        text,
        "  %ist = add i64 %ex,24576\n",
        "  %ist = add i64 %ex,24576\n  call void @p.zero(i64 %ex,i64 3072)\n",
    );
    text = replace(
        text,
        "  %g4 = add i64 %ex,32\n  %g5 = add i64 %ex,40\n",
        "  %bsp = icmp eq i64 %slot,0\n  call void @p.domain.gdt(i64 %ex,i1 %bsp)\n  %task_at = select i1 %bsp,i64 48,i64 32\n  %task_hi = add i64 %task_at,8\n  %g4 = add i64 %ex,%task_at\n  %g5 = add i64 %ex,%task_hi\n",
    );
    text = replace(
        text,
        "  call void @p.write(i64 %istp,i64 %ist)\n",
        "  call void @p.write(i64 %istp,i64 %ist)\n  %fault_ist = sub i64 %ist,4096\n  %nested_ist = sub i64 %ist,8192\n  %fault_istp = add i64 %istp,8\n  %nested_istp = add i64 %istp,16\n  call void @p.write(i64 %fault_istp,i64 %fault_ist)\n  call void @p.write(i64 %nested_istp,i64 %nested_ist)\n",
    );
    let start = text
        .find("  %fault = ptrtoint ptr @topal_x86_entry_experiment_fault_v1 to i64")
        .unwrap();
    let end = start + text[start..].find("  br label %vectors").unwrap();
    text.replace_range(start..end, "  %old_idt = call i64 @p.boot(i64 11)\n");
    text = replace(
        text,
        "  call void @p.write(i64 %a64,i64 %gate64)\n  call void @p.write(i64 %a64hi,i64 %upper64)\n",
        &format!(
            "  %target_delta = shl i64 %v,5\n  %fault = add i64 ptrtoint (ptr @{} to i64),%target_delta\n  %nmi = icmp eq i64 %v,2\n  %nested = icmp eq i64 %v,8\n  %fault_ist_index = select i1 %nested,i64 3,i64 2\n  %ist_index = select i1 %nmi,i64 1,i64 %fault_ist_index\n  %ist_bits = shl i64 %ist_index,32\n  %lo64 = and i64 %fault,65535\n  %mid64 = and i64 %fault,4294901760\n  %bits64 = shl i64 %mid64,32\n  %offset64 = or i64 %lo64,%bits64\n  %without_ist = or i64 %offset64,156130652192768\n  %gate64 = or i64 %without_ist,%ist_bits\n  %upper64 = lshr i64 %fault,32\n  %old_gate_at = add i64 %old_idt,%d64\n  %old_gate_hi = add i64 %old_gate_at,8\n  %old_gate = call i64 @p.read(i64 %old_gate_at)\n  %old_upper = call i64 @p.read(i64 %old_gate_hi)\n  %terminal = or i1 %nmi,%nested\n  %other = xor i1 %terminal,true\n  %preserve = and i1 %bsp,%other\n  %selected = select i1 %preserve,i64 %old_gate,i64 %gate64\n  %selected_hi = select i1 %preserve,i64 %old_upper,i64 %upper64\n  call void @p.write(i64 %a64,i64 %selected)\n  call void @p.write(i64 %a64hi,i64 %selected_hi)\n",
            super::TABLE
        ),
    );
    text
}

fn helpers(mode: super::Mode) -> String {
    let mut gdt = String::new();
    for (index, value) in super::layout::boot_gdt().into_iter().enumerate() {
        let mask = if index == 0 { u64::MAX } else { !(1 << 40) };
        gdt += &format!(
            "  %source{index} = add i64 %original,{}\n  %word{index} = call i64 @p.read(i64 %source{index})\n  %masked{index} = and i64 %word{index},{mask}\n  %valid{index} = icmp eq i64 %masked{index},{}\n  call void @p.require(i1 %valid{index},i64 303)\n  %destination{index} = add i64 %ex,{}\n  call void @p.write(i64 %destination{index},i64 %word{index})\n",
            index * 8,
            value & mask,
            index * 8
        );
    }
    let mut bindings = String::new();
    for (index, value) in [
        (2, "1".to_string()),
        (3, "2".into()),
        (8, "100000000".into()),
        (
            13,
            "ptrtoint (ptr @topal_x86_boot_processors_v1 to i64)".into(),
        ),
        (
            14,
            "ptrtoint (ptr @topal_x86_entry_experiment_v1 to i64)".into(),
        ),
        (
            15,
            "ptrtoint (ptr @topal_x86_participant_slots_v1 to i64)".into(),
        ),
        (
            16,
            "ptrtoint (ptr @topal_x86_image_boot_observation_v1 to i64)".into(),
        ),
        (18, "4275044352".into()),
        (19, format!("ptrtoint (ptr @{} to i64)", super::TABLE)),
    ] {
        bindings += &format!("  call void @p.domain.put(i64 {index},i64 {value})\n");
    }
    include_str!("runtime/kernel_boot_domain_constructor.ll")
        .replace("{{DOMAIN_GDT}}", &gdt)
        .replace("{{DOMAIN_BINDINGS}}", &bindings)
        + &include_str!("runtime/kernel_boot_domain_probe.ll")
            .replace("{{DOMAIN_MODE}}", &(mode as u64).to_string())
}
