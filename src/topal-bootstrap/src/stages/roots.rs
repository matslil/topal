//! TOPAL-NAMESPACE-ROOT-001, TOPAL-COMPILER-FUNCTION-ROOT-DATA-001
//! and TOPAL-COMPILER-FUNCTION-ROOT-DATA-FORWARD-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    let direct = include_str!("../../../../examples/language/function-root-data.t");
    let forwarded = include_str!("../../../../examples/language/function-root-data-forwarding.t");
    for source in [direct, forwarded] {
        let ir = translate(compiler, source);
        assert!(ir.contains(
            "define internal fastcc ptr @f.read(ptr %arg, ptr %root.label, ptr %root.answer)"
        ));
        assert_eq!(ir.matches("call fastcc ptr @f.read(").count(), 1);
        check_closed(compiler, application, source, "(42, 0, \"ready\")\n");
    }
    let ir = translate(compiler, direct);
    assert_eq!(ir.matches("call ptr @f.make-answer(").count(), 1);
    assert!(
        ir.find("call ptr @f.make-answer(").unwrap() < ir.find("call fastcc ptr @f.read(").unwrap()
    );
    let ir = translate(compiler, forwarded);
    for callee in ["read", "relay", "forward"] {
        let call = format!("call fastcc ptr @f.{callee}(");
        let arguments = ir.split_once(&call).unwrap().1.lines().next().unwrap();
        let suffix = if callee == "forward" {
            ", ptr %x.label, ptr %x.answer)"
        } else {
            ", ptr %root.label, ptr %root.answer)"
        };
        assert!(arguments.ends_with(suffix), "{arguments}");
    }
    check_closed(
        compiler,
        application,
        "use language (version is v0.1)
choose is fn (x : Boolean) -> Boolean
  root x and x
unused is 77
x is true
{
  x is false
  (choose true, choose x, root x)
}",
        "(true, false, true)\n",
    );
    for bad in [
        "read is fn () -> Int\n  root x\nread ()",
        "read is fn () -> Int\n  root x\ny is read ()\nx is 42\ny",
        "read is fn () -> Int\n  root x\nx is read ()\nx",
        "read is fn (x : Int) -> Int\n  root x\nx is false\nread 42",
        "read is fn (x : Int) -> Int\n  root x\nread 42",
        "read is fn static () -> Int\n  root x\nx is 42\nread ()",
        "{\n  local is 42\n  root local\n}",
        "read is fn () -> Int\n  root x\nrelay is fn () -> Int\n  read ()\ny is relay ()\nx is 42\ny",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}
