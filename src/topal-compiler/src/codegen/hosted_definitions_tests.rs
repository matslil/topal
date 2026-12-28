use super::*;
use topal_language::compiler::{CompilerSourceModule, analyze_for_compiler_with_modules};

#[test]
fn argument_bindings_are_borrowed_until_the_first_capture() {
    // TOPAL-COMPILER-FUNCTION-AGGREGATE-CAPTURE-001. A nested capture may
    // shadow an existing name only during this call. Visit inputs once.
    let enclosing = BTreeMap::from([("offset".into(), LlValue::Int("%outer".into()))]);
    let mut seen = Vec::new();
    let values = call_argument_values(&[0, 1, 2, 3], &enclosing, |&position, bindings| {
        seen.push(position);
        assert_eq!(std::ptr::eq(bindings, &enclosing), position < 2);
        match position {
            0 => LlValue::List {
                value: "%list".into(),
                element: CompilerType::Function,
                function_captures: vec![Vec::new()],
            },
            1 => {
                assert_eq!(bindings["offset"].integer(), "%outer");
                LlValue::Tuple(vec![LlValue::Record {
                    fields: vec![(
                        "functions".into(),
                        LlValue::List {
                            value: "%nested".into(),
                            element: CompilerType::Function,
                            function_captures: vec![
                                vec![("offset".into(), LlValue::Int("%first".into()))],
                                vec![("offset".into(), LlValue::Int("%second".into()))],
                            ],
                        },
                    )],
                    order: vec!["0".into()],
                }])
            }
            2 => LlValue::Optional {
                value: "%optional".into(),
                payload: CompilerType::Function,
                function_captures: vec![("copy".into(), bindings["offset"].clone())],
            },
            3 => bindings["copy"].clone(),
            _ => unreachable!(),
        }
    });
    assert_eq!(seen, [0, 1, 2, 3]);
    assert_eq!(values[3].integer(), "%second");
    assert_eq!(enclosing["offset"].integer(), "%outer");
    assert!(!enclosing.contains_key("copy"));
}

#[test]
fn ordinary_arguments_share_the_enclosing_bindings() {
    let enclosing = BTreeMap::from([("input".into(), LlValue::Int("%input".into()))]);
    let mut emit = |_: &usize, bindings: &BTreeMap<String, LlValue>| {
        assert!(std::ptr::eq(bindings, &enclosing));
        bindings["input"].clone()
    };
    assert!(call_argument_values(&[], &enclosing, &mut emit).is_empty());
    let values = call_argument_values(&[0, 1, 2], &enclosing, &mut emit);
    assert_eq!(values.len(), 3);
    assert!(values.iter().all(|value| value.integer() == "%input"));
}

fn private_body<'a>(llvm: &'a str, ty: &str, name: &str) -> &'a str {
    let signature = format!("define internal fastcc {ty} @topal.fn.{name}.");
    let (_, definition) = llvm.split_once(&signature).expect("private definition");
    definition.split_once("\n}").expect("end of definition").0
}

#[test]
fn sum_clones_share_slots_until_attaching_a_nested_capture() {
    // TOPAL-COMPILER-SUM-001, TOPAL-COMPILER-SUM-FUNCTION-001.
    use std::rc::Rc;
    use topal_language::compiler::CompilerSumAlternative;

    fn wrapped(name: &str, payload: CompilerType) -> CompilerType {
        CompilerType::Sum(CompilerSumType {
            name: name.into(),
            positional: false,
            alternatives: [
                CompilerSumAlternative {
                    name: "Present".into(),
                    payload: Some(payload),
                },
                CompilerSumAlternative {
                    name: "Missing".into(),
                    payload: None,
                },
            ]
            .into(),
        })
    }

    let ty = wrapped("Envelope", wrapped("Operation", CompilerType::Function));
    let original = zero_machine_value(&ty);
    let mut copy = original.clone();
    let LlValue::Sum {
        payloads: prior, ..
    } = &original
    else {
        unreachable!()
    };
    let LlValue::Sum { payloads, .. } = &copy else {
        unreachable!()
    };
    assert!(Rc::ptr_eq(prior, payloads));
    let path = CompilerAggregatePathElement::SumPayload("Present".into());
    attach_function_capture(
        &mut copy,
        &[path.clone(), path],
        "offset".into(),
        LlValue::Int("%local".into()),
    );
    let LlValue::Sum { payloads, .. } = &copy else {
        unreachable!()
    };
    assert!(!Rc::ptr_eq(prior, payloads));
    assert!(prior[1].is_none() && payloads[1].is_none());
    assert!(function_capture_value(&original, "offset").is_none());
    assert_eq!(
        function_capture_value(&copy, "offset").unwrap().integer(),
        "%local"
    );
    let mut bindings = BTreeMap::new();
    extend_function_capture_environment(&mut bindings, &copy);
    assert_eq!(bindings["offset"].integer(), "%local");
}

