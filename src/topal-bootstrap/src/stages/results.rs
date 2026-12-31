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
    decisions(compiler, application);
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
    assert!(ir.contains("store i32 2, ptr %code"));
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
    assert!(original.starts_with("%r."));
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
