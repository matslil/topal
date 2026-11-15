; TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-ADOPTION-001. Closed initial constructor
; only: retained entry supplies table provenance and memory-attribute lifetime.
; No returned phase, invocation writer or later-current-context lookup.
@topal_x86_returned_phase_storage_v1 = external global [32 x i64]

define internal void @p.r.observe(i64 %stage) nounwind noinline noredzone noimplicitfloat {
  call void asm sideeffect "","~{memory},~{dirflag},~{fpsr},~{flags}"()
  ret void
}
define internal void @p.r.check(i1 %ok) nounwind noinline noredzone noimplicitfloat {
  br i1 %ok,label %done,label %stop
stop:
  call void @p.r.observe(i64 3)
  call void @p.park()
  unreachable
done:
  ret void
}
define internal void @p.r.controls() nounwind noinline noredzone noimplicitfloat {
  %cr0 = call i64 @p.cr0()
  %cr3 = call i64 @p.cr3()
  %cr4 = call i64 @p.cr4()
  %efer = call i64 @p.msr(i32 -1073741696)
  %flags = call i64 asm sideeffect "pushfq; popq $0","={ax},~{memory},~{dirflag},~{fpsr},~{flags}"()
  %critical = and i64 %flags,1792
  %a = icmp eq i64 %cr0,2147483665
  %b = icmp eq i64 %cr3,1052672
  %c = icmp eq i64 %cr4,32
  %d = icmp eq i64 %efer,1280
  %e = icmp eq i64 %critical,0
  %ab = and i1 %a,%b
  %cd = and i1 %c,%d
  %abcd = and i1 %ab,%cd
  %ok = and i1 %abcd,%e
  call void @p.r.check(i1 %ok)
  ret void
}
define internal void @p.r.view(i64 %base,i64 %bytes) nounwind noinline noredzone noimplicitfloat {
  %end = add i64 %base,%bytes
  %positive = icmp ugt i64 %end,%base
  %high = icmp ule i64 %end,1073741824
  %a = and i1 %positive,%high
  call void @p.r.check(i1 %a)
  ; The actual CR3 and retained entry contract precede these table reads.
  call void asm sideeffect "lfence","~{memory},~{dirflag},~{fpsr},~{flags}"()
  %l4 = call i64 @p.read(i64 1052672)
  %l3 = call i64 @p.read(i64 1056768)
  %l4n = and i64 %l4,-33
  %l3n = and i64 %l3,-33
  %l4ok = icmp eq i64 %l4n,1056771
  %l3ok = icmp eq i64 %l3n,1060867
  %levels = and i1 %l4ok,%l3ok
  call void @p.r.check(i1 %levels)
  %first = lshr i64 %base,21
  %last_byte = sub i64 %end,1
  %last = lshr i64 %last_byte,21
  br label %leaves
leaves:
  %i = phi i64 [%first,%0],[%next,%leaves]
  %offset = shl i64 %i,3
  %at = add i64 %offset,1060864
  %word = call i64 @p.read(i64 %at)
  %normal = and i64 %word,-97
  %physical = shl i64 %i,21
  %wanted = or i64 %physical,131
  %same = icmp eq i64 %normal,%wanted
  call void @p.r.check(i1 %same)
  %done = icmp eq i64 %i,%last
  %next = add i64 %i,1
  br i1 %done,label %finish,label %leaves
finish:
  call void asm sideeffect "lfence","~{memory},~{dirflag},~{fpsr},~{flags}"()
  ret void
}
define internal void @p.r.extent(i64 %base,i64 %end) nounwind noinline noredzone noimplicitfloat {
  %reservation = ptrtoint ptr @topal_x86_kernel_reservation_end_v1 to i64
  %low = icmp uge i64 %base,2097152
  %high = icmp ule i64 %end,%reservation
  %bits = and i64 %base,63
  %aligned = icmp eq i64 %bits,0
  %bounds = and i1 %low,%high
  %ok = and i1 %bounds,%aligned
  call void @p.r.check(i1 %ok)
{{MUTABLE_RANGES}}
  ret void
}
define internal void @p.r.ram(i64 %boot,i64 %base,i64 %end) nounwind noinline noredzone noimplicitfloat {
  %count_at = add i64 %boot,488
  %wide = call i64 @p.read(i64 %count_at)
  %count = and i64 %wide,255
  %positive = icmp ugt i64 %count,0
  %fits = icmp ule i64 %count,128
  %bounded = and i1 %positive,%fits
  call void @p.r.check(i1 %bounded)
  br label %claims
claims:
  %i = phi i64 [0,%0],[%next,%claim]
  %covered = phi i1 [false,%0],[%now_covered,%claim]
  %done = icmp eq i64 %i,%count
  br i1 %done,label %finish,label %claim
claim:
  %delta = mul i64 %i,20
  %offset = add i64 %delta,720
  %record = add i64 %boot,%offset
  %length_at = add i64 %record,8
  %kind_at = add i64 %record,16
  %start = call i64 @p.read(i64 %record)
  %length = call i64 @p.read(i64 %length_at)
  %kind_wide = call i64 @p.read(i64 %kind_at)
  %kind = and i64 %kind_wide,4294967295
  %limit = add i64 %start,%length
  %nowrap = icmp uge i64 %limit,%start
  call void @p.r.check(i1 %nowrap)
  %ram = icmp eq i64 %kind,1
  %left = icmp ule i64 %start,%base
  %right = icmp uge i64 %limit,%end
  %complete = and i1 %left,%right
  %available = and i1 %complete,%ram
  %now_covered = or i1 %covered,%available
  %before = icmp ult i64 %start,%end
  %after = icmp ult i64 %base,%limit
  %nonzero = icmp ne i64 %length,0
  %overlap0 = and i1 %before,%after
  %overlap = and i1 %overlap0,%nonzero
  %outside = xor i1 %overlap,true
  %allowed = or i1 %ram,%outside
  call void @p.r.check(i1 %allowed)
  %next = add i64 %i,1
  br label %claims
finish:
  call void @p.r.check(i1 %covered)
  ret void
}
define internal i64 @p.r.word(i64 %index) nounwind noinline noredzone noimplicitfloat {
  %at = getelementptr [32 x i64],ptr @topal_x86_returned_phase_storage_v1,i64 0,i64 %index
  %word = load atomic i64,ptr %at acquire,align 8
  ret i64 %word
}
define internal void @p.r.put(i64 %index,i64 %value) nounwind noinline noredzone noimplicitfloat {
  %at = getelementptr [32 x i64],ptr @topal_x86_returned_phase_storage_v1,i64 0,i64 %index
  store atomic i64 %value,ptr %at monotonic,align 8
  %actual = call i64 @p.r.word(i64 %index)
  %same = icmp eq i64 %actual,%value
  call void @p.r.check(i1 %same)
  ret void
}
define internal void @p.r.adopt() nounwind noinline noredzone noimplicitfloat {
  call void @p.r.observe(i64 0)
  call void @p.r.controls()
  %base = ptrtoint ptr @topal_x86_returned_phase_storage_v1 to i64
  %end = add i64 %base,256
  call void @p.r.view(i64 %base,i64 256)
  call void @p.r.extent(i64 %base,i64 %end)
  call void @p.r.view(i64 ptrtoint (ptr @topal_x86_image_boot_observation_v1 to i64),i64 1024)
  call void @p.r.view(i64 ptrtoint (ptr @topal_x86_boot_domain_failure_v1 to i64),i64 2048)
  %stack_base = ptrtoint ptr @topal_x86_participant_slots_v1 to i64
  %stack_end = add i64 %stack_base,8192
  %sp = call i64 @p.sp()
  %sp_low = icmp ugt i64 %sp,%stack_base
  %sp_high = icmp ult i64 %sp,%stack_end
  %stack = and i1 %sp_low,%sp_high
  call void @p.r.check(i1 %stack)
  %reservation = ptrtoint ptr @topal_x86_kernel_reservation_end_v1 to i64
  %bound_reservation = call i64 @p.boot(i64 19)
  %same_reservation = icmp eq i64 %bound_reservation,%reservation
  call void @p.r.check(i1 %same_reservation)
  %boot = call i64 @p.boot(i64 16)
  %boot_low = icmp uge i64 %boot,4096
  %boot_high = icmp ule i64 %boot,16773120
  %boot_bits = and i64 %boot,4095
  %boot_aligned = icmp eq i64 %boot_bits,0
  %boot_bounds = and i1 %boot_low,%boot_high
  %boot_ok = and i1 %boot_bounds,%boot_aligned
  call void @p.r.check(i1 %boot_ok)
  call void @p.r.view(i64 %boot,i64 4096)
  call void @p.r.ram(i64 %boot,i64 %base,i64 %end)
  %domain = call i64 @p.domain.get(i64 0)
  %epoch = call i64 @p.domain.get(i64 2)
  %members = call i64 @p.domain.get(i64 3)
  %ready = call i64 @p.domain.get(i64 4)
  %prepared = icmp eq i64 %domain,1
  %fresh_epoch = icmp eq i64 %epoch,1
  %complete_members = icmp eq i64 %members,2
  %not_started = icmp eq i64 %ready,0
  %a = and i1 %prepared,%fresh_epoch
  %b = and i1 %complete_members,%not_started
  %owned_domain = and i1 %a,%b
  call void @p.r.check(i1 %owned_domain)
  %resource = call i64 @p.boot(i64 17)
  %resource_end = call i64 @p.boot(i64 18)
  %excluded = icmp uge i64 %resource,%reservation
  %resource_positive = icmp ugt i64 %resource_end,%resource
  %resource_bound = icmp ule i64 %resource_end,1073741824
  %resource_a = and i1 %excluded,%resource_positive
  %resource_ok = and i1 %resource_a,%resource_bound
  call void @p.r.check(i1 %resource_ok)
  ; First record lookup follows independently established view/RAM/owner checks.
  call void @p.r.observe(i64 1)
  br label %initial
initial:
  %i = phi i64 [0,%0],[%next,%initial]
  %word = call i64 @p.r.word(i64 %i)
  %zero = icmp eq i64 %word,0
  call void @p.r.check(i1 %zero)
  %next = add i64 %i,1
  %done = icmp eq i64 %next,32
  br i1 %done,label %claim,label %initial
claim:
  %result = cmpxchg ptr @topal_x86_returned_phase_storage_v1,i64 0,i64 1 acq_rel acquire,align 8
  %won = extractvalue {i64,i1} %result,1
  call void @p.r.check(i1 %won)
{{HEADER_WRITES}}
  br label %reserved
reserved:
  %j = phi i64 [20,%claim],[%jn,%reserved]
  %unused = call i64 @p.r.word(i64 %j)
  %still_zero = icmp eq i64 %unused,0
  call void @p.r.check(i1 %still_zero)
  %jn = add i64 %j,1
  %last = icmp eq i64 %jn,32
  br i1 %last,label %publish,label %reserved
publish:
  store atomic i64 2,ptr @topal_x86_returned_phase_storage_v1 release,align 8
  %published = call i64 @p.r.word(i64 0)
  %adopted = icmp eq i64 %published,2
  call void @p.r.check(i1 %adopted)
  call void @p.r.observe(i64 2)
  ret void
}
