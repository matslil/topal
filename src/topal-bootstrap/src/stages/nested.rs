//! TOPAL-COMPILER-NESTED-FUNCTION-001, TOPAL-FUNCTION-NESTED-001.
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

// TOPAL-COMPILER-FUNCTION-CAPTURE-PARAMETER-001.
fn captured_parameters(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/capturing-function-parameters.t");
    check_closed(
        compiler,
        application,
        source,
        "(42, 42, (7, \"seven\"), 42)\n",
    );
    let module = translate(compiler, source);
    let scalar_args = "(i32 %operation, ptr %arg, ptr %x.left, ptr %x.right)";
    for callee in ["apply-int", "forward-int"] {
        let header = format!(".{callee}{scalar_args} {{");
        assert_eq!(module.matches(&header).count(), 1, "{header}");
    }
    assert!(module.contains(".apply-pair(i32 %operation, ptr %arg, {ptr,ptr} %x.pair)"));
    assert!(module.contains("call fastcc ptr @nested.capture-nested.add(ptr %arg,"));
    assert!(!module.contains("call fastcc ptr %"));
    let more = source.replace(
        "capture-scalars is fn",
        "again is fn (op : Function, n : Int) -> Int\n  forward-int (op, n)\n\ncapture-scalars is fn",
    ).replace("forward-int (operation, 39)", "again (operation, 39)");
    check_closed(
        compiler,
        application,
        &more,
        "(42, 42, (7, \"seven\"), 42)\n",
    );
    // The full specialization path may change the explicit operand while
    // preserving the original captures.
    check_closed(
        compiler,
        application,
        &source.replace("apply-int (operation, value)", "apply-int (operation, 1)"),
        "(4, 41, (7, \"seven\"), 3)\n",
    );
    for bad in [
        source
            .replace("operation", "bad")
            .replace("bad value", "bad true"),
        source.replace(
            "apply-int (operation, value)",
            "forward-int (operation, value)",
        ),
        source.replace(
            "apply-int (operation, value)",
            "apply-int (value, operation)",
        ),
        source.replace("forward-int (operation, 39)", "forward-int (39, operation)"),
        source.replace(
            "forward-int (operation, 39)",
            "forward-int (operation, true)",
        ),
        source.replace(
            "forward-int (add, value)",
            "forward-int (add, value, value)",
        ),
        source.replace(
            "apply-pair (operation, value)",
            "apply-int (operation, value)",
        ),
        source.replace("add is fn (input : Int)", "add is fn (input : String)"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

pub(super) fn check(compiler: &Path, application: &Path) {
    captured_parameters(compiler, application);
    let source = include_str!("../../../../examples/language/nested-functions.t");
    check_closed(compiler, application, source, "42\n");
    let ir = translate(compiler, source);
    assert!(ir.contains(
        "define internal fastcc ptr @nested.answer.add-input(ptr %x.value, ptr %x.input)"
    ));
    assert!(ir.contains("call fastcc ptr @nested.answer.add-input("));

    let lexical = format!(
        "{HEADER}{}",
        r#"bump is fn (value : Int) -> Int
  value + 1
combine is fn (input : Int, tag : String) -> Int
  prior is bump input
  nested is fn (input : Int) -> Int
    input + prior
  left is nested 1
  left + (nested 2)
(combine (4, "a"), combine (8, "b"))"#
    );
    let ir = translate(compiler, &lexical);
    assert_eq!(ir.matches("call ptr @f.bump(").count(), 1);
    assert!(ir.contains("@nested.combine.nested(ptr %x.input, ptr %x.tag, ptr %x.prior)"));
    assert_eq!(
        ir.matches("call fastcc ptr @nested.combine.nested(")
            .count(),
        2
    );
    check_closed(compiler, application, &lexical, "(13, 21)\n");

    let reused = format!(
        "{HEADER}{}",
        r#"greet is fn (who : String) -> String
  intro is "Hello " concat who
  finish is fn (who : String) -> String
    intro concat who
  finish "!"
(greet "Ada", greet "Bo")"#
    );
    check_closed(
        compiler,
        application,
        &reused,
        "(\"Hello Ada!\", \"Hello Bo!\")\n",
    );

    for invalid in [
        "  helper 1",
        "  helper is fn (x : Int) -> String\n    x\n  input",
        "  helper is fn (x : Int) -> Int\n    helper x\n  input",
        "  helper is fn (x : Int) -> Int\n    later\n  later is 3\n  input",
        "  helper is fn (x : Int) -> Int\n    input\n  helper false",
        "  helper is fn (x : Int) -> Int\n    input\n  helper",
        "  helper is fn (x : Int) -> Int\n    input\n  input\nhelper 1",
        "  outer is fn (x : Int) -> Int\n    input\n  outer 1",
    ] {
        let source = format!("{HEADER}outer is fn (input : Int) -> Int\n{invalid}\nouter 3");
        let output = run(compiler, source.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{source}");
        assert!(output.stdout.is_empty());
    }
}
