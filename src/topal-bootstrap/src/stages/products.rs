//! TOPAL-COMPILER-TUPLE-PARAMETER-001, TOPAL-COMPILER-TUPLE-RESULT-001,
//! TOPAL-COMPILER-TUPLE-EQUALITY-001 and TOPAL-COMPILER-SUM-EQUALITY-001.
use super::{Entry, HEADER, check_closed, publish, run, translate};
use std::path::Path;

// TOPAL-COMPILER-STRUCTURED-PACKAGED-FIELD-001.
fn structured_packages(compiler: &Path, application: &Path) {
    let source =
        include_str!("../../../../examples/language/structured-packaged-function-fields.t");
    let expected = "(((20, 22), \"Ada\"), ((20, 22), \"Ada\", true), ((21, 21), \"default\", false), ((20, 22), \"Grace\", true))\n";
    check_closed(compiler, application, source, expected);
    let ir = translate(compiler, source);
    let record = "{ptr, ptr, i32, i32}";
    let signature = format!("@f.retain-one({{ptr,ptr}} %x.pair, {record} %x.person)");
    assert!(
        ir.contains(&signature),
        "{:?}",
        ir.lines().find(|line| line.contains("@f.retain-one"))
    );
    let entry = ir.split_once("define internal ptr @f..answer(").unwrap().1;
    let person = entry.find("@f.make-person()").unwrap();
    let pair = entry.find("@f.make-pair(ptr @unit)").unwrap();
    assert!(person < pair);
    assert_eq!(entry.matches("@f.make-person()").count(), 2);
    assert_eq!(entry.matches("@f.make-pair(ptr @unit)").count(), 2);
    assert_eq!(entry.matches("@.default.retain-mixed.person()").count(), 1);
    let reordered = source
        .replace(
            "name is \"Ada\", active is true",
            "active is true, name is \"Ada\"",
        )
        .replace(
            "name : String, active : Boolean",
            "active : Boolean, name : String",
        );
    check_closed(compiler, application, &reordered, expected);
    for bad in [
        source.replace("name is \"Ada\"", "name is 42"),
        source.replace("name is \"Ada\"", "other is \"Ada\""),
        source.replace("active is false", "active is 42"),
        source.replace("name is \"default\"", "name is pair"),
        source.replace("name is \"default\"", "other is \"default\""),
        source.replace("name is \"Grace\"", "name is \"Grace\", name is \"Ann\""),
        source.replace("pair is (21, 21)", "pair is (21, true)"),
        source.replace("person is make-person ()", "person is make-pair ()"),
        source.replace("(pair, person name)", "(pair, person missing)"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

pub(super) fn check(compiler: &Path, application: &Path) {
    pair_lists(compiler, application);
    nested_lists(compiler, application);
    list_boundaries(compiler, application);
    record_boundaries(compiler, application);
    packages(compiler, application);
    compound_packages(compiler, application);
    structured_packages(compiler, application);
    packaged_snapshots(compiler, application);
    packaged_functions(compiler, application);
    symbolic_values(compiler, application);
    row_cases(compiler, application);
    fundamental(compiler, application);
    packaged_containers(compiler, application);
    tuple_containers(compiler, application);
    records(compiler, application);
    repeated(compiler, application);
    repeated_symbols(compiler, application);
    repeated_aggregates(compiler, application);
    repeated_nested(compiler, application);
    repeated_captures(compiler, application);
    patterns(compiler, application);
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
    assert!(!combine.contains("@p("));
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

// TOPAL-COMPILER-LIST-RECURSIVE-001. A null first field still
// denotes a present row. The next pointer belongs to the outer List.
fn nested_lists(compiler: &Path, application: &Path) {
    let example = include_str!("../../../../examples/language/nested-lists.t");
    check_closed(
        compiler,
        application,
        example,
        "(Some Entry ( (7, \"seven\"), Empty ), 1, true)\n",
    );
    let ir = translate(compiler, example);
    assert!(ir.contains("define internal ptr @f.preserve(ptr %arg)"));
    assert_eq!(ir.matches("call ptr @f.preserve(").count(), 1);
    assert!(ir.contains("call ptr @rows.count(ptr %x.preserved)"));
    assert!(ir.contains("call i1 @rows.equal(ptr %x.preserved, ptr %x.copy)"));
    let equal = ir
        .split_once("define internal i1 @rows.equal(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    assert!(equal.contains("call i1 @pair.entries.equal(ptr %x, ptr %y)"));
    assert!(equal.contains("call ptr @r(ptr %xs)"));
    assert!(!equal.contains("@pair.tail"));
    let setup = format!(
        "{HEADER}blank : List (Int, String) is Empty
row : List (Int, String) is Entry ((7, \"seven\"), Empty)
changed : List (Int, String) is Entry ((7, \"x\"), Empty)
none : List List (Int, String) is Empty
single : List List (Int, String) is Entry (blank, Empty)
rows : List List (Int, String) is Entry (blank, Entry (row, Empty))
other : List List (Int, String) is Entry (blank, Entry (changed, Empty))
swapped : List List (Int, String) is Entry (row, Entry (blank, Empty))\n"
    );
    check_closed(
        compiler,
        application,
        &format!(
            "{setup}(first none, first single, first rows, (first none) != (first single), (first rows) = (first single), rows != other, rows != swapped, rows != single, entry-count rows, rows)"
        ),
        "(None, Some Empty, Some Empty, true, true, true, true, true, 2, Entry ( Empty, Entry ( Entry ( (7, \"seven\"), Empty ), Empty ) ))\n",
    );
    for bad in [
        "rows = row",
        "xs : List List (Int, String) is Entry (7, Empty)\nxs",
        "xs : List List (Int, String) is Entry (rows, Empty)\nxs",
        "xs : List (String, Int) is Empty\nys : List List (Int, String) is Entry (xs, Empty)\nys",
        "rows reverse",
        "uncons rows",
    ] {
        let output = run(compiler, format!("{setup}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty(), "{bad}");
    }
}

// TOPAL-COMPILER-LIST-INT-PAIR-CORE-001, TOPAL-COMPILER-LIST-STRING-PAIR-CORE-001,
// TOPAL-COMPILER-LIST-INT-STRING-PAIR-CORE-001, TOPAL-COMPILER-LIST-STRING-INT-PAIR-CORE-001.
fn pair_lists(compiler: &Path, application: &Path) {
    for (source, expected) in [
        (
            include_str!("../../../../examples/language/list-int-pair-values.t"),
            "((1, 2), (3, -4), true, true, true, 3, true, (7, 8), (1, 2), (11, 12), Entry ( (1, 2), Entry ( (3, -4), Entry ( (340282366920938463463374607431768211456, -170141183460469231731687303715884105728), Empty ) ) ))",
        ),
        (
            include_str!("../../../../examples/language/list-int-string-pair-values.t"),
            r#"((1, "one"), (-4, "räv"), true, true, true, true, 3, true, (7, "seven"), (1, "one"), (11, "eleven"), Entry ( (1, "one"), Entry ( (-4, "räv"), Entry ( (340282366920938463463374607431768211456, ""), Empty ) ) ))"#,
        ),
        (
            include_str!("../../../../examples/language/list-string-int-pair-values.t"),
            r#"(("one", 1), ("räv", -4), true, true, true, true, 3, true, ("seven", 7), ("one", 1), ("eleven", 11), Entry ( ("one", 1), Entry ( ("räv", -4), Entry ( ("", 340282366920938463463374607431768211456), Empty ) ) ))"#,
        ),
        (
            include_str!("../../../../examples/language/list-string-pair-values.t"),
            r#"(("one", "first"), ("räv", "andra"), true, true, true, true, 3, true, ("seven", "seventh"), ("one", "first"), ("eleven", "elfte"), Entry ( ("one", "first"), Entry ( ("räv", "andra"), Entry ( ("", "最後"), Empty ) ) ))"#,
        ),
    ] {
        check_closed(compiler, application, source, &format!("{expected}\n"));
        let ir = translate(compiler, source);
        let node = ir
            .split_once("define internal ptr @pair.cons(")
            .unwrap()
            .1
            .split_once("\n}")
            .unwrap()
            .0;
        assert_eq!(node.matches("call ptr @reserve(i64 24)").count(), 1);
        assert!(node.contains("store {ptr,ptr} %fields, ptr %node"));
        assert!(node.contains("getelementptr ptr, ptr %node, i64 2"));
        assert!(ir.contains("call ptr @pair.tail(ptr %x.candidate)"));
        assert!(ir.contains("call ptr @pair.count(ptr %x.values)"));
        assert!(ir.contains("br i1 %first, label %second, label %different"));
        assert!(ir.contains("call fastcc {ptr,{ptr,ptr}} @f.return-pair("));
        assert!(ir.contains("call fastcc {ptr, {ptr,ptr}, i32, i32} @f.return-record("));
        assert!(ir.contains("ptr %x.candidate, {ptr,ptr} %x.fallback"));
    }
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}(Empty (Int, Int), Empty (String, Int), Empty (Int, String), Empty (String, String))"
        ),
        "(Empty, Empty, Empty, Empty)\n",
    );
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}xs : List (Int, String) is Entry ((42, \"one\"), Empty)\nrecorded is (a is (7, \"two\"), ap is xs)\nrecorded"
        ),
        "(a is (7, \"two\"), ap is Entry ( (42, \"one\"), Empty ))\n",
    );
    for bad in [
        "(Empty (Int, String)) = (Empty (String, Int))",
        "xs : List (Int, Int) is Entry ((42, false), Empty)\nxs",
        "xs : List (Int, String) is Entry ((\"x\", 42), Empty)\nxs",
        "xs : List (String, Int) is Empty (String, String)\nxs",
        "xs : List (Int, Int) is Empty\nxs reverse",
        "xs : List (Int, String) is Empty\nxs append (1, 2)",
        "xs : List (Int,) is Empty\n42",
        "xs : List (Int String) is Empty\n42",
        "xs : List (Int, String,) is Empty\n42",
        "f is fn (xs : List (String, Int)) -> List (Int, String)\n  xs\n42",
    ] {
        let result = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty(), "{bad}");
    }
}

// TOPAL-COMPILER-RECORD-BOUNDARY-001, TOPAL-COMPILER-TUPLE-PARAMETER-001,
// TOPAL-COMPILER-CONTAINER-PACKAGED-FIELD-001 and TOPAL-COMPILER-ANONYMOUS-PRODUCT-001.
fn list_boundaries(compiler: &Path, application: &Path) {
    optional_entries(compiler, application);
    for (source, item, expected) in [
        (
            include_str!("../../../../examples/language/list-boolean-values.t"),
            "ptr",
            "(true, false, true, true, 2, true, true, true, false, Entry ( true, Entry ( false, Empty ) ))\n",
        ),
        (
            include_str!("../../../../examples/language/list-string-values.t"),
            "ptr",
            "(\"Top\", \"al\", true, true, 2, true, \"package\", \"Top\", \"record\", Entry ( \"Top\", Entry ( \"al\", Empty ) ))\n",
        ),
        (
            include_str!("../../../../examples/language/list-unit-values.t"),
            "ptr",
            "((), (), true, true, 3, true, (), (), (), Entry ( (), Entry ( (), Entry ( (), Empty ) ) ))\n",
        ),
        (
            include_str!("../../../../examples/language/list-completed-values.t"),
            "i8",
            "(Completed, Completed, true, true, 3, true, Completed, Completed, Completed, Entry ( Completed, Entry ( Completed, Entry ( Completed, Empty ) ) ))\n",
        ),
        (
            include_str!("../../../../examples/language/list-effect-values.t"),
            "i8",
            "(Effects (), Effects (), true, true, 2, true, Effects (), Effects (), Effects (), Entry ( Effects (), Entry ( Effects (), Empty ) ))\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
        let ir = translate(compiler, source);
        let record = format!("{{ptr, {item}, i32, i32}}");
        assert!(ir.contains(&format!(
            "define internal fastcc {record} @f.return-record({record} %arg)"
        )));
        assert!(ir.contains(&format!(
            "define internal fastcc {item} @f.apply-package(ptr %x.candidate, {item} %x.fallback)"
        )));
        assert_eq!(
            ir.matches(&format!("call fastcc {record} @f.return-record("))
                .count(),
            1
        );
        assert!(ir.contains(&format!("call fastcc {{ptr,{item}}} @f.return-pair(")));
    }
}

// TOPAL-COMPILER-LIST-OPTIONAL-INT-CORE-001 and
// TOPAL-COMPILER-LIST-OPTIONAL-STRING-CORE-001. A present entry
// containing None has a null head. The node itself is still present.
fn optional_entries(compiler: &Path, application: &Path) {
    for (source, element, expected) in [
        (
            include_str!("../../../../examples/language/list-optional-int-values.t"),
            "i",
            "(Some 1, None, true, true, true, 3, true, Some 7, Some 1, Some 8, Entry ( Some 1, Entry ( None, Entry ( Some -2, Empty ) ) ))\n",
        ),
        (
            include_str!("../../../../examples/language/list-optional-string-values.t"),
            "s",
            "(Some \"first\", None, true, true, true, 3, true, Some \"fallback\", Some \"first\", Some \"record\", Entry ( Some \"first\", Entry ( None, Entry ( Some \"世界\", Empty ) ) ))\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
        let ir = translate(compiler, source);
        assert!(ir.contains("call fastcc {ptr,ptr} @f.return-pair({ptr,ptr}"));
        assert!(ir.contains("call fastcc {ptr, ptr, i32, i32} @f.return-record("));
        assert!(ir.contains("call fastcc ptr @f.apply-package(ptr "));
        assert_eq!(ir.matches("call i1 @optional.entries.equal(").count(), 3);
        assert!(ir.contains("call i1 @optional.equal(ptr %x, ptr %y, i1 false)"));
        assert!(ir.contains(&format!("ptr @optional.{element}.text)")));
        assert_eq!(ir.matches("define internal ptr @optional.").count(), 1);
    }
    let distinct = r#"use language (version is v0.1)
a : List Optional String is Entry (None String, Entry (Some "世界", Empty))
b : List Optional String is Entry (None String, Entry (Some "世外", Empty))
none : List Optional Int is Entry (None Int, Empty)
zero : List Optional Int is Entry (Some 0, Empty)
blank : List Optional String is Entry (Some "", Empty)
(a = b, none = zero, none = (Empty Optional Int), entry-count none, blank, zero, none)"#;
    check_closed(
        compiler,
        application,
        distinct,
        "(false, false, false, 1, Entry ( Some \"\", Empty ), Entry ( Some 0, Empty ), Entry ( None, Empty ))\n",
    );
    for bad in [
        "xs : List Optional Int is Entry (None String, Empty)\nxs",
        "xs : List Optional String is Entry (Some 1, Empty)\nxs",
        "xs : List Optional String is Entry (\"\", Empty)\nxs",
        "xs : List Optional is Empty\nxs",
        "xs : List Optional Int is Entry (Some 1, Empty Int)\nxs",
        "(Empty Optional Int) = (Empty Optional String)",
        "(Empty Optional Int) = (None (List Int))",
        "f is fn (xs : List Optional Int) -> List Optional String\n  xs\n42",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-RECORD-BOUNDARY-001. The parameter, result, literal
// and canonical field sequences all differ. All values use pointers,
// so checking the machine signature alone would miss a type mismatch.
fn record_boundaries(compiler: &Path, application: &Path) {
    let source = include_str!("../../tests/fixtures/record-boundaries.t");
    check_closed(
        compiler,
        application,
        source,
        "(z is Entry ( \"Ada\", Empty ), aa is Some 42, a is false)\n",
    );
    let ir = translate(compiler, source);
    let shape = "{ptr, ptr, ptr, i32, i32, i32}";
    assert!(ir.contains(&format!(
        "define internal fastcc {shape} @f.retain({shape} %arg)"
    )));
    assert!(ir.contains(&format!("ret {shape} %arg")));
    assert!(ir.contains("ret ptr %arg.field.0"));
    let main = ir.split_once("@f..answer(ptr %input) {").unwrap().1;
    assert_eq!(main.matches("call ptr @f.names(").count(), 1);
    assert_eq!(main.matches("call ptr @f.flag(").count(), 1);
    assert!(main.find("@f.names(").unwrap() < main.find("@f.flag(").unwrap());
    assert_eq!(
        main.matches(&format!("call fastcc {shape} @f.retain("))
            .count(),
        2
    );
    for (index, position) in [(2, 3), (1, 4), (0, 5)] {
        assert_eq!(
            main.matches(&format!(".value, i32 {index}, {position}\n"))
                .count(),
            3
        );
    }
    for bad in [
        source.replace("z is names ()", "q is names ()"),
        source.replace("z is names ()", "z is Empty Boolean"),
        source.replace("aa is Some 42", "aa is Some true"),
        source.replace("aa is Some 42, ", ""),
        source.replace("a is flag ()", "a is true, a is flag ()"),
        source.replace("a is flag ()", "b is true, a is flag ()"),
        source.replace(
            "-> Record (aa : Optional Int",
            "-> Record (aa : Optional Boolean",
        ),
        source.replace("-> Record (aa", "-> Record (a"),
        source.replace("  item a", "  item missing"),
        source.replace("  item\n", "  missing\n"),
        source.replace("retain updated", "retain updated a"),
        source.replace("retain updated", "retain selected"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

fn row_cases(compiler: &Path, application: &Path) {
    nested_numbers(compiler, application);
    flat_rows(compiler, application);
    selected_rows(compiler, application);
    second_operand(compiler, application);
    sum_rows(compiler, application);
    nested_reports(compiler, application);
}

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    structured_packages(&compiler, &work.0.join("application"));
    packaged_containers(&compiler, &work.0.join("application"));
    compound_packages(&compiler, &work.0.join("application"));
    packaged_snapshots(&compiler, &work.0.join("application"));
    packaged_functions(&compiler, &work.0.join("application"));
    symbolic_values(&compiler, &work.0.join("application"));
    row_cases(&compiler, &work.0.join("application"));
    fundamental(&compiler, &work.0.join("application"));
    repeated_symbols(&compiler, &work.0.join("application"));
    repeated_aggregates(&compiler, &work.0.join("application"));
    repeated_nested(&compiler, &work.0.join("application"));
    repeated_captures(&compiler, &work.0.join("application"));
}

// TOPAL-COMPILER-COMPOUND-PACKAGED-OPERAND-001 and
// TOPAL-COMPILER-SUM-PACKAGED-FIELD-001.
fn compound_packages(compiler: &Path, application: &Path) {
    let source =
        include_str!("../../../../examples/language/compound-packaged-function-operands.t");
    let sums = include_str!("../../../../examples/language/sum-packaged-function-fields.t");
    check_closed(compiler, application, source, "(42, 42, 42, 42, 42)\n");
    check_closed(compiler, application, sums, "(42, 42, 42, 42)\n");
    let ir = translate(compiler, source);
    let main = ir.split_once("@f..answer(ptr %input) {").unwrap().1;
    let first = main.split_once("call fastcc ptr @f.combine(").unwrap().0;
    let left = first.find("call ptr @f.left-value(").unwrap();
    let right = first.find("call ptr @f.right-value(").unwrap();
    let default = first
        .find("call fastcc ptr @.default.combine.right-offset(")
        .unwrap();
    assert!(left < right && right < default);
    assert_eq!(main.matches("call ptr @f.left-value(").count(), 1);
    assert_eq!(main.matches("call ptr @f.right-value(").count(), 1);
    assert_eq!(main.matches("call fastcc ptr @f.combine(").count(), 3);
    assert!(ir.contains("define internal fastcc ptr @f.combine(ptr %x.left, ptr %x.left-offset, ptr %x.right, ptr %x.right-offset)"));
    let ir = translate(compiler, sums);
    assert!(
        ir.contains("define internal fastcc ptr @f.score({i32,ptr} %x.message, ptr %x.fallback)")
    );
    assert!(ir.contains("call fastcc {i32,ptr} @.default.score.message()"));
    for bad in [
        source.replace("left-offset is 1", "right-offset is 1"),
        source.replace("right-offset is 1", "left-offset is 1"),
        source.replace("right-offset : Int", "left : Int"),
        source.replace("(20, 1) combine", "(20) combine"),
        source.replace("20 shift", "false shift"),
        source.replace("amount is 21", "offset is 21"),
        source.replace("amount is 21", "amount is 21, base is 1"),
        sums.replace("default Stop", "default 42"),
        sums.replace("message is make-message ()", "message is 42"),
    ] {
        let result = run(compiler, bad.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
    }
}

// TOPAL-COMPILER-SCOPE-PACKAGED-FIELD-001.
fn packaged_snapshots(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/scope-packaged-fields.t");
    check_closed(
        compiler,
        application,
        source,
        "((42, 42), (42, 42), (42, 42))\n",
    );
    let later = source.replace("make-value is", "later is 7\nmake-value is");
    check_closed(
        compiler,
        application,
        &later,
        "((42, 42), (42, 42), (42, 42))\n",
    );
    let ir = translate(compiler, &later);
    assert_eq!(
        ir.matches(".observe(i32 %x.scope, ptr %root.answer, ptr %x.value)")
            .count(),
        2
    );
    assert!(ir.contains(
        ".observe-default(i32 %x.scope, ptr %root.answer, ptr %root.later, ptr %x.value)"
    ));
    assert_eq!(ir.matches("call ptr @f.make-value(").count(), 2);
    let positional = source.replace(
        "observe (value is make-value (), scope is api)",
        "observe (api, make-value ())",
    );
    check_closed(
        compiler,
        application,
        &positional,
        "((42, 42), (42, 42), (42, 42))\n",
    );
    let qualified = source.replace("scope answer", "scope increment 41");
    check_closed(
        compiler,
        application,
        &qualified,
        "((42, 42), (42, 42), (42, 42))\n",
    );
    for bad in [
        later.replace("scope answer", "scope later"),
        qualified.replace("scope increment 41", "scope make-value ()"),
        source.replace("scope is api", "scope is 0"),
        source.replace("Scope default root", "Scope default api"),
        source.replace("Scope default root", "Scope"),
        source.replace("scope answer", "answer"),
        source.replace("scope answer", "scope unknown"),
        source.replace("(\n  observe (value", "illegal is fn () -> (Int, Int)\n  observe (scope is root, value is 41)\n(\n  observe (value"),
    ] {
        let result = run(compiler, bad.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
    }
}

// TOPAL-COMPILER-FUNCTION-PACKAGED-FIELD-001.
fn packaged_functions(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/function-packaged-fields.t");
    check_closed(compiler, application, source, "(42, 42, 42, 42)\n");
    let ir = translate(compiler, source);
    assert_eq!(ir.matches("call fastcc i32 @f.make-operation(").count(), 1);
    assert!(ir.contains(".apply-captured(i32 %x.operation, ptr %x.offset, ptr %x.value)"));
    for bad in [
        source.replace("default +", "default 0"),
        source.replace("operation is make-operation ()", "operation is 0"),
        source.replace("operation is add-offset", "operation is +"),
        source.replace("operation (value, 2)", "operation value"),
    ] {
        let result = run(compiler, bad.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
    }
}

// TOPAL-COMPILER-SYMBOLIC-CALLABLE-EXPANDED-001.
fn symbolic_values(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/expanded-callable-values.t");
    check_closed(
        compiler,
        application,
        source,
        "(true, true, true, true, true, true, 42, Rational ( 3, 4 ), (3, 2), 3, 1024, 0 .. 3, 0 <.. 3, 0 ..= 3, 0 <..= 3, 42)\n",
    );
    for bad in [
        source.replace("divide (6, 8)", "divide (6, 0)"),
        source.replace("modulo (-17, 5)", "modulo (-17, 0)"),
        source.replace("power (2, 10)", "power (2, -1)"),
        source.replace("open (0, 3)", "open (false, true)"),
        source.replace("multiply (6, 7)", "multiply 6"),
    ] {
        let result = run(compiler, bad.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
    }
}

// TOPAL-COLLECTION-FOLD-001, TOPAL-COMPILER-LIST-NESTED-INT-001,
// TOPAL-COMPILER-SUM-001.
fn nested_numbers(compiler: &Path, application: &Path) {
    let base = format!(
        "{HEADER}a : List Int is Entry (7, Empty)\nb : List Int is Entry (8, Empty)\nr : List List Int is Empty\n"
    );
    check_closed(compiler, application, &format!("{base}r"), "Empty\n");
    let values = format!(
        "{base}same : List Int is Entry (7, Empty)\nxs is r append a\nys is r append same\nzs is r append b\n(entry-count xs, xs = ys, xs = zs, xs = r, xs)"
    );
    check_closed(
        compiler,
        application,
        &values,
        "(1, true, false, false, Entry ( Entry ( 7, Empty ), Empty ))\n",
    );
    let source = include_str!("../../../../examples/language/nested-list-sum-fold.t");
    let values = "Entry ( -3, Entry ( 0, Entry ( 7, Empty ) ) )";
    let group = "Entry ( Entry ( 7, Empty ), Empty )";
    let expected = format!(
        "(Collecting Empty, Collecting {values}, Stopped {values}, Stopped Empty, (2, {values}), Entry ( {group}, Empty ), Group {group})\n"
    );
    check_closed(compiler, application, source, &expected);
    let ir = translate(compiler, source);
    assert!(ir.contains("phi {i32,ptr,ptr}"));
    assert!(ir.contains("call ptr @levels.vvv.text("));
    for bad in [
        source.replace("Group : List List Nat", "Group : List List Int"),
        source.replace("row : List Nat", "row : List Int"),
        source.replace("Group current", "Group groups"),
        source.replace("(count, values), row", "(count, count), row"),
        source.replace("(count, values), row", "(count, values), values"),
        source.replace("(count, values), row", "(count, values, extra), row"),
        source.replace("(count, values), row", "(count), row"),
        source.replace("Entry (7, Empty)", "Entry (-7, Empty)"),
    ] {
        let result = run(compiler, bad.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
    }
}

// TOPAL-TYPE-PRODUCT-001, TOPAL-TYPE-OPTIONAL-BOUNDARY-001,
// TOPAL-COLLECTION-FOLD-001 and TOPAL-COMPILER-TUPLE-PARAMETER-001.
fn flat_rows(compiler: &Path, application: &Path) {
    let tables = include_str!("../../../../examples/language/optional-row-tables.t");
    let group = "Some Entry ( (2, 3, 4), Entry ( (7, 8, 9), Empty ) )";
    let rows =
        format!("Entry ( (0, None), Entry ( (1, Some Empty), Entry ( (2, {group}), Empty ) ) )");
    check_closed(
        compiler,
        application,
        tables,
        &format!("({rows}, Some (0, None), None, Some 9)\n"),
    );
    let coordinates = include_str!("../../../../examples/language/optional-row-coordinates.t");
    let point = "Some (-2, 0, 18446744073709551616)";
    check_closed(
        compiler,
        application,
        coordinates,
        &format!(
            "(Some (3, {point}), Some (4, None), None, {point}, None, None, Some (3, {point}))\n"
        ),
    );
    let samples = include_str!("../../../../examples/language/optional-row-samples.t");
    let data = "Entry ( -2, Entry ( 18446744073709551616, Empty ) )";
    let sample = format!("Some (7, 2, {data})");
    check_closed(
        compiler,
        application,
        samples,
        &format!(
            "({sample}, Some {data}, Some Empty, None, Some (3, {sample}), Some (8, 1, Entry ( 5, Empty )))\n"
        ),
    );
    for bad in [
        coordinates.replace("reading (4, missing)", "reading (4, absent)"),
        samples.replace("measurements missing", "measurements (numbered none)"),
    ] {
        let result = run(compiler, bad.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
    }
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/optional-list-row-fold.t"),
        "(Some Empty, Some Entry ( 44, Entry ( 8, Entry ( 44, Empty ) ) ), None)\n",
    );
    check_closed(
        compiler,
        application,
        &format!("{HEADER}xs : List (Int, String, Int) is Empty\nxs append (5, \"x\", 7)"),
        "Entry ( (5, \"x\", 7), Empty )\n",
    );
    for bad in [
        "xs : List (Int, String, Int,) is Empty\n42",
        "xs : List (Int) is Empty\n42",
        "xs : List (Int, List (Int, String, Int) is Empty\n42",
        "xs : List (Int, String, Int) is Empty\nxs append (1, 2, \"three\")",
        "xs : List (Int, String, Int) is Empty\nxs = xs",
        "x : Optional (Int, Int, Int) is Some (1, 2, 3)\nx = x",
    ] {
        let result = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty(), "{bad}");
    }
}

// TOPAL-LIST-CONTAINS-ENTRY-001, TOPAL-COLLECTION-SELECT-001,
// TOPAL-COLLECTION-FOLD-001.
fn selected_rows(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/optional-row-fields.t");
    let good = "(3, None, Some (0, Some 0, Some Empty))";
    let failed = "(4, Some \"missing\", None)";
    let kept = format!("Entry ( {good}, Empty )");
    let rows = format!("Entry ( {good}, Entry ( {failed}, Empty ) )");
    check_closed(
        compiler,
        application,
        source,
        &format!("(true, {kept}, {rows})\n"),
    );
    let product = include_str!("../../../../examples/language/list-product-values.t");
    let first = "(1, \"one\", None, true)";
    let last = "(3, \"three\", Some 0, true)";
    let expected = format!(
        "(None, Some {first}, Some {last}, (2, 4), 3, 2, true, false, Entry ( {last}, Empty ), Entry ( {first}, Empty ), 13, -1)\n"
    );
    check_closed(compiler, application, product, &expected);
    for bad in [
        source.replace("present value", "value"),
        source.replace("(id, error, value)", "(id, id, value)"),
        source.replace("contains-entry flag", "contains-entry reading"),
        product.replace("score, include) } include", "score) } true"),
        product.replace("contains-entry (3,", "contains-entry (false,"),
    ] {
        let result = run(compiler, bad.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
    }
}

// TOPAL-COMPILER-TUPLE-PARAMETER-001, TOPAL-LIST-APPEND-001.
fn second_operand(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}xs : List (Int, String) is Empty\nys is xs append (1, \"x\")\n(ys append (2, \"y\"), ys, xs)"
        ),
        "(Entry ( (1, \"x\"), Entry ( (2, \"y\"), Empty ) ), Entry ( (1, \"x\"), Empty ), Empty)\n",
    );
    let source = include_str!("../../../../examples/language/optional-tables.t");
    let pair = "Entry ( (7, 1), Empty )";
    let name = "Entry ( 7, Empty )";
    let rows = format!("Entry ( (7, -1, {name}), Empty )");
    let labels = format!("Entry ( (7, {name}, Empty), Empty )");
    check_closed(
        compiler,
        application,
        source,
        &format!(
            "(None, Some (0, Empty, Empty, Empty), Some (3, {pair}, {rows}, {labels}), -1, 0, 1)\n"
        ),
    );
    for bad in [
        source.replace("report (3, tables 7)", "report (3, 7)"),
        source.replace("edges append (key, 1)", "edges append (1, false)"),
        source.replace("fn (id : Int, (edges", "fn (id : Int, (id"),
        source.replace("edges, rows, labels)", "edges, labels, rows)"),
    ] {
        let result = run(compiler, bad.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
    }
}

// TOPAL-COMPILER-SUM-001, TOPAL-COMPILER-SUM-EQUALITY-001,
// TOPAL-COLLECTION-FOLD-001.
fn sum_rows(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/list-product-sum-fold.t");
    let values = "Entry ( -3, Entry ( 9, Empty ) )";
    let longer = "Entry ( -3, Entry ( 9, Entry ( 7, Empty ) ) )";
    let chosen = format!("Selected (2, {values}, Some 0)");
    check_closed(
        compiler,
        application,
        source,
        &format!("(Unset, Unset, {chosen}, {chosen}, Selected (3, {longer}, Some 11))\n"),
    );
    let (prefix, _) = source.split_once("(pick empty,").unwrap();
    check_closed(
        compiler,
        application,
        &format!(
            "{prefix}((pick first) = (pick empty), (pick second) = (pick all), (pick all) = last)\n"
        ),
        "(true, true, false)\n",
    );
    for bad in [
        source.replace("score : Optional Int))", "score : Optional String))"),
        source.replace("Selected (id, items, score)", "Selected (id, items, id)"),
        source.replace("(id : Int, values :", "(id : Int, id :"),
    ] {
        let result = run(compiler, bad.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
    }
}

// TOPAL-COLLECTION-FOLD-001, TOPAL-LIST-CONTAINS-ENTRY-001,
// TOPAL-TYPE-PRODUCT-001.
fn nested_reports(compiler: &Path, application: &Path) {
    let optional = format!("{HEADER}points : List (Int, Optional (Int, Int, Int)) is Empty
missing : Optional (Int, Int, Int) is None
with-point is points append (2, Some (0, 0, 0))
without is points append (2, missing)
same is Some (0, 0, 0)
other is Some (0, 0, 1)
(with-point contains-entry (2, same), with-point contains-entry (2, other), with-point contains-entry (2, missing), without contains-entry (2, missing), without contains-entry (2, same))
");
    check_closed(
        compiler,
        application,
        &optional,
        "(true, false, false, true, false)\n",
    );
    let source = include_str!("../../../../examples/language/nested-row-reports.t");
    let values = "Entry ( 7, Empty )";
    let good = format!("(5, (None, Entry ( (1, 2, {values}), Empty )))");
    let bad = "(8, (Some (3, \"missing\"), Empty))";
    let index = "Entry ( (5, 1), Entry ( (8, 0), Empty ) )";
    let items = format!("Entry ( {good}, Entry ( {bad}, Empty ) )");
    let flags = "(true, false, false, false, true)";
    let expected =
        format!("(Some (Some Empty, Empty), Some (Some {index}, {items}), Some {good}, {flags})\n");
    check_closed(compiler, application, source, &expected);
    for invalid in [
        source.replace("(error, rows)", "(id, rows)"),
        source.replace("(error, rows)", "(error, rows, extra)"),
        source.replace("(error, rows)", "(rows)"),
        source.replace("(5, good)", "(5, measurements)"),
        source.replace("(no-error, matching)", "(no-error, again)"),
    ] {
        let result = run(compiler, invalid.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{invalid}");
        assert!(result.stdout.is_empty());
    }
}

// TOPAL-COMPILER-FUNDAMENTAL-CONTAINERS-001, TOPAL-ARRAY-GET-CHECKED-001,
// TOPAL-BAG-MULTIPLICITY-001 and TOPAL-MAP-COLLECT-001.
fn fundamental(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/fundamental-containers.t");
    let values = "Array (2, 1, 2), Set (2, 1), Bag ((2, 2), (1, 1))";
    let scores = "Map ((\"Ada\", 11), (\"Lin\", 8))";
    let summary = "3, 2, 3, 2, false, Some 1, None, true, 2, 0, Some 11, None";
    let expected = format!("({values}, {scores}, {summary})\n");
    check_closed(compiler, application, source, &expected);
    check_closed(
        compiler,
        application,
        &source.replace("keep-last", "keep-first"),
        &expected.replace("11", "10"),
    );
    let duplicate = source.replace("keep-last", "reject");
    let result = run(compiler, duplicate.as_bytes());
    assert_eq!(result.status.code(), Some(65));
    assert!(result.stdout.is_empty());
    let message = String::from_utf8(result.stderr).unwrap();
    assert!(message.contains("E-MAP-KEY-COLLISION"), "{message}");
    let unique = duplicate.replace("(\"Ada\", 11)", "(\"Bea\", 11)");
    let more = "Map ((\"Ada\", 10), (\"Lin\", 8), (\"Bea\", 11))";
    check_closed(
        compiler,
        application,
        &unique,
        &format!(
            "({values}, {more}, 3, 2, 3, 3, false, Some 1, None, true, 2, 0, Some 10, None)\n"
        ),
    );
    for bad in [
        source.replace("keep-last", "nothing"),
        source.replace("array, 9", "array, -1"),
        source.replace("members, 2", "occurrences, 2"),
        source.replace("scores, \"Ada\"", "scores, 42"),
        source.replace("collect-map pairs", "collect-map values"),
    ] {
        let result = run(compiler, bad.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
    }
    let empty = format!(
        "{HEADER}xs : List Int is Empty\npairs : List (String, Int) is Empty\n\
         items is xs collect Array\nscores is collect-map pairs resolving reject\n\
         bag is collect-bag xs\n(entry-count items, empty? scores, empty? bag, \
         array-at? (items, 0), bag-multiplicity (bag, 0), map-lookup (scores, \"\"))"
    );
    check_closed(
        compiler,
        application,
        &empty,
        "(0, true, true, None, 0, None)\n",
    );
    let big = "18446744073709551616";
    let wide = format!(
        "{HEADER}xs : List Int is Entry ( {big}, Entry ( {big}, Empty ) )\n\
         items is xs collect Array\nbag is collect-bag xs\n\
         (array-at? (items, {big}), bag-multiplicity (bag, {big}), xs)"
    );
    check_closed(
        compiler,
        application,
        &wide,
        &format!("(None, 2, Entry ( {big}, Entry ( {big}, Empty ) ))\n"),
    );
    collection_packages(compiler, application);
}

// TOPAL-COMPILER-COLLECTION-PACKAGED-FIELD-001.
fn collection_packages(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/collection-packaged-fields.t");
    let group =
        "(Array (2, 1, 2), Set (2, 1), Bag ((2, 2), (1, 1)), Map ((\"Ada\", 11), (\"Lin\", 8)))";
    check_closed(
        compiler,
        application,
        source,
        &format!("({group}, {group})\n"),
    );
    let ir = translate(compiler, source);
    let mut previous = 0;
    for name in ["make-map", "make-bag", "make-set", "make-array"] {
        let call = format!("call ptr @f.{name}(");
        assert_eq!(ir.matches(&call).count(), 2, "{name}");
        let at = ir.find(&call).unwrap();
        assert!(at > previous);
        previous = at;
    }
    assert!(
        ir.contains("@f.retain(ptr %x.array, ptr %x.members, ptr %x.occurrences, ptr %x.scores)")
    );
    for bad in [
        source.replace("Array (3, Int)", "Array (4, Int)"),
        source.replace("Array (3, Int)", "Array (-3, Int)"),
        source.replace("Set Int", "Set String"),
        source.replace("Map (String, Int)", "Map (Int, Int)"),
        source.replace("members is make-set", "members is make-bag"),
    ] {
        let result = run(compiler, bad.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
    }
}

// TOPAL-COMPILER-CONTAINER-PACKAGED-FIELD-001.
fn packaged_containers(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/container-packaged-fields.t");
    check_closed(
        compiler,
        application,
        source,
        concat!(
            "((Entry ( 20, Entry ( 22, Empty ) ), Some 42, 42, 40 ..= 42), ",
            "(Entry ( 20, Entry ( 22, Empty ) ), None, 42, 40 ..= 42))\n"
        ),
    );
    let ir = translate(compiler, source);
    let main = ir.split_once("@f..answer(ptr %input) {").unwrap().1;
    let first = main.split_once("call fastcc ptr @f.retain(").unwrap().0;
    let mut before = 0;
    for name in ["make-span", "make-outcome", "make-maybe", "make-values"] {
        let call = format!("call ptr @f.{name}(");
        assert_eq!(first.matches(&call).count(), 1);
        let at = first.find(&call).unwrap();
        assert!(at > before);
        before = at;
    }
    assert_eq!(
        main.matches("call fastcc ptr @.default.retain.maybe()")
            .count(),
        1
    );
    assert_eq!(main.matches("call fastcc ptr @f.retain(").count(), 2);
    let (_, second) = main.split_once("call fastcc ptr @f.retain(").unwrap();
    let explicit = second.find("call ptr @f.make-values(").unwrap();
    let default = second
        .find("call fastcc ptr @.default.retain.maybe()")
        .unwrap();
    let invoke = second.find("call fastcc ptr @f.retain(").unwrap();
    assert!(explicit < default && default < invoke);
    assert!(ir.contains("define internal fastcc ptr @f.retain(ptr %x.values, ptr %x.maybe, ptr %x.outcome, ptr %x.span)"));
    let wide = format!(
        "{HEADER}group is fn (x : Int) -> (Int, Boolean, String)\n  (x, true, \"ok\")\n(group 4, group 2)"
    );
    check_closed(
        compiler,
        application,
        &wide,
        "((4, true, \"ok\"), (2, true, \"ok\"))\n",
    );
    for invalid in [
        source.replace("span is make-span ()", "span is 42"),
        source.replace("outcome is make-outcome ()", "outcome is make-maybe ()"),
        source.replace("maybe is make-maybe ()", "maybe is make-outcome ()"),
        source.replace("default None Int", "default None Boolean"),
        source.replace("span : Range Int", "span : Range Rational"),
        source.replace("values is make-values ()", "values is make-outcome ()"),
        source.replace("outcome : Result (Int,", "outcome : Result (Rational,"),
        source.replace("span : Range Int", "span : Range String"),
        source.replace("span : Range Int", "span : Range Int default 42"),
        source.replace(
            "ArithmeticErrorCode), span :",
            "ArithmeticErrorCode) default 42, span :",
        ),
        wide.replace("group 2", "group true"),
    ] {
        let output = run(compiler, invalid.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{invalid}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-PACKAGED-OPERAND-001,
// TOPAL-COMPILER-PACKAGED-ASSOCIATION-ORDER-001 and
// TOPAL-COMPILER-CONTAINER-PACKAGED-FIELD-001.
fn packages(compiler: &Path, application: &Path) {
    let short = include_str!("../../../../examples/language/packaged-function-operand.t");
    check_closed(compiler, application, short, "42\n");
    let order = include_str!("../../../../examples/language/packaged-function-association-order.t");
    check_closed(compiler, application, order, "(42, 42, 42)\n");
    let ir = translate(compiler, order);
    assert!(ir.contains(
        "define internal fastcc ptr @f.combine(ptr %x.left, ptr %x.offset, ptr %x.right)"
    ));
    let main = ir.split_once("@f..answer(ptr %input) {").unwrap().1;
    assert!(main.starts_with(concat!(
        "\n%r0=call ptr @f.right-value(ptr @unit)\n",
        "%r1=call ptr @f.left-value(ptr @unit)\n",
        "%default.2 = call fastcc ptr @.default.combine.offset()\n",
        "%r3 = call fastcc ptr @f.combine(ptr %r1, ptr %default.2, ptr %r0)\n",
    )));
    for symbol in [
        "@f.right-value(",
        "@f.left-value(",
        "@.default.combine.offset(",
    ] {
        assert_eq!(main.matches(symbol).count(), 1);
    }
    assert_eq!(main.matches("call fastcc ptr @f.combine(").count(), 3);
    let defaults = format!("{HEADER}read is fn ((xs : List Int default Empty Int, n : Int, y : Optional Int default None Int)) -> Int
  n + (entry-count xs)
read (n is 42)");
    check_closed(compiler, application, &defaults, "42\n");
    let ir = translate(compiler, &defaults);
    let main = ir.split_once("@f..answer(ptr %input) {").unwrap().1;
    let (_, after_first) = main
        .split_once("call fastcc ptr @.default.read.xs()")
        .unwrap();
    let (_, after_second) = after_first
        .split_once("call fastcc ptr @.default.read.y()")
        .unwrap();
    assert!(after_second.contains("call fastcc ptr @f.read("));
    for bad in [
        short.replace("value is 40", "other is 40"),
        short.replace("value is 40", "value is 40, value is 1"),
        short.replace("value is 40", "fallback is 1"),
        short.replace("value is 40", "value is true"),
        short.replace("value is 40", "value is 1, 2"),
        short.replace("value is 40", "40"),
        short.replace("value is 40", "1, 2, 3"),
        short
            .replace("default 2", "default value")
            .replace("sum (value is 40)", "42"),
        short
            .replace("default 2", "default true")
            .replace("sum (value is 40)", "42"),
        short.replace("fallback : Int", "value : Int"),
        defaults.replace("None Int", "None Boolean"),
        defaults.replace("n is 42", "xs is Empty Boolean, n is 42"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-TUPLE-PARAMETER-001, TOPAL-COMPILER-TUPLE-RESULT-001,
// TOPAL-COMPILER-ANONYMOUS-PRODUCT-001 and TOPAL-LIST-UNCONS-001.
fn tuple_containers(compiler: &Path, application: &Path) {
    let source = include_str!("../../tests/fixtures/tuple-containers.t");
    check_closed(
        compiler,
        application,
        source,
        "(true, (Some true, Entry ( \"Ada\", Empty )), (3, Empty), (1, Entry ( 2, Empty )))\n",
    );
    let ir = translate(compiler, source);
    for name in ["retain", "carry"] {
        assert!(ir.contains(&format!(
            "define internal fastcc {{ptr,ptr}} @f.{name}({{ptr,ptr}} %arg)"
        )));
        assert_eq!(
            ir.matches(&format!("call fastcc {{ptr,ptr}} @f.{name}("))
                .count(),
            1
        );
    }
    assert!(ir.contains("ptr %x.items, ptr %x.fallback)"));
    assert!(ir.contains("%entry.pair.pair = call ptr @left("));
    for bad in [
        source.replace("retain (flags, false)", "retain (flags, 1)"),
        source.replace("apply pair", "apply (false, flags)"),
        source.replace("carry (Some true", "carry (Some 1"),
        source.replace("List Boolean, Boolean", "List Unknown, Boolean"),
        source.replace("Optional Boolean, List", "Optional Boolean List"),
        source
            .replace("choose (items, fallback)", "choose (items, missing)")
            .replace("apply pair", "true"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-RECORD-001, TOPAL-COMPILER-RECONSTRUCT-001.
fn records(compiler: &Path, application: &Path) {
    classified_fields(compiler, application);
    container_fields(compiler, application);
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/record-reconstruction.t"),
        "(36, \"Ada\", 37)\n",
    );
    check_closed(
        compiler,
        application,
        include_str!("../../tests/fixtures/record-display.t"),
        "(z is \"new\", a is false, index is 42)\n",
    );
    let order = include_str!("../../tests/fixtures/record-order.t");
    check_closed(
        compiler,
        application,
        order,
        "(41, 42, \"label!\", \"label\", true, false, 42)\n",
    );
    let ir = translate(compiler, order);
    let mut previous = 0;
    for name in ["initial", "suffix", "increment"] {
        let call = format!("call ptr @f.{name}(");
        assert_eq!(ir.matches(&call).count(), 1);
        let next = ir.find(&call).unwrap();
        assert!(next > previous);
        previous = next;
    }
    let prefix = format!("{HEADER}base is (z is 41, a is true)\n");
    check_closed(
        compiler,
        application,
        &format!("{prefix}(base, 1)"),
        "((z is 41, a is true), 1)\n",
    );
    // Field selection groups before ordinary application (docs/syntax.md).
    // The reference interpreter currently needs the explicit parentheses.
    let apply =
        format!("{HEADER}next is fn (n : Int) -> Int\n  n + 1\nbase is (z is 41, a is true)\n");
    for form in ["next base z", "next (base z)"] {
        check_closed(compiler, application, &format!("{apply}{form}"), "42\n");
    }
    let projected = format!("{prefix}changed is base with (z is 42)\nchanged z");
    check_closed(compiler, application, &projected, "42\n");
    let ir = translate(compiler, &projected);
    let body = ir
        .split_once("@f..answer(ptr %input) {")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    for op in [
        "@cons(",
        "@p(",
        "@reserve(",
        "alloca ",
        "insertvalue",
        "extractvalue",
    ] {
        assert!(!body.contains(op), "{body}");
    }
    for bad in [
        "base missing",
        "other is (a is 1, a is 2)\n0",
        "other is (a is 1, 2)\n0",
        "other is (a is 1,,)\n0",
        "other is (a is 1, b is a)\n0",
        "other is base with (a is false, a is true)\n0",
        "other is base with (a is 1)\n0",
        "other is base with (b is 1)\n0",
        "other is base with (1)\n0",
        "other is base with ()\n0",
        "other is missing with (z is 1)\n0",
        "n is 1\nother is n with (z is 2)\n0",
        "base a + 1",
        "(base, unknown)",
    ] {
        let output = run(compiler, format!("{prefix}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-SYN-GRAMMAR-001 and TOPAL-TYPE-PRODUCT-001. A checked field
// annotation does not change order, evaluation or representation.
fn classified_fields(compiler: &Path, application: &Path) {
    let mixed = include_str!("../../tests/fixtures/record-classifiers.t");
    check_closed(
        compiler,
        application,
        mixed,
        "(36, 36, \"Ada\", 37, true)\n",
    );
    let inferred = format!("{HEADER}sample is (age is 36)\nsample");
    let ir = translate(compiler, &inferred);
    for form in ["age is 36,", "age : Int is 36", "age : Int is 36,"] {
        let source = format!("{HEADER}sample is ({form})\nsample");
        assert_eq!(translate(compiler, &source), ir);
    }
    check_closed(compiler, application, &inferred, "(age is 36)\n");
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}p is (a : Unit is (), b : Completed is Completed, c : Effect is Effects ())\np"
        ),
        "(a is (), b is Completed, c is Effects ())\n",
    );
    for bad in [
        "age : Int is \"old\"",
        "name : String is 42",
        "flag : Boolean is 1",
        "age : Missing is 36",
        "age : is 36",
        "age : Int 36",
        "age : Int is 36, age is 37",
        "a is 36, b : Int is a",
        "age : Int is 36, 37",
        "age is 36, a : String is false",
    ] {
        let source = format!("{HEADER}ignored is ({bad})\n0");
        let output = run(compiler, source.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-TYPE-LIST-CONSTRUCT-001, TOPAL-TYPE-OPTIONAL-CONTEXT-001,
// TOPAL-COMPILER-RECORD-001 and TOPAL-COMPILER-RECONSTRUCT-001.
fn container_fields(compiler: &Path, application: &Path) {
    let inferred = include_str!("../../tests/fixtures/record-containers.t");
    let typed = inferred.replace(
        "(names is names, label is label, flags is flags, extra is extra)",
        "(names : List String is names, label : Optional String is label, flags : List Boolean is flags, extra : Optional Int is extra)",
    );
    assert_ne!(typed, inferred);
    assert!(
        translate(compiler, inferred) == translate(compiler, &typed),
        "field classifiers changed LLVM"
    );
    check_closed(
        compiler,
        application,
        inferred,
        "(Entry ( true, Empty ), Entry ( \"月\", Entry ( \"Ada\", Empty ) ), Some \"first\", Empty, None, Some 42)\n",
    );
    let base = format!(
        "{HEADER}base is (names : List String is Entry (\"月\", Empty), extra : Optional Int is None, flags : List Boolean is Empty, tag : Optional String is Some \"a\")\n"
    );
    check_closed(
        compiler,
        application,
        &format!(
            "{base}next is base with (tag is None, flags is Entry (false, Empty), extra is Some 42)\nnext"
        ),
        "(names is Entry ( \"月\", Empty ), extra is Some 42, flags is Entry ( false, Empty ), tag is None)\n",
    );
    for (ty, value, display) in [
        ("List Int", "Entry (43, Empty)", "Entry ( 43, Empty )"),
        ("List Unit", "Entry ((), Empty)", "Entry ( (), Empty )"),
        (
            "List Completed",
            "Entry (Completed, Empty)",
            "Entry ( Completed, Empty )",
        ),
        (
            "List Effect",
            "Entry (Effects (), Empty)",
            "Entry ( Effects (), Empty )",
        ),
        ("Optional Boolean", "Some false", "Some false"),
        ("Optional Unit", "Some ()", "Some ()"),
    ] {
        let source = format!("{HEADER}r is (field : {ty} is {value})\nr");
        check_closed(
            compiler,
            application,
            &source,
            &format!("(field is {display})\n"),
        );
    }
    for bad in [
        "(a is Empty)",
        "(a is None)",
        "(a : List is Empty)",
        "(a : List String extra is Empty)",
        "(a : List Boolean is Entry (1, Empty))",
        "(a : Optional String is Some true)",
        "(a : Optional Unit is None Boolean)",
        "(a : List Int is base flags)",
        "base with (extra is Empty)",
        "base with (extra is None Boolean)",
        "base with (flags is base names)",
        "base with (names is Entry (false, Empty))",
        "base with (absent is Empty)",
        "base with (extra : Optional Int is None)",
    ] {
        let output = run(compiler, format!("{base}ignored is {bad}\n0").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-ANONYMOUS-REPEATED-PATTERN-001, TOPAL-TYPE-MATCH-001.
fn repeated(compiler: &Path, application: &Path) {
    let source = include_str!("../../tests/fixtures/repeated-scalars.t");
    check_closed(
        compiler,
        application,
        source,
        "(\"é月!\", 42, false, (), Completed)\n",
    );
    check_closed(
        compiler,
        application,
        &format!("{HEADER}f is {{ x, x }} x\n1"),
        "1\n",
    );
    let ir = translate(compiler, source);
    assert_eq!(
        ir.matches("call fastcc {{ptr,ptr},{ptr,ptr}} @f.make-values(")
            .count(),
        1
    );
    let body = ir
        .split_once("(ptr %x.a, ptr %x.b, ptr %again.")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    let (guards, _) = body.split_once("call ptr @join(").unwrap();
    assert_eq!(guards.matches("call void @pattern_error(").count(), 2);
    assert!(
        guards.find("call i1 @equal(ptr %x.a,").unwrap()
            < guards.find("icmp eq ptr %x.b,").unwrap()
    );
    for bad in [
        "f is { x, x } x\nf (42, \"42\")",
        "f is { (x, (x, _)) } x\nf (Completed, (Effects (), 0))",
        "f is { (x, _), x } x\nf ((1, 2), true)",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
        assert!(output.stderr.is_empty());
    }
    for mismatch in [
        "f is { x, x } x\nf (1, 2)",
        "f is { (x, (x, x)) } x\nf (1, (1, 2))",
        "f is { (x, _), x } x\nf ((\"é\", true), \"e\u{301}\")",
        "f is { (x, x) } true\nf (true, false)",
    ] {
        let ir = translate(compiler, &format!("{HEADER}{mismatch}"));
        publish(&ir, application, Entry::Closed).unwrap();
        let output = run(application, b"");
        assert_eq!(output.status.code(), Some(65), "{mismatch}");
        assert!(output.stdout.is_empty());
        assert_eq!(
            output.stderr,
            b"error[E-ANONYMOUS-PATTERN-IDENTITY]: repeated pattern values differ\n"
        );
    }
}

// TOPAL-COMPILER-ANONYMOUS-REPEATED-PATTERN-001.
// Both tag arguments are observable, but the selected operator is static.
fn repeated_symbols(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/repeated-anonymous-patterns.t");
    check_closed(compiler, application, source, "(42, 20, 7, \"same\", 42)\n");
    let ir = translate(compiler, source);
    let matcher = ir
        .split_once("(i32 %x.operation, i32 %again.")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    let guard = matcher.find("icmp eq i32 %x.operation, %again.").unwrap();
    let fail = matcher.find("call void @pattern_error").unwrap();
    let multiply = matcher.find("@f..int.multiply(").unwrap();
    assert!(guard < fail && fail < multiply);
    let addition = format!("{HEADER}same : Function is {{ op, op }} op (3, 5)\nsame (+, +)");
    check_closed(compiler, application, &addition, "8\n");
    for bad in [
        source.replace("(*, *)", "(*, 7)"),
        source.replace("(*, *)", "(1, *)"),
        source.replace("operation (6, 7)", "operation (true, 7)"),
        source.replace("operation (6, 7)", "operation 7"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
    let mismatch = addition.replace("(+, +)", "(+, *)");
    let ir = translate(compiler, &mismatch);
    publish(&ir, application, Entry::Closed).unwrap();
    let output = run(application, b"");
    assert_eq!(output.status.code(), Some(65));
    assert!(output.stdout.is_empty());
    assert_eq!(
        output.stderr,
        b"error[E-ANONYMOUS-PATTERN-IDENTITY]: repeated pattern values differ\n"
    );
}

// TOPAL-COMPILER-ANONYMOUS-REPEATED-AGGREGATE-001.
fn repeated_aggregates(compiler: &Path, application: &Path) {
    let source =
        include_str!("../../../../examples/language/repeated-anonymous-aggregate-patterns.t");
    check_closed(
        compiler,
        application,
        source,
        "((7, \"seven\"), (active is true, name is \"Ada\"), Some 9, Entry ( 1, Entry ( 2, Empty ) ))\n",
    );
    let plain = source.replace("repeat-record (person, person), ", "");
    check_closed(
        compiler,
        application,
        &plain,
        "((7, \"seven\"), Some 9, Entry ( 1, Entry ( 2, Empty ) ))\n",
    );
    let order = format!(
        "{HEADER}same : Function is {{ row, row }} row
one-row is (z is true, a is \"Ada\")
two-row is (a is \"Ada\", z is true)
(same (one-row, two-row), same (two-row, one-row))"
    );
    check_closed(
        compiler,
        application,
        &order,
        "((z is true, a is \"Ada\"), (a is \"Ada\", z is true))\n",
    );
    let ir = translate(compiler, &order);
    let signature = "define internal fastcc {ptr, ptr, i32, i32} @anon.match.";
    assert_eq!(ir.matches(signature).count(), 2);
    for matcher in ir.split(signature).skip(1) {
        let body = matcher.split_once("\n}").unwrap().0;
        assert_eq!(body.matches("extractvalue").count(), 4);
        assert_eq!(body.matches("call void @pattern_error").count(), 1);
        assert!(body.contains("ret {ptr, ptr, i32, i32} %x.row"));
    }
    for invalid in [
        order.replace("z is true)", "other is true)"),
        order.replace("z is true)", "z is 1)"),
        order.replace(", z is true)", ")"),
        order.replace("z is true)", "z is true, b is false)"),
        order.replace("two-row)", "two-row, one-row)"),
        plain.replace("(pair, pair)", "(pair, (7, 7))"),
    ] {
        let output = run(compiler, invalid.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{invalid}");
        assert!(output.stdout.is_empty());
    }
    for mismatch in [
        order.replace("z is true)", "z is false)"),
        order.replace("a is \"Ada\", z", "a is \"Grace\", z"),
        plain.replace("(pair, pair)", "(pair, make-pair (8, \"seven\"))"),
        plain.replace("(candidate, candidate)", "(candidate, None Int)"),
        plain.replace("(numbers, numbers)", "(numbers, Empty Int)"),
    ] {
        let ir = translate(compiler, &mismatch);
        publish(&ir, application, Entry::Closed).unwrap();
        let output = run(application, b"");
        assert_eq!(output.status.code(), Some(65), "{mismatch}");
        assert!(output.stdout.is_empty());
        assert_eq!(
            output.stderr,
            b"error[E-ANONYMOUS-PATTERN-IDENTITY]: repeated pattern values differ\n"
        );
    }
}

// TOPAL-COMPILER-ANONYMOUS-REPEATED-CAPTURED-FUNCTION-001.
fn repeated_captures(compiler: &Path, application: &Path) {
    let source =
        include_str!("../../../../examples/language/repeated-captured-function-patterns.t");
    check_closed(compiler, application, source, "(42, 42)\n");
    let ir = translate(compiler, source);
    assert_eq!(
        ir.matches("call fastcc {i32,ptr} @f.make-operation(")
            .count(),
        2
    );
    let matcher = ir
        .split_once("(i32 %x.operation, ptr %x.operation.data, i32 %again.")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    let tag = matcher.find("icmp eq i32 %x.operation, %again.").unwrap();
    let data = matcher
        .find("call i1 @equal(ptr %x.operation.data, ptr %again.")
        .unwrap();
    assert!(tag < data);
    assert_eq!(matcher.matches("call void @pattern_error").count(), 2);
    let two = format!(
        "{HEADER}factory is fn (z : Int, a : Int) -> Function
  {{ n }} n + z + a
same : Function is {{ op, op }} true
f is factory (20, 1)
g is factory (20, 1)
same (f, g)"
    );
    check_closed(compiler, application, &two, "true\n");
    let ordered = translate(compiler, &two);
    let first = ordered.find("call i1 @equal(ptr %x.op.data,").unwrap();
    let next = ordered.find("call i1 @equal(ptr %x.op.next,").unwrap();
    assert!(first < next);
    let invalid = two.replace("g is factory (20, 1)", "g is 2");
    let output = run(compiler, invalid.as_bytes());
    assert_eq!(output.status.code(), Some(65));
    assert!(output.stdout.is_empty());
    let mismatch = source.replace("compare-captures (1, 1)", "compare-captures (1, 2)");
    for bad in [
        mismatch,
        two.replace("g is factory (20, 1)", "g is factory (21, 1)"),
        two.replace("g is factory (20, 1)", "g is factory (20, 2)"),
    ] {
        let ir = translate(compiler, &bad);
        publish(&ir, application, Entry::Closed).unwrap();
        let output = run(application, b"");
        assert_eq!(output.status.code(), Some(65));
        assert!(output.stdout.is_empty());
        assert_eq!(
            output.stderr,
            b"error[E-ANONYMOUS-PATTERN-IDENTITY]: repeated pattern values differ\n"
        );
    }
}

// TOPAL-COMPILER-ANONYMOUS-REPEATED-CAPTURED-NAMED-FUNCTION-001.
fn repeated_nested(compiler: &Path, application: &Path) {
    let source =
        include_str!("../../../../examples/language/repeated-captured-named-function-patterns.t");
    check_closed(compiler, application, source, "42\n");
    let ir = translate(compiler, source);
    let matcher = ir
        .split_once("(i32 %x.operation, i32 %again.")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    let tag = matcher.find("icmp eq i32 %x.operation, %again.").unwrap();
    let data = matcher
        .find("call i1 @equal(ptr %x.operation.data, ptr %again.")
        .unwrap();
    let target = matcher
        .find("call fastcc ptr @nested.compare-nested.increase(")
        .unwrap();
    assert!(tag < data && data < target);
    let different = source
        .replace(
            "  repeat :",
            "  decrease is fn (value : Int) -> Int\n    value - offset\n  repeat :",
        )
        .replace("(increase, increase)", "(increase, decrease)");
    let ir = translate(compiler, &different);
    publish(&ir, application, Entry::Closed).unwrap();
    let output = run(application, b"");
    assert_eq!(output.status.code(), Some(65));
    assert!(output.stdout.is_empty());
    assert_eq!(
        output.stderr,
        b"error[E-ANONYMOUS-PATTERN-IDENTITY]: repeated pattern values differ\n"
    );
    for invalid in [
        source.replace("(increase, increase)", "(increase, 41)"),
        source.replace("(increase, increase)", "(41, increase)"),
        source.replace("(increase, increase)", "(increase, missing)"),
        source.replace("operation 41", "operation true"),
    ] {
        let output = run(compiler, invalid.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{invalid}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-ANONYMOUS-PRODUCT-001 and
// TOPAL-COMPILER-ANONYMOUS-NESTED-PATTERN-001.
fn patterns(compiler: &Path, application: &Path) {
    let pairs = include_str!("../../../../examples/language/anonymous-product-functions.t");
    check_closed(compiler, application, pairs, "(42, 42, 42, 42)\n");
    let ir = translate(compiler, pairs);
    assert_eq!(ir.matches("call fastcc {ptr,ptr} @f.make-pair(").count(), 1);
    assert!(ir.contains("(ptr %x.left, ptr %x.right, ptr %x.offset) {"));
    assert!(ir.contains("(ptr %x.left, ptr %x.right, ptr %x.extra) {"));

    let nested = include_str!("../../tests/fixtures/product-patterns.t");
    check_closed(
        compiler,
        application,
        nested,
        "(42, 42, 42, \"Topal\", Completed, <anonymous fn/1>, <anonymous fn/2>)\n",
    );
    let ir = translate(compiler, nested);
    let call = "call fastcc {ptr,{ptr,ptr}} @f.make-values(";
    assert_eq!(ir.matches(call).count(), 1);
    let projections = ir
        .split_once(call)
        .unwrap()
        .1
        .split_once("call fastcc ptr @anon.")
        .unwrap()
        .0;
    let paths = projections
        .lines()
        .filter(|line| line.contains("extractvalue {ptr,{ptr,ptr}}"))
        .map(|line| {
            line.split_once("} %")
                .unwrap()
                .1
                .split_once(", ")
                .unwrap()
                .1
        })
        .collect::<Vec<_>>();
    assert_eq!(paths, ["0", "1, 0", "1, 1"]);
    assert!(ir.contains("(ptr %x.first, ptr %x.middle, ptr %x.last) {"));
    assert!(ir.contains("i8 %x.done, ptr %x.n, ptr %drop."));
    assert!(!ir.contains("%x._"));
    for bad in [
        "f is { (a, b) } a\nf 1",
        "f is { (a, b) } a\nf (1, 2, 3)",
        "f is { (a, (b, c)) } a\nf ((1, 2), 3)",
        "f is { (a, (b, c)) } a\nf (1, 2)",
        "f is { (a, b), c } a\nf (1, (2, 3))",
        "f is { (a, (b, c)) } a + b\nf (1, (true, 2))",
        "f is { (a, _) } _\n42",
        "f is { (a, (b, c)) } missing\n42",
        "f is { (a, (b, )) } a\n42",
        "f is { (a, b), } a\n42",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}
