//! TOPAL-COMPILER-ANONYMOUS-DIRECT-001 and TOPAL-COMPILER-ANONYMOUS-CAPTURE-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/anonymous-function-application.t"),
        "(42, 42)\n",
    );
    let source = r#"use language (version is v0.1)
pair is fn (x : Int) -> (Int, Int)
  (x, 2)
apply is fn (delta : Int, n : Int) -> Int
  f : Function is { item } item + delta
  f n
z is 11
ab is 10
a is 9
delta is 1
f is { x } x + z + ab + a + delta + delta
alias is f
g is { x, y } x + y * 2
identity is { x } x
answer is {
  delta is 99
  alias 10
}
(answer, g (pair 19), apply (40, 2), identity true, identity "value", alias)"#;
    let ir = translate(compiler, source);
    let definitions: Vec<_> = ir
        .lines()
        .filter(|line| line.starts_with("define internal fastcc "))
        .collect();
    assert_eq!(definitions.len(), 5);
    assert!(definitions.iter().any(|line| line.ends_with("(ptr %x.x, ptr %x.a, ptr %x.ab, ptr %x.delta, ptr %x.z) {")));
    assert_eq!(ir.matches("call fastcc ptr @anon.").count(), 5);
    assert_eq!(ir.matches("call ptr @f.pair(").count(), 1);
    check_closed(
        compiler,
        application,
        source,
        "(42, 42, 42, true, \"value\", <anonymous fn/1>)\n",
    );
    check_closed(
        compiler,
        application,
        r#"use language (version is v0.1)
suffix is "!"
label is { x } x concat suffix
invert is { x } not x
(label "ok", invert true)"#,
        "(\"ok!\", false)\n",
    );
    check_closed(
        compiler,
        application,
        &format!("{HEADER}choose is {{ x, y }} x\nchoose (Completed, false)"),
        "Completed\n",
    );
    for bad in [
        "f is { a } a\ncopy is f\ng is { x } (copy, x)\ng 1",
        "f is { a, b } a + b\nf 42",
        "f is { a, b } a + b\nf (1, 2, 3)",
        "f is { a, b } a + b\nf (true, 2)",
        "f is { a } a + 1\nf false",
        "f is { a } a + 1\nf (1, 2)",
        "f is { a } a + 1\nf ()",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}
