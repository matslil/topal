; Private closed-entry component. Caller/retained interpretation prerequisites
; are independent of all phase values. Not yet linked by any image selection.
declare void @topal_x86_returned_entry_anchor_fault_v1()

; These two snapshot predicates read only caller-owned local arrays. Native
; capture and the retained-IST read happen in the separate entry below.
define internal i1 @e.snapshot(i64 %vector,i64 %frame,i64 %root,ptr %context) nounwind noinline noredzone noimplicitfloat {
{{CONTROL_CHECKS}}
  %wanted_frame = add i64 ptrtoint (ptr @topal_x86_participant_slots_v1 to i64),32712
  %vector_ok = icmp eq i64 %vector,6
  %frame_ok = icmp eq i64 %frame,%wanted_frame
  %bits = and i64 %root,4095
  %aligned = icmp eq i64 %bits,0
  %nonzero = icmp ne i64 %root,0
  %vf = and i1 %vector_ok,%frame_ok
  %root_ok = and i1 %aligned,%nonzero
  %geometry = and i1 %vf,%root_ok
  %ok = and i1 %controls,%geometry
  ret i1 %ok
}
define internal i1 @e.frame_snapshot(ptr %words) nounwind noinline noredzone noimplicitfloat {
{{FRAME_CHECKS}}
  ret i1 %frame_ok
}
define internal void @e.observe(i64 %stage,i64 %root) nounwind noinline noredzone noimplicitfloat {
  call void asm sideeffect "","r,r,~{memory},~{dirflag},~{fpsr},~{flags}"(i64 %stage,i64 %root)
  ret void
}
define internal void @e.owners(i64 %root,ptr %owners) nounwind noinline noredzone noimplicitfloat {
  %apic = call i64 @d.apic()
  %slot = call i64 @d.slot(i64 %apic)
  %bsp = icmp eq i64 %slot,0
  call void @v.require(i1 %bsp)
  %bindings = call i1 @d.context_bindings(i64 0)
  call void @v.require(i1 %bindings)
  %state = call i64 @d.local(ptr @topal_x86_frame_context_v1,i64 0)
  %issuer = call i64 @d.local(ptr @topal_x86_frame_context_v1,i64 1)
  %live = icmp eq i64 %state,1
  %identity = icmp eq i64 %issuer,1
  %allocator = and i1 %live,%identity
  call void @v.require(i1 %allocator)
{{OWNER_BINDINGS}}
  %owned = icmp eq i64 %owner0,%root
  call void @v.require(i1 %owned)
  ret void
}
define i1 @topal_x86_returned_entry_view_v1(i64 %vector,i64 %frame,i64 %root) nounwind noinline noredzone noimplicitfloat {
  %context = alloca [13 x i64],align 16
  %words = alloca [7 x i64],align 16
  %owners = alloca [5 x i64],align 16
  call void @d.capture(ptr %context)
  %scalar = call i1 @e.snapshot(i64 %vector,i64 %frame,i64 %root,ptr %context)
  br i1 %scalar,label %retained_frame,label %bad
retained_frame:
  call void @e.observe(i64 0,i64 %root)
  call void asm sideeffect "lfence","~{memory},~{dirflag},~{fpsr},~{flags}"()
  br label %copy
copy:
  %i = phi i64 [0,%retained_frame],[%next,%copy]
  %offset = shl i64 %i,3
  %at = add i64 %frame,%offset
  %word = call i64 @d.read(i64 %at)
  call void @d.local_put(ptr %words,i64 %i,i64 %word)
  %next = add i64 %i,1
  %complete = icmp eq i64 %next,7
  br i1 %complete,label %check_frame,label %copy
check_frame:
  %framed = call i1 @e.frame_snapshot(ptr %words)
  br i1 %framed,label %validate_owners,label %bad
validate_owners:
  call void @e.observe(i64 1,i64 %root)
  call void asm sideeffect "lfence","~{memory},~{dirflag},~{fpsr},~{flags}"()
  call void @e.owners(i64 %root,ptr %owners)
  call void @e.observe(i64 2,i64 %root)
  call void asm sideeffect "lfence","~{memory},~{dirflag},~{fpsr},~{flags}"()
  call void @v.tables(i64 %root)
  call void asm sideeffect "lfence","~{memory},~{dirflag},~{fpsr},~{flags}"()
  call void @e.observe(i64 3,i64 %root)
  ret i1 true
bad:
  ret i1 false
}
