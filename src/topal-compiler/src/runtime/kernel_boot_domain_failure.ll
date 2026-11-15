; Private realization work. These functions alone grant no native qualification.
@topal_x86_boot_domain_failure_v1 = external global [256 x i64]
@topal_x86_entry_experiment_v1 = external global [128 x i64]
@topal_x86_boot_processors_v1 = external global [128 x i64]
@topal_x86_participant_slots_v1 = external global [73728 x i64]

define internal i1 @d.cache_ready() nounwind noinline noredzone noimplicitfloat {
  %cr0 = call i64 asm sideeffect "movq %cr0,$0","=r,~{dirflag},~{fpsr},~{flags}"()
  %disabled = and i64 %cr0,1610612736
  %usable = icmp eq i64 %disabled,0
  ret i1 %usable
}
define internal i64 @d.load(i64 %i) nounwind noinline noredzone noimplicitfloat {
  %p = getelementptr [256 x i64],ptr @topal_x86_boot_domain_failure_v1,i64 0,i64 %i
  %v = load atomic i64,ptr %p acquire,align 8
  ret i64 %v
}
define internal void @d.store(i64 %i,i64 %v) nounwind noinline noredzone noimplicitfloat {
  %p = getelementptr [256 x i64],ptr @topal_x86_boot_domain_failure_v1,i64 0,i64 %i
  store atomic i64 %v,ptr %p release,align 8
  ret void
}
define internal i64 @d.or(i64 %i,i64 %v) nounwind noinline noredzone noimplicitfloat {
  %p = getelementptr [256 x i64],ptr @topal_x86_boot_domain_failure_v1,i64 0,i64 %i
  %old = atomicrmw or ptr %p,i64 %v acq_rel,align 8
  ret i64 %old
}
define internal i64 @d.read(i64 %address) nounwind noinline noredzone noimplicitfloat {
  %p = inttoptr i64 %address to ptr
  %v = load volatile i64,ptr %p,align 1
  ret i64 %v
}
define internal i64 @d.apic() nounwind noinline noredzone noimplicitfloat {
  %r = call {i32,i32,i32,i32} asm sideeffect "cpuid","={ax},={bx},={cx},={dx},0,2,~{dirflag},~{fpsr},~{flags}"(i32 1,i32 0)
  %b = extractvalue {i32,i32,i32,i32} %r,1
  %id = lshr i32 %b,24
  %wide = zext i32 %id to i64
  ret i64 %wide
}
define internal i64 @d.slot(i64 %apic) nounwind noinline noredzone noimplicitfloat {
  %a = load volatile i64,ptr getelementptr ([128 x i64],ptr @topal_x86_boot_processors_v1,i64 0,i64 12),align 8
  %b = load volatile i64,ptr getelementptr ([128 x i64],ptr @topal_x86_boot_processors_v1,i64 0,i64 13),align 8
  %aa = icmp eq i64 %a,2
  %bb = icmp eq i64 %b,2
  %count = and i1 %aa,%bb
  br i1 %count,label %loop,label %bad
loop:
  %i = phi i64 [0,%0],[%next,%advance]
  %step = shl i64 %i,2
  %index = add i64 %step,34
  %p = getelementptr [128 x i64],ptr @topal_x86_boot_processors_v1,i64 0,i64 %index
  %identity = load volatile i64,ptr %p,align 8
  %same = icmp eq i64 %identity,%apic
  br i1 %same,label %found,label %advance
advance:
  %next = add i64 %i,1
  %bounded = icmp ult i64 %next,2
  br i1 %bounded,label %loop,label %bad
found:
  ret i64 %i
bad:
  ret i64 -1
}
define internal i64 @d.poison(i64 %slot,i64 %reason) nounwind noinline noredzone noimplicitfloat {
  %valid_slot = icmp ult i64 %slot,2
  %actor = select i1 %valid_slot,i64 %slot,i64 65534
  %tag = add i64 %actor,1
  %upper = shl i64 %tag,32
  %positive = icmp ugt i64 %reason,0
  %fits = icmp ult i64 %reason,4294967296
  %valid_reason = and i1 %positive,%fits
  %low = select i1 %valid_reason,i64 %reason,i64 4294967295
  %packed = or i64 %upper,%low
  %firstp = getelementptr [256 x i64],ptr @topal_x86_boot_domain_failure_v1,i64 0,i64 1
  %cas = cmpxchg ptr %firstp,i64 0,i64 %packed acq_rel acquire,align 8
  %previous = extractvalue {i64,i1} %cas,0
  %won = extractvalue {i64,i1} %cas,1
  %first = select i1 %won,i64 %packed,i64 %previous
  %first_reason = and i64 %first,4294967295
  %oldp = getelementptr [128 x i64],ptr @topal_x86_entry_experiment_v1,i64 0,i64 1
  %preserve = cmpxchg ptr %oldp,i64 0,i64 %first_reason acq_rel acquire,align 8
  %old_poison = atomicrmw or ptr @topal_x86_entry_experiment_v1,i64 256 acq_rel,align 8
  %domain_poison = call i64 @d.or(i64 0,i64 256)
  ret i64 %first
}
define internal i64 @d.counter() nounwind noinline noredzone noimplicitfloat {
  %v = call i64 @d.read(i64 4275044592)
  ret i64 %v
}
define internal i1 @d.time_ok(i64 %initial,i64 %guard) nounwind noinline noredzone noimplicitfloat {
  %now = call i64 @d.counter()
  %ordered = icmp uge i64 %now,%initial
  %elapsed = sub i64 %now,%initial
  %short = icmp ult i64 %elapsed,100000000
  %finite = icmp ult i64 %guard,1000000
  %a = and i1 %ordered,%short
  %valid = and i1 %a,%finite
  ret i1 %valid
}
define internal i1 @d.send(i64 %target,i64 %initial) nounwind noinline noredzone noimplicitfloat {
  %bounded = icmp ult i64 %target,256
  br i1 %bounded,label %before,label %bad
before:
  %n = phi i64 [0,%0],[%next,%pre_wait]
  %value = load volatile i32,ptr inttoptr (i64 4276093696 to ptr),align 4
  %busy = and i32 %value,4096
  %idle = icmp eq i32 %busy,0
  %before_deadline = call i1 @d.time_ok(i64 %initial,i64 %n)
  br i1 %before_deadline,label %pre_idle,label %bad
pre_idle:
  br i1 %idle,label %send,label %pre_wait
pre_wait:
  %next = add i64 %n,1
  %finite = icmp ult i64 %next,1000000
  br i1 %finite,label %before,label %bad
send:
  %id = trunc i64 %target to i32
  %high = shl i32 %id,24
  store volatile i32 %high,ptr inttoptr (i64 4276093712 to ptr),align 4
  store volatile i32 17408,ptr inttoptr (i64 4276093696 to ptr),align 4
  br label %after
after:
  %m = phi i64 [0,%send],[%later,%post_wait]
  %sent = load volatile i32,ptr inttoptr (i64 4276093696 to ptr),align 4
  %delivery = and i32 %sent,4096
  %complete = icmp eq i32 %delivery,0
  %within_deadline = call i1 @d.time_ok(i64 %initial,i64 %m)
  br i1 %within_deadline,label %post_idle,label %bad
post_idle:
  br i1 %complete,label %done,label %post_wait
post_wait:
  %later = add i64 %m,1
  %limited = icmp ult i64 %later,1000000
  br i1 %limited,label %after,label %bad
done:
  ret i1 true
bad:
  ret i1 false
}
define internal void @d.park() nounwind noinline noreturn noredzone noimplicitfloat {
  br label %loop
loop:
  call void asm sideeffect "cli; hlt","~{memory},~{dirflag},~{fpsr},~{flags}"()
  br label %loop
}
define void @topal_x86_boot_domain_observe_v1(i64 %kind,i64 %slot) nounwind noinline noredzone noimplicitfloat {
  call void asm sideeffect "","~{memory},~{dirflag},~{fpsr},~{flags}"()
  ret void
}
define void @topal_x86_boot_domain_context_rejected_v1(i64 %slot,i64 %vector,i64 %frame) nounwind noinline noredzone noimplicitfloat {
  call void asm sideeffect "","~{memory},~{dirflag},~{fpsr},~{flags}"()
  ret void
}