#[test]
fn unchanged_sums_use_the_exact_parameter_and_call_result() {
    // TOPAL-COMPILER-SUM-001, TOPAL-COMPILER-DEBUG-001
    let program = topal_language::compiler::analyze_for_compiler(
        "use language (version is v0.1)
Message is Union
  Stop
  Move : (Int, Int)
forward is fn (item : Message) -> Message
  item
relay is fn (item : Message) -> Message
  forward item
relay (Move (3, 5))
",
    )
    .unwrap();
    let llvm = compare_emission(&program, "forward.t");
    let ty = "{ i32, { ptr, ptr } }";
    let forward = private_body(&llvm, ty, "forward");
    assert!(forward.contains(&format!("extractvalue {ty} %arg0, 0")));
    assert!(!forward.contains(&format!("extractvalue {ty} %arg0, 1")));
    assert!(forward.contains(&format!("store {ty} %arg0")));
    assert!(forward.contains(&format!("ret {ty} %arg0,")));
    let relay = private_body(&llvm, ty, "relay");
    let call = relay
        .lines()
        .find(|line| line.contains(&format!("call fastcc {ty} @topal.fn.forward.")))
        .unwrap();
    assert!(call.contains(&format!("({ty} %arg0)")));
    let result = call.trim().split_once(" = ").unwrap().0;
    assert!(relay.contains(&format!("ret {ty} {result},")));
    assert!(!forward.contains("insertvalue"));
    assert!(!relay.contains("insertvalue"));
    assert!(llvm.contains(&format!("insertvalue {ty} poison, i32 1, 0")));
}

#[test]
fn inactive_nested_sum_slots_start_at_zero_without_rebuilding_fields() {
    // TOPAL-COMPILER-SUM-001. Tags count every alternative. Only
    // payload-bearing alternatives occupy fields after the tag.
    let program = topal_language::compiler::analyze_for_compiler(
        "use language (version is v0.1)
Message is Union
  Stop
  Move : (Int, Int)
Envelope is Union
  Blank
  Packet : Message
  Wait
  Mark : Boolean
  Point : (Int, Int)
mark is fn (flag : Boolean) -> Envelope
  Mark flag
wait is fn (flag : Boolean) -> Envelope
  Wait
point is fn (value : Int) -> Envelope
  Point (value, value)
(mark true, wait false, point 7)
",
    )
    .unwrap();
    let llvm = compare_emission(&program, "construct.t");
    let ty = "{ i32, { i32, { ptr, ptr } }, i1, { ptr, ptr } }";
    let mark = private_body(&llvm, ty, "mark");
    let wait = private_body(&llvm, ty, "wait");
    let point = private_body(&llvm, ty, "point");
    assert!(mark.contains(&format!("insertvalue {ty} zeroinitializer, i32 3, 0")));
    assert_eq!(mark.matches("insertvalue").count(), 2);
    assert!(mark.contains(", i1 %arg0, 2, !dbg"));
    assert!(wait.contains(&format!("insertvalue {ty} zeroinitializer, i32 2, 0")));
    assert_eq!(wait.matches("insertvalue").count(), 1);
    assert!(point.contains(&format!("insertvalue {ty} zeroinitializer, i32 4, 0")));
    assert_eq!(point.matches("insertvalue { ptr, ptr }").count(), 2);
    assert!(point.contains(", 3, !dbg"));
}

#[test]
fn inactive_record_keeps_its_order_selectors() {
    // TOPAL-COMPILER-SUM-001, TOPAL-COMPILER-RECORD-BOUNDARY-001
    let program = topal_language::compiler::analyze_for_compiler(
        "use language (version is v0.1)
Reply is Union
  Missing
  Pair : (Int, Int)
  Named : Record (a : Int, b : Int)
missing is fn (flag : Boolean) -> Reply
  Missing
missing false
",
    )
    .unwrap();
    let llvm = compare_emission(&program, "record.t");
    let ty = "{ i32, { ptr, ptr }, { ptr, ptr, i32, i32 } }";
    let missing = private_body(&llvm, ty, "missing");
    assert!(missing.contains(&format!("insertvalue {ty} poison, i32 0, 0")));
    assert!(missing.contains(", i32 1, 3, !dbg"));
}

