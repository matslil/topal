declare void @topal_x86_boot_domain_double_fault_probe_v1(ptr) noreturn

define internal void @p.df.prepare() nounwind noinline noredzone noimplicitfloat {
  ; Retain the original complete snapshot/zero contract before changing its view.
  call void @p.c.snapshot(i1 false)
  %base = add i64 ptrtoint (ptr @topal_x86_participant_slots_v1 to i64),73728
  call void @p.zero(i64 %base,i64 1024)
  br label %copy
copy:
  %i = phi i64 [0,%0],[%next,%copy]
  %offset = shl i64 %i,3
  %from = add i64 ptrtoint (ptr @topal_x86_participant_slots_v1 to i64),57344
  %source = add i64 %from,%offset
  %word = call i64 @p.read(i64 %source)
  %gp_lower = icmp eq i64 %i,26
  %mask = select i1 %gp_lower,i64 -140737488355329,i64 -1
  %value = and i64 %word,%mask
  %destination = add i64 %base,%offset
  call void @p.write(i64 %destination,i64 %value)
  %next = add i64 %i,1
  %done = icmp eq i64 %next,512
  br i1 %done,label %operand,label %copy
operand:
  %shifted = shl i64 %base,16
  %lower = or i64 %shifted,4095
  %upper = lshr i64 %base,48
  %lo_at = add i64 %base,4096
  %hi_at = add i64 %base,4104
  call void @p.write(i64 %lo_at,i64 %lower)
  call void @p.write(i64 %hi_at,i64 %upper)
  %valid = call i1 @p.df.check()
  call void @p.require(i1 %valid,i64 621)
  ret void
}
