//! TOPAL-COMPILER-OPTIONAL-FUNCTION-001, TOPAL-COMPILER-LIST-FUNCTION-001,
//! TOPAL-COMPILER-ARRAY-FUNCTION-001, TOPAL-COMPILER-MAP-FUNCTION-001.
use super::{check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    // TOPAL-COMPILER-RESULT-FUNCTION-001.
    let result = include_str!("../../../../examples/language/result-function-environments.t");
    check_closed(
        compiler,
        application,
        result,
        "(43, 44, 45, 5, 42, +, 46, 47, 48, 49, 49, 0, 0, 0, <fn increase>, Error ( domain is root./(Rational,Rational), code is division-by-zero ))\n",
    );
    let ir = translate(compiler, result);
    assert_eq!(ir.matches("call ptr @ratio.divide(").count(), 2);
    assert_eq!(ir.matches(", i64 53, i64 32)").count(), 2);
    // TOPAL-COMPILER-SUM-FUNCTION-001.
    let sum = include_str!("../../../../examples/language/sum-function-environments.t");
    check_closed(
        compiler,
        application,
        sum,
        "(43, 44, 45, 5, 42, Apply +, 46, 47, 48, 0, 1, Apply <fn increase>, Unavailable)\n",
    );
    let ir = translate(compiler, sum);
    assert!(ir.contains("call fastcc {{i32, i32, ptr}, ptr, ptr, ptr}"));
    assert!(ir.contains("call fastcc {{i32, i32}, ptr, ptr, ptr}"));
    let optional = include_str!("../../../../examples/language/optional-function-environments.t");
    let list = include_str!("../../../../examples/language/list-function-environments.t");
    let array = include_str!("../../../../examples/language/array-function-environments.t");
    let map = include_str!("../../../../examples/language/map-function-environments.t");
    for (source, expected) in [
        (
            optional,
            "(43, 44, 45, 5, 42, Some +, 46, 47, 48, 0, 1, Some <fn increase>, None)\n",
        ),
        (
            list,
            "(43, 44, 45, 5, 42, Entry ( +, Empty ), 46, 47, 48, 1, 0, Entry ( <fn increment>, Entry ( <fn increase>, Empty ) ), Empty)\n",
        ),
        (
            array,
            "(2, 43, 44, 45, 5, 42, Array (+), 46, 47, 48, 2, 0, true, Array (<fn increment>, <fn increase>), Array ())\n",
        ),
        (
            map,
            "(2, 43, 44, 45, 5, 42, 3, 46, 47, 48, 2, 8, 2, 0, false, Map ((\"increment\", <fn increment>), (\"increase\", <fn increase>)))\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }
    // Each private specialization receives an exact index even when
    // the source selects it through the unmodified value parameter.
    check_closed(
        compiler,
        application,
        &array.replace("array-at? (candidate, 1)", "array-at? (candidate, value)"),
        "(2, 43, 44, 45, 5, 42, Array (+), 46, 47, 48, 2, 0, true, Array (<fn increment>, <fn increase>), Array ())\n",
    );
    let ir = translate(compiler, array);
    assert!(ir.contains("store i64 2, ptr %array."));
    assert!(ir.contains("call fastcc {ptr, ptr, ptr, ptr} @f.exact."));
    assert!(ir.contains(".start = call ptr @r(ptr %part."));
    for bad in [
        sum.replace("Choice at 0 increase", "Choice at 1 increase"),
        sum.replace("Apply increase", "Apply 1"),
        result.replace("Error problem then 0", "Ok second then 0"),
        optional.replace("Some increase", "Some 1"),
        optional.replace("None then 0", "Some absent then 0"),
        list.replace("Entry (increment, Empty)", "Entry (42, Empty)"),
        array.replace("Array (2, Function)", "Array (3, Function)"),
        array.replace(
            "array-at? (candidate, 1)",
            "array-at? (candidate, value + 1)",
        ),
        map.replace("resolving keep-last", "resolving reject"),
        map.replace("resolving keep-first", "resolving unknown"),
    ] {
        let out = run(compiler, bad.as_bytes());
        assert_eq!(out.status.code(), Some(65), "{bad}");
        assert!(out.stdout.is_empty());
    }
}

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}