#[test]
fn nested_tags_follow_their_actual_uses() {
    // TOPAL-COMPILER-SUM-001, TOPAL-COMPILER-SUM-EQUALITY-001,
    // TOPAL-COMPILER-DEBUG-001. A match can bind the aggregate for
    // debug information even when it does not inspect its inner tag.
    let program = topal_language::compiler::analyze_for_compiler(
        "use language (version is v0.1)
Message is Union
  Stop
  Move : (Int, Int)
Envelope is Union
  EmptyEnvelope
  Packet : Message
forward is fn (item : Envelope) -> Envelope
  item
unwrap is fn (item : Envelope) -> Message
  item
    Packet inner then inner
    EmptyEnvelope then Stop
stopped is fn (item : Envelope) -> Boolean
  item
    Packet inner then inner = Stop
    EmptyEnvelope then false
value is forward (Packet (Move (3, 5)))
(unwrap value, stopped value)
",
    )
    .unwrap();
    let llvm = compare_emission(&program, "nested.t");
    let message = "{ i32, { ptr, ptr } }";
    let envelope = format!("{{ i32, {message} }}");
    let field = format!("extractvalue {envelope} %arg0, 1");
    let tag = format!("extractvalue {message} ");
    let forward = private_body(&llvm, &envelope, "forward");
    assert!(!forward.contains(&field));
    assert!(!forward.contains(&tag));
    // The returned join also has a Message tag. Follow the specific
    // incoming field, independently of projections of the joined value.
    let reads_inner_tag = |body: &str| {
        let line = body.lines().find(|line| line.contains(&field)).unwrap();
        let inner = line.trim().split_once(" = ").unwrap().0;
        assert!(body.contains(&format!("store {message} {inner},")));
        body.contains(&format!("{tag}{inner}, 0"))
    };
    let unwrap = private_body(&llvm, message, "unwrap");
    assert!(!reads_inner_tag(unwrap));
    assert!(unwrap.contains(&format!("phi {message} ")));
    let stopped = private_body(&llvm, "i1", "stopped");
    assert!(reads_inner_tag(stopped));
    assert!(stopped.contains("switch i32 "));
}

#[test]
fn hosted_locations_share_only_the_same_scope_and_source_start() {
    // TOPAL-COMPILER-DEBUG-001. The column counts characters, while
    // the span uses bytes. A new function starts with an empty map.
    let mut debug = DebugInfo::new("source.t", false, false);
    debug.set_source(topal_source::SourceText::new("a\nøbc").unwrap());
    let start = Span::new(4, 5);
    assert_ne!(debug.location(start, 5), debug.location(start, 5));
    debug.begin_hosted_function();
    let before = debug.nodes.len();
    let first = debug.location(start, 5);
    let other = debug.location(start, 6);
    let later = debug.location(Span::new(5, 6), 5);
    assert_eq!(first, debug.location(Span::new(4, 6), 5));
    assert_eq!(debug.nodes.len(), before + 3);
    assert_eq!(
        debug.nodes[first],
        "!DILocation(line: 2, column: 2, scope: !5)"
    );
    assert_eq!(
        debug.nodes[other],
        "!DILocation(line: 2, column: 2, scope: !6)"
    );
    assert_eq!(
        debug.nodes[later],
        "!DILocation(line: 2, column: 3, scope: !5)"
    );
    debug.begin_hosted_function();
    assert_ne!(first, debug.location(start, 5));
}

#[test]
fn deferred_fields_match_eager_text_and_debug_order() {
    // TOPAL-COMPILER-O0-001, TOPAL-COMPILER-DEBUG-001. Include consecutive
    // projections, a block boundary and a final projection after all lines.
    let mut body = FunctionBody::new(1);
    let mut eager = FunctionBody::new(1);
    let mut debug = DebugInfo::new("order.t", false, false);
    let mut reference = DebugInfo::new("order.t", false, false);
    let span = Span::new(0, 0);
    let ty = "{ i1, i1 }";
    for (index, operand) in [(0, "%arg0"), (1, "%arg0"), (0, "%arg1"), (1, "%arg1")] {
        let value = body.project_field(ty, operand, index, span, &mut debug);
        assert_eq!(
            value,
            eager.instruction(
                &format!("extractvalue {ty} {operand}, {index}"),
                span,
                &mut reference,
            )
        );
        if value == "%v1" {
            for builder in [&mut body, &mut eager] {
                builder.terminator("br label %next", 2);
                builder.start_block("next");
                builder.instruction_without_debug("or i1 %v1, false");
            }
        }
    }
    assert_eq!(body.projection_types.len(), 1);
    assert_eq!(body.projections.len(), 4);
    assert_eq!(body.lines.len(), 4);
    assert_eq!(debug.nodes, reference.nodes);
    assert_eq!(body.render(), eager.render());
    let live: Vec<_> = eager
        .lines
        .iter()
        .filter(|line| !line.contains("extractvalue") || line.starts_with("  %v1 ="))
        .cloned()
        .collect();
    assert_eq!(body.render_hosted(), live.join("\n"));
}

