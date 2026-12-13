// TOPAL-COLLECTION-FOLD-001, TOPAL-TYPE-PRODUCT-001.
#[test]
fn fold_product_rows_into_int() {
    let source = "use language (version is v0.1)
empty : List (Int, Int, Int, Boolean) is Empty
rows is empty append (3, 5, 1, true)
rows fold -3 { total, (slot, owner, serial, flag) } total + slot
";
    let program = analyze_for_compiler(source).unwrap();
    let CompilerExpressionKind::ListFold {
        list,
        parameters,
        initial,
        body,
        ..
    } = &program.main.result.kind
    else {
        panic!("expected an ordered fold")
    };
    let CompilerType::List(entry) = &list.value_type else {
        panic!("expected a list source")
    };
    assert!(entry.is_inline_list_product());
    let types: Vec<_> = parameters.iter().map(|p| p.value_type.name()).collect();
    assert_eq!(types, ["Int", "Int", "Int", "Int", "Boolean"]);
    assert_eq!(initial.value_type, CompilerType::Int);
    assert_eq!(body.result.value_type, CompilerType::Int);
    assert_eq!(program.main.result.value_type, CompilerType::Int);

    for bad in ["flag", "Finish total", "Continue total"] {
        // TOPAL-COMPILER-TRAVERSAL-CONTROL-001 admits control on List Int.
        let error = analyze_for_compiler(&source.replace("total + slot", bad)).unwrap_err();
        assert_eq!(error.code, "E-TYPE-MISMATCH", "{bad}: {error:?}");
    }
}
