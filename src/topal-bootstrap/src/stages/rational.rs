//! TOPAL-COMPILER-EXACT-001, TOPAL-SYN-NUM-001.
use super::{Entry, HEADER, check_closed, publish, run, translate};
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
    structural_equality(compiler, application);
    structural_order(compiler, application);
    constraints(compiler, application);
    checked_modular(compiler, application);
    modular(compiler, application);
    dynamic_infinity(compiler, application);
    infinities(compiler, application);
    numeric_lists(compiler, application);
    optional_rationals(compiler, application);
    powers(compiler, application);
    decimal_literals(compiler, application);
    narrowing(compiler, application);
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/rational-exact-construction.t"),
        "(Rational ( 7, 1 ), Rational ( 1, 2 ), Rational ( -1, 2 ), Rational ( 0, 1 ))\n",
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/exact-numeric-zero.t"),
        "(0, 0, Rational ( 0, 1 ), 1, 1, Rational ( 1, 1 ))\n",
    );
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}half is Rational (3, 6)\n(half + 1, 1 - half, 1.50 * half, 3 / -0.5, 0.5 / -2, half != 0, (half, 7) = (0.50, 7))\n"
        ),
        "(Rational ( 3, 2 ), Rational ( 1, 2 ), Rational ( 3, 4 ), Rational ( -6, 1 ), Rational ( -1, 4 ), true, true)\n",
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/finite-exact-division-and-comparison.t"),
        "(2, 3, 2, (-4, 3), (-3, 2), Rational ( 12345678901234567890123456789, 1 ), 52, Less, Greater, true, Rational ( 5, 2 ), Rational ( -5, 2 ))\n",
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/exact-three-way-comparison.t"),
        "(Less, Equal, Greater, Less, \"less\", \"equal\", \"greater\")\n",
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/nat-equality-and-ordering.t"),
        "(true, true, true, true, true, true, true, Less, true, true)\n",
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/comparison-decision-forms.t"),
        "(-1, 0, 1, -1, 0, 1, true, false)\n",
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/exact-numeric-absolute.t"),
        "(42, 42, Rational ( 5, 4 ), Rational ( 5, 4 ))\n",
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/exact-numeric-negate.t"),
        "(-42, 42, Rational ( -5, 4 ), Rational ( 5, 4 ))\n",
    );
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}identity is fn (x : Rational) -> Rational\n  x\n(identity -0.5, -0.000, 1_000.125_0, 0.000_01)\n"
        ),
        "(Rational ( -1, 2 ), Rational ( 0, 1 ), Rational ( 8001, 8 ), Rational ( 1, 100000 ))\n",
    );
    let quoted = translate(compiler, &format!("{HEADER}\"Rational 1.0\"\n"));
    assert!(!quoted.contains("@ratio.new"));
    invalid_operations(compiler);
}

// TOPAL-COMPILER-OPTIONAL-RATIONAL-001 and TOPAL-COMPILER-TUPLE-EQUALITY-001.
fn structural_equality(compiler: &Path, application: &Path) {
    let optional = include_str!("../../../../examples/language/optional-rational-values.t");
    let tuple = include_str!("../../../../examples/language/tuple-equality.t");
    check_closed(
        compiler,
        application,
        optional,
        "(Some Rational ( 7, 2 ), None, true, true, true, true, true, \"some Rational\", \"no Rational\")\n",
    );
    check_closed(
        compiler,
        application,
        tuple,
        "(true, false, false, true, true)\n",
    );
    let ir = translate(compiler, optional);
    let compare = ir
        .split_once("define internal i1 @optional.ratio.equal(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    let (tags, present) = compare.split_once("\npresent:").unwrap();
    assert!(!tags.contains("call ptr @left"));
    assert!(present.contains("call i1 @ratio.equal"));
    check_closed(
        compiler,
        application,
        &format!("{HEADER}(None Rational) = (None Rational)\n"),
        "true\n",
    );
    let program = format!(
        "{HEADER}measure is fn (a : Int) -> (Int, Int, Int)
  (a, a, a)
(measure 4) = (measure 5)\n"
    );
    check_closed(compiler, application, &program, "false\n");
    let ir = translate(compiler, &program);
    let calls: Vec<_> = ir.match_indices("call ptr @f.measure(").collect();
    assert_eq!(calls.len(), 2);
    let comparison = ir[calls[1].0..].split_once("ret ptr").unwrap().0;
    assert_eq!(comparison.matches("call i1 @equal(").count(), 3);
    assert!(!comparison.contains("@cons("));
    assert!(!comparison.contains("@p("));
    for bad in [
        "(None Rational) = (None Int)",
        "(1, 2, 3) = (1, 2, 3.0)",
        "(1, 2, 3) = (1, 2)",
        "(None Error, 1) = (None Error, 1)",
        "(1, (None SourceLocation, 2)) = (1, (None SourceLocation, 2))",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}\n").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty(), "{bad}");
    }
}

