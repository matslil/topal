; The third argument is raw interrupted state, never an ownership witness.
declare void @topal_x86_boot_domain_fault_entry_v1(i64,i64) noreturn

; Only this fixture adds BSP #UD to the domain-owned gate policy.
define i1 @topal_x86_boot_domain_anchor_preserve_gate_v1(i64 %vector,i1 %bsp,i1 %other) nounwind noinline noredzone noimplicitfloat {
  %old = and i1 %bsp,%other
  %not_probe = icmp ne i64 %vector,6
  %preserve = and i1 %old,%not_probe
  ret i1 %preserve
}

define void @topal_x86_boot_domain_anchor_observe_v1(i64 %vector,i64 %frame,i64 %anchor) nounwind noinline noredzone noimplicitfloat {
  call void asm sideeffect "","r,r,r,~{memory},~{dirflag},~{fpsr},~{flags}"(i64 %vector,i64 %frame,i64 %anchor)
  ret void
}

define void @topal_x86_boot_domain_anchored_entry_v1(i64 %vector,i64 %frame,i64 %anchor) nounwind noinline noreturn noredzone noimplicitfloat {
  call void @topal_x86_boot_domain_anchor_observe_v1(i64 %vector,i64 %frame,i64 %anchor)
  call void @topal_x86_boot_domain_fault_entry_v1(i64 %vector,i64 %frame)
  unreachable
}
