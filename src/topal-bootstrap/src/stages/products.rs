//! TOPAL-COMPILER-TUPLE-PARAMETER-001, TOPAL-COMPILER-TUPLE-RESULT-001,
//! TOPAL-COMPILER-TUPLE-EQUALITY-001 and TOPAL-COMPILER-SUM-EQUALITY-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    let arguments = include_str!("../../../../examples/language/tuple-function-parameters.t");
    check_closed(
        compiler,
        application,
        arguments,
        "(((42, true), \"nested\"), (7, \"kept\"), (0, \"fallback\"), \"tuple\", \"fields\", \"discarded\")\n",
    );
    let ir = translate(compiler, arguments);
    assert!(ir.contains("define internal fastcc {{ptr,ptr},ptr} @f.retain({{ptr,ptr},ptr} %arg)"));
    assert!(
        ir.contains("define internal fastcc {ptr,ptr} @f.choose({ptr,ptr} %arg, ptr %x.condition)")
    );
    assert_eq!(ir.matches("call fastcc {ptr,ptr} @f.choose(").count(), 2);
    assert!(ir.contains("call fastcc ptr @f.discard-pair.static({i8,i8}"));
    assert!(!ir.contains("%x._ ="));

    let payload = include_str!("../../../../examples/language/unions-and-recursive-products.t");
    check_closed(
        compiler,
        application,
        payload,
        "((10, (20, 30)), (0, (0, 0)), \"text\", \"number\")\n",
    );
    let ir = translate(compiler, payload);
    assert!(ir.contains(
        "define internal fastcc {ptr,{ptr,ptr}} @f.describe({i32,{ptr,{ptr,ptr}}} %arg)"
    ));
    assert!(ir.contains("extractvalue {i32,{ptr,{ptr,ptr}}} %x.message, 1"));

    let deep = include_str!("../../tests/fixtures/nested-products.t");
    check_closed(
        compiler,
        application,
        deep,
        concat!(
            "((((1, true), (\"two\", 3)), 5), Coordinates ((1, true), (\"two\", 3)), ",
            "true, true, false, true, false, true, true, false, Amount 42, ",
            "at 2 (7, (\"pair\", 8)), (7, (\"pair\", 8)), false, true)\n"
        ),
    );
    let ir = translate(compiler, deep);
    let combine = ir
        .split_once("@f.combine(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    assert_eq!(
        combine.matches("insertvalue {{ptr,ptr},{ptr,ptr}}").count(),
        2
    );
    assert!(!combine.contains("@cons("));
    assert!(ir.contains("extractvalue {i32,ptr,{{ptr,ptr},{ptr,ptr}},ptr}"));
    assert!(ir.contains("extractvalue {i32,{ptr,{ptr,ptr}},ptr,{ptr,{ptr,ptr}}}"));
    assert!(ir.lines().any(
        |line| line.contains("extractvalue {{{ptr,ptr},{ptr,ptr}},ptr}")
            && line.ends_with(", 0, 1, 1")
    ));

    for bad in [
        "((1, 2), 3) = (1, (2, 3))",
        "((1, true), 3) = ((1, 2), 3)",
        "f is fn (x : ((Int, Boolean), Int)) -> Int\n  0\nf ((1, 2), 3)",
        "f is fn (x : (Int, Boolean)) -> Int\n  0\nf (1, true, 3)",
        "f is fn (x : (Int, Boolean)) -> (Boolean, Int)\n  x\n42",
        "f is fn (x : (Int, Boolean) -> Int\n  1\n42",
        "f is fn (x : (Int, Unknown)) -> Int\n  1\n42",
        "A is Union\n  B : (Int, (Int, String))\n  C\nB ((1, 2), \"three\")",
        "A is Union\n  B : (Int, Boolean) Int\n  C\nC",
        "A is Union\n  B : (Int, (Int, ))\n  C\nC",
        "A is Variant ((Int, Boolean), Int)\nA at 0 (1, 2)",
        "A is Variant ((Int, Boolean) Int)\n42",
        "A is Variant (Int, (Int, (String, Int))\n42",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}
