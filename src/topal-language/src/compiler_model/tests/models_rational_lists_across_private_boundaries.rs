#[test]
fn models_rational_lists_across_private_boundaries() {
    // TOPAL-COMPILER-LIST-RATIONAL-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-rational-values.t"
    ))
    .unwrap();
    let list = CompilerType::List(Box::new(CompilerType::Rational));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, CompilerType::Rational);
    assert!(matches!(
        head.body.result.kind,
        CompilerExpressionKind::ListDecision { .. }
    ));
    let return_pair = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-pair")
        .unwrap();
    assert_eq!(
        return_pair.result_type,
        CompilerType::Tuple(vec![list.clone(), CompilerType::Rational])
    );
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared Rational List regression returns a Tuple")
    };
    assert_eq!(results.len(), 10);
    assert!(matches!(
        results[2].kind,
        CompilerExpressionKind::Binary {
            operation: CompilerBinary::Equal,
            ..
        }
    ));
    assert!(matches!(
        results[4].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[5].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[9].value_type, list);
    let unsupported = "use language (version is v0.1)\nhalf : Rational is Rational (1, 2)\nvalues : List Rational is Entry (half, Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_effect_lists_across_private_boundaries() {
    // TOPAL-EFFECT-EMPTY-001, TOPAL-EFFECT-IDENTITY-001,
    // TOPAL-TYPE-LIST-CONSTRUCT-001, TOPAL-DECISION-LIST-001,
    // TOPAL-TYPE-LIST-EQUALITY-001, TOPAL-LIST-ENTRY-COUNT-001,
    // TOPAL-LIST-EMPTY-PREDICATE-001, TOPAL-COMPILER-LIST-EFFECT-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-effect-values.t"
    ))
    .unwrap();
    let list_effect = CompilerType::List(Box::new(CompilerType::Effect));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list_effect);
    assert_eq!(head.result_type, CompilerType::Effect);
    assert!(matches!(
        head.body.result.kind,
        CompilerExpressionKind::ListDecision { .. }
    ));
    let return_pair = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-pair")
        .unwrap();
    assert_eq!(
        return_pair.result_type,
        CompilerType::Tuple(vec![list_effect.clone(), CompilerType::Effect])
    );
    let return_record = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-record")
        .unwrap();
    assert_eq!(
        return_record.result_type,
        CompilerType::Record(vec![
            ("candidate".into(), list_effect.clone()),
            ("fallback".into(), CompilerType::Effect),
        ])
    );
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared Effect List regression returns a Tuple")
    };
    assert_eq!(results.len(), 10);
    assert!(matches!(
        results[2].kind,
        CompilerExpressionKind::Binary {
            operation: CompilerBinary::Equal,
            ..
        }
    ));
    assert!(matches!(
        results[4].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[5].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[9].value_type, list_effect);

    let unsupported = "use language (version is v0.1)\nvalues : List Effect is Entry (Effects (), Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_comparison_lists_across_private_boundaries() {
    // TOPAL-TYPE-LIST-CONSTRUCT-001, TOPAL-DECISION-LIST-001,
    // TOPAL-TYPE-LIST-EQUALITY-001, TOPAL-LIST-ENTRY-COUNT-001,
    // TOPAL-LIST-EMPTY-PREDICATE-001, TOPAL-COMPILER-LIST-COMPARISON-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-comparison-values.t"
    ))
    .unwrap();
    let list = CompilerType::List(Box::new(CompilerType::Comparison));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, CompilerType::Comparison);
    assert!(matches!(
        head.body.result.kind,
        CompilerExpressionKind::ListDecision { .. }
    ));
    let return_pair = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-pair")
        .unwrap();
    assert_eq!(
        return_pair.result_type,
        CompilerType::Tuple(vec![list.clone(), CompilerType::Comparison])
    );
    let return_record = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-record")
        .unwrap();
    assert_eq!(
        return_record.result_type,
        CompilerType::Record(vec![
            ("candidate".into(), list.clone()),
            ("fallback".into(), CompilerType::Comparison),
        ])
    );
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared Comparison List regression returns a Tuple")
    };
    assert_eq!(results.len(), 10);
    assert!(matches!(
        results[2].kind,
        CompilerExpressionKind::Binary {
            operation: CompilerBinary::Equal,
            ..
        }
    ));
    assert!(matches!(
        results[4].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[5].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[9].value_type, list);

    let unsupported = "use language (version is v0.1)\nvalues : List Comparison is Entry (1 <=> 2, Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_error_code_lists_across_private_boundaries() {
    // TOPAL-NUM-ARITHMETIC-ERROR-001, TOPAL-TYPE-LIST-CONSTRUCT-001,
    // TOPAL-DECISION-LIST-001, TOPAL-TYPE-LIST-EQUALITY-001,
    // TOPAL-LIST-ENTRY-COUNT-001, TOPAL-LIST-EMPTY-PREDICATE-001,
    // TOPAL-COMPILER-LIST-ERROR-CODE-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-error-code-values.t"
    ))
    .unwrap();
    let list = CompilerType::List(Box::new(CompilerType::ErrorCode));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, CompilerType::ErrorCode);
    assert!(matches!(
        head.body.result.kind,
        CompilerExpressionKind::ListDecision { .. }
    ));
    let return_pair = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-pair")
        .unwrap();
    assert_eq!(
        return_pair.result_type,
        CompilerType::Tuple(vec![list.clone(), CompilerType::ErrorCode])
    );
    let return_record = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-record")
        .unwrap();
    assert_eq!(
        return_record.result_type,
        CompilerType::Record(vec![
            ("candidate".into(), list.clone()),
            ("fallback".into(), CompilerType::ErrorCode),
        ])
    );
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared ErrorCode List regression returns a Tuple")
    };
    assert_eq!(results.len(), 10);
    assert!(matches!(
        results[2].kind,
        CompilerExpressionKind::Binary {
            operation: CompilerBinary::Equal,
            ..
        }
    ));
    assert!(matches!(
        results[4].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[5].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[9].value_type, list);

    let unsupported = "use language (version is v0.1)\nvalues : List ErrorCode is Entry (lang arithmetic out-of-range, Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_unit_lists_across_private_boundaries() {
    // TOPAL-TYPE-PRODUCT-001, TOPAL-TYPE-LIST-CONSTRUCT-001,
    // TOPAL-DECISION-LIST-001, TOPAL-TYPE-LIST-EQUALITY-001,
    // TOPAL-LIST-ENTRY-COUNT-001, TOPAL-LIST-EMPTY-PREDICATE-001,
    // TOPAL-COMPILER-LIST-UNIT-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-unit-values.t"
    ))
    .unwrap();
    let list = CompilerType::List(Box::new(CompilerType::Unit));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, CompilerType::Unit);
    assert!(matches!(
        head.body.result.kind,
        CompilerExpressionKind::ListDecision { .. }
    ));
    let return_pair = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-pair")
        .unwrap();
    assert_eq!(
        return_pair.result_type,
        CompilerType::Tuple(vec![list.clone(), CompilerType::Unit])
    );
    let return_record = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-record")
        .unwrap();
    assert_eq!(
        return_record.result_type,
        CompilerType::Record(vec![
            ("candidate".into(), list.clone()),
            ("fallback".into(), CompilerType::Unit),
        ])
    );
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared Unit List regression returns a Tuple")
    };
    assert_eq!(results.len(), 10);
    assert!(matches!(
        results[2].kind,
        CompilerExpressionKind::Binary {
            operation: CompilerBinary::Equal,
            ..
        }
    ));
    assert!(matches!(
        results[4].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[5].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[9].value_type, list);

    let unsupported =
        "use language (version is v0.1)\nvalues : List Unit is Entry ((), Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_completed_lists_across_private_boundaries() {
    // TOPAL-FUNCTION-COMPLETED-001, TOPAL-TYPE-LIST-CONSTRUCT-001,
    // TOPAL-DECISION-LIST-001, TOPAL-TYPE-LIST-EQUALITY-001,
    // TOPAL-LIST-ENTRY-COUNT-001, TOPAL-LIST-EMPTY-PREDICATE-001,
    // TOPAL-COMPILER-LIST-COMPLETED-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-completed-values.t"
    ))
    .unwrap();
    let list = CompilerType::List(Box::new(CompilerType::Completed));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, CompilerType::Completed);
    assert!(matches!(
        head.body.result.kind,
        CompilerExpressionKind::ListDecision { .. }
    ));
    let return_pair = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-pair")
        .unwrap();
    assert_eq!(
        return_pair.result_type,
        CompilerType::Tuple(vec![list.clone(), CompilerType::Completed])
    );
    let return_record = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-record")
        .unwrap();
    assert_eq!(
        return_record.result_type,
        CompilerType::Record(vec![
            ("candidate".into(), list.clone()),
            ("fallback".into(), CompilerType::Completed),
        ])
    );
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared Completed List regression returns a Tuple")
    };
    assert_eq!(results.len(), 10);
    assert!(matches!(
        results[2].kind,
        CompilerExpressionKind::Binary {
            operation: CompilerBinary::Equal,
            ..
        }
    ));
    assert!(matches!(
        results[4].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[5].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[9].value_type, list);

    let unsupported = "use language (version is v0.1)\nvalues : List Completed is Entry (Completed, Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_type_lists_across_private_boundaries() {
    // TOPAL-ABSTRACTION-TYPE-VALUE-001, TOPAL-ABSTRACTION-TYPE-IDENTITY-001,
    // TOPAL-ABSTRACTION-TYPE-BOUNDARY-001, TOPAL-TYPE-LIST-CONSTRUCT-001,
    // TOPAL-DECISION-LIST-001, TOPAL-TYPE-LIST-EQUALITY-001,
    // TOPAL-LIST-ENTRY-COUNT-001, TOPAL-LIST-EMPTY-PREDICATE-001,
    // TOPAL-COMPILER-LIST-TYPE-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-type-values.t"
    ))
    .unwrap();
    let list = CompilerType::List(Box::new(CompilerType::Type));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, CompilerType::Type);
    assert!(matches!(
        head.body.result.kind,
        CompilerExpressionKind::ListDecision { .. }
    ));
    let return_pair = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-pair")
        .unwrap();
    assert_eq!(
        return_pair.result_type,
        CompilerType::Tuple(vec![list.clone(), CompilerType::Type])
    );
    let return_record = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-record")
        .unwrap();
    assert_eq!(
        return_record.result_type,
        CompilerType::Record(vec![
            ("candidate".into(), list.clone()),
            ("fallback".into(), CompilerType::Type),
        ])
    );
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared Type List regression returns a Tuple")
    };
    assert_eq!(results.len(), 11);
    assert!(matches!(
        results[2].kind,
        CompilerExpressionKind::Binary {
            operation: CompilerBinary::Equal,
            ..
        }
    ));
    assert!(matches!(
        results[5].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[6].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[10].value_type, list);

    let unsupported = "use language (version is v0.1)\nvalues : List Type is Entry (Int, Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_nominal_enum_lists_across_private_boundaries() {
    // TOPAL-TYPE-ENUM-001, TOPAL-TYPE-LIST-CONSTRUCT-001,
    // TOPAL-DECISION-LIST-001, TOPAL-TYPE-LIST-EQUALITY-001,
    // TOPAL-LIST-ENTRY-COUNT-001, TOPAL-LIST-EMPTY-PREDICATE-001,
    // TOPAL-COMPILER-ENUM-001, TOPAL-COMPILER-LIST-ENUM-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-enum-values.t"
    ))
    .unwrap();
    let color = CompilerType::Enum(CompilerEnumType {
        name: "Color".into(),
        alternatives: vec!["Red".into(), "Green".into(), "Blue".into()],
    });
    let list = CompilerType::List(Box::new(color.clone()));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, color);
    assert!(matches!(
        head.body.result.kind,
        CompilerExpressionKind::ListDecision { .. }
    ));
    let return_pair = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-pair")
        .unwrap();
    assert_eq!(
        return_pair.result_type,
        CompilerType::Tuple(vec![list.clone(), color.clone()])
    );
    let return_record = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-record")
        .unwrap();
    assert_eq!(
        return_record.result_type,
        CompilerType::Record(vec![
            ("candidate".into(), list.clone()),
            ("fallback".into(), color),
        ])
    );
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared nominal Enum List regression returns a Tuple")
    };
    assert_eq!(results.len(), 11);
    assert!(matches!(
        results[2].kind,
        CompilerExpressionKind::Binary {
            operation: CompilerBinary::Equal,
            ..
        }
    ));
    assert!(matches!(
        results[5].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[6].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[10].value_type, list);

    let unsupported = "use language (version is v0.1)\nColor is Enum (Red, Green)\nvalues : List Color is Entry (Red, Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
    let wrong_nominal = "use language (version is v0.1)\nColor is Enum (Red, Green)\nMode is Enum (On, Off)\nvalues : List Color is Entry (On, Empty)\nvalues\n";
    assert_eq!(
        analyze_for_compiler(wrong_nominal).unwrap_err().code,
        "E-TYPE-MISMATCH"
    );
    let unsupported_container = "use language (version is v0.1)\nColor is Enum (Red, Green)\nvalue : Optional Color is Some Red\nvalue\n";
    assert_eq!(
        analyze_for_compiler(unsupported_container)
            .unwrap_err()
            .code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_nominal_modular_lists_across_private_boundaries() {
    // TOPAL-NUM-MODULAR-TYPE-001, TOPAL-NUM-MODULAR-CONSTRUCT-001,
    // TOPAL-COMPILER-MODULAR-001, TOPAL-TYPE-LIST-CONSTRUCT-001,
    // TOPAL-DECISION-LIST-001, TOPAL-TYPE-LIST-EQUALITY-001,
    // TOPAL-LIST-ENTRY-COUNT-001, TOPAL-LIST-EMPTY-PREDICATE-001,
    // TOPAL-COMPILER-LIST-MODULAR-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-modular-values.t"
    ))
    .unwrap();
    let byte_counter = CompilerType::Modular(std::sync::Arc::new(CompilerModularType {
        name: "ByteCounter".into(),
        signed: false,
        lower: BigInt::from(0),
        upper: BigInt::from(255),
    }));
    let list = CompilerType::List(Box::new(byte_counter.clone()));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, byte_counter);
    assert!(matches!(
        head.body.result.kind,
        CompilerExpressionKind::ListDecision { .. }
    ));
    let return_pair = program
        .functions
        .iter()
        .find(|function| function.source_name == "return-pair")
        .unwrap();
    assert_eq!(
        return_pair.result_type,
        CompilerType::Tuple(vec![list.clone(), byte_counter.clone()])
    );
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared nominal modular List regression returns a Tuple")
    };
    assert_eq!(results.len(), 11);
    assert!(matches!(
        results[2].kind,
        CompilerExpressionKind::Binary {
            operation: CompilerBinary::Equal,
            ..
        }
    ));
    assert!(matches!(
        results[5].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[6].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[10].value_type, list);

    let records = analyze_for_compiler(
            "use language (version is v0.1)\nByteCounter is ModNat (0 ..= 255)\nretain-record is fn (package : Record (values : List ByteCounter, fallback : ByteCounter)) -> Record (values : List ByteCounter, fallback : ByteCounter)\n  package\nvalues : List ByteCounter is Entry (ByteCounter 1, Empty)\nretained is retain-record (values is values, fallback is ByteCounter 7)\nretained values\n",
        )
        .unwrap();
    let retain_record = records
        .functions
        .iter()
        .find(|function| function.source_name == "retain-record")
        .unwrap();
    assert!(matches!(
        &retain_record.result_type,
        CompilerType::Record(fields)
            if fields.as_slice()
                == [
                    ("fallback".into(), byte_counter.clone()),
                    ("values".into(), list.clone()),
                ]
    ));

    let unsupported = "use language (version is v0.1)\nByteCounter is ModNat (0 ..= 255)\nvalues : List ByteCounter is Entry (ByteCounter 1, Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
    let wrong_nominal = "use language (version is v0.1)\nByteCounter is ModNat (0 ..= 255)\nSignedByte is ModInt ((-128) ..= 127)\nvalues : List ByteCounter is Entry (SignedByte 1, Empty)\nvalues\n";
    assert_eq!(
        analyze_for_compiler(wrong_nominal).unwrap_err().code,
        "E-TYPE-MISMATCH"
    );
    let unsupported_container = "use language (version is v0.1)\nByteCounter is ModNat (0 ..= 255)\nvalue : Optional ByteCounter is Some (ByteCounter 1)\nvalue\n";
    assert_eq!(
        analyze_for_compiler(unsupported_container)
            .unwrap_err()
            .code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_optional_int_lists_across_private_boundaries() {
    // TOPAL-TYPE-OPTIONAL-EQUALITY-001, TOPAL-COMPILER-LIST-OPTIONAL-INT-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-optional-int-values.t"
    ))
    .unwrap();
    let optional = CompilerType::Optional(Box::new(CompilerType::Int));
    let list = CompilerType::List(Box::new(optional.clone()));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, optional);
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared Optional Int List regression returns a Tuple")
    };
    assert_eq!(results.len(), 11);
    assert!(matches!(
        results[5].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[6].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[10].value_type, list);
    let unsupported = "use language (version is v0.1)\nvalues : List Optional Int is Entry (Some 1, Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_optional_rational_lists_across_private_boundaries() {
    // TOPAL-TYPE-OPTIONAL-EQUALITY-001,
    // TOPAL-COMPILER-LIST-OPTIONAL-RATIONAL-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-optional-rational-values.t"
    ))
    .unwrap();
    let optional = CompilerType::Optional(Box::new(CompilerType::Rational));
    let list = CompilerType::List(Box::new(optional.clone()));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, optional);
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared Optional Rational List regression returns a Tuple")
    };
    assert_eq!(results.len(), 11);
    assert!(matches!(
        results[5].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[6].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[10].value_type, list);
    let unsupported = "use language (version is v0.1)\nvalues : List Optional Rational is Entry (Some 1.5, Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_optional_string_lists_across_private_boundaries() {
    // TOPAL-TYPE-OPTIONAL-EQUALITY-001,
    // TOPAL-COMPILER-LIST-OPTIONAL-STRING-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-optional-string-values.t"
    ))
    .unwrap();
    let optional = CompilerType::Optional(Box::new(CompilerType::String));
    let list = CompilerType::List(Box::new(optional.clone()));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, optional);
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared Optional String List regression returns a Tuple")
    };
    assert_eq!(results.len(), 11);
    assert!(matches!(
        results[5].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[6].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[10].value_type, list);
    let unsupported = "use language (version is v0.1)\nvalues : List Optional String is Entry (Some \"value\", Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_int_pair_lists_across_private_boundaries() {
    // TOPAL-COMPILER-TUPLE-EQUALITY-001, TOPAL-COMPILER-LIST-INT-PAIR-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-int-pair-values.t"
    ))
    .unwrap();
    let pair = CompilerType::Tuple(vec![CompilerType::Int, CompilerType::Int]);
    let list = CompilerType::List(Box::new(pair.clone()));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, pair);
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared Int-pair List regression returns a Tuple")
    };
    assert_eq!(results.len(), 11);
    assert!(matches!(
        results[5].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[6].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[10].value_type, list);
    let unsupported = "use language (version is v0.1)\nvalues : List (Int, Int) is Entry ((1, 2), Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_int_string_pair_lists_across_private_boundaries() {
    // TOPAL-COMPILER-TUPLE-EQUALITY-001,
    // TOPAL-COMPILER-LIST-INT-STRING-PAIR-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-int-string-pair-values.t"
    ))
    .unwrap();
    let pair = CompilerType::Tuple(vec![CompilerType::Int, CompilerType::String]);
    let list = CompilerType::List(Box::new(pair.clone()));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, pair);
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared Int/String-pair List regression returns a Tuple")
    };
    assert_eq!(results.len(), 12);
    assert!(matches!(
        results[6].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[7].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[11].value_type, list);
    let reversed = analyze_for_compiler(
            "use language (version is v0.1)\nvalues : List (Int, String) is Entry ((1, \"one\"), Empty)\nvalues reverse\n",
        )
        .unwrap();
    assert!(matches!(
        reversed.main.result.kind,
        CompilerExpressionKind::ListReverse(_)
    ));
}

