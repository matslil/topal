@topal_x86_frame_context_v1 = external global i8
@topal_x86_frame_registry_v1 = external global i8
@topal_x86_frame_table_v1 = external global i8
@topal_x86_frame_root_tokens_v1 = external global i8

define internal void @d.owner_require(i1 %ok) nounwind noinline noredzone noimplicitfloat {
  br i1 %ok,label %done,label %stop
stop:
  call void @d.park()
  unreachable
done:
  ret void
}
define internal i1 @d.user_context(i64 %root,i64 %sp) nounwind noinline noredzone noimplicitfloat {
  %mode = call i64 @d.load(i64 20)
  %ready = call i64 @d.load(i64 24)
  %user_mode = icmp eq i64 %mode,2
  %published = icmp eq i64 %ready,1
  %eligible = and i1 %user_mode,%published
  br i1 %eligible,label %owners,label %bad
owners:
{{SOURCE_OWNERS}}
  %root_at = call i64 @d.load(i64 22)
  %stack_at = call i64 @d.load(i64 23)
  %upper = add i64 %owner4,4096
  %same_root = icmp eq i64 %root_at,%owner1
  %same_stack = icmp eq i64 %stack_at,%upper
  %current = icmp eq i64 %root,%owner1
  %low_sp = icmp uge i64 %sp,8380416
  %high_sp = icmp ult i64 %sp,8388608
  %low_at = add i64 %owner1,20464
  %high_at = add i64 %owner1,20472
  %low_leaf = call i64 @d.read(i64 %low_at)
  %high_leaf = call i64 @d.read(i64 %high_at)
  %normal_low = and i64 %low_leaf,-97
  %normal_high = and i64 %high_leaf,-97
  %want_low = or i64 %owner4,-9223372036854775801
  %want_high = or i64 %upper,-9223372036854775801
  %mapped_low = icmp eq i64 %normal_low,%want_low
  %mapped_high = icmp eq i64 %normal_high,%want_high
  %a = and i1 %same_root,%same_stack
  %b = and i1 %low_sp,%high_sp
  %c = and i1 %mapped_low,%mapped_high
  %ab = and i1 %a,%b
  %abc = and i1 %ab,%c
  %all = and i1 %abc,%current
  ret i1 %all
bad:
  ret i1 false
}
