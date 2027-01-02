//! TOPAL-SELF-COMP-001, TOPAL-COMPILER-LIBRARY-SOURCE-001,
//! TOPAL-STRING-CHARACTERS-COLLECT-001, TOPAL-COLLECTION-FOLD-001,
//! TOPAL-COMPILER-RANGE-SELECTION-001 and TOPAL-NUM-INT-MODULO-001.
//! Each application receives fresh input only after native publication.
use super::{Entry, HEADER, libraries::bundle, publish, run, translate};
use std::path::Path;

const STD: (&str, &str) = ("std", include_str!("../../../../library/std/module.t"));
const TEXT: (&str, &str) = ("std text", include_str!("../../../../library/std/text.t"));
const PARSE: (&str, &str) = ("std parse", include_str!("../../../../library/std/parse.t"));
const PATTERN: (&str, &str) = (
    "std pattern",
    include_str!("../../../../library/std/pattern/module.t"),
);
const SEQUENCE: (&str, &str) = (
    "std sequence",
    include_str!("../../../../library/std/sequence.t"),
);

fn execute(application: &Path, input: &str, expected: &str) {
    let output = run(application, input.as_bytes());
    assert!(output.status.success(), "{} for {input:?}", output.status);
    assert_eq!(output.stdout, expected.as_bytes(), "{input:?}");
}

fn build(compiler: &Path, application: &Path, source: &str, modules: &[(&str, &str)]) {
    let ir = translate(compiler, &bundle(source, modules));
    assert!(ir.contains("define internal ptr @f..grapheme.clusters"));
    publish(&ir, application, Entry::Transform).unwrap();
}

fn finite_iteration(compiler: &Path, application: &Path, read: &str, count: &str) {
    let iteration = count.replace(
        "entry-count parts",
        "xs is collect (0 iterate ({ item } item + 1) take-while ({ current } current < 3))\n  xs fold 0 { n, x } n * 10 + x",
    );
    build(compiler, application, read, &[("std words", &iteration)]);
    execute(application, "", "12\n");
    let empty = iteration.replace("current < 3", "current < 0");
    build(compiler, application, read, &[("std words", &empty)]);
    execute(application, "x", "0\n");
    // TOPAL-COMPILER-GENERATOR-ITERATE-COLLECT-001. Only invariant
    // comparison operands can cross this finite iteration boundary.
    let bounded = iteration
        .replace(
            "  xs is",
            "  current is 5\n  length is entry-count parts\n  xs is",
        )
        .replace("current < 3", "current < length")
        .replace("xs fold 0", "xs fold current");
    build(compiler, application, read, &[("std words", &bounded)]);
    execute(application, "", "5\n");
    execute(application, "x", "50\n");
    execute(application, "abc", "5012\n");
    let offset = bounded
        .replace("  xs is", "  gap is 2\n  xs is")
        .replace("current < length", "current + gap <= length");
    build(compiler, application, read, &[("std words", &offset)]);
    execute(application, "abc", "501\n");
    let computed = bounded.replace("current < length", "current < (entry-count parts)");
    build(compiler, application, read, &[("std words", &computed)]);
    execute(application, "a\r\nb", "5012\n");
    for invalid in [
        bounded.replace("item + 1", "item + length"),
        bounded.replace("item + 1", "item + 0"),
        bounded.replace("current < length", "length > 0"),
        bounded.replace("current < length", "current < (length + current)"),
        bounded.replace("current < length", "current < s"),
        bounded.replace("current < length", "current = length"),
        bounded.replace("xs is collect (", "numbers is (").replace(
            "  xs fold current",
            "  xs is collect numbers\n  xs fold current",
        ),
        bounded.replace("xs is collect (", "numbers is (").replace(
            "  xs fold current",
            "  xs is collect numbers\n  _ is collect numbers\n  xs fold current",
        ),
        iteration.replace("item + 1", "item + (entry-count parts)"),
        iteration.replace("current < 3", "current + 3"),
        iteration.replace("item + 1", "false"),
        iteration.replace(" take-while ({ current } current < 3)", ""),
        iteration.replace("{ current }", "{ current, other }"),
    ] {
        let request = bundle(read, &[("std words", &invalid)]);
        let out = run(compiler, request.as_bytes());
        assert_eq!(out.status.code(), Some(65), "{invalid}");
        assert!(out.stdout.is_empty());
    }
}

