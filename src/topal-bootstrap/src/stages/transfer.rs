//! TOPAL-COMPILER-LIBRARY-DEPENDENCY-001, TOPAL-COMPILER-NAT-ARITHMETIC-001,
//! TOPAL-COMPILER-CONSTRAINT-FUNDAMENTAL-BASES-001, TOPAL-TYPE-RESULT-PROJECT-001.
use super::{Entry, HEADER, check_closed, publish, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    let std = "use library std (version is v0.1)\n";
    let advent = "use library advent-of-code (version is v0.1)\n";
    let both = format!("{HEADER}{std}{advent}42\n");
    let plain = translate(compiler, &format!("{HEADER}42\n"));
    assert_eq!(translate(compiler, &both), plain);
    assert_eq!(
        translate(compiler, &format!("{HEADER}{advent}{std}42\n")),
        plain
    );
    for invalid in [
        format!("{HEADER}{std}{std}42\n"),
        format!("{HEADER}{std}{advent}{std}42\n"),
        format!("{HEADER}x is 42\n{std}x\n"),
        format!("{HEADER}{std}std text lines\n"),
        format!("{HEADER}{std}member? is 1\npredicate-member\n"),
        format!("{HEADER}{std}predicate-member is 1\nmember?\n"),
        both.replace("v0.1)", "v0.3)"),
        both.replace("std", "unknown"),
        both.replace("std (version is v0.1)", "std (version is v0.2)"),
        both.replace("std (version", "std (extra is 1, version"),
    ] {
        reject(compiler, &invalid);
    }

    let assertion = format!(
        "{HEADER}{std}Pass is Boolean constraint {{ value }} value = true\nidentity is fn (value : Boolean) -> Boolean\n  value\nchecked : Pass is Pass (identity true)\nchecked\n"
    );
    check_closed(compiler, application, &assertion, "true\n");
    reject(compiler, &assertion.replace("(identity true)", "false"));
    reject(compiler, &assertion.replace("(identity true)", "1"));
    reject(
        compiler,
        &assertion.replace("value = true", "value = false"),
    );
    let failed = translate(
        compiler,
        &assertion.replace("identity true", "identity false"),
    );
    assert_eq!(failed.matches("call ptr @predicate.Pass(").count(), 1);
    publish(&failed, application, Entry::Closed).unwrap();
    let result = run(application, b"");
    assert_eq!(result.status.code(), Some(1));
    assert_eq!(
        result.stdout,
        b"Error ( domain is root.Pass(Boolean), code is out-of-range )\n"
    );
    assert!(result.stderr.is_empty());

    let packet = include_str!("../../../../examples/data-transfer/packet-filter.t");
    check_closed(
        compiler,
        application,
        packet,
        "(41, true, true, true, true, true, true, true, true)\n",
    );
    let code = translate(compiler, packet);
    assert_eq!(code.matches("call ptr @predicate.Pass(").count(), 8);
    assert!(code.contains("call ptr @f..int.add("));
    for field in [0, 3, 6] {
        let mut parts = ["96", "0", "14", "14", "20", "34", "20"];
        parts[field] = "-1";
        reject(
            compiler,
            &packet.replace("96, 0, 14, 14, 20, 34, 20", &parts.join(", ")),
        );
    }
    let short = packet.replace("96, 0, 14, 14", "53, 0, 14, 14");
    let code = translate(compiler, &short);
    publish(&code, application, Entry::Closed).unwrap();
    let result = run(application, b"");
    assert_eq!(result.status.code(), Some(1));
    assert_eq!(
        result.stdout,
        b"Error ( domain is root.Pass(Boolean), code is out-of-range )\n"
    );
}

fn reject(compiler: &Path, source: &str) {
    let output = run(compiler, source.as_bytes());
    assert_eq!(output.status.code(), Some(65), "{source}");
    assert!(output.stdout.is_empty());
}

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}
