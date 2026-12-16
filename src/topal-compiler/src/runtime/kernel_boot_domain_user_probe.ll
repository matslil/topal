@topal_x86_frame_context_v1 = external global i8
@topal_x86_frame_registry_v1 = external global i8
@topal_x86_frame_table_v1 = external global i8
@topal_x86_frame_root_tokens_v1 = external global i8

define internal i64 @t.word(ptr %base,i64 %index) nounwind noinline noredzone noimplicitfloat {
  %at = getelementptr i64,ptr %base,i64 %index
  %value = load volatile i64,ptr %at,align 8
  ret i64 %value
}
define internal void @p.domain.owner_require(i1 %ok) nounwind noinline noredzone noimplicitfloat {
  call void @p.require(i1 %ok,i64 612)
  ret void
}
define internal i1 @p.domain.user_time(i64 %start,i64 %guard) nounwind noinline noredzone noimplicitfloat {
  %now = call i64 @p.counter()
  %ordered = icmp uge i64 %now,%start
  %elapsed = sub i64 %now,%start
  %short = icmp ult i64 %elapsed,10000000000
  %finite = icmp ult i64 %guard,100000000
  %a = and i1 %ordered,%short
  %valid = and i1 %a,%finite
  ret i1 %valid
}
define internal void @p.domain.user_wait() nounwind noinline noreturn noredzone noimplicitfloat {
  %start = call i64 @p.counter()
  br label %handoff
handoff:
  %n = phi i64 [0,%0],[%next,%pending]
  %within = call i1 @p.domain.user_time(i64 %start,i64 %n)
  call void @p.require(i1 %within,i64 613)
  %ready = call i64 @p.domain.get(i64 24)
  %published = icmp eq i64 %ready,1
  br i1 %published,label %owners,label %pending
pending:
  %next = add i64 %n,1
  call void asm sideeffect "pause","~{memory},~{dirflag},~{fpsr},~{flags}"()
  br label %handoff
owners:
  %root_token = getelementptr i8,ptr @topal_x86_frame_root_tokens_v1,i64 {{ROOT_TOKEN_OFFSET}}
  %stack_token = getelementptr i8,ptr @topal_x86_frame_root_tokens_v1,i64 {{STACK_TOKEN_OFFSET}}
  %root = call i64 @p.domain.owner(ptr %root_token,i64 5,i64 1)
  %stack = call i64 @p.domain.owner(ptr %stack_token,i64 2,i64 2)
  %published_root = call i64 @p.domain.get(i64 22)
  %published_stack = call i64 @p.domain.get(i64 23)
  %upper = add i64 %stack,4096
  %root_same = icmp eq i64 %root,%published_root
  %stack_same = icmp eq i64 %upper,%published_stack
  %same = and i1 %root_same,%stack_same
  call void @p.require(i1 %same,i64 614)
  %low_at = add i64 %root,20464
  %high_at = add i64 %root,20472
  %low = call i64 @p.read(i64 %low_at)
  %high = call i64 @p.read(i64 %high_at)
  %low_normal = and i64 %low,-97
  %high_normal = and i64 %high,-97
  %low_expected = or i64 %stack,-9223372036854775801
  %high_expected = or i64 %upper,-9223372036854775801
  %low_ok = icmp eq i64 %low_normal,%low_expected
  %high_ok = icmp eq i64 %high_normal,%high_expected
  %mapped = and i1 %low_ok,%high_ok
  call void @p.require(i1 %mapped,i64 615)
  %signal = inttoptr i64 %stack to ptr
  br label %user
user:
  %m = phi i64 [0,%owners],[%later,%again]
  %on_time = call i1 @p.domain.user_time(i64 %start,i64 %m)
  call void @p.require(i1 %on_time,i64 616)
  %value = load atomic i64,ptr %signal acquire,align 8
  %observed = icmp eq i64 %value,6075162663729843506
  br i1 %observed,label %fault,label %again
again:
  %later = add i64 %m,1
  call void asm sideeffect "pause","~{memory},~{dirflag},~{fpsr},~{flags}"()
  br label %user
fault:
  call void @topal_x86_boot_domain_kernel_probe_v1()
  unreachable
}