#[test]
fn nested_product_debug_shadow_stores_the_exact_call_result() {
    // TOPAL-COMPILER-DEBUG-001, TOPAL-COMPILER-TUPLE-RESULT-001,
    // TOPAL-COMPILER-RECORD-BOUNDARY-001. Display order differs from layout.
    let program = topal_language::compiler::analyze_for_compiler(
        "use language (version is v0.1)
pair is fn (n : Int) -> (Record (a : Int, b : Int), Boolean)
  ((b is 3, a is n), true)
sample is pair 5
sample
",
    )
    .unwrap();
    let llvm = compare_emission(&program, "sample.t");
    let ty = "{ { ptr, ptr, i32, i32 }, i1 }";
    let (_, main) = llvm
        .split_once("define internal void @topal.main()")
        .unwrap();
    let (main, _) = main.split_once("\n}").unwrap();
    let call = format!("call fastcc {ty} @topal.fn.pair.");
    assert_eq!(main.matches(&call).count(), 1);
    let line = main.lines().find(|line| line.contains(&call)).unwrap();
    let result = line.trim().split_once(" = ").unwrap().0;
    assert!(main.contains(&format!("store {ty} {result}, ptr ")));
    assert!(main.contains("#dbg_declare(ptr"));
    assert!(llvm.contains("DILocalVariable(name: \"sample\""));
    assert!(!main.contains(&format!("insertvalue {ty} ")));
    assert!(llvm.contains(&format!("insertvalue {ty} poison")));
}

#[test]
fn nested_records_keep_their_selectors_in_new_tuple_arguments_and_results() {
    // TOPAL-COMPILER-TUPLE-PARAMETER-001, TOPAL-COMPILER-TUPLE-RESULT-001,
    // TOPAL-COMPILER-RECORD-BOUNDARY-001. The outer product is still built.
    let program = topal_language::compiler::analyze_for_compiler(
        "use language (version is v0.1)
retain is fn (item : (Record (a : Int, b : Int), Boolean)) -> (Record (a : Int, b : Int), Boolean)
  item
relay is fn (item : Record (a : Int, b : Int)) -> (Record (a : Int, b : Int), Boolean)
  retain (item, true)
relay (b is 3, a is 7)
",
    )
    .unwrap();
    let llvm = compare_emission(&program, "relay.t");
    let record = "{ ptr, ptr, i32, i32 }";
    let tuple = format!("{{ {record}, i1 }}");
    let relay = private_body(&llvm, &tuple, "relay");
    assert!(relay.contains(&format!("insertvalue {tuple} poison, {record} %arg0, 0")));
    assert_eq!(relay.matches("call fastcc").count(), 1);
    for function in [relay, private_body(&llvm, &tuple, "retain")] {
        assert!(function.contains(&format!("extractvalue {tuple} ")));
        assert!(function.contains(&format!("ret {tuple} ")));
        assert!(!function.contains(&format!("insertvalue {record} ")));
        assert!(!function.contains(&format!("extractvalue {record} ")));
    }
    assert!(llvm.contains(", i32 1, 2, !dbg"));
    assert!(llvm.contains(", i32 0, 3, !dbg"));
}

#[test]
fn tuple_payload_and_debug_copy_use_the_complete_pair() {
    // TOPAL-COMPILER-SUM-001, TOPAL-COMPILER-DEBUG-001.
    let program = topal_language::compiler::analyze_for_compiler(
        "use language (version is v0.1)
Message is Union
  Stop
  Move : (Int, Int)
wrap is fn (item : (Int, Int)) -> Message
  Move item
inspect is fn (message : Message) -> Boolean
  message
    Move pair then pair = (3, 5)
    Stop then false
inspect (wrap (3, 5))
",
    )
    .unwrap();
    let llvm = compare_emission(&program, "payload.t");
    let message = "{ i32, { ptr, ptr } }";
    let wrap = private_body(&llvm, message, "wrap");
    assert!(wrap.contains(", { ptr, ptr } %arg0, 1, !dbg"));
    assert!(!wrap.contains("insertvalue { ptr, ptr }"));
    let inspect = private_body(&llvm, "i1", "inspect");
    let payload = inspect
        .lines()
        .find(|line| line.contains(&format!("extractvalue {message} %arg0, 1")))
        .unwrap()
        .trim()
        .split_once(" = ")
        .unwrap()
        .0;
    assert!(inspect.contains(&format!("store {{ ptr, ptr }} {payload}, ptr ")));
    assert!(llvm.contains("DILocalVariable(name: \"pair\""));
}

