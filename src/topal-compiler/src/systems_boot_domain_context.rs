//! Local terminal admission. Capturing bytes alone grants no source authority.
use crate::{CompileError, systems_user_extent::Owners};

pub(crate) const WORDS: usize = 13;
pub(crate) const RECORD_FIELDS: [usize; WORDS] =
    [9, 10, 11, 12, 13, 14, 17, 18, 19, 20, 21, 22, 23];
// The inline PUSHFQ/POP pair temporarily uses one additional stack word.
pub(crate) const TEMPORARY_STACK_BYTES: u64 = 8;

pub(crate) fn llvm(owners: Option<&Owners>) -> Result<String, CompileError> {
    let mut capture = String::new();
    for (index, register) in [(0, "cr0"), (1, "cr3"), (2, "cr4")] {
        capture += &format!(
            "  %v{index} = call i64 asm sideeffect \"movq %{register},$0\",\"={{ax}},~{{dirflag}},~{{fpsr}},~{{flags}}\"()\n  call void @d.local_put(ptr %out,i64 {index},i64 %v{index})\n"
        );
    }
    let mut record = String::new();
    for (index, field) in RECORD_FIELDS.into_iter().enumerate() {
        record += &format!(
            "  %context{index} = call i64 @d.local(ptr %context,i64 {index})\n  %context_at{index} = add i64 %base,{field}\n  call void @d.store(i64 %context_at{index},i64 %context{index})\n"
        );
    }
    let text = include_str!("runtime/kernel_boot_domain_context.ll")
        .replace("{{CAPTURE_CONTROLS}}", &capture);
    let text = text
        + &format!(
            "\ndefine internal void @d.record_context(i64 %base,ptr %context) nounwind noinline noredzone noimplicitfloat {{\n{record}  ret void\n}}\n"
        );
    Ok(text + &user(owners)?)
}

fn user(owners: Option<&Owners>) -> Result<String, CompileError> {
    let Some(owners) = owners else {
        return Ok("\ndefine internal i1 @d.user_context(i64 %root,i64 %sp) nounwind noinline noredzone noimplicitfloat {\n  ret i1 false\n}\n".into());
    };
    owners.validate()?;
    let original = include_str!("runtime/kernel_user_extent_target.ll");
    let start = original.find("define internal i64 @u.owner(").unwrap();
    let end = start
        + original[start..]
            .find("define internal i64 @u.static_owner(")
            .unwrap();
    // Preserve every original whole-owner check and speculative barrier.
    // Failure parks directly; calling constructor failure here would recurse.
    let validator = original[start..end]
        .replace("@u.owner", "@d.owner")
        .replace("@u.require", "@d.owner_require")
        .replace("@t.word", "@d.local");
    let mut bindings = String::new();
    for (index, owner) in std::iter::once(&owners.bootstrap)
        .chain(owners.roles.iter())
        .enumerate()
    {
        bindings += &format!(
            "  %token{index} = getelementptr i8,ptr @topal_x86_frame_root_tokens_v1,i64 {}\n  %owner{index} = call i64 @d.owner(ptr %token{index},i64 {},i64 {})\n",
            owner.slot * 24,
            owner.count,
            owner.pins
        );
    }
    Ok(include_str!("runtime/kernel_boot_domain_context_user.ll")
        .replace("{{SOURCE_OWNERS}}", &bindings)
        + &validator)
}
