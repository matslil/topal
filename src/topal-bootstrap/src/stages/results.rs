//! TOPAL-COMPILER-RESULT-001 and TOPAL-TYPE-RESULT-001.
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
    division(compiler, application);
    construction(compiler, application);
    powers(compiler, application);
    validation(compiler, application);
    modulo(compiler, application);
    fields(compiler, application);
    decisions(compiler, application);
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/tuple-decision-results.t"),
        "((42, \"true\"), (0, \"false\"), (-2, \"negative\"), (2, \"nonnegative\"), (-1, \"less\"), (1, \"right\"), (7, \"some\"), (0, \"none\"), (Rational ( 1, 2 ), \"ok\"), (Rational ( 0, 1 ), \"error\"))\n",
    );
    let shared = include_str!("../../../../examples/language/result-success.t");
    check_closed(compiler, application, shared, "Rational ( 3, 2 )\n");
    let code = "lang arithmetic ArithmeticErrorCode";
    let rat = format!("Result (Rational, {code})");
    let int = format!("Result (Int, {code})");
    let nat = format!("Result (Nat, {code})");
    let pass = format!(
        "{HEADER}wrap is fn (value : Rational) -> {rat}
  value
keep is fn (r : {rat}) -> {rat}
  r
prefer-left is fn (a : {rat}, b : {rat}) -> {rat}
  a
x is wrap 1.5
y : {rat} is 0.5
(keep x, x prefer-left y, y prefer-left x)\n"
    );
    check_closed(
        compiler,
        application,
        &pass,
        "(Rational ( 3, 2 ), Rational ( 3, 2 ), Rational ( 1, 2 ))\n",
    );
    let ir = translate(compiler, &pass);
    assert_eq!(ir.matches("define internal ptr @result.text(").count(), 1);
    let codes = include_str!("../../../../examples/language/arithmetic-error-codes.t");
    assert!(!translate(compiler, codes).contains("@result.text("));
    assert_eq!(ir.matches("store i64 0, ptr %success").count(), 2);
    let branches = format!(
        "{HEADER}sign is fn (positive : Boolean) -> {int}
  positive
    true then 1
    false then -1
count is fn (n : Nat) -> {nat}
  return n
value : {int} is 42
(sign true, sign false, count 7, value)\n"
    );
    check_closed(compiler, application, &branches, "(1, -1, 7, 42)\n");
    for bad in [
        pass.replace("keep x", "keep true"),
        pass.replace("  r\n", "  true\n"),
        pass.replace("x prefer-left y", "x prefer-left false"),
        branches.replace("true then 1", "true then true"),
        branches.replace("return n", "return -1"),
        branches.replace("value)", "value + 1)"),
        shared.replace(", lang arithmetic ArithmeticErrorCode", ""),
        shared.replace("lang arithmetic ArithmeticErrorCode", "ArithmeticErrorCode"),
        shared.replace("lang arithmetic", "lang generator"),
        shared.replace("ArithmeticErrorCode", "Boolean"),
        shared.replace("Result (Rational,", "Result (Int,"),
        shared.replace("  value\n", "  value / 0.0\n"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty(), "{bad}");
    }
}