#[test]
fn debug_products_require_one_source_and_every_order_selector() {
    use CompilerType::{Int, Record, Tuple};
    let program =
        topal_language::compiler::analyze_for_compiler("use language (version is v0.1)\ntrue\n")
            .unwrap();
    let mut generator = Generator::new(&program, "products.t");
    let mut body = FunctionBody::new(1);
    let span = Span::new(0, 0);
    let ty = Record(vec![("a".into(), Int), ("b".into(), Int)]);
    let record = generator.emit_extracted_machine_value("%arg0", &ty, &mut body, span);
    assert_eq!(body.projected_product(&record, &ty), Some("%arg0"));
    let LlValue::Record { fields, mut order } = record else {
        unreachable!()
    };
    order.swap(0, 1);
    let changed = LlValue::Record { fields, order };
    assert_eq!(body.projected_product(&changed, &ty), None);
    let result = generator.binding_shadow_operand(&changed, &ty, &mut body, span);
    assert_ne!(result, "%arg0");
    let text = body.render_hosted();
    assert!(text.contains("i32 %v3, 2, !dbg"));
    assert!(text.contains("i32 %v2, 3, !dbg"));

    let ty = Tuple(vec![Int, Int]);
    let pair = generator.emit_extracted_machine_value("%arg1", &ty, &mut body, span);
    let other = generator.emit_extracted_machine_value("%arg2", &ty, &mut body, span);
    let (LlValue::Tuple(left), LlValue::Tuple(right)) = (pair, other) else {
        unreachable!()
    };
    let short = LlValue::Tuple(vec![left[0].clone()]);
    assert_eq!(body.projected_product(&short, &ty), None);
    for fields in [
        vec![left[0].clone(), right[1].clone()],
        vec![left[1].clone(), left[0].clone()],
        vec![left[0].clone(), LlValue::Int("null".into())],
    ] {
        let value = LlValue::Tuple(fields);
        assert_eq!(body.projected_product(&value, &ty), None);
        let operand = generator.emit_field_operand(&value, &ty, &mut body, span);
        assert!(operand.starts_with("{ ptr, ptr } %v"));
    }
    let same = LlValue::Tuple(left);
    assert_eq!(
        generator.binding_shadow_operand(&same, &ty, &mut body, span),
        "%arg1"
    );
    generator.kernel_library_mode = true;
    assert_ne!(
        generator.emit_field_operand(&same, &ty, &mut body, span),
        "{ ptr, ptr } %arg1"
    );
    assert_ne!(
        generator.binding_shadow_operand(&same, &ty, &mut body, span),
        "%arg1"
    );
}

#[test]
fn hosted_projections_retain_debug_ancestors_and_other_instructions() {
    // TOPAL-COMPILER-DEBUG-001, TOPAL-COMPILER-O0-001
    let mut body = FunctionBody::new(0);
    let mut debug = DebugInfo::new("fields.t", false, false);
    let span = Span::new(0, 0);
    let ty = "{ { i1, i1 }, { i1, i1 } }";
    let left = body.project_field(ty, "%arg0", 0, span, &mut debug);
    let right = body.project_field(ty, "%arg0", 1, span, &mut debug);
    body.project_field("{ i1, i1 }", &left, 0, span, &mut debug);
    let flag = body.project_field("{ i1, i1 }", &right, 1, span, &mut debug);
    body.debug_value_operand(&format!("i1 {flag}"), 1, 2);
    body.instruction_without_debug("call i1 @other()");
    body.terminator("ret void", 3);

    let full = body.render();
    assert_eq!(full.matches("extractvalue").count(), 4);
    let hosted = body.render_hosted();
    assert_eq!(hosted.matches("extractvalue").count(), 2);
    assert!(hosted.contains(&format!("{right} = extractvalue")));
    assert!(hosted.contains(&format!("{flag} = extractvalue")));
    assert!(hosted.contains(&format!("#dbg_value(i1 {flag},")));
    assert!(hosted.contains("call i1 @other()"));
    assert_eq!(body.render(), full);
}

#[test]
fn hosted_projections_keep_a_later_loop_input_by_its_whole_number() {
    // TOPAL-COMPILER-O0-001. %v10 is used on the back edge, %v1 is dead.
    let mut body = FunctionBody::new(0);
    let mut debug = DebugInfo::new("loop.t", false, false);
    body.terminator("br label %loop", 1);
    body.start_block("loop");
    body.instruction_without_debug("phi i1 [ false, %entry ], [ %v10, %loop ]");
    for _ in 0..10 {
        body.project_field("{ i1, i1 }", "%arg0", 0, Span::new(0, 0), &mut debug);
    }
    body.terminator("br i1 %v0, label %loop, label %done", 2);
    body.start_block("done");
    body.terminator("ret void", 3);
    let hosted = body.render_hosted();
    assert_eq!(hosted.matches("extractvalue").count(), 1);
    assert!(hosted.contains("%v10 = extractvalue"));
    assert!(!hosted.contains("%v1 ="));
}

