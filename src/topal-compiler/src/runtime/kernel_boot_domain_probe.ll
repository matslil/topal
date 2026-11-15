; Explicit compiler-owned kernel probe. No application binary is patched.
@topal_x86_boot_domain_mode_v1 = constant i64 {{DOMAIN_MODE}},align 8

define internal i64 @p.domain.mode() nounwind noinline noredzone noimplicitfloat {
  %value = load volatile i64,ptr @topal_x86_boot_domain_mode_v1,align 8
  ret i64 %value
}
define internal void @p.domain.probe() nounwind noinline noredzone noimplicitfloat {
  %mode = call i64 @p.domain.mode()
  %kernel_fault = icmp eq i64 %mode,1
  %unknown_context = icmp eq i64 %mode,3
  %probe = or i1 %kernel_fault,%unknown_context
  br i1 %probe,label %start,label %done
start:
  call void @p.domain.put(i64 21,i64 1)
  %initial = call i64 @p.counter()
  br label %wait
wait:
  %n = phi i64 [0,%start],[%next,%wait]
  %now = call i64 @p.counter()
  %ordered = icmp uge i64 %now,%initial
  %elapsed = sub i64 %now,%initial
  %short = icmp ult i64 %elapsed,100000000
  %finite = icmp ult i64 %n,10000000
  %a = and i1 %ordered,%short
  %ok = and i1 %a,%finite
  call void @p.require(i1 %ok,i64 309)
  %next = add i64 %n,1
  call void asm sideeffect "pause","~{memory},~{dirflag},~{fpsr},~{flags}"()
  br label %wait
done:
  ret void
}
define internal void @p.domain.secondary() nounwind noinline noreturn noredzone noimplicitfloat {
  %mode = call i64 @p.domain.mode()
  %healthy = icmp eq i64 %mode,0
  br i1 %healthy,label %park,label %user_test
user_test:
  %userspace = icmp eq i64 %mode,2
  br i1 %userspace,label %user,label %start
user:
  call void @p.domain.user_wait()
  unreachable
start:
  %initial = call i64 @p.counter()
  br label %wait
wait:
  %n = phi i64 [0,%start],[%next,%again]
  %kick = call i64 @p.domain.get(i64 21)
  %ready = icmp eq i64 %kick,1
  br i1 %ready,label %fault,label %again
again:
  %now = call i64 @p.counter()
  %ordered = icmp uge i64 %now,%initial
  %elapsed = sub i64 %now,%initial
  %short = icmp ult i64 %elapsed,100000000
  %finite = icmp ult i64 %n,10000000
  %a = and i1 %ordered,%short
  %ok = and i1 %a,%finite
  call void @p.require(i1 %ok,i64 310)
  %next = add i64 %n,1
  call void asm sideeffect "pause","~{memory},~{dirflag},~{fpsr},~{flags}"()
  br label %wait
fault:
  %unqualified = icmp eq i64 %mode,3
  br i1 %unqualified,label %wrong_root,label %kernel_fault
wrong_root:
  call void @p.domain.unqualified_root()
  br label %kernel_fault
kernel_fault:
  call void @topal_x86_boot_domain_kernel_probe_v1()
  unreachable
park:
  call void @p.park()
  unreachable
}
; Compiler-owned negative test only: this valid retained bootstrap root is not
; the secondary participant's admitted root. It must not grant terminal entry.
define internal void @p.domain.unqualified_root() nounwind noinline noredzone noimplicitfloat {
  call void asm sideeffect "movq $0,%cr3","r,~{memory},~{dirflag},~{fpsr},~{flags}"(i64 1052672)
  ret void
}
define void @topal_x86_boot_domain_kernel_probe_v1() nounwind noinline noreturn noredzone noimplicitfloat {
  call void asm sideeffect "ud2","~{memory},~{dirflag},~{fpsr},~{flags}"()
  unreachable
}

define internal void @p.domain.user_wait() nounwind noinline noreturn noredzone noimplicitfloat {
  call void @p.fail(i64 611)
  unreachable
}