#[test]
fn models_string_int_pair_lists_across_private_boundaries() {
    // TOPAL-COMPILER-TUPLE-EQUALITY-001,
    // TOPAL-COMPILER-LIST-STRING-INT-PAIR-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-string-int-pair-values.t"
    ))
    .unwrap();
    let pair = CompilerType::Tuple(vec![CompilerType::String, CompilerType::Int]);
    let list = CompilerType::List(Box::new(pair.clone()));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, pair);
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared String/Int-pair List regression returns a Tuple")
    };
    assert_eq!(results.len(), 12);
    assert!(matches!(
        results[6].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[7].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[11].value_type, list);
    let unsupported = "use language (version is v0.1)\nvalues : List (String, Int) is Entry ((\"one\", 1), Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_string_pair_lists_across_private_boundaries() {
    // TOPAL-COMPILER-TUPLE-EQUALITY-001,
    // TOPAL-COMPILER-LIST-STRING-PAIR-CORE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/list-string-pair-values.t"
    ))
    .unwrap();
    let pair = CompilerType::Tuple(vec![CompilerType::String, CompilerType::String]);
    let list = CompilerType::List(Box::new(pair.clone()));
    let head = program
        .functions
        .iter()
        .find(|function| function.source_name == "head-or")
        .unwrap();
    assert_eq!(head.parameters[0].value_type, list);
    assert_eq!(head.result_type, pair);
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared String-pair List regression returns a Tuple")
    };
    assert_eq!(results.len(), 12);
    assert!(matches!(
        results[6].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[7].kind,
        CompilerExpressionKind::ListEmptyPredicate(_)
    ));
    assert_eq!(results[11].value_type, list);
    let unsupported = "use language (version is v0.1)\nvalues : List (String, String) is Entry ((\"one\", \"first\"), Empty)\nvalues reverse\n";
    assert_eq!(
        analyze_for_compiler(unsupported).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_contextual_int_list_map_select_and_fold() {
    // TOPAL-COLLECTION-MAP-001, TOPAL-COLLECTION-SELECT-001,
    // TOPAL-COLLECTION-FOLD-001, TOPAL-FUNCTION-ANONYMOUS-001,
    // TOPAL-COMPILER-LIST-INT-FUNCTIONS-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/anonymous-list-functions.t"
    ))
    .unwrap();
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared anonymous List regression returns a Tuple")
    };
    assert_eq!(results.len(), 3);
    assert!(matches!(
        results[0].kind,
        CompilerExpressionKind::ListMap { .. }
    ));
    assert!(matches!(
        results[1].kind,
        CompilerExpressionKind::ListSelect { .. }
    ));
    assert!(matches!(
        results[2].kind,
        CompilerExpressionKind::ListFold { .. }
    ));
    assert_eq!(
        results[0].value_type,
        CompilerType::List(Box::new(CompilerType::Int))
    );
    assert_eq!(results[2].value_type, CompilerType::Int);

    let wrong_map = "use language (version is v0.1)\nvalues : List Int is one 1\nvalues map { value } value > 0\n";
    assert_eq!(
        analyze_for_compiler(wrong_map).unwrap_err().code,
        "E-TYPE-MISMATCH"
    );
    let wrong_select = "use language (version is v0.1)\nvalues : List Int is one 1\nvalues select { value } value + 1\n";
    assert_eq!(
        analyze_for_compiler(wrong_select).unwrap_err().code,
        "E-TYPE-MISMATCH"
    );
    let wrong_fold = "use language (version is v0.1)\nvalues : List Int is one 1\nvalues fold 0 { value } value\n";
    assert_eq!(
        analyze_for_compiler(wrong_fold).unwrap_err().code,
        "E-ANONYMOUS-FUNCTION-ARITY"
    );
}

