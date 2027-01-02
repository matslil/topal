//! LLVM definitions private to the bootstrap compiler. Strings have an
//! eight-byte byte count and an immutable tail. Products store pointers.
//! All sizes originate in bounded input, literals, or checked allocations.
pub const SUPPORT: &str = r"
@arena = external hidden global [0 x i8], align 8
@topal_arena_limit = external hidden constant i64, align 8
; As in the Topal emitter, retain up to 32768 short String prefixes.
; The first 256 KiB are the short String table inside this arena.
; The next 128 KiB hold 16384 linked String pointers.
; The final 64 KiB hold 8192 immutable List node pointers.
@used = internal global i64 458752, align 8
declare void @exhausted() noreturn

define internal ptr @product(ptr %out, i64 %bytes) {
  %fresh = icmp eq ptr %out, null
  br i1 %fresh, label %allocate, label %reuse
allocate:
  %result = call ptr @reserve(i64 %bytes)
  ret ptr %result
reuse:
  ret ptr %out
}

define internal ptr @reserve(i64 %bytes) {
  %before = load i64, ptr @used, align 8
  %plus = add i64 %bytes, 7
  %size = and i64 %plus, -8
  %limit = load i64, ptr @topal_arena_limit, align 8
  %remaining = sub i64 %limit, %before
  %fits = icmp ule i64 %size, %remaining
  br i1 %fits, label %take, label %failure
failure:
  call void @exhausted()
  unreachable
take:
  %after = add i64 %before, %size
  store i64 %after, ptr @used, align 8
  %result = getelementptr i8, ptr @arena, i64 %before
  ret ptr %result
}

; TOPAL-LIST-PREPEND-001. A List stores a String and a List, never
; a mutable fold destination. Compare both before returning a hit.
define internal ptr @cons(ptr %x, ptr %y) {
  %a = ptrtoint ptr %x to i64
  %b = ptrtoint ptr %y to i64
  %lo = and i64 %a, 4095
  %hi = and i64 %b, 4095
  %first.mix = mul i64 %lo, 251
  %second.mix = mul i64 %hi, 37
  %hash = xor i64 %first.mix, %second.mix
  %offset = and i64 %hash, 65528
  %table = getelementptr i8, ptr @arena, i64 393216
  %slot = getelementptr i8, ptr %table, i64 %offset
  %prior = load ptr, ptr %slot, align 8
  %empty = icmp eq ptr %prior, null
  br i1 %empty, label %make, label %compare
compare:
  %head = load ptr, ptr %prior, align 8
  %link = getelementptr ptr, ptr %prior, i64 1
  %tail = load ptr, ptr %link, align 8
  %first = icmp eq ptr %x, %head
  %second = icmp eq ptr %y, %tail
  %hit = and i1 %first, %second
  br i1 %hit, label %reuse, label %make
reuse:
  ret ptr %prior
make:
  %node = call ptr @reserve(i64 16)
  store ptr %x, ptr %node, align 8
  %rest = getelementptr ptr, ptr %node, i64 1
  store ptr %y, ptr %rest, align 8
  store ptr %node, ptr %slot, align 8
  ret ptr %node
}

; The private runtime is single-threaded. Cache one immutable value
; per ASCII scalar. These cells live outside the temporary flat stack.
@ascii.scalars = internal global [128 x ptr] zeroinitializer, align 8

define internal ptr @character(ptr %input, i64 %index) {
  ; Validated UTF-8. Each scalar starts at the end of its predecessor.
  %offset = add i64 %index, 8
  %from = getelementptr i8, ptr %input, i64 %offset
  %lead = load i8, ptr %from
  %ascii = icmp ult i8 %lead, 128
  br i1 %ascii, label %lookup, label %unicode
lookup:
  %key = zext i8 %lead to i64
  %slot = getelementptr [128 x ptr], ptr @ascii.scalars, i64 0, i64 %key
  %cached = load ptr, ptr %slot, align 8
  %missing = icmp eq ptr %cached, null
  br i1 %missing, label %create, label %reuse
reuse:
  ret ptr %cached
create:
  %single = call ptr @reserve(i64 9)
  store i64 1, ptr %single, align 8
  %byte = getelementptr i8, ptr %single, i64 8
  store i8 %lead, ptr %byte
  store ptr %single, ptr %slot, align 8
  ret ptr %single
unicode:
  %short = icmp ult i8 %lead, 224
  %bmp = icmp ult i8 %lead, 240
  %large = select i1 %bmp, i64 3, i64 4
  %width = select i1 %short, i64 2, i64 %large
  %out = call ptr @reserve(i64 12)
  store i64 %width, ptr %out, align 8
  %base = getelementptr i8, ptr %input, i64 %index
  call void @copy(ptr %out, ptr %base, i64 %width)
  ret ptr %out
}

