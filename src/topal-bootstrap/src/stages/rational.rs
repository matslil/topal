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
    powers(compiler, application);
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
    for bad in [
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
        let output = run(compiler, format!("{HEADER}{bad}\n").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty(), "{bad}");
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
        let output = run(compiler, format!("{HEADER}{bad}\n").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty(), "{bad}");
    }
}
