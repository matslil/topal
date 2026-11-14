@{{CONTINUATION_STATE}} = external global [16 x i64]
@{{CONTINUATION_SNAPSHOT}} = external global [{{SNAPSHOT_WORDS}} x i64]

define internal i64 @p.c.word(i64 %index) nounwind noinline noredzone noimplicitfloat {
  %bounded = icmp ult i64 %index,{{SNAPSHOT_WORDS}}
  call void @p.require(i1 %bounded,i64 140)
  %low = call i64 @p.j(i64 4)
  %boot = call i64 @p.boot(i64 16)
{{CONTINUATION_REGIONS}}
  %value = call i64 @p.read(i64 %chosen8)
  %root_lo = icmp uge i64 %index,1024
  %root_hi = icmp ult i64 %index,3072
  %root = and i1 %root_lo,%root_hi
  %present_bit = and i64 %value,1
  %present = icmp ne i64 %present_bit,0
  %hardware = and i1 %root,%present
  %normalized = and i64 %value,-97
  %reference = select i1 %hardware,i64 %normalized,i64 %value
  %slots_lo = icmp uge i64 %index,3072
  %slots_hi = icmp ult i64 %index,76800
  %slots = and i1 %slots_lo,%slots_hi
  %slot_word = sub i64 %index,3072
  %slot_index = udiv i64 %slot_word,4608
  %within_slot = urem i64 %slot_word,4608
  %used = icmp ult i64 %slot_index,2
  %stack = icmp ult i64 %within_slot,1024
  %used_stack = and i1 %used,%stack
  %mutable = and i1 %slots,%used_stack
  %result = select i1 %mutable,i64 0,i64 %reference
  ret i64 %result
}

define internal void @p.c.complete() nounwind noinline noredzone noimplicitfloat {
  %ctrl = call i64 @p.j(i64 0)
  %reason = call i64 @p.j(i64 1)
  %ready = icmp eq i64 %ctrl,8590131204
  %clean = icmp eq i64 %reason,0
  %valid = and i1 %ready,%clean
  call void @p.require(i1 %valid,i64 141)
  ret void
}

define internal void @p.c.snapshot(i1 %save) nounwind noinline noredzone noimplicitfloat {
  call void @p.c.complete()
  %p = getelementptr [16 x i64],ptr @{{CONTINUATION_STATE}},i64 0,i64 4
  %phase = load atomic i64,ptr %p acquire,align 8
  %wanted = select i1 %save,i64 0,i64 1
  %ordered = icmp eq i64 %phase,%wanted
  call void @p.require(i1 %ordered,i64 142)
  br label %loop
loop:
  %i = phi i64 [0,%0],[%next,%advance]
  %word = call i64 @p.c.word(i64 %i)
  %at = getelementptr [{{SNAPSHOT_WORDS}} x i64],ptr @{{CONTINUATION_SNAPSHOT}},i64 0,i64 %i
  br i1 %save,label %store,label %check
store:
  %address = ptrtoint ptr %at to i64
  call void @p.write(i64 %address,i64 %word)
  br label %advance
check:
  %saved = load volatile i64,ptr %at,align 8
  %same = icmp eq i64 %saved,%word
  call void @p.require(i1 %same,i64 143)
  br label %advance
advance:
  %next = add i64 %i,1
  %done = icmp eq i64 %next,{{SNAPSHOT_WORDS}}
  br i1 %done,label %finish,label %loop
finish:
  call void @p.c.complete()
  store atomic i64 1,ptr %p release,align 8
  ret void
}

define i64 @{{CONTINUATION_VERIFY}}() nounwind noinline noredzone noimplicitfloat {
  call void @p.c.snapshot(i1 false)
  ret i64 1
}