// TOPAL-COMPILER-LIST-OPTIONAL-RATIONAL-CORE-001.
fn optional_rationals(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/list-optional-rational-values.t");
    check_closed(
        compiler,
        application,
        source,
        concat!(
            "(Some Rational ( 1, 2 ), None, true, true, true, 3, true, ",
            "Some Rational ( 7, 3 ), Some Rational ( 1, 2 ), Some Rational ( 8, 5 ), ",
            "Entry ( Some Rational ( 1, 2 ), Entry ( None, Entry ( Some Rational ( -3, 4 ), Empty ) ) ))\n"
        ),
    );
    let ir = translate(compiler, source);
    assert!(ir.contains("call i1 @optional.ratios.equal("));
    assert!(ir.contains("call i1 @optional.ratio.equal(ptr %x, ptr %y)"));
    assert!(ir.contains(", ptr @optional.q.text)"));
    let equal = "a : List Optional Rational is Entry (Some (Rational (2, 4)), Empty)\n\
                 b : List Optional Rational is Entry (Some (Rational (-3, -6)), Empty)\n\
                 a = b";
    check_closed(compiler, application, &format!("{HEADER}{equal}"), "true\n");
    for bad in [
        "a : List Optional Rational is Entry (Some 1, Empty)\na",
        "a : List Optional Rational is Entry (None Int, Empty)\na",
        "a : List Optional Rational is Empty\nb : List Optional String is Empty\na = b",
    ] {
        reject(compiler, bad);
    }
}

// TOPAL-COMPILER-LIST-NAT-CORE-001 and TOPAL-COMPILER-LIST-RATIONAL-CORE-001.
fn numeric_lists(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/list-nat-values.t"),
        concat!(
            "(0, 123456789012345678901234567890, true, true, 3, true, 5, 0, 6, ",
            "Entry ( 0, Entry ( 123456789012345678901234567890, Entry ( +Infinity, Empty ) ) ))\n"
        ),
    );
    let ratios = include_str!("../../../../examples/language/list-rational-values.t");
    check_closed(
        compiler,
        application,
        ratios,
        concat!(
            "(Rational ( 1, 2 ), Rational ( 17636684144620811271604938270, 1 ), ",
            "true, true, 3, true, Rational ( 5, 1 ), Rational ( 1, 2 ), Rational ( 6, 1 ), ",
            "Entry ( Rational ( 1, 2 ), Entry ( Rational ( 17636684144620811271604938270, 1 ), ",
            "Entry ( +Infinity, Empty ) ) ))\n"
        ),
    );
    assert!(translate(compiler, ratios).contains("call i1 @ratios.equal("));
    for bad in [
        "a : List Nat is Entry (-1, Empty)\na",
        "a : List Nat is Empty\nb : List Int is Empty\na = b",
        "a : List Rational is Entry (true, Empty)\na",
        "a : List Nat is Empty\nb : List Rational is Empty\na = b",
        "a : List Optional Rational is Empty\nb : List Rational is Empty\na = b",
    ] {
        reject(compiler, bad);
    }
}