; Ordinary qualified failure enters the same owned hardware IST route. Sending
; a self notification is not terminal participation: only the handler can ack.
; An early unqualified target cannot publish through unqualified shared state.
define void @topal_x86_boot_domain_abort_v1(i64 %reason) nounwind noinline noreturn noredzone noimplicitfloat {
  %cache = call i1 @d.cache_ready()
  br i1 %cache,label %identity,label %stop
identity:
  %apic = call i64 @d.apic()
  %slot = call i64 @d.slot(i64 %apic)
  %ready = call i1 @d.route_ready(i64 %slot)
  br i1 %ready,label %qualified,label %stop
qualified:
  %first = call i64 @d.poison(i64 %slot,i64 %reason)
  %clock = call i64 @d.load(i64 12)
  %clock_ready = icmp eq i64 %clock,1
  br i1 %clock_ready,label %notify,label %stop
notify:
  %start = call i64 @d.counter()
  %sent = call i1 @d.send(i64 %apic,i64 %start)
  br i1 %sent,label %stop,label %failed
failed:
  %flag = call i64 @d.or(i64 10,i64 8)
  br label %stop
stop:
  call void @d.park()
  unreachable
}

define internal i1 @d.frame(i64 %slot,i64 %vector,i64 %frame) nounwind noinline noredzone noimplicitfloat {
  %valid_slot = icmp ult i64 %slot,2
  %valid_vector = icmp ult i64 %vector,256
  %known = and i1 %valid_slot,%valid_vector
  br i1 %known,label %geometry,label %bad
geometry:
  %offset = mul i64 %slot,36864
  %base = add i64 ptrtoint (ptr @topal_x86_participant_slots_v1 to i64),%offset
  %nmi = icmp eq i64 %vector,2
  %nested = icmp eq i64 %vector,8
  %ordinary_top = select i1 %nested,i64 28672,i64 32768
  %top_offset = select i1 %nmi,i64 36864,i64 %ordinary_top
  %top = add i64 %base,%top_offset
  %wanted = sub i64 %top,56
  %same = icmp eq i64 %wanted,%frame
  %ready = call i64 @d.load(i64 4)
  %bit = shl i64 1,%slot
  %mask = and i64 %ready,%bit
  %route = icmp ne i64 %mask,0
  %valid = and i1 %same,%route
  br i1 %valid,label %read,label %bad
read:
  %actual = call i64 @d.read(i64 %frame)
  %matched = icmp eq i64 %actual,%vector
  ret i1 %matched
bad:
  ret i1 false
}

