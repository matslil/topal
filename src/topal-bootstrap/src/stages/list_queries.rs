//! TOPAL-COMPILER-LIST-INT-CONTAINMENT-001, TOPAL-COMPILER-LIST-INT-REMOVAL-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    projections(compiler, application);
    sequences(compiler, application);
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

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}

// TOPAL-COMPILER-LIST-SEQUENCE-001, TOPAL-LIST-ZIP-EXACT-001,
// TOPAL-COLLECTION-FOREACH-001 and TOPAL-COLLECTION-COLLECT-STRING-001.
fn sequences(compiler: &Path, application: &Path) {
    fn list(items: &[&str]) -> String {
        items
            .iter()
            .rev()
            .fold(String::from("Empty"), |tail, item| {
                format!("Entry ( {item}, {tail} )")
            })
    }

    let source = include_str!("../../../../examples/language/list-sequence-operations.t");
    let values = list(&["1", "2", "3"]);
    let other = list(&["7", "8"]);
    let short = list(&["(1, 7)", "(2, 8)"]);
    let left = list(&["1", "2"]);
    let one = list(&["1"]);
    let tail = list(&["2", "3"]);
    let error = "Error ( domain is root.zip-exact(List,List), code is out-of-range )";
    let parts = [
        list(&["1", "9", "2", "3"]),
        list(&["1", "2", "6", "3"]),
        format!("({left}, {})", list(&["3"])),
        left.clone(),
        tail.clone(),
        list(&["1", "3"]),
        one.clone(),
        tail,
        one,
        error.to_owned(),
        short.clone(),
        list(&["(1, 7)", "(2, 8)", "(3, 0)"]),
        format!("({left}, {other})"),
        list(&[
            "(index is 0, value is 1)",
            "(index is 1, value is 2)",
            "(index is 2, value is 3)",
        ]),
        values,
        "\"Topal\"".to_owned(),
    ];
    check_closed(
        compiler,
        application,
        source,
        &format!("({})\n", parts.join(", ")),
    );
    let module = translate(compiler, source);
    let exact = module
        .lines()
        .find(|line| line.contains("call ptr @zip(") && line.contains("i8 1,"))
        .unwrap();
    assert!(exact.ends_with("i8 1, i64 25, i64 3)"), "{exact}");
    assert!(module.contains("call ptr @result.error(ptr @zip.domain, i32 0,"));
    let (prefix, _) = source.split_once("done :").unwrap();
    let equal = format!("{prefix}pair is values take 2\npair zip-exact other");
    check_closed(compiler, application, &equal, &format!("{short}\n"));
    let edge = format!(
        "{prefix}empty : List Int is Empty\n(empty zip-exact empty, \
         (other, 9) zip-longest (values, 0), values take 0, values drop 3, \
         empty insert-at 0 42, empty entries, values remove-indexes (0 .. 2))"
    );
    let extended = list(&["(7, 1)", "(8, 2)", "(9, 3)"]);
    check_closed(
        compiler,
        application,
        &edge,
        &format!(
            "(Empty, {extended}, Empty, Empty, {}, Empty, {})\n",
            list(&["42"]),
            list(&["3"])
        ),
    );
    let computed = format!("{prefix}values foreach {{ item }}\n  _ is item + 1\n");
    check_closed(compiler, application, &computed, "()\n");
    invalid_sequences(compiler, prefix);
}

fn invalid_sequences(compiler: &Path, prefix: &str) {
    // Locate the second boundary, skipping the earlier comment and literal.
    let bad = format!("{HEADER}xs : List Int is one 7\n# take 2\n(\"take\", xs take 1, xs take 2)");
    let result = run(compiler, bad.as_bytes());
    assert_eq!(result.status.code(), Some(65));
    assert!(result.stdout.is_empty());
    let message = String::from_utf8(result.stderr).unwrap();
    assert!(
        message.contains("E-LIST-BOUNDARY-OUT-OF-RANGE"),
        "{message}"
    );
    assert!(message.contains("<stdin>:4:24"), "{message}");

    for bad in [
        "values take 4",
        "values drop 4",
        "values remove 3",
        "values insert-at 4 1",
        "values split-at 4",
        "values remove-indexes (1 ..= 3)",
        "values take 18446744073709551616",
    ] {
        let result = run(compiler, format!("{prefix}{bad}").as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
        assert!(
            String::from_utf8_lossy(&result.stderr).contains("E-LIST-BOUNDARY-OUT-OF-RANGE"),
            "{bad}"
        );
    }
    for bad in [
        "values remove-values { value } value",
        "values zip-exact fragments",
        "fragments take 0",
        "values insert-at 0 false",
        "values remove-indexes { index } unknown = 0",
        "values take (1 + 1)",
        "values foreach { x }\n  _ is unknown",
        "values foreach { x }",
        "values foreach { x } x",
        "fragments collect collect",
        "values take -1",
    ] {
        let result = run(compiler, format!("{prefix}{bad}").as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
    }
}

// TOPAL-LIST-REST-001, TOPAL-LIST-UNCONS-001, TOPAL-COMPILER-LIST-INT-CORE-001.
fn projections(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/lists.t"),
        concat!(
            "(Some 6, Some 6, Some Entry ( 7, Entry ( 8, Entry ( 9, Entry ( 10, Empty ) ) ) ), ",
            "None, None, 5, false, true, true, Some (6, Entry ( 7, Entry ( 8, Entry ( 9, ",
            "Entry ( 10, Empty ) ) ) )), Some 10, true)\n",
        ),
    );
    let source = "use language (version is v0.1)
tail-of is fn (xs : List Int) -> Optional List Int
  rest xs
split is fn (xs : List Int) -> Optional (Int, List Int)
  uncons xs
count is fn (fallback : Int, result : Optional List Int) -> Int
  result
    Some items then entry-count items
    None then fallback
nil : List Int is Empty
xs is one 1234567890123456789012345
absent : Optional List Int is None
entry : Optional (Int, List Int) is split xs
tail : Optional List Int is tail-of xs
(tail, tail != absent, tail = (Some nil), 42 count tail, 42 count (rest nil),
 entry, entry = (Some (1234567890123456789012345, nil)), uncons nil, first xs)";
    check_closed(
        compiler,
        application,
        source,
        "(Some Empty, true, true, 0, 42, Some (1234567890123456789012345, Empty), true, None, Some 1234567890123456789012345)\n",
    );
    // TOPAL-TYPE-OPTIONAL-CONSTRUCT-001 explicitly preserves compound
    // classifiers. Only the contextual spelling has interpreter evidence.
    for expr in [
        "tail : Optional List Int is None\nentry : Optional (Int, List Int) is None\n((rest nil) = tail, (uncons nil) = entry)",
        "((rest nil) = (None (List Int)), (uncons nil) = (None (Int, List Int)))",
    ] {
        check_closed(
            compiler,
            application,
            &format!("{HEADER}nil is Empty Int\n{expr}"),
            "(true, true)\n",
        );
    }
    for bad in [
        "rest true",
        "uncons (one false)",
        "(rest (one 1)) = (uncons (one 1))",
        "r : Optional Int is rest (one 1)\nr",
        "r : Optional List Boolean is None\nr",
        "r : Optional (Int, List Boolean) is None\nr",
        "r : Optional (Int, List Int) is Some (1, 2)\nr",
        "r : Optional List Int is None\nr = (None Int)",
        "r : List List Int is Empty\nr append 1",
        "None (Int, List)",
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
