@topal_x86_boot_processors_v1 = external global [128 x i64]
@topal_x86_kernel_reservation_end_v1 = external global i8

define internal void @p.expect(i64 %base,i64 %index,i64 %expected) nounwind noinline noredzone noimplicitfloat {
  %offset = shl i64 %index,3
  %address = add i64 %base,%offset
  %actual = call i64 @p.read(i64 %address)
  %same = icmp eq i64 %actual,%expected
  call void @p.require(i1 %same,i64 110)
  ret void
}
define internal void @p.zero(i64 %base,i64 %words) nounwind noinline noredzone noimplicitfloat {
  br label %loop
loop:
  %i = phi i64 [0,%0],[%next,%loop]
  call void @p.expect(i64 %base,i64 %i,i64 0)
  %next = add i64 %i,1
  %done = icmp eq i64 %next,%words
  br i1 %done,label %end,label %loop
end:
  ret void
}
define internal i64 @p.inputs() nounwind noinline noredzone noimplicitfloat {
  %boot = call i64 @p.boot(i64 16)
  %resource = call i64 @p.boot(i64 17)
  %resource_end = call i64 @p.boot(i64 18)
  %reservation = ptrtoint ptr @topal_x86_kernel_reservation_end_v1 to i64
  %root = ptrtoint ptr @topal_x86_participant_root_v1 to i64
  %slots = ptrtoint ptr @topal_x86_participant_slots_v1 to i64
  %support = ptrtoint ptr @topal_x86_participant_support_v1 to i64
  %startup = ptrtoint ptr @topal_x86_boot_startup_storage_v1 to i64
  %processors = ptrtoint ptr @topal_x86_boot_processors_v1 to i64
  call void @p.expect(i64 %processors,i64 11,i64 0)
  call void @p.expect(i64 %processors,i64 12,i64 2)
  call void @p.expect(i64 %processors,i64 13,i64 2)
  %actual_root = call i64 @p.cr3()
  %old_root = icmp eq i64 %actual_root,1052672
  call void @p.require(i1 %old_root,i64 111)
  %low = add i64 %boot,4096
  %boot_lo = icmp uge i64 %boot,4096
  %boot_hi = icmp ule i64 %boot,647168
  %mask = and i64 %boot,4095
  %aligned = icmp eq i64 %mask,0
  %bounds = and i1 %boot_lo,%boot_hi
  %valid = and i1 %bounds,%aligned
  call void @p.require(i1 %valid,i64 112)
  %e820a = add i64 %boot,488
  %e820p = inttoptr i64 %e820a to ptr
  %e820v = load volatile i8,ptr %e820p,align 1
  %e820 = zext i8 %e820v to i64
  %seg = load volatile i16,ptr inttoptr (i64 1038 to ptr),align 1
  %seg64 = zext i16 %seg to i64
  %ebda = shl i64 %seg64,4
  %cmda = add i64 %boot,552
  %cmdp = inttoptr i64 %cmda to ptr
  %cmdv = load volatile i32,ptr %cmdp,align 1
  %cmd = zext i32 %cmdv to i64
{{ENTRY_OWNER_FACTS}}
  %journal = ptrtoint ptr @topal_x86_entry_experiment_v1 to i64
  %journal_tail = add i64 %journal,8
  call void @p.zero(i64 %journal_tail,i64 127)
  br label %startup_page
startup_page:
  %n = phi i64 [0,%0],[%nn,%startup_page]
  %stride = mul i64 %n,{{ENTRY_STRIDE}}
  %word = add i64 %stride,{{ENTRY_SEED}}
  call void @p.expect(i64 %low,i64 %n,i64 %word)
  %nn = add i64 %n,1
  %page_done = icmp eq i64 %nn,512
  br i1 %page_done,label %tables,label %startup_page
tables:
  %t = phi i64 [0,%startup_page],[%tn,%tables]
  %delta = shl i64 %t,3
  %source0 = add i64 %delta,1052672
  %mmio = icmp uge i64 %t,1536
  %source1 = add i64 %delta,1064960
  %source = select i1 %mmio,i64 %source1,i64 %source0
  %original = call i64 @p.read(i64 %source)
  %pdpt = add i64 %root,4096
  %pd = add i64 %root,8192
  %mmio_pd = add i64 %root,12288
  %pdpt_entry = or i64 %pdpt,3
  %pd_entry = or i64 %pd,3
  %mmio_entry = or i64 %mmio_pd,3
  %at0 = icmp eq i64 %t,0
  %at512 = icmp eq i64 %t,512
  %at515 = icmp eq i64 %t,515
  %v0 = select i1 %at0,i64 %pdpt_entry,i64 %original
  %v1 = select i1 %at512,i64 %pd_entry,i64 %v0
  %expected = select i1 %at515,i64 %mmio_entry,i64 %v1
  %address = add i64 %root,%delta
  %actual = call i64 @p.read(i64 %address)
  %present_bit = and i64 %expected,1
  %present = icmp ne i64 %present_bit,0
  %allowed = select i1 %present,i64 -97,i64 -1
  %normalized = and i64 %actual,%allowed
  %reference = and i64 %expected,%allowed
  %same = icmp eq i64 %normalized,%reference
  call void @p.require(i1 %same,i64 113)
  %tn = add i64 %t,1
  %tables_done = icmp eq i64 %tn,2048
  br i1 %tables_done,label %members,label %tables
members:
  %slot = phi i64 [0,%tables],[%sn,%advance]
  %base = call i64 @p.slot(i64 %slot)
  %used = icmp ult i64 %slot,2
  br i1 %used,label %member,label %unused
unused:
  call void @p.zero(i64 %base,i64 4608)
  br label %advance
member:
  %record_offset = mul i64 %slot,32
  %record_start = add i64 %processors,256
  %record = add i64 %record_start,%record_offset
  %kind = call i64 @p.read(i64 %record)
  %uid_a = add i64 %record,8
  %uid = call i64 @p.read(i64 %uid_a)
  %apic_a = add i64 %record,16
  %apic = call i64 @p.read(i64 %apic_a)
  call void @p.expect(i64 %record,i64 3,i64 1)
  %mailbox = add i64 %base,8192
  %exceptions = add i64 %base,12288
{{ENTRY_MAILBOX_FACTS}}
  %tail = add i64 %mailbox,128
  call void @p.zero(i64 %tail,i64 496)
  call void @p.zero(i64 %exceptions,i64 3072)
  %bsp = icmp eq i64 %slot,0
  br i1 %bsp,label %advance,label %target_stack
target_stack:
  call void @p.zero(i64 %base,i64 1024)
  br label %advance
advance:
  %sn = add i64 %slot,1
  %slots_done = icmp eq i64 %sn,16
  br i1 %slots_done,label %end,label %members
end:
  ret i64 %low
}
