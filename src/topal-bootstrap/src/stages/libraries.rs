//! TOPAL-COMPILER-LIBRARY-SOURCE-001, TOPAL-COMPILER-LIBRARY-MODULE-SELECTION-001,
//! TOPAL-LIB-SOURCE-001 and TOPAL-COMPILER-FUNCTION-INTERFACE-001.
use super::{HEADER, check_closed, run, translate};
use std::fmt::Write;
use std::path::Path;

// The compiler receives the unmodified source bytes of each reviewed
// dependency. The harness does no declaration or overload selection.
pub(super) fn bundle(entry: &str, units: &[(&str, &str)]) -> String {
    assert!(!entry.contains("\"unit"));
    let mut result = format!("topal-files-v1\napplication unit\"{entry}\"unit\n");
    for (scope, source) in units {
        assert!(!source.contains("\"unit"));
        writeln!(result, "library {scope} unit\"{source}\"unit").unwrap();
    }
    result
}

fn publication(compiler: &Path, application: &Path) {
    let source = format!(
        "{HEADER}use library std (version is v0.1)\nanswer is std numbers add\nanswer 40\n"
    );
    let module = format!(
        "{HEADER}private-add is fn (n : Int) -> Int\n  n + 2\npub add is fn (n : Int) -> Int\n  private-add n\n"
    );
    let alias = "std numbers";
    let resolved = bundle(&source, &[(alias, &module)]);
    let ir = translate(compiler, &resolved);
    assert!(ir.contains(" @f.linked-member-"));
    check_closed(compiler, application, &resolved, "42\n");
    check_closed(
        compiler,
        application,
        &bundle(&source, &[(alias, &module.replace("n + 2", "n + 3"))]),
        "43\n",
    );
    let unreachable = format!("{module}unused is fn (q : Unknown) -> Mystery\n  unknown q\n");
    check_closed(
        compiler,
        application,
        &bundle(&source, &[(alias, &unreachable)]),
        "42\n",
    );
    let private = module.replace("pub add", "add");
    let missing = module.replace("private-add n", "unbound n");
    let substitute = source.replace(
        "answer is",
        "unbound is fn (q : Int) -> Int\n  42\nanswer is",
    );
    for bad in [
        bundle(&source, &[(alias, &private)]),
        bundle(&source, &[(alias, &module), (alias, &module)]),
        bundle(&source, &[("std number", &module)]),
        bundle(
            &source.replace("std numbers add", "std numbers private-add"),
            &[(alias, &module)],
        ),
        bundle(
            &source.replace("answer 40", "linked-member-1 40"),
            &[(alias, &module)],
        ),
        bundle(
            &source.replace("use library std (version is v0.1)\n", ""),
            &[(alias, &module)],
        ),
        bundle(&source, &[(alias, &module.replace("v0.1", "v0.2"))]),
        bundle(&substitute, &[(alias, &missing)]),
    ] {
        let out = run(compiler, bad.as_bytes());
        assert_eq!(out.status.code(), Some(65), "{bad}");
        assert!(out.stdout.is_empty());
    }
}

pub(super) fn check(compiler: &Path, application: &Path) {
    publication(compiler, application);

    // TOPAL-COMPILER-SCOPE-PACKAGED-FIELD-001 and
    // TOPAL-COMPILER-TUPLE-RESULT-001. A (Nat, String) pair must
    // retain both operands even though Scope also has a scalar tag.
    let pair = format!(
        "{HEADER}both is fn ((n : Nat, s : String)) -> (Nat, String)\n  (n, s)\nboth (7, \"word\") = (7, \"word\")\n"
    );
    check_closed(compiler, application, &pair, "true\n");
    check_closed(
        compiler,
        application,
        &pair.replace("= (7,", "= (8,"),
        "false\n",
    );
    let measure = format!(
        "{HEADER}use library std (version is v0.1)\nmeasure is std sizes count\nsolve is fn (source : String) -> Int\n  measure source\n"
    );
    let lengths = format!("{HEADER}pub count is fn (s : String) -> Int\n  s byte-count Utf8\n");
    let module = translate(compiler, &bundle(&measure, &[("std sizes", &lengths)]));
    super::publish(&module, application, super::Entry::Transform).unwrap();
    for (input, expected) in [("", "0\n"), ("first", "5\n"), ("second\nline", "11\n")] {
        let out = run(application, input.as_bytes());
        assert!(out.status.success());
        assert_eq!(out.stdout, expected.as_bytes());
    }
    let firewall = include_str!("../../../../examples/data-transfer/firewall.t");
    let spans = include_str!("../../../../library/std/data/spans.t");
    let addresses = include_str!("../../../../library/std/network/addresses.t");
    let inputs = [
        ("std data spans", spans),
        ("std network addresses", addresses),
    ];
    let request = bundle(firewall, &inputs);
    check_closed(
        compiler,
        application,
        &request,
        "(true, true, true, true, true, true)\n",
    );
    let ir = translate(compiler, &request);
    assert_eq!(ir.matches("call ptr @predicate.Pass(").count(), 6);
    super::inventory::program(firewall);
    let rest = include_str!("../../../../examples/data-transfer/rest-controller.t");
    let http = include_str!("../../../../library/std/web/http.t");
    let request = bundle(rest, &[("std web http", http)]);
    check_closed(
        compiler,
        application,
        &request,
        "(true, true, true, true, true, true, true, true, true, true, true, true, true, true)\n",
    );
    let ir = translate(compiler, &request);
    assert_eq!(ir.matches("call ptr @predicate.Pass(").count(), 14);
    super::inventory::program(rest);
}

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}
