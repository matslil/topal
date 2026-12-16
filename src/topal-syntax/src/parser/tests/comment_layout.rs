// TOPAL-SYN-LEX-001 and TOPAL-SYN-INDENT-001
#[test]
fn comment_layout_keeps_alternatives_and_body_in_their_scopes() {
    let source = SourceText::new(include_str!(
        "../../../../../examples/language/comment-layout.t"
    ))
    .unwrap();
    let lexed = lex(&source);
    let parsed = parse(&source, &lexed);
    assert!(parsed.diagnostics.is_empty(), "{:?}", parsed.diagnostics);
    assert_eq!(parsed.statements.len(), 4);
    let Statement::Union { alternatives, .. } = &parsed.statements[1] else {
        panic!("expected Amount")
    };
    assert_eq!(alternatives.len(), 2);
    assert_eq!(source.slice(alternatives[1].name), "Measured");
    let Statement::Function { body, .. } = &parsed.statements[2] else {
        panic!("expected total")
    };
    let [
        Statement::Binding { .. },
        Statement::Expression(Expression::DecisionTable { rules, .. }),
    ] = body.as_slice()
    else {
        panic!("expected a local binding and a decision")
    };
    assert_eq!(rules.len(), 2);
    assert_eq!(
        lexed
            .tokens
            .iter()
            .filter(|t| t.kind == TokenKind::Comment)
            .count(),
        4
    );
}

#[test]
fn comment_layout_keeps_the_next_declaration_separate() {
    for gap in ["", "\n", "# note\n", "   \n", "        # note\n\n"] {
        let text = format!("Value is Union\n  Left\n{gap}  Right\n{gap}answer is 42");
        let source = SourceText::new(&text).unwrap();
        let parsed = parse(&source, &lex(&source));
        assert!(
            parsed.diagnostics.is_empty(),
            "{gap:?} {:?}",
            parsed.diagnostics
        );
        assert!(matches!(
            parsed.statements.as_slice(),
            [Statement::Union { alternatives, .. }, Statement::Binding { .. }]
                if alternatives.len() == 2
        ));
    }
}

#[test]
fn comment_layout_keeps_a_local_union_inside_its_body() {
    let text =
        "get is fn (n : Int) -> Int\n  Value is Union\n    Left\n    # note\n    Right\n  n\nget 3";
    let source = SourceText::new(text).unwrap();
    let parsed = parse(&source, &lex(&source));
    assert!(parsed.diagnostics.is_empty(), "{:?}", parsed.diagnostics);
    let [Statement::Function { body, .. }, Statement::Expression(_)] = parsed.statements.as_slice()
    else {
        panic!("expected a function followed by a call")
    };
    assert!(matches!(
        body.as_slice(),
        [Statement::Union { alternatives, .. }, Statement::Expression(_)]
            if alternatives.len() == 2
    ));
}

#[test]
fn comment_layout_preserves_diagnostics_and_real_dedents() {
    let source = SourceText::new(
        "get is fn (n : Int) -> Int # header\n# note\n  n # result\n\n    # note\nget 3",
    )
    .unwrap();
    let parsed = parse(&source, &lex(&source));
    assert!(parsed.diagnostics.is_empty(), "{:?}", parsed.diagnostics);
    assert!(matches!(
        parsed.statements.as_slice(),
        [Statement::Function { body, .. }, Statement::Expression(_)] if body.len() == 1
    ));
    let bad = SourceText::new("get is fn (n : Int) -> Int\n  # note\nget 3").unwrap();
    let parsed = parse(&bad, &lex(&bad));
    assert!(
        parsed
            .diagnostics
            .iter()
            .any(|d| { d.code == "E-EXPECTED-INDENTED-BODY" && bad.slice(d.span) == "get" })
    );
    let malformed = SourceText::new("a is 1\n#bad\n").unwrap();
    assert!(
        parse(&malformed, &lex(&malformed))
            .diagnostics
            .iter()
            .any(|d| d.code == "E-UNKNOWN-TOKEN" && malformed.slice(d.span) == "#")
    );
}
