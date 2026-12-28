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
            let Some(probe) = definition_key(function, &aliases) else {
                continue;
            };
            if let Some(first) = prior.iter().find(|candidate| {
                candidate.module_identity == probe.module_identity
                    && candidate.parameters.len() == probe.parameters.len()
                    && candidate.result_type == probe.result_type
                    && definition_key(candidate, &aliases).as_ref() == Some(&probe)
            }) {
                aliases.insert(function.symbol.as_str(), first.symbol.as_str());
                continue;
            }
        }
        prior.push(function);
    }
    aliases
}

// Keep the checked call sites and their symbols intact. Once every comparison
// has finished, only the alias names need to survive alongside the retained
// definitions during hosted emission. No alias can itself be a target.
fn release_shared_bodies(functions: &mut Vec<CompilerFunction>) -> BTreeMap<String, String> {
    let aliases: BTreeMap<_, _> = shared_hosted_definitions(functions)
        .into_iter()
        .map(|(alias, first)| (alias.to_owned(), first.to_owned()))
        .collect();
    functions.retain(|function| !aliases.contains_key(&function.symbol));
    aliases
}

// Hosted lowering uses the checked operations and types, never the frontend's
// inferred integer bounds. Keep actual range values, checks and error spans.
// Only already equivalent callees can compare equal under different symbols.
fn definition_key(
    function: &CompilerFunction,
    aliases: &BTreeMap<&str, &str>,
) -> Option<CompilerFunction> {
    let mut key = function.clone();
    key.symbol.clear();
    clear_inferred_bounds(&mut key.parameters);
    normalize_block_targets(&mut key.body, aliases, &[])?;
    Some(key)
}

fn clear_inferred_bounds(parameters: &mut [CompilerParameter]) {
    for parameter in parameters {
        parameter.int_range = None;
    }
}

fn normalize_block_targets(
    block: &mut CompilerBlock,
    aliases: &BTreeMap<&str, &str>,
    packages: &[(&str, &str)],
) -> Option<()> {
    for statement in &mut block.statements {
        let value = match statement {
            CompilerStatement::Binding(binding) => &mut binding.value,
            CompilerStatement::Discard(value) => value,
        };
        normalize_targets(value, aliases, packages)?;
    }
    normalize_targets(&mut block.result, aliases, packages)
}

fn normalize_targets(
    value: &mut CompilerExpression,
    aliases: &BTreeMap<&str, &str>,
    packages: &[(&str, &str)],
) -> Option<()> {
    use CompilerExpressionKind as K;
    let visit = |child: &mut CompilerExpression| normalize_targets(child, aliases, packages);
    value.int_range = None;
    match &mut value.kind {
        K::Local(name) => {
            if let Some(&(_, key)) = packages.iter().rev().find(|(old, _)| *old == name) {
                key.clone_into(name);
            }
        }
        K::PrivateBinding {
            storage_name,
            value,
            body,
        } if storage_name.starts_with("topal.package.argument.") => {
            // A computed product runs once outside the new scope. Preserve
            // its source position and field index, replacing only the global
            // instance number with a lexical depth in the comparison copy.
            visit(value)?;
            let (base, ordinal) = storage_name.rsplit_once('.')?;
            ordinal.parse::<usize>().ok()?;
            let key = format!("{base}.#{}", packages.len());
            let mut nested = packages.to_vec();
            nested.push((storage_name, &key));
            normalize_targets(body, aliases, &nested)?;
            *storage_name = key;
        }
        K::Call { symbol, arguments } => {
            if let Some(&target) = aliases.get(symbol.as_str()) {
                target.clone_into(symbol);
            }
            arguments.iter_mut().try_for_each(visit)?;
        }
        K::Tuple(items) => items.iter_mut().try_for_each(visit)?,
        K::Record(fields) => {
            for (_, field) in fields {
                visit(field)?;
            }
        }
        // Compound operand names encode position and field order. They
        // already have stable identities, so compare those names exactly.
        K::PrivateBinding {
            value: left,
            body: right,
            ..
        }
        | K::Binary { left, right, .. }
        | K::Fallible { left, right, .. }
        | K::ListRangeSelect {
            list: left,
            range: right,
            ..
        }
        | K::ListEntry {
            value: left,
            remaining: right,
        }
        | K::ListAppend {
            list: left,
            value: right,
        }
        | K::ListPrepend {
            list: left,
            value: right,
        }
        | K::ListConcat { left, right } => {
            visit(left)?;
            visit(right)?;
        }
        K::OptionalSome(item)
        | K::IntToNat(item)
        | K::IntToNatBoundary(item)
        | K::Validate { value: item, .. }
        | K::Negate(item)
        | K::Absolute(item)
        | K::Not(item)
        | K::ListEmptyPredicate(item)
        | K::ListFirst(item)
        | K::ListRest(item)
        | K::ListReverse(item)
        | K::ListEntryCount(item)
        | K::RecordField { record: item, .. }
        | K::TupleField { tuple: item, .. }
        | K::Sum {
            payload: Some(item),
            ..
        } => visit(item)?,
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
        }
        | K::ListDecision {
            subject,
            entry_action: when_true,
            empty_action: when_false,
            ..
        } => {
            visit(subject)?;
            visit(when_true)?;
            visit(when_false)?;
        }
        K::OrderedComparisonDecision {
            subject,
            rules,
            otherwise,
        } => {
            visit(subject)?;
            for rule in rules {
                visit(&mut rule.operand)?;
                visit(&mut rule.action)?;
            }
            visit(otherwise)?;
        }
        K::EnumDecision {
            subject,
            rules,
            otherwise,
        } => {
            visit(subject)?;
            for rule in rules {
                visit(&mut rule.action)?;
            }
            if let Some(otherwise) = otherwise {
                visit(otherwise)?;
            }
        }
        K::SumDecision {
            subject,
            rules,
            otherwise,
        } => {
            visit(subject)?;
            for rule in rules {
                visit(&mut rule.action)?;
            }
            if let Some(otherwise) = otherwise {
                visit(otherwise)?;
            }
        }
        K::ListFold {
            list,
            initial,
            body,
            parameters,
        } => {
            visit(list)?;
            visit(initial)?;
            clear_inferred_bounds(parameters);
            normalize_block_targets(body, aliases, packages)?;
        }
        K::Block(block) => normalize_block_targets(block, aliases, packages)?,
        K::Unit
        | K::Boolean(_)
        | K::Int(_)
        | K::Enum(_)
        | K::Sum { payload: None, .. }
        | K::OptionalNone
        | K::ListEmpty => {}
        // An unvisited subtree could refer to a renamed binding. In that case
        // emit separate definitions. Elsewhere it must still compare exactly.
        _ if !packages.is_empty() => return None,
        _ => {}
    }
    Some(())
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
