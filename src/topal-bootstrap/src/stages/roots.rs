//! TOPAL-NAMESPACE-ROOT-001, TOPAL-COMPILER-FUNCTION-ROOT-DATA-001
//! and TOPAL-COMPILER-FUNCTION-ROOT-DATA-FORWARD-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

// TOPAL-COMPILER-LOCAL-FUNCTION-ENVIRONMENT-001.
fn local_environments(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/local-function-environments.t");
    check_closed(
        compiler,
        application,
        source,
        "((42, \"context\", 9, \"root\", (2, \"context-pair\"), (7, \"root-pair\")), (42, 10))\n",
    );
    let ir = translate(compiler, source);
    for (name, slot) in [
        ("nested-context", "context.context-number"),
        ("nested-root", "live-number"),
    ] {
        let marker = format!("@nested.nested-values.{name}(");
        let mut sites = 0;
        for tail in ir.split(&marker).skip(1) {
            let args = tail.split_once(')').unwrap().0;
            assert_eq!(args.matches("%root.").count(), 1, "{args}");
            assert!(args.ends_with(&format!(", ptr %root.{slot}")), "{args}");
            sites += 1;
        }
        assert_eq!(sites, 2);
    }
    for bad in [
        source.replace(
            "context-chain is context-operation",
            "context-chain is missing",
        ),
        source.replace(
            "root-chain is root-operation",
            "root-operation is root-operation",
        ),
        source.replace("context-chain 2", "context-chain true"),
        source.replace("nested-context is fn", "nested-root is fn"),
        source.replace(
            "live-number is 7",
            "read-context is fn (b : Boolean) -> Int\n  0\nlive-number is 7",
        ),
        source.replace("live-number is 7", "live-number is true"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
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

// TOPAL-COMPILER-OVERLOAD-ENVIRONMENT-001.
fn overloads(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/overload-environments.t");
    check_closed(
        compiler,
        application,
        source,
        "(40, \"context\", (2, \"context-pair\"), (7, \"root-pair\"), 7, \"root\", 47, 40, \"root\")\n",
    );
    let ir = translate(compiler, source);
    for (name, suffix) in [
        (
            "choose-context-selected-integer",
            ", ptr %root.context.context-number)",
        ),
        (
            "choose-context-selected-text",
            ", ptr %root.context.context-label)",
        ),
        ("choose-root-selected-integer", ", ptr %root.live-number)"),
        ("choose-root-selected-text", ", ptr %root.live-label)"),
        (
            "choose-product-selected-tuple",
            ", ptr %root.context.context-number)",
        ),
        ("choose-product-selected-record", ", ptr %root.live-label)"),
        (
            "cross-selected-integer",
            ", ptr %root.context.context-number, ptr %root.live-number)",
        ),
        (
            "cross-selected-text",
            ", ptr %root.context.context-number, ptr %root.live-number)",
        ),
    ] {
        let marker = format!("define internal fastcc ptr @f.{name}(");
        let definition = ir
            .split_once(&marker)
            .unwrap_or_else(|| panic!("{name}"))
            .1
            .lines()
            .next()
            .unwrap();
        assert!(
            definition
                .split_once(')')
                .unwrap()
                .0
                .ends_with(suffix.trim_end_matches(')')),
            "{name}: {definition}"
        );
        assert_eq!(
            definition.matches("%root.").count(),
            suffix.matches("%root.").count()
        );
    }
    let small = format!(
        "{HEADER}n is 40\npick is fn (value : Int) -> Int\n  @ n + value\npick is fn (value : String) -> Int\n  root m\nrelay is fn (x : Int) -> Int\n  pick (x + 1)\nm is 9\n(relay 1, pick \"text\")"
    );
    check_closed(compiler, application, &small, "(42, 9)\n");
    for bad in [
        small.replace("value : String", "value : Int"),
        small
            .replace("value : String", "value : Nat")
            .replace("pick \"text\"", "pick 1"),
        small.replace("pick (x + 1)", "pick true"),
        small.replace("pick (x + 1)", "pick (x + true)"),
        small.replace("m is 9", "pick-selected-text is 7\nm is 9"),
        source.replace("value - 1", "value + 1"),
        source.replace("root live-label", "root missing"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

pub(super) fn check(compiler: &Path, application: &Path) {
    namespaces(compiler, application);
    scope_parameters(compiler, application);
    defining_context(compiler, application);
    aggregate_captures(compiler, application);
    overloads(compiler, application);
    local_environments(compiler, application);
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

// TOPAL-COMPILER-CONTEXT-CAPTURE-001, TOPAL-COMPILER-FUNCTION-ROOT-DATA-001.
// The two input forms have different argument layouts. The result of
// each call supplies a later capture without re-running its initializer.
fn aggregate_captures(compiler: &Path, application: &Path) {
    let source = include_str!("../../tests/fixtures/aggregate-captures.t");
    check_closed(compiler, application, source, "42\n");
    let ir = translate(compiler, source);
    for (name, slot, argument) in [
        ("add", "context.offset", "offset"),
        ("read", "extra", "extra"),
        ("answer", "total", "total"),
    ] {
        let signature = format!("define internal fastcc ptr @f.{name}(");
        let definition = ir.split_once(&signature).unwrap().1.lines().next().unwrap();
        assert!(
            definition.ends_with(&format!(", ptr %root.{slot}) {{")),
            "{definition}"
        );
        let call = format!("call fastcc ptr @f.{name}(");
        assert_eq!(ir.matches(&call).count(), 1);
        let args = ir.split_once(&call).unwrap().1.lines().next().unwrap();
        assert!(args.ends_with(&format!(", ptr %x.{argument})")), "{args}");
    }

    for (header, body, call) in [
        ("((x : Int, n : Int default 1))", "x", "f (x is 1)"),
        (
            "(item : Record (value : Int, flag : Boolean))",
            "(item value)",
            "f (flag is true, value is 1)",
        ),
    ] {
        let function = format!("f is fn {header} -> Int\n  {body}");
        for program in [
            format!("{function} + (root offset)\nearly is {call}\noffset is 41\nearly"),
            format!("{function} + (@ offset)\noffset is 41\n{call}"),
            format!("{function}\ng is fn static () -> Int\n  {call}\ng ()"),
            // TOPAL-FUNCTION-OVERLOAD-001 permits different input classifiers.
            // Until mixed sets are supported, never emit duplicate symbols.
            format!("{function}\nf is fn (n : Int) -> Int\n  n\n42"),
            format!("f is fn (n : Int) -> Int\n  n\n{function}\n42"),
        ] {
            let output = run(compiler, format!("{HEADER}{program}").as_bytes());
            assert_eq!(output.status.code(), Some(65), "{program}");
            assert!(output.stdout.is_empty(), "{program}");
        }
    }
}

// TOPAL-CONTEXT-SELECT-001, TOPAL-COMPILER-CONTEXT-CAPTURE-001,
// TOPAL-COMPILER-CONTEXT-CAPTURE-FORWARD-001.
fn defining_context(compiler: &Path, application: &Path) {
    let forwarded = include_str!("../../../../examples/language/defining-context-forwarding.t");
    let mixed = include_str!("../../tests/fixtures/context-selections.t");
    for (source, expected) in [
        (
            include_str!("../../../../examples/language/constructed-context.t"),
            "42\n",
        ),
        (forwarded, "(40, 2, \"ready\")\n"),
        (mixed, "(true, 41, 7, 42, 41)\n"),
    ] {
        check_closed(compiler, application, source, expected);
    }
    let ir = translate(compiler, forwarded);
    for callee in ["read", "relay", "forward"] {
        let parameters = "ptr %root.context.offset, ptr %root.context.label)";
        let signature = format!("define internal fastcc ptr @f.{callee}(ptr %arg, {parameters}");
        assert!(ir.contains(&signature), "{callee}");
        let call = format!("call fastcc ptr @f.{callee}(");
        let args = ir.split_once(&call).unwrap().1.lines().next().unwrap();
        let suffix = if callee == "forward" {
            "ptr %x.offset, ptr %x.label)"
        } else {
            parameters
        };
        assert!(args.ends_with(suffix), "{args}");
    }
    let ir = translate(compiler, mixed);
    assert_eq!(ir.matches("call ptr @f.initial(").count(), 1);
    assert_eq!(
        ir.matches(
            "ptr %root.context.before, ptr %root.context.flag, ptr %root.before, ptr %root.later)"
        )
        .count(),
        3
    );
    assert!(ir.contains("ptr %x.before, ptr %x.flag, ptr %x.before, ptr %x.later)"));
    assert!(!ir.contains("%root.context.unused"));
    for bad in [
        "n is 1\n@ n",
        "f is fn (n : Int) -> Int\n  @ n\nf 1",
        "f is fn (n : Int) -> Int\n  @ late\nlate is 42\nf 1",
        "f is fn (n : Int) -> Int\n  @ late\nlate is 42\nrelay is fn (n : Int) -> Int\n  f n\nrelay 1",
        "f is fn (n : Int) -> Int\n  @ missing\n42",
        "n is true\nf is fn (n : Int) -> Int\n  @ n\nf 1",
        "scope is root\nf is fn (n : Int) -> Int\n  @ scope\nf 1",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-NAMESPACE-FUNCTION-BOUNDARY-001, TOPAL-COMPILER-NAMESPACE-BOUNDARY-001.
fn scope_parameters(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        include_str!("../../../../examples/language/namespace-function-parameter.t"),
        "42\n",
    );
    let source = include_str!("../../tests/fixtures/scope-parameters.t");
    check_closed(compiler, application, source, "(42, 42, \"Topal!\")\n");
    let ir = translate(compiler, source);
    let saved = "(i32 %namespace, i8 %root.unused, ptr %root.answer)";
    let live = "(i32 %namespace, i8 %root.unused, ptr %root.answer, ptr %root.extra)";
    assert_eq!(ir.matches("call ptr @f.initial(").count(), 1);
    assert_eq!(ir.matches("call ptr @f.next.over.s.(").count(), 1);
    assert_eq!(ir.matches("define internal fastcc ptr @scope.").count(), 5);
    assert_eq!(ir.matches(&format!(".read{saved}")).count(), 2);
    assert_eq!(ir.matches(&format!(".read{live}")).count(), 1);
    assert_eq!(ir.matches(&format!(".pass{saved}")).count(), 2);
    assert_eq!(ir.matches("%forward = call fastcc ptr @scope.").count(), 2);
    assert!(ir.contains(".relay(i32 0, i8 %x.unused, ptr %x.answer)"));
    assert!(ir.contains(".read(i32 0, i8 %x.unused, ptr %x.answer, ptr %x.extra)"));
    // Keep application precedence when the selected call has a suffix.
    check_closed(
        compiler,
        application,
        &format!(
            "{HEADER}twice is fn (n : Int) -> Int\n  n + n\nread is fn (api : Scope) -> Int\n  api twice 20 + 2\nread root"
        ),
        "42\n",
    );
    for bad in [
        "read is fn (api : Scope) -> Int\n  api answer\nread root",
        "read is fn (api : Scope) -> Int\n  api answer\nanswer is true\nread root",
        "read is fn (api : Scope) -> Int\n  api answer\nanswer is 42\nread answer",
        "read is fn (api : Scope) -> Int\n  api answer\nold is root\nanswer is 42\nread old",
        "read is fn (api : Scope) -> Int\n  api late 41\nold is root\nlate is fn (n : Int) -> Int\n  n\nread old",
        "read is fn (api : Scope) -> Int\n  api answer\npass is fn (api : Scope) -> String\n  read api\n42",
        "read is fn (api : Scope) -> Int\n  api\n42",
        "read is fn (api : Scope) -> Int\n  api apply missing\n42",
        "read is fn (api : Scope) -> Int\n  api answer\npass is fn (n : Int) -> Int\n  read root\n42",
        "read is fn (api : Scope) -> Int\n  api peer\npeer is root\nread root",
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