// TOPAL-COMPILER-INFINITY-001 and TOPAL-NUM-INFINITY-ARITHMETIC-001.
fn infinities(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/infinity-values-and-ranges.t"),
        concat!(
            "(-Infinity, +Infinity, +Infinity, true, true, Less, true, -Infinity, +Infinity, ",
            "true, true, true, -Infinity ..= +Infinity, 0, false, 0 ..= +Infinity, false, ",
            "0 ..= 10, false, true)\n"
        ),
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/rational-infinity-values-and-ranges.t"),
        concat!(
            "(-Infinity, +Infinity, true, true, Less, true, -Infinity, +Infinity, true, true, true, ",
            "-Infinity ..= +Infinity, Rational ( 0, 1 ), false, Rational ( 0, 1 ) ..= +Infinity, ",
            "false, Rational ( -2, 1 ) .. Rational ( 2, 1 ), false, true, Rational ( -1, 1 ) ..= +Infinity)\n"
        ),
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/infinity-arithmetic.t"),
        concat!(
            "(+Infinity, -Infinity, +Infinity, +Infinity, -Infinity, +Infinity, -Infinity, ",
            "+Infinity, -Infinity, +Infinity, +Infinity, +Infinity, +Infinity, -Infinity, ",
            "-Infinity, +Infinity, -Infinity, -Infinity, +Infinity)\n"
        ),
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/infinity-private-boundaries.t"),
        concat!(
            "(+Infinity, +Infinity, -Infinity, +Infinity, (+Infinity, -Infinity), ",
            "(integer is +Infinity, ratio is -Infinity), -Infinity, +Infinity, +Infinity)\n"
        ),
    );
}

// TOPAL-COMPILER-INFINITY-001. A dynamic zero needs an Error with
// source coordinates. An indeterminate constant cannot emit any IR.
fn dynamic_infinity(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/dynamic-infinity-results.t");
    check_closed(
        compiler,
        application,
        source,
        concat!(
            "(-Infinity, Error ( domain is root.*(Int,Int), code is indeterminate ), ",
            "+Infinity, Error ( domain is root.*(Rational,Rational), code is indeterminate ))\n"
        ),
    );
    let ir = translate(compiler, source);
    assert_eq!(ir.matches("call ptr @try.multiply.y(").count(), 2);
    assert_eq!(ir.matches("call ptr @try.multiply.v(").count(), 2);
    for (row, column) in [(16, 25), (17, 25), (18, 39), (19, 39)] {
        assert!(
            ir.lines()
                .any(|line| line.contains("call ptr @try.multiply.")
                    && line.ends_with(&format!(", i64 {row}, i64 {column})")))
        );
    }
    let reversed = source
        .replace(
            "positive * (choose-int true)",
            "(choose-int true) * positive",
        )
        .replace(
            "rational-negative * (choose-rational true)",
            "(choose-rational true) * rational-negative",
        );
    check_closed(
        compiler,
        application,
        &reversed,
        concat!(
            "(-Infinity, Error ( domain is root.*(Int,Int), code is indeterminate ), ",
            "+Infinity, Error ( domain is root.*(Rational,Rational), code is indeterminate ))\n"
        ),
    );
    for expr in ["n * 0", "n - n", "n % 3"] {
        let hidden = format!(
            "{HEADER}evaluate is fn (n : Int) -> Int\n  {expr}\nx : Int is +Infinity\nevaluate x\n"
        );
        let ir = translate(compiler, &hidden);
        publish(&ir, application, Entry::Closed).unwrap();
        let failed = run(application, b"");
        assert_eq!(failed.status.code(), Some(70), "{expr}");
        assert!(failed.stdout.is_empty());
    }
    for bad in [
        "+Infinity",
        "x is -Infinity\nx",
        "x : Nat is -Infinity\nx",
        "x : Boolean is +Infinity\nx",
        "x : Int is +Infinity\nx * 0",
        "x : Int is -Infinity\n0 * x",
        "x : Int is -Infinity\ny is x\ny - x",
        "x : Int is +Infinity\ny : Int is -Infinity\nx + y",
        "x : Int is +Infinity\nx + 1.0",
        "x : Int is +Infinity\nx = 1.0",
        "x : Int is +Infinity\ny : Rational is x\ny",
        "x : Int is +Infinity\nx ..= 1.0",
        "x : Int is +Infinity\nx in (1.0 ..= 2.0)",
        "x : Int is +Infinity\nx * true",
        "x : Rational is +Infinity\nx * 0.0",
        "x : Rational is -Infinity\nx / 2",
        "x : Int is -Infinity\nx ^ 2",
        "x : Int is +Infinity\nx % 3",
    ] {
        reject(compiler, bad);
    }
}