fn text_input(compiler: &Path, application: &Path) {
    let read = format!(
        "{HEADER}use library std (version is v0.1)\nmeasure is std words measure\nsolve is fn (source : String) -> Int\n  measure source\n"
    );
    let count = format!(
        "{HEADER}pub measure is fn (s : String) -> Int\n  parts is collect (characters s)\n  entry-count parts\n"
    );
    build(compiler, application, &read, &[("std words", &count)]);
    for (input, expected) in [
        ("", "0\n"),
        ("\r\n", "1\n"),
        ("\ra\r\n\n", "4\n"),
        ("one\ntwo", "7\n"),
    ] {
        execute(application, input, expected);
    }
    let ascii = (0_u8..=127).map(char::from).collect::<String>();
    execute(application, &ascii, "128\n");
    let unsupported = run(application, "é".as_bytes());
    assert_eq!(unsupported.status.code(), Some(65));
    assert!(unsupported.stdout.is_empty());

    // A nested helper must see its defining frame even when its
    // own parameter requires a different machine operand.
    let captured = count.replace(
        "  entry-count parts",
        "  add-length is fn (delta : Int) -> Int\n    (entry-count parts) + delta\n  add-length 7",
    );
    build(compiler, application, &read, &[("std words", &captured)]);
    execute(application, "a\r\nb", "10\n");
    // Check the source of the selected generic helper. Its parameter
    // shadows an unrelated declaration outside the requested closure.
    let generic = format!(
        "{HEADER}values is fn (xs : Unknown) -> Mystery\n  xs\ncopy is fn (values : List (Item : Type)) -> List Item\n  values\n{count}",
        count = count
            .strip_prefix(HEADER)
            .unwrap()
            .replace("entry-count parts", "entry-count (copy parts)"),
    );
    build(compiler, application, &read, &[("std words", &generic)]);
    execute(application, "abc", "3\n");
    let twice = generic.replace("  values\n", "  values concat values\n");
    build(compiler, application, &read, &[("std words", &twice)]);
    execute(application, "abc", "6\n");
    finite_iteration(compiler, application, &read, &count);
    for invalid in [
        generic.replace("List Item", "List Int"),
        generic.replace("copy parts", "absent parts"),
        generic.replace("Item : Type", "Item : Unknown"),
        count.replace("characters s", "characters false"),
        count.replace("characters s", "characters unknown"),
        count.replace("characters s", "characters \"é\""),
        count.replace("entry-count parts", "first parts"),
        count.replace("s : String", "s : List String"),
        count.replace("s : String", "s : String Int"),
        count.replace("entry-count parts", "parts fold 0 { n, n } n"),
        count.replace("entry-count parts", "parts fold 0 { n, c } c"),
    ] {
        let request = bundle(&read, &[("std words", &invalid)]);
        let out = run(compiler, request.as_bytes());
        assert_eq!(out.status.code(), Some(65), "{invalid}");
        assert!(out.stdout.is_empty());
    }
    let lines = format!(
        "{HEADER}use library std (version is v0.1)\nlines is std text lines\nsolve is fn (input : String) -> Int\n  rows is lines input\n  entry-count rows\n"
    );
    build(compiler, application, &lines, &[TEXT]);
    for (input, expected) in [
        ("", "0\n"),
        ("\n", "1\n"),
        ("one\n\ntwo", "3\n"),
        ("x\ny\n", "2\n"),
    ] {
        execute(application, input, expected);
    }
}