#[test]
fn boolean_folds_keep_the_list_entry_classifier() {
    // TOPAL-COLLECTION-FOLD-001, TOPAL-COMPILER-STANDARD-LIBRARY-PARITY-001,
    // TOPAL-COMPILER-LIST-INT-CONTAINMENT-001
    for (name, literal, expected) in [
        ("Int", "-1", CompilerType::Int),
        ("Nat", "1", CompilerType::Nat),
    ] {
        let source = format!(
            "use language (version is v0.1)\n\
             values : List {name} is Entry ({literal}, Empty)\n\
             values fold false {{ found, item }} found or (values contains-entry item)\n"
        );
        let program = analyze_for_compiler(&source).unwrap();
        let CompilerExpressionKind::ListFold { parameters, .. } = &program.main.result.kind else {
            panic!("expected Boolean fold")
        };
        assert_eq!(parameters[0].value_type, CompilerType::Boolean);
        assert_eq!(parameters[1].value_type, expected);
        assert_eq!(program.main.result.value_type, CompilerType::Boolean);
    }
}

#[test]
fn inline_list_products_preserve_fields_and_filter_types() {
    // TOPAL-COLLECTION-SELECT-001, TOPAL-LIST-FIRST-001, TOPAL-LIST-APPEND-001
    let source = r#"use language (version is v0.1)
pick is fn (rows : List (Int, Int, Int, Int, Optional Int, Boolean)) -> Optional (Int, Int, Int, Int, Optional Int, Boolean)
  matches is rows select { (a, b, c, d, e, f) } f
  first matches

none : Optional Int is None
empty : List (Int, Int, Int, Int, Optional Int, Boolean) is Empty
one-row is empty append (0, 1, 2, 3, none, false)
rows is one-row append (4, 5, 6, 7, Some 0, true)
(pick empty, pick rows, entry-count rows, rows)
"#;
    let program = analyze_for_compiler(source).unwrap();
    let CompilerType::Tuple(fields) = &program.main.result.value_type else {
        panic!("expected a product of observations")
    };
    let CompilerType::List(row) = &fields[3] else {
        panic!("expected a list of products")
    };
    assert!(row.is_inline_list_product());
    assert_eq!(fields[0], CompilerType::Optional(row.clone()));
    assert_eq!(fields[1], fields[0]);
    assert_eq!(fields[2], CompilerType::Nat);
    for wrong in [source.replace("} f", "} e"), source.replace("Some 0, true", "Some 0, 1")] {
        assert_eq!(analyze_for_compiler(&wrong).unwrap_err().code, "E-TYPE-MISMATCH");
    }
}

