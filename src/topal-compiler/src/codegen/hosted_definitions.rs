// TOPAL-COMPILER-LIBRARY-SOURCE-001, TOPAL-COMPILER-O0-001.
// The frontend checks each application separately. Identical specializations
// of the same source declaration need just one private LLVM definition.
// Keep every call and its own arguments, order, span and checked facts.
// Only the hosted module emitter installs this table.
fn shared_hosted_definitions(functions: &[CompilerFunction]) -> BTreeMap<&str, &str> {
    let mut declarations = BTreeMap::<usize, Vec<&CompilerFunction>>::new();
    let mut aliases = BTreeMap::new();
    for function in functions {
        if function.module_identity.is_none()
            || function.foreign.is_some()
            || function.declared_effects.is_some()
            || !function.result_captures.is_empty()
            || !plain_library_value(&function.result_type)
            || !function
                .parameters
                .iter()
                .all(|p| plain_library_value(&p.value_type))
        {
            continue;
        }
        let prior = declarations.entry(function.span.start).or_default();
        if !prior.is_empty() {
            // Instances arrive in callee-before-caller order. Compare only
            // temporary copies. Avoid retaining a second program in memory.
            let probe = definition_key(function, &aliases);
            if let Some(first) = prior.iter().find(|candidate| {
                candidate.parameters == probe.parameters
                    && candidate.result_type == probe.result_type
                    && definition_key(candidate, &aliases) == probe
            }) {
                aliases.insert(function.symbol.as_str(), first.symbol.as_str());
                continue;
            }
        }
        prior.push(function);
    }
    aliases
}

// Keep all source identity, bindings, types, ranges and evidence. Only direct
// calls already proved to share an emitted definition can use the same name.
// Unvisited expression forms retain their original symbols in the comparison.
fn definition_key(function: &CompilerFunction, aliases: &BTreeMap<&str, &str>) -> CompilerFunction {
    let mut key = function.clone();
    key.symbol.clear();
    normalize_block_targets(&mut key.body, aliases);
    key
}

fn normalize_block_targets(block: &mut CompilerBlock, aliases: &BTreeMap<&str, &str>) {
    for statement in &mut block.statements {
        let value = match statement {
            CompilerStatement::Binding(binding) => &mut binding.value,
            CompilerStatement::Discard(value) => value,
        };
        normalize_targets(value, aliases);
    }
    normalize_targets(&mut block.result, aliases);
}

fn normalize_targets(value: &mut CompilerExpression, aliases: &BTreeMap<&str, &str>) {
    use CompilerExpressionKind as K;
    let visit = |child: &mut CompilerExpression| normalize_targets(child, aliases);
    match &mut value.kind {
        K::Call { symbol, arguments } => {
            if let Some(&target) = aliases.get(symbol.as_str()) {
                target.clone_into(symbol);
            }
            arguments.iter_mut().for_each(visit);
        }
        K::Tuple(items) => items.iter_mut().for_each(visit),
        K::Record(fields) => {
            for (_, field) in fields {
                visit(field);
            }
        }
        K::Binary { left, right, .. }
        | K::ListConcat { left, right }
        | K::PrivateBinding {
            value: left,
            body: right,
            ..
        } => {
            visit(left);
            visit(right);
        }
        K::OptionalSome(item)
        | K::Not(item)
        | K::ListEntryCount(item)
        | K::RecordField { record: item, .. }
        | K::TupleField { tuple: item, .. }
        | K::Sum {
            payload: Some(item),
            ..
        } => visit(item),
        K::BooleanDecision {
            subject,
            when_true,
            when_false,
        }
        | K::OptionalDecision {
            subject,
            some_action: when_true,
            none_action: when_false,
            ..
        } => {
            visit(subject);
            visit(when_true);
            visit(when_false);
        }
        K::SumDecision {
            subject,
            rules,
            otherwise,
        } => {
            visit(subject);
            for rule in rules {
                visit(&mut rule.action);
            }
            if let Some(otherwise) = otherwise {
                visit(otherwise);
            }
        }
        K::ListFold {
            list,
            initial,
            body,
            ..
        } => {
            visit(list);
            visit(initial);
            normalize_block_targets(body, aliases);
        }
        K::Block(block) => normalize_block_targets(block, aliases),
        _ => {}
    }
}

fn plain_library_value(ty: &CompilerType) -> bool {
    use CompilerType as T;
    match ty {
        T::Boolean | T::Int | T::Nat | T::Enum(_) => true,
        T::List(item) | T::Optional(item) => plain_library_value(item),
        T::Tuple(fields) => fields.iter().all(plain_library_value),
        T::Record(fields) => fields.iter().all(|(_, field)| plain_library_value(field)),
        T::Sum(sum) => sum
            .alternatives
            .iter()
            .all(|alternative| alternative.payload.as_ref().is_none_or(plain_library_value)),
        _ => false,
    }
}

#[cfg(test)]
#[path = "hosted_definitions_tests.rs"]
mod hosted_definitions_tests;
