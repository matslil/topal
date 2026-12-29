//! TOPAL-COMPILER-EFFECT-EMPTY-001, TOPAL-COMPILER-LIST-EFFECT-CORE-001
//! and TOPAL-COMPILER-LIST-COMPLETED-CORE-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    let identity = include_str!("../../../../examples/language/effect-function-boundary.t");
    let ir = translate(compiler, identity);
    assert!(ir.contains("define internal i8 @f.identity-effect(i8 %arg)"));
    assert_eq!(ir.matches("call i8 @f.identity-effect(i8 0)").count(), 1);
    for (source, expected) in [
        (identity, "Effects ()\n"),
        (
            include_str!("../../../../examples/language/effect-classifier.t"),
            "Effects ()\n",
        ),
        (
            include_str!("../../../../examples/language/effect-identity.t"),
            "true\n",
        ),
        (
            include_str!("../../../../examples/language/effect-list.t"),
            "Entry ( Effects (), Empty )\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }

    check_lists(compiler, application);
    for bad in [
        "Effects",
        "Effects () = Completed",
        "Effects () = ()",
        "Effects (())",
        "Effects (Read source)",
        "row : Effect is Completed\nrow",
        "f is fn (x : Effect) -> Effect\n  x\nf Completed",
        "f is fn () -> Completed\n  Effects ()\nf ()",
        "rows : List Effect is Entry (Completed, Empty)\nrows",
        "rows : List Completed is Empty\nrows prepend (Effects ())",
        "(Empty Effect) = (Empty Completed)",
        "Effects is Enum (Left, Right)\nRight",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

fn check_lists(compiler: &Path, application: &Path) {
    for (ty, value) in [("Effect", "Effects ()"), ("Completed", "Completed")] {
        let source = format!(
            "{HEADER}finish is fn () -> {ty}
  {value}
head-or is fn (xs : List {ty}) -> {ty}
  xs
    Entry (item, tail) then item
    Empty then {value}
xs : List {ty} is Entry (finish (), Empty)
ys is xs append (head-or xs)
zs is xs prepend (head-or (Empty {ty}))
last is ys fold ({value}) {{ prior, item }} item
(xs != ys, ys = zs, last = ({value}), entry-count ys, empty? xs, xs, ys reverse)"
        );
        let ir = translate(compiler, &source);
        assert_eq!(ir.matches("call i8 @f.finish(").count(), 1);
        assert!(ir.contains("%x.item = load i8"));
        assert!(ir.contains("call i1 @same.length"));
        let result = format!(
            "(true, true, true, 2, false, Entry ( {value}, Empty ), Entry ( {value}, Entry ( {value}, Empty ) ))\n"
        );
        check_closed(compiler, application, &source, &result);
    }
}
