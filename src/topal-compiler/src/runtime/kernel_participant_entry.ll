; Private terminal component. Public source initialization remains refused.
@topal_x86_participant_root_v1 = external global [2048 x i64]
@topal_x86_participant_slots_v1 = external global [73728 x i64]
@topal_x86_participant_support_v1 = external global [32 x i64]
@topal_x86_boot_startup_storage_v1 = external global [32 x i64]
@topal_x86_image_boot_observation_v1 = external global [128 x i64]
@topal_x86_entry_experiment_v1 = external global [128 x i64]
@topal_x86_participant_trampoline_template_v1 = constant [2048 x i8] c"{{TRAMPOLINE_BYTES}}",align 16
@topal_x86_entry_experiment_mode_v1 = constant i64 {{ENTRY_MODE}},align 8

define internal i64 @p.mode() nounwind noinline noredzone noimplicitfloat {
  %mode = load volatile i64,ptr @topal_x86_entry_experiment_mode_v1,align 8
  ret i64 %mode
}

define internal i64 @p.j(i64 %n) nounwind noinline noredzone noimplicitfloat {
  %p = getelementptr [128 x i64],ptr @topal_x86_entry_experiment_v1,i64 0,i64 %n
  %v = load atomic i64,ptr %p acquire,align 8
  ret i64 %v
}
define internal void @p.put(i64 %n,i64 %v) nounwind noinline noredzone noimplicitfloat {
  %p = getelementptr [128 x i64],ptr @topal_x86_entry_experiment_v1,i64 0,i64 %n
  store atomic i64 %v,ptr %p release,align 8
  ret void
}
define internal i64 @p.boot(i64 %n) nounwind noinline noredzone noimplicitfloat {
  %p = getelementptr [128 x i64],ptr @topal_x86_image_boot_observation_v1,i64 0,i64 %n
  %v = load volatile i64,ptr %p,align 8
  ret i64 %v
}
define internal i64 @p.read(i64 %a) nounwind noinline noredzone noimplicitfloat {
  %p = inttoptr i64 %a to ptr
  %v = load volatile i64,ptr %p,align 1
  ret i64 %v
}
define internal void @p.write(i64 %a,i64 %v) nounwind noinline noredzone noimplicitfloat {
  %p = inttoptr i64 %a to ptr
  store volatile i64 %v,ptr %p,align 1
  ret void
}
define internal {i32,i32,i32,i32} @p.cpuid(i32 %leaf) nounwind noinline noredzone noimplicitfloat {
  %r = call {i32,i32,i32,i32} asm sideeffect "cpuid","={ax},={bx},={cx},={dx},0,2,~{dirflag},~{fpsr},~{flags}"(i32 %leaf,i32 0)
  ret {i32,i32,i32,i32} %r
}
define internal i64 @p.msr(i32 %n) nounwind noinline noredzone noimplicitfloat {
  %r = call {i32,i32} asm sideeffect "rdmsr","={ax},={dx},{cx},~{dirflag},~{fpsr},~{flags}"(i32 %n)
  %lo = extractvalue {i32,i32} %r,0
  %hi = extractvalue {i32,i32} %r,1
  %l = zext i32 %lo to i64
  %h = zext i32 %hi to i64
  %s = shl i64 %h,32
  %v = or i64 %l,%s
  ret i64 %v
}
define internal void @p.wmsr(i32 %n,i64 %v) nounwind noinline noredzone noimplicitfloat {
  %lo = trunc i64 %v to i32
  %s = lshr i64 %v,32
  %hi = trunc i64 %s to i32
  call void asm sideeffect "wrmsr","{cx},{ax},{dx},~{memory},~{dirflag},~{fpsr},~{flags}"(i32 %n,i32 %lo,i32 %hi)
  ret void
}
define internal i64 @p.cr0() nounwind noinline noredzone noimplicitfloat {
  %v = call i64 asm sideeffect "movq %cr0,$0","=r,~{dirflag},~{fpsr},~{flags}"()
  ret i64 %v
}
define internal i64 @p.cr3() nounwind noinline noredzone noimplicitfloat {
  %v = call i64 asm sideeffect "movq %cr3,$0","=r,~{dirflag},~{fpsr},~{flags}"()
  ret i64 %v
}
define internal i64 @p.cr4() nounwind noinline noredzone noimplicitfloat {
  %v = call i64 asm sideeffect "movq %cr4,$0","=r,~{dirflag},~{fpsr},~{flags}"()
  ret i64 %v
}
define internal void @p.wcr0(i64 %v) nounwind noinline noredzone noimplicitfloat {
  call void asm sideeffect "movq $0,%cr0","r,~{memory},~{dirflag},~{fpsr},~{flags}"(i64 %v)
  ret void
}
define internal i64 @p.sp() nounwind noinline noredzone noimplicitfloat {
  %v = call i64 asm sideeffect "movq %rsp,$0","=r,~{dirflag},~{fpsr},~{flags}"()
  ret i64 %v
}
define void @topal_x86_entry_experiment_observe_v1(i64 %kind,i64 %slot) nounwind noinline noredzone noimplicitfloat {
  call void asm sideeffect "","~{memory},~{dirflag},~{fpsr},~{flags}"()
  ret void
}
define internal void @p.park() nounwind noinline noreturn noredzone noimplicitfloat {
  br label %loop
loop:
  call void asm sideeffect "cli; hlt","~{memory},~{dirflag},~{fpsr},~{flags}"()
  br label %loop
}
define internal void @p.fail(i64 %reason) nounwind noinline noreturn noredzone noimplicitfloat {
  %p = getelementptr [128 x i64],ptr @topal_x86_entry_experiment_v1,i64 0,i64 1
  %old = cmpxchg ptr %p,i64 0,i64 %reason acq_rel acquire,align 8
  %poison = atomicrmw or ptr @topal_x86_entry_experiment_v1,i64 256 acq_rel,align 8
  call void @topal_x86_entry_experiment_observe_v1(i64 6,i64 -1)
  call void @p.park()
  unreachable
}
define internal void @p.require(i1 %ok,i64 %reason) nounwind noinline noredzone noimplicitfloat {
  br i1 %ok,label %done,label %bad
bad:
  call void @p.fail(i64 %reason)
  unreachable
done:
  ret void
}
define internal i64 @p.slot(i64 %i) nounwind noinline noredzone noimplicitfloat {
  %base = ptrtoint ptr @topal_x86_participant_slots_v1 to i64
  %delta = mul i64 %i,36864
  %v = add i64 %base,%delta
  ret i64 %v
}
define internal void @p.mb(i64 %slot,i64 %index,i64 %v) nounwind noinline noredzone noimplicitfloat {
  %base = call i64 @p.slot(i64 %slot)
  %delta = shl i64 %index,3
  %offset = add i64 %delta,8192
  %a = add i64 %base,%offset
  call void @p.write(i64 %a,i64 %v)
  ret void
}
define internal i64 @p.get(i64 %slot,i64 %index) nounwind noinline noredzone noimplicitfloat {
  %base = call i64 @p.slot(i64 %slot)
  %delta = shl i64 %index,3
  %offset = add i64 %delta,8192
  %a = add i64 %base,%offset
  %v = call i64 @p.read(i64 %a)
  ret i64 %v
}
define internal i1 @p.publish(i64 %slot,i64 %shift) nounwind noinline noredzone noimplicitfloat {
  %at = add i64 %slot,%shift
  %bit = shl i64 1,%at
  br label %loop
loop:
  %n = phi i64 [0,%0],[%next,%retry]
  %ctrl = load atomic i64,ptr @topal_x86_entry_experiment_v1 acquire,align 8
  %state = and i64 %ctrl,511
  %live = icmp eq i64 %state,2
  br i1 %live,label %attempt,label %failed
attempt:
  %duplicate = and i64 %ctrl,%bit
  %fresh = icmp eq i64 %duplicate,0
  call void @p.require(i1 %fresh,i64 31)
  %value = or i64 %ctrl,%bit
  %r = cmpxchg ptr @topal_x86_entry_experiment_v1,i64 %ctrl,i64 %value acq_rel acquire,align 8
  %ok = extractvalue {i64,i1} %r,1
  br i1 %ok,label %done,label %retry
retry:
  %next = add i64 %n,1
  %bounded = icmp ult i64 %next,1024
  call void @p.require(i1 %bounded,i64 32)
  br label %loop
done:
  ret i1 true
failed:
  ret i1 false
}
define internal i64 @p.counter() nounwind noinline noredzone noimplicitfloat {
  %v = call i64 @p.read(i64 4275044592)
  ret i64 %v
}
; A source-built negative fixture waits for the coordinator's real timeout.
; It then takes the ordinary publication path, whose CAS must reject poison.
define internal void @p.wait_failure() nounwind noinline noredzone noimplicitfloat {
  %start = call i64 @p.counter()
  br label %loop
loop:
  %n = phi i64 [0,%0],[%next,%again]
  %ctrl = call i64 @p.j(i64 0)
  %poison = and i64 %ctrl,256
  %failed = icmp ne i64 %poison,0
  br i1 %failed,label %end,label %again
again:
  %now = call i64 @p.counter()
  %elapsed = sub i64 %now,%start
  %short = icmp ult i64 %elapsed,200000000
  %next = add i64 %n,1
  %finite = icmp ult i64 %next,10000000
  %ok = and i1 %short,%finite
  call void @p.require(i1 %ok,i64 2002)
  br label %loop
end:
  ret void
}
define internal void @p.delay(i64 %ticks) nounwind noinline noredzone noimplicitfloat {
  %start = call i64 @p.counter()
  br label %loop
loop:
  %n = phi i64 [0,%0],[%next,%again]
  %now = call i64 @p.counter()
  %elapsed = sub i64 %now,%start
  %done = icmp uge i64 %elapsed,%ticks
  br i1 %done,label %end,label %again
again:
  %next = add i64 %n,1
  %bounded = icmp ult i64 %next,10000000
  call void @p.require(i1 %bounded,i64 40)
  call void asm sideeffect "pause","~{memory},~{dirflag},~{fpsr},~{flags}"()
  br label %loop
end:
  ret void
}
define internal void @p.icr(i64 %id,i64 %command) nounwind noinline noredzone noimplicitfloat {
  %hi = shl i64 %id,24
  %h = trunc i64 %hi to i32
  %c = trunc i64 %command to i32
  store volatile i32 %h,ptr inttoptr (i64 4276093712 to ptr),align 4
  store volatile i32 %c,ptr inttoptr (i64 4276093696 to ptr),align 4
  %start = call i64 @p.counter()
  br label %loop
loop:
  %n = phi i64 [0,%0],[%next,%again]
  %value = load volatile i32,ptr inttoptr (i64 4276093696 to ptr),align 4
  %busy = and i32 %value,4096
  %done = icmp eq i32 %busy,0
  br i1 %done,label %end,label %again
again:
  %now = call i64 @p.counter()
  %elapsed = sub i64 %now,%start
  %short = icmp ult i64 %elapsed,1000000
  %next = add i64 %n,1
  %bounded = icmp ult i64 %next,1000000
  %ok = and i1 %short,%bounded
  call void @p.require(i1 %ok,i64 41)
  br label %loop
end:
  ret void
}
define internal void @p.code(i64 %base) nounwind noinline noredzone noimplicitfloat {
  br label %copy
copy:
  %i = phi i64 [0,%0],[%next,%copy]
  %in = icmp ult i64 %i,2048
  %safe = and i64 %i,2047
  %p = getelementptr [2048 x i8],ptr @topal_x86_participant_trampoline_template_v1,i64 0,i64 %safe
  %byte = load i8,ptr %p,align 1
  %v = select i1 %in,i8 %byte,i8 0
  %a = add i64 %base,%i
  %out = inttoptr i64 %a to ptr
  store volatile i8 %v,ptr %out,align 1
  %next = add i64 %i,1
  %done = icmp eq i64 %next,4096
  br i1 %done,label %fixups,label %copy
fixups:
{{TRAMPOLINE_FIXUPS}}
  call void @p.low_tables(i64 %base)
  br label %verify
verify:
  %verify_i = phi i64 [0,%fixups],[%verify_next,%verify]
  %verify_in = icmp ult i64 %verify_i,2048
  %verify_safe = and i64 %verify_i,2047
  %verify_p = getelementptr [2048 x i8],ptr @topal_x86_participant_trampoline_template_v1,i64 0,i64 %verify_safe
  %verify_template = load i8,ptr %verify_p,align 1
  %verify_expected = select i1 %verify_in,i8 %verify_template,i8 0
  %verify_a = add i64 %base,%verify_i
  %verify_ptr = inttoptr i64 %verify_a to ptr
  %verify_actual = load volatile i8,ptr %verify_ptr,align 1
  %verify_equal = icmp eq i8 %verify_actual,%verify_expected
{{TRAMPOLINE_VERIFY_SKIP}}
  %verify_ok = or i1 %verify_equal,%fixup_byte
  call void @p.require(i1 %verify_ok,i64 93)
  %verify_next = add i64 %verify_i,1
  %verify_done = icmp eq i64 %verify_next,4096
  br i1 %verify_done,label %end,label %verify
end:
  ret void
}
define internal void @p.descriptors(i64 %slot,i64 %low) nounwind noinline noredzone noimplicitfloat {
  %base = call i64 @p.slot(i64 %slot)
  %ex = add i64 %base,12288
  %stack = add i64 %base,8192
  %tss = add i64 %ex,128
  %ist = add i64 %ex,24576
  call void @p.write(i64 %ex,i64 0)
  %g1 = add i64 %ex,8
  %g2 = add i64 %ex,16
  %g3 = add i64 %ex,24
  call void @p.write(i64 %g1,i64 {{GDT32}})
  call void @p.write(i64 %g2,i64 {{GDT64}})
  call void @p.write(i64 %g3,i64 {{GDTDATA}})
  %lowbase = and i64 %tss,16777215
  %lobits = shl i64 %lowbase,16
  %highbase = and i64 %tss,4278190080
  %hibits = shl i64 %highbase,32
  %both = or i64 %lobits,%hibits
  %desc = or i64 %both,150633093005415
  %g4 = add i64 %ex,32
  %g5 = add i64 %ex,40
  %upper = lshr i64 %tss,32
  call void @p.write(i64 %g4,i64 %desc)
  call void @p.write(i64 %g5,i64 %upper)
  %rsp = add i64 %tss,4
  %istp = add i64 %tss,36
  call void @p.write(i64 %rsp,i64 %stack)
  call void @p.write(i64 %istp,i64 %ist)
  %io = add i64 %tss,102
  %iop = inttoptr i64 %io to ptr
  store volatile i16 104,ptr %iop,align 1
  %realidt = add i64 %ex,1024
  %protectedidt = add i64 %ex,4096
  %longidt = add i64 %ex,8192
  %seg = lshr i64 %low,4
  %segbits = shl i64 %seg,16
  %realgate = or i64 %segbits,480
  %realword = trunc i64 %realgate to i32
  %fatal32 = add i64 %low,992
  %lo32 = and i64 %fatal32,65535
  %hi32 = and i64 %fatal32,4294901760
  %bits32 = shl i64 %hi32,32
  %offset32 = or i64 %lo32,%bits32
  %gate32 = or i64 %offset32,156130651668480
  %fault = ptrtoint ptr @topal_x86_entry_experiment_fault_v1 to i64
  %lo64 = and i64 %fault,65535
  %mid64 = and i64 %fault,4294901760
  %bits64 = shl i64 %mid64,32
  %offset64 = or i64 %lo64,%bits64
  %gate64 = or i64 %offset64,156134947160064
  %upper64 = lshr i64 %fault,32
  br label %vectors
vectors:
  %v = phi i64 [0,%0],[%next,%vectors]
  %d16 = shl i64 %v,2
  %d32 = shl i64 %v,3
  %d64 = shl i64 %v,4
  %a16 = add i64 %realidt,%d16
  %a32 = add i64 %protectedidt,%d32
  %a64 = add i64 %longidt,%d64
  %a64hi = add i64 %a64,8
  %p16 = inttoptr i64 %a16 to ptr
  store volatile i32 %realword,ptr %p16,align 1
  call void @p.write(i64 %a32,i64 %gate32)
  call void @p.write(i64 %a64,i64 %gate64)
  call void @p.write(i64 %a64hi,i64 %upper64)
  %next = add i64 %v,1
  %done = icmp eq i64 %next,256
  br i1 %done,label %pointers,label %vectors
pointers:
  %d64p = add i64 %ex,256
  %d64base = add i64 %d64p,2
  %d64ptr = inttoptr i64 %d64p to ptr
  store volatile i16 4095,ptr %d64ptr,align 1
  call void @p.write(i64 %d64base,i64 %longidt)
  %d32p = add i64 %ex,272
  %d32base = add i64 %d32p,2
  %d32ptr = inttoptr i64 %d32p to ptr
  %d32bp = inttoptr i64 %d32base to ptr
  %d32value = trunc i64 %protectedidt to i32
  store volatile i16 2047,ptr %d32ptr,align 1
  store volatile i32 %d32value,ptr %d32bp,align 1
  %d16p = add i64 %ex,288
  %d16base = add i64 %d16p,2
  %d16ptr = inttoptr i64 %d16p to ptr
  %d16bp = inttoptr i64 %d16base to ptr
  %d16value = trunc i64 %realidt to i32
  store volatile i16 1023,ptr %d16ptr,align 1
  store volatile i32 %d16value,ptr %d16bp,align 1
  %gd32 = add i64 %ex,304
  %gd32base = add i64 %gd32,2
  %gd32ptr = inttoptr i64 %gd32 to ptr
  %gd32bp = inttoptr i64 %gd32base to ptr
  %gd32value = trunc i64 %ex to i32
  store volatile i16 63,ptr %gd32ptr,align 1
  store volatile i32 %gd32value,ptr %gd32bp,align 1
  %gd64 = add i64 %ex,312
  %gd64base = add i64 %gd64,2
  %gd64ptr = inttoptr i64 %gd64 to ptr
  store volatile i16 63,ptr %gd64ptr,align 1
  call void @p.write(i64 %gd64base,i64 %ex)
  ret void
}
define internal void @p.caps(i64 %slot,i1 %save) nounwind noinline noredzone noimplicitfloat {
  %zero = call {i32,i32,i32,i32} @p.cpuid(i32 0)
  %b = extractvalue {i32,i32,i32,i32} %zero,1
  %c = extractvalue {i32,i32,i32,i32} %zero,2
  %d = extractvalue {i32,i32,i32,i32} %zero,3
  %vb = icmp eq i32 %b,1752462657
  %vc = icmp eq i32 %c,1145913699
  %vd = icmp eq i32 %d,1769238117
  %ab = and i1 %vb,%vc
  %vendor = and i1 %ab,%vd
  call void @p.require(i1 %vendor,i64 50)
  %b64 = zext i32 %b to i64
  %c64 = zext i32 %c to i64
  %d64 = zext i32 %d to i64
  %basic = call {i32,i32,i32,i32} @p.cpuid(i32 1)
  %eax = extractvalue {i32,i32,i32,i32} %basic,0
  %ebx = extractvalue {i32,i32,i32,i32} %basic,1
  %ecx = extractvalue {i32,i32,i32,i32} %basic,2
  %edx = extractvalue {i32,i32,i32,i32} %basic,3
  %needed = and i32 %edx,70248
  %features = icmp eq i32 %needed,70248
  call void @p.require(i1 %features,i64 51)
  %id32 = lshr i32 %ebx,24
  %id = zext i32 %id32 to i64
  %expected = call i64 @p.get(i64 %slot,i64 3)
  %identity = icmp eq i64 %id,%expected
  call void @p.require(i1 %identity,i64 52)
  %a64 = zext i32 %eax to i64
  %bb64 = zext i32 %ebx to i64
  %cc64 = zext i32 %ecx to i64
  %dd64 = zext i32 %edx to i64
  %extmax = call {i32,i32,i32,i32} @p.cpuid(i32 -2147483648)
  %max = extractvalue {i32,i32,i32,i32} %extmax,0
  %has = icmp uge i32 %max,-2147483647
  call void @p.require(i1 %has,i64 53)
  %ext = call {i32,i32,i32,i32} @p.cpuid(i32 -2147483647)
  %extra = extractvalue {i32,i32,i32,i32} %ext,3
  %mask = and i32 %extra,537919488
  %nx = icmp eq i32 %mask,537919488
  call void @p.require(i1 %nx,i64 54)
  %max64 = zext i32 %max to i64
  %extra64 = zext i32 %extra to i64
  %apic = call i64 @p.msr(i32 27)
  %expected_apic = icmp eq i64 %slot,0
  %wanted = select i1 %expected_apic,i64 4276095232,i64 4276094976
  %mode = icmp eq i64 %apic,%wanted
  call void @p.require(i1 %mode,i64 55)
  %controller = load volatile i32,ptr inttoptr (i64 4276092960 to ptr),align 4
  %controller_id = lshr i32 %controller,24
  %same = icmp eq i32 %controller_id,%id32
  call void @p.require(i1 %same,i64 56)
  br i1 %save,label %record,label %end
record:
  call void @p.mb(i64 %slot,i64 20,i64 %apic)
  call void @p.mb(i64 %slot,i64 21,i64 %b64)
  call void @p.mb(i64 %slot,i64 22,i64 %d64)
  call void @p.mb(i64 %slot,i64 23,i64 %c64)
  call void @p.mb(i64 %slot,i64 24,i64 %a64)
  call void @p.mb(i64 %slot,i64 25,i64 %bb64)
  call void @p.mb(i64 %slot,i64 26,i64 %cc64)
  call void @p.mb(i64 %slot,i64 27,i64 %dd64)
  call void @p.mb(i64 %slot,i64 28,i64 %max64)
  call void @p.mb(i64 %slot,i64 29,i64 %extra64)
  br label %end
end:
  ret void
}
define internal void @p.cache(i64 %slot) nounwind noinline noredzone noimplicitfloat {
  %cap = call i64 @p.msr(i32 254)
  %expected = call i64 @p.boot(i64 7)
  %same = icmp eq i64 %cap,%expected
  call void @p.require(i1 %same,i64 60)
  %count = and i64 %cap,255
  %fits = icmp ule i64 %count,16
  call void @p.require(i1 %fits,i64 61)
  call void @p.wmsr(i32 767,i64 0)
  br label %variables
variables:
  %i = phi i64 [0,%0],[%next,%variable]
  %done = icmp eq i64 %i,%count
  br i1 %done,label %fixed_test,label %variable
variable:
  %twice = shl i64 %i,1
  %index = add i64 %twice,64
  %index2 = add i64 %index,1
  %value = call i64 @p.boot(i64 %index)
  %value2 = call i64 @p.boot(i64 %index2)
  %msr = add i64 %twice,512
  %msr32 = trunc i64 %msr to i32
  %msrnext = add i32 %msr32,1
  call void @p.wmsr(i32 %msr32,i64 %value)
  call void @p.wmsr(i32 %msrnext,i64 %value2)
  %next = add i64 %i,1
  br label %variables
fixed_test:
  %supported = and i64 %cap,256
  %has = icmp ne i64 %supported,0
  br i1 %has,label %fixed,label %finish
fixed:
  %f = phi i64 [0,%fixed_test],[%fn,%fixed]
  %first = icmp eq i64 %f,0
  %second = icmp eq i64 %f,1
  %third = icmp eq i64 %f,2
  %remaining = add i64 %f,613
  %s0 = select i1 %first,i64 592,i64 %remaining
  %s1 = select i1 %second,i64 600,i64 %s0
  %selector = select i1 %third,i64 601,i64 %s1
  %sel32 = trunc i64 %selector to i32
  %bi = add i64 %f,40
  %fv = call i64 @p.boot(i64 %bi)
  call void @p.wmsr(i32 %sel32,i64 %fv)
  %fn = add i64 %f,1
  %all = icmp eq i64 %fn,11
  br i1 %all,label %finish,label %fixed
finish:
  %pat = call i64 @p.boot(i64 6)
  %def = call i64 @p.boot(i64 8)
  call void @p.wmsr(i32 631,i64 %pat)
  call void @p.wmsr(i32 767,i64 %def)
  call void asm sideeffect "wbinvd","~{memory},~{dirflag},~{fpsr},~{flags}"()
  %root = call i64 @p.cr3()
  call void asm sideeffect "movq $0,%cr3","r,~{memory},~{dirflag},~{fpsr},~{flags}"(i64 %root)
  %cr0 = call i64 @p.cr0()
  %cacheon = and i64 %cr0,-1610612737
  call void @p.wcr0(i64 %cacheon)
  ret void
}
; Read every locally supported memory-type register on each participant. The
; BSP's captured values are expectations, never substitutes for target reads.
define internal void @p.memory_snapshot(i64 %slot,i64 %cap) nounwind noinline noredzone noimplicitfloat {
  %count = and i64 %cap,255
  %fits = icmp ule i64 %count,16
  call void @p.require(i1 %fits,i64 73)
  br label %variables
variables:
  %i = phi i64 [0,%0],[%next,%variable]
  %done = icmp eq i64 %i,%count
  br i1 %done,label %fixed_test,label %variable
variable:
  %twice = shl i64 %i,1
  %index = add i64 %twice,64
  %index2 = add i64 %index,1
  %msr = add i64 %twice,512
  %msr32 = trunc i64 %msr to i32
  %msrnext = add i32 %msr32,1
  %actual = call i64 @p.msr(i32 %msr32)
  %actual2 = call i64 @p.msr(i32 %msrnext)
  call void @p.mb(i64 %slot,i64 %index,i64 %actual)
  call void @p.mb(i64 %slot,i64 %index2,i64 %actual2)
  %expected = call i64 @p.boot(i64 %index)
  %expected2 = call i64 @p.boot(i64 %index2)
  %same = icmp eq i64 %actual,%expected
  %same2 = icmp eq i64 %actual2,%expected2
  %both = and i1 %same,%same2
  call void @p.require(i1 %both,i64 74)
  %next = add i64 %i,1
  br label %variables
fixed_test:
  %supported = and i64 %cap,256
  %has = icmp ne i64 %supported,0
  br i1 %has,label %fixed,label %end
fixed:
  %f = phi i64 [0,%fixed_test],[%fn,%fixed]
  %first = icmp eq i64 %f,0
  %second = icmp eq i64 %f,1
  %third = icmp eq i64 %f,2
  %remaining = add i64 %f,613
  %s0 = select i1 %first,i64 592,i64 %remaining
  %s1 = select i1 %second,i64 600,i64 %s0
  %selector = select i1 %third,i64 601,i64 %s1
  %sel32 = trunc i64 %selector to i32
  %value = call i64 @p.msr(i32 %sel32)
  %mi = add i64 %f,48
  call void @p.mb(i64 %slot,i64 %mi,i64 %value)
  %bi = add i64 %f,40
  %wanted = call i64 @p.boot(i64 %bi)
  %equal = icmp eq i64 %value,%wanted
  call void @p.require(i1 %equal,i64 75)
  %fn = add i64 %f,1
  %all = icmp eq i64 %fn,11
  br i1 %all,label %end,label %fixed
end:
  ret void
}
define internal void @p.descriptor_snapshot(i64 %slot) nounwind noinline noredzone noimplicitfloat {
  %g = alloca [10 x i8],align 8
  %d = alloca [10 x i8],align 8
  call void asm sideeffect "sgdt ($0)","r,~{memory},~{dirflag},~{fpsr},~{flags}"(ptr %g)
  call void asm sideeffect "sidt ($0)","r,~{memory},~{dirflag},~{fpsr},~{flags}"(ptr %d)
  %tr = call i16 asm sideeffect "str $0","=r,~{dirflag},~{fpsr},~{flags}"()
  %ds = call i16 asm sideeffect "movw %ds,$0","=r,~{dirflag},~{fpsr},~{flags}"()
  %ss = call i16 asm sideeffect "movw %ss,$0","=r,~{dirflag},~{fpsr},~{flags}"()
  %gbp = getelementptr i8,ptr %g,i64 2
  %dbp = getelementptr i8,ptr %d,i64 2
  %gb = load volatile i64,ptr %gbp,align 1
  %db = load volatile i64,ptr %dbp,align 1
  %gl = load volatile i16,ptr %g,align 1
  %dl = load volatile i16,ptr %d,align 1
  %gl64 = zext i16 %gl to i64
  %dl64 = zext i16 %dl to i64
  %tr64 = zext i16 %tr to i64
  %ds64 = zext i16 %ds to i64
  %ss64 = zext i16 %ss to i64
  call void @p.mb(i64 %slot,i64 40,i64 %gb)
  call void @p.mb(i64 %slot,i64 41,i64 %gl64)
  call void @p.mb(i64 %slot,i64 42,i64 %db)
  call void @p.mb(i64 %slot,i64 43,i64 %dl64)
  call void @p.mb(i64 %slot,i64 44,i64 %tr64)
  call void @p.mb(i64 %slot,i64 45,i64 %ds64)
  call void @p.mb(i64 %slot,i64 46,i64 %ss64)
  %base = call i64 @p.slot(i64 %slot)
  %ex = add i64 %base,12288
  %idt = add i64 %ex,8192
  %same_g = icmp eq i64 %gb,%ex
  %same_d = icmp eq i64 %db,%idt
  %limit_g = icmp eq i16 %gl,63
  %limit_d = icmp eq i16 %dl,4095
  %task = icmp eq i16 %tr,32
  %data = icmp eq i16 %ds,24
  %stack = icmp eq i16 %ss,24
  %a = and i1 %same_g,%same_d
  %b = and i1 %limit_g,%limit_d
  %c = and i1 %task,%data
  %ab = and i1 %a,%b
  %cs = and i1 %c,%stack
  %all = and i1 %ab,%cs
  call void @p.require(i1 %all,i64 76)
  ret void
}
define internal void @p.snapshot(i64 %slot) nounwind noinline noredzone noimplicitfloat {
  %cr0 = call i64 @p.cr0()
  %cr3 = call i64 @p.cr3()
  %cr4 = call i64 @p.cr4()
  %efer = call i64 @p.msr(i32 -1073741696)
  %pat = call i64 @p.msr(i32 631)
  %cap = call i64 @p.msr(i32 254)
  %def = call i64 @p.msr(i32 767)
  %sp = call i64 @p.sp()
  %cs = call i16 asm sideeffect "movw %cs,$0","=r,~{dirflag},~{fpsr},~{flags}"()
  %cs64 = zext i16 %cs to i64
  %flags = call i64 asm sideeffect "pushfq; popq $0","=r,~{dirflag},~{fpsr},~{flags}"()
  call void @p.mb(i64 %slot,i64 30,i64 %cr0)
  call void @p.mb(i64 %slot,i64 31,i64 %cr3)
  call void @p.mb(i64 %slot,i64 32,i64 %cr4)
  call void @p.mb(i64 %slot,i64 33,i64 %efer)
  call void @p.mb(i64 %slot,i64 34,i64 %pat)
  call void @p.mb(i64 %slot,i64 35,i64 %cap)
  call void @p.mb(i64 %slot,i64 36,i64 %def)
  call void @p.mb(i64 %slot,i64 37,i64 %sp)
  call void @p.mb(i64 %slot,i64 38,i64 %cs64)
  call void @p.mb(i64 %slot,i64 39,i64 %flags)
  %base = call i64 @p.slot(i64 %slot)
  %top = add i64 %base,8192
  %above = icmp ugt i64 %sp,%base
  %below = icmp ult i64 %sp,%top
  %stack = and i1 %above,%below
  call void @p.require(i1 %stack,i64 70)
  %expected_root = ptrtoint ptr @topal_x86_participant_root_v1 to i64
  %bsp = icmp eq i64 %slot,0
  %wanted_root = select i1 %bsp,i64 1052672,i64 %expected_root
  %root_ok = icmp eq i64 %cr3,%wanted_root
  %zero = and i64 %flags,1792
  %masked = icmp eq i64 %zero,0
  %wp_ok = icmp eq i64 %cr0,2147549201
  %ef_ok = icmp eq i64 %efer,3328
  %c4 = icmp eq i64 %cr4,32
  %code = icmp eq i16 %cs,16
  %a = and i1 %root_ok,%masked
  %b = and i1 %wp_ok,%ef_ok
  %ab = and i1 %a,%b
  %controls = and i1 %ab,%c4
  %mode_ok = and i1 %controls,%code
  call void @p.require(i1 %mode_ok,i64 71)
  %p0 = call i64 @p.boot(i64 6)
  %c0 = call i64 @p.boot(i64 7)
  %d0 = call i64 @p.boot(i64 8)
  %p_ok = icmp eq i64 %pat,%p0
  %c_ok = icmp eq i64 %cap,%c0
  %d_ok = icmp eq i64 %def,%d0
  %pc = and i1 %p_ok,%c_ok
  %cache = and i1 %pc,%d_ok
  call void @p.require(i1 %cache,i64 72)
  call void @p.memory_snapshot(i64 %slot,i64 %cap)
  call void @p.descriptor_snapshot(i64 %slot)
  ret void
}
define void @topal_x86_boot_participant_target_v1(i64 %base,i64 %slot) nounwind noinline noreturn noredzone noimplicitfloat {
  %count = call i64 @p.j(i64 2)
  %inside = icmp ult i64 %slot,%count
  %secondary = icmp ugt i64 %slot,0
  %valid = and i1 %inside,%secondary
  call void @p.require(i1 %valid,i64 80)
  %expected = call i64 @p.slot(i64 %slot)
  %same = icmp eq i64 %base,%expected
  call void @p.require(i1 %same,i64 81)
  %epoch = call i64 @p.get(i64 %slot,i64 15)
  %fresh = icmp eq i64 %epoch,1
  call void @p.require(i1 %fresh,i64 82)
  call void @p.caps(i64 %slot,i1 false)
  call void @p.cache(i64 %slot)
  call void @p.caps(i64 %slot,i1 true)
  %efer = call i64 @p.msr(i32 -1073741696)
  %nx = or i64 %efer,2048
  call void @p.wmsr(i32 -1073741696,i64 %nx)
  call void @p.snapshot(i64 %slot)
  call void @p.mb(i64 %slot,i64 0,i64 3)
  call void @topal_x86_entry_experiment_observe_v1(i64 3,i64 %slot)
  %mode = call i64 @p.mode()
  %withhold = icmp eq i64 %mode,1
  br i1 %withhold,label %hold,label %late_test
hold:
  call void @p.park()
  unreachable
late_test:
  %late = icmp eq i64 %mode,2
  br i1 %late,label %wait_failure,label %acknowledge
wait_failure:
  call void @p.wait_failure()
  br label %acknowledge
acknowledge:
  call void @p.mb(i64 %slot,i64 18,i64 1)
  call void @p.mb(i64 %slot,i64 0,i64 4)
  %ack = call i1 @p.publish(i64 %slot,i64 16)
  call void @p.require(i1 %ack,i64 83)
  call void @topal_x86_entry_experiment_observe_v1(i64 4,i64 %slot)
  call void @p.park()
  unreachable
}
define void @topal_x86_entry_experiment_fault_v1() nounwind noinline noreturn noredzone noimplicitfloat alignstack(16) {
  call void @p.fail(i64 255)
  unreachable
}
define void @topal_x86_boot_participant_experiment_v1() nounwind noinline noreturn noredzone noimplicitfloat {
  %adopted = call i64 @p.j(i64 0)
  %initial = icmp eq i64 %adopted,1
  call void @p.require(i1 %initial,i64 1)
  %low = call i64 @p.inputs()
  %mode = call i64 @p.mode()
  call void @p.put(i64 14,i64 %mode)
  %sp = getelementptr [32 x i64],ptr @topal_x86_participant_support_v1,i64 0,i64 11
  %count = load volatile i64,ptr %sp,align 8
  %two = icmp eq i64 %count,2
  call void @p.require(i1 %two,i64 2)
  call void @p.put(i64 2,i64 %count)
  call void @p.put(i64 3,i64 1)
  call void @p.put(i64 4,i64 %low)
  call void @p.caps(i64 0,i1 true)
  call void @topal_x86_entry_experiment_observe_v1(i64 0,i64 0)
  call void @p.code(i64 %low)
  br label %prepare
prepare:
  %i = phi i64 [0,%0],[%next,%prepare]
  call void @p.descriptors(i64 %i,i64 %low)
  call void @p.mb(i64 %i,i64 15,i64 1)
  call void @p.mb(i64 %i,i64 0,i64 2)
  %is_ap = icmp ne i64 %i,0
  %request = zext i1 %is_ap to i64
  call void @p.mb(i64 %i,i64 16,i64 %request)
  %next = add i64 %i,1
  %done = icmp eq i64 %next,%count
  br i1 %done,label %configure,label %prepare
configure:
  %slot0 = call i64 @p.slot(i64 0)
  %gdtr = add i64 %slot0,12600
  %idtr = add i64 %slot0,12544
  %gp = inttoptr i64 %gdtr to ptr
  %ip = inttoptr i64 %idtr to ptr
  call void asm sideeffect "lgdt ($0)","r,~{memory},~{dirflag},~{fpsr},~{flags}"(ptr %gp)
  call void asm sideeffect "lidt ($0)","r,~{memory},~{dirflag},~{fpsr},~{flags}"(ptr %ip)
  call void asm sideeffect "ltr $0","{ax},~{memory},~{dirflag},~{fpsr},~{flags}"(i16 32)
  %cr0 = call i64 @p.cr0()
  %efer = call i64 @p.msr(i32 -1073741696)
  call void @p.put(i64 12,i64 %cr0)
  call void @p.put(i64 13,i64 %efer)
  %wp = or i64 %cr0,65536
  %nx = or i64 %efer,2048
  call void @p.wcr0(i64 %wp)
  call void @p.wmsr(i32 -1073741696,i64 %nx)
  %cap = call i64 @p.read(i64 4275044352)
  %period = lshr i64 %cap,32
  %period_ok = icmp eq i64 %period,10000000
  %size = and i64 %cap,8192
  %full = icmp ne i64 %size,0
  %timer_ok = and i1 %period_ok,%full
  call void @p.require(i1 %timer_ok,i64 3)
  %cfg = call i64 @p.read(i64 4275044368)
  %cfg_ok = icmp ule i64 %cfg,1
  call void @p.require(i1 %cfg_ok,i64 4)
  %num0 = lshr i64 %cap,8
  %num1 = and i64 %num0,31
  %timers = add i64 %num1,1
  br label %timers_loop
timers_loop:
  %t = phi i64 [0,%configure],[%tn,%timers_loop]
  %td = shl i64 %t,5
  %ta = add i64 %td,4275044608
  %tc = call i64 @p.read(i64 %ta)
  %enabled = and i64 %tc,16388
  %disabled = icmp eq i64 %enabled,0
  call void @p.require(i1 %disabled,i64 5)
  %tn = add i64 %t,1
  %all_timers = icmp eq i64 %tn,%timers
  br i1 %all_timers,label %arm,label %timers_loop
arm:
  %old_counter = call i64 @p.counter()
  call void @p.put(i64 5,i64 %period)
  call void @p.put(i64 6,i64 %cfg)
  call void @p.put(i64 7,i64 %old_counter)
  call void @p.put(i64 8,i64 1000000)
  call void @p.put(i64 9,i64 100000000)
  call void @p.write(i64 4275044368,i64 1)
  %enabled_cfg = call i64 @p.read(i64 4275044368)
  %enabled_ok = icmp eq i64 %enabled_cfg,1
  call void @p.require(i1 %enabled_ok,i64 10)
  call void @p.delay(i64 100)
  call void @p.snapshot(i64 0)
  call void @p.mb(i64 0,i64 0,i64 3)
  call void @p.put(i64 0,i64 2)
  call void @p.mb(i64 0,i64 18,i64 1)
  call void @p.mb(i64 0,i64 0,i64 4)
  %bsp_ack = call i1 @p.publish(i64 0,i64 16)
  call void @p.require(i1 %bsp_ack,i64 6)
  call void @topal_x86_entry_experiment_observe_v1(i64 1,i64 0)
  call void asm sideeffect "wbinvd","~{memory},~{dirflag},~{fpsr},~{flags}"()
  %id = call i64 @p.get(i64 1,i64 3)
  %small_id = icmp ult i64 %id,255
  call void @p.require(i1 %small_id,i64 7)
  call void @p.icr(i64 %id,i64 17664)
  call void @p.delay(i64 1000000)
  %vector = lshr i64 %low,12
  %command = or i64 %vector,17920
  call void @p.icr(i64 %id,i64 %command)
  call void @p.mb(i64 1,i64 17,i64 1)
  %dispatch = call i1 @p.publish(i64 1,i64 32)
  call void @p.require(i1 %dispatch,i64 8)
  call void @topal_x86_entry_experiment_observe_v1(i64 2,i64 0)
  %start = call i64 @p.counter()
  br label %arrival
arrival:
  %poll = phi i64 [0,%arm],[%pn,%wait]
  %ctrl = call i64 @p.j(i64 0)
  %acks = and i64 %ctrl,196608
  %complete = icmp eq i64 %acks,196608
  br i1 %complete,label %finish,label %wait
wait:
  %now = call i64 @p.counter()
  %elapsed = sub i64 %now,%start
  %short = icmp ult i64 %elapsed,100000000
  %pn = add i64 %poll,1
  %finite = icmp ult i64 %pn,10000000
  %ok = and i1 %short,%finite
  call void @p.require(i1 %ok,i64 1001)
  br label %arrival
finish:
  %required = and i64 %ctrl,8590131711
  %all = icmp eq i64 %required,8590131202
  call void @p.require(i1 %all,i64 9)
  %new = or i64 %ctrl,4
  %clear = and i64 %new,-3
  %r = cmpxchg ptr @topal_x86_entry_experiment_v1,i64 %ctrl,i64 %clear acq_rel acquire,align 8
  %won = extractvalue {i64,i1} %r,1
  call void @p.require(i1 %won,i64 10)
  call void @topal_x86_entry_experiment_observe_v1(i64 5,i64 0)
  call void @p.park()
  unreachable
}
