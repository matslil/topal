; Static entry support only; no CPU-control writes, startup or root activation.
@topal_x86_participant_root_v1 = global [2048 x i64] zeroinitializer, align 4096
@topal_x86_participant_slots_v1 = global [73728 x i64] zeroinitializer, align 4096
@topal_x86_participant_support_v1 = global [32 x i64] zeroinitializer, align 8

define internal void @e.word(ptr %p,i64 %expected,i1 %save) nounwind noinline noredzone noimplicitfloat "disable-tail-calls"="true" {
  br i1 %save,label %write,label %read
write:
  store volatile i64 %expected,ptr %p,align 8
  br label %read
read:
  %actual = load volatile i64,ptr %p,align 8
  %same = icmp eq i64 %actual,%expected
  call void @k.image.require(i1 %same)
  ret void
}
define internal void @e.range(i64 %base,i64 %bytes) nounwind noinline noredzone noimplicitfloat "disable-tail-calls"="true" {
  %end = add i64 %base,%bytes
  %positive = icmp ugt i64 %end,%base
  %high = icmp uge i64 %base,2097152
  %reservation = ptrtoint ptr @topal_x86_kernel_reservation_end_v1 to i64
  %excluded = icmp ule i64 %end,%reservation
  %a = and i1 %positive,%high
  %bounded = and i1 %a,%excluded
  call void @k.image.require(i1 %bounded)
{{MUTABLE_RANGES}}
  %boot = call i64 @s.boot(i64 16)
  %count = call i64 @k.fw.u8(i64 %boot,i64 488)
  %nonempty = icmp ugt i64 %count,0
  %fits = icmp ule i64 %count,128
  %valid = and i1 %nonempty,%fits
  call void @k.image.require(i1 %valid)
  br label %claims
claims:
  %i = phi i64 [0,%0],[%next,%claim]
  %covered = phi i1 [false,%0],[%newcovered,%claim]
  %done = icmp eq i64 %i,%count
  br i1 %done,label %finish,label %claim
claim:
  %delta = mul i64 %i,20
  %offset = add i64 %delta,720
  %record = add i64 %boot,%offset
  %start = call i64 @k.fw.u64(i64 %record,i64 0)
  %length = call i64 @k.fw.u64(i64 %record,i64 8)
  %kind = call i64 @k.fw.u32(i64 %record,i64 16)
  %limit = add i64 %start,%length
  %nowrap = icmp uge i64 %limit,%start
  call void @k.image.require(i1 %nowrap)
  %ram = icmp eq i64 %kind,1
  %begins = icmp ule i64 %start,%base
  %ends = icmp uge i64 %limit,%end
  %contains = and i1 %begins,%ends
  %available = and i1 %ram,%contains
  %newcovered = or i1 %covered,%available
  %left = icmp ult i64 %start,%end
  %right = icmp ult i64 %base,%limit
  %nonzero = icmp ne i64 %length,0
  %overlap0 = and i1 %left,%right
  %overlap = and i1 %overlap0,%nonzero
  %outside = xor i1 %overlap,true
  %compatible = or i1 %ram,%outside
  call void @k.image.require(i1 %compatible)
  %next = add i64 %i,1
  br label %claims
finish:
  call void @k.image.require(i1 %covered)
  ret void
}
define internal void @e.support(i1 %save) nounwind noinline noredzone noimplicitfloat "disable-tail-calls"="true" {
  %phase = load volatile i64,ptr @topal_x86_participant_support_v1,align 8
  %wanted = select i1 %save,i64 0,i64 1
  %ordered = icmp eq i64 %phase,%wanted
  call void @k.image.require(i1 %ordered)
  %countp = getelementptr [128 x i64],ptr @topal_x86_boot_processors_v1,i64 0,i64 12
  %enabledp = getelementptr [128 x i64],ptr @topal_x86_boot_processors_v1,i64 0,i64 13
  %bspp = getelementptr [128 x i64],ptr @topal_x86_boot_processors_v1,i64 0,i64 11
  %count = load volatile i64,ptr %countp,align 8
  %enabled = load volatile i64,ptr %enabledp,align 8
  %bsp = load volatile i64,ptr %bspp,align 8
  %nonempty = icmp ugt i64 %count,0
  %fits = icmp ule i64 %count,16
  %all_enabled = icmp eq i64 %count,%enabled
  %a = and i1 %nonempty,%fits
  %membership = and i1 %a,%all_enabled
  call void @k.image.require(i1 %membership)
  %root = ptrtoint ptr @topal_x86_participant_root_v1 to i64
  %slots = ptrtoint ptr @topal_x86_participant_slots_v1 to i64
  %journal = ptrtoint ptr @topal_x86_participant_support_v1 to i64
  %rootend = add i64 %root,16384
  %slotsend = add i64 %slots,589824
  %journalend = add i64 %journal,256
  %maskroot = and i64 %root,4095
  %maskslots = and i64 %slots,4095
  %alignment = or i64 %maskroot,%maskslots
  %aligned = icmp eq i64 %alignment,0
  call void @k.image.require(i1 %aligned)
  call void @e.range(i64 %root,i64 16384)
  call void @e.range(i64 %slots,i64 589824)
  call void @e.range(i64 %journal,i64 256)
  %left = icmp ule i64 %rootend,%slots
  %right = icmp ule i64 %slotsend,%root
  %separate = or i1 %left,%right
  %jrleft = icmp ule i64 %journalend,%root
  %jrright = icmp ule i64 %rootend,%journal
  %jr = or i1 %jrleft,%jrright
  %jsleft = icmp ule i64 %journalend,%slots
  %jsright = icmp ule i64 %slotsend,%journal
  %js = or i1 %jsleft,%jsright
  %j = and i1 %jr,%js
  %disjoint = and i1 %separate,%j
  call void @k.image.require(i1 %disjoint)
  %active = call i64 @k.image.active_root()
  %before = icmp ult i64 %active,%root
  %after = icmp uge i64 %active,%rootend
  %inactive_root = or i1 %before,%after
  %not_slot1 = icmp ult i64 %active,%slots
  %not_slot2 = icmp uge i64 %active,%slotsend
  %not_slot = or i1 %not_slot1,%not_slot2
  %inactive = and i1 %inactive_root,%not_slot
  call void @k.image.require(i1 %inactive)
  call void @k.boot.tables()
  br i1 %save,label %zero,label %facts
zero:
  call void @k.image.verify_zero(i64 %root,i64 2048)
  call void @k.image.verify_zero(i64 %slots,i64 73728)
  call void @k.image.verify_zero(i64 %journal,i64 32)
  br label %facts
facts:
  %boot = call i64 @s.boot(i64 16)
  %reservation = ptrtoint ptr @topal_x86_kernel_reservation_end_v1 to i64
  %resource = call i64 @s.boot(i64 17)
  %resource_end = call i64 @s.boot(i64 18)
{{OWNER_FACTS}}
  %pdpt = add i64 %root,4096
  %pd = add i64 %root,8192
  %mmio = add i64 %root,12288
  %pdptentry = or i64 %pdpt,3
  %pdentry = or i64 %pd,3
  %mmioentry = or i64 %mmio,3
  br label %tables
tables:
  %i = phi i64 [0,%facts],[%next,%tables]
  %reference = getelementptr [2048 x i64],ptr @k.boot.table_words,i64 0,i64 %i
  %original = load i64,ptr %reference,align 8
  %pml4 = icmp eq i64 %i,0
  %low = icmp eq i64 %i,512
  %high = icmp eq i64 %i,515
  %v0 = select i1 %pml4,i64 %pdptentry,i64 %original
  %v1 = select i1 %low,i64 %pdentry,i64 %v0
  %value = select i1 %high,i64 %mmioentry,i64 %v1
  %pointer = getelementptr [2048 x i64],ptr @topal_x86_participant_root_v1,i64 0,i64 %i
  call void @e.word(ptr %pointer,i64 %value,i1 %save)
  %next = add i64 %i,1
  %done = icmp eq i64 %next,2048
  br i1 %done,label %slots_loop,label %tables
slots_loop:
  %slot = phi i64 [0,%tables],[%nextslot,%advance]
  %delta = mul i64 %slot,36864
  %slotbase = add i64 %slots,%delta
  %mailbox = add i64 %slotbase,8192
  %exceptions = add i64 %slotbase,12288
  %used = icmp ult i64 %slot,%count
  br i1 %used,label %member,label %unused
unused:
  call void @k.image.verify_zero(i64 %slotbase,i64 4608)
  br label %advance
member:
  %four = shl i64 %slot,2
  %index = add i64 %four,32
  %record = getelementptr [128 x i64],ptr @topal_x86_boot_processors_v1,i64 0,i64 %index
  %uidp = getelementptr i64,ptr %record,i64 1
  %apicp = getelementptr i64,ptr %record,i64 2
  %flagsp = getelementptr i64,ptr %record,i64 3
  %kind = load volatile i64,ptr %record,align 8
  %uid = load volatile i64,ptr %uidp,align 8
  %apic = load volatile i64,ptr %apicp,align 8
  %flags = load volatile i64,ptr %flagsp,align 8
  %online = icmp eq i64 %flags,1
  call void @k.image.require(i1 %online)
  %mb = inttoptr i64 %mailbox to ptr
{{MAILBOX_FACTS}}
  call void @k.image.verify_zero(i64 %slotbase,i64 1024)
  %tail = add i64 %mailbox,128
  call void @k.image.verify_zero(i64 %tail,i64 496)
  call void @k.image.verify_zero(i64 %exceptions,i64 3072)
  br label %advance
advance:
  %nextslot = add i64 %slot,1
  %complete = icmp eq i64 %nextslot,16
  br i1 %complete,label %finish,label %slots_loop
finish:
  %completed = select i1 %save,i64 1,i64 2
  store volatile i64 %completed,ptr @topal_x86_participant_support_v1,align 8
  ret void
}
