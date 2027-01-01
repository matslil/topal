//! TOPAL-COMPILER-FUNCTION-AGGREGATE-001 and
//! TOPAL-COMPILER-FUNCTION-AGGREGATE-CAPTURE-001.
use super::{Entry, HEADER, check_closed, publish, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    for (program, answer) in [
        (
            "increase is fn (value : Int) -> Int\n  value + 1\noperation : Function is increase\noperation 41",
            "42\n",
        ),
        (
            "offset is 2\noperation : Function is { value } value + offset\np is (action is operation, input is 40)\n((p action) (p input), p input)",
            "(42, 40)\n",
        ),
        (
            "make is fn (offset : Int) -> (Function, Int)\n  operation : Function is { x } x + offset\n  (operation, 40)\napply : Function is { (op, x) } op x\n(apply (make 2), apply (make 4))",
            "(42, 44)\n",
        ),
    ] {
        check_closed(compiler, application, &format!("{HEADER}{program}"), answer);
    }
    for (program, answer) in [
        (
            include_str!("../../../../examples/language/function-aggregate-boundaries.t"),
            "(42, 42, 42, 42)\n",
        ),
        (
            include_str!("../../../../examples/language/function-environment-boundaries.t"),
            "(42, \"context\", 9, \"root\", (2, \"context-pair\"), (7, \"root-pair\"), (42, \"context\", 9, \"root\", (2, \"context-pair\"), (7, \"root-pair\")), 48, 49, (49, 50))\n",
        ),
        (
            include_str!("../../../../examples/language/function-aggregate-packaged-fields.t"),
            "(42, 42, 42)\n",
        ),
        (
            include_str!("../../../../examples/language/escaping-nested-function-environments.t"),
            "(43, 44, 45, 46, 47, (7, \"seven\"))\n",
        ),
        (
            include_str!("../../../../examples/language/repeated-function-aggregate-patterns.t"),
            "(42, 42, 42)\n",
        ),
        (
            include_str!(
                "../../../../examples/language/repeated-captured-function-aggregate-patterns.t"
            ),
            "(42, 42, 42)\n",
        ),
        (
            include_str!("../../../../examples/language/capturing-function-aggregate-boundaries.t"),
            "((42, 40), (42, 40), 42, 42)\n",
        ),
    ] {
        check_closed(compiler, application, program, answer);
        let ir = translate(compiler, program);
        let calls: Vec<_> = ir
            .split("define internal fastcc ")
            .filter(|section| section.lines().next().unwrap().contains("@f.exact."))
            .map(|section| section.split_once("\n}").unwrap().0)
            .collect();
        assert!(!calls.is_empty());
        for body in calls {
            assert!(
                body.lines()
                    .filter(|line| line.contains(" = call "))
                    .all(|line| line.split_once('(').unwrap().0.contains('@')),
                "{body}"
            );
        }
    }
    // TOPAL-COMPILER-ANONYMOUS-REPEATED-CAPTURED-FUNCTION-AGGREGATE-001.
    let repeat = include_str!(
        "../../../../examples/language/repeated-captured-function-aggregate-patterns.t"
    );
    for bad in [
        repeat.replace("compare-records (1, 1)", "compare-records (1, 2)"),
        repeat.replace("compare-nested (21, 21)", "compare-nested (21, 20)"),
    ] {
        let ir = translate(compiler, &bad);
        assert!(ir.contains("icmp eq i32"));
        assert!(ir.contains("call i1 @equal(ptr %cap."));
        publish(&ir, application, Entry::Closed).unwrap();
        let out = run(application, b"");
        assert_eq!(out.status.code(), Some(65));
        assert!(out.stdout.is_empty());
        assert_eq!(
            out.stderr,
            b"error[E-ANONYMOUS-PATTERN-IDENTITY]: repeated pattern values differ\n"
        );
    }
    let source =
        include_str!("../../../../examples/language/capturing-function-aggregate-boundaries.t");
    let ir = translate(compiler, source);
    assert!(ir.contains("call fastcc {{i32, i32, ptr, i32, i32, i32}, ptr, ptr}"));
    for bad in [
        source.replace("value * factor", "value * missing"),
        source.replace("value is 20", "value is operation"),
        source.replace("package scale", "package missing"),
        source.replace("apply-one package", "apply-one 2"),
    ] {
        let out = run(compiler, bad.as_bytes());
        assert_eq!(out.status.code(), Some(65), "{bad}");
        assert!(out.stdout.is_empty());
    }
}

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}