#[test]
fn sum_join_builds_a_new_operand_from_both_predecessors() {
    // TOPAL-COMPILER-SUM-001. An input may be used on just one edge.
    let program = topal_language::compiler::analyze_for_compiler(
        "use language (version is v0.1)
Message is Union
  Stop
  Move : Int
choose is fn (flag : Boolean, (left : Message, right : Message)) -> Message
  flag
    true then left
    false then right
choose (false, (Move 3, Stop))
",
    )
    .unwrap();
    let llvm = compare_emission(&program, "join.t");
    let ty = "{ i32, ptr }";
    let body = private_body(&llvm, ty, "choose");
    assert!(body.contains("phi i32 "));
    assert!(body.contains("phi ptr "));
    assert!(body.contains(&format!("insertvalue {ty} poison, i32 %")));
    assert!(!body.contains(&format!("ret {ty} %arg")));
}

#[test]
fn nested_sum_join_preserves_the_whole_incoming_value() {
    // TOPAL-COMPILER-SUM-001, TOPAL-COMPILER-DEBUG-001
    let program = topal_language::compiler::analyze_for_compiler(
        "use language (version is v0.1)
Message is Union
  Stop
  Move : (Int, Int)
  Wait
  Mark : Boolean
choose is fn (flag : Boolean, item : Message) -> Message
  flag
    true then item
    false then Stop
relay is fn (flag : Boolean, item : Message) -> Message
  flag
    true then choose (flag, item)
    false then Wait
relay (true, Move (3, 5))
",
    )
    .unwrap();
    let llvm = compare_emission(&program, "edges.t");
    let ty = "{ i32, { ptr, ptr }, i1 }";
    let choose = private_body(&llvm, ty, "choose");
    let relay = private_body(&llvm, ty, "relay");
    for body in [choose, relay] {
        assert_eq!(body.matches(" = phi ").count(), 1);
        let join = body
            .lines()
            .find(|line| line.contains(&format!(" = phi {ty} ")))
            .unwrap();
        let result = join.trim().split_once(" = ").unwrap().0;
        assert!(body.contains(&format!("ret {ty} {result},")));
        assert!(!body.contains("insertvalue"));
        assert!(body.contains(&format!("store {ty} %arg1")));
    }
    assert!(choose.contains("[%arg1, %decision.true"));
    assert!(choose.contains("[zeroinitializer, %decision.false"));
    assert!(relay.contains("[{ i32 2, { ptr, ptr } zeroinitializer, i1 zeroinitializer }, %"));
    let call = format!(" = call fastcc {ty} @topal.fn.choose.");
    assert_eq!(relay.matches(&call).count(), 1);
    let incoming = relay
        .split_once(&call)
        .unwrap()
        .0
        .lines()
        .last()
        .unwrap()
        .trim();
    assert!(relay.contains(&format!("[{incoming}, %decision.true")));
}

#[test]
fn nested_sum_construction_stays_on_the_selected_edge() {
    // TOPAL-COMPILER-SUM-001, TOPAL-COMPILER-O0-001. Only the true
    // edge computes the argument. Its exact aggregate must reach the phi.
    let program = topal_language::compiler::analyze_for_compiler(
        "use language (version is v0.1)
Message is Union
  Stop
  Move : Int
Envelope is Union
  Absent
  Packet : (Message, Int)
make is fn (n : Int) -> Message
  Move n
choose is fn (flag : Boolean, n : Int) -> Envelope
  flag
    true then Packet (make n, n)
    false then Absent
choose (true, 9)
",
    )
    .unwrap();
    let llvm = compare_emission(&program, "packed.t");
    let ty = "{ i32, { { i32, ptr }, ptr } }";
    let body = private_body(&llvm, ty, "choose");
    assert_eq!(body.matches("@topal.fn.make.").count(), 1);
    let (_, selected) = body.split_once("\ndecision.true").unwrap();
    let (selected, other) = selected.split_once("\ndecision.false").unwrap();
    assert!(selected.contains("@topal.fn.make."));
    let packed = selected
        .lines()
        .rfind(|line| line.contains(&format!("insertvalue {ty} ")))
        .unwrap()
        .trim()
        .split_once(" = ")
        .unwrap()
        .0;
    assert_eq!(body.matches(" = phi ").count(), 1);
    assert!(other.contains(&format!("phi {ty} [{packed}, %decision.true")));
    assert!(other.contains("[zeroinitializer, %decision.false"));
    assert!(!other.contains("insertvalue"));
}

