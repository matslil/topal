//! TOPAL-NAMESPACE-ROOT-001, TOPAL-COMPILER-FUNCTION-ROOT-DATA-001
//! and TOPAL-COMPILER-FUNCTION-ROOT-DATA-FORWARD-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    namespaces(compiler, application);
    let direct = include_str!("../../../../examples/language/function-root-data.t");
    let forwarded = include_str!("../../../../examples/language/function-root-data-forwarding.t");
    for source in [direct, forwarded] {
        let ir = translate(compiler, source);
        assert!(ir.contains(
            "define internal fastcc ptr @f.read(ptr %arg, ptr %root.label, ptr %root.answer)"
        ));
        assert_eq!(ir.matches("call fastcc ptr @f.read(").count(), 1);
        check_closed(compiler, application, source, "(42, 0, \"ready\")\n");
    }
    let ir = translate(compiler, direct);
    assert_eq!(ir.matches("call ptr @f.make-answer(").count(), 1);
    assert!(
        ir.find("call ptr @f.make-answer(").unwrap() < ir.find("call fastcc ptr @f.read(").unwrap()
    );
    let ir = translate(compiler, forwarded);
    for callee in ["read", "relay", "forward"] {
        let call = format!("call fastcc ptr @f.{callee}(");
        let arguments = ir.split_once(&call).unwrap().1.lines().next().unwrap();
        let suffix = if callee == "forward" {
            ", ptr %x.label, ptr %x.answer)"
        } else {
            ", ptr %root.label, ptr %root.answer)"
        };
        assert!(arguments.ends_with(suffix), "{arguments}");
    }
    check_closed(
        compiler,
        application,
        "use language (version is v0.1)
choose is fn (x : Boolean) -> Boolean
  root x and x
unused is 77
x is true
{
  x is false
  (choose true, choose x, root x)
}",
        "(true, false, true)\n",
    );
    for bad in [
        "read is fn () -> Int\n  root x\nread ()",
        "read is fn () -> Int\n  root x\ny is read ()\nx is 42\ny",
        "read is fn () -> Int\n  root x\nx is read ()\nx",
        "read is fn (x : Int) -> Int\n  root x\nx is false\nread 42",
        "read is fn (x : Int) -> Int\n  root x\nread 42",
        "read is fn static () -> Int\n  root x\nx is 42\nread ()",
        "{\n  local is 42\n  root local\n}",
        "read is fn () -> Int\n  root x\nrelay is fn () -> Int\n  read ()\ny is relay ()\nx is 42\ny",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-ROOT-NAMESPACE-001, TOPAL-COMPILER-NAMESPACE-USE-001,
// TOPAL-COMPILER-NAMESPACE-FUNCTION-ALIAS-001, TOPAL-COMPILER-NAMESPACE-DATA-001.
fn namespaces(compiler: &Path, application: &Path) {
    for (source, expected) in [
        (
            include_str!("../../../../examples/language/root-namespace.t"),
            "(<namespace root>, 42)\n",
        ),
        (
            include_str!("../../../../examples/language/namespace-alias.t"),
            "42\n",
        ),
        (
            include_str!("../../../../examples/language/namespace-alias-chain.t"),
            "42\n",
        ),
        (
            include_str!("../../../../examples/language/namespace-overloads.t"),
            "(42, \"Topal\")\n",
        ),
        (
            include_str!("../../../../examples/language/namespace-snapshot.t"),
            "(41, 42)\n",
        ),
        (
            include_str!("../../../../examples/language/scope-classifier.t"),
            "42\n",
        ),
        (
            include_str!("../../../../examples/language/use-namespace.t"),
            "42\n",
        ),
        (
            include_str!("../../../../examples/language/published-root-member.t"),
            "42\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }
    let source = include_str!("../../tests/fixtures/root-snapshots.t");
    check_closed(
        compiler,
        application,
        source,
        "(<namespace root>, 41, 41, true, 42)\n",
    );
    // TOPAL-COMPILER-NAMESPACE-DATA-001 keeps qualified identities
    // independent of lexical shadowing in a block.
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}answer is 41\napi is root\n{{\n  answer is 42\n  (api answer, answer, root answer)\n}}"
        ),
        "(41, 42, 41)\n",
    );
    let ir = translate(compiler, source);
    assert_eq!(ir.matches("call ptr @f.initial(").count(), 1);
    assert_eq!(ir.matches("call ptr @f.next.static(").count(), 1);
    assert!(!ir.contains("%x.earlier ="));
    assert!(!ir.contains("%x.copy ="));
    assert!(!ir.contains("@answer ="));
    for (program, expected) in [
        ("bad is root\ncopy is bad\ncopy", "<namespace root>\n"),
        ("use root", "<namespace root>\n"),
        ("api is root\nuse api", "<namespace root>\n"),
        (
            "earlier is root\nlate is fn (n : Int) -> Int\n  n\nroot late 42",
            "42\n",
        ),
        (
            "keep is fn (n : Int) -> Int\n  n\napi is root\nlate is fn (n : Int) -> Int\n  n\napi keep 42",
            "42\n",
        ),
    ] {
        check_closed(
            compiler,
            application,
            &format!("{HEADER}{program}"),
            expected,
        );
    }
    for bad in [
        "old is root\nnew is 42\nold new",
        "old is root\nnew is 42\ncopy is use old\ncopy new",
        "old is root\nlate is fn (n : Int) -> Int\n  n\nold late 42",
        "old is root\nlate is fn (n : Int) -> Int\n  n\ncopy is old\ncopy late 42",
        "item is 42\napi : Scope is item\napi",
        "item is 42\napi is use item\napi",
        "api is use root unknown\napi",
        "bad is root\napi is use root unknown\napi",
        "x is 7\nuse x",
        "use unknown",
        "use root unknown",
        "api is root\napi missing",
        "api is root\napi api",
        "api is root\napi is root\napi",
        "answer is root answer\nanswer",
        "root missing",
        "pub 42",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}