// TOPAL-COMPILER-MODULAR-001 and TOPAL-COMPILER-LIST-MODULAR-CORE-001.
fn modular(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/modular-numbers.t");
    check_closed(
        compiler,
        application,
        source,
        "(ByteCounter 0, SignedByte -128, ByteCounter 255, SignedByte -128, true, true)\n",
    );
    let lists = include_str!("../../../../examples/language/list-modular-values.t");
    check_closed(
        compiler,
        application,
        lists,
        concat!(
            "(ByteCounter 0, ByteCounter 255, true, true, true, 3, true, ",
            "ByteCounter 7, ByteCounter 0, ByteCounter 8, Entry ( ByteCounter 0, ",
            "Entry ( ByteCounter 255, Entry ( ByteCounter 42, Empty ) ) ))\n"
        ),
    );
    let wide = format!(
        "{HEADER}Wide is ModNat (0 ..= 340282366920938463463374607431768211455)
retain is fn (x : Wide) -> Wide
  x
highest is retain (Wide 340282366920938463463374607431768211455)
(highest + (Wide 1), (Wide 0) - (Wide 1))\n"
    );
    check_closed(
        compiler,
        application,
        &wide,
        "(Wide 0, Wide 340282366920938463463374607431768211455)\n",
    );
    reject(
        compiler,
        "Wide is ModNat (0 ..= 340282366920938463463374607431768211455)\nWide 340282366920938463463374607431768211456",
    );
    let header = "Digit is ModNat (0 ..= 9)\nOther is ModNat (0 ..= 9)\n";
    let good = "((Digit 2) - (Digit 9), (Digit 7) * (Digit 8), 12345678901234567890123456789012345 modulo Digit, (Digit 7) <=> (Digit 2), negate (Digit 4))";
    check_closed(
        compiler,
        application,
        &format!("{HEADER}{header}{good}\n"),
        "(Digit 3, Digit 6, Digit 5, Greater, Digit 6)\n",
    );
    for bad in [
        "Digit 10",
        "Digit (-1)",
        "Digit true",
        "(Digit 1) + (Other 1)",
        "(Digit 1) = (Other 1)",
        "(Digit 1) < 3",
        "x : List Digit is Entry (Other 0, Empty)\nx",
        "x : List Digit is Empty\ny : List Other is Empty\nx = y",
        "(Digit 1) ^ (Digit 2)",
        "4 modulo Missing",
    ] {
        reject(compiler, &format!("{header}{bad}"));
    }
}