define internal i1 @d.route_ready(i64 %slot) nounwind noinline noredzone noimplicitfloat {
  %bounded = icmp ult i64 %slot,2
  br i1 %bounded,label %known,label %bad
known:
  %ready = call i64 @d.load(i64 4)
  %bit = shl i64 1,%slot
  %mask = and i64 %ready,%bit
  %qualified = icmp ne i64 %mask,0
  ret i1 %qualified
bad:
  ret i1 false
}

define internal void @d.record(i64 %slot,i64 %vector,i64 %frame,i64 %first,ptr %context) nounwind noinline noredzone noimplicitfloat {
  %nmi = icmp eq i64 %vector,2
  %nested = icmp eq i64 %vector,8
  %other = select i1 %nested,i64 2,i64 1
  %kind = select i1 %nmi,i64 0,i64 %other
  %cpu_words = mul i64 %slot,96
  %kind_words = shl i64 %kind,5
  %a = add i64 %cpu_words,%kind_words
  %base = add i64 %a,64
  %state = getelementptr [256 x i64],ptr @topal_x86_boot_domain_failure_v1,i64 0,i64 %base
  %cas = cmpxchg ptr %state,i64 0,i64 1 acq_rel acquire,align 8
  %fresh = extractvalue {i64,i1} %cas,1
  br i1 %fresh,label %save,label %finish
save:
  %vector_at = add i64 %base,1
  call void @d.store(i64 %vector_at,i64 %vector)
  %frame_at = add i64 %base,3
  call void @d.store(i64 %frame_at,i64 %frame)
  br label %words
words:
  %i = phi i64 [1,%save],[%next,%words]
  %delta = shl i64 %i,3
  %source = add i64 %frame,%delta
  %word = call i64 @d.read(i64 %source)
  %field = add i64 %i,1
  %except_frame = icmp uge i64 %field,3
  %shifted = add i64 %field,1
  %actual_field = select i1 %except_frame,i64 %shifted,i64 %field
  %destination = add i64 %base,%actual_field
  call void @d.store(i64 %destination,i64 %word)
  %next = add i64 %i,1
  %done = icmp eq i64 %next,7
  br i1 %done,label %metadata,label %words
metadata:
  %slot_at = add i64 %base,15
  call void @d.store(i64 %slot_at,i64 %slot)
  %first_at = add i64 %base,16
  call void @d.store(i64 %first_at,i64 %first)
  call void @d.record_context(i64 %base,ptr %context)
  store atomic i64 2,ptr %state release,align 8
  br label %finish
finish:
  ret void
}

