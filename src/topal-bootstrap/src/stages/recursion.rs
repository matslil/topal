//! TOPAL-COMPILER-RECURSION-INT-MUTUAL-001 and
//! TOPAL-FUNCTION-RECURSION-ALL-CALLS-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}

fn reject(compiler: &Path, bad: &str) {
    let result = run(compiler, bad.as_bytes());
    assert_eq!(result.status.code(), Some(65), "{bad}");
    assert!(result.stdout.is_empty(), "{bad}");
}

pub(super) fn check(compiler: &Path, application: &Path) {
    measured(compiler, application);
    natural_numbers(compiler, application);
    let down = include_str!("../../../../examples/language/mutual-int-recursion.t");
    let up = include_str!("../../../../examples/language/mutual-increasing-int-recursion.t");
    let twice = include_str!("../../../../examples/language/mutual-multiple-recursive-calls.t");
    check_closed(compiler, application, down, "(true, false)\n");
    check_closed(compiler, application, up, "(true, false)\n");
    check_closed(compiler, application, twice, "3\n");
    let ir = translate(compiler, twice);
    for (name, calls) in [("first-count", 2), ("second-count", 2)] {
        let declaration = format!("define internal fastcc ptr @f.{name}(ptr %arg) noinline");
        assert_eq!(ir.matches(&declaration).count(), 1);
        assert_eq!(
            ir.matches(&format!("call fastcc ptr @f.{name}(")).count(),
            calls
        );
    }
    assert!(!ir.contains("norecurse"));

    // The dependency graph, declaration order and call order all differ.
    let three = format!(
        "{HEADER}read is fn (n : Int) -> Int
  alpha n
alpha is fn (a : Int) -> Int
  a
    <= 0 then 100
    otherwise second (a - 2)
third is fn (c : Int) -> Int
  c
    <= 1 then 300
    otherwise alpha (c - 3)
second is fn (b : Int) -> Int
  b
    <= -1 then 200
    otherwise third (b - 1)
read 10\n"
    );
    let cycle = three
        .replace("read is fn (n : Int) -> Int\n  alpha n\n", "")
        .replace("read 10", "alpha 10");
    check_closed(compiler, application, &cycle, "300\n");
    let tail = cycle.replace(
        "alpha 10",
        "read is fn (n : Int) -> Int\n  alpha n\nread 10",
    );
    check_closed(compiler, application, &tail, "300\n");
    check_closed(compiler, application, &three, "300\n");
    for bad in [
        down.replace("odd (value - 1)", "odd (value - 0)"),
        down.replace("then true", "then odd (value - 1)"),
        down.replace("then false", "then even 0"),
        down.replace("odd is fn (value : Int)", "odd is fn (value : String)"),
        up.replace("even-up (value + 1)", "unknown (value + 1)"),
        twice.replace("value - 2", "value - 0"),
        twice.replace("value - 1", "value + 1"),
        twice.replace("second-count (value - 2)", "first-count (value - 2)"),
        three.replace("<= 1", ">= 1").replace("c - 3", "c + 3"),
        three.replace("c - 3", "c - 0").replace("read 10", "0"),
        three.replace("third (b - 1)", "third (b - 1 + 1)"),
        three.replace("then 300", "then false"),
        three.replace("  c\n", "  c + 1\n"),
        three.replace("  c\n", "  _ is alpha c\n  c\n"),
    ] {
        reject(compiler, &bad);
    }
}

// TOPAL-FUNCTION-DECREASES-001, TOPAL-COMPILER-FUNCTION-DECREASES-001.
fn measured(compiler: &Path, application: &Path) {
    let example =
        include_str!("../../../../examples/language/explicit-multi-parameter-decreases.t");
    check_closed(compiler, application, example, "12\n");
    let ir = translate(compiler, example);
    let prototype = "define internal fastcc ptr @f.repeat-add(ptr %arg, ptr %x.total) noinline";
    assert_eq!(ir.matches(prototype).count(), 1);
    assert_eq!(ir.matches("call fastcc ptr @f.repeat-add(").count(), 2);
    assert!(!ir.contains("try.to.nat"));
    let right = format!(
        "{HEADER}advance is fn (total : Int, count : Nat) -> Int : Decreases (count)
  count
    <= 2 then total
    otherwise advance (total + 5, count - 3)
advance (1, 8)\n"
    );
    check_closed(compiler, application, &right, "11\n");
    let twice = format!(
        "{HEADER}ways is fn (sum : Int, k : Int) -> Int : Decreases k
  k
    >= 0 then sum
    otherwise (ways (sum, k + 1)) + (ways (sum, k + 2))
ways (1, -3)\n"
    );
    check_closed(compiler, application, &twice, "5\n");
    let unary = format!(
        "{HEADER}finish is fn (i : Int) -> Int : Decreases (i)
  i
    <= 0 then i
    otherwise finish (i - 3)
finish 5\n"
    );
    check_closed(compiler, application, &unary, "-1\n");
    let pair = example
        .replace("total : Int) -> Int", "total : Nat) -> Nat")
        .replace("total + 3", "total + total")
        .replace("repeat-add (4, 0)", "repeat-add (3, 5)");
    check_closed(compiler, application, &pair, "40\n");
    for bad in [
        unary.replace("Decreases (i)", "Decreases ()"),
        unary.replace("Decreases (i)", "Decreases (i, i)"),
        pair.replace("total + total", "total - 1"),
        pair.replace("repeat-add (3, 5)", "repeat-add (3, -1)"),
        example.replace(" : Decreases count", ""),
        example.replace("Decreases count", "Decreases total"),
        example.replace("Decreases count", "Decreases unknown"),
        example.replace("Decreases count", "Decreases count total"),
        example.replace("count - 1", "count - 2"),
        example.replace("count - 1", "count + 1"),
        example.replace("count - 1", "total - 1"),
        example.replace("then total", "then repeat-add (count - 1, total)"),
        example.replace("total + 3", "repeat-add (count, total)"),
        example
            .replace("total : Int) -> Int", "total : Nat) -> Nat")
            .replace("total + 3", "total - 3"),
        example.replace("repeat-add (4, 0)", "repeat-add (-1, 0)"),
        right.replace("count - 3", "count - 4"),
        right.replace("total + 5, count - 3", "count - 3, total + 5"),
        twice.replace("k + 2", "k + 0"),
        twice.replace("k + 1", "k - 1").replace("ways (1, -3)", "0"),
    ] {
        reject(compiler, &bad);
    }
}