// TOPAL-COMPILER-MODULAR-CONSTRUCTION-001.
fn checked_modular(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/modular-checked-construction.t");
    check_closed(
        compiler,
        application,
        source,
        concat!(
            "(ByteCounter 255, Error ( domain is root.ByteCounter(Int), code is out-of-range ), ",
            "out-of-range, root.ByteCounter(Int), Some (line is 10, column is 15))\n"
        ),
    );
    let ir = translate(compiler, source);
    assert_eq!(ir.matches("call ptr @number.validate(").count(), 1);
    assert!(ir.contains("i64 10, i64 15)"));
    let inspect = format!(
        "{HEADER}Limits is 0 ..= 7
Index is ModNat Limits
make is fn (n : Int) -> Result (Index, lang arithmetic ArithmeticErrorCode)
  Index n
retain is fn (x : Result (Index, lang arithmetic ArithmeticErrorCode)) -> Result (Index, lang arithmetic ArithmeticErrorCode)
  x
read is fn (x : Result (Index, lang arithmetic ArithmeticErrorCode)) -> Index
  x
    Ok n then n
    Error problem then Index 0
(retain (make 7), read (make 6), read (make -1))\n"
    );
    check_closed(
        compiler,
        application,
        &inspect,
        "(Index 7, Index 6, Index 0)\n",
    );
    for bad in [
        source.replace("ModNat ByteRange", "ModNat Missing"),
        source.replace("0 ..= 255", "1 ..= 255"),
        source.replace("0 ..= 255", "0 .. 255"),
        source.replace(
            "ByteRange is 0 ..= 255\nByteCounter is ModNat ByteRange",
            "ByteCounter is ModNat ByteRange\nByteRange is 0 ..= 255",
        ),
        source.replace("ByteCounter value", "ByteCounter false"),
        source.replace("ByteCounter value", "ByteCounter 256"),
        source.replace("ModNat ByteRange", "ModNat ByteRange 1"),
        source.replace("0 ..= 255", "0 ..= limit"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-CONSTRAINT-VALIDATE-001 and
// TOPAL-COMPILER-CONSTRAINT-FUNDAMENTAL-BASES-001.
fn constraints(compiler: &Path, application: &Path) {
    let integers =
        include_str!("../../../../examples/language/constraints-and-derived-capabilities.t");
    let bases = include_str!("../../../../examples/language/constraint-fundamental-bases.t");
    check_closed(
        compiler,
        application,
        integers,
        "(3, true, true, 5, Error ( domain is root.Positive(Int), code is out-of-range ))\n",
    );
    check_closed(
        compiler,
        application,
        bases,
        concat!(
            "(true, \"Topal\", Rational ( 3, 2 ), true, ",
            "Error ( domain is root.Pass(Boolean), code is out-of-range ), \"native\", ",
            "Error ( domain is root.Nonempty(String), code is out-of-range ), Rational ( 1, 2 ), ",
            "Error ( domain is root.PositiveRational(Rational), code is out-of-range ), 9, ",
            "Error ( domain is root.Small(Nat), code is out-of-range ))\n"
        ),
    );
    let ir = translate(compiler, integers);
    assert_eq!(ir.matches("call ptr @predicate.Positive(").count(), 1);
    assert!(ir.contains("ptr @constraint.Positive.domain, i64 12, i64 12)"));
    let ir = translate(compiler, bases);
    assert_eq!(ir.matches("call ptr @constraint.validate(").count(), 4);
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}Limit is Int constraint {{ x }} x < -12345678901234567890\nLimit -12345678901234567891\n"
        ),
        "-12345678901234567891\n",
    );
    for bad in [
        "Positive is Int constraint { x } x > 0\nPositive 0",
        "Positive is Int constraint { x } x > 0\nPositive -1",
        "Positive is Int constraint { x } x > 0\nn : Positive is Positive 1 - 2\nn",
        "Positive is Int constraint { x } x > 0\nPositive true",
        "Positive is Int constraint { x } x + 1\ntrue",
        "Limit is Int constraint { x } x < -15\nLimit -14",
        "Small is Nat constraint { x } x < 10\nSmall 10",
        "Pass is Boolean constraint { value } value\nPass false",
        "Name is String constraint { value } value != \"\"\nName \"\"",
        "Positive is Rational constraint { x } x > 0\nPositive (Rational (-1, 2))",
        "A is Int constraint { x } x > 0\nB is Int constraint { x } x > 1\nb : B is A 1\nb",
    ] {
        reject(compiler, bad);
    }
}

// TOPAL-COMPILER-STRUCTURAL-COMPARISON-001.
fn structural_order(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/equality-and-ordering.t"),
        "(true, true, true, true)\n",
    );
    let program = format!(
        "{HEADER}a is (1, 999) < (2, 0)
b is (2, -1) > (1, 0)
c is (2, 7) <= (2.0, 7)
d is (3, 5) >= (3, 6)
e is (0, (1.5, 0)) <=> (0, (2, -1))
f is (n is 1, s is \"a\") != (s is \"b\", n is 1.0)
(a, b, c, d, e, f)\n"
    );
    check_closed(
        compiler,
        application,
        &program,
        "(true, true, true, false, Less, true)\n",
    );
    let ir = translate(compiler, &program);
    check_closed(
        compiler,
        application,
        &format!("{HEADER}(n : Int is 1) = (n is 1.0)\n"),
        "true\n",
    );
    assert!(ir.contains("br i1 %continue."));
    assert!(ir.contains(" = phi i32 ["));
    for bad in [
        "(1, 2) < (3, false)",
        "(1, (2, 3)) > ((1, 2), 3)",
        "(1, 2) < (1, 2, 3)",
        "(x is 1, y is 2) = (x is 1, z is 2)",
        "(x is 1, x is 2) = (x is 1, y is 2)",
        "(x is 1, y is true) != (y is 1, x is 1)",
    ] {
        reject(compiler, bad);
    }
}

