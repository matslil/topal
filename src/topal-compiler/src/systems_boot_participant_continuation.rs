//! Explicit private integration component; public initialization stays refused.
use super::participant_entry::{self as entry, Mode};

pub(crate) const ROLE: &str = "participant-continuation";
pub(crate) const TABLE_ROLE: &str = "image-tables-continuation";

#[path = "systems_boot_participant_call_bridge.rs"]
pub(crate) mod bridge;

#[path = "systems_boot_participant_continuation_state.rs"]
pub(crate) mod state;

#[path = "systems_boot_participant_continuation_contract.rs"]
mod contract;
pub(crate) use contract::contract;

pub(crate) fn table_support(runtime: String) -> String {
    let globals = format!(
        "\n@{} = global [16 x i64] zeroinitializer,align 8\n@{} = global [{} x i64] zeroinitializer,align 8\n",
        bridge::STATE,
        state::SNAPSHOT,
        state::WORDS
    );
    let runtime = runtime + &globals;
    let mut ranges = String::new();
    let mut zeros = String::new();
    for (symbol, words) in [(bridge::STATE, 16), (state::SNAPSHOT, state::WORDS)] {
        ranges += &format!(
            "  call void @e.range(i64 ptrtoint (ptr @{symbol} to i64),i64 {})\n",
            words * 8
        );
        zeros += &format!(
            "  call void @k.image.verify_zero(i64 ptrtoint (ptr @{symbol} to i64),i64 {words})\n"
        );
    }
    let runtime = replace(
        runtime,
        "  call void @e.range(i64 %journal,i64 256)\n",
        &("  call void @e.range(i64 %journal,i64 256)\n".to_string() + &ranges),
    );
    let runtime = replace(
        runtime,
        "  call void @k.image.verify_zero(i64 %journal,i64 32)\n",
        &("  call void @k.image.verify_zero(i64 %journal,i64 32)\n".to_string() + &zeros),
    );
    let runtime = replace(
        runtime,
        "  call void @s.startup.verify(i64 %b,i64 %p)\n  call void @e.support(i1 false)\n",
        "  call void @c.support.verify()\n",
    );
    runtime
        + &format!(
            "\ndeclare i64 @{}(i64) nounwind\n\
define internal void @c.support.verify() nounwind noinline noredzone noimplicitfloat {{\n\
  %status = call i64 @{}(i64 1)\n\
  %ok = icmp eq i64 %status,1\n\
  call void @k.image.require(i1 %ok)\n\
  ret void\n}}\n",
            bridge::CALL,
            bridge::CALL
        )
}

fn replace(text: String, from: &str, to: &str) -> String {
    assert_eq!(
        text.matches(from).count(),
        1,
        "entry integration template changed"
    );
    text.replacen(from, to, 1)
}