// TOPAL-DECISION-RESULT-001, TOPAL-DECISION-ERROR-CODE-001,
// TOPAL-ERROR-FIELD-001 and TOPAL-FUNCTION-RETURN-001.
fn decisions(compiler: &Path, application: &Path) {
    let plain = include_str!("../../../../examples/language/result-decisions.t");
    let qualified = include_str!("../../../../examples/language/error-code-decisions.t");
    let complete = include_str!("../../../../examples/language/exhaustive-error-code-decisions.t");
    let returns =
        include_str!("../../../../examples/language/function-return-result-decision-actions.t");
    check_closed(compiler, application, plain, "(\"ok\", \"error\")\n");
    check_closed(
        compiler,
        application,
        qualified,
        "(\"ok\", \"division by zero\")\n",
    );
    check_closed(compiler, application, complete, "(\"ok\", \"zero\")\n");
    check_closed(compiler, application, returns, "(true, true)\n");
    let ir = translate(compiler, complete);
    assert_eq!(ir.matches("call ptr @f.divide(").count(), 1);
    assert_eq!(ir.matches("switch i32 %result.code").count(), 1);
    assert_eq!(ir.matches("%result.code.slot = getelementptr").count(), 1);
    assert!(ir.contains("result.invalid:\ncall void @corrupt()\nunreachable"));
    let exits = translate(compiler, returns);
    let choose = exits
        .split_once("@f.choose(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    assert_eq!(choose.matches("ret ptr ").count(), 1);
    assert!(choose.contains("phi ptr "));
    assert!(!exits.contains("c\"1000\""));
    let reversed = plain.replace(
        "    Ok value then \"ok\"\n    Error problem then \"error\"",
        "    Error item then \"error\"\n    Ok item then \"ok\"",
    );
    check_closed(compiler, application, &reversed, "(\"ok\", \"error\")\n");
    for bad in [
        plain.replace("Error problem", "Ok problem"),
        plain.replace("Ok value", "Error value"),
        plain.replace("    Ok value then \"ok\"\n", ""),
        plain.replace("    Error problem then \"error\"\n", ""),
        plain.replace("\"error\"", "value"),
        qualified.replace("lang arithmetic division-by-zero", "division-by-zero"),
        qualified.replace(
            "lang arithmetic division-by-zero",
            "lang generator division-by-zero",
        ),
        qualified.replace("division-by-zero", "unknown"),
        qualified.replace("code is", "domain is"),
        complete.replace("out-of-range", "indeterminate"),
        complete.replace(
            "    Error ( code is lang arithmetic out-of-range ) then \"range\"\n",
            "",
        ),
        complete.replace(
            "    Error ( code is lang arithmetic out-of-range )",
            "    Error problem",
        ),
        returns.replace("problem code", "problem other"),
        returns.replace("{ return quotient = quotient }", "true"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty(), "{bad}");
    }
}

// TOPAL-NUM-DYNAMIC-DIVZERO-001 and TOPAL-TYPE-RESULT-PROJECT-001.
fn division(compiler: &Path, application: &Path) {
    let divide = include_str!("../../../../examples/language/result-division-error.t");
    let forward = include_str!("../../../../examples/language/result-error-propagation.t");
    let projection = include_str!("../../../../examples/language/result-success-projection.t");
    let failure = "Error ( domain is root./(Rational,Rational), code is division-by-zero )";
    check_closed(compiler, application, divide, &format!("{failure}\n"));
    check_closed(compiler, application, forward, &format!("{failure}\n"));
    check_closed(
        compiler,
        application,
        projection,
        &format!("(Rational ( 3, 2 ), {failure})\n"),
    );
    let ir = translate(compiler, divide);
    assert!(ir.contains("call ptr @ratio.divide(ptr %x.left, ptr %x.right, i64 8, i64 10)"));
    let altered = divide.replace("  left / right", "  # other / names\n  left /   right");
    let ir = translate(compiler, &altered);
    assert!(ir.contains("call ptr @ratio.divide(ptr %x.left, ptr %x.right, i64 9, i64 12)"));
    assert!(ir.contains("store %topal.ErrorStorage zeroinitializer"));
    assert!(ir.contains("store i32 %number, ptr %code"));
    assert!(ir.contains("call ptr @result.error(ptr @divide.domain, i32 2,"));
    let both = divide.replace(
        "1.0 divide 0.0",
        "message is \"/ ignored /\"\nwhole : Int is 8 / 2\n(whole, 1.0 divide -2.0)",
    );
    check_closed(compiler, application, &both, "(4, Rational ( -1, 2 ))\n");
    let ir = translate(compiler, projection);
    let function = ir
        .split_once("@f.increment-quotient(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    let (before, after) = function.split_once(" = call ptr @f.divide(").unwrap();
    let original = before.lines().last().unwrap().trim();
    assert!(
        original
            .strip_prefix("%r")
            .is_some_and(|id| !id.is_empty() && id.bytes().all(|b| b.is_ascii_digit()))
    );
    let (failure, success) = after.split_once("\nproject.").unwrap();
    assert!(failure.contains("\npropagate."));
    assert!(failure.ends_with(&format!("ret ptr {original}")));
    let read = format!("call ptr @right(ptr {original})");
    assert!(!failure.contains(&read));
    assert!(success.contains(&read));
    for bad in [
        divide.replace("1.0 divide 0.0", "x : Rational is 1.0 divide 0.0\nx"),
        projection.replace(
            "denominator : Rational) -> Result (Rational, lang arithmetic ArithmeticErrorCode)",
            "denominator : Rational) -> Rational",
        ),
        divide.replace("left / right", "left / 0.0"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty(), "{bad}");
    }
}

// TOPAL-ERROR-FIELD-001 and TOPAL-COMPILER-ERROR-OPTIONAL-FIELDS-001.
fn fields(compiler: &Path, application: &Path) {
    let subject = include_str!("../../../../examples/language/error-field-selection.t");
    let composition = include_str!("../../../../examples/language/optional-result-composition.t");
    check_closed(
        compiler,
        application,
        subject,
        "(division-by-zero, root./(Rational,Rational))\n",
    );
    check_closed(
        compiler,
        application,
        composition,
        "(4, 0, root./(Rational,Rational), division-by-zero, None, None, Some (line is 14, column is 10))\n",
    );
    let ir = translate(compiler, composition);
    for field in ["detail", "cause", "source"] {
        assert_eq!(ir.matches(&format!("call ptr @error.{field}(")).count(), 1);
    }
    let success = subject.replace("1.0 divide 0.0", "1.0 divide 1.0");
    let ir = translate(compiler, &success);
    super::publish(&ir, application, super::Entry::Closed).unwrap();
    let output = run(application, b"");
    assert_eq!(output.status.code(), Some(70));
    assert!(output.stdout.is_empty());
    let prefix = subject.split_once("problem is").unwrap().0;
    let observations = format!("{prefix}position is fn (item : Optional SourceLocation) -> Int
  item
    Some point then point line
    None then 0
column-of is fn (item : Optional SourceLocation) -> Int
  item
    None then 0
    Some point then point column
previous is fn (item : Optional Error) -> Boolean
  item
    Some prior then (prior code) = (prior code)
    None then false
origin is fn (item : Result (Rational, lang arithmetic ArithmeticErrorCode)) -> Optional SourceLocation
  item
    Ok value then None SourceLocation
    Error reason then reason source
problem is 1.0 divide 0.0
other is 1.0 divide 2.0
(position (origin problem), column-of (origin problem), position (origin other), previous (problem cause))\n");
    check_closed(compiler, application, &observations, "(8, 10, 0, false)\n");
    for bad in [
        subject.replace("problem domain", "problem other"),
        subject.replace("problem code", "problem line"),
        observations.replace("problem cause", "problem detail"),
        observations.replace("point line", "point code"),
        observations.replace("reason source", "reason cause"),
        subject.replace("problem domain", "(problem cause) = (problem cause)"),
        subject.replace("problem domain", "(problem source) = (problem source)"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty(), "{bad}");
    }
}

// TOPAL-NUM-INT-MODULO-001 and TOPAL-NUM-INT-QUOTIENT-MODULO-001.
fn modulo(compiler: &Path, application: &Path) {
    let program = include_str!("../../../../examples/language/int-euclidean-modulo.t");
    let single = "Error ( domain is root.%(Int,Int), code is division-by-zero )";
    let both = "Error ( domain is root./%(Int,Int), code is division-by-zero )";
    check_closed(
        compiler,
        application,
        program,
        &format!("(2, 3, 2, (-4, 3), (-3, 2), {single}, {both})\n"),
    );
    let success = program.replace(
        "17 modulo 0, 17 quotient-modulo 0",
        "-17 modulo -5, -17 quotient-modulo -5",
    );
    check_closed(
        compiler,
        application,
        &success,
        "(2, 3, 2, (-4, 3), (-3, 2), 3, (4, 3))\n",
    );
    let ir = translate(compiler, program);
    assert!(ir.contains("call ptr @try.modulo(ptr %x.left, ptr %x.right, i64 8, i64 10)"));
    assert!(
        ir.contains("call ptr @try.quotient-modulo(ptr %x.left, ptr %x.right, i64 10, i64 11)")
    );
    let pairs = format!("{HEADER}wrap is fn (left : Int, right : Int) -> Result ((Int, Int), lang arithmetic ArithmeticErrorCode)
  (left, right)
quotient is fn (left : Int, right : Int) -> Result ((Int, Int), lang arithmetic ArithmeticErrorCode)
  left /% right
read is fn (arg : Result ((Int, Int), lang arithmetic ArithmeticErrorCode)) -> (Int, Int)
  arg
    Ok pair then pair
    Error problem then (0, 0)
(read (1 wrap 2), read (-17 quotient 5), read (3 quotient 0))\n");
    check_closed(compiler, application, &pairs, "((1, 2), (-4, 3), (0, 0))\n");
    for bad in [
        program.replace("Int, Int", "Int, Nat"),
        program.replace("left /% right", "left /% 0"),
        program.replace("left % right", "left /% right"),
        program.replace("left /% right", "left % right"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty(), "{bad}");
    }
}

// TOPAL-NUM-INT-CONSTRUCT-001, TOPAL-NUM-NAT-CONSTRUCT-001 and
// TOPAL-NUM-RATIONAL-INT-VALIDATE-001.
fn validation(compiler: &Path, application: &Path) {
    let integer = include_str!("../../../../examples/language/int-checked-construction.t");
    let natural = include_str!("../../../../examples/language/nat-checked-construction.t");
    let half = include_str!("../../../../examples/language/dynamic-rational-int-validation.t");
    let fraction = "Error ( domain is root.Int(Rational), code is not-representable )";
    let range = "Error ( domain is root.Nat(Int), code is out-of-range )";
    check_closed(
        compiler,
        application,
        integer,
        &format!("(7, 6, {fraction})\n"),
    );
    check_closed(
        compiler,
        application,
        natural,
        &format!("(7, 6, {range})\n"),
    );
    check_closed(compiler, application, half, &format!("(50, {fraction})\n"));
    let ir = translate(compiler, integer);
    assert!(ir.contains("call ptr @validate.i(ptr %x.value, i64 8, i64 7)"));
    let ir = translate(compiler, natural);
    assert!(ir.contains("call ptr @validate.n(ptr %x.value, i64 8, i64 7)"));
    let ir = translate(compiler, half);
    let check = ir
        .lines()
        .find(|line| line.contains(" = call ptr @validate.i("))
        .unwrap();
    assert!(check.ends_with("i64 8, i64 17)"));
    assert!(ir.contains(&format!(
        "ret ptr {}\nproject.",
        check.split_once(" = ").unwrap().0
    )));
    for bad in [
        natural.replace("Nat 7", "Nat -7"),
        integer.replace("Int 7", "Int 7.5"),
        integer.replace("Int value", "Int true"),
        half.replace("value / 2", "7 / 2"),
        half.replace("value / 2", "value / 0"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty(), "{bad}");
    }
}

// TOPAL-NUM-RAT-NEG-POW-001. The error belongs to the base.
fn powers(compiler: &Path, application: &Path) {
    let integer = format!(
        "{HEADER}square is fn (value : Int) -> Result (Int, lang arithmetic ArithmeticErrorCode)
  value ^ 2
square -5\n"
    );
    check_closed(compiler, application, &integer, "25\n");
    let power = include_str!("../../../../examples/language/result-negative-power-error.t");
    let zero = "Error ( domain is root.^(Rational,Int), code is division-by-zero )";
    check_closed(compiler, application, power, &format!("{zero}\n"));
    let ir = translate(compiler, power);
    assert!(ir.contains("call ptr @ratio.power(ptr %x.base, ptr %x.exponent, i64 8, i64 3)"));
    let powers = power.replace(
        "0.0 power -1",
        "(-2.0 power -3, 0.0 power 0, 1.5 power 2, 0.0 power -1)",
    );
    check_closed(
        compiler,
        application,
        &powers,
        &format!("(Rational ( -1, 8 ), Rational ( 1, 1 ), Rational ( 9, 4 ), {zero})\n"),
    );
    let bad = power.replace("base ^ exponent", "0.0 ^ -1");
    let output = run(compiler, bad.as_bytes());
    assert_eq!(output.status.code(), Some(65));
    assert!(output.stdout.is_empty());
}

// TOPAL-NUM-RATIONAL-CONSTRUCT-DYNAMIC-001 and
// TOPAL-COMPILER-LEXICAL-RETURN-ERROR-CODE-DECISION-ACTIONS-001.
fn construction(compiler: &Path, application: &Path) {
    let make = include_str!("../../../../examples/language/dynamic-rational-construction.t");
    let actions =
        include_str!("../../../../examples/language/function-return-error-code-decision-actions.t");
    let zero = "Error ( domain is root.Rational(Int,Int), code is division-by-zero )";
    let undefined = "Error ( domain is root.Rational(Int,Int), code is indeterminate )";
    check_closed(
        compiler,
        application,
        make,
        &format!("(Rational ( 1, 2 ), {zero}, {undefined})\n"),
    );
    check_closed(
        compiler,
        application,
        actions,
        "(true, false, true, 0, 3, 4)\n",
    );
    let ir = translate(compiler, make);
    assert!(
        ir.contains("call ptr @ratio.make(ptr %x.numerator, ptr %x.denominator, i64 8, i64 12)")
    );
    assert!(!ir.contains("@ratio.divide("));
    let adjacent = make.replace(
        "  Rational (",
        "  a is \"(\"\n  b is tag\"(\"tag\n  Rational(",
    );
    let ir = translate(compiler, &adjacent);
    assert!(
        ir.contains("call ptr @ratio.make(ptr %x.numerator, ptr %x.denominator, i64 10, i64 11)")
    );
    let closed = make.replace(
        "(1 ratio 2, 1 ratio 0, 0 ratio 0)",
        "x : Int is Rational (60, 12)\n(x, 6 ratio -8)",
    );
    check_closed(compiler, application, &closed, "(5, Rational ( -3, 4 ))\n");
    for bad in [
        make.replace("Rational (numerator, denominator)", "Rational (1, 0)"),
        make.replace("denominator : Int", "denominator : Boolean"),
        make.replace(
            "Rational (numerator, denominator)",
            "Rational (numerator, unknown)",
        ),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty(), "{bad}");
    }
}
