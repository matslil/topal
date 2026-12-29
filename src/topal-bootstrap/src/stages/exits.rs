//! TOPAL-FUNCTION-RETURN-001. Compare observable results and the
//! unoptimized function body, including evaluation that must be absent.
use super::{check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    decision_subjects(compiler, application);
}

fn function<'a>(module: &'a str, name: &str) -> &'a str {
    module
        .split_once(&format!("define internal ptr @f.{name}("))
        .expect("missing definition")
        .1
        .split_once("\n}")
        .expect("missing end of function")
        .0
}

fn reject(compiler: &Path, source: &str) {
    let output = run(compiler, source.as_bytes());
    assert_eq!(output.status.code(), Some(65), "{source}");
    assert!(output.stdout.is_empty());
}

// TOPAL-COMPILER-LEXICAL-RETURN-DECISION-SUBJECT-001,
// TOPAL-COMPILER-LEXICAL-RETURN-EXHAUSTIVE-BOOLEAN-SUBJECT-001,
// TOPAL-COMPILER-LEXICAL-RETURN-COMPARISON-DECISION-SUBJECT-001,
// TOPAL-COMPILER-LEXICAL-RETURN-COMPLETE-DECISION-SUBJECT-001,
// TOPAL-COMPILER-LEXICAL-RETURN-FALLBACK-DECISION-SUBJECT-001.
fn decision_subjects(compiler: &Path, application: &Path) {
    let boolean =
        include_str!("../../../../examples/language/function-return-exhaustive-boolean-subject.t");
    let comparisons =
        include_str!("../../../../examples/language/function-return-comparison-decision-subject.t");
    let fallback =
        include_str!("../../../../examples/language/function-return-fallback-decision-subject.t");
    let complete =
        include_str!("../../../../examples/language/function-return-complete-decision-subject.t");
    for source in [
        include_str!("../../../../examples/language/function-return-decision-subject.t"),
        boolean,
        comparisons,
        fallback,
    ] {
        check_closed(compiler, application, source, "42\n");
        let ir = translate(compiler, source);
        let body = function(&ir, "answer");
        assert_eq!(body.matches("call ptr @f..int.add(").count(), 1);
        assert_eq!(body.matches("ret ptr").count(), 1);
        assert!(!body.contains("br i1"));
        assert!(!ir.contains("c\"1000\""));
    }
    check_closed(compiler, application, complete, "(40, 41, 42)\n");
    for bad in [
        boolean.replace("true then true", "false then true"),
        boolean.replace("true then true", "true then"),
        boolean.replace("return value + 1", "return false"),
        boolean.replace("true then true", "true then true\n    otherwise false"),
        comparisons.replace("    otherwise 2\n", ""),
        comparisons.replace("< 0 then", "< then"),
        fallback.replace("otherwise 2", "otherwise"),
        complete.replace("    None then 0\n", ""),
        complete.replace("Some payload", "Some"),
        complete.replace("Entry (first, rest)", "Entry (first)"),
    ] {
        reject(compiler, &bad);
    }
}
