//! TOPAL-SYN-CONTEXT-001, TOPAL-NAMESPACE-ROOT-001,
//! TOPAL-NAMESPACE-DIAGNOSTIC-001 and TOPAL-SELF-COMP-001.
use super::{check_closed, run};
use std::path::Path;

// Transport only the explicitly reviewed units. The compiler parses
// the two headers, checks publication and resolves the full path.
fn request(entry: &str, path: &str, source: &str) -> String {
    for s in [entry, source] {
        assert!(!s.contains("\"unit"));
    }
    format!("topal-files-v1\napplication unit\"{entry}\"unit\nmodule {path} unit\"{source}\"unit\n")
}

pub(super) fn check(compiler: &Path, application: &Path) {
    for source in [
        include_str!("../../../../examples/debugger/basic-history.t"),
        include_str!("../../../../examples/debugger/expression-stepping.t"),
        include_str!("../../../../examples/debugger/documentation-help.t"),
    ] {
        check_closed(compiler, application, source, "42\n");
    }
    let entry = include_str!("../../../../examples/applications/module-loading/application.t");
    let math = include_str!("../../../../examples/applications/module-loading/math.t");
    let nested =
        include_str!("../../../../examples/applications/nested-module-loading/application.t");
    let emit =
        include_str!("../../../../examples/applications/nested-module-loading/logger/emit.t");
    check_closed(compiler, application, &request(entry, "math", math), "42\n");
    super::inventory::program(entry);
    super::inventory::dependency(math);
    check_closed(
        compiler,
        application,
        &request(nested, "logger emit", emit),
        "42\n",
    );
    super::inventory::program(nested);
    super::inventory::dependency(emit);
    check_closed(
        compiler,
        application,
        &request(entry, "math", &math.replace("40", "41")),
        "43\n",
    );
    check_closed(
        compiler,
        application,
        &request(
            &nested.replace("logger emit answer", "my other module value"),
            "my other module",
            &emit.replace("answer is 42", "value is 23"),
        ),
        "23\n",
    );
    for bad in [
        include_str!("../../../../examples/debugger/failing-history.t"),
        include_str!("../../../../examples/language-diagnostics/generator-consumed.t"),
        include_str!(
            "../../../../examples/language-diagnostics/custom-generator-yield-after-close.t"
        ),
    ] {
        let out = run(compiler, bad.as_bytes());
        assert_eq!(out.status.code(), Some(65), "{bad}");
        assert!(out.stdout.is_empty());
        super::inventory::diagnostic(bad);
    }
    for bad in [
        format!("{}42 ### trailing\n", super::HEADER),
        format!("{}## missing marker\n42\n", super::HEADER),
        request(entry, "math", &math.replace("pub ", "")),
        request(
            &entry.replace("answer", "bad"),
            "math",
            &math.replace("private-value", "bad"),
        ),
        request(
            &entry.replace("math answer", "math private-value"),
            "math",
            math,
        ),
        request(&entry.replace("math answer", "answer"), "math", math),
        request(nested, "emit", emit),
        request(nested, "logger other", emit),
        request(nested, "logger emit", &emit.replace("v0.1", "v0.2")),
        request(&entry.replace("v0.1", "v0.2"), "math", math),
        request(entry, "math", math) + "trailing\n",
        request(entry, "math", &math.replace("40", "missing")),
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
