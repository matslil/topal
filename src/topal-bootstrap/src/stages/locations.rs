//! TOPAL-COMPILER-EXTERNAL-LOCATION-001.
use super::{check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/external-layout-location.t");
    check_closed(compiler, application, source, "42\n");
    let ir = translate(compiler, source);
    assert!(ir.contains("store %location {i64 1073741824, i64 32, i1 false, ptr null}"));
    assert!(!ir.contains("inttoptr i64 107374"));
    assert!(
        ir.contains("define internal void @location.write(ptr %location, ptr %value) noinline")
    );
    assert!(ir.contains("define internal ptr @location.read(ptr %location) noinline"));
    let write = ir.find("call void @location.write(").unwrap();
    let read = ir.find("call ptr @location.read(").unwrap();
    assert!(write < read);
    let exact = source
        .replace("UInt32LE", "WordLayout")
        .replace("0x40000000 ..= 0x4000ffff", "996 ..= 1003")
        .replace("DeviceOffset 32", "DeviceOffset 4")
        .replace("WordLayout 42", "WordLayout 4294967295");
    check_closed(compiler, application, &exact, "4294967295\n");
    let zero = exact
        .replace("996 ..= 1003", "0 ..= 35")
        .replace("DeviceOffset 4", "DeviceOffset 32")
        .replace("WordLayout 4294967295", "WordLayout 0");
    check_closed(compiler, application, &zero, "0\n");
    for bad in [
        source.replace("Little", "Big"),
        source.replace("access is ReadWrite", "access is ReadOnly"),
        source.replace("NoTerminator", "NoLength"),
        source.replace("second is UInt32LE", "second is Utf8Text"),
        source.replace("some is 1", "some is 0"),
        source.replace("stride is 4[B]", "stride is 2[B]"),
        source.replace(
            "minimum-access-size is 32[b]",
            "minimum-access-size is 64[b]",
        ),
        source.replace("range is device", "range is other"),
        source.replace("control-offset is", "device is"),
        source.replace("control write stored\n", ""),
        source.replace("read control", "read stored"),
        source.replace("0x4000ffff", "0x3fffffff"),
        source.replace("DeviceOffset 32", "DeviceOffset 0"),
        source.replace("DeviceOffset 32", "DeviceOffset 34"),
        source.replace("UInt32LE 42", "UInt32LE -1"),
        source.replace("UInt32LE 42", "UInt32LE 4294967296"),
        source.replace("UInt32LE 42", "UInt32LE other"),
        exact.replace("1003", "1002"),
        exact.replace("996", "997"),
        zero.replace("35", "34"),
    ] {
        assert_ne!(bad, source);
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
