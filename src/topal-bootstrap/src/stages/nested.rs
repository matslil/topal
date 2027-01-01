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

pub(super) fn check(compiler: &Path, application: &Path) {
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
