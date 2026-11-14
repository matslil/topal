; Bootstrap data stays within the CS-relative low page in real mode. The
; complete retained identity and full mailbox are checked again in high code.
define internal void @p.low_tables(i64 %low) nounwind noinline noredzone noimplicitfloat {
  br label %lookup
lookup:
  %i = phi i64 [0,%0],[%next,%lookup]
  %used = icmp ult i64 %i,2
  %id = call i64 @p.get(i64 %i,i64 3)
  %slot = call i64 @p.slot(i64 %i)
  %selected_id = select i1 %used,i64 %id,i64 4294967295
  %selected_slot = select i1 %used,i64 %slot,i64 0
  %id32 = trunc i64 %selected_id to i32
  %slot32 = trunc i64 %selected_slot to i32
  %delta = shl i64 %i,3
  %table = add i64 %low,256
  %id_a = add i64 %table,%delta
  %slot_a = add i64 %id_a,4
  %id_p = inttoptr i64 %id_a to ptr
  %slot_p = inttoptr i64 %slot_a to ptr
  store volatile i32 %id32,ptr %id_p,align 1
  store volatile i32 %slot32,ptr %slot_p,align 1
  %actual_id = load volatile i32,ptr %id_p,align 1
  %actual_slot = load volatile i32,ptr %slot_p,align 1
  %id_equal = icmp eq i32 %actual_id,%id32
  %slot_equal = icmp eq i32 %actual_slot,%slot32
  %same = and i1 %id_equal,%slot_equal
  call void @p.require(i1 %same,i64 94)
  %next = add i64 %i,1
  %done = icmp eq i64 %next,16
  br i1 %done,label %idt_setup,label %lookup
idt_setup:
  %segment = lshr i64 %low,4
  %seg_bits = shl i64 %segment,16
  %gate = or i64 %seg_bits,480
  %gate32 = trunc i64 %gate to i32
  %idt_base = add i64 %low,1024
  br label %idt
idt:
  %v = phi i64 [0,%idt_setup],[%vn,%idt]
  %offset = shl i64 %v,2
  %address = add i64 %idt_base,%offset
  %p = inttoptr i64 %address to ptr
  store volatile i32 %gate32,ptr %p,align 1
  %readback = load volatile i32,ptr %p,align 1
  %equal = icmp eq i32 %readback,%gate32
  call void @p.require(i1 %equal,i64 95)
  %vn = add i64 %v,1
  %all = icmp eq i64 %vn,256
  br i1 %all,label %end,label %idt
end:
  ret void
}
