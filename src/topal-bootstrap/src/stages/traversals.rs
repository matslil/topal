//! TOPAL-COLLECTION-MAP-001, TOPAL-COLLECTION-SELECT-001,
//! TOPAL-COLLECTION-FOLD-001 and TOPAL-COMPILER-LIST-INT-FUNCTIONS-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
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