#[test]
fn inline_list_products_check_whole_entries() {
    // TOPAL-LIST-CONTAINS-ENTRY-001, TOPAL-LIST-PREPEND-001, TOPAL-COLLECTION-FOLD-001
    let source = r#"use language (version is v0.1)
held : List (Int, Int, Int, Int) is Entry ((4, 5, 6, 7), Empty)
both is held prepend (1, 2, 3, 4)
kept is both select { row } not (row = (1, 2, 3, 4))
found is kept fold false { used, (s, g, t, c) } used or (c = 7)
(both contains-entry (4, 5, 6, 7), kept, found, both)
"#;
    let program = analyze_for_compiler(source).unwrap();
    let CompilerType::Tuple(fields) = &program.main.result.value_type else {
        panic!("expected a product of observations")
    };
    assert_eq!(fields[0], CompilerType::Boolean);
    assert_eq!(fields[2], CompilerType::Boolean);
    assert_eq!(fields[1], fields[3]);
    let wrong = source.replace("contains-entry (4, 5, 6, 7)", "contains-entry (4, 5, 6, false)");
    assert_eq!(analyze_for_compiler(&wrong).unwrap_err().code, "E-TYPE-MISMATCH");
    let unsupported = source.replace("contains-entry", "contains-sequence");
    assert_eq!(analyze_for_compiler(&unsupported).unwrap_err().code, "E-COMPILER-UNSUPPORTED");
}

#[test]
fn inline_product_folds_keep_an_independent_optional_list_state() {
    // TOPAL-COLLECTION-FOLD-001, TOPAL-COMPILER-SUBSET-001
    let source = r#"use language (version is v0.1)
last is fn (rows : List (Int, List Int, List Int)) -> Optional List Int
  absent : Optional List Int is None
  rows fold absent { previous, (id, name, data) } Some data

empty : List (Int, List Int, List Int) is Empty
last empty
"#;
    let program = analyze_for_compiler(source).unwrap();
    assert_eq!(
        program.main.result.value_type,
        CompilerType::Optional(Box::new(CompilerType::List(Box::new(CompilerType::Int))))
    );
    for wrong in ["Some id", "data"] {
        let invalid = source.replace("Some data", wrong);
        assert_eq!(analyze_for_compiler(&invalid).unwrap_err().code, "E-TYPE-MISMATCH");
    }
}

#[test]
fn list_valued_triples_fold_into_an_optional_integer_list() {
    // TOPAL-COLLECTION-FOLD-001, TOPAL-TYPE-OPTIONAL-BOUNDARY-001
    let source = include_str!("../../../../../examples/language/optional-list-row-fold.t");
    let program = analyze_for_compiler(source).unwrap();
    let output = CompilerType::Optional(Box::new(CompilerType::List(Box::new(CompilerType::Int))));
    let result = CompilerType::Tuple(vec![output; 3]);
    assert_eq!(program.main.result.value_type, result);
    let naturals = source
        .replace("Int, Int, List Int", "Int, Int, List Nat")
        .replace("data : List Int", "data : List Nat")
        .replace("none : List Int", "none : List Nat")
        .replace("one : List Int", "one : List Nat");
    assert_eq!(analyze_for_compiler(&naturals).unwrap().main.result.value_type, result);
    for wrong in ["Some target", "data"] {
        let invalid = source.replace("step (previous, target, data)", wrong);
        assert_eq!(analyze_for_compiler(&invalid).unwrap_err().code, "E-TYPE-MISMATCH");
    }
}

#[test]
fn nested_int_entry_containment_checks_the_inner_list_classifier() {
    // TOPAL-LIST-CONTAINS-ENTRY-001, TOPAL-COMPILER-SUBSET-001
    let source = r#"use language (version is v0.1)
blank : List Int is Empty
rows : List List Int is Entry (blank, Empty)
rows contains-entry blank
"#;
    let program = analyze_for_compiler(source).unwrap();
    assert_eq!(program.main.result.value_type, CompilerType::Boolean);
    let wrong = source.replace("contains-entry blank", "contains-entry 1");
    assert_eq!(analyze_for_compiler(&wrong).unwrap_err().code, "E-TYPE-MISMATCH");
    let sequence = source.replace("contains-entry blank", "contains-sequence rows");
    assert_eq!(analyze_for_compiler(&sequence).unwrap_err().code, "E-COMPILER-UNSUPPORTED");
}

#[test]
fn nested_report_rows_retain_their_optional_integer_pair_index() {
    // TOPAL-TYPE-PRODUCT-001, TOPAL-TYPE-OPTIONAL-BOUNDARY-001,
    // TOPAL-COLLECTION-FOLD-001, TOPAL-COMPILER-SUBSET-001
    let source = include_str!("../../../../../examples/language/nested-row-reports.t");
    let program = analyze_for_compiler(source).unwrap();
    let CompilerType::Tuple(fields) = &program.main.result.value_type else {
        panic!("expected reports and a first entry")
    };
    assert_eq!(fields[0], fields[1]);
    let CompilerType::Optional(report) = &fields[0] else {
        panic!("expected a boxed report")
    };
    assert!(report.is_boxed_optional_product());
    let CompilerType::Tuple(parts) = report.as_ref() else { unreachable!() };
    let CompilerType::List(row) = &parts[1] else { unreachable!() };
    assert!(row.is_inline_list_product());
    assert_eq!(fields[2], CompilerType::Optional(row.clone()));
    assert!(compiler_equality_supported(row));
    assert_eq!(fields[3], CompilerType::Tuple(vec![CompilerType::Boolean; 5]));
    let bad = source.replace("index-row (previous, id, entry-count rows)", "Some rows");
    assert_eq!(analyze_for_compiler(&bad).unwrap_err().code, "E-TYPE-MISMATCH");
    let unsupported = source.replace("first items", "items contains-sequence items");
    assert_eq!(analyze_for_compiler(&unsupported).unwrap_err().code, "E-COMPILER-UNSUPPORTED");
    let callable = CompilerType::Tuple(vec![CompilerType::Int, CompilerType::Function]);
    let nested = CompilerType::Tuple(vec![CompilerType::Int, callable]);
    assert!(!nested.is_inline_list_product());
    assert!(!nested.is_boxed_optional_product());
}

