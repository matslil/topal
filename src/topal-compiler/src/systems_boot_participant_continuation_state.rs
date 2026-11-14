//! Immutable post-entry facts, with explicitly mutable owned stacks and root A/D.
use super::bridge;

pub(crate) const SNAPSHOT: &str = "topal_x86_participant_continuation_snapshot_v1";
pub(crate) const WORDS: u64 = 77_248;

pub(super) fn llvm() -> String {
    let regions = [
        (0, 512, "%low".to_string()),
        (512, 512, "%boot".into()),
        (
            1024,
            2048,
            "ptrtoint (ptr @topal_x86_participant_root_v1 to i64)".into(),
        ),
        (
            3072,
            73728,
            "ptrtoint (ptr @topal_x86_participant_slots_v1 to i64)".into(),
        ),
        (
            76800,
            32,
            "ptrtoint (ptr @topal_x86_participant_support_v1 to i64)".into(),
        ),
        (
            76832,
            32,
            "ptrtoint (ptr @topal_x86_boot_startup_storage_v1 to i64)".into(),
        ),
        (
            76864,
            128,
            "ptrtoint (ptr @topal_x86_entry_experiment_v1 to i64)".into(),
        ),
        (
            76992,
            128,
            "ptrtoint (ptr @topal_x86_image_boot_observation_v1 to i64)".into(),
        ),
        (
            77120,
            128,
            "ptrtoint (ptr @topal_x86_boot_processors_v1 to i64)".into(),
        ),
    ];
    let mut dispatch = String::new();
    for (i, (start, count, base)) in regions.iter().enumerate() {
        let previous = if i == 0 {
            "0".into()
        } else {
            format!("%chosen{}", i - 1)
        };
        dispatch += &format!(
            "  %lo{i} = icmp uge i64 %index,{start}\n  %hi{i} = icmp ult i64 %index,{}\n  %in{i} = and i1 %lo{i},%hi{i}\n  %offset{i} = sub i64 %index,{start}\n  %bytes{i} = shl i64 %offset{i},3\n  %address{i} = add i64 {base},%bytes{i}\n  %chosen{i} = select i1 %in{i},i64 %address{i},i64 {previous}\n",
            start + count
        );
    }
    let mut stores = String::new();
    for width in [16, 32] {
        stores += &format!(
            "define internal void @p.c.store{width}(ptr %p,i{width} %value) nounwind noinline noredzone noimplicitfloat {{\n  store volatile i{width} %value,ptr %p,align 1\n  %actual = load volatile i{width},ptr %p,align 1\n  %same = icmp eq i{width} %actual,%value\n  call void @p.require(i1 %same,i64 131)\n  ret void\n}}\n"
        );
    }
    include_str!("runtime/kernel_participant_continuation_state.ll")
        .replace("{{SNAPSHOT_WORDS}}", &WORDS.to_string())
        .replace("{{CONTINUATION_STATE}}", bridge::STATE)
        .replace("{{CONTINUATION_SNAPSHOT}}", SNAPSHOT)
        .replace("{{CONTINUATION_VERIFY}}", bridge::VERIFY)
        .replace("{{CONTINUATION_REGIONS}}", &dispatch)
        + &stores
}