#[test]
fn nested_sum_with_inactive_record_keeps_its_order_fields() {
    // TOPAL-COMPILER-SUM-001, TOPAL-COMPILER-RECORD-BOUNDARY-001.
    let program = topal_language::compiler::analyze_for_compiler(
        "use language (version is v0.1)
Message is Union
  Stop
  Move : Int
Envelope is Union
  Absent
  Packet : Message
  Named : Record (a : Int, b : Int)
choose is fn (flag : Boolean, item : Message) -> Envelope
  flag
    true then Packet item
    false then Absent
choose (false, Stop)
",
    )
    .unwrap();
    let llvm = compare_emission(&program, "record-edge.t");
    let ty = "{ i32, { i32, ptr }, { ptr, ptr, i32, i32 } }";
    let body = private_body(&llvm, ty, "choose");
    assert!(!body.contains(&format!("phi {ty} ")));
    assert!(body.contains("phi i32 [1, %decision.true"));
    assert!(body.contains(", [1, %decision.false"));
}

#[test]
fn selected_payload_and_product_siblings_keep_field_joins() {
    // TOPAL-COMPILER-SUM-001. A constructed payload needs its actual
    // operands. A sum inside a tuple must not split the block's phi list.
    let program = topal_language::compiler::analyze_for_compiler(
        "use language (version is v0.1)
Message is Union
  Stop
  Move : (Int, Int)
choose is fn (flag : Boolean, item : Message) -> Message
  flag
    true then item
    false then Move (7, 9)
pair is fn (flag : Boolean, item : Message) -> (Message, Boolean)
  flag
    true then (item, false)
    false then (Stop, true)
pair (false, choose (false, Stop))
",
    )
    .unwrap();
    let llvm = compare_emission(&program, "fields.t");
    let ty = "{ i32, { ptr, ptr } }";
    let choose = private_body(&llvm, ty, "choose");
    let pair = private_body(&llvm, &format!("{{ {ty}, i1 }}"), "pair");
    for body in [choose, pair] {
        assert!(body.contains("phi i32 "));
        assert_eq!(body.matches("phi ptr ").count(), 2);
        assert!(!body.contains(&format!("phi {ty} ")));
    }
    assert!(pair.contains("phi i1 "));
    let record = CompilerType::Record(vec![
        ("a".into(), CompilerType::Boolean),
        ("b".into(), CompilerType::Boolean),
    ]);
    assert!(!zero_filled_slot(&CompilerType::Tuple(vec![record])));
}

fn compare_emission(program: &CompilerProgram, source_name: &str) -> String {
    // TOPAL-COMPILER-O0-001, TOPAL-COMPILER-DEBUG-001. Compare all LLVM
    // including call arguments, definition order and debug information.
    let retained = Generator::new(program, source_name).emit();
    let compact = emit_owned_llvm(program.clone(), source_name);
    assert_eq!(
        compact, retained,
        "releasing aliases changed the LLVM module"
    );
    compact
}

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
    let llvm = compare_emission(&program, "switches-test.t");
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
    let llvm = compare_emission(&program, "nested-test.t");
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
fn computed_products_keep_each_call_site_and_share_their_reader() {
    // TOPAL-COMPILER-LIBRARY-SOURCE-001, TOPAL-COMPILER-O0-001
    let program = analyze_for_compiler_with_modules(
        "use language (version is v0.1)
use library sample (version is v0.1)
read is sample fields read
bytes : List Int is Entry (7, Entry (9, Empty))
(read (bytes, 0, 1), read (bytes, 1, 1))
",
        &[CompilerSourceModule {
            identity: vec!["sample".into(), "fields".into()],
            source_name: "sample/fields.t".into(),
            source: "use language (version is v0.1)
value is fn ((total : Int, scale : Int)) -> Int
  total
pub read is fn ((bytes : List Int, start : Int, width : Int)) -> Int
  field is bytes select-index (start .. (start + width))
  value (field fold (0, 1) { (n, scale), b } (n + (scale * b), scale * 256))
"
            .into(),
        }],
    )
    .unwrap();
    let [inner, outer, inner_again, outer_again] = program.functions.as_slice() else {
        panic!("expected two calls and two projections");
    };
    assert_ne!(
        outer.parameters[1].int_range,
        outer_again.parameters[1].int_range
    );
    let before = program.clone();
    let shared = shared_hosted_definitions(&program.functions);
    assert_eq!(shared[inner_again.symbol.as_str()], inner.symbol);
    assert_eq!(shared[outer_again.symbol.as_str()], outer.symbol);
    let llvm = compare_emission(&program, "fields-test.t");
    assert_eq!(llvm.matches(&format!("@{}(", outer.symbol)).count(), 3);
    assert!(!llvm.contains(&format!("@{}(", outer_again.symbol)));
    assert_eq!(program, before);

    // A different projection is observable even when both fields are Int.
    use CompilerExpressionKind as K;
    let mut changed = program.functions.clone();
    let K::PrivateBinding { body, .. } = &mut changed[3].body.result.kind else {
        panic!("the folded pair must be evaluated once")
    };
    let K::Call { arguments, .. } = &mut body.kind else {
        panic!("expected projection call")
    };
    arguments.swap(0, 1);
    assert!(!shared_hosted_definitions(&changed).contains_key(outer_again.symbol.as_str()));
}