define internal void @d.notify_and_wait(i64 %slot) nounwind noinline noredzone noimplicitfloat {
  %self = add i64 %slot,1
  %owner = getelementptr [256 x i64],ptr @topal_x86_boot_domain_failure_v1,i64 0,i64 11
  %cas = cmpxchg ptr %owner,i64 0,i64 %self acq_rel acquire,align 8
  %won = extractvalue {i64,i1} %cas,1
  br i1 %won,label %start,label %done
start:
  %clock = call i64 @d.load(i64 12)
  %clock_ready = icmp eq i64 %clock,1
  br i1 %clock_ready,label %timed,label %expired
timed:
  %initial = call i64 @d.counter()
  call void @d.store(i64 9,i64 %initial)
  %span = call i64 @d.load(i64 8)
  %span_ok = icmp eq i64 %span,100000000
  br i1 %span_ok,label %choose,label %expired
choose:
  %ready = call i64 @d.load(i64 4)
  %peer = xor i64 %slot,1
  %bit = shl i64 1,%peer
  %eligible = and i64 %ready,%bit
  %can_notify = icmp ne i64 %eligible,0
  br i1 %can_notify,label %dispatch,label %wait_start
dispatch:
  %requested = call i64 @d.or(i64 5,i64 %bit)
  %step = shl i64 %peer,2
  %index = add i64 %step,34
  %p = getelementptr [128 x i64],ptr @topal_x86_boot_processors_v1,i64 0,i64 %index
  %apic = load volatile i64,ptr %p,align 8
  %sent = call i1 @d.send(i64 %apic,i64 %initial)
  br i1 %sent,label %delivered,label %delivery_failed
delivered:
  %success = call i64 @d.or(i64 6,i64 %bit)
  br label %wait_start
delivery_failed:
  %failed = call i64 @d.or(i64 10,i64 2)
  br label %wait_start
wait_start:
  br label %loop
loop:
  %tries = phi i64 [0,%wait_start],[%next,%again]
  %mask = call i64 @d.load(i64 7)
  %all = icmp eq i64 %mask,3
  %now = call i64 @d.counter()
  %ordered = icmp uge i64 %now,%initial
  %elapsed = sub i64 %now,%initial
  %short = icmp ult i64 %elapsed,%span
  %finite = icmp ult i64 %tries,10000000
  %a = and i1 %ordered,%short
  %valid = and i1 %a,%finite
  br i1 %valid,label %check_complete,label %expired
check_complete:
  br i1 %all,label %complete,label %again
again:
  %next = add i64 %tries,1
  br label %loop
complete:
  %requests = call i64 @d.load(i64 5)
  %deliveries = call i64 @d.load(i64 6)
  %flags = call i64 @d.load(i64 10)
  %same = icmp eq i64 %requests,%deliveries
  %clean = icmp eq i64 %flags,0
  %qualified = and i1 %same,%clean
  br i1 %qualified,label %publish,label %done
publish:
  %completed = call i64 @d.or(i64 0,i64 2)
  call void @topal_x86_boot_domain_observe_v1(i64 4,i64 %slot)
  br label %done
expired:
  %deadline = call i64 @d.or(i64 10,i64 4)
  call void @topal_x86_boot_domain_observe_v1(i64 5,i64 %slot)
  br label %done
done:
  ret void
}

define void @topal_x86_boot_domain_fault_entry_v1(i64 %vector,i64 %frame) nounwind noinline noreturn noredzone noimplicitfloat {
  %context = alloca [13 x i64],align 16
  %cache = call i1 @d.cache_ready()
  br i1 %cache,label %identity,label %stop
identity:
  %apic = call i64 @d.apic()
  %slot = call i64 @d.slot(i64 %apic)
  %ready = call i1 @d.route_ready(i64 %slot)
  br i1 %ready,label %qualified,label %stop
qualified:
  %valid = call i1 @d.frame(i64 %slot,i64 %vector,i64 %frame)
  br i1 %valid,label %current,label %stop
current:
  %admitted = call i1 @d.context(i64 %slot,i64 %frame,ptr %context)
  br i1 %admitted,label %record,label %rejected
rejected:
  call void @topal_x86_boot_domain_context_rejected_v1(i64 %slot,i64 %vector,i64 %frame)
  br label %stop
record:
  %reason = add i64 %vector,4096
  %first = call i64 @d.poison(i64 %slot,i64 %reason)
  call void @d.record(i64 %slot,i64 %vector,i64 %frame,i64 %first,ptr %context)
  call void @topal_x86_boot_domain_observe_v1(i64 2,i64 %slot)
  %bit = shl i64 1,%slot
  %ack = call i64 @d.or(i64 7,i64 %bit)
  call void @topal_x86_boot_domain_observe_v1(i64 3,i64 %slot)
  call void @d.notify_and_wait(i64 %slot)
  br label %stop
stop:
  call void @d.park()
  unreachable
}