fn reject(compiler: &Path, bad: &str) {
    let output = run(compiler, format!("{HEADER}{bad}\n").as_bytes());
    assert_eq!(output.status.code(), Some(65), "{bad}");
    assert!(output.stdout.is_empty(), "{bad}");
}

fn invalid_operations(compiler: &Path) {
    for bad in [
        "x : Rational is true\nx",
        "v is 0.5\nx : Int is v\nx",
        "f is fn (x : Rational) -> Int\n  n : Int is x\n  n\nf 0.5",
        "1.",
        ".5",
        "00.7",
        "1._23",
        "1.1_23",
        "1.123_",
        "1.123_4567",
        "1.2.3",
        "1.2-3",
        "1 / 0",
        "1 / -0.00",
        "1 / 0.000",
        "0 / (Rational (0, 2))",
        "Rational (1, 0)",
        "Rational (-0, -0)",
        "Rational (1.0, 2)",
        "Rational (1, 2.0)",
        "1.0 % 2",
        "2 /% 1.0",
        "2.0 = true",
        "false != 2.0",
        "1.0 + false",
        "true / 2",
        "zero Boolean",
        "x is 2\nRational (1, x)",
        "x is 2.0\n1 / x",
    ] {
        reject(compiler, bad);
    }
}

// TOPAL-NUM-RATIONAL-INT-EXACT-001. A proof on one initializer
// must not change the result type of ordinary division.
fn narrowing(compiler: &Path, application: &Path) {
    // TOPAL-NUM-INT-RATIONAL-CONVERT-001. A named Int needs no
    // divisor check. Exercise both explicit and contextual embedding.
    check_closed(
        compiler,
        application,
        &format!("{HEADER}n is -80\nRational n\n"),
        "Rational ( -80, 1 )\n",
    );
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}embed is fn (n : Int) -> Rational\n  n\nexplicit is fn (n : Nat) -> Rational\n  Rational n\nr : Rational is 123456789012345678901234567890\n(embed -12, explicit 42, r)\n"
        ),
        "(Rational ( -12, 1 ), Rational ( 42, 1 ), Rational ( 123456789012345678901234567890, 1 ))\n",
    );
    let shared = include_str!("../../../../examples/language/exact-rational-int-narrowing.t");
    check_closed(compiler, application, shared, "(50, -3)\n");
    let ir = translate(compiler, shared);
    assert_eq!(ir.matches("call ptr @ratio.new(").count(), 2);
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}a : Int is 0 / -3\nb : Int is 0xFF / -0b11\nc : Int is Rational (-123_210, -111)\nd : Int is -3.50e1\ne : Int is 123456789012345678901234567890 / 10\nf : Int is 999_999 / 9\ng : Int is Rational -12\n(a, b, c, d, e, f, g, 9 / 3)\n"
        ),
        "(0, -85, 1110, -35, 12345678901234567890123456789, 111111, -12, Rational ( 3, 1 ))\n",
    );
    check_closed(
        compiler,
        application,
        &format!("{HEADER}f is fn (x : Int) -> Int\n  n : Int is 4.00\n  x + n\nf 2\n"),
        "6\n",
    );
    for bad in [
        "1 / 3",
        "-9 / 2",
        "1 / 100",
        "9 / 0",
        "999_998 / 9",
        "123_211 / 111",
        "0.001",
        "-0.1",
        "12e-1",
        "Rational (7, 3)",
        "Rational (2, 1) + 0.5",
        "Rational 1 + 0.5",
        "10 / 2 + 0.5",
        "123456789012345678901234567891 / 10",
        "999999999999999999999999999999 / 1000000000000000000000000000000",
        "1 / 2 + 1",
        "3e-1",
        "Rational (99, 100)",
    ] {
        reject(compiler, &format!("a : Int is 10 / 2\nb : Int is {bad}\nb"));
    }
}

