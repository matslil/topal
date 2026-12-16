use super::*;
use topal_language::compiler::{CompilerSourceModule, analyze_for_compiler_with_modules};

fn checked_calls() -> CompilerProgram {
    let source = "use language (version is v0.1)
use library sample (version is v0.1)
invert is sample switches invert
(invert true, invert false, invert true)
";
    let module = CompilerSourceModule {
        identity: vec!["sample".into(), "switches".into()],
        source_name: "sample/switches.t".into(),
        source: "use language (version is v0.1)
pub invert is fn (value : Boolean) -> Boolean
  not value
"
        .into(),
    };
    analyze_for_compiler_with_modules(source, &[module]).unwrap()
}

#[test]
fn identical_module_bodies_keep_each_call_and_argument() {
    // TOPAL-COMPILER-LIBRARY-SOURCE-001, TOPAL-COMPILER-O0-001
    let program = checked_calls();
    let [first, second, third] = program.functions.as_slice() else {
        panic!("one checked specialization for every application")
    };
    let before = program.clone();
    let llvm = emit_llvm(&program, "switches-test.t");
    let definition = format!("define internal fastcc i1 @{}(", first.symbol);
    assert_eq!(llvm.matches(&definition).count(), 1);
    let call = format!("call fastcc i1 @{}(i1 ", first.symbol);
    let arguments: Vec<_> = llvm
        .lines()
        .filter_map(|line| line.split_once(&call))
        .map(|(_, rest)| rest.split_once(')').unwrap().0)
        .collect();
    assert_eq!(arguments.len(), 3);
    assert_ne!(arguments[0], arguments[1]);
    assert_eq!(arguments[0], arguments[2]);
    for other in [second, third] {
        assert!(!llvm.contains(&format!("@{}(", other.symbol)));
    }
    assert_eq!(program, before);
}

#[test]
fn nested_calls_share_only_equivalent_helper_targets() {
    let program = analyze_for_compiler_with_modules(
        "use language (version is v0.1)
use library sample (version is v0.1)
read is sample switches read
(read true, read false)
",
        &[CompilerSourceModule {
            identity: vec!["sample".into(), "switches".into()],
            source_name: "sample/switches.t".into(),
            source: "use language (version is v0.1)
invert is fn (value : Boolean) -> Boolean
  not value
pub read is fn (value : Boolean) -> Boolean
  invert value
"
            .into(),
        }],
    )
    .unwrap();
    let [inner, outer, inner_again, outer_again] = program.functions.as_slice() else {
        panic!("expected two calls and two helper bodies");
    };
    let shared = shared_hosted_definitions(&program.functions);
    assert_eq!(shared[inner_again.symbol.as_str()], inner.symbol);
    assert_eq!(shared[outer_again.symbol.as_str()], outer.symbol);
    let llvm = emit_llvm(&program, "nested-test.t");
    assert_eq!(
        llvm.matches(&format!("call fastcc i1 @{}(", outer.symbol))
            .count(),
        2
    );
    assert_eq!(
        llvm.matches(&format!("call fastcc i1 @{}(", inner.symbol))
            .count(),
        1
    );
    let mut changed = program.functions.clone();
    changed[2].body.result.kind = CompilerExpressionKind::Boolean(true);
    assert!(shared_hosted_definitions(&changed).is_empty());
}

#[test]
fn distinct_sources_bodies_and_signatures_remain_separate() {
    let program = checked_calls();
    let functions = &program.functions;
    assert_eq!(shared_hosted_definitions(functions).len(), 2);
    let distinct = |change: fn(&mut CompilerFunction)| {
        let mut pair = functions[..2].to_vec();
        change(&mut pair[1]);
        assert!(shared_hosted_definitions(&pair).is_empty());
    };
    distinct(|f| f.module_identity = Some(vec!["other".into()]));
    distinct(|f| f.source_name.push_str("-other"));
    distinct(|f| f.span.end += 1);
    distinct(|f| f.body.result.kind = CompilerExpressionKind::Boolean(true));
    distinct(|f| f.parameters[0].value_type = CompilerType::Int);
    distinct(|f| f.result_type = CompilerType::Int);
    let mut local = functions.clone();
    for function in &mut local {
        function.module_identity = None;
    }
    assert!(shared_hosted_definitions(&local).is_empty());
}
