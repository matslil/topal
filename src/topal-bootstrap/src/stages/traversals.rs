//! TOPAL-COLLECTION-MAP-001, TOPAL-COLLECTION-SELECT-001,
//! TOPAL-COLLECTION-FOLD-001, TOPAL-COMPILER-LIST-INT-FUNCTIONS-001
//! and TOPAL-COMPILER-LIST-INT-BOUND-FUNCTIONS-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    pairs(compiler, application);
    computed_folds(compiler, application);
    bound(compiler, application);
    let direct = include_str!("../../../../examples/language/anonymous-list-functions.t");
    check_closed(
        compiler,
        application,
        direct,
        "(Entry ( 2, Entry ( 4, Entry ( 6, Empty ) ) ), Entry ( 2, Entry ( 3, Empty ) ), 6)\n",
    );
    let captures = "use language (version is v0.1)
input is fn (x : Int) -> List Int
  one x
seed is fn () -> Int
  20
add is fn (x : Int, y : Int) -> Int
  x + y
shift is fn (xs : List Int, n : Int) -> List Int
  xs map { x } add (x, n)
xs : List Int is Entry (1, Entry (2, Entry (3, Empty)))
nil : List Int is Empty
ys is shift (xs, 18446744073709551616)
z is ((input 22) fold (seed ()) { prior, x } prior + x)
(xs select { x } x != 2, ys, z, nil map { x } x, nil select { x } true,
 nil fold 9 { prior, x } prior - x, xs fold 0 { prior, x } prior * 10 + x, first xs)";
    let ir = translate(compiler, captures);
    let input = "call ptr @f.input(";
    let seed = "call ptr @f.seed(";
    assert_eq!(ir.matches(input).count(), 1);
    assert_eq!(ir.matches(seed).count(), 1);
    assert!(ir.find(input).unwrap() < ir.find(seed).unwrap());
    let shift = ir.split_once("define internal ptr @f.shift(").unwrap().1;
    let body = shift.split_once("\n}").unwrap().0;
    assert!(body.contains("phi ptr"));
    assert_eq!(body.matches("call ptr @f.add(").count(), 1);
    assert!(!body.contains("call ptr %"));
    check_closed(
        compiler,
        application,
        captures,
        concat!(
            "(Entry ( 1, Entry ( 3, Empty ) ), Entry ( 18446744073709551617, ",
            "Entry ( 18446744073709551618, Entry ( 18446744073709551619, Empty ) ) ), ",
            "42, Empty, Empty, 9, 123, Some 1)\n"
        ),
    );
    for bad in [
        "xs map { x } false",
        "xs select { x } x + 1",
        "xs map { x, y } x",
        "xs select { (x, y) } true",
        "xs map { x } missing",
        "xs map { x }",
        "xs map { x } x\nx",
        "(xs fold 1 { a, b } true, 0)",
        "(xs fold 1 { a, a } a, 0)",
        "(one false) map { x } 0",
    ] {
        let output = run(compiler, format!("{HEADER}xs is one 1\n{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-LIST-INT-PAIR-MAP-001. A pair is stored inline,
// so the link to the next pair follows both data pointers.
fn pairs(compiler: &Path, application: &Path) {
    let direct = include_str!("../../../../examples/language/anonymous-product-pattern.t");
    check_closed(
        compiler,
        application,
        direct,
        "Entry ( 5, Entry ( 12, Empty ) )\n",
    );
    let source = format!(
        "{HEADER}input is fn () -> List (Int, Int)
  source : List (Int, Int) is Entry ((4, 9), Entry ((100000000000000000000, 1), Empty))
  source
xs is input ()
nil : List (Int, Int) is Empty
delta : Function is {{ (lhs, rhs) }} lhs - rhs
ys is xs map delta
(ys, nil map delta, xs, (input ()) map {{ (a, b) }} b - a)
"
    );
    check_closed(
        compiler,
        application,
        &source,
        concat!(
            "(Entry ( -5, Entry ( 99999999999999999999, Empty ) ), Empty, ",
            "Entry ( (4, 9), Entry ( (100000000000000000000, 1), Empty ) ), ",
            "Entry ( 5, Entry ( -99999999999999999999, Empty ) ))\n"
        ),
    );
    let ir = translate(compiler, direct);
    let body = ir
        .split_once(" = load {ptr,ptr}, ptr %cursor.")
        .unwrap()
        .1
        .split_once("br label %loop.")
        .unwrap()
        .0;
    assert_eq!(body.matches("extractvalue {ptr,ptr} %item.").count(), 2);
    assert_eq!(body.matches("call ptr @pair.tail(").count(), 1);
    assert_eq!(body.matches("call ptr @cons(").count(), 1);
    assert!(!body.contains("call ptr %"));
    for action in [
        "map { (x, x) } x",
        "map { (a, b, c) } c",
        "map { a, b } a",
        "map { x } 1",
        "map { (a, b) } true",
        "map { (a, b) } (a, b)",
        "select { (a, b) } true",
        "fold 0 { total, (a, b) } total + b",
    ] {
        let bad = format!("{HEADER}xs : List (Int, Int) is Empty\nxs {action}\n");
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{action}");
        assert!(output.stdout.is_empty());
    }
}

fn computed_folds(compiler: &Path, application: &Path) {
    let source = include_str!("../../tests/fixtures/computed-folds.t");
    let ir = translate(compiler, source);
    let first = ir.find("call ptr @f.words(").unwrap();
    let seed = ir.find("call ptr @f.start(").unwrap();
    assert!(first < seed);
    assert_eq!(ir.matches("call ptr @f.words(").count(), 2);
    assert_eq!(ir.matches("call ptr @f.start(").count(), 1);
    assert_eq!(ir.matches("call ptr @f.none(").count(), 1);
    assert!(ir.contains("phi {ptr,ptr}"));
    check_closed(
        compiler,
        application,
        source,
        "(\"start:firstlast\", \"lastfirst\", true, true, (42, \"abc\"))\n",
    );
    for bad in [
        "(one true) fold 0 { n, item } item",
        "(empty List String) fold true { x, y } unknown",
        "(one \"x\") fold \"\" { x, x } x",
        "(one 2) fold (0, \"x\") { prior, item } (item, false)",
        "(one true) fold false { prior, item } prior or item\nitem",
        "(true) fold 0 { n, item } n",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

fn bound(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/bound-anonymous-functions.t"),
        "(Entry ( 2, Entry ( 4, Entry ( 6, Empty ) ) ), Entry ( 1, Entry ( 2, Entry ( 3, Empty ) ) ), 6)\n",
    );
    let source = r#"use language (version is v0.1)
shift is fn (xs : List Int, delta : Int) -> List Int
  add is { item } item + delta
  xs map add
xs is one 2
offset is 40
add : Function is { item } item + offset
sum is { offset, item } offset + item
keep is { item } "offset" = "offset"
intern is 1
ys is {
  offset is 99
  xs map add
}
result is xs fold offset sum
(ys, xs select keep, result, shift (xs, intern), add, sum, xs map add)"#;
    let ir = translate(compiler, source);
    for symbol in ["@f.shift(", "@f..answer("] {
        let definition = format!("define internal ptr {symbol}");
        let function = ir
            .split_once(&definition)
            .unwrap()
            .1
            .split_once("\n}")
            .unwrap()
            .0;
        assert!(function.contains("phi ptr"));
        assert!(!function.contains("call ptr %"));
    }
    check_closed(
        compiler,
        application,
        source,
        "(Entry ( 42, Empty ), Entry ( 2, Empty ), 42, Entry ( 3, Empty ), <anonymous fn/1>, <anonymous fn/2>, Entry ( 42, Empty ))\n",
    );
    for bad in [
        "f is { x } x + later\nlater is 42\nxs map f",
        "f is { x, x } x\nxs fold 1 f",
        "f is { x } missing\n1",
        "f is { x } x\nxs select f",
        "f is { x } x\nxs fold 0 f",
        "f is { x, y } x + y\nxs map f",
        "f is { x, y } x + y\nxs fold true f",
        "f is { x, y } true\nxs fold 1 f",
        "f is { x } x\nxs map f f",
        "f : Int is { x } x\nxs map f",
    ] {
        let output = run(compiler, format!("{HEADER}xs is one 1\n{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}