define internal i1 @equal(ptr %x0, ptr %y0) {
entry:
  %same = icmp eq ptr %x0, %y0
  br i1 %same, label %identical, label %lengths
identical:
  ret i1 true
lengths:
  %nx = call i64 @size(ptr %x0)
  %ny = call i64 @size(ptr %y0)
  %match = icmp eq i64 %nx, %ny
  br i1 %match, label %compare, label %no
compare:
  ; Both operands predate this mark. Only flat allocates here and
  ; neither temporary escapes this synchronous byte comparison.
  %mark = load i64, ptr @used, align 8
  %a = call ptr @flat(ptr %x0)
  %b = call ptr @flat(ptr %y0)
  %n = load i64, ptr %a, align 8
  br label %loop
loop:
  %i = phi i64 [0, %compare], [%next, %body]
  %more = icmp ult i64 %i, %n
  br i1 %more, label %body, label %done
body:
  %offset = add i64 %i, 8
  %p = getelementptr i8, ptr %a, i64 %offset
  %q = getelementptr i8, ptr %b, i64 %offset
  %x = load i8, ptr %p
  %y = load i8, ptr %q
  %test = icmp eq i8 %x, %y
  %next = add i64 %i, 1
  br i1 %test, label %loop, label %done
done:
  %result = phi i1 [true, %loop], [false, %body]
  store i64 %mark, ptr @used, align 8
  ret i1 %result
no:
  ret i1 false
}

define internal void @copy(ptr %dst, ptr %src, i64 %length) {
entry:
  br label %loop
loop:
  %i = phi i64 [0, %entry], [%next, %body]
  %more = icmp ult i64 %i, %length
  br i1 %more, label %body, label %done
body:
  %offset = add i64 %i, 8
  %from = getelementptr i8, ptr %src, i64 %offset
  %to = getelementptr i8, ptr %dst, i64 %offset
  %value = load i8, ptr %from
  store i8 %value, ptr %to
  %next = add i64 %i, 1
  br label %loop
done:
  ret void
}

; Negative lengths identify immutable concatenation nodes. Every child
; is older than its parent. Keep small tokens contiguous.
define internal i64 @size(ptr %s) {
  %raw = load i64, ptr %s, align 8
  %neg = sub i64 0, %raw
  %node = icmp slt i64 %raw, 0
  %length = select i1 %node, i64 %neg, i64 %raw
  ret i64 %length
}

; TOPAL-STRING-CONCAT-001. Repeated short words and prefixes are
; common in the compiler. Index by all bytes, then compare exactly.
; A collision replaces only the slot. Earlier values remain live.
define internal ptr @short.join(ptr %a, ptr %b, i64 %n, i64 %m, i64 %size) {
entry:
  ; Both operands are nonempty. The caller proved size <= 16.
  ; Only permanent immutable copies are published to the table.
  %probe = alloca [24 x i8], align 8
  store i64 %size, ptr %probe, align 8
  call void @copy(ptr %probe, ptr %a, i64 %n)
  %tail = getelementptr i8, ptr %probe, i64 %n
  call void @copy(ptr %tail, ptr %b, i64 %m)
  %end = add i64 %size, 8
  br label %scan
scan:
  %i = phi i64 [8, %entry], [%next, %scan]
  %sum = phi i64 [0, %entry], [%updated, %scan]
  %p = getelementptr i8, ptr %probe, i64 %i
  %byte = load i8, ptr %p
  %value = zext i8 %byte to i64
  %prior = mul i64 %sum, 33
  %updated = add i64 %prior, %value
  %next = add i64 %i, 1
  %more = icmp ult i64 %next, %end
  br i1 %more, label %scan, label %lookup
lookup:
  %index = and i64 %updated, 32767
  %slot = getelementptr ptr, ptr @arena, i64 %index
  %cached = load ptr, ptr %slot, align 8
  %missing = icmp eq ptr %cached, null
  br i1 %missing, label %store, label %compare
compare:
  %same = call i1 @equal(ptr %probe, ptr %cached)
  br i1 %same, label %reuse, label %store
reuse:
  ret ptr %cached
store:
  %result = call ptr @reserve(i64 %end)
  store i64 %size, ptr %result, align 8
  call void @copy(ptr %result, ptr %probe, i64 %size)
  store ptr %result, ptr %slot, align 8
  ret ptr %result
}