#[test]
fn optional_table_folds_preserve_distinct_element_and_state_types() {
    // TOPAL-COLLECTION-FOLD-001, TOPAL-TYPE-OPTIONAL-BOUNDARY-001
    let source = include_str!("../../../../../examples/language/optional-row-tables.t");
    let program = analyze_for_compiler(source).unwrap();
    let CompilerType::Tuple(fields) = &program.main.result.value_type else {
        panic!("expected grouped readings, first row and final observations")
    };
    let CompilerType::List(row) = &fields[0] else {
        panic!("expected grouped readings")
    };
    assert!(row.is_inline_list_product());
    assert_eq!(fields[1], CompilerType::Optional(row.clone()));
    assert_eq!(fields[2], CompilerType::Optional(Box::new(CompilerType::Int)));
    assert_eq!(fields[3], fields[2]);
    for (from, to) in [
        ("record (previous, id)", "Some id"),
        ("} Some c", "} Some true"),
    ] {
        let invalid = source.replace(from, to);
        assert_eq!(analyze_for_compiler(&invalid).unwrap_err().code, "E-TYPE-MISMATCH");
    }
}

#[test]
fn optional_fields_keep_row_storage_distinct_from_entry_equality() {
    // TOPAL-LIST-CONTAINS-ENTRY-001, TOPAL-COMPILER-SUBSET-001,
    // TOPAL-TYPE-OPTIONAL-BOUNDARY-001
    let source = include_str!("../../../../../examples/language/optional-row-fields.t");
    let program = analyze_for_compiler(source).unwrap();
    let CompilerType::Tuple(fields) = &program.main.result.value_type else {
        panic!("expected membership, selected rows and original rows")
    };
    assert_eq!(fields[0], CompilerType::Boolean);
    assert_eq!(fields[1], fields[2]);
    let CompilerType::List(row) = &fields[2] else {
        panic!("expected a List of observations")
    };
    assert!(row.is_inline_list_product());
    assert!(!compiler_equality_supported(row));
    for unsupported in ["rows contains-entry reading", "rows contains-sequence kept", "rows = kept"] {
        let invalid = source.replace("(flags append flag) contains-entry flag", unsupported);
        assert_eq!(analyze_for_compiler(&invalid).unwrap_err().code, "E-COMPILER-UNSUPPORTED");
    }
    let bad = source.replace("Some (0, scale, annotation)", "Some (0, annotation, scale)");
    assert_eq!(analyze_for_compiler(&bad).unwrap_err().code, "E-TYPE-MISMATCH");
    let callable = CompilerType::Optional(Box::new(CompilerType::Function));
    assert!(!CompilerType::Tuple(vec![CompilerType::Int, callable]).is_inline_list_product());
}

#[test]
fn optional_table_products_preserve_private_payload_classifiers() {
    // TOPAL-TYPE-OPTIONAL-BOUNDARY-001, TOPAL-DECISION-OPTIONAL-001
    let source = include_str!("../../../../../examples/language/optional-tables.t");
    let program = analyze_for_compiler(source).unwrap();
    let CompilerType::Tuple(fields) = &program.main.result.value_type else {
        panic!("expected the report observations")
    };
    assert_eq!(fields[0], fields[1]);
    assert_eq!(fields[1], fields[2]);
    let CompilerType::Optional(payload) = &fields[0] else {
        panic!("expected an Optional report")
    };
    assert!(payload.is_boxed_optional_product());
    assert!(!payload.is_inline_list_product());
    let swapped = source.replace("Some (id, edges, rows, labels)", "Some (id, edges, labels, rows)");
    assert!(analyze_for_compiler(&swapped).is_err());
    let callable = CompilerType::Tuple(vec![
        CompilerType::Int,
        CompilerType::List(Box::new(CompilerType::Function)),
    ]);
    assert!(!callable.is_boxed_optional_product());
}

#[test]
fn integer_folds_retain_the_nominal_state_and_signed_entries() {
    // TOPAL-COLLECTION-FOLD-001, TOPAL-COMPILER-SUM-001
    let source = r#"use language (version is v0.1)
Progress is Union
  Idle
  Pending : Int

values : List Int is Entry (-1, Empty)
values fold Idle { state, item } Pending item
"#;
    let program = analyze_for_compiler(source).unwrap();
    let CompilerExpressionKind::ListFold { parameters, initial, .. } = &program.main.result.kind else {
        panic!("expected a fold")
    };
    assert_eq!(parameters[0].value_type, initial.value_type);
    assert_eq!(parameters[1].value_type, CompilerType::Int);
    check_invalid_sum_states(source, "Int");
}

#[test]
fn inline_product_folds_keep_the_row_and_nominal_sum_distinct() {
    // TOPAL-COLLECTION-FOLD-001, TOPAL-TYPE-PRODUCT-001, TOPAL-COMPILER-SUM-001
    let source = r#"use language (version is v0.1)
Progress is Union
  Idle
  Pending : (Int, List Int, Optional Int)

values : List (Int, List Int, Optional Int) is Empty
values fold Idle { state, item } Pending item
"#;
    let program = analyze_for_compiler(source).unwrap();
    let CompilerExpressionKind::ListFold { parameters, body, initial, .. } =
        &program.main.result.kind
    else {
        panic!("expected an ordered fold")
    };
    assert_eq!(parameters[0].value_type.name(), "Progress");
    assert_eq!(parameters[1].value_type.name(), "(Int, List Int, Optional Int)");
    assert!(parameters[1].value_type.is_inline_list_product());
    assert_eq!(body.result.value_type, initial.value_type);
    assert_eq!(program.main.result.value_type, initial.value_type);

    check_invalid_sum_states(source, "(Int, List Int, Optional Int)");
}

fn check_invalid_sum_states(source: &str, payload: &str) {
    let wrong = source.replace("Pending item", "item");
    assert_eq!(analyze_for_compiler(&wrong).unwrap_err().code, "E-TYPE-MISMATCH");
    let foreign = source
        .replace("values :", &format!("Other is Union\n  Different : {payload}\n\nvalues :"))
        .replace("Pending item", "Different item");
    assert_eq!(analyze_for_compiler(&foreign).unwrap_err().code, "E-TYPE-MISMATCH");
    let callable = source.replace("  Idle", "  Idle\n  Apply : Function");
    let error = analyze_for_compiler(&callable).unwrap_err();
    assert_eq!(error.code, "E-COMPILER-UNSUPPORTED");
    assert!(error.message.contains("fold subject and state"));
}

#[test]
fn nested_integer_lists_fold_with_nominal_sum_state() {
    // TOPAL-COLLECTION-FOLD-001, TOPAL-COMPILER-LIST-NESTED-INT-001, TOPAL-COMPILER-SUM-001
    let source = r#"use language (version is v0.1)
Progress is Union
  Idle
  Pending : List Int

values : List List Int is Empty
values fold Idle { state, item } Pending item
"#;
    for (name, inner) in [("Int", CompilerType::Int), ("Nat", CompilerType::Nat)] {
        let program = analyze_for_compiler(&source.replace("Int", name)).unwrap();
        let CompilerExpressionKind::ListFold { parameters, body, initial, .. } =
            &program.main.result.kind
        else {
            panic!("expected an ordered fold")
        };
        assert_eq!(parameters[0].value_type.name(), "Progress");
        assert_eq!(parameters[1].value_type, CompilerType::List(Box::new(inner)));
        assert_eq!(body.result.value_type, initial.value_type);
        assert_eq!(program.main.result.value_type, initial.value_type);
    }

    check_invalid_sum_states(source, "List Int");
}

