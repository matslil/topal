//! TOPAL-COMPILER-EFFECT-EMPTY-001, TOPAL-COMPILER-LIST-EFFECT-CORE-001
//! and TOPAL-COMPILER-LIST-COMPLETED-CORE-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

// TOPAL-COMPILER-TYPE-VALUE-001, TOPAL-ABSTRACTION-TYPE-IDENTITY-001,
// TOPAL-ABSTRACTION-TYPE-BOUNDARY-001 and TOPAL-COMPILER-LAYOUT-POLICY-001.
fn check_named_constants(compiler: &Path, application: &Path) {
    let pass = include_str!("../../../../examples/language/type-function-boundary.t");
    for (source, expected) in [
        (pass, "Int\n"),
        (
            include_str!("../../../../examples/language/type-classifier.t"),
            "Int\n",
        ),
        (
            include_str!("../../../../examples/language/type-identity.t"),
            "(true, false)\n",
        ),
        (
            include_str!("../../../../examples/language/type-values.t"),
            "(Boolean, Int, Nat, Rational, String, Unit, Scope)\n",
        ),
        (
            include_str!("../../../../examples/language/layout-access.t"),
            "(ReadWrite, ReadOnly, WriteOnly, Reserved)\n",
        ),
        (
            include_str!("../../../../examples/language/layout-absence-policies.t"),
            "(NoLength, NoTerminator)\n",
        ),
        (
            include_str!("../../../../examples/language/layout-bit-order.t"),
            "(MostSignificantFirst, LeastSignificantFirst)\n",
        ),
        (
            include_str!("../../../../examples/language/layout-endian.t"),
            "(Little, Big)\n",
        ),
        (
            include_str!("../../../../examples/language/layout-field-order.t"),
            "Declared\n",
        ),
        (
            include_str!("../../../../examples/language/layout-packing.t"),
            "(Natural, Packed)\n",
        ),
        (
            include_str!("../../../../examples/language/layout-payload-placement.t"),
            "(AfterTag, Overlay)\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }
    let ir = translate(compiler, pass);
    assert!(ir.contains("define internal i32 @f.identity-type(i32 %arg)"));
    assert_eq!(ir.matches("call i32 @f.identity-type(").count(), 1);
    assert!(!ir.contains("call ptr @type."));
    let program = "keep is fn (item : Type) -> Type
  item
keep is fn (item : Endian) -> Endian
  item
kind : Type is keep String
order : Endian is keep Little
(kind, kind = String, kind != Int, order, order = Little, NoLength != NoTerminator)";
    check_closed(
        compiler,
        application,
        &format!("{HEADER}{program}"),
        "(String, true, true, Little, true, true)\n",
    );
    for bad in [
        "Int = 42",
        "String = \"String\"",
        "Type = Type",
        "item : Type is Little\nitem",
        "item : Type is 42\nitem",
        "item : Int is Int\nitem",
        "keep is fn (item : Type) -> Int\n  item\n42",
        "keep is fn (item : Type) -> Type\n  item\nkeep 42",
        "Little = Natural",
        "NoLength = ReadOnly",
        "Big = \"Big\"",
        "order : Endian is Packed\norder",
        "Color is Enum (Red, Green)\ncolor : Type is Color\ncolor",
        "Type is Enum (Red, Green)\nRed",
        "Color is Enum (Big, Small)\nSmall",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-ERROR-CODE-001, TOPAL-NUM-ARITHMETIC-ERROR-001,
// TOPAL-COMPILER-GENERATOR-ERROR-CODE-001, TOPAL-GENERATOR-ERROR-CODE-001.
fn check_error_codes(compiler: &Path, application: &Path) {
    let codes = include_str!("../../tests/fixtures/error-codes.t");
    for (source, expected) in [
        (
            include_str!("../../../../examples/language/arithmetic-error-codes.t"),
            "(division-by-zero, indeterminate, true)\n",
        ),
        (
            include_str!("../../../../examples/language/generator-error-codes.t"),
            "(generator-closed, true)\n",
        ),
        (
            codes,
            "(out-of-range, not-representable, division-by-zero, indeterminate, generator-closed, true, false)\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }
    let ir = translate(compiler, codes);
    assert!(ir.contains("define internal i32 @f.keep(i32 %arg)"));
    for tag in 0..4 {
        let call = format!("call i32 @f.keep(i32 {tag})");
        assert_eq!(ir.matches(&call).count(), 1);
    }
    assert_eq!(
        ir.matches("define internal ptr @arithmetic.text(").count(),
        1
    );
    assert_eq!(ir.matches("@generator.closed =").count(), 1);
    for bad in [
        "division-by-zero",
        "lang division-by-zero",
        "lang arithmetic",
        "lang arithmetic missing",
        "lang generator",
        "lang generator out-of-range",
        "lang arithmetic generator-closed",
        "(lang generator generator-closed) = (lang arithmetic out-of-range)",
        "(lang arithmetic out-of-range) = 0",
        "code : ErrorCode is 0\ncode",
        "keep is fn (item : ErrorCode) -> ErrorCode\n  item\nkeep 0",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-STATIC-INTROSPECTION-001 and
// TOPAL-COMPILER-FUNCTION-EMPTY-EFFECT-001. Compare the entire
// module against a program with only the runtime values.
fn check_introspection(compiler: &Path, application: &Path) {
    let queries = include_str!("../../../../examples/language/static-introspection.t");
    let effects = include_str!("../../../../examples/language/function-effect-bound.t");
    check_closed(compiler, application, queries, "(true, false, v0.1)\n");
    check_closed(compiler, application, effects, "42\n");
    let ir = translate(compiler, queries);
    let plain = format!("{HEADER}(true, false, lang version)");
    assert!(
        ir == translate(compiler, &plain),
        "static Type queries changed the module"
    );
    assert_eq!(ir.matches("alloca [4 x ptr]").count(), 1);
    let fields = ir
        .split_once("store [4 x ptr] [")
        .unwrap()
        .1
        .split_once(']')
        .unwrap()
        .0;
    let values: Vec<_> = fields
        .split(", ")
        .map(|field| {
            let name = field.strip_prefix("ptr ").unwrap();
            let definition = ir
                .split_once(&format!("{name} = private constant "))
                .unwrap()
                .1;
            definition
                .split_once(" c\"")
                .unwrap()
                .1
                .split_once('"')
                .unwrap()
                .0
        })
        .collect();
    assert_eq!(values, ["0", "1", "0", "0"]);
    let direct = format!("{HEADER}identity is fn (value : Int) -> Int\n  value\nidentity 42");
    assert!(
        translate(compiler, effects) == translate(compiler, &direct),
        "the empty effect contract changed the module"
    );
    let erased = translate(compiler, &format!("{HEADER}true"));
    for name in [
        "Boolean", "Int", "Nat", "Rational", "String", "Unit", "Scope",
    ] {
        let query = format!(
            "{HEADER}_ is lang identity {name}\ninfo is lang view {name}\n_ is lang context\n{name} lang equivalent-type {name}"
        );
        assert!(translate(compiler, &query) == erased, "{name}");
    }
    check_closed(
        compiler,
        application,
        &format!("{HEADER}current is lang version\ncurrent"),
        "v0.1\n",
    );
    for bad in [
        "info is lang context\ninfo",
        "info is lang identity Int\n(info, 0)",
        "info is lang view String\nroot info",
        "info is lang view Int\ninfo is true\ninfo",
        "info is lang view missing\ntrue",
        "pub info is lang identity Int\ntrue",
        "x is Int\ny is lang identity x\ntrue",
        "x is Int\nx lang same-object Int",
        "1 lang same-object 1",
        "Int lang equivalent-type 1",
        "Int lang equivalent-type",
        "Int lang same-object missing",
        "v : String is lang version\nv",
        "f is fn (n : Int) -> Int\n  n\ninfo is lang view f\n42",
        "f is fn (n : Int) -> Int\n  : Effects ()\n  n\ninfo is lang view f\ninfo",
        "f is fn (n : Int) -> Int\n  : Effects ()\n  n\nf is fn (s : String) -> String\n  s\ninfo is lang view f\n42",
        "f is fn (n : Int) -> Int\n  : Effects (read)\n  n\n42",
        "f is fn (n : Int) -> Int\n  : Effects ()\n  : Effects ()\n  n\n42",
        "f is fn (n : Int) -> Int\n  x is n\n  : Effects ()\n  x\n42",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-SYN-CONTEXT-001 and TOPAL-COMPILER-LINT-VARIANT-001.
fn check_lint_variant(compiler: &Path, application: &Path) {
    let example = include_str!("../../../../examples/language/lint-language-variant.t");
    let display = "<namespace lang lint>\n";
    check_closed(compiler, application, example, display);
    let module = translate(compiler, example);
    assert!(module.contains("; Topal v0.1.0-0, features (lint), Unicode 17.0.0"));
    assert!(!module.contains("@root.scope"));
    let header = "use language (version is v0.1, features is (lint))\n";
    let bound = format!("{header}space : Scope is lang lint\nspace");
    check_closed(compiler, application, &bound, display);
    check_closed(
        compiler,
        application,
        &format!("{header}(lang lint, lang version)"),
        "(<namespace lang lint>, v0.1)\n",
    );
    for fields in [
        "version is v0.1.0, features is (lint, lint)",
        "features is (lint), version is v0.1.0-0",
    ] {
        let query = format!("use language ({fields})\ncontext is lang context\nlang lint");
        assert!(translate(compiler, &query) == module, "{query}");
    }
    let empty = header.replace("(lint)", "()");
    assert!(
        translate(compiler, &format!("{empty}true"))
            == translate(compiler, &format!("{HEADER}true")),
        "explicit empty features changed the module"
    );
    for bad in [
        "space : Int is lang lint\nspace",
        "space : Scope is false\nspace",
        "secret is 42\nspace is lang lint\nspace secret",
        "lang lint read",
        "info is lang context\ninfo",
        "use language (version is v0.1)\nlang lint",
    ] {
        let result = run(compiler, format!("{header}{bad}").as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(
            result.stdout.is_empty() && result.stderr.is_empty(),
            "{bad}"
        );
    }
    for fields in [
        "version is v0.2, features is (lint)",
        "version is v0.1, features is (lint lint)",
        "version is v0.1, features is (,lint)",
        "version is v0.1, features is lint",
        "features is (lint) version is v0.1",
        "features is (lint)",
        "version is v0.1, features is (lint), features is ()",
    ] {
        let source = format!("use language ({fields})\ntrue");
        let result = run(compiler, source.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{source}");
        assert!(result.stdout.is_empty());
    }
}

fn nominal_lists(compiler: &Path, application: &Path) {
    let colors = format!("{HEADER}Color is Enum (Red, Green)\nSignal is Enum (Stop, Go)\n");
    check_closed(
        compiler,
        application,
        &format!(
            "{colors}read is fn ((n : Int, label : String, color : Color, _ : Signal)) -> (Color, String, Int)\n  (color, label, n)\nread (42, \"mixed\", Green, Stop)"
        ),
        "(Green, \"mixed\", 42)\n",
    );
    check_closed(
        compiler,
        application,
        &format!(
            "{colors}xs : List Color is Entry (Red, Empty)\nys : List Signal is Entry (Stop, Empty)\n(xs, ys, Red, Go, Empty Color, xs != (Empty Color))"
        ),
        "(Entry ( Red, Empty ), Entry ( Stop, Empty ), Red, Go, Empty, true)\n",
    );
    let many = format!(
        "{HEADER}Choice is Enum (A, B, C, D, F, G, H, J, K, M, N, P)\nxs : List Choice is Entry (N, Entry (P, Empty))\n(N, P, xs)"
    );
    let ir = translate(compiler, &many);
    assert!(ir.contains("call ptr @tag.cons(i32 10,"));
    assert!(ir.contains("i32 11, label %type.11"));
    check_closed(
        compiler,
        application,
        &many,
        "(N, P, Entry ( N, Entry ( P, Empty ) ))\n",
    );
    for bad in [
        "xs : List Color is Entry (Stop, Empty)\nxs",
        "xs : List Signal is Entry (Equal, Empty)\nxs",
        "(Empty Color) = (Empty Signal)",
        "check is fn (xs : List Color) -> List Signal\n  xs\n42",
        "xs : List Color is Entry (Red, Empty)\nxs append Green",
        "xs : List Color is Entry (Red, Empty)\nxs reverse",
        "xs : List Missing is Empty\nxs",
    ] {
        let output = run(compiler, format!("{colors}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty(), "{bad}");
    }
}

// TOPAL-COMPILER-LIST-TYPE-CORE-001 and TOPAL-COMPILER-LIST-ERROR-CODE-CORE-001.
// TOPAL-COMPILER-LIST-COMPARISON-CORE-001 and TOPAL-COMPILER-LIST-ENUM-CORE-001.
// A common machine representation keeps distinct source classifiers.
fn tagged_lists(compiler: &Path, application: &Path) {
    nominal_lists(compiler, application);
    for (source, renderer, expected) in [
        (
            include_str!("../../../../examples/language/list-enum-values.t"),
            "@EColor_.text",
            "(Red, Green, true, true, true, 3, true, Blue, Red, Green, Entry ( Red, Entry ( Green, Entry ( Blue, Empty ) ) ))\n",
        ),
        (
            include_str!("../../../../examples/language/list-comparison-values.t"),
            "@comparison.text",
            "(Less, Equal, true, true, 3, true, Equal, Less, Greater, Entry ( Less, Entry ( Equal, Entry ( Greater, Empty ) ) ))\n",
        ),
        (
            include_str!("../../../../examples/language/list-type-values.t"),
            "@fundamental.text",
            "(Boolean, Int, true, true, true, 7, true, String, Boolean, Unit, Entry ( Boolean, Entry ( Int, Entry ( Nat, Entry ( Rational, Entry ( String, Entry ( Unit, Entry ( Scope, Empty ) ) ) ) ) ) ))\n",
        ),
        (
            include_str!("../../../../examples/language/list-error-code-values.t"),
            "@arithmetic.text",
            "(out-of-range, not-representable, true, true, 4, true, division-by-zero, out-of-range, indeterminate, Entry ( out-of-range, Entry ( not-representable, Entry ( division-by-zero, Entry ( indeterminate, Empty ) ) ) ))\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
        let ir = translate(compiler, source);
        assert!(ir.contains("define internal fastcc {ptr,i32} @f.return-pair({ptr,i32} %arg)"));
        assert!(ir.contains("call fastcc {ptr, i32, i32, i32} @f.return-record("));
        assert!(ir.contains("call fastcc i32 @f.apply-package(ptr "));
        assert!(ir.contains("call ptr @tag.cons(i32 "));
        assert!(ir.contains("store i32 %value, ptr %node, align 8"));
        assert!(ir.contains("%head = load i32, ptr %xs, align 8"));
        assert!(ir.contains("call i1 @tag.entries.equal("));
        if renderer == "@comparison.text" {
            assert_eq!(ir.matches("call i32 @f..int.compare(").count(), 3);
            assert!(!ir.contains("call ptr @f..int.compare("));
        }
        assert!(ir.contains(&format!("ptr {renderer})")));
        assert_eq!(
            ir.matches(&format!("define internal ptr {renderer}("))
                .count(),
            1
        );
    }
    check_closed(
        compiler,
        application,
        &format!("{HEADER}(Empty Type, Empty ErrorCode, Empty Comparison)"),
        "(Empty, Empty, Empty)\n",
    );
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}xs : List Comparison is Entry (Less, Entry (Equal, Empty))\nys : List Comparison is Entry (Less, Empty)\n(xs != ys, Less = (1 <=> 2), Greater != Equal)"
        ),
        "(true, true, true)\n",
    );
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}types : List Type is Entry (Int, Empty)\nresult is (items is types, key is Int)\nresult"
        ),
        "(items is Entry ( Int, Empty ), key is Int)\n",
    );
    for bad in [
        "(Empty Type) = (Empty ErrorCode)",
        "(Empty Comparison) = (Empty Type)",
        "xs : List Comparison is Entry (lang arithmetic out-of-range, Empty)\nxs",
        "xs : List Comparison is Entry (Less, Empty)\nxs append Equal",
        "xs : List Type is Entry (lang arithmetic indeterminate, Empty)\nxs",
        "xs : List ErrorCode is Entry (lang generator generator-closed, Empty)\nxs",
        "xs : List ErrorCode is Entry (Int, Empty)\nxs",
        "xs : List Type is Entry (42, Empty)\nxs",
        "xs : List Type is Entry (Boolean, Empty)\nxs append Int",
        "xs : List Type is Entry (Boolean, Empty)\nxs reverse",
        "xs : List ErrorCode is Empty\nxs fold 0 { n, item } n",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

pub(super) fn check(compiler: &Path, application: &Path) {
    tagged_lists(compiler, application);
    check_lint_variant(compiler, application);
    check_introspection(compiler, application);
    check_named_constants(compiler, application);
    check_error_codes(compiler, application);
    let identity = include_str!("../../../../examples/language/effect-function-boundary.t");
    let ir = translate(compiler, identity);
    assert!(ir.contains("define internal i8 @f.identity-effect(i8 %arg)"));
    assert_eq!(ir.matches("call i8 @f.identity-effect(i8 0)").count(), 1);
    for (source, expected) in [
        (identity, "Effects ()\n"),
        (
            include_str!("../../../../examples/language/empty-effects.t"),
            "Effects ()\n",
        ),
        (
            include_str!("../../../../examples/language/effect-classifier.t"),
            "Effects ()\n",
        ),
        (
            include_str!("../../../../examples/language/effect-identity.t"),
            "true\n",
        ),
        (
            include_str!("../../../../examples/language/effect-list.t"),
            "Entry ( Effects (), Empty )\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }

    check_lists(compiler, application);
    check_pairs(compiler, application);
    for bad in [
        "Effects",
        "Effects () = Completed",
        "Effects () = ()",
        "Effects (())",
        "Effects (Read source)",
        "row : Effect is Completed\nrow",
        "f is fn (x : Effect) -> Effect\n  x\nf Completed",
        "f is fn () -> Completed\n  Effects ()\nf ()",
        "rows : List Effect is Entry (Completed, Empty)\nrows",
        "rows : List Completed is Empty\nrows prepend (Effects ())",
        "(Empty Effect) = (Empty Completed)",
        "Effects is Enum (Left, Right)\nRight",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-TUPLE-RESULT-001. A singleton has an i8 field even
// when the other member uses a pointer. Check both operand orders.
fn check_pairs(compiler: &Path, application: &Path) {
    let completion = include_str!("../../../../examples/language/completion-effect-value.t");
    let ir = translate(compiler, completion);
    let body = ir
        .split_once("define internal fastcc {i8,i8} @f.finish(")
        .unwrap()
        .1;
    let (definition, calls) = body.split_once("\n}").unwrap();
    assert_eq!(definition.matches("insertvalue").count(), 2);
    assert!(!definition.contains("call "));
    assert_eq!(calls.matches("call fastcc {i8,i8} @f.finish(").count(), 1);
    for (source, expected) in [
        (completion, "(Completed, Effects ())\n"),
        (
            include_str!("../../../../examples/language/unit-effect-value.t"),
            "((), Effects ())\n",
        ),
        (
            include_str!("../../../../examples/language/effect-products.t"),
            "(Effects (), Effects ())\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }

    let pass = "package is fn ((row : Effect, n : Int)) -> (Int, Effect)
  (n, row)
swap is fn (n : Int, row : Effect) -> (Effect, Int)
  (row, n)
value : (Int, Effect) is package (Effects (), 42)
swap value";
    check_closed(
        compiler,
        application,
        &format!("{HEADER}{pass}"),
        "(Effects (), 42)\n",
    );
    let discard = "keep is fn ((_ : Completed, row : Effect)) -> Effect
  row
keep (Completed, Effects ())";
    check_closed(
        compiler,
        application,
        &format!("{HEADER}{discard}"),
        "Effects ()\n",
    );
    let nominal = "Shade is Enum (Red, Blue)
choose is fn (c : Shade) -> (Shade, Completed)
  (c, Completed)
choose Blue";
    check_closed(
        compiler,
        application,
        &format!("{HEADER}{nominal}"),
        "(Blue, Completed)\n",
    );
    for (program, expected) in [
        ("(1, 2, Effects ())", "(1, 2, Effects ())\n"),
        ("(Completed, 2, 3)", "(Completed, 2, 3)\n"),
        (
            "f is fn ((a : Int, b : Effect, c : Int)) -> Int\n  a\n42",
            "42\n",
        ),
        (
            "f is fn ((a : Int, b : Effect, c : Int)) -> Int\n  a + c\nf (40, Effects (), 2)",
            "42\n",
        ),
        (
            "f is fn () -> (Int, Completed, Effect)\n  (7, Completed, Effects ())\nf ()",
            "(7, Completed, Effects ())\n",
        ),
    ] {
        check_closed(
            compiler,
            application,
            &format!("{HEADER}{program}"),
            expected,
        );
    }
    for bad in [
        pass.replace("(n, row)", "(n, Completed)"),
        pass.replace("swap value", "swap (42, Completed)"),
        pass.replace("Effect, n", "Completed, n"),
        "x : (Int, Int, Completed) is (1, 2, Effects ())\nx".to_owned(),
        "x : (Effect, Int, Int) is (Completed, 2, 3)\nx".to_owned(),
        "f is fn ((a : Int, b : Effect, c : Int)) -> Int\n  b\n42".to_owned(),
        "f is fn ((a : Int, b : Effect, c : Int)) -> Int\n  a\nf (42, Completed, 2)".to_owned(),
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

fn check_lists(compiler: &Path, application: &Path) {
    for (ty, value) in [("Effect", "Effects ()"), ("Completed", "Completed")] {
        let source = format!(
            "{HEADER}finish is fn () -> {ty}
  {value}
head-or is fn (xs : List {ty}) -> {ty}
  xs
    Entry (item, tail) then item
    Empty then {value}
xs : List {ty} is Entry (finish (), Empty)
ys is xs append (head-or xs)
zs is xs prepend (head-or (Empty {ty}))
last is ys fold ({value}) {{ prior, item }} item
(xs != ys, ys = zs, last = ({value}), entry-count ys, empty? xs, xs, ys reverse)"
        );
        let ir = translate(compiler, &source);
        assert_eq!(ir.matches("call i8 @f.finish(").count(), 1);
        assert!(ir.contains("%x.item = load i8"));
        assert!(ir.contains("call i1 @same.length"));
        let result = format!(
            "(true, true, true, 2, false, Entry ( {value}, Empty ), Entry ( {value}, Entry ( {value}, Empty ) ))\n"
        );
        check_closed(compiler, application, &source, &result);
    }
}