// TOPAL-NUM-RATIONAL-LITERAL-001. Check the exponent-only form
// separately so a decimal point cannot mask a missing dependency.
fn decimal_literals(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        &format!("{HEADER}(3e2, 1E-2, -12e+1, 0e99_999_999_999_999_999_999, 1e0)\n"),
        "(Rational ( 300, 1 ), Rational ( 1, 100 ), Rational ( -120, 1 ), Rational ( 0, 1 ), Rational ( 1, 1 ))\n",
    );
    check_closed(
        compiler,
        application,
        &format!("{HEADER}(-0.25E+2, 1_234.567_89e-1, 1.25e-2, 1e20, 1.0E-0 = 1)\n"),
        "(Rational ( -25, 1 ), Rational ( 123456789, 1000000 ), Rational ( 1, 80 ), Rational ( 100000000000000000000, 1 ), true)\n",
    );
    let hex = translate(compiler, &format!("{HEADER}0xE0E0\n"));
    assert!(!hex.contains("@ratio.new"));
    check_closed(
        compiler,
        application,
        &format!("{HEADER}one (Rational)\n"),
        "Rational ( 1, 1 )\n",
    );
    for bad in [
        "2e",
        "1e+",
        "1E-",
        "1.E2",
        "1e01",
        "1e-01",
        "1e-+2",
        "1e--0",
        "1e+-0",
        "1e++3",
        "1e.2",
        "2.0e3e1",
        "2e1_2",
        "0e1_",
        "1e_1",
        "e2",
        ".1e3",
        "1.1_2e1",
        "3 / 0.000e2",
    ] {
        reject(compiler, bad);
    }
}

// TOPAL-NUM-POW-001, TOPAL-NUM-RAT-POW-001, TOPAL-NUM-RAT-NEG-POW-001.
fn powers(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/exact-arithmetic.t"),
        "(Rational ( 493827156049382715604938271565, 4 ), Rational ( 3, 4 ), 65536)\n",
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/rational-exponentiation.t"),
        "(Rational ( 27, 8 ), Rational ( 1, 1 ))\n",
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/rational-negative-exponent.t"),
        "Rational ( 4, 9 )\n",
    );
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}raise is fn (x : Int, n : Nat) -> Int\n  x ^ n\n(0 ^ 0, -2 ^ 3, 2 raise 80, -1 ^ 18446744073709551617, 2 + 3 ^ 2)\n"
        ),
        "(1, -8, 1208925819614629174706176, -1, 25)\n",
    );
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}raise is fn (x : Rational, n : Nat) -> Rational\n  x ^ n\n(-0.5 ^ -3, (Rational (-2, 3)) ^ -3, raise (-1.5, 2), -1.5 raise 2)\n"
        ),
        "(Rational ( -8, 1 ), Rational ( -27, 8 ), Rational ( 9, 4 ), Rational ( 9, 4 ))\n",
    );
    // TOPAL-SYN-ORDER-001. A positive argument admits both classifiers.
    let natural = "choose is fn (x : Nat, y : Nat) -> Int\n  1\n";
    let integer = "choose is fn (x : Int, y : Int) -> Int\n  2\n";
    let calls =
        "a : Nat is 7\n(3 choose 4, choose (3, 4), a choose a, -1 choose 4, choose (3, -1))\n";
    check_closed(
        compiler,
        application,
        &format!("{HEADER}{natural}{integer}{calls}"),
        "(1, 1, 1, 2, 2)\n",
    );
    check_closed(
        compiler,
        application,
        &format!("{HEADER}{integer}{natural}{calls}"),
        "(2, 2, 2, 2, 2)\n",
    );
    for bad in [
        "raise is fn (x : Int, n : Nat) -> Int\n  x ^ n\n2 raise -1",
        "0.0 ^ -1",
        "-0.00 ^ -2",
        "2 ^ -1",
        "3 ^ 2.0",
        "3.0 ^ 2.0",
        "n is -1\n2 ^ n",
        "f is fn (x : Rational) -> Rational\n  x ^ -1\nf 0.0",
        "1.5 ^ true",
    ] {
        reject(compiler, bad);
    }
}
