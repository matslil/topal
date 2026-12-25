# Process counts during program replacement

## TK-LINUX-PROCESS-COUNT-001

TK-DEC-447 maps the [Linux account walk](../knowledge/x86_64/abi-and-entry.md#lk-x64-nproc-001--process-count-on-ordinary-exec)
to a portable decision on a single observation. The owner supplies the
initial namespace, task namespace and real user. Namespace labels are
positive and account labels are nonnegative. They identify kernel
accounts, independent of how a process would print a user ID.

Each row holds namespace, user, signed count, parent, creator account
in that parent and stored ceiling. Start at the task's account. Require
each following row to match the preceding parent and creator. Only the
initial namespace ends the chain, with zero in the three unused fields.
Reject a repeated namespace. Missing or inconsistent rows leave the
answer unknown even when an earlier row alone would establish excess.
The owner supplies a complete bounded chain from trusted records.

The target supplies the maximum signed long. Accept a soft limit within
the corresponding unsigned range and cap it at that maximum. Check the
first count against this value. For each parent replace the bound with
the preceding stored ceiling, already in the nonnegative signed range.
For instance, a child with four threads and a limit of four can have a
parent with six against six. Seven in that parent is over the limit.
Any negative representable count also indicates excess. Values outside
the signed count range leave the answer unknown. An initial namespace
with user zero follows the same comparison when a check is pending.

## TK-X64-EXEC-ACCOUNT-001

TK-DEC-448 gives the [admission decision](exec-input.md#tk-x64-exec-admission-001)
a serialized task owner. Retain the running image, positive attempt
number, initial and current namespaces, account and pending flag.
Copy the name once. Only a copied name and a pending flag request a
count. Bind that observation to the image, attempt, both namespaces,
account and native signed maximum. Other targets can bind their own
widths, image identities and error codes to the portable calculation.

The owner keeps one current attempt. Recheck the whole state and running
image before settlement. A displaced attempt has no effect. Retire a
current attempt by advancing its number even on failure or incomplete
evidence. Preserve the flag on a name error, unresolved check or
`EAGAIN`. Clear it on admission before search. A receipt for an earlier
attempt cannot decide a new one on the same image.

## TK-X64-EXEC-RETRY-001

TK-DEC-449 connects the result to the [running image](repeated-static-exec.md#tk-vfs-process-image-001)
and existing local lookup. Adopt the returned state even on a failed
attempt. Obtain the state with `step-account`. Return a result through
`program-result` only after matching the installed state and the running
identity. This check also applies to a saved error for the same image.
A subsequent missing file or permission error leaves the clear in
effect. A new attempt after excess requires a fresh observation.
Neither a counter receipt nor an admitted name grants file access.

Only the live owner can assign fresh numbers, serialize attempts,
maintain charges, establish consistent credentials and limits, discard
old reports and commit a transition. A credential or account change
must invalidate outstanding work. The model does not provide those
services, establish who sets the flag, or implement resource syscalls.
