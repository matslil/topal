//! TOPAL-COMPILER-AGGREGATE-ENVIRONMENT-001 and
//! TOPAL-COMPILER-RECORD-BOUNDARY-001.
use super::{check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/aggregate-environments.t");
    let expected = "((40, \"context\"), (amount is 2, enabled is true), (7, \"root\"), (amount is 9, enabled is false), Label \"context-sum\", Number 11)\n";
    check_closed(compiler, application, source, expected);
    let ir = translate(compiler, source);
    assert_eq!(
        ir.matches("tail call fastcc {ptr, ptr, i32, i32} @f.exact.")
            .count(),
        2
    );
    assert_eq!(
        ir.matches("tail call fastcc {ptr, ptr} @f.exact.").count(),
        2
    );
    assert!(ir.contains("call fastcc {i32, ptr, ptr} @f.exact."));
    check_closed(
        compiler,
        application,
        &source
            .replace("pair 2", "pair 0")
            .replace("record 2", "record 4"),
        expected,
    );
    let records = include_str!("../../../../examples/language/record-function-boundaries.t");
    let shown = "((name is \"Ada\", active is true), (active is false, name is \"Grace\"), (active is true, name is \"first\"), (name is \"second\", active is false), (score is 42, person is (name is \"Lin\", active is true)), \"Grace\", (value is -2, label is \"negative\"), (label is \"nonnegative\", value is 2), (label is \"less\", value is -1), (label is \"right\", value is 1), (value is 7, label is \"some\"), (label is \"none\", value is 0), (label is \"ok\", value is Rational ( 1, 2 )), (value is Rational ( 0, 1 ), label is \"error\"))\n";
    check_closed(compiler, application, records, shown);
    let ir = translate(compiler, records);
    assert!(ir.contains(" = phi i32 [ %incoming."));
    assert!(ir.contains(" = phi ptr [ %incoming."));
    // Six source decisions specialize into ten calls, each with
    // two field values and two positions. Exclude runtime helpers.
    let merges: Vec<_> = ir
        .lines()
        .filter(|l| l.trim_start().starts_with("%phi."))
        .collect();
    assert_eq!(merges.len(), 40);
    assert!(
        merges
            .iter()
            .all(|l| l.contains(" = phi ptr ") || l.contains(" = phi i32 "))
    );
    assert!(ir.contains(" = select i1 %position."));
    let reorder = records.replace(
        "active is true, name is \"first\"",
        "name is \"first\", active is true",
    );
    let result = shown.replace(
        "active is true, name is \"first\"",
        "name is \"first\", active is true",
    );
    check_closed(compiler, application, &reorder, &result);
    for bad in [
        source.replace("value - 1", "value + 1"),
        source.replace("value - 1", "value - 0"),
        source.replace("value\n    <= 0", "value\n    < 0"),
        source.replace("@ context-record", "@ live-record"),
        records.replace(
            "active is true, name is \"first\"",
            "active is 1, name is \"first\"",
        ),
        records.replace("name is \"Lin\"", "other is \"Lin\""),
        records.replace("false then (name", "true then (name"),
    ] {
        let out = run(compiler, bad.as_bytes());
        assert_eq!(out.status.code(), Some(65), "{bad}");
        assert!(out.stdout.is_empty());
    }
}

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}
