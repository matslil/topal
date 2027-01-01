//! TOPAL-COMPILER-TASK-DIRECT-001 and TOPAL-COMPILER-TASK-STREAM-001.
use super::{check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    let ordered = include_str!("../../../../examples/language/task-declaration-order.t");
    let stream = include_str!("../../../../examples/language/task-message-transactions.t");
    check_closed(compiler, application, ordered, "3\n");
    check_closed(compiler, application, stream, "42\n");
    let module = translate(compiler, stream);
    let send = module.find("call void @task.event(").unwrap();
    let suspend = module
        .find("%yield.3 = call ptr @task.load(ptr %owner.counter)")
        .unwrap();
    let complete = module
        .find("%complete.3 = call ptr @result.ok(ptr @unit)")
        .unwrap();
    let reply = module
        .find("%value.4 = call ptr @task.load(ptr %owner.counter)")
        .unwrap();
    assert!(send < suspend && suspend < complete && complete < reply);
    assert!(module.contains("identity counter queue 10 FIFO"));
    let event = module
        .split_once("define internal void @task.event(")
        .unwrap()
        .1;
    assert!(event.find("call ptr @f..int.add(").unwrap() < event.find("store ptr %sum").unwrap());
    let independent = stream.replace(
        "counter increment 2",
        "other is counter-service 100\ncounter increment 2\nother increment 3",
    );
    check_closed(compiler, application, &independent, "42\n");
    check_closed(
        compiler,
        application,
        &independent.replace("counter current ()", "other current ()"),
        "103\n",
    );
    let renamed = ordered
        .replace("count :", "total :")
        .replace("@ count", "@ total")
        .replace("increment", "increase")
        .replace("current", "readout")
        .replace("increase 2", "increase 99999999999999999999");
    check_closed(compiler, application, &renamed, "100000000000000000000\n");
    for bad in [
        stream.replace("count : Nat", "count : Int"),
        stream.replace("start is", "begin is"),
        stream.replace("@ count is initial", "@ count is wrong"),
        stream.replace("increment is", "current is"),
        stream.replace("_ : MessageContext", "source : MessageContext"),
        stream.replace("counter-service 40", "counter-service -40"),
        stream.replace("increment 2", "increment true"),
        stream.replace("counter increment 2", "missing increment 2"),
        stream.replace("current ()", "current 2"),
        stream.replace("yield @ count", "yield @ other"),
        stream.replace("yield @ count", "yield @ count\n    yield @ count"),
        stream.replace("resumes Unit", "resumes Nat"),
        stream.replace("stream foreach { value }\n  ()\n", ""),
        stream.replace("stream foreach", "counter current ()\nstream foreach"),
        stream.replace("stream foreach", "other foreach"),
        stream.replace(
            "stream foreach { value }\n  ()",
            "stream foreach { value }\n  value",
        ),
        stream.replace(
            "counter current ()",
            "stream foreach { value }\n  ()\ncounter current ()",
        ),
        stream.replace("counter current ()", "stream current ()"),
        stream.replace("counter current ()", "counter terminate ()"),
    ] {
        assert_ne!(bad, stream);
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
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
