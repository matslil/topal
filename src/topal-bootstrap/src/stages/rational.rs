//! TOPAL-COMPILER-EXACT-001, TOPAL-SYN-NUM-001.
use super::{HEADER, check_closed, run, translate};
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
    assert!(!comparison.contains("@pair("));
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
