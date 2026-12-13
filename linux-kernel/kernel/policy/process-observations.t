use language (version is v0.1)

# TK-LINUX-PROCESS-OBSERVATION-001. Both observations come from one
# prepared owner snapshot. The tuple is (process, thread, parent).
# No cursor, image, descriptor or user-supplied identity participates.
consistent? is fn (pid : Int, live : Optional Int) -> Boolean
  live
    None then pid = 1
    Some child then ((child >= 2) and (child <= 2147483647)) and ((pid = 1) or (pid = child))

active-ids is fn (pid : Int, live : Optional Int) -> Optional (Int, Int, Int)
  missing : Optional (Int, Int, Int) is None
  consistent? (pid, live)
    false then missing
    true then Some (pid, pid, parent-of pid)

parent-of is fn (pid : Int) -> Int
  pid = 1
    true then 0
    false then 1

pub retained-ids is fn (view : Record (active : Optional Int, live-child : Optional Int)) -> Optional (Int, Int, Int)
  missing : Optional (Int, Int, Int) is None
  view active
    None then missing
    Some pid then active-ids (pid, view live-child)
