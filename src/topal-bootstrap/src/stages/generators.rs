//! TOPAL-COMPILER-GENERATOR-*-001. Exercise the same closed inputs
//! after bootstrap and after the Topal compiler rebuilds itself.
use super::{check_closed, run, translate};
use std::path::Path;

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}

// TOPAL-COMPILER-GENERATOR-RECURSIVE-NOMINAL-001.
fn recursive_nominal(compiler: &Path, application: &Path) {
    let source =
        include_str!("../../../../examples/language/custom-generator-recursive-nominal-values.t");
    check_closed(compiler, application, source, "(Some Second, Second)\n");
    let renamed = source
        .replace("both", "send")
        .replace("initial", "start")
        .replace("candidate", "entry");
    check_closed(compiler, application, &renamed, "(Some Second, Second)\n");
    let ir = translate(compiler, source);
    let maker = ir
        .split_once("@recursive.make(i32 %tag)")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    assert_eq!(maker.matches("@reserve(i64 4)").count(), 2);
    let equality = ir.split_once("@recursive.equal({ptr,ptr} %a,").unwrap().1;
    let (tags, payload) = equality.split_once("payload:").unwrap();
    assert_eq!(tags.matches("load i64").count(), 2);
    assert!(!tags.contains("load i32"));
    assert_eq!(
        payload
            .split_once("\n}")
            .unwrap()
            .0
            .matches("load i32")
            .count(),
        4
    );
    let main = ir.split_once("@f..answer(ptr %input) {").unwrap().1;
    assert_eq!(
        main.matches("call fastcc {ptr,ptr} @recursive.make(")
            .count(),
        3
    );
    let (action, finish) = main.split_once("resume:").unwrap();
    assert_eq!(action.matches("@recursive.make(i32 0)").count(), 2);
    assert!(action.contains("@recursive.equal({ptr,ptr} %initial"));
    assert!(finish.contains("@recursive.make(i32 1)"));
    for bad in [
        source.replace("First, Second", "Second, First"),
        source.replace("First, Second", "First, Second, Third"),
        source.replace("Choice", "Other"),
        source.replacen("Optional Choice", "Optional Int", 1),
        source.replacen("ArithmeticErrorCode", "ErrorCode", 1),
        source.replace("Some Second, Second", "Some Second, First"),
        source.replace("Some First, First", "Some Second, Second"),
        source.replace("candidate = (Some First", "candidate = (Some Second"),
        source.replace("Some First", "None"),
        source.replace("yield initial", "yield other"),
        source.replace("resumes Unit", "resumes Int"),
        format!("{source}generated foreach {{ c }}\n  _ is c\n"),
    ] {
        let result = run(compiler, bad.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{bad}");
        assert!(result.stdout.is_empty());
    }
}

pub(super) fn check(compiler: &Path, application: &Path) {
    range_selection(compiler, application);
    traversal_control(compiler, application);
    ranges(compiler, application);
    local_scope(compiler, application);
    overloads(compiler, application);
    examples(compiler, application);
    ordering(compiler, application);
    pipelines(compiler, application);
    optional_pairs(compiler, application);
    recursive_nominal(compiler, application);
    namespaces(compiler, application);
    final_decision(compiler, application);
    transfers(compiler, application);
    close(compiler, application);
    nested_results(compiler, application);
}

// TOPAL-COMPILER-RANGE-SELECTION-001
fn range_selection(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/range-selection.t");
    check_closed(
        compiler,
        application,
        source,
        "(Entry ( 2, Entry ( 4, Entry ( 3, Empty ) ) ), Entry ( 2, Entry ( 4, Entry ( 7, Empty ) ) ), \"opa\")\n",
    );
    let ir = translate(compiler, source);
    assert_eq!(ir.matches("call ptr @range.select(").count(), 2);
    let header = super::HEADER;
    let text = format!(
        "{header}letters is \"abcd\"\n(letters select-index (0 ..= 0), letters select-index (0 <..= 2), letters select-index (2 .. 1), letters select-index (-2 .. 2))\n"
    );
    check_closed(
        compiler,
        application,
        &text,
        "(\"a\", \"bc\", \"\", \"ab\")\n",
    );
    let slashes = text.replace("\"abcd\"", "\"///k\"");
    check_closed(
        compiler,
        application,
        &slashes,
        "(\"/\", \"//\", \"\", \"//\")\n",
    );
    let empty = text.replace("\"abcd\"", "\"\"");
    check_closed(compiler, application, &empty, "(\"\", \"\", \"\", \"\")\n");
    let list = format!(
        "{header}xs : List Int is Entry (7, Entry (7, Empty))\ninterval is 7 ..= 7\n(xs select interval, xs select-index interval, xs)\n"
    );
    check_closed(
        compiler,
        application,
        &list,
        "(Entry ( 7, Entry ( 7, Empty ) ), Empty, Entry ( 7, Entry ( 7, Empty ) ))\n",
    );
    for bad in [
        source.replace("2 ..= 4", "2.0 ..= 4"),
        source.replace("text select-index", "text select"),
        text.replace("\"abcd\"", "\"ab\" concat \"cd\""),
        text.replace("0 ..= 0", "0 ..= 0.1"),
        text.replace("\"abcd\"", "\"a\u{030a}b\""),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-TRAVERSAL-CONTROL-001 and TOPAL-EXEC-TRAVERSAL-CONTROL-001
fn traversal_control(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/traversal-control.t");
    check_closed(
        compiler,
        application,
        source,
        "(1, (Continue 1, Finish 2))\n",
    );
    let ir = translate(compiler, source);
    assert!(ir.contains("br i1 %control."));
    let all = source.replace("Finish (state + value)", "Continue (state + value)");
    check_closed(
        compiler,
        application,
        &all,
        "(103, (Continue 1, Finish 2))\n",
    );
    let empty = source
        .replace("Entry (1, Entry (2, Entry (100, Empty)))", "Empty")
        .replace("fold 0", "fold 41");
    check_closed(
        compiler,
        application,
        &empty,
        "(41, (Continue 1, Finish 2))\n",
    );
    for bad in [
        source.replace("Continue 1", "Continue true"),
        source.replace("Finish (state + value)", "Finish \"bad\""),
        source.replace("fold 0", "fold true"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-RANGE-001 and TOPAL-COMPILER-GENERATOR-RANGE-001
fn ranges(compiler: &Path, application: &Path) {
    let integers = include_str!("../../../../examples/language/inclusive-int-ranges.t");
    let rationals = include_str!("../../../../examples/language/rational-ranges.t");
    let observation = include_str!("../../../../examples/language/finite-range-observation.t");
    let suspended = include_str!("../../../../examples/language/custom-generator-range-values.t");
    check_closed(
        compiler,
        application,
        integers,
        "(0 ..= 10, 0 .. 10, 0 <.. 10, 0 <..= 10, true, false, false, false, false, true, 5 ..= 10, 20 ..= 10, true, false, false)\n",
    );
    check_closed(
        compiler,
        application,
        rationals,
        "(Rational ( 0, 1 ) ..= Rational ( 5, 2 ), Rational ( 1, 1 ) ..= Rational ( 5, 2 ), true, true, false)\n",
    );
    check_closed(
        compiler,
        application,
        observation,
        "(true, false, -2, 3, false, true, Rational ( 1, 2 ), Rational ( 2, 1 ), true, false, 0 <..= 2, 0 .. 2, 0 ..= 1, false)\n",
    );
    check_closed(compiler, application, suspended, "5 ..= 10\n");
    let ir = translate(compiler, suspended);
    let initial = ir.find("call ptr @range.make(").unwrap();
    let action = ir.find("call ptr @range.contains(").unwrap();
    let resumed = ir.rfind("call ptr @range.make(").unwrap();
    assert!(
        initial < action && action < resumed && resumed < ir.find("call ptr @range.meet(").unwrap()
    );
    assert_eq!(ir.matches("call ptr @range.make(").count(), 2);
    let header = super::HEADER;
    let input = format!(
        "{header}a is 1 ..= 2\nb is 1 <.. 2\nc is 3 .. 2\n(a and b, b and a, empty? c, 2 in a, 1 in b, 0.1 in (0 .. 1.0))\n"
    );
    check_closed(
        compiler,
        application,
        &input,
        "(1 <.. 2, 1 <.. 2, true, true, false, true)\n",
    );
    for bad in [
        integers.replace("Range Int", "Range String"),
        observation.replace("range-lower integer", "range-lower false"),
        rationals.replace("0 ..= 2.5", "0 ..= true"),
        suspended.replace("5 in interval", "5 in initial"),
        format!("{header}(1 .. 2) and (1 .. 2.0)\n"),
        format!("{header}true in (1 .. 2)\n"),
        format!("{header}1.0 in (1 .. 2)\n"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-GENERATOR-OVERLOAD-001
fn overloads(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/custom-generator-overloads.t");
    check_closed(compiler, application, source, "(\"unary\", \"binary\")\n");
    let changed = source
        .replace("select", "pick")
        .replace("\"binary\"", "\"last\"");
    check_closed(compiler, application, &changed, "(\"unary\", \"last\")\n");
    for bad in [
        source.replace(", suffix : String", ""),
        source.replace("suffix : String", "suffix : Int"),
        source.replace("yield suffix", "yield value"),
        source.replace("select 7", "select true"),
        source.replace("7, \"item\"", "\"item\", 7"),
        source.replace("binary-result : String", "binary-result : Int"),
        source.replace("binary-generated foreach", "unary-generated foreach"),
        source.replace("empty? value", "empty? suffix"),
        source.replace("empty? value", "not value"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-GENERATOR-LOCAL-FUNCTION-001 and LOCAL-CLOSE-001
fn local_scope(compiler: &Path, application: &Path) {
    let decision = include_str!("../../../../examples/language/custom-generator-local-function.t");
    let cleanup =
        include_str!("../../../../examples/language/custom-generator-local-close-handler.t");
    check_closed(compiler, application, decision, "\"accepted\"\n");
    let wide = decision
        .replace("      Accepted", "         Accepted")
        .replace("      Rejected", "         Rejected");
    check_closed(compiler, application, &wide, "\"accepted\"\n");
    check_closed(
        compiler,
        application,
        &decision.replace("label Accepted", "label Rejected"),
        "\"rejected\"\n",
    );
    check_closed(compiler, application, cleanup, "()\n");
    let ir = translate(compiler, cleanup);
    let tag = ir.find("icmp eq i32 %generator.closed, 0").unwrap();
    assert!(tag < ir.find("call fastcc void @local.cleanup(i32 0)").unwrap());
    let reversed = cleanup.replace("Closed, Continued", "Continued, Closed");
    check_closed(compiler, application, &reversed, "()\n");
    assert!(translate(compiler, &reversed).contains("call fastcc void @local.cleanup(i32 1)"));
    for bad in [
        decision.replace("label Accepted", "label Missing"),
        decision.replace("Rejected then", "Accepted then"),
        wide.replace("         Rejected", "       Rejected"),
        decision.replace("  _ is yield", "   _ is yield"),
        decision.replace("not value", "not initial"),
        decision.replace("describe true", "describe Accepted"),
        cleanup.replace("cleanup Closed", "cleanup Unknown"),
        cleanup.replace("cleanup Continued", "cleanup Unknown"),
        cleanup.replace("choice : CloseChoice", "choice : Int"),
        cleanup.replace("    ()", "    false"),
        format!("{cleanup}cleanup Closed\n"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-GENERATOR-NESTED-RESULT-001
fn nested_results(compiler: &Path, application: &Path) {
    let pairs =
        include_str!("../../../../examples/language/custom-generator-nested-result-values.t");
    let transfer =
        include_str!("../../../../examples/language/custom-generator-nested-function-boundaries.t");
    for source in [pairs, transfer] {
        check_closed(compiler, application, source, "(8, \"done\")\n");
    }
    let ir = translate(compiler, pairs);
    let test = ir
        .split_once("define internal i1 @result.row.equal(")
        .unwrap()
        .1;
    let branch = test.find("br i1 %both").unwrap();
    assert_eq!(test[..branch].matches("load i64").count(), 2);
    assert!(branch < test.find("call ptr @r(").unwrap());
    assert_eq!(ir.matches("call i1 @result.row.equal(").count(), 1);
    let rational = include_str!("../../../../examples/language/custom-generator-result-values.t");
    check_closed(
        compiler,
        application,
        rational,
        "Error ( domain is root./(Rational,Rational), code is division-by-zero )\n",
    );
    let ir = translate(compiler, rational);
    assert_eq!(ir.matches("call ptr @ratio.divide(").count(), 1);
    assert!(ir.contains("i64 13, i64 13)"));
    check_closed(
        compiler,
        application,
        &rational.replace("Rational 0", "Rational 2"),
        "Rational ( 1, 2 )\n",
    );
    for bad in [
        pairs.replace("candidate = (7, \"item\")", "candidate = (7, 8)"),
        pairs.replace("(Int, String)", "(Int, Boolean)"),
        transfer.replacen("-> Result ((Int, String)", "-> Result ((Int, Int)", 1),
        rational.replace("candidate = candidate", "candidate = initial"),
        rational.replace("initial /", "other /"),
        rational.replace("Rational 1", "Rational missing"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-GENERATOR-CLOSE-001, CLOSE-HANDLER-001,
// CLOSE-CODE-PATTERN-001 and CUSTOM-GENERATOR-PARAMETER-CLOSE-001.
fn close(compiler: &Path, application: &Path) {
    let local = include_str!("../../../../examples/language/custom-generator-close.t");
    let parameter =
        include_str!("../../../../examples/language/custom-generator-parameter-close.t");
    let handler = include_str!("../../../../examples/language/custom-generator-close-handler.t");
    let qualified =
        include_str!("../../../../examples/language/custom-generator-close-code-pattern.t");
    for source in [local, parameter, handler, qualified] {
        check_closed(compiler, application, source, "()\n");
    }
    for source in [local, parameter] {
        let ir = translate(compiler, source);
        assert!(!ir.contains("call ptr @result.error("));
    }
    for source in [handler, qualified] {
        let ir = translate(compiler, source);
        let edge = ir
            .split_once("define internal fastcc void @f.abandon(")
            .unwrap()
            .1
            .split_once("\n}")
            .unwrap()
            .0;
        assert_eq!(edge.matches("call ptr @result.error(").count(), 1);
        assert!(edge.contains("ptr @generator.domain, i32 0"));
        let error = edge.find("call ptr @r(ptr %closed)").unwrap();
        let code = edge.find("load i32, ptr %code").unwrap();
        assert!(error < code && code < edge.find("ret void").unwrap());
    }
    let located = translate(
        compiler,
        &handler.replace("  resume-result is yield", "\n  resume-result is yield"),
    );
    assert!(located.contains("i32 0, i64 13, i64 20)"));
    for bad in [
        local.replace(
            "  _ is yield initial",
            "  _ is yield initial\n  _ is yield initial",
        ),
        local.replace("pause-once initial", "pause-once missing"),
        local.replace("abandon \"T\"", "abandon \"many\""),
        format!("{parameter}ignore generated\n"),
        handler.replace("    Ok resumed then ()\n", ""),
        handler.replace("Error problem then ()", "Error problem then false"),
        handler.replace("resume-result\n", "wrong\n"),
        qualified.replace("lang generator", "lang arithmetic"),
        qualified.replace("    Error problem then ()\n", ""),
        qualified.replace("generator-closed", "division-by-zero"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-CUSTOM-GENERATOR-RESULT-001,
// TOPAL-COMPILER-CUSTOM-GENERATOR-PARAMETER-001 and
// TOPAL-COMPILER-GENERATOR-FUNCTION-BOUNDARY-001.
fn transfers(compiler: &Path, application: &Path) {
    for (source, expected) in [
        (
            include_str!("../../../../examples/language/custom-generator-function-parameter.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-function-result.t"),
            "()\n",
        ),
        (
            include_str!(
                "../../../../examples/language/custom-generator-character-return-parameter.t"
            ),
            "\"R\"\n",
        ),
        (
            include_str!(
                "../../../../examples/language/custom-generator-character-return-result.t"
            ),
            "\"R\"\n",
        ),
        (
            include_str!(
                "../../../../examples/language/custom-generator-generic-function-boundaries.t"
            ),
            "\"done\"\n",
        ),
        (
            include_str!(
                "../../../../examples/language/custom-generator-compound-function-boundaries.t"
            ),
            "(8, \"done\")\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-list-values.t"),
            "Entry ( 7, Entry ( 9, Empty ) )\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }
    let source = include_str!(
        "../../../../examples/language/custom-generator-generic-function-boundaries.t"
    );
    let ir = translate(compiler, source);
    let entry = ir.split_once("define internal ptr @f..answer(").unwrap().1;
    let (begin, end) = entry
        .split_once("%owned = call fastcc i32 @f.make(")
        .unwrap();
    assert!(begin.contains("%x.initial = freeze ptr"));
    assert!(end.contains("call fastcc ptr @f.consume(i32 %owned, ptr %x.initial)"));
    let list = include_str!("../../../../examples/language/custom-generator-list-values.t");
    let ir = translate(compiler, list);
    let method = ir
        .split_once("define internal fastcc ptr @f.consume(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    assert!(method.find("@entry.count(").unwrap() < method.find("@list.append(").unwrap());
    let caller = ir.split_once("define internal ptr @f..answer(").unwrap().1;
    assert_eq!(caller.matches("call ptr @cons(").count(), 1);
    assert!(!method.contains("call ptr @cons("));
    for bad in [
        source.replace("Generator Int Unit String", "Generator String Unit String"),
        source.replace("numbers initial", "numbers 1"),
        source.replace("result : String", "result : Boolean"),
        source.replace("consume generated", "consume other"),
        source.replace("numbers initial", "numbers missing"),
        source.replace("result : String is generated", "result : String is missing"),
        format!("{source}consume generated\n"),
        list.replace("entry-count values", "entry-count initial"),
    ] {
        let rejected = run(compiler, bad.as_bytes());
        assert_eq!(rejected.status.code(), Some(65), "{bad}");
        assert!(rejected.stdout.is_empty());
    }
}

// TOPAL-COMPILER-GENERATOR-FINAL-DECISION-001.
fn final_decision(compiler: &Path, application: &Path) {
    let decision = include_str!("../../../../examples/language/custom-generator-final-decision.t");
    check_closed(compiler, application, decision, "\"accepted\"\n");
    check_closed(
        compiler,
        application,
        &decision.replace("describe true", "describe false"),
        "\"rejected\"\n",
    );
    for bad in [
        decision.replace("true then", "false then"),
        decision.replace("otherwise", "true then"),
        decision.replace("otherwise \"rejected\"", "otherwise false"),
        decision.replace("    otherwise \"rejected\"\n", ""),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-NAMESPACE-GENERATOR-001.
fn namespaces(compiler: &Path, application: &Path) {
    let alias = include_str!("../../../../examples/language/namespace-generator.t");
    check_closed(compiler, application, alias, "()\n");
    let live = alias
        .replace("api is root\n", "")
        .replace("api once", "root once");
    check_closed(compiler, application, &live, "()\n");
    for bad in [
        alias.replace("api once", "other once"),
        alias.replace("api once", "api missing"),
        alias
            .replace("api is root\n", "")
            .replace("once is generator", "api is root\nonce is generator"),
        alias.replace("generated is api", "api is api"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-GENERATOR-NESTED-OPTIONAL-001 and
// TOPAL-COMPILER-GENERATOR-NESTED-NONE-001.
fn optional_pairs(compiler: &Path, application: &Path) {
    let some =
        include_str!("../../../../examples/language/custom-generator-nested-optional-values.t");
    let none = include_str!("../../../../examples/language/custom-generator-nested-none-values.t");
    check_closed(compiler, application, some, "Some (8, \"done\")\n");
    check_closed(compiler, application, none, "None\n");
    let source = format!(
        r#"{}read is fn (x : Optional (Int, String)) -> (Int, String)
  x
    Some pair then pair
    None then (0, "missing")
a : Optional (Int, String) is Some (1, "abc")
b : Optional (Int, String) is None
(a, b, read a, read b, a = b, a = (Some (2, "abc")), a != (Some (1, "def")), b = b)
"#,
        super::HEADER
    );
    check_closed(
        compiler,
        application,
        &source,
        "(Some (1, \"abc\"), None, (1, \"abc\"), (0, \"missing\"), false, false, true, true)\n",
    );
    for bad in [
        some.replace("yield initial", "yield missing"),
        some.replace("yields Optional", "yields"),
        some.replace("Some (8, \"done\")", "Some (\"done\", 8)"),
        none.replace(
            "candidate = (None (Int, String))",
            "candidate = (None (Int, List Int))",
        ),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-GENERATOR-ITERATE-CONSTRUCT-001,
// TOPAL-COMPILER-GENERATOR-UNFOLD-CONSTRUCT-001 and their consumers.
fn pipelines(compiler: &Path, application: &Path) {
    let iterate = include_str!("../../../../examples/language/iterate-generator.t");
    let prefix = include_str!("../../../../examples/language/iterate-take-while.t");
    let unfold = include_str!("../../../../examples/language/unfold-generator.t");
    let collect = include_str!("../../../../examples/language/generated-collect.t");
    let copy = include_str!("../../../../examples/language/unfold-collect.t");
    let each = include_str!("../../../../examples/language/generated-foreach.t");
    for source in [iterate, prefix, unfold] {
        check_closed(compiler, application, source, "<Generator Int Unit Unit>\n");
        let ir = translate(compiler, source);
        assert!(!ir.contains("call ptr @f..int.add("));
        assert!(!ir.contains("br label %iterate"));
        assert!(!ir.contains("br label %unfold"));
    }
    check_closed(
        compiler,
        application,
        collect,
        "Entry ( 0, Entry ( 1, Entry ( 2, Entry ( 3, Entry ( 4, Empty ) ) ) ) )\n",
    );
    check_closed(
        compiler,
        application,
        copy,
        "Entry ( 4, Entry ( 5, Entry ( 6, Empty ) ) )\n",
    );
    check_closed(compiler, application, each, "()\n");
    let empty = copy.replace("Entry (4, Entry (5, Entry (6, Empty)))", "Empty");
    check_closed(compiler, application, &empty, "Empty\n");
    let computed = copy.replace("Entry (4,", "Entry (2 + 2,");
    check_closed(
        compiler,
        application,
        &computed,
        "Entry ( 4, Entry ( 5, Entry ( 6, Empty ) ) )\n",
    );
    let action = each.replace("_ is digit", "_ is digit + 2");
    check_closed(compiler, application, &action, "()\n");
    let ir = translate(compiler, &action);
    let body = ir
        .split_once("visit:\n")
        .unwrap()
        .1
        .split_once("advance:\n")
        .unwrap()
        .0;
    assert_eq!(body.matches("call ptr @f..int.add(").count(), 1);
    check_closed(
        compiler,
        application,
        &collect.replace("value < 5", "value < 0"),
        "Empty\n",
    );
    let descending = collect
        .replace("value + 1", "value - 3")
        .replace("value < 5", "value > -8");
    check_closed(
        compiler,
        application,
        &descending,
        "Entry ( 0, Entry ( -3, Entry ( -6, Empty ) ) )\n",
    );
    for source in [each, collect] {
        let ir = translate(compiler, source);
        let loop_code = ir
            .split_once("iterate:\n")
            .unwrap()
            .1
            .split_once("finish:\n")
            .unwrap()
            .0;
        let (predicate, accepted) = loop_code.split_once("visit:\n").unwrap();
        assert!(predicate.contains("br i1 %accepted"));
        let (body, next) = accepted.split_once("advance:\n").unwrap();
        assert_eq!(body.contains("call ptr @cons("), source == collect);
        assert_eq!(next.matches("call ptr @f..int.add(").count(), 1);
    }
    for bad in [
        iterate.replace("value + 1", "value < 1"),
        iterate.replace("numbers is", "_ is"),
        format!("{iterate}numbers\n"),
        prefix.replace("value < 10", "value + 10"),
        collect.replace(" take-while ({ value } value < 5)", ""),
        collect.replace("value + 1", "value + missing"),
        each.replace("_ is digit", "_ is digits"),
        each.replace("completed is digits", "completed is other"),
        copy.replace("uncons remaining", "uncons values"),
        copy.replace("List Int", "List String"),
        format!("{copy}collect generated\n"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

fn examples(compiler: &Path, application: &Path) {
    for (source, expected) in [
        (
            include_str!("../../../../examples/language/custom-generator-enum-values.t"),
            "Second\n",
        ),
        (
            include_str!("../../../../examples/language/custom-single-yield-generator.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-multiple-yield-generator.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-local-binding.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-suspension.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-early-return.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-resume-binding.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-string-input.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-string-yield.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-discard-between-yields.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-unit-values.t"),
            "()\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-final-character.t"),
            "\"R\"\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-string-return.t"),
            "\"done\"\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-explicit-return.t"),
            "\"done\"\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-return-after-yield.t"),
            "\"done\"\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-boolean-values.t"),
            "false\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-int-values.t"),
            "1000000000000000000000000000000\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-rational-values.t"),
            "Rational ( 2, 3 )\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-nat-values.t"),
            "8\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-optional-values.t"),
            "None\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-comparison-values.t"),
            "Greater\n",
        ),
        (
            include_str!("../../../../examples/language/custom-generator-product-values.t"),
            "(8, \"done\")\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }
}

fn ordering(compiler: &Path, application: &Path) {
    let once = include_str!("../../../../examples/language/custom-single-yield-generator.t");
    let early = include_str!("../../../../examples/language/custom-generator-early-return.t");
    let twice = include_str!("../../../../examples/language/custom-generator-suspension.t");
    let ir = translate(compiler, twice);
    let first = ir.find("%x.suspended-value-1 =").unwrap();
    let local = ir.find("%x.copy =").unwrap();
    let next = ir.find("%x.suspended-value-2 =").unwrap();
    assert!(first < local && local < next);
    assert!(!translate(compiler, early).contains("suspended-value"));
    let additions = include_str!("../../../../examples/language/custom-generator-int-values.t");
    let ir = translate(compiler, additions);
    let answer = ir
        .split_once("define internal ptr @f..answer(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    let calls: Vec<_> = answer
        .lines()
        .filter(|line| line.contains("@f..int.add("))
        .collect();
    assert_eq!(calls.len(), 2);
    assert!(calls[0].contains("%x.suspended-value-1"));
    assert!(calls[1].contains("%x.initial"));
    let natural = include_str!("../../../../examples/language/custom-generator-nat-values.t");
    let string = include_str!("../../../../examples/language/custom-generator-string-yield.t");
    let ir = translate(compiler, string);
    assert_eq!(
        ir.matches("call i64 @size(ptr %x.suspended-value-").count(),
        2
    );
    check_closed(
        compiler,
        application,
        &once.replace("\"T\"", "\"æ\""),
        "()\n",
    );
    for bad in [
        once.replace("resumes Unit", "resumes Boolean"),
        once.replace("once \"T\"", "once \"TT\""),
        once.replace("yield initial", "yield missing"),
        once.replace("generated foreach", "missing foreach"),
        once.replace("  _ is String character", "  _ is String initial"),
        once.replace("  ()", "  true"),
        early.replace("String character", "not character"),
        early.replace("String character", "character + 2"),
        once.replace("generated is", "once is"),
        once.replace("yield initial", "yield \"ab\""),
        natural.replace("initial + 1", "initial + -8"),
        natural.replace("initial + 1", "initial + 1 - 20"),
        string.replace("yield \"\"", "yield suspended-value-1"),
        string.replace("  ()", "  suspended-value-1"),
        format!("{once}\ngenerated foreach {{ again }}\n  _ is String again\n"),
        once.split_once("generated foreach").unwrap().0.to_owned(),
        twice.replace("yield initial", "yield copy"),
    ] {
        let rejected = run(compiler, bad.as_bytes());
        assert_eq!(rejected.status.code(), Some(65), "{bad}");
        assert!(rejected.stdout.is_empty());
    }
}
