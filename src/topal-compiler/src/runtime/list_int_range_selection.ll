define internal ptr @topal.runtime.list.int.select.value.range(ptr %source, ptr %range) nounwind noinline {
entry:
  %result = call ptr @topal.runtime.list.int.select.range(ptr %source, ptr %range, i1 false)
  ret ptr %result
}

define internal ptr @topal.runtime.list.int.select.index.range(ptr %source, ptr %range) nounwind noinline {
entry:
  %result = call ptr @topal.runtime.list.int.select.range(ptr %source, ptr %range, i1 true)
  ret ptr %result
}

define internal ptr @topal.runtime.list.int.select.range(ptr %source, ptr %range, i1 %indexes) nounwind noinline {
entry:
  ; TOPAL-COMPILER-RANGE-SELECTION-001. Membership only reads its
  ; candidate. Keep one positive single-limb index local to this call.
  ; Zero and larger positions keep the general exact conversion.
  %small.index = alloca { i64, i64, [1 x i32] }, align 8
  %length = getelementptr %topal.IntStorage, ptr %small.index, i32 0, i32 1
  %limb = getelementptr %topal.IntStorage, ptr %small.index, i32 0, i32 2, i64 0
  store i64 0, ptr %small.index, align 8
  store i64 1, ptr %length, align 8
  br label %loop

loop:
  %current = phi ptr [ %source, %entry ], [ %next, %advance ]
  %head = phi ptr [ null, %entry ], [ %next.head, %advance ]
  %previous = phi ptr [ null, %entry ], [ %next.previous, %advance ]
  %index = phi i64 [ 0, %entry ], [ %next.index, %advance ]
  %free = phi ptr [ null, %entry ], [ %next.free, %advance ]
  %available = phi i64 [ 0, %entry ], [ %next.available, %advance ]
  %empty = icmp eq ptr %current, null
  br i1 %empty, label %done, label %visit

visit:
  %value.address = getelementptr %topal.ListStorage, ptr %current, i32 0, i32 0
  %value = load ptr, ptr %value.address, align 8
  %next.address = getelementptr %topal.ListStorage, ptr %current, i32 0, i32 1
  %next = load ptr, ptr %next.address, align 8
  br i1 %indexes, label %by.index, label %by.value

by.index:
  %positive = icmp ne i64 %index, 0
  %fits = icmp ult i64 %index, 4294967296
  %single = and i1 %positive, %fits
  br i1 %single, label %local.index, label %general.index

local.index:
  %low = trunc i64 %index to i32
  store i32 %low, ptr %limb, align 4
  br label %test

general.index:
  %index.value = call ptr @topal.runtime.int.from.u64(i64 %index)
  br label %test

by.value:
  br label %test

test:
  %candidate = phi ptr [ %small.index, %local.index ], [ %index.value, %general.index ], [ %value, %by.value ]
  %keep = call i1 @topal.runtime.range.int.contains(ptr %range, ptr %candidate)
  br i1 %keep, label %selected, label %skipped

skipped:
  br label %advance

selected:
  ; A block holds 64 private two-pointer nodes. Only matching entries
  ; consume space. Never read or link a slot beyond the initialized tail.
  %full = icmp eq i64 %available, 0
  br i1 %full, label %allocate, label %initialize

allocate:
  %block = call ptr @topal.platform.allocate(i64 1024)
  br label %initialize

initialize:
  %node = phi ptr [ %free, %selected ], [ %block, %allocate ]
  %capacity = phi i64 [ %available, %selected ], [ 64, %allocate ]
  %unused = sub i64 %capacity, 1
  %following = getelementptr %topal.ListStorage, ptr %node, i64 1
  %node.value.address = getelementptr %topal.ListStorage, ptr %node, i32 0, i32 0
  store ptr %value, ptr %node.value.address, align 8
  %node.next.address = getelementptr %topal.ListStorage, ptr %node, i32 0, i32 1
  store ptr null, ptr %node.next.address, align 8
  %has.previous = icmp ne ptr %previous, null
  br i1 %has.previous, label %link, label %first

first:
  br label %selected.merge

link:
  %previous.next.address = getelementptr %topal.ListStorage, ptr %previous, i32 0, i32 1
  store ptr %node, ptr %previous.next.address, align 8
  br label %selected.merge

selected.merge:
  %selected.head = phi ptr [ %node, %first ], [ %head, %link ]
  br label %advance

advance:
  %next.head = phi ptr [ %head, %skipped ], [ %selected.head, %selected.merge ]
  %next.previous = phi ptr [ %previous, %skipped ], [ %node, %selected.merge ]
  %next.free = phi ptr [ %free, %skipped ], [ %following, %selected.merge ]
  %next.available = phi i64 [ %available, %skipped ], [ %unused, %selected.merge ]
  %next.index = add i64 %index, 1
  br label %loop

done:
  ret ptr %head
}
