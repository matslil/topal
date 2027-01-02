use language (version is v0.1)

keep is fn (item : ErrorCode) -> ErrorCode
  item

matches is fn (left : ErrorCode, right : ErrorCode) -> Boolean
  left = right

first-code : ErrorCode is keep (lang arithmetic out-of-range)
second-code is keep (lang arithmetic not-representable)
third-code is keep (lang arithmetic division-by-zero)
fourth-code is keep (lang arithmetic indeterminate)
closed is lang generator generator-closed
(first-code, second-code, third-code, fourth-code, closed, first-code matches first-code, first-code matches fourth-code)