#[test]
fn string_folds_preserve_the_exact_sum_and_reject_callable_state() {
    // TOPAL-COLLECTION-FOLD-001, TOPAL-COMPILER-SUM-001
    let source = r#"use language (version is v0.1)
Progress is Union
  Idle
  Pending : String

values : List String is Entry ("one", Empty)
values fold Idle { state, item } Pending item
"#;
    let program = analyze_for_compiler(source).unwrap();
    let CompilerExpressionKind::ListFold { parameters, body, initial, .. } =
        &program.main.result.kind
    else {
        panic!("expected an ordered fold")
    };
    assert_eq!(parameters[0].value_type.name(), "Progress");
    assert_eq!(parameters[1].value_type, CompilerType::String);
    assert_eq!(body.result.value_type, initial.value_type);
    assert_eq!(program.main.result.value_type, initial.value_type);

    let wrong = source.replace("Pending item", "item");
    assert_eq!(
        analyze_for_compiler(&wrong).unwrap_err().code,
        "E-TYPE-MISMATCH"
    );
    let callable = source.replace("Pending : String", "Pending : String\n  Apply : Function");
    let error = analyze_for_compiler(&callable).unwrap_err();
    assert_eq!(error.code, "E-COMPILER-UNSUPPORTED");
    assert!(error.message.contains("fold subject and state"));
}

#[test]
fn triple_prepend_preserves_the_list_and_checks_every_field() {
    // TOPAL-LIST-PREPEND-001, TOPAL-TYPE-PRODUCT-001
    let source = r#"use language (version is v0.1)
rows : List (Int, Int, Int) is Empty
rows prepend (1, 2, 3)
"#;
    let program = analyze_for_compiler(source).unwrap();
    let CompilerExpressionKind::ListPrepend { list, value } = &program.main.result.kind else {
        panic!("expected front insertion")
    };
    assert_eq!(list.value_type, program.main.result.value_type);
    assert_eq!(value.value_type, CompilerType::Tuple(vec![CompilerType::Int; 3]));
    for bad in ["(false, 2, 3)", "(1, false, 3)", "(1, 2, false)"] {
        let mismatch = source.replace("(1, 2, 3)", bad);
        assert_eq!(
            analyze_for_compiler(&mismatch).unwrap_err().code,
            "E-TYPE-MISMATCH"
        );
    }
}

#[test]
fn boolean_folds_keep_three_distinct_integer_fields() {
    // TOPAL-COLLECTION-FOLD-001, TOPAL-TYPE-PRODUCT-001
    let source = r#"use language (version is v0.1)
rows : List (Int, Int, Int) is Entry ((4, 2, -7), Empty)
rows fold false { found, (a, b, c) } found or (c = -7)
"#;
    let program = analyze_for_compiler(source).unwrap();
    let CompilerExpressionKind::ListFold { parameters, .. } = &program.main.result.kind else {
        panic!("expected a triple-entry fold")
    };
    assert_eq!(parameters.len(), 4);
    assert_eq!(parameters[0].value_type, CompilerType::Boolean);
    assert!(parameters[1..].iter().all(|p| p.value_type == CompilerType::Int));
    let mismatch = source.replace("c = -7", "c = false");
    assert_eq!(
        analyze_for_compiler(&mismatch).unwrap_err().code,
        "E-TYPE-MISMATCH"
    );
}

#[test]
fn models_int_pair_list_product_map_pattern() {
    // TOPAL-TYPE-LIST-CONSTRUCT-001, TOPAL-COLLECTION-MAP-001,
    // TOPAL-FUNCTION-ANONYMOUS-001,
    // TOPAL-COMPILER-LIST-INT-PAIR-MAP-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/anonymous-product-pattern.t"
    ))
    .unwrap();
    let [CompilerStatement::Binding(pairs)] = program.main.statements.as_slice() else {
        panic!("shared product-pattern regression binds its pair List")
    };
    assert_eq!(
        pairs.value.value_type,
        CompilerType::List(Box::new(CompilerType::Tuple(vec![
            CompilerType::Int,
            CompilerType::Int,
        ])))
    );
    let CompilerExpressionKind::ListMap {
        parameters, body, ..
    } = &program.main.result.kind
    else {
        panic!("shared product-pattern regression maps the pair List")
    };
    assert_eq!(parameters.len(), 2);
    assert_eq!(parameters[0].name, "left");
    assert_eq!(parameters[1].name, "right");
    assert!(
        parameters
            .iter()
            .all(|parameter| parameter.value_type == CompilerType::Int)
    );
    assert!(matches!(
        body.result.kind,
        CompilerExpressionKind::Binary {
            operation: CompilerBinary::Add,
            ..
        }
    ));
    assert_eq!(
        program.main.result.value_type,
        CompilerType::List(Box::new(CompilerType::Int))
    );

    let wrong_arity = "use language (version is v0.1)\npairs : List (Int, Int) is Entry ((1, 2), Empty)\npairs map { (a, b, c) } a + b\n";
    assert_eq!(
        analyze_for_compiler(wrong_arity).unwrap_err().code,
        "E-ANONYMOUS-FUNCTION-ARITY"
    );
    let duplicate = "use language (version is v0.1)\npairs : List (Int, Int) is Entry ((1, 2), Empty)\npairs map { (same, same) } same\n";
    assert_eq!(
        analyze_for_compiler(duplicate).unwrap_err().code,
        "E-DUPLICATE-BINDING"
    );
    let bound = "use language (version is v0.1)\ncombine is { (left, right) } left + right\npairs : List (Int, Int) is Entry ((1, 2), Empty)\npairs map combine\n";
    assert!(analyze_for_compiler(bound).is_ok());
}

#[test]
fn models_exact_recursive_int_string_lists() {
    // TOPAL-TYPE-LIST-CONSTRUCT-001, TOPAL-TYPE-LIST-EQUALITY-001,
    // TOPAL-TYPE-LIST-RECURSIVE-001, TOPAL-LIST-FIRST-001,
    // TOPAL-LIST-ENTRY-COUNT-001, TOPAL-COMPILER-LIST-RECURSIVE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/nested-lists.t"
    ))
    .unwrap();
    let pair = CompilerType::Tuple(vec![CompilerType::Int, CompilerType::String]);
    let inner = CompilerType::List(Box::new(pair));
    let nested = CompilerType::List(Box::new(inner.clone()));
    assert_eq!(program.functions[0].parameters[0].value_type, nested);
    assert_eq!(program.functions[0].result_type, nested);
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared recursive List regression returns a Tuple")
    };
    assert!(matches!(
        results[0].kind,
        CompilerExpressionKind::ListFirst(_)
    ));
    assert_eq!(
        results[0].value_type,
        CompilerType::Optional(Box::new(inner))
    );
    assert!(matches!(
        results[1].kind,
        CompilerExpressionKind::ListEntryCount(_)
    ));
    assert!(matches!(
        results[2].kind,
        CompilerExpressionKind::Binary {
            operation: CompilerBinary::Equal,
            ..
        }
    ));

    let inner_boundary = "use language (version is v0.1)\npreserve is fn (values : List (Int, String)) -> List (Int, String)\n  values\nvalues : List (Int, String) is Entry ((1, \"one\"), Empty)\npreserve values\n";
    assert!(analyze_for_compiler(inner_boundary).is_ok());

    let nested_int = "use language (version is v0.1)\npreserve is fn (values : List List Int) -> List List Int\n  values\ninner : List Int is Entry (1, Entry (2, Empty))\nnested : List List Int is Entry (inner, Empty)\ncopy : List List Int is Entry (inner, Empty)\nsingleton : List String is one \"solo\"\nsingleton-copy : List String is Entry (\"solo\", Empty)\n((preserve nested) = copy, entry-count nested, singleton = singleton-copy)\n";
    let program = analyze_for_compiler(nested_int).unwrap();
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("nested Int List regression returns a Tuple")
    };
    assert_eq!(results[0].value_type, CompilerType::Boolean);
    assert_eq!(results[1].value_type, CompilerType::Nat);
    assert_eq!(results[2].value_type, CompilerType::Boolean);

    let unsupported_rest = "use language (version is v0.1)\nvalues : List (Int, String) is Entry ((1, \"one\"), Empty)\nnested : List List (Int, String) is Entry (values, Empty)\nrest nested\n";
    assert_eq!(
        analyze_for_compiler(unsupported_rest).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
    let deeper =
        "use language (version is v0.1)\nvalues : List List List (Int, String) is Empty\nvalues\n";
    assert_eq!(
        analyze_for_compiler(deeper).unwrap_err().code,
        "E-COMPILER-UNSUPPORTED"
    );
}

