//! TOPAL-COMPILER-GENERATOR-*-001. Exercise the same closed inputs
//! after bootstrap and after the Topal compiler rebuilds itself.
use super::{check_closed, run, translate};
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
    examples(compiler, application);
    ordering(compiler, application);
}

fn examples(compiler: &Path, application: &Path) {
    for (source, expected) in [
        (
            include_str!("../../../../examples/language/custom-generator-enum-values.t"),
            "Second\n",
        ),
        (
            include_str!("../../../../examples/language/custom-single-yield-generator.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-multiple-yield-generator.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-local-binding.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-suspension.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-early-return.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-resume-binding.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-string-input.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-string-yield.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-discard-between-yields.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-unit-values.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-final-character.t"),
            "\"R\"\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-string-return.t"),
            "\"done\"\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-explicit-return.t"),
            "\"done\"\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-return-after-yield.t"),
            "\"done\"\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-boolean-values.t"),
            "false\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-int-values.t"),
            "1000000000000000000000000000000\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-rational-values.t"),
            "Rational ( 2, 3 )\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-nat-values.t"),
            "8\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-optional-values.t"),
            "None\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-comparison-values.t"),
            "Greater\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-product-values.t"),
            "(8, \"done\")\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }
}

fn ordering(compiler: &Path, application: &Path) {
    let once = include_str!("../../../../examples/language/custom-single-yield-generator.t");
    let early = include_str!("../../../../examples/language/custom-generator-early-return.t");
    let twice = include_str!("../../../../examples/language/custom-generator-suspension.t");
    let ir = translate(compiler, twice);
    let first = ir.find("%x.suspended-value-1 =").unwrap();
    let local = ir.find("%x.copy =").unwrap();
    let next = ir.find("%x.suspended-value-2 =").unwrap();
    assert!(first < local && local < next);
    assert!(!translate(compiler, early).contains("suspended-value"));
    let additions = include_str!("../../../../examples/language/custom-generator-int-values.t");
    let ir = translate(compiler, additions);
    let answer = ir
        .split_once("define internal ptr @f..answer(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    let calls: Vec<_> = answer
        .lines()
        .filter(|line| line.contains("@f..int.add("))
        .collect();
    assert_eq!(calls.len(), 2);
    assert!(calls[0].contains("%x.suspended-value-1"));
    assert!(calls[1].contains("%x.initial"));
    let natural = include_str!("../../../../examples/language/custom-generator-nat-values.t");
    let string = include_str!("../../../../examples/language/custom-generator-string-yield.t");
    let ir = translate(compiler, string);
    assert_eq!(
        ir.matches("call i64 @size(ptr %x.suspended-value-").count(),
        2
    );
    check_closed(
        compiler,
        application,
        &once.replace("\"T\"", "\"æ\""),
        "()\n",
    );
    for bad in [
        once.replace("resumes Unit", "resumes Boolean"),
        once.replace("once \"T\"", "once \"TT\""),
        once.replace("yield initial", "yield missing"),
        once.replace("generated foreach", "missing foreach"),
        once.replace("  _ is String character", "  _ is String initial"),
        once.replace("  ()", "  true"),
        early.replace("String character", "not character"),
        early.replace("String character", "character + 2"),
        once.replace("generated is", "once is"),
        once.replace("yield initial", "yield \"ab\""),
        natural.replace("initial + 1", "initial + -8"),
        natural.replace("initial + 1", "initial + 1 - 20"),
        string.replace("yield \"\"", "yield suspended-value-1"),
        string.replace("  ()", "  suspended-value-1"),
        format!("{once}\ngenerated foreach {{ again }}\n  _ is String again\n"),
        once.split_once("generated foreach").unwrap().0.to_owned(),
        twice.replace("yield initial", "yield copy"),
    ] {
        let rejected = run(compiler, bad.as_bytes());
        assert_eq!(rejected.status.code(), Some(65), "{bad}");
        assert!(rejected.stdout.is_empty());
    }
}