#[test]
fn compound_operands_keep_their_positions() {
    let program = analyze_for_compiler_with_modules(
        "use language (version is v0.1)
use library sample (version is v0.1)
split is sample fields split
(split (9, 2), split (15, 4))
",
        &[CompilerSourceModule {
            identity: vec!["sample".into(), "fields".into()],
            source_name: "sample/fields.t".into(),
            source: "use language (version is v0.1)
parts is fn ((full : Int, remainder : Int), width : Int) -> (Int, Int, Int)
  (full, width, remainder)
pub split is fn (length : Int, width : Int) -> (Int, Int, Int)
  width = 0
    true then (0, 0, 0)
    false then parts (length /% width, width)
"
            .into(),
        }],
    )
    .unwrap();
    let [_, first, _, second] = program.functions.as_slice() else {
        panic!("expected two calls and two helpers");
    };
    let shared = shared_hosted_definitions(&program.functions);
    assert_eq!(shared[second.symbol.as_str()], first.symbol);
    let mut changed = program.functions.clone();
    use CompilerExpressionKind as K;
    let K::BooleanDecision { when_false, .. } = &mut changed[3].body.result.kind else {
        panic!("expected the width guard")
    };
    let K::PrivateBinding {
        storage_name, body, ..
    } = &mut when_false.kind
    else {
        panic!("expected the computed quotient and remainder")
    };
    assert!(storage_name.starts_with("topal.package.argument."));
    let K::PrivateBinding { storage_name, .. } = &mut body.kind else {
        panic!("expected a retained operand")
    };
    assert!(storage_name.starts_with("topal.package.operand."));
    storage_name.push('1');
    assert!(!shared_hosted_definitions(&changed).contains_key(second.symbol.as_str()));
}

#[test]
fn nested_product_bindings_preserve_which_value_is_read() {
    // Exercise the key in isolation. Use two temporaries at the same source
    // position so the reference has to distinguish their lexical scopes.
    use CompilerExpressionKind as K;
    let program = checked_calls();
    let shape = &program.functions[0].body.result;
    let expression = |kind| CompilerExpression {
        kind,
        ..shape.clone()
    };
    let name = |ordinal| format!("topal.package.argument.7.9.{ordinal}");
    let package = |ordinal, value, body| {
        expression(K::PrivateBinding {
            storage_name: name(ordinal),
            value: Box::new(value),
            body: Box::new(body),
        })
    };
    let nested = |outer, inner, read| {
        let subject = expression(K::Local(name(outer)));
        let selected = expression(K::Local(name(read)));
        package(
            outer,
            shape.clone(),
            package(inner, expression(K::Not(Box::new(subject))), selected),
        )
    };
    let mut pair = program.functions[..2].to_vec();
    pair[0].body.result = nested(0, 1, 0);
    pair[1].body.result = nested(2, 3, 2);
    assert_eq!(shared_hosted_definitions(&pair).len(), 1);
    pair[1].body.result = nested(2, 3, 3);
    assert!(shared_hosted_definitions(&pair).is_empty());

    // A reference under an opaque node cannot safely be renamed.
    for (index, function) in pair.iter_mut().enumerate() {
        let opaque = expression(K::ExitSequence {
            preceding: vec![],
            result: Box::new(expression(K::Local(name(index)))),
        });
        function.body.result = package(index, shape.clone(), opaque);
        assert!(definition_key(function, &BTreeMap::new()).is_none());
    }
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

#[test]
fn releasing_aliases_preserves_definition_order_and_foreign_declarations() {
    // Only the middle function may be released. The final declaration
    // remains live even though its checked expression is otherwise identical.
    let mut functions = checked_calls().functions;
    functions[2].foreign = Some(topal_language::compiler::CompilerCFunction {
        library_identity: "example".into(),
        external_symbol: "example_flip".into(),
        parameters: vec![CompilerCValue::SignedInt32],
        result: CompilerCValue::SignedInt32,
    });
    let before = functions.clone();
    let aliases = release_shared_bodies(&mut functions);
    assert_eq!(functions, [before[0].clone(), before[2].clone()]);
    assert_eq!(aliases.len(), 1);
    assert_eq!(aliases[&before[1].symbol], before[0].symbol);
}