#[test]
fn models_bound_anonymous_int_list_functions() {
    // TOPAL-COLLECTION-MAP-001, TOPAL-COLLECTION-SELECT-001,
    // TOPAL-COLLECTION-FOLD-001, TOPAL-FUNCTION-ANONYMOUS-001,
    // TOPAL-COMPILER-LIST-INT-BOUND-FUNCTIONS-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/bound-anonymous-functions.t"
    ))
    .unwrap();
    assert_eq!(
        program
            .main
            .statements
            .iter()
            .filter(|statement| matches!(
                statement,
                CompilerStatement::Binding(binding)
                    if binding.value.value_type == CompilerType::Function
            ))
            .count(),
        3
    );
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared bound anonymous List regression returns a Tuple")
    };
    assert!(matches!(
        results.as_slice(),
        [
            CompilerExpression {
                kind: CompilerExpressionKind::ListMap { .. },
                ..
            },
            CompilerExpression {
                kind: CompilerExpressionKind::ListSelect { .. },
                ..
            },
            CompilerExpression {
                kind: CompilerExpressionKind::ListFold { .. },
                ..
            }
        ]
    ));
}

#[test]
fn models_short_circuiting_int_list_fold_control() {
    // TOPAL-EXEC-TRAVERSAL-CONTROL-001,
    // TOPAL-COMPILER-TRAVERSAL-CONTROL-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/traversal-control.t"
    ))
    .unwrap();
    let [_, CompilerStatement::Binding(controls), _] = program.main.statements.as_slice() else {
        panic!("shared traversal regression binds values, controls, and its action")
    };
    let CompilerExpressionKind::Tuple(control_values) = &controls.value.kind else {
        panic!("controls binding retains both constructor values")
    };
    assert!(matches!(
        control_values.as_slice(),
        [
            CompilerExpression {
                kind: CompilerExpressionKind::TraversalControl { finish: false, .. },
                value_type: CompilerType::TraversalControl(_),
                ..
            },
            CompilerExpression {
                kind: CompilerExpressionKind::TraversalControl { finish: true, .. },
                value_type: CompilerType::TraversalControl(_),
                ..
            }
        ]
    ));
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared traversal regression returns a Tuple")
    };
    let CompilerExpressionKind::ListFold { body, .. } = &results[0].kind else {
        panic!("first result is the controlled fold")
    };
    assert_eq!(
        body.result.value_type,
        CompilerType::TraversalControl(Box::new(CompilerType::Int))
    );
    assert_eq!(results[0].value_type, CompilerType::Int);

    let invalid_constructor = "use language (version is v0.1)\nContinue true\n";
    assert_eq!(
        analyze_for_compiler(invalid_constructor).unwrap_err().code,
        "E-TYPE-MISMATCH"
    );
    let invalid_fold = "use language (version is v0.1)\nvalues : List Int is one 1\nvalues fold 0 { state, value } true\n";
    assert_eq!(
        analyze_for_compiler(invalid_fold).unwrap_err().code,
        "E-TYPE-MISMATCH"
    );
}

#[test]
fn models_range_selection_without_exposing_slice_storage() {
    // TOPAL-RANGE-VALUE-SELECTION-001, TOPAL-RANGE-INDEX-SELECTION-001,
    // TOPAL-COMPILER-RANGE-SELECTION-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/range-selection.t"
    ))
    .unwrap();
    let CompilerExpressionKind::Tuple(results) = &program.main.result.kind else {
        panic!("shared range-selection regression returns a Tuple")
    };
    assert!(matches!(
        results.as_slice(),
        [
            CompilerExpression {
                kind: CompilerExpressionKind::ListRangeSelect { indexes: false, .. },
                ..
            },
            CompilerExpression {
                kind: CompilerExpressionKind::ListRangeSelect { indexes: true, .. },
                ..
            },
            CompilerExpression {
                kind: CompilerExpressionKind::String(value),
                ..
            }
        ] if value == "opa"
    ));

    let unicode = analyze_for_compiler(
            "use language (version is v0.1)\ntext : String is \"a\u{301}👩‍🔬🇸🇪x\"\ntext select-index (1 ..= 2)\n",
        )
        .unwrap();
    assert!(matches!(
        unicode.main.result.kind,
        CompilerExpressionKind::String(ref value) if value == "👩‍🔬🇸🇪"
    ));

    let wrong_selector = analyze_for_compiler(
        "use language (version is v0.1)\nvalues : List Int is Entry (1, Empty)\nvalues select 1\n",
    )
    .unwrap_err();
    assert_eq!(wrong_selector.code, "E-TYPE-MISMATCH");

    let unsupported_element = analyze_for_compiler(
            "use language (version is v0.1)\nvalues : List Effect is Entry (Effects (), Empty)\nvalues select-index (0 .. 1)\n",
        )
        .unwrap_err();
    assert_eq!(unsupported_element.code, "E-COMPILER-UNSUPPORTED");
}

#[test]
fn models_private_tuple_function_results_recursively() {
    // TOPAL-EXEC-COMPLETION-EFFECT-VALUE-001,
    // TOPAL-COMPILER-TUPLE-RESULT-001
    let completion = analyze_for_compiler(include_str!(
        "../../../../../examples/language/completion-effect-value.t"
    ))
    .unwrap();
    assert_eq!(completion.functions.len(), 1);
    assert_eq!(
        completion.functions[0].result_type,
        CompilerType::Tuple(vec![CompilerType::Completed, CompilerType::Effect])
    );
    let [CompilerStatement::Binding(binding)] = completion.main.statements.as_slice() else {
        panic!("expected one result binding")
    };
    assert_eq!(binding.name, "result");
    assert!(matches!(
        binding.value.kind,
        CompilerExpressionKind::Call { .. }
    ));
    assert!(matches!(
        completion.main.result.kind,
        CompilerExpressionKind::Local(ref storage) if storage == &binding.storage_name
    ));

    let nested = analyze_for_compiler(
            "use language (version is v0.1)\nmake is fn static () -> ((Int, Boolean), String)\n  ((42, true), \"Topal\")\nmake ()\n",
        )
        .unwrap();
    assert_eq!(
        nested.functions[0].result_type,
        CompilerType::Tuple(vec![
            CompilerType::Tuple(vec![CompilerType::Int, CompilerType::Boolean]),
            CompilerType::String,
        ])
    );
}

#[test]
fn models_tuple_results_for_every_admitted_decision_family() {
    // TOPAL-COMPILER-TUPLE-DECISION-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/tuple-decision-results.t"
    ))
    .unwrap();
    for function in program
        .functions
        .iter()
        .filter(|function| function.source_name.starts_with("choose-"))
    {
        assert!(matches!(function.result_type, CompilerType::Tuple(_)));
    }
    for (name, expected) in [
        ("choose-boolean", "boolean"),
        ("choose-ordered", "ordered"),
        ("choose-comparison", "comparison"),
        ("choose-enum", "enum"),
        ("choose-optional", "optional"),
        ("choose-result", "result"),
    ] {
        let function = program
            .functions
            .iter()
            .find(|function| function.source_name == name)
            .unwrap();
        let actual = match function.body.result.kind {
            CompilerExpressionKind::BooleanDecision { .. } => "boolean",
            CompilerExpressionKind::OrderedComparisonDecision { .. } => "ordered",
            CompilerExpressionKind::ComparisonValueDecision { .. } => "comparison",
            CompilerExpressionKind::EnumDecision { .. } => "enum",
            CompilerExpressionKind::OptionalDecision { .. } => "optional",
            CompilerExpressionKind::ResultDecision { .. } => "result",
            _ => panic!("expected a checked decision result for {name}"),
        };
        assert_eq!(actual, expected);
    }
}