// TOPAL-COMPILER-LIBRARY-GENERIC-001, TOPAL-RANGE-BOUND-001,
// TOPAL-NUM-POW-001. Use real source declarations, including two
// independent classifier variables and a nested helper specialization.
fn sequence_calls(compiler: &Path, application: &Path) {
    let source = format!(
        "{HEADER}use library std (version is v0.1)
zip is std sequence zip
find is std sequence index-of
solve is fn (source : String) -> Int
  items is collect (characters source)
  ns is one (Some 4)
  pairs is zip (ns, items)
  size is entry-count pairs
  answer is fn (found : Optional Nat) -> Int
    found
      Some index then index + size
      None then size
  answer (find (items, \"a\"))
"
    );
    build(compiler, application, &source, &[SEQUENCE]);
    execute(application, "", "0\n");
    execute(application, "x", "1\n");
    execute(application, "xxax", "3\n");
    let nested = source.replace("one (Some 4)", "one (one (-4))");
    build(compiler, application, &nested, &[SEQUENCE]);
    execute(application, "xab", "2\n");
    let wrong = source.replace("items, \"a\"", "items, 7");
    let out = run(compiler, bundle(&wrong, &[SEQUENCE]).as_bytes());
    assert_eq!(out.status.code(), Some(65));
    assert!(out.stdout.is_empty());

    let arithmetic = format!(
        "{HEADER}use library std (version is v0.1)\nlines is std text lines\nsolve is fn (source : String) -> Int\n  rows is lines source\n  true or false and false\n    true then 0\n    false then (entry-count rows) + 3 * 4\n"
    );
    build(compiler, application, &arithmetic, &[TEXT]);
    execute(application, "a\nb", "20\n");
    let numbers = format!(
        "{HEADER}use library std (version is v0.1)
lines is std text lines
solve is fn (source : String) -> Int
  count is entry-count (lines source)
  interval is 2 ..= (count + 1)
  (range-lower-inclusive? interval) and (range-upper-inclusive? interval)
    true then (range-lower interval) ^ (range-upper interval)
    false then 0
"
    );
    build(compiler, application, &numbers, &[TEXT]);
    execute(application, "a\nb", "8\n");
    build(
        compiler,
        application,
        &numbers.replace("..=", ".."),
        &[TEXT],
    );
    execute(application, "a\nb", "0\n");
}

// TOPAL-COMPILER-CONSTRAINT-FUNDAMENTAL-BASES-001. Exercise the
// selected source predicate and the error path with fresh input.
fn refined_inputs(compiler: &Path, application: &Path) {
    let source = format!(
        "{HEADER}use library std (version is v0.1)
digits is std parse decimal-digits
take is std sequence take
solve is fn (source : String) -> Int
  values is digits source
  prefix is take (source, 2)
  selected is take (values, entry-count prefix)
  selected fold 0 {{ total, x }} total * 10 + x
"
    );
    build(compiler, application, &source, &[PARSE, SEQUENCE]);
    execute(application, "", "0\n");
    execute(application, "1234", "12\n");
    execute(application, "3", "3\n");
    let unchecked = PARSE.1.replace("is DecimalText text", "is text");
    let missing = bundle(&source, &[(PARSE.0, &unchecked), SEQUENCE]);
    let rejected = run(compiler, missing.as_bytes());
    assert_eq!(rejected.status.code(), Some(65));
    assert!(rejected.stdout.is_empty());
    for altered in [
        SEQUENCE
            .1
            .replace("pub take is fn (value :", "take is fn (value :"),
        SEQUENCE.1.replace("pub drop is fn", "pub take is fn"),
    ] {
        let request = bundle(&source, &[PARSE, (SEQUENCE.0, &altered)]);
        let rejected = run(compiler, request.as_bytes());
        assert_eq!(rejected.status.code(), Some(65));
        assert!(rejected.stdout.is_empty());
    }
    let invalid = run(application, b"12x3");
    assert_eq!(invalid.status.code(), Some(1));
    assert_eq!(
        invalid.stdout,
        b"Error ( domain is root.DecimalText(String), code is out-of-range )\n"
    );

    let intervals = format!(
        "{HEADER}use library std (version is v0.1)
coalesce is std coalesce
lines is std text lines
solve is fn (source : String) -> Int
  end is entry-count (lines source)
  intervals is (one (0, end)) append (3, 5)
  entry-count (coalesce intervals)
"
    );
    build(compiler, application, &intervals, &[TEXT, STD]);
    execute(application, "a", "2\n");
    execute(application, "a\nb", "1\n");
}

fn pair_search(compiler: &Path, application: &Path) {
    let source = format!(
        "{HEADER}use library std (version is v0.1)
lines is std text lines
solve is fn (source : String) -> Int
  n is entry-count (lines source)
  points : List (Int, Int) is Entry ((0, 1), Entry ((0, 1), Entry ((2, 3), Empty)))
  pattern is (one (0, n)) append (2, 3)
  (points contains-entry (2, 3)) and (points contains-sequence pattern)
    true then 7
    false then 8
"
    );
    build(compiler, application, &source, &[TEXT]);
    execute(application, "x", "7\n");
    execute(application, "x\ny", "8\n");
    let empty = source.replace("(one (0, n)) append (2, 3)", "Empty (Int, Int)");
    build(compiler, application, &empty, &[TEXT]);
    execute(application, "", "7\n");
}

// TOPAL-NUM-DIVZERO-001. A fold body can only run when its List
// is nonempty. Equal types alone cannot transfer that proof.
fn count_divisor(compiler: &Path, application: &Path) {
    let source = format!(
        "{HEADER}use library std (version is v0.1)
lines is std text lines
wrap is fn ((xs : List String, i : Int)) -> Int
  length is entry-count xs
  i % length
advance is fn ((xs : List String, i : Int)) -> Int
  wrap (xs, (i * 2) + 1)
solve is fn (source : String) -> Int
  rows is lines source
  rows fold 0 {{ total, line }} advance (rows, total)
"
    );
    build(compiler, application, &source, &[TEXT]);
    execute(application, "", "0\n");
    execute(application, "x\ny\nz", "1\n");
    let wrong = source.replace("advance (rows, total)", "advance (Empty String, total)");
    let unguarded = source.replace(
        "rows fold 0 { total, line } advance (rows, total)",
        "advance (rows, 3)",
    );
    for unsupported in [wrong, unguarded] {
        let out = run(compiler, bundle(&unsupported, &[TEXT]).as_bytes());
        assert_eq!(out.status.code(), Some(65));
        assert!(out.stdout.is_empty());
    }
}

// Read file names only after all explicitly reviewed fixtures ran.
// A new application requires its own inputs and expected observations.
fn check_inventory(passed: &std::collections::BTreeSet<String>) {
    let path = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../examples/advent-of-code/2025");
    let mut expected = std::collections::BTreeSet::new();
    for file in std::fs::read_dir(path).unwrap() {
        let file = file.unwrap();
        let path = file.path();
        if path.extension().is_some_and(|ext| ext == "t") {
            assert!(file.file_type().unwrap().is_file(), "{path:?}");
            expected.insert(path.file_stem().unwrap().to_str().unwrap().to_owned());
        }
    }
    assert_eq!(passed, &expected, "native application coverage changed");
}

macro_rules! fixture {
    ($name:literal) => {{
        let source = include_str!(concat!(
            "../../../../examples/advent-of-code/2025/",
            $name,
            ".t"
        ));
        let input = include_str!(concat!(
            "../../../../examples/advent-of-code/2025/",
            $name,
            ".input"
        ));
        let expected = include_str!(concat!(
            "../../../../tests/advent-of-code/2025/",
            $name,
            ".output"
        ));
        (source, input, expected)
    }};
}

pub(super) fn check(compiler: &Path, application: &Path) {
    text_input(compiler, application);
    sequence_calls(compiler, application);
    refined_inputs(compiler, application);
    pair_search(compiler, application);
    count_divisor(compiler, application);
    let mut passed = std::collections::BTreeSet::new();
    macro_rules! example {
        ($name:literal, $modules:expr) => {{
            let (source, input, expected) = fixture!($name);
            build(compiler, application, source, $modules);
            execute(application, input, expected);
            super::inventory::program(source);
            assert!(
                passed.insert($name.to_owned()),
                "duplicate run for {}",
                $name
            );
        }};
    }

    let rotations = &[TEXT, SEQUENCE, PATTERN, PARSE];
    example!("day01-part1", rotations);
    execute(application, "L50\nR100\n", "2\n");
    execute(application, "R250", "1\n");
    example!("day01-part2", rotations);
    execute(application, "R250", "3\n");
    execute(application, "L51\n", "1\n");

    let identifiers = &[STD, PARSE, PATTERN, SEQUENCE];
    example!("day02-part1", identifiers);
    execute(application, "1-11", "11\n");
    example!("day02-part2", identifiers);
    execute(application, "1-111", "606\n");

    let sequences = &[TEXT, PARSE, SEQUENCE];
    example!("day03-part1", sequences);
    execute(application, "129\n", "29\n");
    example!("day03-part2", sequences);
    execute(application, "123456789123\n", "123456789123\n");
    example!("day04-part1", sequences);
    execute(application, "@.@", "2\n");
    example!("day04-part2", sequences);
    execute(application, "@.@", "2\n");

    example!("day05-part1", &[TEXT, PARSE, PATTERN]);
    execute(application, "3-5\n\n3\n5\n6", "2\n");
    example!("day05-part2", &[TEXT, PARSE, PATTERN, STD]);
    execute(application, "1-2\n2-4\n\n10", "4\n");

    example!("day06-part1", sequences);
    execute(application, "2\n3\n*\n", "6\n");
    example!("day06-part2", sequences);
    execute(application, "2\n3\n+\n", "23\n");
    example!("day07-part1", sequences);
    execute(application, ".S.\n.^.", "1\n");
    example!("day07-part2", sequences);
    execute(application, ".S.\n.^.", "2\n");

    let geometry = &[
        PARSE,
        (
            "advent-of-code geometry",
            include_str!("../../../../library/advent-of-code/geometry.t"),
        ),
    ];
    example!("day08-part1", geometry);
    execute(application, "2,0,0\n5,0,0\n", "2\n");
    example!("day08-part2", geometry);
    execute(application, "2,0,0\n5,0,0\n", "10\n");
    example!("day09-part1", geometry);
    execute(application, "-1,1\n2,3\n", "12\n");
    execute(application, "1,2,3\n", "0\n");
    example!("day09-part2", geometry);
    execute(application, "0,0\n2,0\n2,2\n0,2\n", "9\n");

    let machine = &[(
        "advent-of-code machine",
        include_str!("../../../../library/advent-of-code/machine.t"),
    )];
    example!("day10-part1", machine);
    execute(application, "[##] (0) (1)\n", "2\n");
    execute(application, "[##] (0,1)\n", "1\n");
    example!("day10-part2", machine);
    execute(application, "[.] (0) {2}\n", "2\n");

    let graph = &[(
        "advent-of-code graph",
        include_str!("../../../../library/advent-of-code/graph.t"),
    )];
    example!("day11-part1", graph);
    execute(application, "you: out\n", "1\n");
    execute(application, "you: a\na: you\n", "0\n");
    example!("day11-part2", graph);
    execute(application, "svr: dac\ndac: out\n", "0\n");
    execute(application, "svr: fft\nfft: dac\ndac: out\n", "1\n");

    let packing = &[(
        "advent-of-code packing",
        include_str!("../../../../library/advent-of-code/packing.t"),
    )];
    example!("day12-part1", packing);
    execute(application, "0:\n##\n\n1x1: 1\n", "0\n");
    check_inventory(&passed);
}

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}
