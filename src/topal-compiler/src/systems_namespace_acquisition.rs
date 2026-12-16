//! TK-X64-NAME-ACQUISITION-001. The copy loop returns a length or a saved
//! failure in R13. Only newfstatat may defer that failure until flag admission.
use super::{A, B, Bp, CompileError, E, R8, R13};

#[cfg(test)]
#[path = "systems_namespace_acquisition_tests.rs"]
mod tests;

pub(super) const NAME_LIMIT: i32 = 4096;
pub(super) const NAME_FAULT: i32 = -14;
pub(super) const NAME_TOO_LONG: i32 = -36;
const AT_EMPTY_PATH: i32 = 0x1000;
const AT_FDCWD: i32 = -100;
const STAT_FLAGS: i32 = 0x7900;

#[derive(Clone, Copy)]
enum Input {
    Flags(i32),
    Name,
    Copied,
    Base,
    BaseWord,
}

#[derive(Clone, Copy)]
enum Relation {
    Equal,
    Different,
    Above,
    AtLeast,
}

use Input::{Base, BaseWord, Copied, Flags, Name};
use Relation::{Above, AtLeast, Different, Equal};

struct Branch(Input, Relation, i32, &'static str);

const CHECK_COPY: Branch = Branch(Copied, AtLeast, NAME_LIMIT, "namespace-copy-failed");
const CHECK_FLAGS: Branch = Branch(Flags(!STAT_FLAGS), Different, 0, "namespace-einval");
const BEFORE_COPY: &[Branch] = &[
    Branch(Flags(AT_EMPTY_PATH), Equal, 0, "namespace-stat-copy"),
    Branch(Name, Equal, 0, "namespace-stat-empty"),
];
// A fault on the first byte must never look like the empty string.
const AFTER_COPY: &[Branch] = &[
    Branch(Copied, Different, 0, "namespace-stat-flags"),
    Branch(Flags(AT_EMPTY_PATH), Equal, 0, "namespace-stat-flags"),
];
const EMPTY: &[Branch] = &[Branch(Base, Above, i32::MAX, "namespace-stat-empty-cwd")];
const NEGATIVE: &[Branch] = &[
    CHECK_FLAGS,
    Branch(BaseWord, Different, AT_FDCWD, "namespace-ebadf"),
];
const PATH: &[Branch] = &[
    CHECK_FLAGS,
    CHECK_COPY,
    Branch(Copied, Equal, 0, "namespace-enoent"),
];
const FAILURES: &[Branch] = &[
    Branch(Copied, Equal, NAME_FAULT, "namespace-efault"),
    Branch(Copied, Equal, NAME_TOO_LONG, "namespace-enametoolong"),
];

fn emit(e: &mut E<'_>, decisions: &[Branch]) {
    for &Branch(input, relation, value, target) in decisions {
        match input {
            Flags(mask) => {
                e.mov(A, Bp);
                e.arith(4, A, mask);
                e.cmp(A, value);
            }
            Name => e.cmp(R8, value),
            Copied => e.cmp(R13, value),
            Base => e.cmp(B, value),
            BaseWord => {
                // Compare the low int, including zero-extended negative words.
                e.0.bytes(&[0x81, 0xfb]);
                e.0.bytes(&value.to_le_bytes());
            }
        }
        let condition = match relation {
            Equal => 0x84,
            Different => 0x85,
            Above => 0x87,
            AtLeast => 0x83, // unsigned, including both saved negative failures
        };
        e.0.jump_if(condition, target);
    }
}

pub(in super::super) fn copy_name(e: &mut E<'_>) {
    e.0.call("namespace-acquire-name");
    emit(e, &[CHECK_COPY]);
}

pub(super) fn select_stat(e: &mut E<'_>) -> Result<(), CompileError> {
    emit(e, BEFORE_COPY);
    e.0.bind("namespace-stat-copy")?;
    e.0.call("namespace-acquire-name");
    emit(e, AFTER_COPY);
    e.0.bind("namespace-stat-empty")?;
    e.0.bytes(&[0x89, 0xdb]); // int dirfd
    emit(e, EMPTY);
    Ok(())
}

pub(super) fn check_negative_base(e: &mut E<'_>) {
    emit(e, NEGATIVE);
}

pub(super) fn check_stat_path(e: &mut E<'_>) {
    emit(e, PATH);
}

pub(super) fn emit_failures(e: &mut E<'_>) -> Result<(), CompileError> {
    e.0.bind("namespace-copy-failed")?;
    emit(e, FAILURES);
    // A non-length outside the two declared results is an internal error.
    e.0.jump("fatal");
    Ok(())
}