// TOPAL-NUM-NAT-001, TOPAL-COMPILER-RECURSION-NAT-001,
// TOPAL-COMPILER-RECURSION-NAT-MUTUAL-001. A proof belongs to
// one call site and must cover each decrement separately.
fn natural_numbers(compiler: &Path, application: &Path) {
    let identity = include_str!("../../../../examples/language/nat-functions.t");
    let down = include_str!("../../../../examples/language/nat-recursion.t");
    let up = include_str!("../../../../examples/language/nat-increasing-recursion.t");
    let mutual = include_str!("../../../../examples/language/nat-mutual-recursion.t");
    let increasing =
        include_str!("../../../../examples/language/nat-mutual-increasing-recursion.t");
    for (source, expected) in [
        (identity, "42\n"),
        (down, "2\n"),
        (up, "6\n"),
        (mutual, "(true, false)\n"),
        (increasing, "(true, false)\n"),
    ] {
        check_closed(compiler, application, source, expected);
    }
    let module = translate(compiler, down);
    assert!(module.contains("define internal fastcc ptr @f.count-down(ptr %arg) noinline"));
    assert_eq!(module.matches("call fastcc ptr @f.count-down(").count(), 2);
    assert!(module.contains("call ptr @f..int.subtract("));
    assert!(!module.contains("try.to.nat"));
    assert!(!module.contains("norecurse"));

    // TOPAL-COMPILER-NAT-ARITHMETIC-001 and TOPAL-COMPILER-NAT-COMPARISON-001.
    let arithmetic = format!(
        "{HEADER}double is fn (x : Nat) -> Nat
  x + x
square is fn (x : Nat) -> Nat
  x * x
diff is fn (x : Nat, y : Nat) -> Int
  x - y
widen is fn (x : Int) -> Int
  x
a : Nat is 9
b : Nat is 10
pair is (a, b)
(double a, square b, diff (a, b), widen b, b = 10, 9 = a, b > a, a < 10, pair = (a, b), pair)
"
    );
    check_closed(
        compiler,
        application,
        &arithmetic,
        "(18, 100, -1, 10, true, true, true, true, true, (9, 10))\n",
    );

    let wide = down
        .replace("<= 2", "<= 99999999999999999999999999999999999")
        .replace("value - 3", "value - 100000000000000000000000000000000000")
        .replace(
            "count-down 8",
            "count-down 100000000000000000000000000000000005",
        );
    check_closed(compiler, application, &wide, "5\n");
    let radix = down
        .replace("<= 2", "<= 0xF")
        .replace("value - 3", "value - 16")
        .replace("count-down 8", "count-down 17");
    check_closed(compiler, application, &radix, "1\n");
    let twice = mutual.replace(
        "otherwise odd (value - 3)",
        "otherwise (odd (value - 3)) and (odd (value - 1))",
    );
    check_closed(
        compiler,
        application,
        &twice.replace("even 8, odd 8", "even 3, odd 3"),
        "(false, true)\n",
    );
    for bad in [
        arithmetic.replace("x + x", "x + 1"),
        arithmetic.replace("x * x", "x - x"),
        arithmetic.replace("a : Nat is 9", "a : Nat is -1"),
        arithmetic.replace("b : Nat is 10", "b : Nat is 1 - 2"),
        format!(
            "{HEADER}other is fn (x : Nat) -> Nat\n  x\nf is fn (n : Nat) -> Nat\n  n\n    <= 0 then n\n    otherwise (f (n - 1)) + (other (n - 100))\nf 1"
        ),
        identity.replace("identity 42", "identity -1"),
        identity.replace("identity 42", "identity (1 - 2)"),
        identity.replace("value : Nat", "value : Int"),
        down.replace("<= 2", "<= -1")
            .replace("value - 3", "value - 1"),
        down.replace("value - 3", "value - 4"),
        down.replace("value - 3", "value - 0"),
        down.replace("value - 3", "value + 1"),
        down.replace("then value", "then count-down (value - 1)"),
        down.replace("count-down (value - 3)", "value - 3"),
        up.replace("value + 2", "value - 2"),
        up.replace("value + 2", "value + 0"),
        mutual.replacen("<= 2", "<= 1", 1),
        mutual.replace("even (value - 3)", "even (value - 4)"),
        mutual.replace("odd is fn (value : Nat)", "odd is fn (value : Int)"),
        increasing
            .replacen(">= 6", "<= 6", 1)
            .replacen("value + 1", "value - 1", 1),
        twice.replace("value - 1", "value - 4"),
        wide.replace("0000)", "0001)"),
        radix.replace("value - 16", "value - 100"),
    ] {
        reject(compiler, &bad);
    }
}