#[test]
fn models_private_tuple_parameters_and_candidate_specific_product_calls() {
    // TOPAL-COMPILER-TUPLE-PARAMETER-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/tuple-function-parameters.t"
    ))
    .unwrap();

    let retain = program
        .functions
        .iter()
        .find(|function| function.source_name == "retain")
        .unwrap();
    assert_eq!(retain.parameters.len(), 1);
    assert_eq!(
        retain.parameters[0].value_type,
        CompilerType::Tuple(vec![
            CompilerType::Tuple(vec![CompilerType::Int, CompilerType::Boolean]),
            CompilerType::String,
        ])
    );

    for function in program
        .functions
        .iter()
        .filter(|function| function.source_name == "choose")
    {
        assert!(matches!(
            function.parameters.as_slice(),
            [
                CompilerParameter {
                    value_type: CompilerType::Tuple(_),
                    ..
                },
                CompilerParameter {
                    value_type: CompilerType::Boolean,
                    ..
                }
            ]
        ));
    }

    let tuple_first = program
        .functions
        .iter()
        .find(|function| function.source_name == "tuple-first")
        .unwrap();
    assert!(matches!(
        tuple_first.parameters.as_slice(),
        [CompilerParameter {
            value_type: CompilerType::Tuple(_),
            ..
        }]
    ));
    let fields_first = program
        .functions
        .iter()
        .find(|function| function.source_name == "fields-first")
        .unwrap();
    assert!(matches!(
        fields_first.parameters.as_slice(),
        [
            CompilerParameter {
                value_type: CompilerType::Int,
                ..
            },
            CompilerParameter {
                value_type: CompilerType::String,
                ..
            }
        ]
    ));

    let discard = program
        .functions
        .iter()
        .find(|function| function.source_name == "discard-pair")
        .unwrap();
    assert!(discard.parameters[0].discarded);
    assert!(matches!(
        discard.parameters[0].value_type,
        CompilerType::Tuple(_)
    ));
}

#[test]
fn models_order_preserving_private_record_boundaries() {
    // TOPAL-COMPILER-RECORD-BOUNDARY-001, TOPAL-TYPE-PRODUCT-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/record-function-boundaries.t"
    ))
    .unwrap();
    let person_type = CompilerType::Record(vec![
        ("active".to_owned(), CompilerType::Boolean),
        ("name".to_owned(), CompilerType::String),
    ]);

    let function = |name: &str| {
        program
            .functions
            .iter()
            .find(|function| function.source_name == name)
            .unwrap()
    };
    let make = function("make-person");
    assert_eq!(make.result_type, person_type);
    let retain = function("retain-person");
    assert_eq!(retain.parameters[0].value_type, person_type);
    assert_eq!(retain.result_type, person_type);
    for (name, expected) in [
        ("choose-person", "boolean"),
        ("choose-ordered", "ordered"),
        ("choose-comparison", "comparison"),
        ("choose-enum", "enum"),
        ("choose-optional", "optional"),
        ("choose-result", "result"),
    ] {
        let actual = match function(name).body.result.kind {
            CompilerExpressionKind::BooleanDecision { .. } => "boolean",
            CompilerExpressionKind::OrderedComparisonDecision { .. } => "ordered",
            CompilerExpressionKind::ComparisonValueDecision { .. } => "comparison",
            CompilerExpressionKind::EnumDecision { .. } => "enum",
            CompilerExpressionKind::OptionalDecision { .. } => "optional",
            CompilerExpressionKind::ResultDecision { .. } => "result",
            _ => panic!("expected a checked Record decision result for {name}"),
        };
        assert_eq!(actual, expected);
    }

    let wrapper = function("retain-wrapper");
    assert_eq!(
        wrapper.result_type,
        CompilerType::Record(vec![
            ("person".to_owned(), person_type),
            ("score".to_owned(), CompilerType::Int),
        ])
    );
    assert_eq!(wrapper.parameters[0].value_type, wrapper.result_type);
    assert!(matches!(
        program.main.result.kind,
        CompilerExpressionKind::Tuple(_)
    ));
}

#[test]
fn models_closed_fundamental_type_values_and_identity() {
    // TOPAL-ABSTRACTION-TYPE-VALUE-001,
    // TOPAL-ABSTRACTION-TYPE-IDENTITY-001,
    // TOPAL-ABSTRACTION-TYPE-BOUNDARY-001
    let values = analyze_for_compiler(include_str!(
        "../../../../../examples/language/type-values.t"
    ))
    .unwrap();
    assert_eq!(
        values.main.result.value_type,
        CompilerType::Tuple(vec![CompilerType::Type; 7])
    );
    let CompilerExpressionKind::Tuple(fields) = &values.main.result.kind else {
        panic!("expected fundamental Type-value product")
    };
    assert_eq!(
        fields
            .iter()
            .map(|field| match field.kind {
                CompilerExpressionKind::TypeValue(value) => value,
                _ => panic!("expected a fundamental Type value"),
            })
            .collect::<Vec<_>>(),
        [0, 1, 2, 3, 4, 5, 6]
    );

    let boundary = analyze_for_compiler(include_str!(
        "../../../../../examples/language/type-function-boundary.t"
    ))
    .unwrap();
    let function = &boundary.functions[0];
    assert_eq!(function.parameters[0].value_type, CompilerType::Type);
    assert_eq!(function.result_type, CompilerType::Type);
    assert!(matches!(
        boundary.main.result.kind,
        CompilerExpressionKind::Call { .. }
    ));
    assert!(
        analyze_for_compiler(include_str!(
            "../../../../../examples/language/type-identity.t"
        ))
        .is_ok()
    );
    assert!(
        analyze_for_compiler(include_str!(
            "../../../../../examples/language/type-classifier.t"
        ))
        .is_ok()
    );
    assert_ne!(CompilerType::Type, CompilerType::Int);
}

#[test]
fn models_named_constraint_identity_with_a_checked_predicate() {
    // TOPAL-ABSTRACTION-CONSTRAINT-CLASSIFIER-001,
    // TOPAL-TYPE-CONSTRAINT-001, TOPAL-COMPILER-CONSTRAINT-VALUE-001
    let program = analyze_for_compiler(include_str!(
        "../../../../../examples/language/constraint-classifier.t"
    ))
    .unwrap();
    assert_eq!(program.constraints.len(), 2);
    let constraint = &program.constraints[0];
    assert_eq!(constraint.name, "Positive");
    assert_eq!(constraint.base_type, CompilerType::Int);
    assert_eq!(constraint.parameter, "value");
    assert_eq!(constraint.predicate.value_type, CompilerType::Boolean);
    assert!(matches!(
        constraint.predicate.kind,
        CompilerExpressionKind::Binary {
            operation: CompilerBinary::Greater,
            ..
        }
    ));
    assert_eq!(program.constraints[1].name, "rule");
    assert_eq!(program.constraints[1].base_type, CompilerType::Int);
    assert_eq!(program.constraints[1].predicate, constraint.predicate);
    assert!(matches!(
        program.main.statements[1],
        CompilerStatement::Binding(CompilerBinding {
            value: CompilerExpression {
                kind: CompilerExpressionKind::ConstraintValue(1),
                value_type: CompilerType::Constraint,
                ..
            },
            ..
        })
    ));
    assert!(matches!(
        program.main.statements[0],
        CompilerStatement::Binding(CompilerBinding {
            value: CompilerExpression {
                kind: CompilerExpressionKind::ConstraintValue(0),
                value_type: CompilerType::Constraint,
                ..
            },
            ..
        })
    ));
    assert_eq!(program.main.result.value_type, CompilerType::Constraint);
    assert!(matches!(
        program.main.result.kind,
        CompilerExpressionKind::Local(_)
    ));

    let non_boolean =
        "use language (version is v0.1)\nBroken is Int constraint { value } value + 1\nBroken\n";
    assert_eq!(
        analyze_for_compiler(non_boolean).unwrap_err().code,
        "E-TYPE-MISMATCH"
    );
    let captured = "use language (version is v0.1)\nlimit is 0\nPositive is Int constraint { value } value > limit\nPositive\n";
    let error = analyze_for_compiler(captured).unwrap_err();
    assert_eq!(error.code, "E-COMPILER-UNSUPPORTED");
    assert!(
        error
            .message
            .contains("captured constraint predicate value")
    );
}
