; Closed private callback entry; not an arbitrary native/interrupt context API.
@topal_x86_returned_phase_storage_v1 = external global [32 x i64]
@topal_x86_kernel_reservation_end_v1 = external global i8
declare void @topal_x86_systems_static_image_process_enter()
declare ptr @llvm.returnaddress(i32 immarg)
{{DECLARATIONS}}

define internal void @v.observe(i64 %stage,i64 %kind) nounwind noinline noredzone noimplicitfloat {
  call void asm sideeffect "","r,r,~{memory},~{dirflag},~{fpsr},~{flags}"(i64 %stage,i64 %kind)
  ret void
}
define internal void @v.require(i1 %ok) nounwind noinline noredzone noimplicitfloat {
  br i1 %ok,label %done,label %bad
bad:
  call void @v.observe(i64 3,i64 255)
  call void @d.park()
  unreachable
done:
  ret void
}
define internal i64 @v.word(i64 %index) nounwind noinline noredzone noimplicitfloat {
  %at = getelementptr [32 x i64],ptr @topal_x86_returned_phase_storage_v1,i64 0,i64 %index
  %word = load atomic i64,ptr %at acquire,align 8
  ret i64 %word
}
define internal void @v.put(i64 %index,i64 %value) nounwind noinline noredzone noimplicitfloat {
  %at = getelementptr [32 x i64],ptr @topal_x86_returned_phase_storage_v1,i64 0,i64 %index
  store atomic i64 %value,ptr %at monotonic,align 8
  %actual = call i64 @v.word(i64 %index)
  %same = icmp eq i64 %actual,%value
  call void @v.require(i1 %same)
  ret void
}
define internal void @v.transition(i64 %before,i64 %after) nounwind noinline noredzone noimplicitfloat {
  %at = getelementptr [32 x i64],ptr @topal_x86_returned_phase_storage_v1,i64 0,i64 21
  %old = cmpxchg ptr %at,i64 %before,i64 %after acq_rel acquire,align 8
  %won = extractvalue {i64,i1} %old,1
  call void @v.require(i1 %won)
  ret void
}
define internal i64 @v.site(i64 %kind) nounwind noinline noredzone noimplicitfloat "no-jump-tables"="true" {
  switch i64 %kind,label %bad [{{SITE_CASES}}]
{{SITE_RETURNS}}
bad:
  call void @v.require(i1 false)
  unreachable
}
define internal void @v.tables(i64 %root) nounwind noinline noredzone noimplicitfloat {
  %pdpt = add i64 %root,4096
  %pd = add i64 %root,8192
  %mmio = add i64 %root,12288
  %l4 = or i64 %pdpt,7
  %l3 = or i64 %pd,7
  %l3m = or i64 %mmio,3
  br label %loop
loop:
  %i = phi i64 [0,%0],[%next,%loop]
  %c0 = icmp eq i64 %i,0
  %c1 = icmp eq i64 %i,512
  %c3 = icmp eq i64 %i,515
  %lo = icmp uge i64 %i,1024
  %hi = icmp ult i64 %i,1536
  %leaf = and i1 %lo,%hi
  %li = sub i64 %i,1024
  %physical = shl i64 %li,21
  %large = or i64 %physical,131
  %hpet = icmp eq i64 %i,2038
  %apic = icmp eq i64 %i,2039
  %w0 = select i1 %c0,i64 %l4,i64 0
  %w1 = select i1 %c1,i64 %l3,i64 %w0
  %w2 = select i1 %c3,i64 %l3m,i64 %w1
  %w3 = select i1 %leaf,i64 %large,i64 %w2
  %w4 = select i1 %hpet,i64 4273995931,i64 %w3
  %want = select i1 %apic,i64 4276093083,i64 %w4
  %offset = shl i64 %i,3
  %at = add i64 %root,%offset
  %actual = call i64 @d.read(i64 %at)
  %nonleaf = icmp ult i64 %i,1024
  %mask = select i1 %nonleaf,i64 -33,i64 -97
  %normal = and i64 %actual,%mask
  %zero = icmp eq i64 %want,0
  %compared = select i1 %zero,i64 %actual,i64 %normal
  %same = icmp eq i64 %compared,%want
  call void @v.require(i1 %same)
  %next = add i64 %i,1
  %done = icmp eq i64 %next,2560
  br i1 %done,label %end,label %loop
end:
  ret void
}
define internal void @v.view(i64 %kind,i64 %root,i64 %sp,ptr %owners) nounwind noinline noredzone noimplicitfloat {
  %context = alloca [13 x i64],align 16
  call void @d.capture(ptr %context)
  %cr0 = call i64 @d.local(ptr %context,i64 0)
  %cr3 = call i64 @d.local(ptr %context,i64 1)
  %cr4 = call i64 @d.local(ptr %context,i64 2)
  %efer = call i64 @d.local(ptr %context,i64 3)
  %begin = icmp eq i64 %kind,0
  %wanted0 = select i1 %begin,i64 2147483665,i64 2147549201
  %a = icmp eq i64 %cr0,%wanted0
  %b = icmp eq i64 %cr3,%root
  %c = icmp eq i64 %cr4,32
  %d = icmp eq i64 %efer,3328
  %ab = and i1 %a,%b
  %cd = and i1 %c,%d
  %mode = and i1 %ab,%cd
  call void @v.require(i1 %mode)
  %cs = call i64 @d.local(ptr %context,i64 9)
  %ss = call i64 @d.local(ptr %context,i64 10)
  %flags = call i64 @d.local(ptr %context,i64 11)
  %critical = and i64 %flags,1792
  %csok = icmp eq i64 %cs,16
  %ssok = icmp eq i64 %ss,24
  %fok = icmp eq i64 %critical,0
  %segments = and i1 %csok,%ssok
  %entry = and i1 %segments,%fok
  call void @v.require(i1 %entry)
  %g = call i64 @d.local(ptr %context,i64 4)
  %id = call i64 @d.local(ptr %context,i64 5)
  %tr = call i64 @d.local(ptr %context,i64 6)
  %gl = call i64 @d.local(ptr %context,i64 7)
  %il = call i64 @d.local(ptr %context,i64 8)
  %gok = icmp eq i64 %g,add (i64 ptrtoint (ptr @topal_x86_participant_slots_v1 to i64),i64 12288)
  %iok = icmp eq i64 %id,add (i64 ptrtoint (ptr @topal_x86_participant_slots_v1 to i64),i64 20480)
  %tok = icmp eq i64 %tr,48
  %glok = icmp eq i64 %gl,63
  %ilok = icmp eq i64 %il,4095
  %gi = and i1 %gok,%iok
  %tl = and i1 %tok,%glok
  %git = and i1 %gi,%tl
  %descriptors = and i1 %git,%ilok
  call void @v.require(i1 %descriptors)
  %low = icmp uge i64 %sp,{{STACK_MIN}}
  %high = icmp ule i64 %sp,{{STACK_END}}
  %bits = and i64 %sp,7
  %aligned = icmp eq i64 %bits,0
  %bounds = and i1 %low,%high
  %stack = and i1 %bounds,%aligned
  call void @v.require(i1 %stack)
  %apic = call i64 @d.apic()
  %slot = call i64 @d.slot(i64 %apic)
  %bsp = icmp eq i64 %slot,0
  call void @v.require(i1 %bsp)
  %state = call i64 @d.local(ptr @topal_x86_frame_context_v1,i64 0)
  %issuer = call i64 @d.local(ptr @topal_x86_frame_context_v1,i64 1)
  %live = icmp eq i64 %state,1
  %identity = icmp eq i64 %issuer,1
  %allocator = and i1 %live,%identity
  call void @v.require(i1 %allocator)
{{OWNER_BINDINGS}}
  %owned = icmp eq i64 %owner0,%root
  call void @v.require(i1 %owned)
  call void asm sideeffect "lfence","~{memory},~{dirflag},~{fpsr},~{flags}"()
  call void @v.tables(i64 %root)
  call void asm sideeffect "lfence","~{memory},~{dirflag},~{fpsr},~{flags}"()
  ret void
}
define internal void @v.header() nounwind noinline noredzone noimplicitfloat {
  %boot16 = call i64 @d.local(ptr @topal_x86_image_boot_observation_v1,i64 16)
  %boot17 = call i64 @d.local(ptr @topal_x86_image_boot_observation_v1,i64 17)
  %boot18 = call i64 @d.local(ptr @topal_x86_image_boot_observation_v1,i64 18)
{{HEADER_CHECKS}}
  %control = call i64 @d.load(i64 0)
  %epoch = call i64 @d.load(i64 2)
  %live = icmp eq i64 %control,1
  %fresh = icmp eq i64 %epoch,1
  %domain = and i1 %live,%fresh
  call void @v.require(i1 %domain)
  ret void
}
define internal void @v.quiescent(i64 %root,i64 %process) nounwind noinline noredzone noimplicitfloat {
  %ctx = getelementptr i8,ptr @topal_bootstrap_storage,i64 512
  br label %loop
loop:
  %i = phi i64 [0,%0],[%next,%loop]
  %state = icmp eq i64 %i,0
  %parent = icmp eq i64 %i,2
  %user = icmp eq i64 %i,3
  %phase = icmp eq i64 %i,13
  %w0 = select i1 %state,i64 2,i64 0
  %w1 = select i1 %parent,i64 %root,i64 %w0
  %w2 = select i1 %user,i64 %process,i64 %w1
  %want = select i1 %phase,i64 6,i64 %w2
  %actual = call i64 @d.local(ptr %ctx,i64 %i)
  %same = icmp eq i64 %actual,%want
  call void @v.require(i1 %same)
  %next = add i64 %i,1
  %done = icmp eq i64 %next,78
  br i1 %done,label %end,label %loop
end:
  ret void
}
define internal void @v.prepared() nounwind noinline noredzone noimplicitfloat {
  %ctx = getelementptr i8,ptr @topal_bootstrap_storage,i64 512
  %self = ptrtoint ptr %ctx to i64
  br label %loop
loop:
  %i = phi i64 [0,%0],[%next,%loop]
  %e0 = icmp eq i64 %i,21
  %e1 = icmp eq i64 %i,22
  %e2lo = icmp uge i64 %i,24
  %e2hi = icmp ule i64 %i,27
  %e2 = and i1 %e2lo,%e2hi
  %e01 = or i1 %e0,%e1
  %entropy = or i1 %e01,%e2
  %ready = icmp eq i64 %i,23
  %bound = icmp eq i64 %i,32
  %w0 = select i1 %ready,i64 1,i64 0
  %want = select i1 %bound,i64 %self,i64 %w0
  %actual = call i64 @d.local(ptr %ctx,i64 %i)
  %same = icmp eq i64 %actual,%want
  %permitted = or i1 %entropy,%same
  call void @v.require(i1 %permitted)
  %next = add i64 %i,1
  %done = icmp eq i64 %next,78
  br i1 %done,label %end,label %loop
end:
  ret void
}
define i64 @topal_x86_returned_phase_hook_v1(i64 %kind,i64 %root,i64 %sp,i64 %result) nounwind noinline noredzone noimplicitfloat "no-jump-tables"="true" {
  %owners = alloca [5 x i64],align 16
  %return = call ptr @llvm.returnaddress(i32 0)
  %site = ptrtoint ptr %return to i64
  %expected = call i64 @v.site(i64 %kind)
  %caller = icmp eq i64 %site,%expected
  call void @v.require(i1 %caller)
  call void @v.observe(i64 0,i64 %kind)
  call void @v.view(i64 %kind,i64 %root,i64 %sp,ptr %owners)
  call void @v.observe(i64 1,i64 %kind)
  call void @v.header()
  %phase = call i64 @v.word(i64 21)
  %sequence = call i64 @v.word(i64 22)
  %begin = icmp eq i64 %kind,0
  br i1 %begin,label %start,label %continuation
start:
  call void @v.prepared()
  %inactive = icmp eq i64 %phase,0
  %expired = icmp eq i64 %phase,5
  %closed = or i1 %inactive,%expired
  call void @v.require(i1 %closed)
  %room = icmp ult i64 %sequence,-1
  call void @v.require(i1 %room)
  %next_sequence = add i64 %sequence,1
  call void @v.transition(i64 %phase,i64 1)
  call void @v.put(i64 22,i64 %next_sequence)
  call void @v.put(i64 25,i64 ptrtoint (ptr @topal_x86_returned_process_return_v1 to i64))
  call void @v.put(i64 27,i64 %sp)
  call void @v.put(i64 28,i64 %root)
  call void @v.put(i64 31,i64 0)
  call void @v.observe(i64 2,i64 %kind)
  ret i64 %result
continuation:
  %issued = icmp ugt i64 %sequence,0
  call void @v.require(i1 %issued)
  %pc = call i64 @v.word(i64 25)
  %stack = call i64 @v.word(i64 27)
  %bound_root = call i64 @v.word(i64 28)
  %same_pc = icmp eq i64 %pc,ptrtoint (ptr @topal_x86_returned_process_return_v1 to i64)
  %same_root = icmp eq i64 %bound_root,%root
  %binding = and i1 %same_pc,%same_root
  call void @v.require(i1 %binding)
  %before_unwind = icmp ult i64 %kind,3
  %argument_sp = sub i64 %stack,104
  %wanted_sp = select i1 %before_unwind,i64 %argument_sp,i64 %stack
  %same_sp = icmp eq i64 %sp,%wanted_sp
  call void @v.require(i1 %same_sp)
  %process = call i64 @d.local(ptr %owners,i64 1)
  call void @v.quiescent(i64 %root,i64 %process)
  switch i64 %kind,label %bad [i64 1,label %returned i64 2,label %admitted i64 3,label %retired i64 4,label %expire i64 5,label %require_active]
returned:
  %ok = icmp eq i64 %result,1
  br i1 %ok,label %success,label %failed
success:
  call void @v.put(i64 31,i64 %result)
  call void @v.transition(i64 1,i64 2)
  br label %done
failed:
  call void @v.transition(i64 1,i64 5)
  br label %done
admitted:
  %admitted_result = icmp eq i64 %result,1
  call void @v.require(i1 %admitted_result)
  call void @v.transition(i64 2,i64 3)
  br label %done
retired:
  %stored_result = call i64 @v.word(i64 31)
  %one = icmp eq i64 %stored_result,1
  %retired_result = icmp eq i64 %result,1
  %complete = and i1 %one,%retired_result
  call void @v.require(i1 %complete)
  call void @v.transition(i64 3,i64 4)
  br label %done
expire:
  call void @v.transition(i64 4,i64 5)
  br label %done
require_active:
  %active = icmp eq i64 %phase,4
  call void @v.require(i1 %active)
  br label %done
done:
  call void @v.observe(i64 2,i64 %kind)
  ret i64 %result
bad:
  call void @v.require(i1 false)
  unreachable
}
