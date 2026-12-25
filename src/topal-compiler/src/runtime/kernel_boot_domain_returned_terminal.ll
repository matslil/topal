; Private component only. Image activation requires the complete native matrix.
define internal void @t.observe(i64 %stage,i64 %root) nounwind noinline noredzone noimplicitfloat {
  call void asm sideeffect "","r,r,~{memory},~{dirflag},~{fpsr},~{flags}"(i64 %stage,i64 %root)
  ret void
}
define internal i1 @t.context(i64 %vector,i64 %frame,i64 %root,ptr %out) nounwind noinline noredzone noimplicitfloat {
  %view = call i1 @topal_x86_returned_entry_view_v1(i64 %vector,i64 %frame,i64 %root)
  br i1 %view,label %binding,label %bad
binding:
  %bound = call i1 @t.bindings(i64 %root,i64 %frame)
  br i1 %bound,label %capture,label %bad
capture:
  call void @d.capture(ptr %out)
  %current = call i1 @e.snapshot(i64 %vector,i64 %frame,i64 %root,ptr %out)
  br i1 %current,label %admit,label %bad
admit:
  call void @d.local_put(ptr %out,i64 12,i64 5)
  ret i1 true
bad:
  ret i1 false
}
define void @topal_x86_returned_terminal_entry_v1(i64 %vector,i64 %frame,i64 %root) nounwind noinline noreturn noredzone noimplicitfloat {
  %context = alloca [13 x i64],align 16
  %selected = call i1 @topal_x86_returned_phase_select_v1(i64 %vector,i64 %frame,i64 %root)
  br i1 %selected,label %local,label %existing
existing:
  call void @topal_x86_boot_domain_fault_entry_v1(i64 %vector,i64 %frame)
  unreachable
local:
  call void @t.observe(i64 0,i64 %root)
  %cache = call i1 @d.cache_ready()
  br i1 %cache,label %identity,label %rejected
identity:
  %apic = call i64 @d.apic()
  %slot = call i64 @d.slot(i64 %apic)
  %bsp = icmp eq i64 %slot,0
  br i1 %bsp,label %route,label %rejected
route:
  %ready = call i1 @d.route_ready(i64 0)
  br i1 %ready,label %frame_check,label %rejected
frame_check:
  %valid = call i1 @d.frame(i64 0,i64 %vector,i64 %frame)
  br i1 %valid,label %current,label %rejected
current:
  %admitted = call i1 @t.context(i64 %vector,i64 %frame,i64 %root,ptr %context)
  br i1 %admitted,label %record,label %rejected
record:
  call void @t.observe(i64 1,i64 %root)
  %reason = add i64 %vector,4096
  %first = call i64 @d.poison(i64 0,i64 %reason)
  call void @d.record(i64 0,i64 %vector,i64 %frame,i64 %first,ptr %context)
  call void @topal_x86_boot_domain_observe_v1(i64 2,i64 0)
  call void @t.observe(i64 2,i64 %root)
  %ack = call i64 @d.or(i64 7,i64 1)
  call void @topal_x86_boot_domain_observe_v1(i64 3,i64 0)
  call void @t.observe(i64 3,i64 %root)
  call void @d.notify_and_wait(i64 0)
  br label %stop
rejected:
  call void @topal_x86_boot_domain_context_rejected_v1(i64 0,i64 %vector,i64 %frame)
  br label %stop
stop:
  call void @d.park()
  unreachable
}
