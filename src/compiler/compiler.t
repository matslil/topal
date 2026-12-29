use language (version is v0.1)

# TOPAL-TYPE-BOOLEAN-LOGIC-001. Operands arrive in source order.
# Only checked tokens select instructions. No source token becomes
# a symbol, an instruction template or a fragment of a literal.
binary is fn ((operation : String, left : String, right : String, code : String)) -> (String, String, String, String)
  next is left concat "v"
  line is next concat " = " concat operation concat " i1 " concat left concat ", " concat right concat "
"
  ("operator", "", next, code concat line)

operand is fn ((phase : String, left : String, right : String, code : String)) -> (String, String, String, String)
  phase
    = "first" then ("operator", "", "%v", code concat "%v = or i1 false, " concat right concat "
")
    = "not" then ("operator", "", "%v", code concat "%v = xor i1 true, " concat right concat "
")
    = "and" then binary ("and", left, right, code)
    = "or" then binary ("or", left, right, code)
    = "xor" then binary ("xor", left, right, code)
    otherwise ("error", "", "", "")

operation is fn ((phase : String, op : String, left : String, code : String)) -> (String, String, String, String)
  phase
    = "operator" then (op, "", left, code)
    otherwise ("error", "", "", "")

negation is fn (phase : String) -> (String, String, String, String)
  phase
    = "first" then ("not", "", "", "")
    otherwise ("error", "", "", "")

token is fn ((phase : String, word : String, left : String, code : String)) -> (String, String, String, String)
  word
    = "true" then operand (phase, left, "true", code)
    = "false" then operand (phase, left, "false", code)
    = "and" then operation (phase, "and", left, code)
    = "or" then operation (phase, "or", left, code)
    = "xor" then operation (phase, "xor", left, code)
    = "not" then negation phase
    otherwise ("error", "", "", "")

finish is fn ((phase : String, word : String, left : String, code : String)) -> (String, String, String, String)
  phase
    = "operator" then ("done", "", left, code)
    otherwise ("error", "", "", "")

scan is fn ((phase : String, word : String, left : String, code : String, symbol : String)) -> (String, String, String, String)
  symbol
    = " " then token (phase, word, left, code)
    = "
" then finish (token (phase, word, left, code))
    otherwise (phase, word concat symbol, left, code)

context is fn (line : String) -> (String, String, String, String)
  line
    = "use language (version is v0.1)" then ("first", "", "", "")
    otherwise ("error", "", "", "")

header is fn ((line : String, symbol : String)) -> (String, String, String, String)
  symbol
    = "
" then context line
    otherwise ("header", line concat symbol, "", "")

advance is fn ((phase : String, word : String, left : String, code : String), symbol : String) -> (String, String, String, String)
  phase
    = "header" then header (word, symbol)
    = "error" then ("error", "", "", "")
    = "done" then ("error", "", "", "")
    otherwise scan (phase, word, left, code, symbol)

# The platform adapter prints the complete display record. Keep the
# computed Boolean distinct from the representation at the boundary.
emit is fn ((value : String, code : String)) -> String
  preamble is ir"target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-unknown-linux-gnu"
@yes = private constant {i64, [5 x i8]} {i64 5, [5 x i8] c"true\0A"}, align 8
@no = private constant {i64, [6 x i8]} {i64 6, [6 x i8] c"false\0A"}, align 8
define i1 @answer() {
"ir
  ending is "
}
define ptr @solve(ptr %input) {
%value = call i1 @answer()
%record = select i1 %value, ptr @yes, ptr @no
ret ptr %record
}
"
  preamble concat code concat "ret i1 " concat value concat ending

complete is fn ((phase : String, word : String, left : String, code : String)) -> String
  phase
    = "done" then emit (left, code)
    otherwise ""

result is fn ((phase : String, word : String, left : String, code : String)) -> String
  phase
    = "done" then emit (left, code)
    otherwise complete (finish (token (phase, word, left, code)))

solve is fn (source : String) -> String
  start is ("header", "", "", "")
  final is (unicode-scalar-characters source) fold start { state, character } state advance ("" concat character)
  result final
