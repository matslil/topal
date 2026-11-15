; Phase state never supplies the view for reading itself.
define internal void @r.observe(i64 %stage,i64 %root,i64 %value) nounwind noinline noredzone noimplicitfloat {
  call void asm sideeffect "","r,r,r,~{memory},~{dirflag},~{fpsr},~{flags}"(i64 %stage,i64 %root,i64 %value)
  ret void
}
define internal i1 @r.bindings(i64 %root,i64 %frame) nounwind noinline noredzone noimplicitfloat {
  %owners = alloca [5 x i64],align 16
  call void @v.header()
  call void @e.owners(i64 %root,ptr %owners)
  %process = call i64 @d.local(ptr %owners,i64 1)
  call void @v.quiescent(i64 %root,i64 %process)
  %phase = call i64 @v.word(i64 21)
  %sequence = call i64 @v.word(i64 22)
  %pc = call i64 @v.word(i64 25)
  %stack = call i64 @v.word(i64 27)
  %bound_root = call i64 @v.word(i64 28)
  %result = call i64 @v.word(i64 31)
  %sp_at = add i64 %frame,40
  %saved_sp = call i64 @d.read(i64 %sp_at)
  %active = icmp eq i64 %phase,4
  %invocation = icmp eq i64 %sequence,1
  %caller = icmp eq i64 %pc,ptrtoint (ptr @topal_x86_returned_process_return_v1 to i64)
  %end = icmp eq i64 %stack,{{STACK_END}}
  %retired = icmp eq i64 %saved_sp,%stack
  %same_root = icmp eq i64 %bound_root,%root
  %success = icmp eq i64 %result,1
  %a = and i1 %active,%invocation
  %b = and i1 %caller,%end
  %c = and i1 %retired,%same_root
  %ab = and i1 %a,%b
  %cd = and i1 %c,%success
  %all = and i1 %ab,%cd
  ret i1 %all
}
define i1 @topal_x86_returned_phase_select_v1(i64 %vector,i64 %frame,i64 %root) nounwind noinline noredzone noimplicitfloat {
  %view = call i1 @topal_x86_returned_entry_view_v1(i64 %vector,i64 %frame,i64 %root)
  br i1 %view,label %binding,label %bad
binding:
  call void @r.observe(i64 0,i64 %root,i64 0)
  %bound = call i1 @r.bindings(i64 %root,i64 %frame)
  br i1 %bound,label %select,label %bad
select:
  call void @r.observe(i64 1,i64 %root,i64 4)
  %at = getelementptr [32 x i64],ptr @topal_x86_returned_phase_storage_v1,i64 0,i64 21
  %old = cmpxchg ptr %at,i64 4,i64 6 acq_rel acquire,align 8
  %won = extractvalue {i64,i1} %old,1
  br i1 %won,label %selected,label %bad
selected:
  call void @r.observe(i64 2,i64 %root,i64 6)
  ret i1 true
bad:
  call void @r.observe(i64 3,i64 %root,i64 0)
  ret i1 false
}
