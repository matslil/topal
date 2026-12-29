//! TOPAL-COMPILER-LIST-INT-CONTAINMENT-001, TOPAL-COMPILER-LIST-INT-REMOVAL-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    let search = include_str!("../../../../examples/language/list-containment.t");
    let removal = include_str!("../../../../examples/language/list-removal.t");
    check_closed(
        compiler,
        application,
        search,
        "(true, false, true, true, false, false)\n",
    );
    check_closed(
        compiler,
        application,
        removal,
        concat!(
            "(Entry ( 1, Entry ( 3, Entry ( 2, Entry ( 4, Empty ) ) ) ), ",
            "Entry ( 1, Entry ( 3, Entry ( 4, Empty ) ) ), ",
            "Entry ( 1, Entry ( 2, Entry ( 3, Entry ( 2, Entry ( 4, Empty ) ) ) ) ))\n",
        ),
    );
    let search_ir = translate(compiler, search);
    assert!(!search_ir.contains("@f..list.remove-"));
    for function in search_ir.split("define internal ptr @f..list.").skip(1) {
        let body = function.split_once("\n}").unwrap().0;
        assert!(!body.contains("call ptr @cons("));
        assert!(!body.contains("call ptr @reserve("));
    }
    let removal_ir = translate(compiler, removal);
    assert!(!removal_ir.contains("@f..list.contains-"));
    assert!(!translate(compiler, &format!("{HEADER}true")).contains("@f..list."));
    overlap_and_order(compiler, application);
    for bad in [
        "true contains-entry 2",
        "(one 2) contains-entry false",
        "(one 2) contains-sequence 2",
        "(one 2) contains-subsequence (one true)",
        "(one 2) remove-first (one 2)",
        "(one true) remove-all true",
        "(one 2) remove-all",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

fn overlap_and_order(compiler: &Path, application: &Path) {
    let source = "use language (version is v0.1)
receiver is fn (xs : List Int) -> List Int
  xs
needle is fn () -> Int
  18446744073709551615 + 1
nil : List Int is Empty
xs : List Int is Entry (1, Entry (1, Entry (1, Entry (2, Empty))))
pattern : List Int is Entry (1, Entry (1, Entry (2, Empty)))
large is one 18446744073709551616
hit is (receiver large) contains-entry (needle ())
(
  xs contains-sequence pattern, pattern contains-sequence xs,
  nil contains-sequence nil, nil contains-subsequence nil,
  nil contains-sequence pattern, xs contains-sequence nil,
  pattern contains-subsequence nil, hit,
  (xs remove-first 1) = pattern, (xs remove-all 1) = (one 2),
  (xs remove-first 9) = xs, (nil remove-all 1) = nil,
  empty? (large remove-first 18446744073709551616), entry-count xs
)";
    let ir = translate(compiler, source);
    let [receiver, needle, search] = [
        "call ptr @f.receiver(",
        "call ptr @f.needle(",
        "call ptr @f..list.contains-entry(",
    ]
    .map(|call| {
        assert_eq!(ir.matches(call).count(), 1);
        ir.find(call).unwrap()
    });
    assert!(receiver < needle && needle < search);
    check_closed(
        compiler,
        application,
        source,
        "(true, false, true, true, false, true, true, true, true, true, true, true, true, 4)\n",
    );
}
