//! TOPAL-COMPILER-SUM-001, TOPAL-TYPE-UNION-001, TOPAL-DECISION-UNION-001.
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
    positions_and_equality(compiler, application);
    nested_alternatives(compiler, application);
    let amount = include_str!("../../../../examples/language/comment-layout.t");
    let ir = translate(compiler, amount);
    assert!(ir.contains("define internal fastcc ptr @f.total({i32,ptr} %arg)"));
    assert_eq!(ir.matches("call fastcc ptr @f.total(").count(), 2);
    assert!(ir.contains("insertvalue {i32,ptr} zeroinitializer, i32 1, 0"));
    assert!(ir.contains("insertvalue {i32,ptr} zeroinitializer, i32 0, 0"));
    let body = ir
        .split_once("@f.total(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    let matched = body.find("br i1 %t.").unwrap();
    assert!(body.find(" = extractvalue {i32,ptr} %x.item, 1").unwrap() > matched);
    assert_eq!(body.matches("icmp eq i32").count(), 2);
    assert!(body.contains("call void @corrupt()\nunreachable"));
    check_closed(compiler, application, amount, "(42, 1)\n");
    for (source, expected) in [
        (
            include_str!("../../../../examples/language/design-pattern-algebraic-state.t"),
            "(Authorizing 0, DoorOpen 0, Idle 0)\n",
        ),
        (
            include_str!("../../../../examples/language/design-pattern-typestate-protocol.t"),
            "Ready 0\n",
        ),
        (
            include_str!("../../../../examples/language/function-return-unary-constructor.t"),
            "(42, 43, 44, 45, 46)\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }

    let mixed = r#"use language (version is v0.1)
Message is Union
  Label : String
  Stop
  Flag : Boolean
  Number : Int
Other is Union
  End
  Count : Int
ignore is fn (_ : Other, _ : Message) -> Int
  7
mark is fn (item : Message) -> Message
  item
    Number x then Number x
    Label x then Label x
    Stop then Stop
    Flag x then Flag x
(mark Stop, mark (Number 42), mark (Label "a"), mark (Flag false), Count (ignore (End, Stop)), End)"#;
    check_closed(
        compiler,
        application,
        mixed,
        "(Stop, Number 42, Label \"a\", Flag false, Count 7, End)\n",
    );
    let declarations = "Amount is Union\n  Zero\n  Measured : Int\n";
    let function = "read is fn (item : Amount) -> Int\n  item\n";
    let other = "Other is Union\n  EmptyOther\n  Count : Int\n";
    for tail in [
        "    Measured x then x",
        "    Measured x then x\n    Measured y then y",
        "    Zero x then x\n    Measured y then y",
        "    Zero then 0\n    Measured then 1",
        "    Measured x then x\n    Zero then x",
        "    Count x then x\n    Zero then 0",
        "    Unknown then 0\n    Measured y then y",
    ] {
        reject(
            compiler,
            &format!("{declarations}{other}{function}{tail}\n42"),
        );
    }
    for tail in [
        "  Measured : String\n42",
        "  Amount\n42",
        "  Bad : Unknown\n42",
        "  Extra : Int Int\n42",
        "Measured",
        "Measured true",
        "Zero 2",
        "x : Amount is Count 1\nx",
        "Measured 1 = Count 1",
        "Wrong is Union\n42",
    ] {
        reject(compiler, &format!("{other}{declarations}{tail}"));
    }
}

// TOPAL-TYPE-VARIANT-001, TOPAL-COMPILER-LEXICAL-RETURN-VARIANT-001,
// TOPAL-TYPE-SUM-EQUALITY-001 and TOPAL-COMPILER-SUM-EQUALITY-001.
fn positions_and_equality(compiler: &Path, application: &Path) {
    let sums = include_str!("../../tests/fixtures/nominal-sums.t");
    let ir = translate(compiler, sums);
    let body = ir
        .split_once("@f.same(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    let (tags, arms) = body.split_once("switch i32").unwrap();
    assert_eq!(tags.matches("extractvalue").count(), 2);
    assert!(tags.contains("br i1 %tags."));
    assert_eq!(arms.matches("extractvalue").count(), 6);
    assert!(arms.contains("phi i1 [false, %different."));
    assert!(!body.contains("call ptr @cons("));
    assert!(!body.contains("call ptr @p("));
    check_closed(
        compiler,
        application,
        sums,
        "(at 0 42, at 1 \"answer\", at 2 42, \"first\", \"answer\", \"last\", false, true, true, true, true, true, true, true)\n",
    );
    let early = include_str!("../../../../examples/language/function-return-variant-constructor.t");
    let ir = translate(compiler, early);
    assert!(!ir.contains("insertvalue {i32,ptr,ptr}"));
    check_closed(compiler, application, early, "42\n");
    let declarations = "Choice is Variant (Int, Int)\nOther is Variant (Int, Int)\n";
    for tail in [
        "Choice",
        "Choice at",
        "Choice at 0",
        "Choice at 2 1",
        "Choice at -1 1",
        "Choice at 1 true",
        "Choice 0 1",
        "x is Choice at 0 1\ny is Other at 0 1\nx = y",
        "f is fn () -> Int\n  Choice at 2 { return 42 }\nf ()",
        "f is fn (x : Choice) -> Int\n  x\n    Choice at 0 a then a\n    Other at 1 a then a\n42",
        "f is fn (x : Choice) -> Int\n  x\n    Choice at 0 a then a\n    Choice at 0 a then a\n42",
        "Invalid is Variant ()\n42",
        "Invalid is Variant (Int,)\n42",
        "Invalid is Variant (Int, Unknown)\n42",
    ] {
        reject(compiler, &format!("{declarations}{tail}"));
    }
}

// TOPAL-COMPILER-ANONYMOUS-REPEATED-SUM-001,
// TOPAL-COMPILER-SUM-EQUALITY-001.
fn nested_alternatives(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/sum-equality.t"),
        "(true, false, true, false, true, true, true, false, true, false, true)\n",
    );
    let repeated = include_str!("../../../../examples/language/repeated-sum-patterns.t");
    check_closed(
        compiler,
        application,
        repeated,
        "(Stop, Number 7, Label \"seven\", Pair (7, \"seven\"), Wrapped Code 9)\n",
    );
    let ir = translate(compiler, repeated);
    assert!(ir.contains("call fastcc i1 @same."));
    assert!(ir.contains("call void @pattern_error("));
    for right in ["number", "Wrapped Mark", "Wrapped (Code 8)"] {
        let source = repeated.replace("wrapped, wrapped", &format!("wrapped, {right}"));
        let ir = translate(compiler, &source);
        super::publish(&ir, application, super::Entry::Closed).unwrap();
        let result = run(application, b"");
        assert_eq!(result.status.code(), Some(65), "{right}");
        assert!(result.stdout.is_empty());
        assert_eq!(
            result.stderr,
            b"error[E-ANONYMOUS-PATTERN-IDENTITY]: repeated pattern values differ\n"
        );
    }
    let nested = format!(
        "{HEADER}A is Union\n  Off\n  On : Int\nB is Variant (A, Boolean)\nC is Union\n  Wrap : B\n  Clear\n"
    );
    check_closed(
        compiler,
        application,
        &format!(
            "{nested}x is Wrap (B at 0 (On 7))\n(x, x = x, x = (Wrap (B at 0 (On 8))), x = Clear)\n"
        ),
        "(Wrap at 0 On 7, true, false, false)\n",
    );
    let record = "A is Union\n  Details : Record (code : Int, label : String)\n  End\n";
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}{record}x is Details (label is \"seven\", code is 7)\n(x, x = (Details (code is 7, label is \"other\")), End = x)\n"
        ),
        "(Details (label is \"seven\", code is 7), false, false)\n",
    );
    for bad in [
        "Details (code is 7)",
        "Details (code is 7, code is 7)",
        "Details (code is false, label is \"seven\")",
        "Details (7, \"seven\")",
    ] {
        reject(compiler, &format!("{record}{bad}"));
    }
    reject(compiler, "A is Union\n  Wrap : A\n  End\nEnd");
    reject(compiler, "A is Union\n  Wrap : B\nB is Union\n  End\nEnd");
    // TOPAL-COMPILER-SUM-FUNCTION-001. A nullary selection has no
    // active Function leaves. A selected Wrap still needs one.
    let functions = "A is Union\n  Wrap : Function\n  End\n";
    check_closed(
        compiler,
        application,
        &format!("{HEADER}{functions}End\n"),
        "End\n",
    );
    reject(compiler, &format!("{functions}Wrap 42"));
}

fn reject(compiler: &Path, source: &str) {
    let result = run(compiler, format!("{HEADER}{source}").as_bytes());
    assert_eq!(result.status.code(), Some(65), "{source}");
    assert!(result.stdout.is_empty(), "{source}");
}
