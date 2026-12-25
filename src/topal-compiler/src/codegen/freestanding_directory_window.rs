/// Convert an array of scalar widths to the ordinary immutable List. Enter at
/// the last selected element and prepend down to zero. The suffix is untouched.
fn emit_directory_window_bridge(
    unit: &crate::systems_numeric_library::CheckedNumericLibrary,
) -> String {
    use crate::systems_numeric_library::window::{CAPACITY, result_type};

    let mut bridge = String::new();
    let widths = format!("[{CAPACITY} x i16]");
    let output = "{ i64, i64, i1, i1, i1 }";
    let _ = writeln!(
        bridge,
        "define {output} @{}({widths} %widths, i64 %count, i64 %start, i64 %requested, i64 %staging) nounwind noinline noredzone noimplicitfloat \"disable-tail-calls\"=\"true\" {{",
        unit.policy.native_export()
    );
    bridge.push_str("entry:\n  switch i64 %count, label %excess [\n    i64 0, label %invoke\n");
    for count in 1..=CAPACITY {
        let _ = writeln!(bridge, "    i64 {count}, label %prepend{}", count - 1);
    }
    let _ = writeln!(
        bridge,
        "  ]\nexcess:\n  %rejected = insertvalue {output} zeroinitializer, i64 %start, 0\n  ret {output} %rejected"
    );
    for index in (0..CAPACITY).rev() {
        let _ = writeln!(bridge, "prepend{index}:");
        let next = index + 1;
        let tail = if next == CAPACITY {
            "null".to_owned()
        } else {
            let _ = writeln!(
                bridge,
                "  %tail{index} = phi ptr [null, %entry], [%node{next}, %prepend{next}]"
            );
            format!("%tail{index}")
        };
        let target = if index == 0 {
            "invoke".to_owned()
        } else {
            format!("prepend{}", index - 1)
        };
        let _ = writeln!(
            bridge,
            "  %raw{index} = extractvalue {widths} %widths, {index}
  %unsigned{index} = zext i16 %raw{index} to i64
  %width{index} = call ptr @topal.runtime.int.from.u64(i64 %unsigned{index})
  %node{index} = call ptr @topal.platform.allocate(i64 16)
  store ptr %width{index}, ptr %node{index}, align 8
  %link{index} = getelementptr i8, ptr %node{index}, i64 8
  store ptr {tail}, ptr %link{index}, align 8
  br label %{target}"
        );
    }
    bridge.push_str("invoke:\n  %list = phi ptr [null, %entry], [%node0, %prepend0]\n");
    for name in ["start", "requested", "staging"] {
        let _ = writeln!(
            bridge,
            "  %{name}.value = call ptr @topal.runtime.int.from.u64(i64 %{name})"
        );
    }
    let source = llvm_value_type(&result_type());
    let _ = writeln!(
        bridge,
        "  %result = call fastcc {source} @{}{}(ptr %list, ptr %start.value, ptr %requested.value, ptr %staging.value)",
        unit.policy.function_prefix(),
        unit.entry_symbol
    );
    let mut previous = "undef".to_owned();
    for index in 0..5 {
        let _ = writeln!(
            bridge,
            "  %field{index} = extractvalue {source} %result, {index}"
        );
        let value = if index < 2 {
            let _ = writeln!(
                bridge,
                "  %word{index} = call i64 @topal.directory.word(ptr %field{index})"
            );
            format!("i64 %word{index}")
        } else {
            format!("i1 %field{index}")
        };
        let _ = writeln!(
            bridge,
            "  %out{index} = insertvalue {output} {previous}, {value}, {index}"
        );
        previous = format!("%out{index}");
    }
    let _ = writeln!(bridge, "  ret {output} {previous}\n}}\n");
    emit_unsigned_word_reader(&mut bridge, "topal.directory.word");
    bridge
}

fn emit_unsigned_word_reader(bridge: &mut String, symbol: &str) {
    // The existing scalar reader covers nonzero magnitudes. Zero has no limb.
    let _ = write!(bridge, "define internal i64 @{symbol}");
    bridge.push_str(r#"(ptr %count.object) nounwind noinline noredzone noimplicitfloat "disable-tail-calls"="true" {
entry:
  %length.address = getelementptr %topal.IntStorage, ptr %count.object, i32 0, i32 1
  %length = load i64, ptr %length.address, align 8
  %empty = icmp eq i64 %length, 0
  br i1 %empty, label %zero, label %number
zero:
  %sign = load i64, ptr %count.object, align 8
  %canonical = icmp eq i64 %sign, 0
  br i1 %canonical, label %return.zero, label %invalid
return.zero:
  ret i64 0
number:
"#);
    emit_structured_number_result(bridge, "count", 1, u64::MAX);
    bridge.push_str("  ret i64 %count.value\ninvalid:\n  call void @topal_kernel_numeric_abort_v1()\n  unreachable\n}\n\n");
}
