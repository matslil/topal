//! TOPAL-COMPILER-RECURSION-INT-MUTUAL-001 and
//! TOPAL-FUNCTION-RECURSION-ALL-CALLS-001.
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

fn reject(compiler: &Path, bad: &str) {
    let result = run(compiler, bad.as_bytes());
    assert_eq!(result.status.code(), Some(65), "{bad}");
    assert!(result.stdout.is_empty(), "{bad}");
}

pub(super) fn check(compiler: &Path, application: &Path) {
    let down = include_str!("../../../../examples/language/mutual-int-recursion.t");
    let up = include_str!("../../../../examples/language/mutual-increasing-int-recursion.t");
    let twice = include_str!("../../../../examples/language/mutual-multiple-recursive-calls.t");
    check_closed(compiler, application, down, "(true, false)\n");
    check_closed(compiler, application, up, "(true, false)\n");
    check_closed(compiler, application, twice, "3\n");
    let ir = translate(compiler, twice);
    for (name, calls) in [("first-count", 2), ("second-count", 2)] {
        let declaration = format!("define internal fastcc ptr @f.{name}(ptr %arg) noinline");
        assert_eq!(ir.matches(&declaration).count(), 1);
        assert_eq!(
            ir.matches(&format!("call fastcc ptr @f.{name}(")).count(),
            calls
        );
    }
    assert!(!ir.contains("norecurse"));

    // The dependency graph, declaration order and call order all differ.
    let three = format!(
        "{HEADER}read is fn (n : Int) -> Int
  alpha n
alpha is fn (a : Int) -> Int
  a
    <= 0 then 100
    otherwise second (a - 2)
third is fn (c : Int) -> Int
  c
    <= 1 then 300
    otherwise alpha (c - 3)
second is fn (b : Int) -> Int
  b
    <= -1 then 200
    otherwise third (b - 1)
read 10\n"
    );
    let cycle = three
        .replace("read is fn (n : Int) -> Int\n  alpha n\n", "")
        .replace("read 10", "alpha 10");
    check_closed(compiler, application, &cycle, "300\n");
    let tail = cycle.replace(
        "alpha 10",
        "read is fn (n : Int) -> Int\n  alpha n\nread 10",
    );
    check_closed(compiler, application, &tail, "300\n");
    check_closed(compiler, application, &three, "300\n");
    for bad in [
        down.replace("odd (value - 1)", "odd (value - 0)"),
        down.replace("then true", "then odd (value - 1)"),
        down.replace("then false", "then even 0"),
        down.replace("odd is fn (value : Int)", "odd is fn (value : String)"),
        up.replace("even-up (value + 1)", "unknown (value + 1)"),
        twice.replace("value - 2", "value - 0"),
        twice.replace("value - 1", "value + 1"),
        twice.replace("second-count (value - 2)", "first-count (value - 2)"),
        three.replace("<= 1", ">= 1").replace("c - 3", "c + 3"),
        three.replace("c - 3", "c - 0").replace("read 10", "0"),
        three.replace("third (b - 1)", "third (b - 1 + 1)"),
        three.replace("then 300", "then false"),
        three.replace("  c\n", "  c + 1\n"),
        three.replace("  c\n", "  _ is alpha c\n  c\n"),
    ] {
        reject(compiler, &bad);
    }
}
