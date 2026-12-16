// The link follows the complete private value, including any tail padding.
// DWARF uses this same offset. No aggregate layout crosses a public ABI.
fn list_link_offset(element: &CompilerType) -> u64 {
    align_bits(target_value_layout(element).size, 64) / 8
}

// The checker flattens product patterns but keeps a plain binding whole.
// Either argument to fold may be a product, so arity alone is ambiguous.
fn append_collection_argument(
    value: LlValue,
    classifier: &CompilerType,
    parameters: &[CompilerParameter],
    arguments: &mut Vec<LlValue>,
) {
    if let CompilerType::Tuple(types) = classifier
        && parameters[arguments.len()].value_type != *classifier
    {
        let LlValue::Tuple(fields) = value else {
            unreachable!("checked product pattern retains its tuple value")
        };
        debug_assert_eq!(fields.len(), types.len());
        for (field, field_type) in fields.into_iter().zip(types) {
            append_collection_argument(field, field_type, parameters, arguments);
        }
    } else {
        arguments.push(value);
    }
}

impl Generator<'_> {
    fn emit_product_load(
        &mut self,
        node: &str,
        element: &CompilerType,
        body: &mut FunctionBody,
        span: Span,
    ) -> LlValue {
        let value = body.instruction(
            &format!("load {}, ptr {node}, align 8", llvm_value_type(element)),
            span,
            &mut self.debug,
        );
        self.emit_extracted_machine_value(&value, element, body, span)
    }

    fn emit_product_store(
        &mut self,
        node: &str,
        row: &LlValue,
        element: &CompilerType,
        body: &mut FunctionBody,
        span: Span,
    ) {
        let operand = self.emit_machine_operand(row, element, body, span);
        body.effect(
            &format!("store {operand}, ptr {node}, align 8"),
            span,
            &mut self.debug,
        );
    }

    fn emit_product_node(
        &mut self,
        element: &CompilerType,
        value: &LlValue,
        remaining: &str,
        body: &mut FunctionBody,
        span: Span,
    ) -> String {
        let offset = list_link_offset(element);
        let node = body.instruction(
            &format!("call ptr @topal.platform.allocate(i64 {})", offset + 8),
            span,
            &mut self.debug,
        );
        self.emit_product_store(&node, value, element, body, span);
        let link = body.instruction(
            &format!("getelementptr i8, ptr {node}, i64 {offset}"),
            span,
            &mut self.debug,
        );
        body.effect(
            &format!("store ptr {remaining}, ptr {link}, align 8"),
            span,
            &mut self.debug,
        );
        node
    }

    fn emit_product_first(
        &mut self,
        list: &str,
        element: &CompilerType,
        body: &mut FunctionBody,
        span: Span,
    ) -> LlValue {
        // The prefix of a nonempty immutable node is already a boxed product.
        let some = body.label("product.first.some");
        let none = body.label("product.first.none");
        let done = body.label("product.first.done");
        let location = self.debug.location(span, body.subprogram);
        let empty = body.instruction(&format!("icmp eq ptr {list}, null"), span, &mut self.debug);
        body.terminator(
            &format!("br i1 {empty}, label %{none}, label %{some}"),
            location,
        );
        body.start_block(&some);
        let present = body.instruction(
            &format!("call ptr @topal.runtime.optional.some(ptr {list})"),
            span,
            &mut self.debug,
        );
        body.terminator(&format!("br label %{done}"), location);
        body.start_block(&none);
        let absent = body.instruction(
            "call ptr @topal.runtime.optional.none()",
            span,
            &mut self.debug,
        );
        body.terminator(&format!("br label %{done}"), location);
        body.start_block(&done);
        LlValue::Optional {
            value: body.instruction(
                &format!("phi ptr [{present}, %{some}], [{absent}, %{none}]"),
                span,
                &mut self.debug,
            ),
            payload: element.clone(),
            function_captures: Vec::new(),
        }
    }

    // Sharing a triple's storage layout does not imply integer equality
    // for all three fields. Compare each complete typed row before moving
    // to the next pair of links.
    fn emit_product_list_equal(
        &mut self,
        left: &str,
        right: &str,
        element: &CompilerType,
        body: &mut FunctionBody,
        span: Span,
    ) -> String {
        let start = body.current_block.clone();
        let check = body.label("product.equal.check");
        let compare = body.label("product.equal.compare");
        let advance = body.label("product.equal.advance");
        let finish = body.label("product.equal.finish");
        let location = self.debug.location(span, body.subprogram);
        let next = [body.reserve_value(), body.reserve_value()];
        body.terminator(&format!("br label %{check}"), location);
        body.start_block(&check);
        let [a, b] = [(left, &next[0]), (right, &next[1])].map(|(value, link)| {
            body.instruction(
                &format!("phi ptr [{value}, %{start}], [{link}, %{advance}]"),
                span,
                &mut self.debug,
            )
        });
        let [left_empty, right_empty] = [&a, &b].map(|cursor| {
            body.instruction(&format!("icmp eq ptr {cursor}, null"), span, &mut self.debug)
        });
        let end = body.instruction(
            &format!("or i1 {left_empty}, {right_empty}"), span, &mut self.debug,
        );
        let both = body.instruction(
            &format!("and i1 {left_empty}, {right_empty}"), span, &mut self.debug,
        );
        body.terminator(&format!("br i1 {end}, label %{finish}, label %{compare}"), location);
        body.start_block(&compare);
        let lhs = self.emit_product_load(&a, element, body, span);
        let rhs = self.emit_product_load(&b, element, body, span);
        let same = self.emit_equal(&lhs, &rhs, body, span);
        let compared = body.current_block.clone();
        body.terminator(&format!("br i1 {same}, label %{advance}, label %{finish}"), location);
        body.start_block(&advance);
        for (cursor, link) in [a, b].iter().zip(&next) {
            let address = body.instruction(
                &format!("getelementptr i8, ptr {cursor}, i64 {}", list_link_offset(element)),
                span,
                &mut self.debug,
            );
            body.define_reserved(link, &format!("load ptr, ptr {address}, align 8"), span, &mut self.debug);
        }
        body.terminator(&format!("br label %{check}"), location);
        body.start_block(&finish);
        body.instruction(
            &format!("phi i1 [{both}, %{check}], [false, %{compared}]"),
            span,
            &mut self.debug,
        )
    }

    // Both an inline product and a List Int pointer precede their node's
    // link. Compare the typed values so distinct equal lists match too.
    // With a needle, stop at the first matching node. Otherwise count links.
    fn emit_inline_list_query(
        &mut self,
        list: &str,
        element: &CompilerType,
        needle: Option<&LlValue>,
        body: &mut FunctionBody,
        span: Span,
    ) -> LlValue {
        let start = body.current_block.clone();
        let check = body.label("product.query.check");
        let visit = body.label("product.query.visit");
        let advance = body.label("product.query.advance");
        let done = body.label("product.query.done");
        let location = self.debug.location(span, body.subprogram);
        let next = body.reserve_value();
        let increment = body.reserve_value();
        body.terminator(&format!("br label %{check}"), location);
        body.start_block(&check);
        let current = body.instruction(
            &format!("phi ptr [{list}, %{start}], [{next}, %{advance}]"),
            span,
            &mut self.debug,
        );
        // Each live node occupies at least a word in the target address space.
        let count = body.instruction(
            &format!("phi i64 [0, %{start}], [{increment}, %{advance}]"),
            span,
            &mut self.debug,
        );
        let present = body.instruction(
            &format!("icmp ne ptr {current}, null"),
            span,
            &mut self.debug,
        );
        body.terminator(
            &format!("br i1 {present}, label %{visit}, label %{done}"),
            location,
        );
        body.start_block(&visit);
        if let Some(needle) = needle {
            let row = self.emit_product_load(&current, element, body, span);
            let found = self.emit_equal(&row, needle, body, span);
            body.terminator(
                &format!("br i1 {found}, label %{done}, label %{advance}"),
                location,
            );
        } else {
            body.terminator(&format!("br label %{advance}"), location);
        }
        body.start_block(&advance);
        let link = body.instruction(
            &format!(
                "getelementptr i8, ptr {current}, i64 {}",
                list_link_offset(element)
            ),
            span,
            &mut self.debug,
        );
        body.define_reserved(
            &next,
            &format!("load ptr, ptr {link}, align 8"),
            span,
            &mut self.debug,
        );
        body.define_reserved(
            &increment,
            &format!("add i64 {count}, 1"),
            span,
            &mut self.debug,
        );
        body.terminator(&format!("br label %{check}"), location);
        body.start_block(&done);
        if needle.is_some() {
            LlValue::Boolean(present)
        } else {
            LlValue::Int(body.instruction(
                &format!("call ptr @topal.runtime.int.from.u64(i64 {count})"),
                span,
                &mut self.debug,
            ))
        }
    }
}
