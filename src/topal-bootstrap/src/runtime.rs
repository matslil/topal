//! LLVM definitions private to the bootstrap compiler. Strings have an
//! eight-byte byte count and an immutable tail. Products store pointers.
//! All sizes originate in bounded input, literals, or checked allocations.
pub const SUPPORT: &str = r"
@arena = internal global [134217728 x i8] zeroinitializer, align 8
@used = internal global i64 0, align 8
declare void @exhausted() noreturn

define internal ptr @reserve(i64 %bytes) {
  %before = load i64, ptr @used, align 8
  %plus = add i64 %bytes, 7
  %size = and i64 %plus, -8
  %remaining = sub i64 134217728, %before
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

define internal ptr @character(ptr %input, i64 %index) {
  %offset = add i64 %index, 8
  %from = getelementptr i8, ptr %input, i64 %offset
  %value = load i8, ptr %from
  %out = call ptr @reserve(i64 9)
  store i64 1, ptr %out, align 8
  %slot = getelementptr i8, ptr %out, i64 8
  store i8 %value, ptr %slot
  ret ptr %out
}

define internal i1 @equal(ptr %a, ptr %b) {
entry:
  %n = load i64, ptr %a, align 8
  %m = load i64, ptr %b, align 8
  %same = icmp eq i64 %n, %m
  br i1 %same, label %loop, label %no
loop:
  %i = phi i64 [0, %entry], [%next, %body]
  %more = icmp ult i64 %i, %n
  br i1 %more, label %body, label %yes
body:
  %offset = add i64 %i, 8
  %p = getelementptr i8, ptr %a, i64 %offset
  %q = getelementptr i8, ptr %b, i64 %offset
  %x = load i8, ptr %p
  %y = load i8, ptr %q
  %test = icmp eq i8 %x, %y
  %next = add i64 %i, 1
  br i1 %test, label %loop, label %no
yes:
  ret i1 true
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

define internal ptr @join(ptr %a, ptr %b) {
  %n = load i64, ptr %a, align 8
  %m = load i64, ptr %b, align 8
  %size = add i64 %n, %m
  %bytes = add i64 %size, 8
  %result = call ptr @reserve(i64 %bytes)
  store i64 %size, ptr %result, align 8
  call void @copy(ptr %result, ptr %a, i64 %n)
  %tail = getelementptr i8, ptr %result, i64 %n
  call void @copy(ptr %tail, ptr %b, i64 %m)
  ret ptr %result
}
";
