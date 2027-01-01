//! TOPAL-COMPILER-SUM-001, TOPAL-TYPE-UNION-001, TOPAL-DECISION-UNION-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    positions_and_equality(compiler, application);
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
    assert!(!body.contains("call ptr @pair("));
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

fn reject(compiler: &Path, source: &str) {
    let result = run(compiler, format!("{HEADER}{source}").as_bytes());
    assert_eq!(result.status.code(), Some(65), "{source}");
    assert!(result.stdout.is_empty(), "{source}");
}
