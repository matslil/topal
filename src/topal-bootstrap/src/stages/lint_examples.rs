//! TOPAL-SELF-COMP-001, TOPAL-EXEC-BLOCK-001, TOPAL-DECISION-BOOLEAN-001,
//! TOPAL-COMPILER-LINT-VARIANT-001 and TOPAL-LINT-VARIANT-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;
use topal_source::SourceText;
use topal_syntax::{
    CallableKind, DecisionMatcher, Expression, FunctionClauses, Statement, lex, parse,
};

// TOPAL-BEST-PRACTICE-RULE-CONTAINMENT-001. Check the original
// module before attaching any calls. This test admits just the pure
// forms used by the four reviewed fixtures. It supplies literal syntax
// facts and never loads a catalog or opens an application for analysis.
fn check_fixture(text: &str, classifier: &str) {
    assert!(text.len() <= 16 * 1024);
    let source = SourceText::new(text).unwrap();
    let lexed = lex(&source);
    assert!(lexed.diagnostics.is_empty());
    let parsed = parse(&source, &lexed);
    assert!(parsed.diagnostics.is_empty());
    let [
        Statement::LanguageSelection {
            version, features, ..
        },
        Statement::Function {
            name,
            is_static: true,
            parameters,
            result,
            effect_bound: None,
            clauses,
            body,
            ..
        },
    ] = parsed.statements.as_slice()
    else {
        panic!("expected a lint selection and a single static function");
    };
    assert_eq!(source.slice(*version), "v0.1");
    assert_eq!(features.len(), 1);
    assert_eq!(source.slice(features[0]), "lint");
    assert_eq!(source.slice(*name), "rule");
    assert_eq!(source.slice(*result), "Boolean");
    assert_eq!(clauses.as_ref(), &FunctionClauses::default());
    assert_eq!(parameters.len(), 2);
    for p in parameters {
        assert_eq!(source.slice(p.classifier), classifier);
        assert!(p.fields.is_empty() && p.qualifier.is_none() && p.default.is_none());
    }
    let [Statement::Expression(result)] = body.as_slice() else {
        panic!("expected one pure result expression");
    };
    let mut pending = vec![result];
    let mut remaining = 128_usize;
    while let Some(node) = pending.pop() {
        remaining = remaining.checked_sub(1).expect("rule expression budget");
        match node {
            Expression::Boolean(_)
            | Expression::Callable {
                kind: CallableKind::LessEqual,
                ..
            } => {}
            Expression::Identifier(span) => {
                let word = source.slice(*span);
                assert!(
                    matches!(word, "not" | "and")
                        || parameters.iter().any(|p| source.slice(p.name) == word)
                );
            }
            Expression::Application { items, .. } => pending.extend(items),
            Expression::DecisionTable { subject, rules, .. } => {
                pending.push(subject);
                for arm in rules {
                    assert!(matches!(
                        arm.matcher,
                        DecisionMatcher::Boolean { .. } | DecisionMatcher::Otherwise(_)
                    ));
                    pending.push(&arm.action);
                }
            }
            _ => panic!("unexpected expression in lint fixture"),
        }
    }
}

fn rules(compiler: &Path, application: &Path) {
    const FLAGS: &str = "(false rule false, true rule false, false rule true, true rule true)";
    for (source, classifier, calls, expected) in [
        (
            include_str!("../../../../examples/linter/design-pattern-ap-03-rule.t"),
            "Boolean",
            FLAGS,
            "(true, false, false, false)\n",
        ),
        (
            include_str!("../../../../examples/linter/design-pattern-ap-04-rule.t"),
            "Boolean",
            FLAGS,
            "(true, false, false, false)\n",
        ),
        (
            include_str!("../../../../examples/linter/task-state-machine-rule.t"),
            "Boolean",
            FLAGS,
            "(true, false, true, true)\n",
        ),
        (
            include_str!("../../../../examples/linter/task-declaration-order-rule.t"),
            "Int",
            "(0 rule 1, 1 rule 1, 2 rule 1)",
            "(true, true, false)\n",
        ),
    ] {
        check_fixture(source, classifier);
        check_closed(compiler, application, source, "()\n");
        check_closed(
            compiler,
            application,
            &format!("{source}\n{calls}\n"),
            expected,
        );
    }
}

fn root_branches(compiler: &Path, application: &Path) {
    let declarations =
        format!("{HEADER}identity is fn (x : Boolean) -> Boolean\n  x\nready is identity false\n");
    check_closed(compiler, application, &declarations, "()\n");
    let ir = translate(compiler, &declarations);
    assert_eq!(ir.matches("call ptr @f.identity(").count(), 1);
    let table = format!(
        "{declarations}identity ready\n  true then identity false\n  otherwise identity true\n"
    );
    check_closed(compiler, application, &table, "true\n");
    let ir = translate(compiler, &table);
    let (_, block) = ir.split_once("define internal ptr @root.choice()").unwrap();
    let (entry, arms) = block.split_once("br i1 %t.").unwrap();
    let (yes, rest) = arms.split_once("ret ptr").unwrap();
    let (no, _) = rest.split_once("ret ptr").unwrap();
    for (part, calls) in [(entry, 2), (yes, 1), (no, 1)] {
        assert_eq!(part.matches("call ptr @f.identity(").count(), calls);
    }
}

pub(super) fn check(compiler: &Path, application: &Path) {
    let gate = include_str!("../../../../examples/linter/design-pattern-ap-03-boolean-state.t");
    let states = include_str!("../../../../examples/linter/design-pattern-ap-03-state-explosion.t");
    let protocol =
        include_str!("../../../../examples/linter/design-pattern-ap-04-boolean-protocol.t");
    check_closed(compiler, application, gate, "true\n");
    check_closed(compiler, application, states, "()\n");
    check_closed(compiler, application, protocol, "()\n");
    check_closed(
        compiler,
        application,
        &format!("{states}\n(Idle, Failed)\n"),
        "(Idle, Failed)\n",
    );
    check_closed(
        compiler,
        application,
        &format!("{protocol}\nconnection-protocol\n"),
        "false\n",
    );
    let active = gate.replace("Boolean is false", "Boolean is true");
    check_closed(compiler, application, &active, "false\n");
    check_closed(
        compiler,
        application,
        &active.replace("true then false", "otherwise not gate-state"),
        "false\n",
    );
    for invalid in [
        gate.replace("true then false", ""),
        gate.replace("true then false", "false then false"),
        gate.replace("true then false", "true then 42"),
        gate.replace("true then false", "otherwise return false"),
        gate.replace("false then true", "false then return true"),
        gate.replace("gate-state\n  false", "4\n  false"),
        format!("{gate}\n  otherwise true\n"),
        states.replace("Failed", "Idle"),
        states.replace("Armed", "Armed : Missing"),
        protocol.replace("is false", "is 7"),
    ] {
        let out = run(compiler, invalid.as_bytes());
        assert_eq!(out.status.code(), Some(65), "{invalid}");
        assert!(out.stdout.is_empty());
    }
    root_branches(compiler, application);
    rules(compiler, application);
}

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}