define internal ptr @join(ptr %a, ptr %b) {
  %n = call i64 @size(ptr %a)
  %m = call i64 @size(ptr %b)
  %left = icmp eq i64 %n, 0
  br i1 %left, label %second, label %check
second:
  ret ptr %b
check:
  %right = icmp eq i64 %m, 0
  br i1 %right, label %first, label %both
first:
  ret ptr %a
both:
  %size = add i64 %n, %m
  ; Leave room for the length header in this entry's arena.
  %limit = load i64, ptr @topal_arena_limit, align 8
  %capacity = sub i64 %limit, 8
  %fits = icmp ule i64 %size, %capacity
  br i1 %fits, label %bounded, label %fail
fail:
  call void @exhausted()
  unreachable
bounded:
  ; A flat value needs an eight-byte header plus the text. Share
  ; the operands when a 24-byte node would occupy less space.
  %small = icmp ule i64 %size, 16
  br i1 %small, label %copy, label %share
share:
  ; A long join can outlive every later replacement of its slot.
  ; Compare the actual operands before sharing a permanent node.
  %x = ptrtoint ptr %a to i64
  %y = ptrtoint ptr %b to i64
  %lo = and i64 %x, 4095
  %hi = and i64 %y, 4095
  %left.mix = mul i64 %lo, 251
  %right.mix = mul i64 %hi, 37
  %hash = xor i64 %left.mix, %right.mix
  %offset = and i64 %hash, 131064
  %table = getelementptr i8, ptr @arena, i64 262144
  %slot = getelementptr i8, ptr %table, i64 %offset
  %prior = load ptr, ptr %slot, align 8
  %empty = icmp eq ptr %prior, null
  br i1 %empty, label %make, label %match
match:
  %old.a = getelementptr ptr, ptr %prior, i64 1
  %old.b = getelementptr ptr, ptr %prior, i64 2
  %prior.a = load ptr, ptr %old.a, align 8
  %prior.b = load ptr, ptr %old.b, align 8
  %first.same = icmp eq ptr %a, %prior.a
  %second.same = icmp eq ptr %b, %prior.b
  %hit = and i1 %first.same, %second.same
  br i1 %hit, label %reuse, label %make
reuse:
  ret ptr %prior
make:
  %node = call ptr @reserve(i64 24)
  %tag = sub i64 0, %size
  store i64 %tag, ptr %node, align 8
  %p = getelementptr ptr, ptr %node, i64 1
  %q = getelementptr ptr, ptr %node, i64 2
  store ptr %a, ptr %p, align 8
  store ptr %b, ptr %q, align 8
  store ptr %node, ptr %slot, align 8
  ret ptr %node
copy:
  %result = call ptr @short.join(ptr %a, ptr %b, i64 %n, i64 %m, i64 %size)
  ret ptr %result
}

; Flatten without recursion. The unused part of the arena is a
; temporary traversal stack. No allocation occurs in the loop.
define internal ptr @flat(ptr %s) {
entry:
  %raw = load i64, ptr %s, align 8
  %leaf = icmp sge i64 %raw, 0
  br i1 %leaf, label %same, label %begin
same:
  ret ptr %s
begin:
  %length = sub i64 0, %raw
  %bytes = add i64 %length, 8
  %result = call ptr @reserve(i64 %bytes)
  store i64 %length, ptr %result, align 8
  %base = load i64, ptr @used, align 8
  ; Each deferred right operand occupies one pointer above %base.
  %limit = load i64, ptr @topal_arena_limit, align 8
  %last = sub i64 %limit, 8
  br label %walk
walk:
  %current = phi ptr [%s, %begin], [%a, %push], [%b, %pop]
  %top = phi i64 [%base, %begin], [%higher, %push], [%lower, %pop]
  %offset = phi i64 [0, %begin], [%offset, %push], [%next, %pop]
  %n = load i64, ptr %current, align 8
  %node = icmp slt i64 %n, 0
  br i1 %node, label %check, label %copy
check:
  %room = icmp ule i64 %top, %last
  br i1 %room, label %push, label %fail
fail:
  call void @exhausted()
  unreachable
push:
  %p = getelementptr ptr, ptr %current, i64 1
  %q = getelementptr ptr, ptr %current, i64 2
  %a = load ptr, ptr %p, align 8
  %right = load ptr, ptr %q, align 8
  %slot = getelementptr i8, ptr @arena, i64 %top
  store ptr %right, ptr %slot, align 8
  %higher = add i64 %top, 8
  br label %walk
copy:
  %dest = getelementptr i8, ptr %result, i64 %offset
  call void @copy(ptr %dest, ptr %current, i64 %n)
  %next = add i64 %offset, %n
  %done = icmp eq i64 %top, %base
  br i1 %done, label %end, label %pop
pop:
  %lower = sub i64 %top, 8
  %ptr = getelementptr i8, ptr @arena, i64 %lower
  %b = load ptr, ptr %ptr, align 8
  br label %walk
end:
  ret ptr %result
}
";
