//! TOPAL-COMPILER-FUNCTION-INTERFACE-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}

// TOPAL-COMPILER-CAPABILITY-COMPOSE-001. Erase the entire proof.
fn promises(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/capability-composition.t");
    check_closed(
        compiler,
        application,
        source,
        "Equality and Ordering or Foldable and Membership\n",
    );
    let ir = translate(compiler, source);
    for erased in ["Comparable", "Searchable", "Capability"] {
        assert!(!ir.contains(erased));
    }
    for (input, expected) in [
        (
            "Ordering and Equality and Ordering",
            "Equality and Ordering\n",
        ),
        (
            "Left is Keyed or Indexed\nRight is Ordering or Equality\nLeft and Right",
            "Equality and Indexed or Equality and Keyed or Indexed and Ordering or Keyed and Ordering\n",
        ),
        (
            "Same is Equality and Equality\nRepeated : Capability is Same or Equality\nMembership or Repeated",
            "Equality or Membership\n",
        ),
        (
            "Equality or Ordering and Foldable",
            "Equality and Foldable or Foldable and Ordering\n",
        ),
        (
            "Ordering or (Membership and Indexed)",
            "Indexed and Membership or Ordering\n",
        ),
        ("_ is Foldable\n42", "42\n"),
    ] {
        check_closed(compiler, application, &format!("{HEADER}{input}"), expected);
    }
    for input in [
        "(Equality, true)",
        "Equality xor Ordering",
        "value : Boolean is Equality\n42",
        "Ordering and",
        "Ordering or false",
        "Ordering ()",
        "Equality or ()",
        "Choice is Equality\nChoice is Indexed\nChoice",
        "Ordering and (Keyed or)",
        "value is Equality\n(value, true)",
    ] {
        let output = run(compiler, format!("{HEADER}{input}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{input}");
        assert!(output.stdout.is_empty());
    }
}

pub(super) fn check(compiler: &Path, application: &Path) {
    promises(compiler, application);
    let source = include_str!("../../../../examples/language/function-interface.t");
    check_closed(compiler, application, source, "true\n");
    let ir = translate(compiler, source);
    assert!(ir.contains("define internal fastcc ptr @f.parse("));
    assert!(ir.contains("call fastcc ptr @f.parse("));
    assert!(!ir.contains("Parser"));
    assert!(!ir.contains("Interface"));

    let declaration = "View is Interface\n  pass is fn (input : Boolean) -> Boolean\n  count is fn (i : Int) -> Int\n";
    let count = "  count is fn (n : Int) -> Int\n    n + 1\n";
    let pass = "  pass is fn (value : Boolean) -> Boolean\n    value\n";
    let good = format!("{HEADER}{declaration}View\n{count}{pass}(count 6, pass false)");
    check_closed(compiler, application, &good, "(7, false)\n");
    let bounded = good.replace("    value\n", "    : Effects ()\n    value\n");
    check_closed(compiler, application, &bounded, "(7, false)\n");
    for invalid in [
        good.replace("View\n", "Other\n"),
        good.replace(pass, ""),
        good.replace(count, &format!("{count}{count}")),
        good.replace(
            count,
            &format!("{count}  extra is fn (i : Int) -> Int\n    i\n"),
        ),
        good.replace("i : Int", "i : String"),
        good.replace("n : Int) -> Int", "n : Int) -> String"),
        good.replace("n + 1", "false"),
        good.replace("input : Boolean", "input : String"),
        good.replace("  count is fn (i", "  pass is fn (i"),
        good.replace("v0.1", "v0.2"),
    ] {
        let output = run(compiler, invalid.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{invalid}");
        assert!(output.stdout.is_empty());
    }
}
