fn infer_unfold_yield_classifier(seed: &Value, step: &Value) -> String {
    let Value::List {
        element_classifier, ..
    } = seed
    else {
        return "Value".into();
    };
    let Value::AnonymousFunction(function) = step else {
        return "Value".into();
    };
    let [CapturedPattern::Binding(parameter)] = function.parameters.as_slice() else {
        return "Value".into();
    };
    let Expression::Application { items, .. } = function.body.as_ref() else {
        return "Value".into();
    };
    let [
        Expression::Identifier(operation),
        Expression::Identifier(argument),
    ] = items.as_slice()
    else {
        return "Value".into();
    };
    if function.source.slice(*operation) == "uncons"
        && function.source.slice(*argument) == parameter
    {
        element_classifier.clone()
    } else {
        "Value".into()
    }
}

fn bind_anonymous_pattern(
    source: &SourceText,
    invocation: &mut Session,
    matched_bindings: &mut BTreeMap<String, Value>,
    pattern: &CapturedPattern,
    argument: Value,
    span: Span,
    trace: &mut impl TraceSink,
) -> Result<(), Diagnostic> {
    match pattern {
        CapturedPattern::Binding(name) => {
            bind_anonymous_name(
                source,
                invocation,
                matched_bindings,
                name,
                argument,
                span,
                trace,
            )?;
        }
        CapturedPattern::Product(fields) => {
            let Value::Tuple(values) = argument else {
                return Err(diagnostic(
                    source,
                    "E-ANONYMOUS-PRODUCT-PATTERN",
                    span,
                    "anonymous product pattern requires a positional product",
                ));
            };
            if values.len() != fields.len() {
                return Err(diagnostic(
                    source,
                    "E-ANONYMOUS-PRODUCT-PATTERN",
                    span,
                    format!(
                        "anonymous product pattern expects {} fields, found {}",
                        fields.len(),
                        values.len()
                    ),
                ));
            }
            for (field, value) in fields.iter().zip(values) {
                bind_anonymous_pattern(
                    source,
                    invocation,
                    matched_bindings,
                    field,
                    value,
                    span,
                    trace,
                )?;
            }
        }
    }
    Ok(())
}

fn capture_anonymous_pattern(source: &SourceText, pattern: &AnonymousPattern) -> CapturedPattern {
    match pattern {
        AnonymousPattern::Binding(span) => CapturedPattern::Binding(source.slice(*span).to_owned()),
        AnonymousPattern::Product { fields, .. } => CapturedPattern::Product(
            fields
                .iter()
                .map(|field| capture_anonymous_pattern(source, field))
                .collect(),
        ),
    }
}

fn bind_anonymous_name(
    source: &SourceText,
    invocation: &mut Session,
    matched_bindings: &mut BTreeMap<String, Value>,
    name: &str,
    argument: Value,
    span: Span,
    trace: &mut impl TraceSink,
) -> Result<(), Diagnostic> {
    if name == "_" {
        return Ok(());
    }
    if let Some(first) = matched_bindings.get(name) {
        if first != &argument {
            return Err(diagnostic(
                source,
                "E-ANONYMOUS-PATTERN-IDENTITY",
                span,
                format!("repeated pattern name `{name}` requires the same exact value"),
            ));
        }
        trace.record(TraceEvent {
            event: "pattern.identity.matched",
            rule: "TOPAL-TYPE-MATCH-001",
            detail: name,
        });
        return Ok(());
    }
    matched_bindings.insert(name.to_owned(), argument.clone());
    invocation.bindings.insert(name.to_owned(), argument);
    Ok(())
}

// TOPAL-DECISION-ENUM-001. A result can cross a module boundary without
// introducing any of the declaring module's names in the caller.
fn covers_enum(subject: &Value, matchers: &BTreeSet<String>) -> bool {
    match subject {
        Value::Enum {
            declaration: Some(labels),
            ..
        } => labels.0.as_ref() == matchers,
        Value::Enum { type_name, .. } if type_name == "Comparison" => {
            matchers.len() == 3
                && ["Less", "Equal", "Greater"]
                    .iter()
                    .all(|n| matchers.contains(*n))
        }
        _ => false,
    }
}

impl Session {
    fn matches_decision_name(
        &self,
        source: &SourceText,
        subject: &Value,
        matcher: Span,
        trace: &mut impl TraceSink,
    ) -> Result<bool, Diagnostic> {
        let name = source.slice(matcher);
        let undeclared = || {
            diagnostic(
                source,
                "E-UNBOUND-NAME",
                matcher,
                format!("enum matcher `{name}` is not declared"),
            )
        };
        match subject {
            // TOPAL-DECISION-UNION-001. A bare matcher denotes a
            // payload-free alternative in the subject's own declaration.
            // Looking up a caller binding can select an unrelated sum.
            Value::Union(union) => {
                if !matches!(union.declaration.get(name), Some(None)) {
                    return Err(diagnostic(
                        source,
                        "E-UNBOUND-NAME",
                        matcher,
                        format!("`{name}` is not a payload-free alternative of `{}`", union.type_name),
                    ));
                }
                Ok(union.payload.is_none() && union.alternative == name)
            }
            Value::Enum {
                declaration: Some(labels),
                alternative,
                ..
            } => {
                if !labels.0.contains(name) {
                    return Err(undeclared());
                }
                Ok(alternative == name)
            }
            Value::Enum {
                type_name,
                alternative,
                ..
            } if type_name == "Comparison" => {
                if !matches!(name, "Less" | "Equal" | "Greater") {
                    return Err(undeclared());
                }
                Ok(alternative == name)
            }
            _ => {
                let candidate = self.bindings.get(name).ok_or_else(undeclared)?;
                Ok(values_equal(subject.clone(), candidate.clone(), trace).unwrap_or(false))
            }
        }
    }
}
