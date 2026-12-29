use language (version is v0.1)

# TOPAL-TYPE-BOOLEAN-LOGIC-001. Operands arrive in source order.
# Only checked tokens select instructions. No source name becomes
# a symbol or an instruction template.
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

logic is fn ((phase : String, word : String, left : String, code : String, symbol : String)) -> (String, String, String, String)
  phase
    = "header" then header (word, symbol)
    = "error" then ("error", "", "", "")
    = "done" then ("error", "", "", "")
    otherwise scan (phase, word, left, code, symbol)

# The platform adapter prints the complete display record. Keep the
# computed Boolean distinct from the representation at the boundary.
target is fn (body : String) -> String
  preamble is ir"target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-unknown-linux-gnu"
"ir
  preamble concat body

emit is fn ((value : String, code : String)) -> String
  records is ir"@yes = private constant {i64, [5 x i8]} {i64 5, [5 x i8] c"true\0A"}, align 8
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
  target (records concat code concat "ret i1 " concat value concat ending)

complete is fn ((phase : String, word : String, left : String, code : String)) -> String
  phase
    = "done" then emit (left, code)
    otherwise ""

logic-result is fn ((phase : String, word : String, left : String, code : String)) -> String
  phase
    = "done" then emit (left, code)
    otherwise complete (finish (token (phase, word, left, code)))

# TOPAL-STRING-CONCAT-001. A source argument remains a runtime value.
# The result is private to one process. Its header records just the
# bytes written, never the capacity. Failure precedes the output call.
transform is fn (instructions : String) -> String
  support is "@storage = internal global {i64, [1048576 x i8]} zeroinitializer, align 8
declare void @exhausted() noreturn
define internal void @put(i8 %byte) {
  %used = load i64, ptr @storage, align 8
  %fits = icmp ult i64 %used, 1048576
  br i1 %fits, label %write, label %full
full:
  call void @exhausted()
  unreachable
write:
  %offset = add i64 %used, 8
  %slot = getelementptr i8, ptr @storage, i64 %offset
  store i8 %byte, ptr %slot
  %next = add i64 %used, 1
  store i64 %next, ptr @storage, align 8
  ret void
}
define internal void @literal([1 x i8] %data) {
  %byte = extractvalue [1 x i8] %data, 0
  call void @put(i8 %byte)
  ret void
}
define internal void @copy(ptr %input) {
entry:
  %size = load i64, ptr %input, align 8
  br label %test
test:
  %i = phi i64 [0, %entry], [%next, %body]
  %more = icmp ult i64 %i, %size
  br i1 %more, label %body, label %done
body:
  %offset = add i64 %i, 8
  %slot = getelementptr i8, ptr %input, i64 %offset
  %byte = load i8, ptr %slot
  call void @put(i8 %byte)
  %next = add i64 %i, 1
  br label %test
done:
  ret void
}
define ptr @solve(ptr %input) {
"
  target (support concat instructions concat "  ret ptr @storage
}
")

# Each input scalar in this profile is one ASCII byte. Only ordinary
# untagged literals are admitted here. Quotation ends the token and a
# backslash has no escape semantics in Topal.
literal-byte is fn (symbol : String) -> String
  symbol
    = "\" then "\5C"
    otherwise symbol

quoted is fn ((code : String, symbol : String)) -> (String, String, String, String)
  symbol
    = q"""q then ("after", "", "", code)
    = "
" then ("error", "", "", "")
    otherwise ("quoted", "", "", code concat q"  call void @literal([1 x i8] c""q concat (literal-byte symbol) concat q"")
"q)

source-part is fn ((word : String, code : String)) -> (String, String, String, String)
  word
    = "source" then ("after", "", "", code concat "  call void @copy(ptr %input)
")
    otherwise ("error", "", "", "")

begin-quote is fn ((word : String, code : String)) -> (String, String, String, String)
  word
    = "" then ("quoted", "", "", code)
    otherwise ("error", "", "", "")

finish-part is fn ((phase : String, word : String, left : String, code : String)) -> (String, String, String, String)
  phase
    = "after" then ("end", "", "", code)
    otherwise ("error", "", "", "")

separator is fn ((phase : String, word : String, left : String, code : String)) -> (String, String, String, String)
  phase
    = "after" then ("join", "", "", code)
    otherwise ("error", "", "", "")

piece is fn ((word : String, code : String, symbol : String)) -> (String, String, String, String)
  symbol
    = " " then separator (source-part (word, code))
    = "
" then finish-part (source-part (word, code))
    = q"""q then begin-quote (word, code)
    otherwise ("piece", word concat symbol, "", code)

join-word is fn ((word : String, code : String)) -> (String, String, String, String)
  word
    = "concat" then ("piece", "", "", code)
    otherwise ("error", "", "", "")

join-next is fn ((word : String, code : String, symbol : String)) -> (String, String, String, String)
  symbol
    = " " then join-word (word, code)
    otherwise ("join", word concat symbol, "", code)

after-part is fn ((code : String, symbol : String)) -> (String, String, String, String)
  symbol
    = " " then ("join", "", "", code)
    = "
" then ("end", "", "", code)
    otherwise ("error", "", "", "")

signature is fn (line : String) -> (String, String, String, String)
  line
    = "solve is fn (source : String) -> String" then ("indent", "", "", "")
    otherwise ("error", "", "", "")

declaration is fn ((line : String, symbol : String)) -> (String, String, String, String)
  symbol
    = "
" then signature line
    otherwise ("signature", line concat symbol, "", "")

space is fn (spaces : String) -> (String, String, String, String)
  spaces
    = "  " then ("piece", "", "", "")
    otherwise ("indent", spaces, "", "")

indent is fn ((spaces : String, symbol : String)) -> (String, String, String, String)
  symbol
    = " " then space (spaces concat symbol)
    otherwise ("error", "", "", "")

maybe-signature is fn (word : String) -> (String, String, String, String)
  word
    = "" then ("signature", "s", "", "")
    otherwise ("first", word concat "s", "", "")

first-symbol is fn ((word : String, symbol : String)) -> (String, String, String, String)
  symbol
    = "s" then maybe-signature word
    otherwise scan ("first", word, "", "", symbol)

advance is fn ((phase : String, word : String, left : String, code : String), symbol : String) -> (String, String, String, String)
  phase
    = "first" then first-symbol (word, symbol)
    = "signature" then declaration (word, symbol)
    = "indent" then indent (word, symbol)
    = "piece" then piece (word, code, symbol)
    = "quoted" then quoted (code, symbol)
    = "after" then after-part (code, symbol)
    = "join" then join-next (word, code, symbol)
    = "end" then ("error", "", "", "")
    otherwise logic (phase, word, left, code, symbol)

return-part is fn ((phase : String, word : String, left : String, code : String)) -> String
  phase
    = "after" then transform code
    otherwise ""

result is fn ((phase : String, word : String, left : String, code : String)) -> String
  phase
    = "end" then transform code
    = "after" then transform code
    = "piece" then return-part (source-part (word, code))
    otherwise logic-result (phase, word, left, code)

solve is fn (source : String) -> String
  start is ("header", "", "", "")
  final is (unicode-scalar-characters source) fold start { state, character } state advance ("" concat character)
  result final