pub(crate) fn llvm(mode: Mode) -> String {
    // Keep the preceding terminal component exactly unchanged. This distinct
    // fixture uses the qualified BSP current-context route and returns a native
    // constructor result; it does not produce a source arrival resource.
    let text = entry::llvm(mode);
    let text = replace(
        text,
        "define void @topal_x86_boot_participant_experiment_v1() nounwind noinline noreturn noredzone noimplicitfloat {",
        "define i64 @topal_x86_boot_participant_experiment_v1() nounwind noinline noredzone noimplicitfloat {",
    );
    let start = text
        .find("configure:\n  %slot0 = call i64 @p.slot(i64 0)")
        .unwrap();
    let end = start + text[start..].find("  %cr0 = call i64 @p.cr0()").unwrap();
    let mut text = text;
    text.replace_range(start..end, "configure:\n");
    let text = replace(
        text,
        "  %wp = or i64 %cr0,65536\n  %nx = or i64 %efer,2048\n  call void @p.wcr0(i64 %wp)\n  call void @p.wmsr(i32 -1073741696,i64 %nx)\n",
        "",
    );
    let text = replace(
        text,
        "  %wp_ok = icmp eq i64 %cr0,2147549201\n  %ef_ok = icmp eq i64 %efer,3328\n",
        "  %initial_cr0 = call i64 @p.boot(i64 1)\n  %initial_efer = call i64 @p.boot(i64 4)\n  %wanted_cr0 = select i1 %bsp,i64 %initial_cr0,i64 2147549201\n  %wanted_efer = select i1 %bsp,i64 %initial_efer,i64 3328\n  %wp_ok = icmp eq i64 %cr0,%wanted_cr0\n  %ef_ok = icmp eq i64 %efer,%wanted_efer\n",
    );
    let text = replace(
        text,
        "  %same_g = icmp eq i64 %gb,%ex\n  %same_d = icmp eq i64 %db,%idt\n  %limit_g = icmp eq i16 %gl,63\n  %limit_d = icmp eq i16 %dl,4095\n  %task = icmp eq i16 %tr,32\n",
        "  %initial = icmp eq i64 %slot,0\n  %initial_g = call i64 @p.boot(i64 9)\n  %initial_gl = call i64 @p.boot(i64 10)\n  %initial_d = call i64 @p.boot(i64 11)\n  %initial_dl = call i64 @p.boot(i64 12)\n  %wanted_g = select i1 %initial,i64 %initial_g,i64 %ex\n  %wanted_gl = select i1 %initial,i64 %initial_gl,i64 63\n  %wanted_d = select i1 %initial,i64 %initial_d,i64 %idt\n  %wanted_dl = select i1 %initial,i64 %initial_dl,i64 4095\n  %wanted_tr = select i1 %initial,i64 0,i64 32\n  %same_g = icmp eq i64 %gb,%wanted_g\n  %same_d = icmp eq i64 %db,%wanted_d\n  %limit_g = icmp eq i64 %gl64,%wanted_gl\n  %limit_d = icmp eq i64 %dl64,%wanted_dl\n  %task = icmp eq i64 %tr64,%wanted_tr\n",
    );
    let text = replace(
        text,
        "  call void @topal_x86_entry_experiment_observe_v1(i64 5,i64 0)\n  call void @p.park()\n  unreachable\n}",
        "  %prior_cfg = call i64 @p.j(i64 6)\n  call void @p.write(i64 4275044368,i64 %prior_cfg)\n  %restored_cfg = call i64 @p.read(i64 4275044368)\n  %clock_returned = icmp eq i64 %restored_cfg,%prior_cfg\n  call void @p.require(i1 %clock_returned,i64 120)\n  call void @p.c.snapshot(i1 true)\n  call void @topal_x86_entry_experiment_observe_v1(i64 5,i64 0)\n  ret i64 1\n}",
    );
    let text = replace(
        text,
        "  store volatile i64 %v,ptr %p,align 1\n  ret void\n}",
        "  store volatile i64 %v,ptr %p,align 1\n  %actual = load volatile i64,ptr %p,align 1\n  %same = icmp eq i64 %actual,%v\n  call void @p.require(i1 %same,i64 130)\n  ret void\n}",
    );
    let text = text
        .lines()
        .map(|line| {
            for width in [16, 32] {
                if let Some(rest) = line
                    .trim()
                    .strip_prefix(&format!("store volatile i{width} "))
                {
                    let (value, rest) = rest.split_once(",ptr ").expect("typed store pointer");
                    let (pointer, alignment) =
                        rest.split_once(",align ").expect("typed store alignment");
                    // Controller MMIO stores have their own completion protocol;
                    // they are not ordinary RAM value/readback pairs.
                    if alignment != "1" {
                        return format!("{line}\n");
                    }
                    return format!(
                        "  call void @p.c.store{width}(ptr {pointer},i{width} {value})\n"
                    );
                }
            }
            format!("{line}\n")
        })
        .collect::<String>();
    text + &state::llvm()
}

#[cfg(test)]
#[path = "systems_boot_participant_continuation_tests.rs"]
mod tests;
