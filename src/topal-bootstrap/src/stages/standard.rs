//! TOPAL-SELF-COMP-001, TOPAL-COMPILER-LIBRARY-SOURCE-001.
//! The stage-zero test supplies reviewed source files, never a library
//! implementation. Each original test checks its own results in Topal.
use super::{Entry, HEADER, check_closed, emit, libraries::bundle, publish, run, translate};
use std::path::Path;

// TOPAL-COMPILER-LIBRARY-OPTIONAL-AGGREGATE-001 and
// TOPAL-COMPILER-CONSTRAINT-FUNDAMENTAL-BASES-001.
fn applications(compiler: &Path, application: &Path) {
    let source = format!(
        "{HEADER}use library std (version is v0.1)
Accepted is Boolean constraint {{ candidate }} candidate = true
poll is std transfer queues dequeue
choose is std value-or
empty_queue : List Int is Empty
queue : List Int is Entry (7, Entry (9, Empty))
tail : List Int is Entry (9, Empty)
pair is choose ((poll queue), (0, empty_queue))
ok : Accepted is Accepted (pair = (7, tail))
(ok, pair = (8, tail), pair = (7, empty_queue), (true, pair) != (false, pair))
"
    );
    let queues = include_str!("../../../../library/std/transfer/queues.t");
    let facade = include_str!("../../../../library/std/module.t");
    let units = [("std", facade), ("std transfer queues", queues)];
    check_closed(
        compiler,
        application,
        &bundle(&source, &units),
        "(true, false, false, true)\n",
    );
    let rejected = bundle(
        &source.replace("candidate = true", "candidate = false"),
        &units,
    );
    let module = translate(compiler, &rejected);
    publish(&module, application, Entry::Closed).unwrap();
    let result = run(application, b"");
    assert_eq!(result.status.code(), Some(1));
    assert_eq!(
        result.stdout,
        b"Error ( domain is root.Accepted(Boolean), code is out-of-range )\n"
    );
    let hidden = queues.replace("pub dequeue", "dequeue");
    for invalid in [
        bundle(&source, &[units[0], (units[1].0, &hidden)]),
        bundle(
            &source.replace("Accepted (pair = (7, tail))", "true"),
            &units,
        ),
        bundle(
            &source.replace("(0, empty_queue)", "(false, empty_queue)"),
            &units,
        ),
        bundle(&source.replace("(8, tail)", "(8, true)"), &units),
        bundle(&source.replace("candidate = true", "candidate = 0"), &units),
    ] {
        let output = run(compiler, invalid.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{invalid:.600}");
        assert!(output.stdout.is_empty());
    }
}

pub(super) fn check(compiler: &Path, application: &Path) {
    applications(compiler, application);
    let mut missing = Vec::new();
    macro_rules! case {
        ($name:literal, $count:literal $(, $path:literal => $source:literal)*) => {{
            let entry = include_str!(concat!("../../../../tests/standard-library/", $name, ".t"));
            let modules: &[(&str, &str)] = &[$(($path, include_str!(concat!("../../../../library/", $source, ".t")))),*];
            let request = if modules.is_empty() { entry.to_owned() } else { bundle(entry, modules) };
            let output = run(compiler, request.as_bytes());
            if output.status.code() == Some(65) {
                assert!(output.stdout.is_empty());
                missing.push($name);
            } else {
                assert!(output.status.success(), "{}: {}", $name, output.status);
                let ir = String::from_utf8(output.stdout).unwrap();
                assert!(ir.starts_with(emit::TARGET));
                // TOPAL-COMPILER-LIBRARY-NAT-PAIR-FOLD-001. Each direct pair
                // constructor passes its fields to one inline node builder.
                if $name == "data-spans" {
                    assert_eq!(ir.matches("call ptr @app.inline(").count(), 3);
                    assert!(ir.contains(".rest = call ptr @pair.tail("));
                    assert!(ir.contains("call ptr @reserve(i64 24)"));
                }
                publish(&ir, application, Entry::Closed).unwrap();
                let result = run(application, b"");
                assert!(result.status.success(), "{}: {}", $name, result.status);
                let expected = match $count {
                    1 => "true\n".to_owned(),
                    n => format!("({})\n", vec!["true"; n].join(", ")),
                };
                assert_eq!(String::from_utf8(result.stdout).unwrap(), expected, "{}", $name);
            }
        }};
    }
    case!("harness", 1);
    case!("web-http", 5, "std web http" => "std/web/http");
    case!("network-addresses", 15, "std network addresses" => "std/network/addresses");
    case!("device-i2c", 10, "std device i2c" => "std/device/i2c");
    case!("data-spans", 16, "std data spans" => "std/data/spans");
    case!("build-graph", 9, "std build graph" => "std/build/graph");
    case!("store-memory", 11, "std" => "std/module", "std store memory" => "std/store/memory");
    case!("transfer-queues", 13, "std" => "std/module", "std transfer queues" => "std/transfer/queues");
    case!("geometry-algorithms", 4, "advent-of-code geometry" => "advent-of-code/geometry");
    case!("machine-algorithms", 2, "advent-of-code machine" => "advent-of-code/machine");
    case!("packing-algorithms", 1, "advent-of-code packing" => "advent-of-code/packing");
    assert!(missing.is_empty(), "rejected library programs {missing:?}");
}

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = emit::module(&super::compiler_program());
    publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}
