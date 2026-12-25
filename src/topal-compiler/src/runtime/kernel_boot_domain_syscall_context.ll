; Private compiled process producer: topal_bootstrap_storage+512. These are
; existing producer fields, not a context supplied by the application. Caller
; phase/interpretation/owned IST prerequisites remain separate obligations.
@topal_bootstrap_storage = external global i8

define internal i1 @d.syscall_kernel_context(i64 %root,i64 %sp) nounwind noinline noredzone noimplicitfloat {
  %ctx = getelementptr i8,ptr @topal_bootstrap_storage,i64 512
  %state = call i64 @d.local(ptr %ctx,i64 0)
  %continuation = call i64 @d.local(ptr %ctx,i64 1)
  %parent = call i64 @d.local(ptr %ctx,i64 2)
  %process = call i64 @d.local(ptr %ctx,i64 3)
  %self = call i64 @d.local(ptr %ctx,i64 32)
  %user_sp = call i64 @d.local(ptr %ctx,i64 51)
  %live = icmp eq i64 %state,1
  %same_self = icmp eq i64 %self,ptrtoint (ptr getelementptr (i8,ptr @topal_bootstrap_storage,i64 512) to i64)
  %same_root = icmp eq i64 %process,%root
  %a = and i1 %live,%same_self
  %header = and i1 %a,%same_root
  br i1 %header,label %user_owner,label %bad
user_owner:
  ; Keep every existing whole-owner and saved USER-stack mapping check.
  ; This does not reinterpret that USER view as a privileged stack owner.
  %user_owned = call i1 @d.user_context(i64 %root,i64 %user_sp)
  br i1 %user_owned,label %parent_owner,label %bad
parent_owner:
  %token = getelementptr i8,ptr @topal_x86_frame_root_tokens_v1,i64 {{BOOTSTRAP_TOKEN}}
  %bootstrap = call i64 @d.owner(ptr %token,i64 5,i64 1)
  %same_parent = icmp eq i64 %parent,%bootstrap
  br i1 %same_parent,label %stack,label %bad
stack:
  ; Initial adapter resource geometry; retained producer and session binding
  ; is required in addition to these range and complete translation checks.
  %cont_low = icmp uge i64 %continuation,{{CONTINUATION_MIN}}
  %cont_high = icmp ule i64 %continuation,{{STACK_END}}
  %cont_bits = and i64 %continuation,15
  %cont_aligned = icmp eq i64 %cont_bits,8
  ; Eight-byte ABI padding plus the call's return word. Both are charged
  ; against the original saved-resume-to-interrupted-SP depth allowance.
  %callee_entry = sub i64 %continuation,16
  %sp_low = icmp uge i64 %sp,{{STACK_START}}
  %sp_high = icmp ule i64 %sp,%callee_entry
  %sp_end = icmp ult i64 %sp,{{STACK_END}}
  %sp_bits = and i64 %sp,7
  %sp_aligned = icmp eq i64 %sp_bits,0
  %depth = sub i64 %continuation,%sp
  %depth_ok = icmp ule i64 %depth,{{CALL_STACK_BYTES}}
  %b = and i1 %cont_low,%cont_high
  %c = and i1 %cont_aligned,%sp_low
  %d = and i1 %sp_high,%sp_end
  %bc = and i1 %b,%c
  %de = and i1 %d,%sp_aligned
  %window = and i1 %bc,%de
  %view = and i1 %window,%depth_ok
  br i1 %view,label %mapping,label %bad
mapping:
  ; Follow the root only after the actual owner/current-root admission. Ignore
  ; accessed at nonleaves and accessed/dirty at the leaf; keep other bits exact.
  call void asm sideeffect "lfence","~{memory},~{dirflag},~{fpsr},~{flags}"()
  %l4 = call i64 @d.read(i64 %root)
  %l3_at = add i64 %root,4096
  %l3 = call i64 @d.read(i64 %l3_at)
  %l2_at = add i64 %root,8192
  %l2 = call i64 @d.read(i64 %l2_at)
  %l4_normal = and i64 %l4,-33
  %l3_normal = and i64 %l3,-33
  %l2_normal = and i64 %l2,-97
  %want_l4 = or i64 %l3_at,7
  %want_l3 = or i64 %l2_at,7
  %l4_ok = icmp eq i64 %l4_normal,%want_l4
  %l3_ok = icmp eq i64 %l3_normal,%want_l3
  %l2_ok = icmp eq i64 %l2_normal,131
  %levels = and i1 %l4_ok,%l3_ok
  %all = and i1 %levels,%l2_ok
  ret i1 %all
bad:
  ret i1 false
}
