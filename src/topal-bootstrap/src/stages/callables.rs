//! TOPAL-COMPILER-ANONYMOUS-DIRECT-001 and TOPAL-COMPILER-ANONYMOUS-CAPTURE-001.
//! TOPAL-COMPILER-NAMED-FUNCTION-VALUE-001, TOPAL-COMPILER-SYMBOLIC-CALLABLE-VALUE-001
//! and TOPAL-COMPILER-SYMBOLIC-CALLABLE-EXPANDED-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    captured_results(compiler, application);
    ordered_captures(compiler, application);
    capture_parameters(compiler, application);
    parameters(compiler, application);
    results(compiler, application);
    retained(compiler, application);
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
        .filter(|line| line.starts_with("define internal fastcc ptr @anon."))
        .collect();
    assert_eq!(definitions.len(), 5);
    assert!(definitions.iter().any(|line| line.ends_with("(ptr %x.x, ptr %x.a, ptr %x.ab, ptr %x.delta, ptr %x.z) {")));
    assert_eq!(ir.matches("call fastcc ptr @anon.").count(), 5);
    assert_eq!(ir.matches("call fastcc {ptr,ptr} @f.pair(").count(), 1);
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

// TOPAL-COMPILER-FUNCTION-CAPTURE-PARAMETER-001. Hidden inputs must
// retain their types and order through the two direct private calls.
fn capture_parameters(compiler: &Path, application: &Path) {
    let source = "use language (version is v0.1)
use-one is fn (operation : Function) -> Int
  operation 1
pass is fn (operation : Function) -> Function
  operation
calculate is fn (z : Int, a : Int) -> Int
  callback is { n } n + z + a
  use-one callback
offset is 41
f is { input } input + offset
alias is f
closed is { x } x + 1
copy is pass closed
answer is {
  offset is 99
  use-one alias
}
(calculate (20, 21), answer, copy 41, use-one copy)";
    let ir = translate(compiler, source);
    assert!(ir.contains("(i32 %operation, ptr %x.a, ptr %x.z) {"));
    assert!(ir.contains("(ptr %x.n, ptr %x.a, ptr %x.z) {"));
    assert_eq!(
        ir.matches("call fastcc ptr @specialized.use-one.").count(),
        3
    );
    assert_eq!(ir.matches("call fastcc ptr @anon.").count(), 4);
    check_closed(compiler, application, source, "(42, 42, 42, 2)\n");
    // TOPAL-COMPILER-FUNCTION-CAPTURE-RESULT-001 includes an exact
    // captured Function parameter returned to its original caller.
    let header = "use-one is fn (op : Function) -> Int\n  op 1\npass is fn (op : Function) -> Function\n  op\n";
    let forwarded = "y is 1\noperation is { x } y + x\ncopy is pass operation\ncopy 5";
    check_closed(
        compiler,
        application,
        &format!("{HEADER}{header}{forwarded}"),
        "6\n",
    );
    for bad in [
        "operation is { a, b } a + b\nuse-one operation",
        "operation is { a } true\nuse-one operation",
        "op is { x } x\noperation is { x } (op, x)\nuse-one operation",
    ] {
        let output = run(compiler, format!("{HEADER}{header}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-FUNCTION-PARAMETER-001. Applying and forwarding an
// input must retain the declaration or operator supplied at this call.
fn parameters(compiler: &Path, application: &Path) {
    for (source, expected) in [
        (
            include_str!("../../../../examples/language/function-value-boundary.t"),
            "42\n",
        ),
        (
            include_str!("../../../../examples/language/function-results.t"),
            "(42, 42)\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }
    let source = "use language (version is v0.1)
plus is fn (x : Int, y : Int) -> Int
  x + y
apply is fn (operation : Function) -> Int
  operation (21, 2)
forward is fn (operation : Function) -> Function
  operation
alias is plus
addition is forward alias
multiply : Function is *
times is forward multiply
(apply +, apply -, apply alias, apply times, addition (20, 22), times (2, 21), times, addition)";
    let ir = translate(compiler, source);
    assert_eq!(
        ir.matches("call fastcc i32 @specialized.forward.").count(),
        2
    );
    assert_eq!(ir.matches("call fastcc ptr @specialized.apply.").count(), 4);
    assert!(!ir.contains("switch i32 %operation"));
    assert!(ir.contains("ret i32 %operation"));
    assert!(ir.contains("call ptr @f.plus("));
    check_closed(
        compiler,
        application,
        source,
        "(23, 19, 23, 42, 42, 42, *, <fn plus>)\n",
    );
    for bad in [
        "apply is fn (op : Function) -> Int\n  op 1\napply +",
        "apply is fn (op : Function) -> Boolean\n  op (1, 2)\napply +",
        "apply is fn (op : Function) -> Int\n  op (1, 2)\napply 42",
        "apply is fn (op : Function) -> Int\n  op (1, 2)\napply missing",
        "apply is fn (op : Function) -> Int\n  op (1, 2)\napply",
        "pass is fn (op : Function) -> Function\n  other\npass +",
        "pass is fn (op : Function) -> Function\n  op\nf is pass 1\nf 2",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-FUNCTION-RESULT-001. A call produces an observation
// tag, while applications retain the known identity independently.
fn results(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/anonymous-function-captures.t"),
        "(42, 42)\n",
    );
    let source = "use language (version is v0.1)
choose is fn (x : Int) -> Int
  x
choose is fn static (x : Int) -> Int
  42
make-op is fn () -> Function
  +
make-name is fn () -> Function
  choose
make-body is fn static () -> Function
  { y } choose y
f is make-op ()
g is make-name ()
h : Function is make-body ()
alias is h
xs is one 1
(f (21, 21), g 7, alias 0, xs map h, f, g, h)";
    let ir = translate(compiler, source);
    for symbol in ["make-op", "make-name", "make-body.static"] {
        assert_eq!(
            ir.matches(&format!("call fastcc i32 @f.{symbol}()"))
                .count(),
            1
        );
        assert!(ir.contains(&format!("define internal fastcc i32 @f.{symbol}()")));
    }
    assert!(!ir.contains("switch i32 %tag."));
    check_closed(
        compiler,
        application,
        source,
        "(42, 7, 42, Entry ( 42, Empty ), +, <fn choose>, <anonymous fn/1>)\n",
    );
    for bad in [
        "build is fn () -> Function\n  42\nf is build ()\nf",
        "build is fn () -> Function\n  { x } x + later\nlater is 42\nf is build ()\nf 0",
        "build is fn () -> Function\n  { x } x\n  42\nf is build ()\nf 0",
        "build is fn () -> Function\n  +\nf is build 0\nf",
        "build is fn (y : Int) -> Function\n  { x } x + y\nf is build 1\nf true",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-FUNCTION-CAPTURE-RESULT-001 and
// TOPAL-COMPILER-FUNCTION-RESULT-CHAIN-001.
fn captured_results(compiler: &Path, application: &Path) {
    let source = include_str!("../../tests/fixtures/captured-results.t");
    check_closed(
        compiler,
        application,
        source,
        "(42, 46, 2, (7, \"seven\"), 42, <anonymous fn/1>, <anonymous fn/1>)\n",
    );
    let ir = translate(compiler, source);
    assert_eq!(ir.matches("call ptr @f.increment(").count(), 3);
    assert_eq!(
        ir.matches("call fastcc {i32,ptr} @f.make-offset(").count(),
        3
    );
    assert_eq!(
        ir.matches("call fastcc {i32,{ptr,ptr}} @f.keep.static(")
            .count(),
        1
    );
    assert!(ir.contains("extractvalue {i32,{ptr,ptr}} %factory."));
    let mut calls = 0;
    for function in ir.split("\ndefine ").skip(1) {
        let header = function.lines().next().unwrap();
        if header.contains("@f.") || header.contains("@anon.") || header.contains("@solve(") {
            let body = function.split_once("\n}").unwrap().0;
            for line in body.lines().filter(|line| line.contains(" = call ")) {
                let callee = line.split_once('(').unwrap().0;
                assert!(callee.contains('@'), "{line}");
                calls += usize::from(callee.contains("@anon."));
            }
            assert!(!body.contains("switch i32 %tag."));
        }
    }
    assert_eq!(calls, 5);
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/nested-anonymous-patterns.t"),
        "(42, 42, 42, 42, 42)\n",
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/function-result-chains.t"),
        "(42, 42, (7, \"seven\"), 42, 42, 42)\n",
    );
    let factory = "build is fn (y : Int) -> Function\n  { x } x + y\n";
    check_closed(
        compiler,
        application,
        &format!("{HEADER}{factory}f is build 1\nf 2"),
        "3\n",
    );
    for bad in [
        "f is build true\nf 2",
        "build 1 false",
        "build 1 2 3",
        "f is build 1\ny",
        "f is build 1\n(f, 2) = (f, 2)",
    ] {
        let output = run(compiler, format!("{HEADER}{factory}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-FUNCTION-CAPTURE-RESULT-001
fn ordered_captures(compiler: &Path, application: &Path) {
    let shared = include_str!("../../../../examples/language/capturing-function-results.t");
    check_closed(
        compiler,
        application,
        shared,
        "(42, (7, \"seven\"), 42, 42)\n",
    );
    let ir = translate(compiler, shared);
    assert_eq!(
        ir.matches("call fastcc {i32,ptr,ptr} @f.make-scalars(")
            .count(),
        2
    );
    assert_eq!(
        ir.matches("call fastcc {i32,ptr,ptr} @forward.make-forwarded.return-operation(")
            .count(),
        1
    );
    assert_eq!(ir.matches(".next = extractvalue {i32,ptr,ptr}").count(), 3);
    assert!(!ir.contains("switch i32 %tag."));

    let source = include_str!("../../tests/fixtures/capture-order.t");
    check_closed(
        compiler,
        application,
        source,
        "(\"-abcdef\", \"012\", \"+abcdef\", (42, Completed))\n",
    );
    let ir = translate(compiler, source);
    assert!(ir.contains("@f.make-text(ptr %x.z, ptr %x.a)"));
    assert!(ir.contains("@forward.make-text.retain(i32 %operation, ptr %x.a, ptr %x.z)"));
    assert!(ir.contains("insertvalue {i32,ptr,ptr} poison, i32 %operation, 0"));
    assert!(ir.contains("{i32,i8,ptr} @f.make-pair(ptr %x.z, i8 %x.a)"));
    assert!(ir.contains("insertvalue {i32,i8,ptr} %tagged, i8 %x.a, 1"));
    assert!(ir.contains("insertvalue {i32,i8,ptr} %first, ptr %x.z, 2"));

    let prefix = format!(
        "{HEADER}retain is fn (op : Function) -> Function\n  op\napply is fn (op : Function) -> Int\n  op 1\nbuild is fn (a : Int, b : Int) -> Function\n  "
    );
    check_closed(
        compiler,
        application,
        &format!(
            "{prefix}operation : Function is {{ x }} x + a + b\n  retain operation\nbuild (1, 2) 39"
        ),
        "42\n",
    );
    for bad in [
        "operation : Function is { x } x + a + b",
        "operation : Function is { x } x + a + b\n  retain unknown",
        "operation : Function is { x } x + a + b\n  retain operation 0",
        "operation : Function is { x } x + a + b\n  apply operation",
        "operation : Function is { x } x + a + b\n  missing operation",
        "operation : Function is { x } x + a + b\n  retain operation\noperation",
        "a : Function is { x } x + a + b\n  retain a",
        "{ x } x + a + b\nbuild (1, true)",
    ] {
        let output = run(compiler, format!("{prefix}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

fn retained(compiler: &Path, application: &Path) {
    for (source, expected) in [
        (
            include_str!("../../../../examples/language/callable-values.t"),
            "(42, -5, Less)\n",
        ),
        (
            include_str!("../../../../examples/language/named-function-values.t"),
            "42\n",
        ),
        (
            include_str!("../../../../examples/language/function-classifier.t"),
            "42\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }
    let source = r#"use language (version is v0.1)
next is fn (x : Int) -> Int
  x + 1
next is fn (x : String) -> String
  x concat "!"
start is fn () -> Int
  41
begin : Function is start
operation : Function is next
again is operation
retained : Function is again
subtract is -
minus : Function is subtract
different is !=
multiply is *
less is <=
increment is { x } x + 1
inc : Function is increment
answer is {
  next is 0
  retained (begin ())
}
(answer, again "yes", retained, minus (45, 3), minus 5, minus,
 different ("a", "b"), different, multiply (6, 7), less (3, 3), inc 41)"#;
    let ir = translate(compiler, source);
    assert_eq!(ir.matches("call ptr @f.next(").count(), 1);
    assert_eq!(ir.matches("call ptr @f.next.over.").count(), 1);
    assert!(!ir.contains("call ptr @f.again("));
    check_closed(
        compiler,
        application,
        source,
        "(42, \"yes!\", <fn next>, 42, -5, -, true, /=, 42, true, 42)\n",
    );
    for bad in [
        "f is +\nf 1",
        "f is -\nf false",
        "f is +\nf (1, 2, 3)",
        "f is +\nf (1, true)",
        "f is *\nf (true, false)",
        "f is =\nf (1, \"a\")",
        "f : Int is +\nf (1, 2)",
        "f : Function is 0\nf",
        "f is fn (x : String) -> String\n  x\ng is f\ng 1",
        "f is +\nxs is one 1\nxs fold 0 f",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}
