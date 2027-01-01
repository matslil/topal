use language (version is v0.1)

# Functions and local bindings use validated names in distinct
# LLVM namespaces. Only checked operators select instructions.
target is fn (body : String) -> String
  preamble is ir"target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-unknown-linux-gnu"
source_filename = "stdin.t"
"ir
  preamble concat body

# Source reader. A line ends only outside a literal. The token sequence
# keeps punctuation and layout separate from the contents of strings.
hd is fn (xs : List String) -> String
  xs
    Empty then ""
    Entry (x, rest) then x

tl is fn (xs : List String) -> List String
  xs
    Empty then xs
    Entry (x, rest) then rest

second is fn (xs : List String) -> String
  hd (tl xs)

skip-two is fn (xs : List String) -> List String
  tl (tl xs)

third is fn (xs : List String) -> String
  hd (skip-two xs)

more is fn (xs : List String) -> List String
  tl (skip-two xs)

reverse-step is fn (xs : List String, x : String) -> List String
  xs prepend x

prepend-all is fn ((out : List String, tokens : List String)) -> List String
  tokens fold out { state, x } state reverse-step x

ordered is fn (xs : List String) -> List String
  nil is Empty String
  xs fold nil { acc, x } acc reverse-step x

# Decimal lengths are target text. Carry proceeds from the least
# significant character. The empty counter represents zero.
next-digit is fn (digit : String) -> String
  digit
    = "0" then "1"
    = "1" then "2"
    = "2" then "3"
    = "3" then "4"
    = "4" then "5"
    = "5" then "6"
    = "6" then "7"
    = "7" then "8"
    otherwise "9"

carry-digit is fn ((digits : String, digit : String)) -> (String, String)
  digit
    = "9" then (digits concat "0", "carry")
    otherwise (digits concat (next-digit digit), "")

increment-step is fn ((digits : String, carry : String), digit : String) -> (String, String)
  carry
    = "carry" then carry-digit (digits, digit)
    otherwise (digits concat digit, "")

increment-end is fn ((digits : String, carry : String)) -> String
  carry
    = "carry" then digits concat "1"
    otherwise digits

increment-many is fn (digits : String) -> String
  initial is ("", "carry")
  final is (unicode-scalar-characters digits) fold initial { state, ch } state increment-step ("" concat ch)
  increment-end final

# Most token byte counts and local instruction numbers fit in one
# digit. Use the existing immutable digit constants instead of building
# a scalar stream and a carry pair for each of those increments.
increment-width is fn (digits : String) -> String
  digits byte-count Utf8
    = 1 then next-digit digits
    otherwise increment-many digits

increment is fn (digits : String) -> String
  digits
    = "" then "1"
    = "9" then "01"
    otherwise increment-width digits

flip-byte is fn (digits : String, digit : String) -> String
  digit concat digits

reverse-text is fn (text : String) -> String
  initial is ""
  (unicode-scalar-characters text) fold initial { state, ch } state flip-byte ("" concat ch)

decimal is fn (digits : String) -> String
  digits
    = "" then "0"
    otherwise reverse-text digits

escape-byte is fn (symbol : String) -> String
  symbol
    = q"""q then "\22"
    = "\" then "\5C"
    = "
" then "\0A"
    otherwise symbol

# Count the original UTF-8 bytes before escaping LLVM syntax. A
# scalar always occupies one to four bytes, even inside a grapheme.
advance-width is fn ((digits : String, symbol : String)) -> String
  first is increment digits
  symbol byte-count Utf8
    = 1 then first
    = 2 then increment first
    = 3 then increment (increment first)
    otherwise increment (increment (increment first))

literal-step is fn ((digits : String, bytes : String), symbol : String) -> (String, String)
  (advance-width (digits, symbol), bytes concat (escape-byte symbol))

constant is fn ((digits : String, bytes : String)) -> String
  length is decimal digits
  array is "[" concat length concat " x i8]"
  "private constant {i64, " concat array concat "} {i64 " concat length concat ", " concat array concat q" c""q concat bytes concat q""}, align 8
"q

encode is fn (raw : String) -> String
  initial is ("", "")
  final is (unicode-scalar-characters raw) fold initial { state, ch } state literal-step ("" concat ch)
  raw
    = "" then "/empty-string"
    otherwise constant final

word-end is fn ((pending : String, tokens : List String)) -> List String
  pending
    = "" then tokens
    otherwise tokens prepend pending

slash is fn ((pending : String, tokens : List String, symbol : String)) -> (String, List String)
  symbol
    = "=" then (pending concat "/=", tokens prepend "code")
    = "%" then (pending concat "/%", tokens prepend "code")
    = " " then ("", (word-end (pending, tokens)) prepend "/" prepend "code")
    = "," then ("", (word-end (pending, tokens)) prepend "/" prepend symbol prepend "code")
    = ")" then ("", (word-end (pending, tokens)) prepend "/" prepend symbol prepend "code")
    = "
" then ("", (word-end (pending, tokens)) prepend "/" prepend symbol prepend "indent")
    otherwise ("", tokens prepend "bad")

# Literal contents and comments preserve Unicode. Tags are source
# identifiers, so keep them ASCII until NFC validation is available.
tag-scalar is fn (status : String, symbol : String) -> String
  symbol byte-count Utf8
    = 1 then status
    otherwise "bad"

open-text is fn ((tag : String, tokens : List String)) -> (String, List String)
  mode is (unicode-scalar-characters tag) fold "literal" { state, ch } state tag-scalar ("" concat ch)
  ("", tokens prepend tag prepend mode)

# Decide on two scalars. Repacking the whole fold state into
# temporary call arguments for each source character fills the arena.
ordinary-action is fn (symbol : String) -> String
  symbol
    = " " then "space"
    = "[" then "bad"
    = "]" then "bad"
    = "/" then "slash-start"
    = "(" then "punctuation"
    = ")" then "punctuation"
    = "{" then "punctuation"
    = "}" then "punctuation"
    = "," then "punctuation"
    = q"""q then "open"
    = "#" then "end-code"
    = "
" then "break"
    otherwise "word"

closed-text is fn ((body : String, tokens : List String)) -> (String, List String)
  ("", tokens prepend "/text" prepend body prepend "code")

maybe-close is fn ((body : String, tag : String, tokens : List String)) -> (String, List String)
  tag
    = "" then closed-text (body, tokens)
    otherwise (body, tokens prepend "" prepend tag prepend "tag")

text-action is fn (symbol : String) -> String
  symbol
    = q"""q then "close"
    otherwise "literal"

check-tag is fn ((body : String, tag : String, candidate : String, tokens : List String)) -> (String, List String)
  candidate
    = tag then closed-text (body, tokens)
    otherwise (body, tokens prepend candidate prepend tag prepend "tag")

in-tag is fn ((body : String, tag : String, suffix : String, tokens : List String, symbol : String)) -> (String, List String)
  candidate is suffix concat symbol
  symbol
    = q"""q then (body concat q"""q concat suffix, tokens prepend "" prepend tag prepend "tag")
    otherwise check-tag (body, tag, candidate, tokens)

indent-action is fn (symbol : String) -> String
  symbol
    = " " then "indent"
    = "
" then "blank"
    = "#" then "comment-start"
    otherwise "first-token"

comment-action is fn (symbol : String) -> String
  symbol
    = "
" then "comment-end"
    otherwise "comment"

after-hash is fn ((tokens : List String, symbol : String)) -> (String, List String)
  symbol
    = " " then ("", tokens prepend "comment")
    otherwise ("", tokens prepend "bad")

# TOPAL-SYN-CONTEXT-001. Treat an initial hashbang as source data.
first-action is fn (symbol : String) -> String
  symbol
    = "#" then "initial-hash"
    otherwise indent-action symbol

first-hash is fn ((tokens : List String, symbol : String)) -> (String, List String)
  symbol
    = "!" then ("", tokens prepend "comment")
    otherwise after-hash (tokens, symbol)

lex-action is fn (mode : String, symbol : String) -> String
  mode
    = "start" then first-action symbol
    = "indent" then indent-action symbol
    = "code" then ordinary-action symbol
    = "literal" then text-action symbol
    = "comment" then comment-action symbol
    otherwise mode

first-token is fn ((out : List String, symbol : String)) -> (String, List String)
  action is ordinary-action symbol
  action
    = "punctuation" then ("", out prepend symbol prepend "code")
    = "open" then ("", out prepend "" prepend "literal")
    = "slash-start" then ("", out prepend "slash")
    = "word" then (symbol, out prepend "code")
    otherwise ("", out prepend "bad")

# TOPAL-BOOT-PROFILE-005. Keep the pending text and control stack
# as a pair. The stack starts with the mode. Only a literal needs
# its tag, and only a tentative closing delimiter needs a suffix.
# Tail entries are tokens. Never inspect a token as a mode or tag.
lex-step is fn ((pending : String, frame : List String), symbol : String) -> (String, List String)
  mode is hd frame
  tokens is tl frame
  action is mode lex-action symbol
  action
    = "word" then (pending concat symbol, frame)
    = "literal" then (pending concat symbol, frame)
    = "space" then ("", (word-end (pending, tokens)) prepend mode)
    = "punctuation" then ("", (word-end (pending, tokens)) prepend symbol prepend mode)
    = "break" then ("", (word-end (pending, tokens)) prepend symbol prepend "indent")
    = "indent" then (pending concat symbol, tokens prepend "indent")
    = "blank" then ("", tokens prepend "indent")
    = "first-token" then first-token (tokens prepend "/indent" prepend pending, symbol)
    = "initial-hash" then ("", tokens prepend "first-hash")
    = "first-hash" then first-hash (tokens, symbol)
    = "open" then open-text (pending, tokens)
    = "close" then maybe-close (pending, hd tokens, tl tokens)
    = "tag" then in-tag (pending, hd tokens, second tokens, skip-two tokens, symbol)
    = "slash-start" then (pending, tokens prepend "slash")
    = "slash" then slash (pending, tokens, symbol)
    = "end-code" then ("", (word-end (pending, tokens)) prepend "hash")
    = "comment-start" then ("", tokens prepend "hash")
    = "hash" then after-hash (tokens, symbol)
    = "comment" then (pending, frame)
    = "comment-end" then ("", tokens prepend symbol prepend "indent")
    otherwise ("", tokens prepend "bad")

# TOPAL-SYN-INDENT-001. A line marker carries the exact count as a
# run of spaces. Normalize the three supported block levels only after
# checking that an indent grows and a dedent returns to a known width.
width-step is fn ((spaces : String, expected : String, result : String), symbol : String) -> (String, String, String)
  next is spaces concat symbol
  spaces
    = expected then (next, expected, "code")
    otherwise (next, expected, result)

width-result is fn ((spaces : String, expected : String, result : String)) -> String
  result

deeper is fn ((outer : String, inner : String)) -> String
  initial is ("", outer, "bad")
  final is (unicode-scalar-characters inner) fold initial { state, ch } state width-step ("" concat ch)
  width-result final

new-block is fn ((outer : String, spaces : String, stack : List String, out : List String)) -> (String, String, List String, List String, List String)
  valid is deeper (outer, spaces)
  nil is Empty String
  outer
    = "" then ("code", spaces, nil, stack, out prepend "  ")
    otherwise (valid, outer, nil prepend spaces, stack, out prepend "    ")

fold-check is fn ((needle : String, test : String, before : String)) -> String
  needle
    = test then before
    otherwise "bad"

# Preserve the parent width across a nested local decision. A
# dedent may return only to a width still active in this block.
inner-width is fn ((outer : String, inner : List String, stack : List String, out : List String, spaces : String, parent : String, child : String)) -> (String, String, List String, List String, List String)
  spaces
    = parent then ("code", outer, (Empty String) prepend parent, stack, out prepend "    ")
    = child then ("code", outer, inner, stack, out prepend "      ")
    otherwise (fold-check (child, "", deeper (parent, spaces)), outer, (Empty String) prepend spaces prepend parent, stack, out prepend "      ")

check-width is fn ((outer : String, inner : List String, stack : List String, out : List String, spaces : String)) -> (String, String, List String, List String, List String)
  inner
    Empty then new-block (outer, spaces, stack, out)
    Entry (one, rest) then inner-width (outer, inner, stack, out, spaces, one, hd rest)

width is fn ((outer : String, inner : List String, stack : List String, out : List String, spaces : String)) -> (String, String, List String, List String, List String)
  spaces
    = "" then ("code", "", Empty String, stack, out)
    = outer then ("code", outer, Empty String, stack, out prepend "  ")
    otherwise check-width (outer, inner, stack, out, spaces)

line-break is fn ((outer : String, inner : List String, stack : List String, out : List String, symbol : String)) -> (String, String, List String, List String, List String)
  prior is hd out
  prior
    = "" then ("code", outer, inner, stack, out)
    = symbol then ("code", outer, inner, stack, out)
    otherwise ("code", outer, inner, stack, out prepend symbol)

outside-pair is fn ((outer : String, inner : List String, stack : List String, out : List String, x : String)) -> (String, String, List String, List String, List String)
  x
    = "/indent" then ("width", outer, inner, stack, out)
    otherwise line-break (outer, inner, stack, out, x)

# Parentheses continue the same expression. Braces retain a private
# separator between statements, including around comments and blank lines.
brace-break is fn (out : List String) -> List String
  prior is hd out
  prior
    = "{" then out
    = "," then out
    = "/line" then out
    otherwise out prepend "/line"

inner-break is fn ((closer : String, out : List String)) -> List String
  closer
    = "}" then brace-break out
    otherwise out

strip-break is fn (out : List String) -> List String
  prior is hd out
  prior
    = "/line" then tl out
    otherwise out

inside-pair is fn ((outer : String, inner : List String, stack : List String, out : List String, x : String)) -> (String, String, List String, List String, List String)
  x
    = "/indent" then ("skip", outer, inner, stack, out)
    otherwise ("code", outer, inner, stack, inner-break (hd stack, out))

line-marker is fn ((outer : String, inner : List String, stack : List String, out : List String, x : String)) -> (String, String, List String, List String, List String)
  stack
    Empty then outside-pair (outer, inner, stack, out, x)
    Entry (one, rest) then inside-pair (outer, inner, stack, out, x)

close-pair is fn ((outer : String, inner : List String, stack : List String, out : List String, x : String)) -> (String, String, List String, List String, List String)
  expected is hd stack
  x
    = expected then ("code", outer, inner, tl stack, out prepend x)
    otherwise ("bad", "", Empty String, stack, out)

# TOPAL-STRING-LITERAL-COMPOSE-001. Distinguish tokens from raw
# contents, including empty Strings and apparent layout markers.
literal-token is fn ((out : List String, text : String)) -> List String
  prior is hd out
  prior
    = "/text" then (skip-two out) prepend ((second out) concat text) prepend "/text"
    otherwise out prepend text prepend "/text"

literal-marker is fn (out : List String, x : String) -> (String, List String)
  x
    = "/text" then ("raw", out)
    otherwise ("", out prepend x)

encode-step is fn ((mode : String, out : List String), x : String) -> (String, List String)
  mode
    = "raw" then ("", out prepend (encode x) prepend q"""q)
    otherwise out literal-marker x

encoded is fn ((mode : String, out : List String)) -> List String
  mode
    = "" then out
    otherwise Empty String

encode-tokens is fn (tokens : List String) -> List String
  nil is Empty String
  initial is ("", nil)
  final is tokens fold initial { state, x } state encode-step x
  encoded final

# TOPAL-BOOT-PROFILE-005. Classify control tokens without packaging
# the four unchanged state fields for each ordinary source token.
layout-symbol is fn (x : String) -> String
  x
    = "/text" then x
    = "(" then x
    = "{" then x
    = ")" then x
    = "}" then x
    = "," then x
    = "/indent" then "line"
    = "
" then "line"
    otherwise ""

layout-action is fn (mode : String, x : String) -> String
  mode
    = "code" then layout-symbol x
    otherwise mode

layout-step is fn ((mode : String, outer : String, inner : List String, stack : List String, out : List String), x : String) -> (String, String, List String, List String, List String)
  action is mode layout-action x
  action
    = "" then (mode, outer, inner, stack, out prepend x)
    = "/text" then ("raw", outer, inner, stack, out)
    = "(" then (mode, outer, inner, stack prepend ")", out prepend x)
    = "{" then (mode, outer, inner, stack prepend "}", out prepend x)
    = ")" then close-pair (outer, inner, stack, out, x)
    = "}" then close-pair (outer, inner, stack, strip-break out, x)
    = "," then (mode, outer, inner, stack, (strip-break out) prepend x)
    = "line" then line-marker (outer, inner, stack, out, x)
    = "raw" then ("code", outer, inner, stack, literal-token (out, x))
    = "skip" then ("code", outer, inner, stack, out)
    = "width" then width (outer, inner, stack, out, x)
    otherwise ("bad", "", Empty String, stack, out)

balanced is fn ((expected : String, out : List String)) -> List String
  expected
    = "" then out
    otherwise Empty String

layout-end is fn ((mode : String, outer : String, inner : List String, stack : List String, out : List String)) -> List String
  expected is hd stack
  mode
    = "bad" then Empty String
    otherwise balanced (expected, out)

layout is fn (tokens : List String) -> List String
  nil is Empty String
  initial is ("code", "", nil, nil, nil)
  final is tokens fold initial { state, x } state layout-step x
  layout-end final

lex-end is fn ((pending : String, frame : List String)) -> List String
  mode is hd frame
  mode
    = "indent" then layout (ordered (tl frame))
    otherwise Empty String

raw-source is fn (source : String) -> List String
  nil is Empty String
  initial is ("", nil prepend "start")
  text is source concat "
"
  final is (unicode-scalar-characters text) fold initial { state, ch } state lex-step ("" concat ch)
  lex-end final

lex-source is fn (source : String) -> List String
  encode-tokens (raw-source source)

# Names and function signatures. s means String and l means List String.
# Juxtaposed field codes describe a flat positional product. Function
# entries have a separate input and result binding.
# The lexer cannot generate a triple slash. This keeps keys disjoint
# even from the internal /intern tokens of retained expression bodies.
# A key starts with three slashes. "take" marks the value after
# the first match, and "" freezes that value even when it is empty.
# The two fields travel in the fold accumulator without allocating
# List cells for each search through the current scope.
key-for is fn (name : String) -> String
  "///" concat name

table-step is fn ((needle : String, value : String), item : String) -> (String, String)
  needle
    = "" then (needle, value)
    = "take" then ("", item)
    = item then ("take", "")
    otherwise (needle, value)

table-value is fn ((needle : String, value : String)) -> String
  value

find-name is fn ((env : List String, key : String)) -> String
  initial is (key-for key, "")
  final is env fold initial { state, x } state table-step x
  table-value final

id-extra is fn (status : String) -> String
  status
    = "ok" then "ok"
    otherwise "bad"

id-letter-v is fn (status : String) -> String
  status
    = "" then "initial-v"
    otherwise "ok"

id-hyphen is fn (status : String) -> String
  status
    = "" then "bad"
    otherwise "ok"

capital is fn (symbol : String) -> String
  symbol
    = "A" then "ok"
    = "B" then "ok"
    = "C" then "ok"
    = "D" then "ok"
    = "E" then "ok"
    = "F" then "ok"
    = "G" then "ok"
    = "H" then "ok"
    = "I" then "ok"
    = "J" then "ok"
    = "K" then "ok"
    = "L" then "ok"
    = "M" then "ok"
    = "N" then "ok"
    = "O" then "ok"
    = "P" then "ok"
    = "Q" then "ok"
    = "R" then "ok"
    = "S" then "ok"
    = "T" then "ok"
    = "U" then "ok"
    = "V" then "ok"
    = "W" then "ok"
    = "X" then "ok"
    = "Y" then "ok"
    = "Z" then "ok"
    otherwise "bad"

continuation is fn (status : String, symbol : String) -> String
  status
    = "" then "bad"
    otherwise capital symbol

id-char is fn ((status : String, symbol : String)) -> String
  symbol
    = "a" then "ok"
    = "b" then "ok"
    = "c" then "ok"
    = "d" then "ok"
    = "e" then "ok"
    = "f" then "ok"
    = "g" then "ok"
    = "h" then "ok"
    = "i" then "ok"
    = "j" then "ok"
    = "k" then "ok"
    = "l" then "ok"
    = "m" then "ok"
    = "n" then "ok"
    = "o" then "ok"
    = "p" then "ok"
    = "q" then "ok"
    = "r" then "ok"
    = "s" then "ok"
    = "t" then "ok"
    = "u" then "ok"
    = "v" then id-letter-v status
    = "w" then "ok"
    = "x" then "ok"
    = "y" then "ok"
    = "z" then "ok"
    = "-" then id-hyphen status
    = "0" then id-extra status
    = "1" then id-extra status
    = "2" then id-extra status
    = "3" then id-extra status
    = "4" then id-extra status
    = "5" then id-extra status
    = "6" then id-extra status
    = "7" then id-extra status
    = "8" then id-extra status
    = "9" then id-extra status
    otherwise status continuation symbol

id-step is fn (status : String, symbol : String) -> String
  status
    = "bad" then "bad"
    otherwise id-char (status, symbol)

id-spelling is fn (word : String) -> String
  initial is ""
  final is (unicode-scalar-characters word) fold initial { state, ch } state id-step ("" concat ch)
  final
    = "initial-v" then "ok"
    otherwise final

id-name is fn (word : String) -> String
  word
    = "is" then "bad"
    = "then" then "bad"
    = "otherwise" then "bad"
    = "return" then "bad"
    = "fn" then "bad"
    = "concat" then "bad"
    = "byte-count" then "bad"
    = "fold" then "bad"
    = "prepend" then "bad"
    = "absolute" then "bad"
    = "not" then "bad"
    = "and" then "bad"
    = "or" then "bad"
    = "xor" then "bad"
    = "true" then "bad"
    = "false" then "bad"
    = "unicode-scalar-characters" then "bad"
    otherwise id-spelling word

vacant is fn ((env : List String, name : String)) -> String
  bound is find-name (env, name)
  bound
    = "" then id-name name
    otherwise "bad"

# TOPAL-TYPE-ENUM-001. The type code is delimited so a sequence
# of product fields retains the identity of every nominal type.
enum-size is fn ((env : List String, ty : String)) -> String
  find-name (env, "/size/" concat ty)

# Unpack the last field of each left-nested product first. A private
# product cell starts with an aligned pointer to its prefix. Read it
# directly at the cell address. Struct parameters use extractvalue.
project-field is fn ((name : String, path : String)) -> String
  name
    = "_" then ""
    otherwise "%x." concat name concat "=call ptr @r(ptr " concat path concat ")
"

# Reserve %p, %pp, ... for the successive prefixes of the first
# argument. Both unpacking and product reuse derive the same names.
prefix-path is fn (path : String) -> String
  path
    = "%arg" then "%p"
    otherwise path concat "p"

# Name the innermost left projection directly. Prefix reuse below must
# refer to the same operand, including inside a later product expression.
prefix-left is fn ((rest : List String, first : String, path : String)) -> String
  rest
    Empty then "%x." concat first
    Entry (one, others) then path

unpack is fn ((scope : List String, first : String, path : String, body : String), name : String) -> (List String, String, String, String)
  rest is tl scope
  next is prefix-left (rest, first, prefix-path path)
  code is body concat (project-field (name, path)) concat next concat "=load ptr,ptr " concat path concat "
"
  (rest, first, next, code)

unpack-end is fn ((scope : List String, first : String, path : String, body : String)) -> String
  body

single-parameter is fn (name : String) -> String
  name
    = "_" then ""
    = "" then ""
    otherwise "%x." concat name concat " = freeze ptr %arg
"

parameters is fn ((first : String, names : List String)) -> String
  initial is (names, first, "%arg", "")
  final is names fold initial { state, x } state unpack x
  names
    Empty then single-parameter first
    Entry (name, rest) then unpack-end final

reject-signature is fn (env : List String) -> (String, List String, String, List String, String, String, String, String, String)
  ("bad", env, "", env, "", "", "", "", "")

# A discard consumes a typed position but never introduces a name.
parameter-name is fn ((env : List String, x : String)) -> String
  x
    = "_" then "ok"
    otherwise vacant (env, x)

field-scope is fn ((env : List String, name : String, ty : String)) -> List String
  name
    = "_" then env
    otherwise env prepend ty prepend (key-for name)

# Retain a discarded right operand's classifier only for the header.
parameter-slot is fn (name : String) -> String
  name
    = "_" then "/discard"
    otherwise name

field-name is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  valid is parameter-name (env, x)
  valid
    = "ok" then ("colon", env, first, names, x, arg, right, out, pack)
    otherwise reject-signature env

add-field is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, ty : String)) -> (String, List String, String, List String, String, String, String, String, String)
  scope is field-scope (env, name, ty)
  first
    = "" then ("field", scope, name, names, "", ty, right, out, pack)
    otherwise ("field", scope, first, names prepend name, "", arg concat ty, right, out, pack)

start-field is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  x
    = ")" then ("arrow", env, first, names, "", "nullary", right, out, pack)
    = "(" then ("name", env, first, names, "", arg, right, out, "pack")
    otherwise field-name (phase, env, first, names, name, arg, right, out, pack, x)

ordinary-end is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  x
    = "," then ("right", env, first, names, "", arg, right, out, pack)
    = ")" then ("arrow", env, first, names, "", arg, right, out, pack)
    otherwise reject-signature env

end-package is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String)) -> (String, List String, String, List String, String, String, String, String, String)
  names
    Empty then reject-signature env
    Entry (one, others) then ("close", env, first, names, "", arg, right, out, pack)

package-end is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  x
    = "," then ("name", env, first, names, "", arg, right, out, pack)
    = ")" then end-package (phase, env, first, names, name, arg, right, out, pack)
    otherwise reject-signature env

after-field is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  pack
    = "pack" then package-end (phase, env, first, names, name, arg, right, out, pack, x)
    otherwise ordinary-end (phase, env, first, names, name, arg, right, out, pack, x)

# TOPAL-TYPE-OPTIONAL-CONSTRUCT-001. Keep each Optional classifier
# distinct from its payload even when the value is absent.
optional-of is fn (ty : String) -> String
  ty
    = "2" then "3"
    = "q" then "4"
    = "G" then "W"
    = "j" then "J"
    = "ij" then "P"
    = "is" then "5"
    = "i" then "I"
    = "s" then "S"
    = "b" then "B"
    = "u" then "U"
    otherwise ""

# A compound List or Optional occupies one field in a signature.
# Escape each inner delimiter once. Repeating the escape increases
# its length linearly with depth. A field never includes a source name.
quote-field is fn (prefix : String, ch : String) -> String
  ch
    = "_" then prefix concat "ev"
    = "e" then prefix concat "ey"
    otherwise prefix concat ch

wrapped-row is fn ((family : String, fields : String)) -> String
  prefix is "_" concat family
  body is (unicode-scalar-characters fields) fold prefix { prior, ch } prior quote-field ("" concat ch)
  body concat "_"

row-content is fn ((family : String, text : String, ch : String)) -> (String, String, String)
  ch
    = "_" then ("done", family, text)
    = "e" then ("escape", family, text)
    otherwise ("body", family, text concat ch)

row-escape is fn ((family : String, text : String, ch : String)) -> (String, String, String)
  ch
    = "v" then ("body", family, text concat "_")
    = "y" then ("body", family, text concat "e")
    otherwise ("bad", "", "")

row-letter is fn ((phase : String, family : String, text : String), ch : String) -> (String, String, String)
  phase
    = "body" then row-content (family, text, ch)
    = "escape" then row-escape (family, text, ch)
    = "tag" then (fold-check (ch, family, "body"), family, "")
    = "" then (fold-check (ch, "_", "tag"), family, "")
    otherwise ("bad", "", "")

row-finish is fn ((phase : String, family : String, text : String)) -> String
  phase
    = "done" then text
    otherwise ""

read-row is fn ((ty : String, family : String)) -> String
  initial is ("", family, "")
  final is (unicode-scalar-characters ty) fold initial { state, ch } state row-letter ("" concat ch)
  row-finish final

row-fields is fn ((ty : String, family : String)) -> String
  ty byte-count Utf8
    = 1 then ""
    = 2 then ""
    = 3 then ""
    otherwise read-row (ty, family)

optional-table is fn ((ty : String, child : String)) -> String
  child
    = "" then optional-of ty
    otherwise wrapped-row ("P", ty)

row-option is fn (ty : String) -> String
  child is row-fields (ty, "R")
  ty
    = "F" then wrapped-row ("P", ty)
    otherwise optional-table (ty, child)

embedded-fields is fn (ty : String) -> String
  payload is row-fields (ty, "P")
  payload
    = "" then row-fields (ty, "D")
    otherwise payload

row-family is fn (ty : String) -> String
  fields is row-fields (ty, "R")
  fields
    = "" then embedded-fields ty
    otherwise fields

# Compact exact classifiers for collections with an Int value.
# The payload for an Array is its full decimal extent.
collection-kind is fn (ty : String) -> String
  tag is row-fields (ty, "C")
  tag
    = "" then ""
    = "S" then tag
    = "B" then tag
    = "M" then tag
    otherwise "A"

payload-of is fn (ty : String) -> String
  ty
    = "3" then "2"
    = "4" then "q"
    = "c" then "Y"
    = "o" then "x"
    = "W" then "G"
    = "J" then "j"
    = "P" then "ij"
    = "5" then "is"
    = "I" then "i"
    = "S" then "s"
    = "B" then "b"
    = "U" then "u"
    otherwise row-fields (ty, "P")

optional-name is fn (name : String) -> String
  name
    = "Character" then "3"
    = "Rational" then "4"
    = "Error" then "c"
    = "SourceLocation" then "o"
    = "Int" then "I"
    = "String" then "S"
    = "Boolean" then "B"
    = "Unit" then "U"
    otherwise ""

# The classifier code is part of every overload key and product.
# List String retains the code used by the compiler's own token lists.
list-name is fn (name : String) -> String
  name
    = "Rational" then "L$q_"
    = "Nat" then "L$n_"
    = "Character" then "0"
    = "Comparison" then "K"
    = "ErrorCode" then "D"
    = "Type" then "T"
    = "Effect" then "h"
    = "Completed" then "g"
    = "String" then "l"
    = "Int" then "j"
    = "Boolean" then "k"
    = "Unit" then "m"
    otherwise ""

optional-elements is fn (item : String) -> String
  item
    = "4" then "1"
    = "I" then "O"
    = "S" then "R"
    otherwise ""

usable is fn ((ref : String, ok : String)) -> String
  ref
    = "" then "bad"
    otherwise ok

# EName_ is one nominal field, LName_ its List. Consume the entire
# field so a product beginning with either is never a scalar.
nominal-phase is fn (ch : String) -> String
  ch
    = "_" then "done"
    otherwise "name"

# A List of modular representatives retains the entire name
# of its element. No declared Enum identifier starts with $.
nominal-continue is fn (code : String, ch : String) -> (String, String)
  ch
    = "$" then ("name", "$")
    otherwise (nominal-phase ch, code concat ch)

nominal-prefix is fn (prefix : String) -> String
  prefix
    = "~" then "$"
    otherwise "E"

nominal-letter is fn ((phase : String, code : String), ch : String) -> (String, String)
  phase
    = "prefix" then (fold-check (ch, code, "name"), nominal-prefix code)
    = "name" then code nominal-continue ch
    otherwise ("bad", "")

nominal-end is fn ((phase : String, code : String)) -> String
  phase
    = "done" then code
    otherwise ""

nominal-field is fn ((ty : String, prefix : String)) -> String
  initial is ("prefix", prefix)
  final is (unicode-scalar-characters ty) fold initial { state, ch } state nominal-letter ("" concat ch)
  nominal-end final

enum-element is fn (ty : String) -> String
  ty byte-count Utf8
    = 1 then ""
    otherwise nominal-field (ty, "L")

modular-type is fn (ty : String) -> String
  field is nominal-field (ty, "$")
  field
    = "" then ""
    otherwise ty

declared-number is fn ((name : String, prefix : String)) -> String
  ty is "$" concat name concat "_"
  prefix
    = "L" then "L" concat ty
    otherwise ty

declared-enum is fn ((env : List String, name : String, prefix : String)) -> String
  ty is find-name (env, "/type/" concat name)
  expected is "E" concat name concat "_"
  number is declared-number (name, "E")
  ty
    = expected then prefix concat name concat "_"
    = number then declared-number (name, prefix)
    otherwise ""

list-classifier is fn ((env : List String, name : String)) -> String
  ty is list-name name
  ty
    = "" then declared-enum (env, name, "L")
    otherwise ty

# TOPAL-COMPILER-LIST-INT-PAIR-CORE-001 and the three corresponding
# String pair rules. One field code preserves both ordered classifiers.
pair-item is fn (ty : String) -> String
  ty
    = "F" then "ii"
    = "G" then "is"
    = "H" then "si"
    = "M" then "ss"
    otherwise ""

pair-token is fn ((state : String, x : String)) -> String
  key is state concat "/" concat x
  key
    = "nested/(" then "row"
    = "row/Int" then "key"
    = "key/," then "value"
    = "value/String" then "X"
    = "first/Int" then "i"
    = "first/String" then "s"
    = "i/," then "i,"
    = "s/," then "s,"
    = "i,/Int" then "F"
    = "i,/String" then "G"
    = "s,/Int" then "H"
    = "s,/String" then "M"
    otherwise "bad"

# TOPAL-COMPILER-LIST-RECURSIVE-001. The outer node holds
# a List of Int/String pairs. It has a different tail offset.
inline-item is fn (ty : String) -> String
  ty
    = "X" then "G"
    otherwise pair-item ty

pair-complete is fn ((state : String, x : String)) -> String
  item is inline-item state
  item
    = "" then ""
    otherwise fold-check (x, ")", state)

# TOPAL-COMPILER-LIST-NESTED-INT-001. A nested numeric List is
# one pointer field. Its private key retains the scalar and one v
# for each List surrounding the scalar List.
scalar-list is fn (item : String) -> String
  item
    = "i" then "j"
    otherwise "L$n_"

numeric-list is fn ((depth : String, item : String)) -> String
  depth
    = "" then scalar-list item
    otherwise "_" concat depth concat item concat "_"

depth-state is fn ((phase : String, depth : String, item : String), ch : String) -> (String, String, String)
  key is phase concat ch
  key
    = "_" then ("first", "", "")
    = "firstv" then ("more", "", "")
    = "morev" then ("more", depth concat "v", "")
    = "morei" then ("last", depth, "i")
    = "moren" then ("last", depth, "n")
    = "last_" then ("done", depth, item)
    otherwise ("bad", "", "")

list-level is fn ((phase : String, depth : String, item : String)) -> String
  phase
    = "done" then depth concat "v"
    otherwise ""

list-levels is fn (ty : String) -> String
  initial is ("", "", "")
  final is (unicode-scalar-characters ty) fold initial { state, x } state depth-state ("" concat x)
  list-level final

strip-level is fn ((phase : String, depth : String, item : String)) -> String
  phase
    = "done" then numeric-list (depth, item)
    otherwise ""

nested-element is fn (ty : String) -> String
  initial is ("", "", "")
  final is (unicode-scalar-characters ty) fold initial { state, x } state depth-state ("" concat x)
  strip-level final

further-element is fn (ty : String) -> String
  nested is nested-element ty
  nested
    = "" then row-fields (ty, "R")
    otherwise nested

list-item is fn (ty : String) -> String
  element is enum-element ty
  element
    = "" then further-element ty
    otherwise element

numeric-depth is fn (ty : String) -> String
  ty byte-count Utf8
    = 1 then ""
    otherwise list-levels ty

nested-key is fn ((item : String, depth : String)) -> String
  depth
    = "" then item
    otherwise "/nested"

other-element is fn (ty : String) -> String
  item is pair-item ty
  item
    = "" then list-item ty
    otherwise item

element-of is fn (ty : String) -> String
  ty
    = "L$q_" then "q"
    = "L$n_" then "n"
    = "0" then "2"
    = "X" then "G"
    = "K" then "C"
    = "D" then "A"
    = "T" then "t"
    = "1" then "4"
    = "O" then "I"
    = "R" then "S"
    = "h" then "e"
    = "g" then "d"
    = "l" then "s"
    = "j" then "i"
    = "k" then "b"
    = "m" then "u"
    otherwise other-element ty

list-of is fn (item : String) -> String
  item
    = "q" then "L$q_"
    = "n" then "L$n_"
    = "2" then "0"
    = "e" then "h"
    = "d" then "g"
    = "s" then "l"
    = "i" then "j"
    = "b" then "k"
    = "u" then "m"
    otherwise optional-elements item

enum-input is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  ty is find-name (env, "/type/" concat x)
  ty
    = "" then reject-signature env
    otherwise add-field (phase, env, first, names, name, arg, right, out, pack, ty)

# Keep one Function or Scope parameter until the call supplies its
# concrete callable identity or declaration snapshot.
special-input is fn ((env : List String, first : String, names : List String, name : String, pack : String, ty : String)) -> (String, List String, String, List String, String, String, String, String, String)
  shape is first concat pack
  shape
    = "" then ("right-close", env, name, names, "", ty, "", "", "")
    otherwise reject-signature env

# TOPAL-COMPILER-TUPLE-PARAMETER-001. A pair within a field is
# encoded in preorder. Q consumes exactly two subtrees. Each open
# parenthesis saves the grammar position to resume after its close.
pair-leaf is fn ((env : List String, token : String)) -> String
  token
    = "Comparison" then "C"
    = "ErrorCode" then "A"
    = "Type" then "t"
    = "Int" then "i"
    = "Nat" then "n"
    = "Rational" then "q"
    = "String" then "s"
    = "Character" then "2"
    = "Boolean" then "b"
    = "Unit" then "u"
    = "Effect" then "e"
    = "Completed" then "d"
    otherwise declared-enum (env, token, "E")

pair-scalar is fn ((stack : List String, code : String, next : String, leaf : String)) -> (List String, String, String)
  leaf
    = "" then (stack, code, "bad")
    otherwise (stack, code concat leaf, next)

pair-member is fn ((stack : List String, code : String, next : String, x : String)) -> (List String, String, String)
  leaf is pair-leaf (stack, x)
  x
    = "List" then (stack prepend next, code, "list")
    = "Optional" then (stack prepend next, code, "optional")
    = "(" then (stack prepend next, code concat "Q", "left")
    otherwise pair-scalar (stack, code, next, leaf)

pair-list is fn ((stack : List String, code : String, x : String)) -> (List String, String, String)
  x
    = "Optional" then (stack, code, "list-optional")
    = "(" then (stack prepend "first", code, "list-pair")
    = "List" then (stack prepend "nested", code, "list-pair")
    otherwise pair-scalar (tl stack, code, hd stack, list-classifier (stack, x))

pair-list-step is fn ((stack : List String, code : String, x : String)) -> (List String, String, String)
  next is pair-token (hd stack, x)
  ty is pair-complete (hd stack, x)
  ty
    = "" then ((tl stack) prepend next, code, "list-pair")
    = "bad" then (stack, code, "bad")
    otherwise pair-scalar (skip-two stack, code, second stack, ty)

# Extend only the outer product of a parameter or an alternative.
# Every additional field in a flat row must be a pointer-valued leaf.
flat-scalar is fn (status : String, field : String) -> String
  field
    = "i" then status
    = "n" then status
    = "s" then status
    = "b" then status
    = "I" then status
    = "S" then status
    = "B" then status
    = "j" then status
    otherwise "bad"

flat-type is fn (ty : String) -> String
  (unicode-scalar-characters ty) fold "ok" { status, ch } status flat-scalar ("" concat ch)

extra-member is fn ((stack : List String, code : String)) -> (List String, String, String)
  valid is fold-check (hd stack, "done", flat-type code)
  slot is second stack
  next is fold-check (valid, "ok", "extra")
  slot
    = "" then (stack, code, next)
    = "type" then (stack, code, next)
    = "right-type" then (stack, code, next)
    otherwise (stack, code, "bad")

pair-stop is fn ((stack : List String, code : String, x : String)) -> (List String, String, String)
  x
    = "," then extra-member (stack, code)
    otherwise (tl stack, code, fold-check (x, ")", hd stack))

end-flat is fn ((stack : List String, code : String, x : String)) -> (List String, String, String)
  valid is flat-type code
  valid
    = "ok" then pair-stop (stack, code, x)
    otherwise (stack, code, "bad")

pair-read is fn ((stack : List String, code : String, phase : String), x : String) -> (List String, String, String)
  phase
    = "left" then pair-member (stack, code, "comma", x)
    = "right" then pair-member (stack, code, "close", x)
    = "list" then pair-list (stack, code, x)
    = "list-pair" then pair-list-step (stack, code, x)
    = "list-optional" then pair-scalar (tl stack, code, hd stack, optional-elements (optional-name x))
    = "optional" then pair-scalar (tl stack, code, hd stack, optional-name x)
    = "comma" then (stack, code, fold-check (x, ",", "right"))
    = "close" then pair-stop (stack, code, x)
    = "extra" then pair-member (stack, code, "flat", x)
    = "flat" then end-flat (stack, code, x)
    otherwise (stack, code, "bad")

pair-classifier is fn ((slot : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, ty : String)) -> (String, List String, String, List String, String, String, String, String, String)
  slot
    = "type" then add-field (slot, env, first, names, name, arg, right, out, pack, ty)
    = "right-type" then ("right-close", env prepend ty prepend (key-for (parameter-slot right)), first, names, "", arg, right, out, pack)
    otherwise (pack, env, first, names, "", arg, right, out concat "Q" concat ty, pack)

pair-state is fn ((stack : List String, code : String, status : String)) -> List String
  stack prepend code prepend status

pair-next is fn (tokens : List String, x : String) -> List String
  state is (skip-two tokens, second tokens, hd tokens)
  pair-state (state pair-read x)

pair-signature is fn ((env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  final is env pair-next x
  status is hd final
  status
    = "done" then pair-classifier (third final, more final, first, names, name, arg, right, out, pack, second final)
    = "bad" then reject-signature env
    otherwise ("pair", final, first, names, name, arg, right, out, pack)

start-classifier is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String)) -> (String, List String, String, List String, String, String, String, String, String)
  scope is env prepend phase prepend "done" prepend "" prepend "left"
  pack
    = "pack" then reject-signature env
    otherwise ("pair", scope, first, names, name, arg, right, out, pack)

read-type is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  x
    = "Range" then ("endpoint", env, first, names, name, arg, right, "", pack)
    = "Result" then ("result-open", env, first, names, name, arg, right, "", pack)
    = "(" then start-classifier (phase, env, first, names, name, arg, right, out, pack)
    = "String" then add-field (phase, env, first, names, name, arg, right, out, pack, "s")
    = "Character" then add-field (phase, env, first, names, name, arg, right, out, pack, "2")
    = "Function" then special-input (env, first, names, name, pack, "param")
    = "Scope" then special-input (env, first, names, name, pack, "ns")
    = "Boolean" then add-field (phase, env, first, names, name, arg, right, out, pack, "b")
    = "Int" then add-field (phase, env, first, names, name, arg, right, out, pack, "i")
    = "Nat" then add-field (phase, env, first, names, name, arg, right, out, pack, "n")
    = "Rational" then add-field (phase, env, first, names, name, arg, right, out, pack, "q")
    = "Completed" then add-field (phase, env, first, names, name, arg, right, out, pack, "d")
    = "Effect" then add-field (phase, env, first, names, name, arg, right, out, pack, "e")
    = "Unit" then add-field (phase, env, first, names, name, arg, right, out, pack, "u")
    = "Optional" then ("opt", env, first, names, name, arg, right, out, pack)
    = "List" then ("element", env, first, names, name, arg, right, out, pack)
    = "Set" then ("collection", env prepend "element" prepend "" prepend x, first, names, name, arg, right, out, pack)
    = "Bag" then ("collection", env prepend "element" prepend "" prepend x, first, names, name, arg, right, out, pack)
    = "Array" then ("collection", env prepend "element" prepend "" prepend x, first, names, name, arg, right, out, pack)
    = "Map" then ("collection", env prepend "element" prepend "" prepend x, first, names, name, arg, right, out, pack)
    otherwise enum-input (phase, env, first, names, name, arg, right, out, pack, x)

right-name is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  valid is parameter-name (env, x)
  valid
    = "ok" then ("right-colon", env, first, names, "", arg, x, out, pack)
    otherwise reject-signature env

enum-output is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  ty is find-name (env, "/type/" concat x)
  ty
    = "" then reject-signature env
    otherwise (pack, env, first, names, "", arg, right, out concat ty, pack)

output-type is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  x
    = "(" then start-classifier (phase, env, first, names, name, arg, right, out, pack)
    = "String" then (pack, env, first, names, "", arg, right, out concat "s", pack)
    = "Character" then (pack, env, first, names, "", arg, right, out concat "2", pack)
    = "Boolean" then (pack, env, first, names, "", arg, right, out concat "b", pack)
    = "Int" then (pack, env, first, names, "", arg, right, out concat "i", pack)
    = "Nat" then (pack, env, first, names, "", arg, right, out concat "n", pack)
    = "Rational" then (pack, env, first, names, "", arg, right, out concat "q", pack)
    = "Completed" then (pack, env, first, names, "", arg, right, out concat "d", pack)
    = "Effect" then (pack, env, first, names, "", arg, right, out concat "e", pack)
    = "Unit" then (pack, env, first, names, "", arg, right, out concat "u", pack)
    = "Optional" then ("out-opt", env, first, names, "", arg, right, out, pack)
    = "List" then ("out-element", env, first, names, "", arg, right, out, pack)
    = "Range" then ("endpoint", env, first, names, out, arg, right, "", "tuple-field")
    = "Result" then ("result-open", env, first, names, out, arg, right, "", "tuple-field")
    = "Set" then ("collection", env prepend "out-element" prepend "" prepend x, first, names, "", arg, right, out, pack)
    = "Bag" then ("collection", env prepend "out-element" prepend "" prepend x, first, names, "", arg, right, out, pack)
    = "Array" then ("collection", env prepend "out-element" prepend "" prepend x, first, names, "", arg, right, out, pack)
    = "Map" then ("collection", env prepend "out-element" prepend "" prepend x, first, names, "", arg, right, out, pack)
    otherwise enum-output (phase, env, first, names, name, arg, right, out, pack, x)

enum-right is fn ((env : List String, first : String, names : List String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  ty is find-name (env, "/type/" concat x)
  ty
    = "" then reject-signature env
    otherwise ("right-close", env prepend ty prepend (key-for (parameter-slot right)), first, names, "", arg, right, out, pack)

right-type is fn ((env : List String, first : String, names : List String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  key is key-for (parameter-slot right)
  x
    = "(" then start-classifier ("right-type", env, first, names, "", arg, right, out, pack)
    = "Result" then ("result-open", env, first, names, "", arg, right, "", "result-right")
    = "String" then ("right-close", env prepend "s" prepend key, first, names, "", arg, right, out, pack)
    = "Character" then ("right-close", env prepend "2" prepend key, first, names, "", arg, right, out, pack)
    = "Int" then ("right-close", env prepend "i" prepend key, first, names, "", arg, right, out, pack)
    = "Nat" then ("right-close", env prepend "n" prepend key, first, names, "", arg, right, out, pack)
    = "Rational" then ("right-close", env prepend "q" prepend key, first, names, "", arg, right, out, pack)
    = "Completed" then ("right-close", env prepend "d" prepend key, first, names, "", arg, right, out, pack)
    = "Effect" then ("right-close", env prepend "e" prepend key, first, names, "", arg, right, out, pack)
    = "Unit" then ("right-close", env prepend "u" prepend key, first, names, "", arg, right, out, pack)
    = "Boolean" then ("right-close", env prepend "b" prepend key, first, names, "", arg, right, out, pack)
    = "Optional" then ("right-opt", env, first, names, "", arg, right, out, pack)
    = "List" then ("right-element", env, first, names, "", arg, right, out, pack)
    = "Set" then ("collection", env prepend "right-element" prepend "" prepend x, first, names, "", arg, right, out, pack)
    = "Bag" then ("collection", env prepend "right-element" prepend "" prepend x, first, names, "", arg, right, out, pack)
    = "Array" then ("collection", env prepend "right-element" prepend "" prepend x, first, names, "", arg, right, out, pack)
    = "Map" then ("collection", env prepend "right-element" prepend "" prepend x, first, names, "", arg, right, out, pack)
    otherwise enum-right (env, first, names, arg, right, out, pack, x)

# A factory can be nullary or capture named data parameters. Its body
# checks the exact captures. Keep destructured inputs separate.
factory-output is fn ((env : List String, first : String, names : List String, arg : String, right : String)) -> (String, List String, String, List String, String, String, String, String, String)
  valid is fold-check (hd names, "", arg)
  valid
    = "bad" then reject-signature env
    = "nullary" then ("done", env, "", names, "", arg, "", "r", "done")
    otherwise ("done", env, first, names, "", arg, right, "r", "done")

first-output is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  x
    = "Range" then ("endpoint", env, first, names, "", arg, right, "", "result-output")
    = "Result" then ("result-open", env, first, names, "", arg, right, "", "result-output")
    = "(" then ("out-type", env, first, names, "", arg, right, out, "out-field")
    = "Function" then factory-output (env, first, names, arg, right)
    otherwise output-type (phase, env, first, names, name, arg, right, out, "done", x)

expect-token is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String, expected : String, then-phase : String)) -> (String, List String, String, List String, String, String, String, String, String)
  x
    = expected then (then-phase, env, first, names, name, arg, right, out, pack)
    otherwise reject-signature env

out-field is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  x
    = "," then ("out-type", env, first, names, "", arg, right, out, pack)
    = ")" then ("done", env, first, names, "", arg, right, out, pack)
    otherwise reject-signature env

# Use the same classifier at argument, result and binding boundaries.
container-slot is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, ty : String)) -> (String, List String, String, List String, String, String, String, String, String)
  phase
    = "element" then add-field (phase, env, first, names, name, arg, right, out, pack, ty)
    = "right-element" then ("right-close", env prepend ty prepend (key-for (parameter-slot right)), first, names, "", arg, right, out, pack)
    = "opt" then add-field (phase, env, first, names, name, arg, right, out, pack, ty)
    = "right-opt" then ("right-close", env prepend ty prepend (key-for (parameter-slot right)), first, names, "", arg, right, out, pack)
    otherwise (pack, env, first, names, "", arg, right, out concat ty, pack)

container-name is fn ((env : List String, phase : String, x : String)) -> String
  phase
    = "opt" then optional-name x
    = "right-opt" then optional-name x
    = "out-opt" then optional-name x
    otherwise list-classifier (env, x)

# The two projections from a List Int introduce compound payloads.
# Keep the slot that requested the classifier until the whole type
# has been read. No internal classifier code is a source spelling.
payload-token is fn ((state : String, token : String)) -> String
  key is state concat "/" concat token
  key
    = "start/List" then "list-item"
    = "list-item/Int" then "J"
    = "start/(" then "tuple-item"
    = "tuple-item/List" then "group-element"
    = "group-element/Int" then "group-close"
    = "group-close/)" then "J"
    = "tuple-item/Int" then "separator"
    = "separator/," then "tuple-list"
    = "tuple-list/List" then "tuple-element"
    = "tuple-list/String" then "text-close"
    = "text-close/)" then "5"
    = "tuple-element/Int" then "tuple-close"
    = "tuple-close/)" then "P"
    otherwise ""

decimal-digit is fn (digit : String) -> String
  digit
    = "0" then "ok"
    = "1" then "ok"
    = "2" then "ok"
    = "3" then "ok"
    = "4" then "ok"
    = "5" then "ok"
    = "6" then "ok"
    = "7" then "ok"
    = "8" then "ok"
    = "9" then "ok"
    otherwise "bad"

natural-digit is fn (status : String, digit : String) -> String
  fold-check (decimal-digit digit, "ok", status)

natural-digits is fn (digits : String) -> String
  digits
    = "" then "bad"
    otherwise (unicode-scalar-characters digits) fold "yes" { state, ch } state natural-digit ("" concat ch)

# Read a complete collection type before filling the requested
# operand, return or package slot. Keep the exact Array extent.
collection-step is fn ((phase : String, x : String)) -> String
  key is phase concat "/" concat x
  key
    = "Set/Int" then "_CS_"
    = "Bag/Int" then "_CB_"
    = "Map/(" then "key"
    = "key/String" then "comma"
    = "comma/," then "value"
    = "value/Int" then "map-end"
    = "map-end/)" then "_CM_"
    = "Array/(" then "size"
    = "extent/," then "element"
    = "element/Int" then "array-end"
    otherwise ""

array-extent is fn ((mode : String, value : String)) -> String
  digits is natural-digits value
  valid is fold-check (digits, "yes", mode)
  valid
    = "size" then "extent"
    otherwise ""

collection-length is fn ((phase : String, size : String, x : String)) -> String
  phase
    = "size" then x
    otherwise size

collection-part is fn ((phase : String, x : String)) -> String
  phase
    = "size" then array-extent (phase, x)
    otherwise collection-step (phase, x)

collection-denotation is fn ((phase : String, size : String, x : String)) -> String
  close is fold-check (x, ")", phase)
  close
    = "array-end" then "_C" concat size concat "_"
    otherwise collection-part (phase, x)

collection-signature is fn ((env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  phase is hd env
  next is collection-denotation (phase, second env, x)
  kind is usable (next, collection-kind next)
  scope is skip-two env
  size is collection-length (phase, second env, x)
  kind
    = "bad" then reject-signature env
    = "" then ("collection", scope prepend size prepend next, first, names, name, arg, right, out, pack)
    otherwise container-slot (hd scope, tl scope, first, names, name, arg, right, out, pack, next)

compound-token is fn ((state : String, x : String)) -> String
  key is state concat "/" concat x
  key
    = "list-item/(" then "table"
    otherwise payload-token (state, x)

compound-slot is fn ((env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  next is compound-token (hd env, x)
  slot is second env
  scope is skip-two env
  next
    = "table" then ("row", (tl env) prepend "/table" prepend "//fields", first, names, name, arg, right, out, pack)
    = "" then reject-signature scope
    = "J" then container-slot (slot, scope, first, names, name, arg, right, out, pack, next)
    = "P" then container-slot (slot, scope, first, names, name, arg, right, out, pack, next)
    = "5" then container-slot (slot, scope, first, names, name, arg, right, out, pack, next)
    otherwise ("compound", (tl env) prepend next, first, names, name, arg, right, out, pack)

# TOPAL-COMPILER-LIST-OPTIONAL-INT-CORE-001 and
# TOPAL-COMPILER-LIST-OPTIONAL-STRING-CORE-001. Preserve the
# requesting slot until both classifiers have been consumed.
optional-element is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  next is fold-check (x, "Optional", "list-optional")
  x
    = "(" then ("list-pair", env prepend phase prepend "first", first, names, name, arg, right, out, pack)
    = "List" then ("nested-list", env prepend phase prepend "v", first, names, name, arg, right, out, pack)
    otherwise (next, env prepend phase, first, names, name, arg, right, out, pack)

optional-element-type is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  ty is optional-elements (optional-name x)
  ty
    = "" then reject-signature (tl env)
    otherwise container-slot (hd env, tl env, first, names, name, arg, right, out, pack, ty)

pair-element-type is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  next is pair-token (hd env, x)
  ty is pair-complete (hd env, x)
  ty
    = "" then ("list-pair", (tl env) prepend next, first, names, name, arg, right, out, pack)
    = "bad" then reject-signature env
    otherwise container-slot (second env, skip-two env, first, names, name, arg, right, out, pack, ty)

listed-numeric is fn ((env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, depth : String, item : String)) -> (String, List String, String, List String, String, String, String, String, String)
  ty is numeric-list (depth, item)
  container-slot (second env, skip-two env, first, names, name, arg, right, out, pack, ty)

listed-type is fn ((env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  depth is hd env
  more-levels is (tl env) prepend (depth concat "v")
  supported is fold-check (depth, "v", "list-pair")
  x
    = "Int" then listed-numeric (env, first, names, name, arg, right, out, pack, depth, "i")
    = "Nat" then listed-numeric (env, first, names, name, arg, right, out, pack, depth, "n")
    = "List" then ("nested-list", more-levels, first, names, name, arg, right, out, pack)
    = "(" then (supported, (tl env) prepend "row", first, names, name, arg, right, out, pack)
    otherwise reject-signature env

# TOPAL-COMPILER-TUPLE-RESULT-001. A pair with a one-byte field
# crosses a private boundary as an unpacked LLVM struct. Never feed an
# i8 operand to the pointer-only product helpers. An enum contributes
# exactly one pointer, even when its spelling contains d or e.
byte-field is fn (shape : String) -> String
  shape
    = "" then "i8"
    = "i8" then "{i8,i8}"
    = "ptr" then "{ptr,i8}"
    = "data" then "{ptr,i8}"
    otherwise "wide"

pointer-field is fn (shape : String) -> String
  shape
    = "" then "ptr"
    = "ptr" then "many"
    = "data" then "many"
    = "{ptr,ptr}" then "many"
    = "many" then "many"
    = "i8" then "{i8,ptr}"
    otherwise "wide"

# TOPAL-COMPILER-TUPLE-RESULT-001. A complete pair of scalar data
# fields needs no cell. A longer product still uses its prefix chain.
data-field is fn (shape : String) -> String
  shape
    = "" then "data"
    = "data" then "{ptr,ptr}"
    otherwise pointer-field shape

tag-field is fn (shape : String) -> String
  shape
    = "" then "i32"
    otherwise "wide"

machine-field is fn ((shape : String, ch : String)) -> (String, String)
  ch
    = "A" then (tag-field shape, "")
    = "Z" then (tag-field shape, "")
    = "N" then ("sum", "sum")
    = "Q" then ("tree", "sum")
    = "d" then (byte-field shape, "")
    = "e" then (byte-field shape, "")
    = "E" then (tag-field shape, "enum")
    = "L" then (data-field shape, "enum")
    = "_" then (pointer-field shape, "enum")
    = "$" then (data-field shape, "enum")
    = "~" then (data-field shape, "enum")
    = "w" then (data-field shape, "")
    = "t" then (tag-field shape, "")
    = "C" then (tag-field shape, "")
    = "K" then (data-field shape, "")
    = "F" then (data-field shape, "")
    = "G" then (data-field shape, "")
    = "H" then (data-field shape, "")
    = "M" then (data-field shape, "")
    = "X" then (data-field shape, "")
    = "W" then (data-field shape, "")
    = "D" then (data-field shape, "")
    = "T" then (data-field shape, "")
    = "V" then (data-field shape, "")
    = "f" then (data-field shape, "")
    = "i" then (data-field shape, "")
    = "2" then (data-field shape, "")
    = "0" then (data-field shape, "")
    = "3" then (data-field shape, "")
    = "n" then (data-field shape, "")
    = "q" then (data-field shape, "")
    = "y" then (data-field shape, "")
    = "z" then (data-field shape, "")
    = "v" then (data-field shape, "")
    = "p" then (data-field shape, "")
    = "6" then (data-field shape, "")
    = "7" then (data-field shape, "")
    = "8" then (data-field shape, "")
    = "9" then (data-field shape, "")
    = "c" then (data-field shape, "")
    = "o" then (data-field shape, "")
    = "Y" then (data-field shape, "")
    = "x" then (data-field shape, "")
    = "a" then (data-field shape, "")
    = "b" then (data-field shape, "")
    = "s" then (data-field shape, "")
    = "u" then (data-field shape, "")
    = "I" then (data-field shape, "")
    = "4" then (data-field shape, "")
    = "S" then (data-field shape, "")
    = "l" then (data-field shape, "")
    = "j" then (data-field shape, "")
    = "k" then (data-field shape, "")
    = "m" then (data-field shape, "")
    = "g" then (data-field shape, "")
    = "h" then (data-field shape, "")
    = "O" then (data-field shape, "")
    = "1" then (data-field shape, "")
    = "R" then (data-field shape, "")
    = "B" then (data-field shape, "")
    = "U" then (data-field shape, "")
    = "J" then (data-field shape, "")
    = "P" then (data-field shape, "")
    = "5" then (data-field shape, "")
    otherwise (pointer-field shape, "")

machine-enum is fn ((shape : String, ch : String)) -> (String, String)
  ch
    = "_" then (shape, "")
    otherwise (shape, "enum")

machine-step is fn ((shape : String, mode : String), ch : String) -> (String, String)
  mode
    = "" then machine-field (shape, ch)
    = "sum" then (shape, mode)
    otherwise machine-enum (shape, ch)

machine-end is fn ((shape : String, mode : String)) -> String
  shape
    = "data" then "ptr"
    = "many" then "ptr"
    otherwise shape

product-shape is fn (ty : String) -> String
  initial is ("", "")
  final is (unicode-scalar-characters ty) fold initial { state, ch } state machine-step ("" concat ch)
  machine-end final

# Split at the first structural separator of the current production.
# Quoted text is already a single encoded constant at this point.
split-step is fn ((part : String, before : List String, after : List String), x : String) -> (String, List String, List String)
  x
    = part then ("", before, after)
    otherwise (part, before prepend x, after)

split-tokens is fn ((part : String, before : List String, after : List String), x : String) -> (String, List String, List String)
  part
    = "" then (part, before, after prepend x)
    otherwise (part, before, after) split-step x

before-tokens is fn ((part : String, before : List String, after : List String)) -> List String
  ordered before

split-remaining is fn ((part : String, before : List String, after : List String)) -> String
  part

after-tokens is fn ((part : String, before : List String, after : List String)) -> List String
  ordered after

cut-at is fn ((words : List String, separator : String)) -> (String, List String, List String)
  nil is Empty String
  initial is (separator, nil, nil)
  words fold initial { state, x } state split-tokens x

# Read a complete container classifier from right to left. Prefix
# constructors consume one typed field, commas close it and nested
# parentheses save the enclosing product's tail.
row-scalar is fn (x : String) -> String
  x
    = "Int" then "i"
    = "Nat" then "n"
    = "String" then "s"
    = "Boolean" then "b"
    otherwise ""

row-product is fn ((family : String, fields : String)) -> String
  shape is product-shape fields
  shape
    = "ptr" then wrapped-row (family, fields)
    otherwise ""

row-list is fn (fields : String) -> String
  fields
    = "ii" then "F"
    = "is" then "G"
    = "si" then "H"
    = "ss" then "M"
    otherwise row-product ("R", fields)

row-optional is fn (fields : String) -> String
  fields
    = "ij" then "P"
    = "is" then "5"
    otherwise row-product ("P", fields)

row-list-leaf is fn (ty : String) -> String
  ty
    = "i" then "j"
    = "n" then "L$n_"
    otherwise ""

row-container is fn ((op : String, ty : String, form : String)) -> String
  key is form concat op
  key
    = "groupList" then row-list ty
    = "groupOptional" then row-optional ty
    = "valueList" then row-list-leaf ty
    = "valueOptional" then row-option ty
    otherwise ""

row-word is fn ((tail : String, saved : List String, form : String, ty : String, x : String)) -> (String, List String, String, String)
  item is row-container (x, ty, form)
  scalar is row-scalar x
  form
    = "need" then (tail, saved, usable (scalar, "value"), scalar)
    otherwise (tail, saved, usable (item, "value"), item)

# A parenthesized row without another List or Optional constructor
# is itself one field. Keep that boundary when resuming the parent.
row-leaf is fn ((form : String, ty : String)) -> String
  form
    = "value" then ty
    = "group" then row-product ("D", ty)
    otherwise ""

row-comma is fn ((tail : String, saved : List String, form : String, ty : String)) -> (String, List String, String, String)
  field is row-leaf (form, ty)
  (field concat tail, saved, usable (field, "need"), "")

row-open is fn ((tail : String, saved : List String, form : String, ty : String)) -> (String, List String, String, String)
  field is row-leaf (form, ty)
  check is usable (field, usable (tail, "group"))
  saved
    Empty then ("", saved, "pending", "")
    Entry (outer, rest) then (outer, rest, check, field concat tail)

row-token is fn ((tail : String, saved : List String, form : String, ty : String), x : String) -> (String, List String, String, String)
  x
    = ")" then ("", saved prepend tail, fold-check (form, "need", "need"), "")
    = "(" then row-open (tail, saved, form, ty)
    = "," then row-comma (tail, saved, form, ty)
    otherwise row-word (tail, saved, form, ty, x)

row-op is fn (slot : String) -> String
  slot
    = "opt" then "Optional"
    = "out-opt" then "Optional"
    = "right-opt" then "Optional"
    otherwise "List"

row-close is fn ((tail : String, saved : List String, form : String, ty : String), slot : String) -> String
  mode is row-op slot
  field is row-leaf (form, ty)
  whole is field concat tail
  group is row-container (mode, whole, "group")
  single is fold-check (whole, "j", fold-check (mode, "Optional", "J"))
  valid is usable (field, hd saved)
  fields is fold-check (valid, "", tail)
  fields
    = "bad" then ""
    = "" then single
    otherwise group

row-parens is fn (opens : List String, x : String) -> List String
  x
    = "(" then opens prepend x
    = ")" then tl opens
    otherwise opens

row-read is fn ((fields : List String, slot : String)) -> String
  initial is ("", Empty String, "need", "")
  checked is fields fold initial { state, x } state row-token x
  checked row-close slot

valid-row is fn (result : String) -> String
  result
    = "" then "bad"
    = "bad" then "bad"
    otherwise "ok"

row-scope is fn ((request : String, outer : List String)) -> List String
  request
    = "/table" then tl outer
    otherwise outer

finish-row is fn ((request : String, ty : String)) -> String
  request
    = "/table" then row-option ty
    otherwise ty

checked-row is fn ((open : String, result : String)) -> String
  open
    = "(" then open
    otherwise valid-row result

row-signature-close is fn ((env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String)) -> (String, List String, String, List String, String, String, String, String, String)
  parts is cut-at (env, "//fields")
  terms is before-tokens parts
  outer is after-tokens parts
  request is hd outer
  scope is row-scope (request, outer)
  prior is ordered terms
  open is prior fold (Empty String) { before, token } before row-parens token
  result is finish-row (request, row-read (terms, request))
  mode is checked-row (hd open, result)
  mode
    = "(" then ("row", env prepend ")", first, names, name, arg, right, out, pack)
    = "bad" then reject-signature env
    otherwise container-slot (hd scope, tl scope, first, names, name, arg, right, out, pack, result)

row-signature is fn ((env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  x
    = ")" then row-signature-close (env, first, names, name, arg, right, out, pack)
    otherwise ("row", env prepend x, first, names, name, arg, right, out, pack)

compound-start is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  scope is env prepend phase prepend "start"
  phase
    = "element" then optional-element (phase, env, first, names, name, arg, right, out, pack, x)
    = "right-element" then optional-element (phase, env, first, names, name, arg, right, out, pack, x)
    = "out-element" then optional-element (phase, env, first, names, name, arg, right, out, pack, x)
    otherwise compound-slot (scope, first, names, name, arg, right, out, pack, x)

row-start is fn ((x : String, basic : String)) -> String
  x
    = "(" then "/row"
    otherwise basic

container-signature is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  basic is container-name (env, phase, x)
  ty is row-start (x, basic)
  ty
    = "/row" then ("row", env prepend phase prepend "//fields", first, names, name, arg, right, out, pack)
    = "" then compound-start (phase, env, first, names, name, arg, right, out, pack, x)
    otherwise container-slot (phase, env, first, names, name, arg, right, out, pack, ty)

# TOPAL-TYPE-RESULT-001. Keep the successful classifier distinct
# from its Result. This family admits only the qualified arithmetic
# vocabulary. Do not infer the code type from the function body.
nominal-result-type is fn (env : List String, x : String) -> String
  kind is find-name (env, "/constructor/" concat x)
  kind
    = "modular" then "~" concat x concat "_"
    otherwise ""

arithmetic-result-type is fn (env : List String, x : String) -> String
  x
    = "Int" then "y"
    = "Nat" then "z"
    = "Rational" then "v"
    = "Boolean" then "~b_"
    = "String" then "~s_"
    otherwise env nominal-result-type x

nominal-success is fn (ty : String) -> String
  ty
    = "~b_" then "b"
    = "~s_" then "s"
    otherwise nominal-field (ty, "~")

result-number is fn (ty : String) -> String
  ty byte-count Utf8
    = 1 then ""
    otherwise nominal-success ty

success-type is fn (ty : String) -> String
  ty
    = "y" then "i"
    = "z" then "n"
    = "v" then "q"
    = "p" then "ii"
    = "6" then "is"
    = "_XZ_" then "F"
    otherwise result-number ty

result-pair is fn (x : String) -> String
  x
    = "Int" then "p"
    = "String" then "6"
    otherwise ""

result-field is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String)) -> (String, List String, String, List String, String, String, String, String, String)
  pack
    = "result-output" then ("done", env, first, names, "", arg, right, out, "done")
    = "tuple-field" then ("out-field", env, first, names, "", arg, right, name concat out, "out-field")
    = "result-right" then ("right-close", env prepend out prepend (key-for (parameter-slot right)), first, names, "", arg, right, "", "")
    otherwise add-field (phase, env, first, names, name, arg, right, "", pack, out)

result-end is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  valid is fold-check (x, ")", usable (out, "ok"))
  valid
    = "ok" then result-field (phase, env, first, names, name, arg, right, out, pack)
    otherwise reject-signature env

result-payload is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  x
    = "(" then ("result-first", env, first, names, name, arg, right, "p", pack)
    otherwise ("result-comma", env, first, names, name, arg, right, env arithmetic-result-type x, pack)

endpoint-code is fn (x : String) -> String
  x
    = "Int" then "7"
    = "Rational" then "8"
    otherwise ""

# TOPAL-COMPILER-TUPLE-PARAMETER-001. A destructured second
# operand is still one typed argument. Retain the checked first
# operand while reading the fields of the second.
second-input is fn ((env : List String, first : String, names : List String, arg : String, out : String)) -> (String, List String, String, List String, String, String, String, String, String)
  saved is env prepend first prepend (key-for "/saved-name") prepend arg prepend (key-for "/saved-type")
  names
    Empty then ("name", saved, "", names, "", "", ".row", out, "pack")
    Entry (one, rest) then reject-signature env

next-input is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  x
    = "(" then second-input (env, first, names, arg, out)
    otherwise right-name (phase, env, first, names, name, arg, right, out, pack, x)

finish-second is fn ((env : List String, first : String, names : List String, arg : String, out : String)) -> (String, List String, String, List String, String, String, String, String, String)
  left is find-name (env, "/saved-name")
  ty is find-name (env, "/saved-type")
  shape is product-shape arg
  initial is (names, first, "%x..row", "")
  final is names fold initial { state, x } state unpack x
  scope is env prepend arg prepend (key-for ".row") prepend (unpack-end final) prepend (key-for "/right-code")
  valid is usable (hd names, shape)
  valid
    = "ptr" then ("right-close", scope, left, Empty String, "", ty, ".row", out, "")
    otherwise reject-signature env

input-end is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String, x : String)) -> (String, List String, String, List String, String, String, String, String, String)
  close is fold-check (x, ")", right)
  close
    = ".row" then finish-second (env, first, names, arg, out)
    otherwise after-field (phase, env, first, names, name, arg, right, out, pack, x)

sig-step is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String), x : String) -> (String, List String, String, List String, String, String, String, String, String)
  phase
    = "collection" then collection-signature (env, first, names, name, arg, right, out, pack, x)
    = "endpoint" then result-end (phase, env, first, names, name, arg, right, endpoint-code x, pack, ")")
    = "open" then expect-token (phase, env, first, names, name, arg, right, out, pack, x, "(", "start")
    = "start" then start-field (phase, env, first, names, name, arg, right, out, pack, x)
    = "name" then field-name (phase, env, first, names, name, arg, right, out, pack, x)
    = "colon" then expect-token (phase, env, first, names, name, arg, right, out, pack, x, ":", "type")
    = "type" then read-type (phase, env, first, names, name, arg, right, out, pack, x)
    = "element" then container-signature (phase, env, first, names, name, arg, right, out, pack, x)
    = "list-optional" then optional-element-type (phase, env, first, names, name, arg, right, out, pack, x)
    = "row" then row-signature (env, first, names, name, arg, right, out, pack, x)
    = "list-pair" then pair-element-type (phase, env, first, names, name, arg, right, out, pack, x)
    = "nested-list" then listed-type (env, first, names, name, arg, right, out, pack, x)
    = "field" then input-end (phase, env, first, names, name, arg, right, out, pack, x)
    = "close" then ordinary-end (phase, env, first, names, name, arg, right, out, pack, x)
    = "right" then next-input (phase, env, first, names, name, arg, right, out, pack, x)
    = "right-colon" then expect-token (phase, env, first, names, name, arg, right, out, pack, x, ":", "right-type")
    = "right-type" then right-type (env, first, names, arg, right, out, pack, x)
    = "right-element" then container-signature (phase, env, first, names, name, arg, right, out, pack, x)
    = "right-close" then expect-token (phase, env, first, names, name, arg, right, out, pack, x, ")", "arrow")
    = "arrow" then expect-token (phase, env, first, names, name, arg, right, out, pack, x, "->", "output")
    = "output" then first-output (phase, env, first, names, name, arg, right, out, pack, x)
    = "out-type" then output-type (phase, env, first, names, name, arg, right, out, pack, x)
    = "out-element" then container-signature (phase, env, first, names, name, arg, right, out, pack, x)
    = "out-field" then out-field (phase, env, first, names, name, arg, right, out, pack, x)
    = "opt" then container-signature (phase, env, first, names, name, arg, right, out, pack, x)
    = "right-opt" then container-signature (phase, env, first, names, name, arg, right, out, pack, x)
    = "out-opt" then container-signature (phase, env, first, names, name, arg, right, out, pack, x)
    = "compound" then compound-slot (env, first, names, name, arg, right, out, pack, x)
    = "pair" then pair-signature (env, first, names, name, arg, right, out, pack, x)
    = "result-open" then expect-token (phase, env, first, names, name, arg, right, out, pack, x, "(", "result-payload")
    = "result-payload" then result-payload (phase, env, first, names, name, arg, right, out, pack, x)
    = "result-first" then expect-token (phase, env, first, names, name, arg, right, out, pack, x, "Int", "result-separator")
    = "result-separator" then expect-token (phase, env, first, names, name, arg, right, out, pack, x, ",", "result-second")
    = "result-second" then ("result-pair-end", env, first, names, name, arg, right, result-pair x, pack)
    = "result-pair-end" then expect-token (phase, env, first, names, name, arg, right, out, pack, x, ")", "result-comma")
    = "result-comma" then expect-token (phase, env, first, names, name, arg, right, out, pack, x, ",", "result-lang")
    = "result-lang" then expect-token (phase, env, first, names, name, arg, right, out, pack, x, "lang", "result-namespace")
    = "result-namespace" then expect-token (phase, env, first, names, name, arg, right, out, pack, x, "arithmetic", "result-code")
    = "result-code" then expect-token (phase, env, first, names, name, arg, right, out, pack, x, "ArithmeticErrorCode", "result-close")
    = "result-close" then result-end (phase, env, first, names, name, arg, right, out, pack, x)
    otherwise reject-signature env

# Expression checking and lowering. A stack frame contains either a
# grouping boundary or a pending operator with its typed left value.
bad-expr is fn (env : List String) -> (List String, List String, String, String, String, String, String)
  (env, env, "bad", "", "", "", "")

# Builtin symbols are chosen here. A dot cannot occur in a source
# name, so private runtime functions cannot collide with user code.
unit-name is fn ((env : List String, name : String)) -> String
  (find-name (env, "/unit")) concat name

# TOPAL-COMPILER-NAT-ARITHMETIC-001. Constraint evidence is a
# classifier on the same exact digits. Only two Nat inputs can
# preserve it for addition and multiplication without a range proof.
integer-base is fn (kind : String) -> String
  kind
    = "n" then "i"
    otherwise kind

integer-output is fn ((kind : String, op : String, output : String)) -> String
  key is kind concat op
  key
    = "nadd" then "n"
    = "nmultiply" then "n"
    otherwise output

checked-integer is fn ((output : String, kind : String)) -> String
  output
    = "n" then kind
    otherwise output

number-frame is fn (kind : String) -> String
  kind
    = "q" then "ratio"
    otherwise "integer"

modular-frame is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String, output : String)) -> (List String, List String, String, String, String, String, String)
  ty is modular-type kind
  pending is stack prepend value prepend ty prepend output prepend op prepend "wrapped"
  test is usable (ty, op)
  test
    = "bad" then bad-expr env
    = "modulo" then bad-expr env
    = "quotient-modulo" then bad-expr env
    = "divide" then bad-expr env
    = "power" then bad-expr env
    otherwise (env, pending, "", "", body, globals, stamp)

integer-frame is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String, output : String)) -> (List String, List String, String, String, String, String, String)
  pending is stack prepend value prepend (integer-output (kind, op, output)) prepend op prepend (number-frame kind)
  base is integer-base kind
  base
    = "i" then (env, pending, "", "", body, globals, stamp)
    = "q" then (env, pending, "", "", body, globals, stamp)
    otherwise modular-frame (env, stack, kind, value, body, globals, stamp, op, output)

# Normalize arithmetic results at the operation boundary. List searches
# can then compare even computed integers without allocating in a loop.
integer-result is fn ((env : List String, stack : List String, output : String, tmp : String, code : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  ref is tmp concat ".digits"
  base is integer-base output
  base
    = "i" then (env, stack, output, ref, code concat ref concat " = call ptr @flat(ptr " concat tmp concat ")
", globals, increment stamp)
    otherwise (env, stack, output, tmp, code, globals, increment stamp)

arithmetic-result is fn (ty : String) -> String
  ty
    = "C" then "i32"
    = "ii" then "fastcc {ptr,ptr}"
    otherwise "ptr"

literal-divisor is fn ((fact : String, kind : String)) -> String
  fact
    = "yes" then integer-base kind
    = "negative" then integer-base kind
    otherwise "bad"

# Require a fact about the actual right operand. Dynamic divisors
# need a Result path and must not reach this total operation.
known-divisor is fn ((env : List String, kind : String, value : String)) -> String
  subject is find-name (env, "/nonzero")
  fact is find-name (env, "/natural/" concat value)
  value
    = subject then fold-check (kind, "i", "i")
    otherwise literal-divisor (fact, kind)

integer-operand is fn ((env : List String, kind : String, value : String, op : String)) -> String
  op
    = "modulo" then known-divisor (env, kind, value)
    = "quotient-modulo" then known-divisor (env, kind, value)
    = "divide" then known-divisor (env, kind, value)
    otherwise integer-base kind

# TOPAL-NUM-INT-RATIONAL-CONVERT-001. Use the existing digits and
# denominator one for an integer. A Rational has two stored fields.
ratio-fields is fn ((frame : String, value : String, n : String, d : String)) -> String
  frame
    = "ratio" then n concat " = call ptr @left(ptr " concat value concat ")
" concat d concat " = call ptr @r(ptr " concat value concat ")
"
    otherwise n concat " = getelementptr i8, ptr " concat value concat ", i64 0
" concat d concat " = getelementptr i8, ptr @ratio.one, i64 0
"

# A private call can hide the actual numeric value. Guard
# indeterminate operations before invoking the total helper.
number-guard is fn ((op : String, left : String, right : String)) -> String
  line is "call void @number.guard(ptr " concat left concat ", ptr " concat right concat ", i8 "
  op
    = "f..int.add" then line concat "1)
"
    = "f..int.subtract" then line concat "2)
"
    = "f..int.multiply" then line concat "3)
"
    = "f..int.modulo" then line concat "0)
"
    = "f..int.quotient-modulo" then line concat "0)
"
    = "f..int.power" then line concat "0)
"
    = "divide" then line concat "0)
"
    otherwise ""

numeric-call is fn ((result : String, ty : String, op : String, left : String, right : String)) -> String
  (number-guard (op, left, right)) concat result concat " = call " concat (arithmetic-result ty) concat " @" concat op concat "(ptr " concat left concat ", ptr " concat right concat ")
"

ratio-product is fn ((result : String, a : String, b : String)) -> String
  numeric-call (result, "i", "f..int.multiply", a, b)

# a/b and c/d have positive denominators. Compare a*d with b*c
# directly. Addition and subtraction share these cross-products.
ratio-combination is fn ((cross : String, op : String, ty : String, tmp : String, x : String, y : String, b : String, d : String, n : String, den : String)) -> String
  function is "f..int." concat op
  ty
    = "q" then cross concat (numeric-call (n, "i", function, x, y)) concat (ratio-product (den, b, d)) concat (numeric-call (tmp, ty, "ratio.new", n, den))
    otherwise cross concat (numeric-call (tmp, ty, function, x, y))

ratio-lines is fn ((op : String, ty : String, tmp : String, a : String, b : String, c : String, d : String)) -> String
  x is tmp concat ".x"
  y is tmp concat ".y"
  cross is (ratio-product (x, a, d)) concat (ratio-product (y, b, c))
  make is numeric-call (tmp, "q", "ratio.new", x, y)
  n is tmp concat ".n"
  den is tmp concat ".den"
  op
    = "multiply" then (ratio-product (x, a, c)) concat (ratio-product (y, b, d)) concat make
    = "divide" then (number-guard (op, a, c)) concat cross concat make
    = "modulo" then ""
    = "quotient-modulo" then ""
    otherwise ratio-combination (cross, op, ty, tmp, x, y, b, d, n, den)

ratio-output is fn (ty : String) -> String
  ty
    = "b" then ty
    = "C" then ty
    otherwise "q"

ratio-op is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  rest is more stack
  tmp is "%r" concat stamp
  ty is ratio-output (third stack)
  a is tmp concat ".a"
  b is tmp concat ".b"
  c is tmp concat ".c"
  d is tmp concat ".d"
  left is ratio-fields (hd stack, hd rest, a, b)
  right is ratio-fields (number-frame kind, value, c, d)
  line is ratio-lines (second stack, ty, tmp, a, b, c, d)
  line
    = "" then bad-expr env
    otherwise (env, tl rest, ty, tmp, body concat left concat right concat line, globals, increment stamp)

integral-right is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  rest is more stack
  line is numeric-call (tmp, third stack, "f..int." concat (second stack), hd rest, value)
  key is third stack
  key
    = "q" then ratio-op (env, stack, kind, value, body, globals, stamp)
    otherwise integer-result (env, tl rest, checked-integer (third stack, kind), tmp, body concat line, globals, stamp)

number-domain is fn (frame : String, base : String) -> String
  base
    = "i" then frame
    = "q" then "ratio"
    otherwise "bad"

binary-number is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  base is integer-operand (env, kind, value, second stack)
  domain is (hd stack) number-domain base
  domain
    = "integer" then integral-right (env, stack, kind, value, body, globals, stamp)
    = "ratio" then ratio-op (env, stack, kind, value, body, globals, stamp)
    otherwise bad-expr env

# TOPAL-NUM-POW-001 and TOPAL-NUM-RAT-POW-001. A Nat or
# a literal with nonnegative evidence selects the total overload.
# For a negative exponent only a proven nonzero Rational can use
# the reciprocal path without needing an arithmetic Result.
power-direction is fn ((env : List String, frame : String, left : String, fact : String)) -> String
  fact
    = "yes" then frame
    = "zero" then frame
    = "negative" then fold-check (frame, "ratio", fold-check (known-divisor (env, "q", left), "q", "inverse"))
    otherwise "bad"

power-domain is fn ((env : List String, stack : List String, kind : String, value : String)) -> String
  frame is hd stack
  kind
    = "n" then frame
    = "i" then power-direction (env, frame, hd (more stack), find-name (env, "/natural/" concat value))
    otherwise "bad"

ratio-power is fn ((tmp : String, base : String, exponent : String, direction : String)) -> String
  a is tmp concat ".a"
  b is tmp concat ".b"
  n is tmp concat ".n"
  d is tmp concat ".d"
  fields is ratio-fields ("ratio", base, a, b)
  first is numeric-call (n, "i", "f..int.power", a, exponent)
  last is numeric-call (d, "i", "f..int.power", b, exponent)
  code is fields concat first concat last
  direction
    = "inverse" then code concat (numeric-call (tmp, "q", "ratio.new", d, n))
    otherwise code concat (numeric-call (tmp, "q", "ratio.new", n, d))

power-op is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  rest is more stack
  tmp is "%r" concat stamp
  direction is power-domain (env, stack, kind, value)
  direction
    = "bad" then bad-expr env
    = "integer" then integral-right (env, stack, kind, value, body, globals, stamp)
    otherwise (env, tl rest, "q", tmp, body concat (ratio-power (tmp, hd rest, value, direction)), globals, increment stamp)

# TOPAL-NUM-INFINITY-ARITHMETIC-001. Keep ordinary finite
# arithmetic separate. Only a finite integer can be widened.
number-fact is fn ((env : List String, ref : String)) -> String
  bound is find-name (env, "/exact/" concat ref)
  bound
    = "" then find-name (env, "/natural/" concat ref)
    otherwise bound

number-direction is fn (fact : String) -> String
  fact
    = "+" then fact
    = "-" then fact
    otherwise ""

product-proof is fn (fact : String) -> String
  fact
    = "zero" then "bad"
    = "" then "dynamic"
    otherwise "multiply"

factor-proof is fn (left : String, right : String) -> String
  first is number-direction left
  first
    = "" then product-proof left
    otherwise product-proof right

infinite-operation is fn (op : String, directions : String) -> String
  key is op concat directions
  key
    = "add+-" then "bad"
    = "add-+" then "bad"
    = "subtract++" then "bad"
    = "subtract--" then "bad"
    otherwise op

infinite-arithmetic is fn ((op : String, directions : String, left : String, right : String)) -> String
  op
    = "power" then "bad"
    = "divide" then "bad"
    = "modulo" then "bad"
    = "quotient-modulo" then "bad"
    = "multiply" then left factor-proof right
    otherwise op infinite-operation directions

compatible-direction is fn ((frame : String, kind : String, first : String, last : String)) -> String
  pair is frame concat (integer-base kind)
  pair
    = "integerq" then fold-check (first, "", last)
    = "ratioi" then fold-check (last, "", first)
    = "integeri" then first concat last
    = "ratioq" then first concat last
    otherwise ""

checked-operation is fn ((env : List String, stack : List String, kind : String, value : String)) -> String
  left is number-fact (env, hd (more stack))
  right is number-fact (env, value)
  first is number-direction left
  last is number-direction right
  directions is first concat last
  op is second stack
  compatible is compatible-direction (hd stack, kind, first, last)
  directions
    = "" then op
    = compatible then infinite-arithmetic (op, directions, left, right)
    otherwise "bad"

integer-op is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  op is checked-operation (env, stack, kind, value)
  op
    = "bad" then bad-expr env
    = "dynamic" then bad-expr env
    = "power" then power-op (env, stack, kind, value, body, globals, stamp)
    otherwise binary-number (env, stack, kind, value, body, globals, stamp)

located-pair-call is fn ((tmp : String, operation : String, left : String, right : String, row : String, col : String)) -> String
  tmp concat " = call ptr @" concat operation concat "(ptr " concat left concat ", ptr " concat right concat ", i64 " concat row concat ", i64 " concat col concat ")
"

# A located division retains the normal arithmetic frame. Only
# a Rational parameter of a function returning the arithmetic
# Result can select dynamic division. A literal zero still fails.
dynamic-quotient is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  frame is more stack
  rest is more frame
  line is second stack
  column is third stack
  known is find-name (env, "/parameter/" concat value)
  operation is fold-check (second frame, "divide", hd frame)
  result is find-name (env, "/arithmetic-return")
  valid is fold-check (known, "q", fold-check (kind, "q", fold-check (result, "v", operation)))
  tmp is "%r" concat stamp
  code is body concat (located-pair-call (tmp, "ratio.divide", hd rest, value, line, column))
  valid
    = "ratio" then (env, tl rest, "v", tmp, code, globals, increment stamp)
    otherwise integer-op (env, frame, kind, value, body, globals, stamp)

dynamic-power is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  frame is more stack
  rest is more frame
  base is hd rest
  known is find-name (env, "/parameter/" concat base)
  operation is fold-check (second frame, "power", hd frame)
  result is find-name (env, "/arithmetic-return")
  valid is fold-check (known, "q", fold-check (kind, "i", fold-check (result, "v", operation)))
  tmp is "%r" concat stamp
  code is body concat (located-pair-call (tmp, "ratio.power", base, value, second stack, third stack))
  valid
    = "ratio" then (env, tl rest, "v", tmp, code, globals, increment stamp)
    otherwise integer-op (env, frame, kind, value, body, globals, stamp)

# TOPAL-NUM-INT-MODULO-001 and TOPAL-NUM-INT-QUOTIENT-MODULO-001.
# Keep proven nonzero operands on the total arithmetic path.
dynamic-modulo is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, expected : String)) -> (List String, List String, String, String, String, String, String)
  frame is more stack
  rest is more frame
  known is find-name (env, "/parameter/" concat value)
  result is find-name (env, "/arithmetic-return")
  valid is fold-check (known, "i", fold-check (kind, "i", fold-check (result, expected, hd frame)))
  tmp is "%r" concat stamp
  operation is "try." concat (second frame)
  code is body concat (located-pair-call (tmp, operation, hd rest, value, second stack, third stack))
  valid
    = "integer" then (env, tl rest, expected, tmp, code, globals, increment stamp)
    otherwise integer-op (env, frame, kind, value, body, globals, stamp)

product-mode is fn ((frame : String, kind : String)) -> String
  domain is frame number-domain (integer-base kind)
  domain
    = "integer" then "y"
    = "ratio" then "v"
    otherwise ""

product-numerator is fn ((frame : String, ref : String, name : String)) -> String
  frame
    = "ratio" then name concat " = call ptr @left(ptr " concat ref concat ")
"
    otherwise name concat " = getelementptr i8, ptr " concat ref concat ", i64 0
"

# TOPAL-COMPILER-INFINITY-001. Both operands have already run.
# The finite factor may depend on the result of a private call.
dynamic-product is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  frame is more stack
  rest is more frame
  tmp is "%r" concat stamp
  ty is product-mode (hd frame, kind)
  a is tmp concat ".x"
  b is tmp concat ".y"
  left is product-numerator (hd frame, hd rest, a)
  right is product-numerator (number-frame kind, value, b)
  line is located-pair-call (tmp, "try.multiply." concat ty, a, b, second stack, third stack)
  ty
    = "" then bad-expr env
    otherwise (env, tl rest, ty, tmp, body concat left concat right concat line, globals, increment stamp)

located-product is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  frame is more stack
  op is checked-operation (env, frame, kind, value)
  op
    = "dynamic" then dynamic-product (env, stack, kind, value, body, globals, stamp)
    = "multiply" then binary-number (env, frame, kind, value, body, globals, stamp)
    otherwise bad-expr env

located-quotient is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  valid is usable (second stack, usable (third stack, second (more stack)))
  valid
    = "divide" then dynamic-quotient (env, stack, kind, value, body, globals, stamp)
    = "power" then dynamic-power (env, stack, kind, value, body, globals, stamp)
    = "multiply" then located-product (env, stack, kind, value, body, globals, stamp)
    = "modulo" then dynamic-modulo (env, stack, kind, value, body, globals, stamp, "y")
    = "quotient-modulo" then dynamic-modulo (env, stack, kind, value, body, globals, stamp, "p")
    otherwise bad-expr env

ratio-unary is fn ((env : List String, stack : List String, value : String, body : String, globals : String, stamp : String, fn-name : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  line is tmp concat " = call ptr @ratio" concat fn-name concat "(ptr " concat value concat ")
"
  fn-name
    = ".int.opposite" then (env, stack, "q", tmp, body concat line, globals, increment stamp)
    = ".int.magnitude" then (env, stack, "q", tmp, body concat line, globals, increment stamp)
    otherwise bad-expr env

reduction-line is fn ((tmp : String, ty : String, value : String)) -> String
  tmp concat " = call ptr @" concat ty concat ".reduce(ptr " concat value concat ")
"

modular-opposite is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, fn-name : String)) -> (List String, List String, String, String, String, String, String)
  valid is usable (modular-type kind, fn-name)
  tmp is "%r" concat stamp
  raw is tmp concat ".exact"
  line is raw concat " = call ptr @f..int.opposite(ptr " concat value concat ")
"
  valid
    = ".int.opposite" then (env, stack, kind, tmp, body concat line concat (reduction-line (tmp, kind, raw)), globals, increment stamp)
    otherwise bad-expr env

call-arg is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, expected : String, output : String, fn-name : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  line is tmp concat " = call ptr @f." concat (unit-name (env, fn-name)) concat "(ptr " concat value concat ")
"
  kind
    = expected then integer-result (env, stack, output, tmp, body concat line, globals, stamp)
    = "q" then ratio-unary (env, stack, value, body, globals, stamp, fn-name)
    otherwise modular-opposite (env, stack, kind, value, body, globals, stamp, fn-name)

make-op is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String, left : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  line is tmp concat "=call ptr @" concat op concat "(ptr " concat left concat ", ptr " concat value concat ")
"
  (env, stack, "s", tmp, body concat line, globals, increment stamp)

string-op is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  kind
    = "s" then make-op (env, skip-two stack, kind, value, body, globals, stamp, "join", second stack)
    = "c" then make-op (env, skip-two stack, kind, value, body, globals, stamp, "join", second stack)
    otherwise bad-expr env

# TOPAL-FUNCTION-OVERLOAD-001. The first header keeps the original symbol.
# A candidate key contains only the input types and operand boundary.
call-key is fn ((name : String, inputs : String)) -> String
  name concat "/call/" concat inputs

call-symbol is fn ((env : List String, name : String, inputs : String)) -> String
  first is find-name (env, name concat "/first")
  base is unit-name (env, name)
  first
    = "" then base
    = inputs then base
    otherwise base concat ".over." concat inputs

# Static contexts ignore ordinary candidates. For runtime calls the
# first applicable header stays selected, regardless of its result type.
select-mode is fn ((env : List String, key : String)) -> String
  context is find-name (env, "/context")
  context
    = "static" then "static"
    otherwise find-name (env, key)

qualified-symbol is fn ((env : List String, name : String, inputs : String, mode : String)) -> String
  symbol is call-symbol (env, name, inputs)
  mode
    = "static" then symbol concat ".static"
    otherwise symbol


# TOPAL-COMPILER-SUM-001. A nominal field has the form Nslots_Name_.
# Only payload-bearing labels contribute slots. Keep both delimiters
# so names cannot be mistaken for adjacent fields or overload keys.
field-part is fn ((fields : List String, word : String, phase : String, ch : String)) -> (List String, String, String)
  ch
    = "N" then (fields, ch, "slots")
    = "E" then (fields, ch, "name")
    = "L" then (fields, ch, "name")
    = "_" then (fields, ch, "name")
    = "$" then (fields, ch, "name")
    = "~" then (fields, ch, "name")
    = "." then (fields, "", "")
    otherwise (fields prepend ch, "", "")

field-break is fn ((fields : List String, word : String, phase : String)) -> (List String, String, String)
  phase
    = "slots" then (fields, word concat "_", "name")
    otherwise (fields prepend (word concat "_"), "", "")

field-letter is fn ((fields : List String, word : String, phase : String, ch : String)) -> (List String, String, String)
  ch
    = "_" then field-break (fields, word, phase)
    otherwise (fields, word concat ch, phase)

field-step is fn ((fields : List String, word : String, phase : String), ch : String) -> (List String, String, String)
  phase
    = "" then field-part (fields, word, phase, ch)
    otherwise field-letter (fields, word, phase, ch)

field-list is fn ((fields : List String, word : String, phase : String)) -> List String
  fields

raw-fields is fn (ty : String) -> List String
  initial is (Empty String, "", "")
  final is (unicode-scalar-characters ty) fold initial { state, ch } state field-step ("" concat ch)
  field-list final

# A right-to-left traversal sees both children before their parent.
# Collapse each Q once, preserving either source identity or LLVM type.
group-field is fn (stack : List String, token : String) -> List String
  token
    = "Q" then (skip-two stack) prepend ("Q" concat (hd stack) concat (second stack))
    otherwise stack prepend token

reversed-fields is fn (ty : String) -> List String
  raw is raw-fields ty
  fields is raw fold (Empty String) { stack, token } stack group-field token
  ordered fields

tree-field is fn (stack : List String, token : String) -> List String
  token
    = "t" then stack prepend "i32"
    = "C" then stack prepend "i32"
    = "A" then stack prepend "i32"
    = "Z" then stack prepend "i32"
    = "Q" then (skip-two stack) prepend ("{" concat (hd stack) concat "," concat (second stack) concat "}")
    = "d" then stack prepend "i8"
    = "e" then stack prepend "i8"
    otherwise stack prepend (product-shape token)

tree-machine is fn (ty : String) -> String
  fields is raw-fields ty
  types is fields fold (Empty String) { stack, token } stack tree-field token
  hd types

slot-letter is fn ((out : String, ch : String)) -> (String, String)
  ch
    = "_" then (out, "done")
    otherwise (out concat ch, "slots")

slot-step is fn ((out : String, phase : String), ch : String) -> (String, String)
  phase
    = "start" then ("", "slots")
    = "slots" then slot-letter (out, ch)
    otherwise (out, phase)

# Store a delimiter-safe spelling of the exact slot layout in the
# nominal type. Nested tags and inactive fields keep their ordinary
# by-value representation. The payload table retains source types.
layout-letter is fn (text : String, ch : String) -> String
  ch
    = " " then text
    = "{" then text concat "a"
    = "}" then text concat "z"
    = "," then text concat "k"
    otherwise text concat ch

machine-letter is fn (text : String, ch : String) -> String
  ch
    = "a" then text concat "{"
    = "z" then text concat "}"
    = "k" then text concat ","
    otherwise text concat ch

slot-machine is fn ((slots : String, phase : String)) -> String
  fields is (unicode-scalar-characters slots) fold "{i32" { out, ch } out machine-letter ("" concat ch)
  fields concat "}"

union-machine is fn (ty : String) -> String
  final is (unicode-scalar-characters ty) fold ("", "start") { state, ch } state slot-step ("" concat ch)
  slot-machine final

field-machine is fn (ty : String) -> String
  shape is product-shape ty
  shape
    = "sum" then union-machine ty
    = "tree" then tree-machine ty
    otherwise shape

combine-machine is fn ((left : String, right : String)) -> String
  pair is left concat right
  pair
    = "ptrptr" then "ptr"
    otherwise "{" concat left concat "," concat right concat "}"

append-machine is fn (prior : String, ty : String) -> String
  machine is field-machine ty
  prior
    = "" then machine
    otherwise combine-machine (prior, machine)

fields-machine is fn (fields : List String) -> String
  forward is ordered fields
  forward fold "" { prior, ty } prior append-machine ty

product-machine is fn (ty : String) -> String
  shape is product-shape ty
  shape
    = "wide" then fields-machine (reversed-fields ty)
    = "sum" then fields-machine (reversed-fields ty)
    = "tree" then fields-machine (reversed-fields ty)
    otherwise shape

aggregate-flag is fn (ty : String) -> String
  shape is product-shape ty
  shape
    = "wide" then "x"
    = "sum" then "x"
    = "tree" then "x"
    = "{ptr,ptr}" then "x"
    = "{i8,i8}" then "x"
    = "{ptr,i8}" then "x"
    = "{i8,ptr}" then "x"
    otherwise ""

# Resolve once per declaration. Overloads can have distinct private
# conventions even when their source name and result type agree.
signature-convention is fn ((left : String, right : String, output : String)) -> String
  flags is (aggregate-flag left) concat (aggregate-flag right) concat (aggregate-flag output)
  flags
    = "" then ""
    otherwise "fastcc "

register-convention is fn ((env : List String, symbol : String, convention : String)) -> List String
  convention
    = "" then env
    otherwise env prepend convention prepend (key-for ("/convention/" concat symbol))

prefix-machine is fn (machine : String) -> String
  machine
    = "{ptr,ptr}" then "ptr"
    otherwise machine

pair-prefix is fn ((machine : String, action : String)) -> String
  action
    = "," then prefix-machine machine
    otherwise machine

# TOPAL-EXEC-COMPLETED-001 and TOPAL-COMPILER-EFFECT-EMPTY-001.
# Completion evidence and the inert empty row share a machine carrier.
# Their classifier codes remain distinct, including in overload keys.
carrier is fn (ty : String) -> String
  ty
    = "ns" then "i32"
    = "d" then "i8"
    = "e" then "i8"
    = "s" then "ptr"
    = "l" then "ptr"
    = "" then "ptr"
    otherwise product-machine ty

typed-operand is fn ((ty : String, value : String)) -> String
  (carrier ty) concat " " concat value

alias-value is fn ((ty : String, value : String)) -> String
  machine is carrier ty
  machine
    = "i8" then "or i8 " concat value concat ", 0"
    otherwise "freeze " concat machine concat " " concat value

left-machine is fn (ty : String) -> String
  shape is product-shape ty
  shape
    = "tree" then carrier ty
    otherwise prefix-machine (carrier ty)

pair-code is fn ((machine : String, tmp : String, left : String, right : String, a : String, b : String)) -> String
  first is tmp concat ".i"
  machine
    = "ptr" then tmp concat "=call ptr @p(ptr " concat left concat ",ptr " concat right concat ")
"
    otherwise first concat "=insertvalue " concat machine concat " poison, " concat (left-machine a) concat " " concat left concat ", 0
" concat tmp concat "=insertvalue " concat machine concat " " concat first concat ", " concat (typed-operand (b, right)) concat ", 1
"

# TOPAL-COMPILER-TUPLE-PARAMETER-001. A private argument and its
# projections are immutable. Reuse an incoming product prefix only
# when the containing function and both evaluated SSA operands match.
# A specialized closure gets its own symbol even if the names match.
projection-key is fn ((symbol : String, left : String, right : String)) -> String
  "/prefix/" concat symbol concat "/" concat left concat "/" concat right

prior-pair is fn ((machine : String, env : List String, key : String)) -> String
  machine
    = "bad" then "bad"
    = "ptr" then find-name (env, key)
    otherwise ""

make-pair is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, left-type : String, left : String, action : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  ty is left-type concat kind
  machine is pair-prefix (carrier ty, action)
  symbol is find-name (env, "/function")
  prior is prior-pair (machine, env, projection-key (symbol, left, value))
  prior
    = "bad" then bad-expr env
    = "" then (env, stack, ty, tmp, body concat (pair-code (machine, tmp, left, value, left-type, kind)), globals, increment stamp)
    otherwise (env, stack, ty, prior, body, globals, stamp)

extract-pair is fn ((machine : String, source : String, left : String, right : String)) -> String
  machine
    = "ptr" then left concat " = call ptr @left(ptr " concat source concat ")
" concat right concat " = call ptr @r(ptr " concat source concat ")
"
    otherwise left concat " = extractvalue " concat machine concat " " concat source concat ", 0
" concat right concat " = extractvalue " concat machine concat " " concat source concat ", 1
"

# TOPAL-COMPILER-FUNCTION-RESULT-001. The tag is only for
# observation. The private display constant identifies the retained
# definition during compilation, even if the tag is never consumed.
# TOPAL-COMPILER-FUNCTION-CAPTURE-RESULT-001. A factory returns
# the observation tag and exact immutable inputs in capture order.
# Keep a distinct SSA operand for each invocation, even after aliasing.
factory-machine is fn ((ty : String, extra : String)) -> String
  start is "{i32," concat (carrier ty)
  extra
    = "" then start concat "}"
    otherwise start concat "," concat (carrier extra) concat "}"

extract-extra is fn ((extra : String, ref : String, machine : String, pair : String)) -> String
  extra
    = "" then ""
    otherwise ref concat ".next = extractvalue " concat machine concat " " concat pair concat ", 2
"

captured-call is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, symbol : String, arguments : String, ty : String)) -> (List String, List String, String, String, String, String, String)
  extra is find-name (env, "/second-type/@returned." concat symbol)
  machine is factory-machine (ty, extra)
  ref is "%held." concat stamp concat "." concat symbol
  pair is "%factory." concat stamp
  code is pair concat " = call fastcc " concat machine concat " @f." concat symbol concat "(" concat arguments concat ")
" concat ref concat ".tag = extractvalue " concat machine concat " " concat pair concat ", 0
" concat ref concat ".data = extractvalue " concat machine concat " " concat pair concat ", 1
" concat (extract-extra (extra, ref, machine, pair)) concat ref concat " = freeze ptr @returned." concat symbol concat "
"
  (env, stack, "f", ref, body concat code, globals, increment stamp)

returned-call is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, symbol : String, arguments : String)) -> (List String, List String, String, String, String, String, String)
  ty is find-name (env, "/capture-type/@returned." concat symbol)
  call is "%tag." concat stamp concat " = call fastcc i32 @f." concat symbol concat "()
"
  ty
    = "" then (env, stack, "f", "@returned." concat symbol, body concat call, globals, increment stamp)
    otherwise captured-call (env, stack, body, globals, stamp, symbol, arguments, ty)


# TOPAL-COMPILER-FUNCTION-ROOT-DATA-001. A qualified root name
# never resolves through an unqualified local binding. Only the entry
# frame reads initialized root SSA values. Every other frame consumes
# its exact hidden parameters.
live-key is fn ((owner : String, member : String)) -> String
  "/live/" concat owner concat "/" concat member

live-ref is fn ((owner : String, member : String)) -> String
  owner
    = ".root" then "%x." concat member
    otherwise "%root." concat member

context-slot is fn (member : String) -> String
  "context." concat member

entry-member is fn ((env : List String, caller : String, slot : String)) -> String
  original is find-name (env, "/context-source/" concat slot)
  valid is fold-check (caller, ".root", usable (original, "ok"))
  valid
    = "ok" then original
    otherwise slot

live-argument is fn ((env : List String, caller : String, args : String, status : String), slot : String) -> (List String, String, String, String)
  member is entry-member (env, caller, slot)
  ty is find-name (env, live-key (caller, member))
  operand is typed-operand (ty, live-ref (caller, member))
  ty
    = "" then (env, caller, args, "bad")
    otherwise (env, caller, args concat ", " concat operand, status)

live-arguments is fn ((env : List String, caller : String, args : String, status : String)) -> String
  status
    = "bad" then ""
    otherwise args

live-suffix is fn ((env : List String, symbol : String)) -> String
  rest is after-tokens (cut-at (env, "//members/" concat symbol))
  members is before-tokens (cut-at (rest, "//end-members"))
  initial is (env, find-name (env, "/function"), "", "ok")
  final is members fold initial { state, x } state live-argument x
  live-arguments final

# These forms have one ordinary definition. Distinguish no hidden
# parameters from a missing argument for a required capture.
required-suffix is fn (args : String) -> String
  usable (args, args)

capture-suffix is fn ((env : List String, symbol : String)) -> String
  params is find-name (env, "/hidden/" concat symbol)
  params
    = "" then ""
    otherwise required-suffix (live-suffix (env, symbol))

ordinary-suffix is fn ((env : List String, symbol : String)) -> String
  context is find-name (env, "/context")
  context
    = "static" then "bad"
    otherwise capture-suffix (env, symbol)

suffix-check is fn ((suffix : String, valid : String)) -> String
  suffix
    = "bad" then "bad"
    otherwise valid

live-call is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, symbol : String, output : String, arguments : String)) -> (List String, List String, String, String, String, String, String)
  suffix is live-suffix (env, symbol)
  tmp is "%r" concat stamp
  line is tmp concat " = call fastcc " concat (carrier output) concat " @f." concat symbol concat "(" concat arguments concat suffix concat ")
"
  suffix
    = "" then bad-expr env
    otherwise (env, stack, output, tmp, body concat line, globals, increment stamp)

checked-call is fn (ty : String) -> String
  ty
    = "" then ""
    otherwise "live"

call-form is fn ((env : List String, symbol : String, ty : String)) -> String
  suffix is find-name (env, "/hidden/" concat symbol)
  suffix
    = "" then ty
    otherwise checked-call ty

typed-call is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, name : String, inputs : String, arguments : String)) -> (List String, List String, String, String, String, String, String)
  key is call-key (name, inputs)
  mode is select-mode (env, key)
  output is find-name (env, key concat "/" concat mode)
  symbol is qualified-symbol (env, name, inputs, mode)
  tmp is "%r" concat stamp
  convention is find-name (env, "/convention/" concat symbol)
  line is tmp concat "=call " concat convention concat (carrier output) concat " @f." concat symbol concat "(" concat arguments concat ")
"
  form is call-form (env, symbol, output)
  form
    = "" then bad-expr env
    = "live" then live-call (env, stack, body, globals, stamp, symbol, output, arguments)
    = "r" then returned-call (env, stack, body, globals, stamp, symbol, arguments)
    otherwise (env, stack, output, tmp, body concat line, globals, increment stamp)

# A single two-field product can supply a binary function. Evaluate
# the argument once before projecting either of its already typed fields.
pair-key is fn ((name : String, ty : String, suffix : String)) -> String
  name concat "/pair/" concat ty concat suffix

prefix-key is fn ((env : List String, name : String, ty : String)) -> String
  context is find-name (env, "/context")
  context
    = "static" then pair-key (name, ty, "/static")
    otherwise pair-key (name, ty, "")

project-inputs is fn ((fields : List String, left : String, right : String)) -> String
  (typed-operand (second fields, left)) concat ", " concat (typed-operand (hd fields, right))

project-call is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, name : String, inputs : String, value : String, kind : String)) -> (List String, List String, String, String, String, String, String)
  left is "%first." concat stamp
  right is "%last." concat stamp
  code is body concat (extract-pair (carrier kind, value, left, right))
  typed-call (env, stack, code, globals, stamp, name, inputs, project-inputs (reversed-fields kind, left, right))

literal-kind is fn (literal : String) -> String
  literal
    = "yes" then "n"
    = "zero" then "n"
    otherwise "i"

natural-argument is fn ((env : List String, name : String, value : String)) -> String
  step is find-name (env, "/restore")
  literal is find-name (env, "/natural/" concat value)
  step
    = name then "n"
    otherwise literal-kind literal

integer-argument is fn ((env : List String, name : String, kind : String, value : String)) -> String
  first is find-name (env, name concat "/first")
  selection is kind concat first
  selection
    = "in." then natural-argument (env, name, value)
    = "ni." then "i"
    otherwise kind

# TOPAL-COMPILER-FUNCTION-DECREASES-001. A proof for one argument
# must never validate an Int expression in another position.
package-natural is fn ((env : List String, name : String, position : String, value : String)) -> String
  key is position concat "/" concat name
  expected is find-name (env, "/nat-parameter/" concat key)
  expected
    = "n" then natural-argument (env, key, value)
    otherwise "i"

refined-input is fn ((env : List String, name : String, position : String, kind : String, value : String)) -> String
  kind
    = "i" then package-natural (env, name, position, value)
    otherwise kind

infix-key is fn ((name : String, left : String, right : String, suffix : String)) -> String
  name concat "/infix/" concat left concat "." concat right concat suffix

infix-suffix is fn (context : String) -> String
  context
    = "static" then "/static"
    otherwise ""

infix-inputs is fn ((env : List String, name : String, left : String, right : String, inputs : String)) -> String
  suffix is infix-suffix (find-name (env, "/context"))
  selected is find-name (env, infix-key (name, left, right, suffix))
  selected
    = "" then inputs
    otherwise selected

select-right is fn ((env : List String, name : String, left : String, right : String, inputs : String)) -> String
  right
    = "n" then infix-inputs (env, name, left, right, inputs)
    otherwise inputs

infix-selection is fn ((env : List String, name : String, left : String, right : String, inputs : String)) -> String
  left
    = "n" then infix-inputs (env, name, left, right, inputs)
    otherwise select-right (env, name, left, right, inputs)

accept-binary is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  inputs is (third stack) concat "." concat kind
  rest is more stack
  name is second stack
  left is refined-input (env, name, "left", third stack, hd rest)
  right is refined-input (env, name, "right", kind, value)
  selected is infix-selection (env, name, left, right, inputs)
  arguments is (typed-operand (third stack, hd rest)) concat ", " concat (typed-operand (kind, value))
  typed-call (env, tl rest, body, globals, stamp, name, selected, arguments)

# TOPAL-COMPILER-UNICODE-FOLD-001. The compiler source uses
# TOPAL-BOOT-PROFILE-006 to keep exact Unicode 17 literal contents.
# Paired uppercase and lowercase entries cover the regular mappings
# in the current repertoire. Empty evidence rejects an unknown scalar.
case-pair is fn ((needle : String, first : String, cap : String, small : String), ch : String) -> (String, String, String, String)
  ch
    = needle then (needle, "", first, ch)
    otherwise (needle, "", cap, small)

case-lookup is fn ((needle : String, first : String, cap : String, small : String), ch : String) -> (String, String, String, String)
  first
    = "" then (needle, ch, cap, small)
    = needle then (needle, "", first, ch)
    otherwise (needle, first, cap, small) case-pair ch

case-other is fn (ch : String) -> (String, String, String, String)
  ch byte-count Utf8
    = 1 then (ch, ch, ch, "break")
    otherwise ("", "", "", "bad")

regular-case is fn ((needle : String, first : String, cap : String, small : String)) -> (String, String, String, String)
  cap
    = "" then case-other needle
    otherwise (cap, small, small, "letter")

case-data is fn (ch : String) -> (String, String, String, String)
  letters is "AaBbCcDdEeFfGgHhIiJjKkLlMmNnOoPpQqRrSsTtUuVvWwXxYyZzÀàÁáÂâÃãÄäÅåÆæÇçÈèÉéÊêËëÌìÍíÎîÏïÐðÑñÒòÓóÔôÕõÖöØøÙùÚúÛûÜüÝýÞþŸÿΑαΒβΓγΔδΕεΖζΗηΘθΙιΚκΛλΜμΝνΞξΟοΠπΡρΣσΤτΥυΦφΧχΨψΩω"
  initial is (ch, "", "", "")
  final is (unicode-scalar-characters letters) fold initial { state, x } state case-lookup ("" concat x)
  regular-case final

# SpecialCasing and CaseFolding include expansions. The two
# sigma forms fold alike. Only lower uses contextual Final_Sigma.
case-info is fn (ch : String) -> (String, String, String, String)
  ch
    = "ß" then ("SS", ch, "ss", "letter")
    = "ẞ" then (ch, "ß", "ss", "letter")
    = "İ" then (ch, "i̇", "i̇", "letter")
    = "ı" then ("I", ch, ch, "letter")
    = "ς" then ("Σ", ch, "σ", "letter")
    = "'" then (ch, ch, ch, "skip")
    = "." then (ch, ch, ch, "skip")
    = ":" then (ch, ch, ch, "skip")
    = "^" then (ch, ch, ch, "skip")
    = "`" then (ch, ch, ch, "skip")
    = "́" then (ch, ch, ch, "skip")
    = "̀" then (ch, ch, ch, "skip")
    = "̇" then (ch, ch, ch, "skip")
    = "̈" then (ch, ch, ch, "skip")
    otherwise case-data ch

mapped-letter is fn ((cap : String, small : String, folded : String, class : String), op : String) -> String
  op
    = "upper" then cap
    = "lower" then small
    otherwise folded

case-class is fn ((cap : String, small : String, folded : String, class : String)) -> String
  class

sigma-form is fn (class : String) -> String
  class
    = "letter" then "σ"
    otherwise "ς"

flush-sigma is fn ((out : String, pending : String, after : String, following : String)) -> String
  pending
    = "yes" then out concat (sigma-form following) concat after
    otherwise out

case-skip is fn ((op : String, prior : String, pending : String, after : String, out : String, ch : String)) -> (String, String, String, String, String)
  pending
    = "yes" then (op, prior, pending, after concat ch, out)
    otherwise (op, prior, pending, after, out concat ch)

case-branch is fn ((dispatch : String, key : String)) -> String
  dispatch
    = "skip" then dispatch
    otherwise key

case-next is fn ((op : String, prior : String, pending : String, after : String, out : String), ch : String) -> (String, String, String, String, String)
  info is case-info ch
  class is case-class info
  text is flush-sigma (out, pending, after, class)
  key is op concat prior concat ch
  test is case-branch (class, key)
  test
    = "skip" then case-skip (op, prior, pending, after, out, ch)
    = "lowerletterΣ" then (op, "letter", "yes", "", text)
    otherwise (op, class, "", "", text concat (info mapped-letter op))

case-step is fn ((op : String, prior : String, pending : String, after : String, out : String), ch : String) -> (String, String, String, String, String)
  prior
    = "bad" then (op, "bad", "", "", "")
    = "prefix" then (op, "break", "", "", "")
    otherwise (op, prior, pending, after, out) case-next ch

case-final is fn ((op : String, prior : String, pending : String, after : String, out : String)) -> (String, String)
  prior
    = "bad" then ("bad", "")
    otherwise ("ok", flush-sigma (out, pending, after, "break"))

convert-case is fn ((op : String, raw : String)) -> (String, String)
  initial is (op, "prefix", "", "", "")
  final is (unicode-scalar-characters raw) fold initial { state, ch } state case-step ("" concat ch)
  case-final final

# TOPAL-COMPILER-STRING-CHARACTERS-FOREACH-001. Closed grapheme
# traversal uses only the classes proved here for Unicode 17. Other
# scripts, including Hangul and Indic contexts, need further rules.
class-test is fn ((needle : String, found : String), ch : String) -> (String, String)
  ch
    = needle then (needle, "yes")
    otherwise (needle, found)

class-hit is fn ((needle : String, found : String)) -> String
  found

member-of is fn ((ch : String, table : String)) -> String
  final is (unicode-scalar-characters table) fold (ch, "") { state, x } state class-test ("" concat x)
  class-hit final

# GB4 and GB5. CRLF has already been normalized. Treat all other
# nonprinting ASCII scalars as controls.
ascii-break is fn (ch : String) -> String
  table is ascii" !"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\]^_`abcdefghijklmnopqrstuvwxyz{|}~"ascii
  known is member-of (ch, table)
  known
    = "yes" then "ordinary"
    otherwise "control"

basic-letter is fn (ch : String) -> String
  class is case-class (case-info ch)
  class
    = "letter" then "ordinary"
    otherwise "bad"

picture-kind is fn (ch : String) -> String
  symbols is "😀😁😂😃😄😅😆😇😈😉😊😋😌😍😎😏😐😑😒😓😔😕😖😗😘😙😚😛😜😝😞😟😠😡😢😣😤😥😦😧😨😩😪😫😬😭😮😯😰😱😲😳😴😵😶😷😸😹😺😻😼😽😾😿🙀🙁🙂🙃🙄🙅🙆🙇🙈🙉🙊🙋🙌🙍🙎🙏👦👧👨👩🧑👶💻🔬🚀🌍🌎🌏🐱🐶🦊❤💋🏳🌈"
  picture is member-of (ch, symbols)
  picture
    = "yes" then "picture"
    otherwise basic-letter ch

regional-kind is fn (ch : String) -> String
  indicator is member-of (ch, "🇦🇧🇨🇩🇪🇫🇬🇭🇮🇯🇰🇱🇲🇳🇴🇵🇶🇷🇸🇹🇺🇻🇼🇽🇾🇿")
  indicator
    = "yes" then "regional"
    otherwise picture-kind ch

# U+0300..036F, variation selectors and emoji modifiers.
extend-kind is fn (ch : String) -> String
  marks is "̴̵̶̷̸̡̢̧̨̛̖̗̘̙̜̝̞̟̠̣̤̥̦̩̪̫̬̭̮̯̰̱̲̳̹̺̻̼͇͈͉͍͎̀́̂̃̄̅̆̇̈̉̊̋̌̍̎̏̐̑̒̓̔̽̾̿̀́͂̓̈́͆͊͋͌̕̚ͅ͏͓͔͕͖͙͚͐͑͒͗͛ͣͤͥͦͧͨͩͪͫͬͭͮͯ͘͜͟͢͝͞͠͡︀︁︂︃︄︅︆︇︈︉︊︋︌︍︎️🏻🏼🏽🏾🏿"
  modifier is member-of (ch, marks)
  modifier
    = "yes" then "extend"
    otherwise regional-kind ch

nonascii-break is fn (ch : String) -> String
  ch
    = "‍" then "joiner"
    otherwise extend-kind ch

cluster-class is fn (ch : String) -> String
  ch byte-count Utf8
    = 1 then ascii-break ch
    otherwise nonascii-break ch

# GB9 keeps marks and ZWJ with the preceding cluster. GB11 needs
# a picture with only Extend before its final ZWJ. GB12/13 pair
# adjacent regional indicators starting at the first one.
cluster-edge is fn ((prior : String, next : String)) -> String
  key is prior concat next
  key
    = "pictureextend" then "picture"
    = "picturejoiner" then "joined"
    = "joinedpicture" then "picture"
    = "regionalregional" then "paired"
    otherwise ""

extend-state is fn (edge : String) -> String
  edge
    = "" then "ordinary"
    otherwise edge

control-edge is fn ((prior : String, edge : String)) -> String
  prior
    = "control" then ""
    otherwise edge

cluster-rule is fn ((prior : String, next : String)) -> String
  edge is cluster-edge (prior, next)
  next
    = "bad" then "bad"
    = "extend" then extend-state edge
    = "joiner" then extend-state edge
    otherwise edge

cluster-push is fn ((items : List String, current : String)) -> List String
  current
    = "" then items
    otherwise items prepend current

cluster-scalar is fn ((items : List String, current : String, prior : String, next : String, ch : String)) -> (List String, String, String)
  edge is cluster-rule (prior, next)
  mode is control-edge (prior, edge)
  mode
    = "" then (cluster-push (items, current), ch, next)
    otherwise (items, current concat ch, mode)

cluster-step is fn ((items : List String, current : String, prior : String), ch : String) -> (List String, String, String)
  prior
    = "start" then (items, "", "")
    = "bad" then (items, "", prior)
    otherwise cluster-scalar (items, current, prior, cluster-class ch, ch)

cluster-end is fn ((items : List String, current : String, prior : String)) -> List String
  prior
    = "start" then Empty String
    = "bad" then Empty String
    otherwise (ordered (cluster-push (items, current))) prepend "ok"

closed-clusters is fn (raw : String) -> List String
  initial is (Empty String, "", "start")
  final is (unicode-scalar-characters raw) fold initial { state, ch } state cluster-step ("" concat ch)
  cluster-end final

# Store raw text separately from the LLVM descriptor, including a
# prefix for empty Strings and source-looking dictionary entries.
exact-string is fn ((env : List String, ref : String)) -> String
  literal is find-name (env, "/closed/" concat ref)
  ref
    = "@empty" then ":"
    otherwise find-name (env, "/utf/" concat literal)

# TOPAL-COMPILER-CHARACTER-001. A call may refine a known String
# only when the exact unary signature requires Character. Keep
# the nominal constraint distinct in the checked signature.
one-cluster is fn (raw : String) -> String
  items is closed-clusters raw
  fold-check (hd items, "ok", fold-check (third items, "", usable (second items, "ok")))

checked-character is fn (status : String) -> String
  status
    = "ok" then "2"
    otherwise "bad"

character-argument is fn ((env : List String, name : String, kind : String, value : String)) -> String
  expected is find-name (env, name concat "/first")
  key is kind concat expected
  key
    = "s2." then checked-character (one-cluster (exact-string (env, value)))
    = "2s." then "s"
    otherwise kind

argument-type is fn ((env : List String, name : String, kind : String, value : String)) -> String
  base is integer-base kind
  base
    = "s" then character-argument (env, name, kind, value)
    = "2" then character-argument (env, name, kind, value)
    = "i" then integer-argument (env, name, kind, value)
    otherwise kind

prefix-call is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, name : String, kind : String, value : String)) -> (List String, List String, String, String, String, String, String)
  inputs is find-name (env, prefix-key (env, name, kind))
  actual is argument-type (env, name, kind, value)
  inputs
    = "" then typed-call (env, stack, body, globals, stamp, name, actual concat ".", typed-operand (actual, value))
    otherwise project-call (env, stack, body, globals, stamp, name, inputs, value, kind)

# TOPAL-TYPE-BOOLEAN-LOGIC-001. Boolean values use the same private
# pointer slots as other values. Only a Boolean-typed operand can be
# tested this way. Evaluate both operands before emitting the i1 operation.
boolean-op is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  line is "%lhs." concat stamp concat " = icmp ne ptr " concat (second stack) concat ", null
%rhs." concat stamp concat " = icmp ne ptr " concat value concat ", null
%bool." concat stamp concat " = " concat (hd stack) concat " i1 %lhs." concat stamp concat ", %rhs." concat stamp concat "
" concat tmp concat " = select i1 %bool." concat stamp concat ", ptr @truth, ptr null
"
  kind
    = "b" then (env, skip-two stack, "b", tmp, body concat line, globals, increment stamp)
    otherwise bad-expr env

# TOPAL-COMPILER-TUPLE-EQUALITY-001. Check every leaf, including
# the fields of a nested product. Representation does not prove
# that a payload has canonical equality.
comparable-nominal is fn ((env : List String, ty : String, shape : String)) -> String
  shape
    = "tree" then "x"
    otherwise (element-of ty) concat (payload-of ty) concat (enum-size (env, ty)) concat (find-name (env, "/sum/" concat ty)) concat (modular-type ty)

comparable-member is fn ((env : List String, ty : String)) -> String
  shape is product-shape ty
  ty
    = "c" then ""
    = "o" then ""
    = "4" then "x"
    = "2" then "x"
    = "C" then "x"
    = "Q" then "x"
    = "A" then "x"
    = "Z" then "x"
    = "t" then "x"
    = "i" then "x"
    = "n" then "x"
    = "q" then "x"
    = "s" then "x"
    = "u" then "x"
    = "b" then "x"
    = "d" then "x"
    = "e" then "x"
    = "I" then "x"
    = "S" then "x"
    otherwise comparable-nominal (env, ty, shape)

check-member is fn ((env : List String, valid : String), field : String) -> (List String, String)
  valid
    = "" then (env, "")
    otherwise (env, comparable-member (env, field))

checked-members is fn ((env : List String, valid : String)) -> String
  valid

comparable-fields is fn ((env : List String, ty : String)) -> String
  fields is raw-fields ty
  final is fields fold (env, "x") { state, field } state check-member field
  checked-members final

comparable-pair is fn ((env : List String, ty : String)) -> String
  fields is reversed-fields ty
  next is second fields
  next
    = "" then ""
    otherwise comparable-fields (env, ty)

# TOPAL-TYPE-EQUALITY-001. The representation may be shared, but
# String and Int never implicitly convert into one another.
equality-field is fn (status : String, field : String) -> String
  row is (row-family field) concat (collection-kind field)
  row
    = "" then status
    otherwise ""

nominal-equality is fn ((env : List String, pending : List String, ty : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  base is (comparable-nominal (env, ty, "")) concat (comparable-pair (env, ty))
  fields is raw-fields ty
  count is fields fold base { state, x } state equality-field x
  count
    = "" then bad-expr env
    otherwise (env, pending, "", "", body, globals, stamp)

equality-base is fn (kind : String) -> String
  kind
    = "2" then "s"
    otherwise integer-base kind

equality-frame is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String)) -> (List String, List String, String, String, String, String, String)
  base is equality-base kind
  pending is stack prepend value prepend base prepend op
  base
    = "6" then (env, pending, "", "", body, globals, stamp)
    = "c" then bad-expr env
    = "o" then bad-expr env
    = "A" then (env, pending, "", "", body, globals, stamp)
    = "Z" then (env, pending, "", "", body, globals, stamp)
    = "t" then (env, pending, "", "", body, globals, stamp)
    = "d" then (env, pending, "", "", body, globals, stamp)
    = "e" then (env, pending, "", "", body, globals, stamp)
    = "b" then (env, pending, "", "", body, globals, stamp)
    = "s" then (env, pending, "", "", body, globals, stamp)
    = "u" then (env, pending, "", "", body, globals, stamp)
    = "i" then (env, pending, "", "", body, globals, stamp)
    = "q" then (env, pending, "", "", body, globals, stamp)
    otherwise nominal-equality (env, pending, kind, body, globals, stamp)

# TOPAL-TYPE-OPTIONAL-EQUALITY-001. Test alternatives before reading
# either payload. Booleans have a distinct pointer representation.
cell-test is fn ((operation : String, inner : String, left : String, right : String)) -> String
  prefix is "call i1 @" concat operation concat ".equal(ptr " concat left concat ", ptr " concat right
  inner
    = "q" then "call i1 @optional.ratio.equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "j" then "call i1 @list.option.equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "ij" then "call i1 @list.option.equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "is" then "call i1 @optional.product.equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "G" then "call i1 @pair.option.equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "" then "call i1 @equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "d" then "call i1 @same.length(ptr " concat left concat ", ptr " concat right concat ")"
    = "e" then "call i1 @same.length(ptr " concat left concat ", ptr " concat right concat ")"
    = "b" then prefix concat ", i1 true)"
    otherwise prefix concat ", i1 false)"

list-test is fn ((item : String, left : String, right : String)) -> String
  shape is product-shape item
  shape
    = "{ptr,ptr}" then "call i1 @pair.entries.equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "i32" then "call i1 @tag.entries.equal(ptr " concat left concat ", ptr " concat right concat ")"
    otherwise cell-test ("list", item, left, right)

container-test is fn ((kind : String, left : String, right : String)) -> String
  item is element-of kind
  key is nested-key (item, numeric-depth kind)
  key
    = "/nested" then "call i1 @levels.v" concat (numeric-depth kind) concat ".equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "G" then "call i1 @rows.equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "4" then "call i1 @optional.ratios.equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "q" then "call i1 @ratios.equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "I" then "call i1 @optional.entries.equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "S" then "call i1 @optional.entries.equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "" then cell-test ("optional", payload-of kind, left, right)
    otherwise list-test (item, left, right)

data-test is fn ((kind : String, left : String, right : String)) -> String
  shape is product-shape kind
  shape
    = "i32" then "icmp eq i32 " concat left concat ", " concat right
    otherwise container-test (kind, left, right)

equality-test is fn ((kind : String, left : String, right : String)) -> String
  kind
    = "q" then "call i1 @ratio.equal(ptr " concat left concat ", ptr " concat right concat ")"
    = "d" then "icmp eq i8 " concat left concat ", " concat right
    = "e" then "icmp eq i8 " concat left concat ", " concat right
    = "b" then "icmp eq ptr " concat left concat ", " concat right
    otherwise data-test (kind, left, right)

equality-result is fn (op : String) -> String
  op
    = "=" then ", ptr @truth, ptr null"
    otherwise ", ptr null, ptr @truth"

# One path per node. A preorder walk assigns LLVM indices from the
# outside in. Consumers visit them in reverse, alongside raw-fields.
tree-path is fn ((pending : List String, paths : List String), token : String) -> (List String, List String)
  path is hd pending
  rest is tl pending
  out is paths prepend path
  token
    = "Q" then (rest prepend (path concat ", 1") prepend (path concat ", 0"), out)
    otherwise (rest, out)

tree-path-list is fn ((pending : List String, paths : List String)) -> List String
  paths

tree-paths is fn (tokens : List String) -> List String
  nil is Empty String
  initial is (nil prepend "", nil)
  final is (ordered tokens) fold initial { state, token } state tree-path token
  tree-path-list final

tree-test is fn ((paths : List String, left : String, right : String, code : String, prior : String, mark : String), token : String) -> (List String, String, String, String, String, String)
  a is "%tree.a." concat mark
  b is "%tree.b." concat mark
  path is hd paths
  test is "%leaf." concat mark
  result is "%all." concat mark
  token
    = "Q" then (tl paths, left, right, code, prior, mark)
    otherwise (tl paths, left, right, code concat a concat " = extractvalue " concat left concat path concat "
" concat b concat " = extractvalue " concat right concat path concat "
" concat test concat " = " concat (equality-test (token, a, b)) concat "
" concat result concat " = and i1 " concat prior concat ", " concat test concat "
", result, mark concat "p")

tree-answer is fn ((paths : List String, left : String, right : String, code : String, prior : String, mark : String), result : String) -> String
  code concat result concat " = freeze i1 " concat prior

tree-equality is fn ((ty : String, left : String, right : String, mark : String, result : String)) -> String
  tokens is raw-fields ty
  machine is (tree-machine ty) concat " "
  initial is (tree-paths tokens, machine concat left, machine concat right, "", "true", mark)
  final is tokens fold initial { state, token } state tree-test token
  final tree-answer result

slot-layout is fn (payload : String) -> String
  machine is carrier payload
  (unicode-scalar-characters machine) fold "k" { text, ch } text layout-letter ("" concat ch)

product-slot is fn ((payload : String, extra : String)) -> String
  extra
    = "" then "Q" concat payload
    otherwise "/flat"

slot-code is fn (payload : String) -> String
  fields is reversed-fields payload
  more-fields is second fields
  more-fields
    = "" then payload
    otherwise product-slot (payload, third fields)

# The tag comparison has already selected the active payload. A
# flat row uses a pointer prefix, unlike the SSA fields of a pair.
flat-part is fn ((remaining : List String, left : String, right : String, mark : String, prior : String, code : String, ty : String)) -> (List String, String, String, String, String, String)
  a is "%prior.a." concat mark
  b is "%prior.b." concat mark
  x is "%entry.a." concat mark
  y is "%entry.b." concat mark
  next is "%matched." concat mark
  loads is (extract-pair ("ptr", left, a, x)) concat (extract-pair ("ptr", right, b, y))
  line is loads concat "%same." concat mark concat " = " concat (equality-test (ty, x, y)) concat "
" concat next concat " = and i1 " concat prior concat ", %same." concat mark concat "
"
  (remaining, a, b, mark concat "p", next, code concat line)

flat-test is fn ((fields : List String, left : String, right : String, mark : String, prior : String, code : String), ty : String) -> (List String, String, String, String, String, String)
  rest is tl fields
  rest
    Empty then (fields, left, right, mark, prior, code)
    Entry (one, others) then flat-part (rest, left, right, mark, prior, code, ty)

flat-answer is fn ((fields : List String, left : String, right : String, mark : String, prior : String, code : String), result : String) -> String
  code concat "%same." concat mark concat " = " concat (equality-test (hd fields, left, right)) concat "
" concat result concat " = and i1 " concat prior concat ", %same." concat mark

flat-equality is fn ((fields : List String, left : String, right : String, mark : String, result : String)) -> String
  initial is (fields, left, right, mark concat "p", "true", "")
  final is fields fold initial { state, x } state flat-test x
  final flat-answer result

ordinary-slot-test is fn ((payload : String, left : String, right : String, mark : String, result : String)) -> String
  ty is slot-code payload
  ty
    = "/flat" then flat-equality (reversed-fields payload, left, right, mark, result)
    = payload then result concat " = " concat (equality-test (payload, left, right))
    otherwise tree-equality (ty, left, right, mark, result)

# TOPAL-COMPILER-SUM-EQUALITY-001. Dispatch only on equal tags.
# Invalid tags and unequal alternatives reach the false edge without
# reading a slot. The merge feeds the same Boolean selection as scalars.
slot-test is fn ((payload : String, left : String, right : String, mark : String, result : String)) -> String
  shape is product-shape payload
  shape
    = "sum" then result concat " = call fastcc i1 @same." concat payload concat "(" concat (typed-operand (payload, left)) concat ", " concat (typed-operand (payload, right)) concat ")"
    otherwise ordinary-slot-test (payload, left, right, mark, result)

sum-labels is fn ((env : List String, ty : String)) -> List String
  rest is after-tokens (cut-at (env, "//options/" concat ty))
  before-tokens (cut-at (rest, "//end-options"))

active-slot is fn ((env : List String, tag : String, payload : String, a : String, b : String, mark : String, result : String)) -> String
  machine is find-name (env, "/record/" concat tag)
  payload
    = "record" then result concat " = call fastcc i1 @same.record." concat tag concat "(" concat machine concat " " concat a concat ", " concat machine concat " " concat b concat ")"
    otherwise slot-test (payload, a, b, mark, result)

compare-slot is fn ((env : List String, tag : String, payload : String, slot : String, left : String, right : String, mark : String)) -> (String, String)
  a is "%a." concat mark
  b is "%b." concat mark
  result is "%equal." concat mark
  test is a concat " = extractvalue " concat left concat ", " concat slot concat "
" concat b concat " = extractvalue " concat right concat ", " concat slot concat "
" concat (active-slot (env, tag, payload, a, b, mark, result)) concat "
"
  payload
    = "" then ("", "true")
    otherwise (test, result)

compare-arm is fn ((test : String, answer : String), stamp : String) -> String
  test concat "br label %merge." concat stamp concat "
"

compare-incoming is fn ((test : String, answer : String), mark : String) -> String
  ", [" concat answer concat ", %compare." concat mark concat "]"

compare-label is fn ((env : List String, stamp : String, left : String, right : String, table : String, arms : String, incoming : String), tag : String) -> (List String, String, String, String, String, String, String)
  index is find-name (env, "/index/" concat tag)
  mark is stamp concat "." concat index
  payload is find-name (env, "/payload/" concat tag)
  slot is find-name (env, "/slot/" concat tag)
  answer is compare-slot (env, tag, payload, slot, left, right, mark)
  entry is table concat "i32 " concat index concat ", label %compare." concat mark concat "
"
  code is arms concat "compare." concat mark concat ":
" concat (answer compare-arm stamp)
  (env, stamp, left, right, entry, code, incoming concat (answer compare-incoming mark))

compare-end is fn ((env : List String, stamp : String, left : String, right : String, table : String, arms : String, incoming : String)) -> String
  "%left.tag." concat stamp concat " = extractvalue " concat left concat ", 0
%right.tag." concat stamp concat " = extractvalue " concat right concat ", 0
%tags." concat stamp concat " = icmp eq i32 %left.tag." concat stamp concat ", %right.tag." concat stamp concat "
br i1 %tags." concat stamp concat ", label %dispatch." concat stamp concat ", label %different." concat stamp concat "
dispatch." concat stamp concat ":
switch i32 %left.tag." concat stamp concat ", label %different." concat stamp concat " [
" concat table concat "]
" concat arms concat "different." concat stamp concat ":
br label %merge." concat stamp concat "
merge." concat stamp concat ":
%same." concat stamp concat " = phi i1 [false, %different." concat stamp concat "]" concat incoming

compare-sum is fn ((env : List String, stamp : String, kind : String, left : String, right : String)) -> String
  labels is sum-labels (env, kind)
  initial is (env, stamp, typed-operand (kind, left), typed-operand (kind, right), "", "", "")
  final is labels fold initial { state, tag } state compare-label tag
  compare-end final

comparison-call is fn ((env : List String, kind : String, left : String, right : String)) -> String
  fields is row-family kind
  fields
    = "" then equality-test (kind, left, right)
    otherwise "call i1 " concat (find-name (env, "/row-prefix")) concat kind concat "(ptr " concat left concat ", ptr " concat right concat ")"

compare-value is fn ((env : List String, stamp : String, kind : String, left : String, right : String)) -> String
  shape is product-shape kind
  shape
    = "sum" then compare-sum (env, stamp, kind, left, right)
    = "tree" then tree-equality (kind, left, right, stamp, "%same." concat stamp)
    otherwise "%same." concat stamp concat " = " concat (comparison-call (env, kind, left, right))

compare-pair is fn ((env : List String, stamp : String, kind : String, left : String, right : String, fields : List String)) -> String
  machine is carrier kind
  a is stamp concat ".a"
  b is stamp concat ".b"
  x is extract-pair (machine, left, "%left." concat a, "%left." concat b)
  y is extract-pair (machine, right, "%right." concat a, "%right." concat b)
  first is compare-value (env, a, second fields, "%left." concat a, "%right." concat a)
  last is compare-value (env, b, hd fields, "%left." concat b, "%right." concat b)
  x concat y concat first concat "
" concat last concat "
%same." concat stamp concat " = and i1 %same." concat a concat ", %same." concat b

# A flat product with three or more fields stores the earlier
# fields in its left prefix. Walk both immutable values together.
# The two complete expressions have already run in source order.
compare-prefix is fn ((env : List String, fields : List String, left : String, right : String, mark : String, code : String, prior : String, ty : String)) -> (List String, List String, String, String, String, String, String)
  machine is fields-machine fields
  a is "%left.rest." concat mark
  b is "%right.rest." concat mark
  x is "%left.item." concat mark
  y is "%right.item." concat mark
  test is compare-value (env, mark, ty, x, y)
  next is "%all." concat mark
  line is (extract-pair (machine, left, a, x)) concat (extract-pair (machine, right, b, y)) concat test concat "
" concat next concat " = and i1 " concat prior concat ", %same." concat mark concat "
"
  (env, tl fields, a, b, mark concat "p", code concat line, next)

compare-step is fn ((env : List String, fields : List String, left : String, right : String, mark : String, code : String, prior : String), ty : String) -> (List String, List String, String, String, String, String, String)
  rest is tl fields
  rest
    Empty then (env, fields, left, right, mark, code, prior)
    Entry (one, others) then compare-prefix (env, fields, left, right, mark, code, prior, ty)

product-test-end is fn ((env : List String, fields : List String, left : String, right : String, mark : String, code : String, prior : String), stamp : String) -> String
  first is compare-value (env, mark, hd fields, left, right)
  code concat first concat "
%same." concat stamp concat " = and i1 " concat prior concat ", %same." concat mark

compare-product is fn ((env : List String, stamp : String, left : String, right : String, fields : List String)) -> String
  initial is (env, fields, left, right, stamp concat "p", "", "true")
  final is fields fold initial { state, ty } state compare-step ty
  final product-test-end stamp

compare-aggregate is fn ((env : List String, stamp : String, kind : String, left : String, right : String, fields : List String)) -> String
  extra is third fields
  extra
    = "" then compare-pair (env, stamp, kind, left, right, fields)
    otherwise compare-product (env, stamp, left, right, fields)

compare-operands is fn ((env : List String, stamp : String, kind : String, left : String, right : String)) -> String
  fields is reversed-fields kind
  second-type is second fields
  second-type
    = "" then compare-value (env, stamp, kind, left, right)
    otherwise compare-aggregate (env, stamp, kind, left, right, fields)

finite-domain is fn ((env : List String, ref : String, ty : String)) -> String
  direction is number-direction (number-fact (env, ref))
  direction
    = "" then ty
    otherwise ""

mixed-equality is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, left : String, right : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  whole is tmp concat ".whole"
  line is (numeric-call (whole, "q", "cons", left, "@ratio.one")) concat "%same." concat stamp concat " = " concat (equality-test ("q", whole, right)) concat "
" concat tmp concat " = select i1 %same." concat stamp concat (equality-result (hd stack)) concat "
"
  pair is finite-domain (env, left, (second stack) concat (integer-base kind))
  pair
    = "iq" then (env, more stack, "b", tmp, body concat line, globals, increment stamp)
    = "qi" then (env, more stack, "b", tmp, body concat line, globals, increment stamp)
    otherwise bad-expr env

# TOPAL-COMPILER-RESULT-001. A success has tag zero and one
# immutable pointer payload. Allocate only when crossing from
# the declared success type. A Result already carries its own tag.
success-call is fn ((tmp : String, value : String)) -> String
  tmp concat " = call ptr @cell(ptr null, ptr " concat value concat ")
store i64 0, ptr " concat tmp concat ", align 8
"

box-success is fn ((tmp : String, value : String, ty : String)) -> String
  machine is carrier ty
  machine
    = "{ptr,ptr}" then tmp concat ".pair = call ptr @reserve(i64 16)
store {ptr,ptr} " concat value concat ", ptr " concat tmp concat ".pair, align 8
" concat (success-call (tmp, tmp concat ".pair"))
    otherwise success-call (tmp, value)

# TOPAL-COMPILER-GENERATOR-NESTED-RESULT-001. The right
# operand is a fresh success so an Error on the left cannot match.
compare-success is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  rhs is tmp concat ".success"
  code is body concat (box-success (rhs, value, kind))
  line is "%same." concat stamp concat " = call i1 @result.row.equal(ptr " concat (third stack) concat ", ptr " concat rhs concat ")
" concat tmp concat " = select i1 %same." concat stamp concat (equality-result (hd stack)) concat "
"
  kind
    = "is" then (env, more stack, "b", tmp, code concat line, globals, increment stamp)
    otherwise bad-expr env

plain-equality is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  base is equality-base kind
  test is compare-operands (env, stamp, base, third stack, value)
  expected is second stack
  line is test concat "
" concat tmp concat " = select i1 %same." concat stamp concat (equality-result (hd stack)) concat "
"
  base
    = expected then (env, more stack, "b", tmp, body concat line, globals, increment stamp)
    = "q" then mixed-equality (env, stack, kind, value, body, globals, stamp, third stack, value)
    = "i" then mixed-equality (env, stack, kind, value, body, globals, stamp, value, third stack)
    otherwise bad-expr env

equality-op is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  expected is second stack
  expected
    = "6" then compare-success (env, stack, kind, value, body, globals, stamp)
    otherwise plain-equality (env, stack, kind, value, body, globals, stamp)

# TOPAL-LIST-ENTRY-COUNT-001 and TOPAL-LIST-EMPTY-PREDICATE-001.
observed-list is fn ((env : List String, stack : List String, op : String, tmp : String, body : String, globals : String, stamp : String, emptiness : String, count : String)) -> (List String, List String, String, String, String, String, String)
  op
    = "empty?" then (env, stack, "b", tmp, body concat emptiness, globals, increment stamp)
    otherwise (env, stack, "i", tmp, body concat count, globals, increment stamp)

list-counter is fn (ty : String) -> String
  item is inline-item ty
  item
    = "G" then "@rows.count"
    = "" then "@entry.count"
    otherwise "@pair.count"

list-tail is fn (ty : String) -> String
  item is pair-item ty
  item
    = "" then "@r"
    otherwise "@pair.tail"

# TOPAL-COLLECTION-ENTRY-COUNT-001 and
# TOPAL-COLLECTION-EMPTY-PREDICATE-001. Count includes every
# occurrence in a Bag. An empty header has a null entry chain.
header-observation is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  ty is collection-kind kind
  tmp is "%r" concat stamp
  empty is tmp concat ".list = call ptr @r(ptr " concat value concat ")
" concat tmp concat ".empty = icmp eq ptr " concat tmp concat ".list, null
" concat tmp concat " = select i1 " concat tmp concat ".empty, ptr @truth, ptr null
"
  count is tmp concat " = call ptr @left(ptr " concat value concat ")
"
  ty
    = "" then bad-expr env
    otherwise observed-list (env, tl stack, hd stack, tmp, body, globals, stamp, empty, count)

build-collection is fn ((env : List String, stack : List String, ty : String, value : String, body : String, globals : String, stamp : String, policy : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  line is tmp concat " = call ptr @collection.make(ptr " concat value concat ", i8 " concat policy concat ")
"
  policy
    = "" then bad-expr env
    otherwise (env, stack, ty, tmp, body concat line, globals, increment stamp)

collect-values is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  op is kind concat (hd stack)
  op
    = "jcollect-set" then build-collection (env, tl stack, "_CS_", value, body, globals, stamp, "1")
    = "jcollect-bag" then build-collection (env, tl stack, "_CB_", value, body, globals, stamp, "2")
    = "Hcollect-map" then (env, tl stack, "resolve-map", value, body, globals, stamp)
    otherwise bad-expr env

proven-policy is fn (policy : String) -> String
  policy
    = "reject" then "3"
    otherwise ""

map-policy is fn ((env : List String, ref : String, x : String)) -> String
  unique is find-name (env, "/unique/" concat ref)
  policy is fold-check (unique, "unique", x)
  x
    = "keep-first" then "3"
    = "keep-last" then "4"
    otherwise proven-policy policy

array-source is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  size is find-name (env, "/extent/" concat value)
  valid is usable (size, kind)
  valid
    = "j" then (env, stack prepend size, "array-source", value, body, globals, stamp)
    otherwise bad-expr env

collect-array is fn ((env : List String, stack : List String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  ty is "_C" concat (hd stack) concat "_"
  x
    = "Array" then build-collection (env, tl stack, ty, value, body, globals, stamp, "0")
    otherwise bad-expr env

sequence-unary is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String)) -> (List String, List String, String, String, String, String, String)
  key is kind concat "/" concat op
  tmp is "%r" concat stamp
  line is body concat tmp concat " = call "
  arg is "(ptr " concat value concat ")
"
  key
    = "j/collect" then (env, stack, kind, value, body, globals, stamp)
    = "l/collect" then (env, stack, kind, value, body, globals, stamp)
    = "j/entries" then (env, stack, "_XI_", tmp, line concat "ptr @entries" concat arg, globals, increment stamp)
    = "F/unzip" then (env, stack, "jj", tmp, line concat "{ptr,ptr} @unzip" concat arg, globals, increment stamp)
    = "l/String" then (env, stack, "s", tmp, line concat "ptr @join.items" concat arg, globals, increment stamp)
    otherwise bad-expr env

ordered-collection is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  kind
    = "l" then (env, stack, "string-source", value, body, globals, stamp)
    otherwise array-source (env, stack, kind, value, body, globals, stamp)

list-observation is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  ty is element-of kind
  op is hd stack
  tmp is "%r" concat stamp
  emptiness is "%empty." concat stamp concat " = icmp eq ptr " concat value concat ", null
" concat tmp concat " = select i1 %empty." concat stamp concat ", ptr @truth, ptr null
"
  count is tmp concat " = call ptr " concat (list-counter kind) concat "(ptr " concat value concat ")
"
  ty
    = "" then header-observation (env, stack, kind, value, body, globals, stamp)
    otherwise observed-list (env, tl stack, op, tmp, body, globals, stamp, emptiness, count)

# A range carries its ordered domain separately from its pointer.
endpoint-type is fn (kind : String) -> String
  kind
    = "7" then "i"
    = "8" then "q"
    otherwise ""

range-comparator is fn (kind : String) -> String
  kind
    = "7" then "@f..int.compare"
    otherwise "@range.compare"

range-flags is fn (op : String) -> String
  op
    = "..=" then "@truth, ptr @truth"
    = ".." then "@truth, ptr null"
    = "<..=" then "null, ptr @truth"
    = "<.." then "null, ptr null"
    otherwise ""

range-domain is fn ((a : String, b : String)) -> String
  pair is a concat b
  pair
    = "ii" then "7"
    = "iq" then "8"
    = "qi" then "8"
    = "qq" then "8"
    otherwise ""

checked-interval is fn ((env : List String, first : String, kind : String, left : String, right : String)) -> String
  pair is first concat kind
  pair
    = "iq" then finite-domain (env, left, "8")
    = "qi" then finite-domain (env, right, "8")
    otherwise range-domain (first, kind)

convert-bound is fn ((ty : String, kind : String, tmp : String)) -> String
  pair is ty concat kind
  pair
    = "8i" then tmp
    otherwise ""

range-conversion is fn ((name : String, value : String)) -> String
  name
    = "" then ""
    otherwise numeric-call (name, "q", "cons", value, "@ratio.one")

range-operand is fn ((name : String, value : String)) -> String
  name
    = "" then value
    otherwise name

range-creation is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  flags is range-flags (second stack)
  first is third stack
  rest is more stack
  left is hd rest
  ty is checked-interval (env, first, kind, left, value)
  a is convert-bound (ty, first, tmp concat ".lo")
  b is convert-bound (ty, kind, tmp concat ".hi")
  code is body concat (range-conversion (a, left)) concat (range-conversion (b, value))
  line is tmp concat " = call ptr @range.make(ptr " concat (range-operand (a, left)) concat ", ptr " concat (range-operand (b, value)) concat ", ptr " concat flags concat ")
"
  ty
    = "" then bad-expr env
    otherwise (env, tl rest, ty, tmp, code concat line, globals, increment stamp)

range-membership is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, interval : String, ty : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  converted is convert-bound (ty, kind, tmp concat ".whole")
  code is body concat (range-conversion (converted, value))
  line is tmp concat " = call ptr @range.contains(ptr " concat interval concat ", ptr " concat (range-operand (converted, value)) concat ", ptr " concat (range-comparator ty) concat ")
"
  domain is endpoint-type ty
  valid is usable (domain, fold-check (checked-interval (env, domain, kind, interval, value), ty, "ok"))
  valid
    = "ok" then (env, stack, "b", tmp, code concat line, globals, increment stamp)
    otherwise bad-expr env

range-operation is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  op is second stack
  first is third stack
  rest is more stack
  left is hd rest
  tmp is "%r" concat stamp
  line is tmp concat " = call ptr @range.meet(ptr " concat left concat ", ptr " concat value concat ", ptr " concat (range-comparator kind) concat ")
"
  same is usable (endpoint-type kind, fold-check (kind, first, op))
  op
    = "in" then range-membership (env, tl rest, first, left, body, globals, stamp, value, kind)
    = "contains" then range-membership (env, tl rest, kind, value, body, globals, stamp, left, first)
    = same then (env, tl rest, kind, tmp, body concat line, globals, increment stamp)
    otherwise bad-expr env

range-side is fn (op : String) -> String
  op
    = "range-lower" then "left"
    = "range-lower-inclusive?" then "left"
    otherwise "r"

range-observation is fn ((op : String, domain : String)) -> String
  op
    = "range-lower" then domain
    = "range-upper" then domain
    otherwise "b"

range-projection is fn (ty : String) -> String
  ty
    = "b" then "r"
    otherwise "left"

observe-range is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  op is hd stack
  domain is endpoint-type kind
  ty is range-observation (op, domain)
  read is tmp concat ".side = call ptr @" concat (range-side op) concat "(ptr " concat value concat ")
"
  end is tmp concat ".side)
"
  empty is tmp concat " = call ptr @range.empty(ptr " concat value concat ", ptr " concat (range-comparator kind) concat ")
"
  valid is usable (domain, op)
  valid
    = "bad" then bad-expr env
    = "empty?" then (env, tl stack, ty, tmp, body concat empty, globals, increment stamp)
    otherwise (env, tl stack, ty, tmp, body concat read concat tmp concat " = call ptr @" concat (range-projection ty) concat "(ptr " concat end, globals, increment stamp)

# TOPAL-STRING-EMPTY-PREDICATE-001. A concatenation may be a tree.
# Test the preserved length without copying or displaying the value.
empty-predicate is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  line is "%len." concat stamp concat " = call i64 @size(ptr " concat value concat ")
%empty." concat stamp concat " = icmp eq i64 %len." concat stamp concat ", 0
" concat tmp concat " = select i1 %empty." concat stamp concat ", ptr @truth, ptr null
"
  kind
    = "s" then (env, tl stack, "b", tmp, body concat line, globals, increment stamp)
    = "7" then observe-range (env, stack, kind, value, body, globals, stamp)
    = "8" then observe-range (env, stack, kind, value, body, globals, stamp)
    otherwise list-observation (env, stack, kind, value, body, globals, stamp)

# TOPAL-LIST-REST-001 and TOPAL-LIST-UNCONS-001. A present entry
# already is the (Int, List Int) pair. Wrap that entry or its tail
# in a fresh Some. The empty branch never touches either field.
projection-body is fn (op : String) -> String
  op
    = "rest" then "%payload = call ptr @r(ptr %xs)
"
    otherwise "%payload = getelementptr i8, ptr %xs, i64 0
"

projection-helper is fn ((label : String, op : String)) -> String
  "define internal ptr " concat label concat "(ptr %xs) {
  %missing = icmp eq ptr %xs, null
  br i1 %missing, label %none, label %entry
none:
  ret ptr null
entry:
  " concat (projection-body op) concat "  %some = call ptr @cons(ptr %payload, ptr null)
  ret ptr %some
}
"

projection-type is fn (op : String) -> String
  op
    = "rest" then "J"
    otherwise "P"

list-projection is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  label is "@projection." concat (find-name (env, "/function")) concat "." concat stamp
  tmp is "%r" concat stamp
  op is hd stack
  code is body concat tmp concat " = call ptr " concat label concat "(ptr " concat value concat ")
"
  kind
    = "j" then (env, tl stack, projection-type op, tmp, code, globals concat (projection-helper (label, op)), increment stamp)
    otherwise bad-expr env

# Only accept represented row leaves. A new wrapper never erases
# an unrecognised classifier or changes a sum to a pointer.
row-member is fn (status : String, field : String) -> String
  field
    = "i" then status
    = "n" then status
    = "s" then status
    = "b" then status
    = "I" then status
    = "B" then status
    = "S" then status
    = "J" then status
    = "P" then status
    = "5" then status
    = "j" then status
    = "F" then status
    = "L$n_" then status
    otherwise usable ((row-family field) concat (collection-kind field), status)

row-inference is fn (kind : String) -> String
  fields is raw-fields kind
  valid is fields fold (usable (second fields, "ok")) { state, x } state row-member x
  valid
    = "ok" then row-product ("P", kind)
    otherwise ""

inferred-option is fn (kind : String) -> String
  basic is row-option kind
  basic
    = "" then row-inference kind
    otherwise basic

# TOPAL-LIST-FIRST-001. A List cell already has the discriminator
# and first field of an Optional. No load or tail copy is needed.

first-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  ty is inferred-option (element-of kind)
  ty
    = "" then bad-expr env
    otherwise (env, tl stack, ty, value, body, globals, stamp)

# TOPAL-COMPILER-LIST-EFFECT-CORE-001 and
# TOPAL-COMPILER-LIST-COMPLETED-CORE-001. A List cell reserves one
# aligned slot for the head even when the value occupies one byte.
cons-call is fn ((item : String, value : String, tail : String)) -> String
  machine is carrier item
  machine
    = "i8" then "@singleton.cons(i8 " concat value concat ", ptr " concat tail concat ")"
    = "i32" then "@tag.cons(i32 " concat value concat ", ptr " concat tail concat ")"
    = "{ptr,ptr}" then "@pair.cons({ptr,ptr} " concat value concat ", ptr " concat tail concat ")"
    otherwise "@cons(ptr " concat value concat ", ptr " concat tail concat ")"

append-call is fn ((item : String, left : String, right : String)) -> String
  machine is carrier item
  machine
    = "{ptr,ptr}" then "@pair.append(ptr " concat left concat ", {ptr,ptr} " concat right concat ")"
    = "i8" then "@singleton.append(ptr " concat left concat ", i8 " concat right concat ")"
    otherwise "@list.append(ptr " concat left concat ", ptr " concat right concat ")"

head-load is fn ((ty : String, ref : String)) -> String
  machine is carrier (element-of ty)
  machine
    = "i8" then "load i8, ptr " concat ref concat ", align 8"
    = "i32" then "load i32, ptr " concat ref concat ", align 8"
    = "{ptr,ptr}" then "load {ptr,ptr}, ptr " concat ref concat ", align 8"
    otherwise "call ptr @left(ptr " concat ref concat ")"

one-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  ty is list-of kind
  tmp is "%r" concat stamp
  code is body concat tmp concat " = call ptr " concat (cons-call (kind, value, "null")) concat "
"
  ty
    = "" then bad-expr env
    otherwise (env, tl stack, ty, tmp, code, globals, increment stamp)

# TOPAL-LIST-PREPEND-001, TOPAL-LIST-APPEND-001 and TOPAL-LIST-CONCAT-001.
list-call is fn ((op : String, item : String, left : String, right : String)) -> String
  op
    = "prepend" then cons-call (item, right, left)
    = "append" then append-call (item, left, right)
    otherwise "@list.concat(ptr " concat left concat ", ptr " concat right concat ")"

list-operand is fn ((op : String, ty : String)) -> String
  op
    = "list-concat" then ty
    otherwise element-of ty

list-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  ty is second stack
  op is hd stack
  expected is list-operand (op, ty)
  tmp is "%r" concat stamp
  code is body concat tmp concat " = call ptr " concat (list-call (op, expected, third stack, value)) concat "
"
  kind
    = expected then (env, more stack, ty, tmp, code, globals, increment stamp)
    otherwise bad-expr env

# A non-null cell marks presence even when its payload is false.
# TOPAL-LIST-UNCONS-001 and TOPAL-COMPILER-GENERATOR-NESTED-OPTIONAL-001.
# The two pointers of a present pair share the representation of
# an entry. Outside the box the pair is an SSA aggregate.
boxed-product is fn (kind : String) -> String
  kind
    = "ij" then "pair"
    = "is" then "pair"
    otherwise "scalar"

box-payload is fn ((kind : String, value : String, tmp : String)) -> String
  item is tmp concat ".item"
  tail is tmp concat ".tail"
  shape is boxed-product kind
  shape
    = "pair" then (extract-pair (carrier kind, value, item, tail)) concat tmp concat ".cell = call ptr @cons(ptr " concat item concat ", ptr " concat tail concat ")
" concat tmp concat " = call ptr @cons(ptr " concat tmp concat ".cell, ptr null)
"
    otherwise tmp concat " = call ptr @cons(ptr " concat value concat ", ptr null)
"

present-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  ty is inferred-option kind
  tmp is "%r" concat stamp
  code is body concat (box-payload (kind, value, tmp))
  ty
    = "" then bad-expr env
    otherwise (env, tl stack, ty, tmp, code, globals, increment stamp)

# Compare corresponding entries until the first mismatch. If either
# list ends, equal lengths require both lists to have ended together.
entry-comparison is fn ((name : String, advance : String, compare : String)) -> String
  "define internal i1 " concat name concat "(ptr %left, ptr %right) {
entry:
  br label %walk
walk:
  %xs = phi ptr [%left, %entry], [%next.x, %advance]
  %ys = phi ptr [%right, %entry], [%next.y, %advance]
  %x.empty = icmp eq ptr %xs, null
  %y.empty = icmp eq ptr %ys, null
  %end = or i1 %x.empty, %y.empty
  br i1 %end, label %length, label %items
length:
  %same = icmp eq i1 %x.empty, %y.empty
  ret i1 %same
items:
" concat compare concat "
  br i1 %equal, label %advance, label %different
advance:
  %next.x = call ptr " concat advance concat "(ptr %xs)
  %next.y = call ptr " concat advance concat "(ptr %ys)
  br label %walk
different:
  ret i1 false
}
"

# A containment comparison has a private name for each reachable
# row shape. Compare the inner fields at their own depth. Avoid
# reading an absent value or the head of an empty List.
row-comparison is fn ((label : String, test : String)) -> String
  "define internal i1 " concat label concat "(ptr %a, ptr %b) {
entry:
" concat test concat "
ret i1 %same.row
}
"

present-comparison is fn ((label : String, test : String)) -> String
  "define internal i1 " concat label concat "(ptr %x, ptr %y) {
entry:
  %same = icmp eq ptr %x, %y
  br i1 %same, label %equal, label %check
check:
  %left = icmp ne ptr %x, null
  %right = icmp ne ptr %y, null
  %both = and i1 %left, %right
  br i1 %both, label %item, label %different
item:
  %a = call ptr @left(ptr %x)
  %b = call ptr @left(ptr %y)
" concat test concat "
  ret i1 %same.row
equal:
  ret i1 true
different:
  ret i1 false
}
"

table-comparison is fn ((label : String, test : String)) -> String
  check is "  %a = call ptr @left(ptr %xs)
  %b = call ptr @left(ptr %ys)
" concat test concat "
  %equal = freeze i1 %same.row"
  entry-comparison (label, "@r", check)

boxed-comparison is fn ((ty : String, label : String, test : String)) -> String
  fields is row-fields (ty, "P")
  fields
    = "" then row-comparison (label, test)
    otherwise present-comparison (label, test)

compare-routine is fn ((ty : String, label : String, test : String)) -> String
  fields is row-fields (ty, "R")
  fields
    = "" then boxed-comparison (ty, label, test)
    otherwise table-comparison (label, test)

nested-comparison is fn ((seen : List String, pending : List String, code : String, ty : String, fields : List String)) -> (List String, List String, String)
  label is (find-name (seen, "/row-prefix")) concat ty
  test is compare-product (seen, "row", "%a", "%b", fields)
  next is prepend-all (pending, fields)
  (seen prepend "done" prepend (key-for ty), next, code concat (compare-routine (ty, label, test)))

comparison-step is fn ((seen : List String, pending : List String, code : String), x : String) -> (List String, List String, String)
  ty is hd pending
  fields is row-family ty
  valid is usable (fields, find-name (seen, ty))
  valid
    = "" then nested-comparison (seen, tl pending, code, ty, raw-fields fields)
    otherwise (seen, tl pending, code)

comparison-end is fn ((seen : List String, pending : List String, code : String)) -> String
  code

comparison-library is fn ((env : List String, fields : String)) -> String
  initial is (env, raw-fields fields, "")
  final is (unicode-scalar-characters fields) fold initial { state, ch } state comparison-step ("" concat ch)
  comparison-end final

row-comparison-scope is fn ((env : List String, stamp : String)) -> List String
  prefix is "@has." concat (find-name (env, "/function")) concat "." concat stamp concat "."
  (Empty String) prepend prefix prepend (key-for "/row-prefix")

query-library is fn ((env : List String, op : String, fields : String, stamp : String)) -> String
  op
    = "/contains" then comparison-library (row-comparison-scope (env, stamp), fields)
    otherwise ""

# TOPAL-LIST-CONTAINS-ENTRY-001. Both operands are
# evaluated before the loop. Compare actual field values, including
# the presence tags of Optional fields, and stop at the first match.

row-search is fn ((env : List String, fields : String, source : String, value : String, stamp : String, tmp : String)) -> String
  mark is "search." concat stamp
  current is "%current." concat mark
  item is "%item." concat mark
  test is compare-product (row-comparison-scope (env, stamp), mark, item, value, reversed-fields fields)
  start is "br label %start." concat mark concat "
start." concat mark concat ":
br label %walk." concat mark concat "
walk." concat mark concat ":
" concat current concat " = phi ptr [" concat source concat ", %start." concat mark concat "], [%next." concat mark concat ", %check." concat mark concat "]
%end." concat mark concat " = icmp eq ptr " concat current concat ", null
br i1 %end." concat mark concat ", label %done." concat mark concat ", label %check." concat mark concat "
check." concat mark concat ":
" concat item concat " = call ptr @left(ptr " concat current concat ")
%next." concat mark concat " = call ptr @r(ptr " concat current concat ")
"
  start concat test concat "
br i1 %same." concat mark concat ", label %done." concat mark concat ", label %walk." concat mark concat "
done." concat mark concat ":
" concat tmp concat " = phi ptr [null, %walk." concat mark concat "], [@truth, %check." concat mark concat "]
"

query-code is fn ((env : List String, op : String, fields : String, source : String, value : String, stamp : String, tmp : String)) -> String
  op
    = "/contains" then row-search (env, fields, source, value, stamp, tmp)
    otherwise tmp concat " = call ptr @f..list." concat op concat "(ptr " concat source concat ", ptr " concat value concat ")
"

row-needle is fn ((op : String, ty : String)) -> String
  fields is row-fields (ty, "R")
  op
    = "contains-entry" then fields
    otherwise ""

# TOPAL-COMPILER-LIST-INT-CONTAINMENT-001 and
# TOPAL-COMPILER-LIST-INT-REMOVAL-001. Preserve the evaluated receiver
# until the right operand is complete.
query-action is fn ((kind : String, mode : String)) -> String
  kind
    = "j" then kind
    otherwise mode

query-frame is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String, expected : String, result : String)) -> (List String, List String, String, String, String, String, String)
  needle is row-needle (op, kind)
  mode is usable (needle, "/contains")
  action is query-action (kind, mode)
  action
    = "j" then (env, stack prepend value prepend result prepend expected prepend op prepend "query", "", "", body, globals, stamp)
    = "/contains" then (env, stack prepend value prepend result prepend needle prepend action prepend "query", "", "", body, globals, stamp)
    otherwise bad-expr env

query-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  expected is third stack
  rest is more stack
  tmp is "%r" concat stamp
  line is query-code (env, second stack, expected, second rest, value, stamp, tmp)
  support is query-library (env, second stack, expected, stamp)
  kind
    = expected then (env, skip-two rest, hd rest, tmp, body concat line, globals concat support, increment stamp)
    otherwise bad-expr env

# A tag is zero based. Field zero stores it, so payload slots start at
# one. Initialize the entire struct before writing the active payload.
tag-value is fn ((env : List String, tag : String, ty : String)) -> String
  index is find-name (env, "/index/" concat tag)
  "insertvalue " concat (carrier ty) concat " zeroinitializer, i32 " concat index concat ", 0"

sum-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  tag is second stack
  ty is find-name (env, "/label/" concat tag)
  expected is find-name (env, "/payload/" concat tag)
  index is find-name (env, "/slot/" concat tag)
  tmp is "%r" concat stamp
  code is body concat tmp concat ".tag = " concat (tag-value (env, tag, ty)) concat "
" concat tmp concat " = insertvalue " concat (carrier ty) concat " " concat tmp concat ".tag, " concat (typed-operand (kind, value)) concat ", " concat index concat "
"
  kind
    = expected then (env, skip-two stack, ty, tmp, code, globals, increment stamp)
    otherwise bad-expr env

# Only module constants need a function prefix. Instruction names
# within each function use short, unique least-significant-first digits.
constant-name is fn ((env : List String, kind : String, stamp : String)) -> String
  kind concat (find-name (env, "/function")) concat "." concat stamp

identity-digit is fn (op : String) -> String
  op
    = "zero" then "0"
    otherwise "1"

identity-key is fn (kind : String, value : String) -> String
  kind
    = "t" then value
    otherwise ""

ordinary-one is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  op is hd stack
  op
    = "one" then one-value (env, stack, kind, value, body, globals, stamp)
    otherwise bad-expr env

# TOPAL-NUM-ZERO-001 and TOPAL-NUM-ONE-001. A numeric type
# selects an identity. Other arguments retain the List overload.
numeric-identity is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  key is kind identity-key value
  digit is identity-digit (hd stack)
  global is constant-name (env, "@identity.", stamp)
  data is globals concat global concat " = " concat (encode digit)
  tmp is "%r" concat stamp
  code is body concat (numeric-call (tmp, "q", "cons", global, "@ratio.one"))
  key
    = "1" then (env, tl stack, "i", global, body, data, increment stamp)
    = "2" then (env, tl stack, "n", global, body, data, increment stamp)
    = "3" then (env, tl stack, "q", tmp, code, data, increment stamp)
    otherwise ordinary-one (env, stack, kind, value, body, globals, stamp)

# TOPAL-COMPILER-TRAVERSAL-CONTROL-001. A private tag and
# the one evaluated Int payload occupy one aligned 16-byte cell.
traversal-control is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  line is tmp concat " = call ptr @cell(ptr null, ptr " concat value concat ")
store i64 " concat (second stack) concat ", ptr " concat tmp concat ", align 8
"
  kind
    = "i" then (env, skip-two stack, "9", tmp, body concat line, globals, increment stamp)
    otherwise bad-expr env

# Read the composition and decomposition maps from the same
# triples. Admit a combining sequence only with a proven composition.
normal-triple is fn ((needle : String, composed : String, base : String, out : String), ch : String) -> (String, String, String, String)
  pair is base concat ch
  needle
    = composed then (needle, "", "", pair)
    = pair then (needle, "", "", composed)
    otherwise (needle, "", "", out)

normal-field is fn ((needle : String, composed : String, base : String, out : String), ch : String) -> (String, String, String, String)
  base
    = "" then (needle, composed, ch, out)
    otherwise (needle, composed, base, out) normal-triple ch

normal-step is fn ((needle : String, composed : String, base : String, out : String), ch : String) -> (String, String, String, String)
  composed
    = "" then (needle, ch, "", out)
    otherwise (needle, composed, base, out) normal-field ch

normal-data is fn ((needle : String, composed : String, base : String, out : String)) -> String
  out

normal-pair is fn (needle : String) -> String
  table is "ÀÀÁÁÂÂÃÃÄÄÅÅÇÇÈÈÉÉÊÊËËÌÌÍÍÎÎÏÏÑÑÒÒÓÓÔÔÕÕÖÖÙÙÚÚÛÛÜÜÝÝààááââããääååççèèééêêëëììííîîïïññòòóóôôõõööùùúúûûüüýýÿÿŸŸİİ"
  initial is (needle, "", "", "")
  final is (unicode-scalar-characters table) fold initial { state, x } state normal-step ("" concat x)
  normal-data final

normal-form is fn ((op : String, composed : String, pair : String)) -> String
  op
    = "NFC" then composed
    otherwise pair

normal-mark is fn ((op : String, out : String, last : String, ch : String)) -> (String, String, String)
  pair is last concat ch
  composed is normal-pair pair
  composed
    = "" then ("bad", "", "")
    otherwise (op, out concat (normal-form (op, composed, pair)), "")

normal-nonascii is fn ((op : String, out : String, last : String, ch : String)) -> (String, String, String)
  pair is normal-pair ch
  pair
    = "" then normal-mark (op, out, last, ch)
    otherwise (op, out concat last concat (normal-form (op, ch, pair)), "")

normal-letter is fn ((op : String, out : String, last : String), ch : String) -> (String, String, String)
  ch byte-count Utf8
    = 1 then (op, out concat last, ch)
    otherwise normal-nonascii (op, out, last, ch)

normal-scalar is fn ((op : String, out : String, last : String), ch : String) -> (String, String, String)
  last
    = "start" then (op, "", "")
    otherwise (op, out, last) normal-letter ch

normal-end is fn ((op : String, out : String, last : String)) -> (String, String)
  op
    = "bad" then ("bad", "")
    otherwise ("ok", out concat last)

normal-text is fn ((op : String, raw : String)) -> (String, String)
  initial is (op, "", "start")
  final is (unicode-scalar-characters raw) fold initial { state, ch } state normal-scalar ("" concat ch)
  normal-end final

text-operand is fn ((env : List String, ref : String, literal : String)) -> List String
  raw is find-name (env, "/utf/" concat literal)
  raw
    = "" then env
    otherwise env prepend literal prepend (key-for ("/closed/" concat ref))

text-change is fn ((op : String, raw : String)) -> (String, String)
  op
    = "NFC" then normal-text (op, raw)
    = "NFD" then normal-text (op, raw)
    otherwise convert-case (op, raw)

publish-text is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  global is constant-name (env, "@unicode.", stamp)
  literal is encode value
  scope is env prepend (":" concat value) prepend (key-for ("/utf/" concat literal))
  marked is text-operand (scope, global, literal)
  value
    = "" then (env, stack, kind, "@empty", body, globals, stamp)
    otherwise (marked, stack, kind, global, body, globals concat global concat " = " concat literal, increment stamp)

change-status is fn ((valid : String, text : String)) -> String
  valid

changed-text is fn ((valid : String, text : String)) -> String
  text

unicode-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String)) -> (List String, List String, String, String, String, String, String)
  raw is exact-string (env, value)
  answer is text-change (op, raw)
  valid is usable (raw, kind concat (change-status answer))
  valid
    = "sok" then publish-text (env, stack, kind, changed-text answer, body, globals, stamp)
    otherwise bad-expr env

unicode-form is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String)) -> (List String, List String, String, String, String, String, String)
  op
    = "NFD" then unicode-value (env, stack, kind, value, body, globals, stamp, op)
    = "NFC" then unicode-value (env, stack, kind, value, body, globals, stamp, op)
    otherwise bad-expr env

normal-answer is fn ((left : String, right : String)) -> String
  left
    = right then "@truth"
    otherwise "null"

canonical-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  left is exact-string (env, second stack)
  right is exact-string (env, value)
  a is normal-text ("NFD", left)
  b is normal-text ("NFD", right)
  status is (change-status a) concat (change-status b)
  same is normal-answer (changed-text a, changed-text b)
  valid is usable (left, usable (right, fold-check (status, "okok", kind)))
  valid
    = "s" then (env, skip-two stack, "b", same, body, globals, stamp)
    otherwise bad-expr env

# TOPAL-COMPILER-CHARACTER-OBSERVATION-001. Count the proved
# clusters in decimal. No target integer width or byte offset
# participates in this calculation.
advance-cluster is fn (digits : String, item : String) -> String
  increment digits

string-count is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  items is closed-clusters (exact-string (env, value))
  digits is (tl items) fold "" { state, x } state advance-cluster x
  global is constant-name (env, "@count.", stamp)
  valid is fold-check (kind, "s", hd items)
  valid
    = "ok" then (env, tl stack, "i", global, body, globals concat global concat " = " concat (encode (decimal digits)), increment stamp)
    otherwise bad-expr env

entry-size is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  kind
    = "s" then string-count (env, stack, kind, value, body, globals, stamp)
    otherwise list-observation (env, stack, kind, value, body, globals, stamp)

forget-character is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  kind
    = "2" then (env, tl stack, "s", value, body, globals, stamp)
    otherwise bad-expr env

# TOPAL-COMPILER-NESTED-FUNCTION-001. A lexical name resolves
# only inside the invocation that has checked the declaration.
nested-call is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  key is "/nested/" concat (second stack)
  param is find-name (env, key concat "/in")
  result is find-name (env, key concat "/out")
  symbol is find-name (env, key)
  args is (typed-operand (kind, value)) concat (find-name (env, key concat "/args"))
  tmp is "%r" concat stamp
  code is tmp concat " = call fastcc " concat (carrier result) concat " @nested." concat symbol concat "(" concat args concat ")
"
  param
    = kind then (env, skip-two stack, result, tmp, body concat code, globals, increment stamp)
    otherwise bad-expr env

# A comparison observes representatives. Arithmetic returns the
# original classifier only after exact modular reduction.
modular-operation is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  rest is more stack
  op is second stack
  output is third stack
  left is second rest
  valid is fold-check (hd rest, kind, output)
  tmp is "%r" concat stamp
  raw is tmp concat ".exact"
  function is "f..int." concat op
  test is numeric-call (tmp, output, function, left, value)
  line is (numeric-call (raw, "i", function, left, value)) concat (reduction-line (tmp, kind, raw))
  valid
    = "b" then (env, skip-two rest, "b", tmp, body concat test, globals, increment stamp)
    = "C" then (env, skip-two rest, "C", tmp, body concat test, globals, increment stamp)
    = "i" then (env, skip-two rest, kind, tmp, body concat line, globals, increment stamp)
    otherwise bad-expr env

# TOPAL-COMPILER-ANONYMOUS-CAPTURE-001. Sort distinct free names
# in source spelling order. The private compiler profile only provides
# equality on Strings, so compare the first different identifier bytes.
letter-order is fn ((left : String, right : String, order : String), x : String) -> (String, String, String)
  x
    = left then (left, right, "after")
    = right then (left, right, "before")
    otherwise (left, right, order)

letter-result is fn ((left : String, right : String, order : String)) -> String
  order

different-letter is fn ((left : String, right : String)) -> String
  alphabet is "-0123456789abcdefghijklmnopqrstuvwxyz"
  start is (left, right, "")
  final is (unicode-scalar-characters alphabet) fold start { state, ch } state letter-order ("" concat ch)
  right
    = left then ""
    = "" then "after"
    otherwise letter-result final

compare-letter is fn ((other : List String, order : String), x : String) -> (List String, String)
  y is hd other
  test is fold-check (order, "", "compare")
  test
    = "compare" then (tl other, different-letter (x, y))
    otherwise (other, order)

name-result is fn ((other : List String, order : String)) -> String
  order
    = "" then "before"
    otherwise order

name-order is fn ((left : String, right : String)) -> String
  letters is (unicode-scalar-characters right) fold (Empty String) { out, ch } out prepend ("" concat ch)
  initial is (ordered letters, "")
  final is (unicode-scalar-characters left) fold initial { state, ch } state compare-letter ("" concat ch)
  name-result final

# Both limits span zero. Compare absolute decimal magnitudes
# first by length, then by the spelling of equal-length digits.
unsigned-part is fn (digits : String, ch : String) -> String
  ch
    = "-" then digits
    otherwise digits concat ch

magnitude-bound is fn (value : String, bound : String) -> String
  digits is (unicode-scalar-characters value) fold "" { text, ch } text unsigned-part ("" concat ch)
  limit is (unicode-scalar-characters bound) fold "" { text, ch } text unsigned-part ("" concat ch)
  left is (unicode-scalar-characters digits) fold "" { text, ch } text concat "a"
  right is (unicode-scalar-characters limit) fold "" { text, ch } text concat "a"
  left
    = right then name-order (digits, limit)
    otherwise name-order (left, right)

# Equality and order in a checked predicate belong to the base.
# Compare the signs before the magnitudes. Only a zero bound
# can use the sign alone for a nonzero reduced fraction.
constraint-magnitude is fn (left : String, right : String) -> String
  valid is usable (left, usable (right, "ok"))
  order is left magnitude-bound right
  valid
    = "ok" then order
    otherwise "bad"

constraint-order is fn ((sign : String, limit : String, digits : String, bound : String)) -> String
  key is sign concat limit
  key
    = "negativezero" then "before"
    = "negativeyes" then "before"
    = "zeroyes" then "before"
    = "zerozero" then "equal"
    = "zeronegative" then "after"
    = "yesnegative" then "after"
    = "yeszero" then "after"
    = "yesyes" then digits constraint-magnitude bound
    = "negativenegative" then bound constraint-magnitude digits
    otherwise "bad"

constraint-relation is fn ((op : String, order : String)) -> String
  key is op concat order
  key
    = "=equal" then "ok"
    = "!=before" then "ok"
    = "!=after" then "ok"
    = ">after" then "ok"
    = "<before" then "ok"
    = ">=equal" then "ok"
    = "<=equal" then "ok"
    = ">=after" then "ok"
    = "<=before" then "ok"
    otherwise "bad"

constraint-comparison is fn ((env : List String, name : String, op : String, value : String)) -> String
  digits is find-name (env, "/digits/" concat value)
  bound is find-name (env, "/bound/" concat name)
  sign is number-fact (env, value)
  limit is find-name (env, "/bound-sign/" concat name)
  order is constraint-order (sign, limit, digits, bound)
  digits
    = bound then constraint-relation (op, usable (digits, "equal"))
    otherwise constraint-relation (op, order)

nonempty-proof is fn ((env : List String, value : String)) -> String
  literal is exact-string (env, value)
  literal
    = ":" then "bad"
    otherwise usable (literal, "ok")

constraint-test is fn ((env : List String, name : String, base : String, value : String)) -> String
  op is find-name (env, "/predicate/" concat name)
  base
    = "b" then fold-check (value, "@truth", fold-check (op, "true", "ok"))
    = "s" then fold-check (op, "!=", nonempty-proof (env, value))
    otherwise constraint-comparison (env, name, op, value)

constraint-argument is fn ((env : List String, kind : String, base : String, value : String)) -> String
  key is base concat kind
  key
    = "ni" then literal-kind (number-fact (env, value))
    otherwise kind

constrained-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  name is second stack
  base is find-name (env, "/base/" concat name)
  actual is constraint-argument (env, kind, base, value)
  proof is fold-check (actual, base, constraint-test (env, name, base, value))
  proof
    = "ok" then (env, skip-two stack, base, value, body, globals, stamp)
    otherwise bad-expr env

accept-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  op is hd stack
  op
    = "nested-call" then nested-call (env, stack, kind, value, body, globals, stamp)
    = "control" then traversal-control (env, stack, kind, value, body, globals, stamp)
    = "construct" then sum-value (env, stack, kind, value, body, globals, stamp)
    = "upper" then unicode-value (env, tl stack, kind, value, body, globals, stamp, op)
    = "lower" then unicode-value (env, tl stack, kind, value, body, globals, stamp, op)
    = "case-fold" then unicode-value (env, tl stack, kind, value, body, globals, stamp, op)
    = "canonically-equals" then canonical-value (env, stack, kind, value, body, globals, stamp)
    = "Some" then present-value (env, stack, kind, value, body, globals, stamp)
    = "collect" then sequence-unary (env, tl stack, kind, value, body, globals, stamp, op)
    = "unzip" then sequence-unary (env, tl stack, kind, value, body, globals, stamp, op)
    = "collect-bag" then collect-values (env, stack, kind, value, body, globals, stamp)
    = "collect-map" then collect-values (env, stack, kind, value, body, globals, stamp)
    = "collect-set" then collect-values (env, stack, kind, value, body, globals, stamp)
    = "entry-count" then entry-size (env, stack, kind, value, body, globals, stamp)
    = "character-count" then string-count (env, stack, kind, value, body, globals, stamp)
    = "forget-character" then forget-character (env, stack, kind, value, body, globals, stamp)
    = "empty?" then empty-predicate (env, stack, kind, value, body, globals, stamp)
    = "bounds" then range-creation (env, stack, kind, value, body, globals, stamp)
    = "interval" then range-operation (env, stack, kind, value, body, globals, stamp)
    = "range-lower" then observe-range (env, stack, kind, value, body, globals, stamp)
    = "range-upper" then observe-range (env, stack, kind, value, body, globals, stamp)
    = "range-lower-inclusive?" then observe-range (env, stack, kind, value, body, globals, stamp)
    = "range-upper-inclusive?" then observe-range (env, stack, kind, value, body, globals, stamp)
    = "refine" then constrained-value (env, stack, kind, value, body, globals, stamp)
    = "wrapped" then modular-operation (env, stack, kind, value, body, globals, stamp)
    = "integer" then integer-op (env, stack, kind, value, body, globals, stamp)
    = "ratio" then integer-op (env, stack, kind, value, body, globals, stamp)
    = "located" then located-quotient (env, stack, kind, value, body, globals, stamp)
    = "query" then query-value (env, stack, kind, value, body, globals, stamp)
    = "=" then equality-op (env, stack, kind, value, body, globals, stamp)
    = "!=" then equality-op (env, stack, kind, value, body, globals, stamp)
    = "and" then boolean-op (env, stack, kind, value, body, globals, stamp)
    = "or" then boolean-op (env, stack, kind, value, body, globals, stamp)
    = "xor" then boolean-op (env, stack, kind, value, body, globals, stamp)
    = "invoke" then prefix-call (env, skip-two stack, body, globals, stamp, second stack, kind, value)
    = "binary" then accept-binary (env, stack, kind, value, body, globals, stamp)
    = "call" then call-arg (env, tl (more stack), kind, value, body, globals, stamp, second stack, third stack, hd (more stack))
    = "concat" then string-op (env, stack, kind, value, body, globals, stamp)
    = "zero" then numeric-identity (env, stack, kind, value, body, globals, stamp)
    = "one" then numeric-identity (env, stack, kind, value, body, globals, stamp)
    = "first" then first-value (env, stack, kind, value, body, globals, stamp)
    = "rest" then list-projection (env, stack, kind, value, body, globals, stamp)
    = "uncons" then list-projection (env, stack, kind, value, body, globals, stamp)
    = "append" then list-value (env, stack, kind, value, body, globals, stamp)
    = "list-concat" then list-value (env, stack, kind, value, body, globals, stamp)
    = "prepend" then list-value (env, stack, kind, value, body, globals, stamp)
    otherwise (env, stack, kind, value, body, globals, stamp)

# Only an explicitly packaged product can supply several fields.
store-part is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  (env, stack prepend value prepend kind prepend ",", "", "", body, globals, stamp)

continue-tuple is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String), action : String) -> (List String, List String, String, String, String, String, String)
  action
    = "," then store-part (env, stack, kind, value, body, globals, stamp)
    otherwise accept-value (env, stack, kind, value, body, globals, stamp)

# A nominal type can contribute exactly one field, regardless of
# the length of its name.
single-field is fn ((env : List String, ty : String)) -> String
  size is (comparable-nominal (env, ty, "")) concat (result-number ty) concat (collection-kind ty)
  size
    = "" then "bad"
    otherwise "ok"

product-kind is fn ((env : List String, ty : String)) -> String
  ty
    = "_XI_" then "ok"
    = "_XZ_" then "ok"
    = "V" then "ok"
    = "A" then "ok"
    = "Z" then "ok"
    = "t" then "ok"
    = "w" then "ok"
    = "f" then "ok"
    = "2" then "ok"
    = "d" then "ok"
    = "e" then "ok"
    = "s" then "ok"
    = "i" then "ok"
    = "n" then "ok"
    = "q" then "ok"
    = "u" then "ok"
    = "y" then "ok"
    = "z" then "ok"
    = "v" then "ok"
    = "a" then "ok"
    = "p" then "ok"
    = "6" then "ok"
    = "7" then "ok"
    = "8" then "ok"
    = "9" then "ok"
    = "b" then "ok"
    = "c" then "ok"
    = "o" then "ok"
    = "l" then "ok"
    = "j" then "ok"
    = "k" then "ok"
    = "m" then "ok"
    = "g" then "ok"
    = "h" then "ok"
    = "D" then "ok"
    = "T" then "ok"
    = "K" then "ok"
    = "O" then "ok"
    = "1" then "ok"
    = "R" then "ok"
    = "L$q_" then "ok"
    = "L$n_" then "ok"
    otherwise single-field (env, ty)

nominal-pair-letter is fn ((token : String, prior : String)) -> String
  shape is product-shape token
  shape
    = "sum" then prior
    otherwise usable ((list-item token) concat (row-fields (token, "P")) concat (nominal-field (token, "E")) concat (modular-type token), prior)

pair-letter is fn (prior : String, token : String) -> String
  token
    = "l" then prior
    = "j" then prior
    = "k" then prior
    = "m" then prior
    = "g" then prior
    = "h" then prior
    = "D" then prior
    = "C" then prior
    = "K" then prior
    = "F" then prior
    = "G" then prior
    = "H" then prior
    = "M" then prior
    = "X" then prior
    = "W" then prior
    = "T" then prior
    = "t" then prior
    = "A" then prior
    = "O" then prior
    = "1" then prior
    = "R" then prior
    = "B" then prior
    = "U" then prior
    = "J" then prior
    = "P" then prior
    = "5" then prior
    = "I" then prior
    = "4" then prior
    = "2" then prior
    = "0" then prior
    = "3" then prior
    = "S" then prior
    = "Q" then prior
    = "i" then prior
    = "n" then prior
    = "q" then prior
    = "y" then prior
    = "z" then prior
    = "v" then prior
    = "a" then prior
    = "p" then prior
    = "6" then prior
    = "7" then prior
    = "8" then prior
    = "9" then prior
    = "c" then prior
    = "o" then prior
    = "s" then prior
    = "b" then prior
    = "u" then prior
    = "e" then prior
    = "d" then prior
    otherwise nominal-pair-letter (token, prior)

pair-member-code is fn (ty : String) -> String
  fields is reversed-fields ty
  code is (raw-fields ty) fold ("Q" concat ty) { prior, field } prior pair-letter field
  second-type is second fields
  second-type
    = "" then "bad"
    otherwise fold-check (third fields, "", code)

member-code is fn ((env : List String, ty : String)) -> String
  valid is product-kind (env, ty)
  valid
    = "ok" then ty
    otherwise pair-member-code ty

# A flat row passed to a binary function occupies a single pointer
# field in the temporary argument. Its exact classifier distinguishes
# the call from one taking the same fields as separate arguments.
row-argument is fn (ty : String) -> String
  fields is reversed-fields ty
  valid is fields fold (usable (second fields, product-shape ty)) { status, field } status row-member field
  valid
    = "ptr" then wrapped-row ("D", ty)
    otherwise "bad"

nested-argument is fn ((ty : String, member : String)) -> String
  shape is product-shape ty
  shape
    = "ptr" then row-argument ty
    otherwise member

argument-member is fn ((env : List String, ty : String)) -> String
  member is member-code (env, ty)
  member
    = "bad" then row-argument ty
    = ty then member
    otherwise nested-argument (ty, member)
call-member is fn ((env : List String, stack : List String, kind : String, value : String, position : String)) -> String
  context is fold-check (kind, "i", hd stack)
  context
    = "invoke" then refined-input (env, second stack, position, kind, value)
    otherwise argument-member (env, kind)

operator-field is fn ((stack : List String, action : String)) -> String
  key is fold-check (second stack, "f", fold-check (action, ")", hd (more stack)))
  key
    = "apply" then "operators"
    otherwise "f"

field-route is fn ((field : String, stack : List String, action : String)) -> String
  field
    = "f" then operator-field (stack, action)
    otherwise field

# TOPAL-COMPILER-SYMBOLIC-CALLABLE-EXPANDED-001.
# For two explicit Int operands a projection would lose the checked
# divisor and exponent facts. Keep the two original SSA references.
integer-route is fn ((env : List String, ref : String)) -> String
  op is find-name (env, "/operation/" concat ref)
  op
    = "/" then "integral"
    = "/%" then "integral"
    = "%" then "integral"
    = "^" then "integral"
    otherwise "i"

collection-route is fn ((field : String, stack : List String, action : String)) -> String
  query is fold-check (action, ")", hd (more stack))
  query
    = "/lookup" then query
    otherwise field-route (field, stack, action)

operand-route is fn ((env : List String, stack : List String, field : String, action : String)) -> String
  context is more stack
  match is fold-check (action, ")", (second stack) concat field)
  call is fold-check (hd context, "apply", match)
  call
    = "ii" then integer-route (env, second context)
    otherwise collection-route (field, stack, action)

# Static positions are proved from the original evaluated operand
# before packaging it. No narrowing to machine width is needed.
position-operation is fn (sign : String) -> String
  sign
    = "yes" then "0"
    = "zero" then "0"
    otherwise ""

collection-request is fn ((env : List String, op : String, source : String, kind : String, value : String)) -> String
  key is op concat "/" concat (collection-kind source) concat kind
  key
    = "array-at?/Ai" then position-operation (find-name (env, "/natural/" concat value))
    = "set-contains?/Si" then "1"
    = "bag-multiplicity/Bi" then "2"
    = "map-lookup/Ms" then "3"
    otherwise ""

collection-result-type is fn (policy : String) -> String
  policy
    = "1" then "b"
    = "2" then "i"
    otherwise "I"

collection-call is fn ((mode : String, args : String)) -> String
  mode
    = "0" then "@collection.at" concat args concat ")
"
    otherwise "@collection.lookup" concat args concat ", i8 " concat mode concat ")
"

query-collection is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  context is more stack
  op is second context
  mode is collection-request (env, op, second stack, kind, value)
  tmp is "%r" concat stamp
  args is "(ptr " concat (third stack) concat ", ptr " concat value
  code is body concat tmp concat " = call ptr " concat (collection-call (mode, args))
  mode
    = "" then bad-expr env
    otherwise (env, skip-two context, collection-result-type mode, tmp, code, globals, increment stamp)

tuple-field is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, action : String)) -> (List String, List String, String, String, String, String, String)
  field is call-member (env, more stack, kind, value, "right")
  combined is make-pair (env, more stack, field, value, body, globals, stamp, second stack, third stack, action)
  route is operand-route (env, stack, field, action)
  route
    = "/lookup" then query-collection (env, stack, kind, value, body, globals, stamp)
    = "bad" then bad-expr env
    = "integral" then (env, (tl (more stack)) prepend (third stack) prepend "integral-call", "ii", value, body, globals, stamp)
    = "operators" then (env, (more stack) prepend (third stack) prepend "operators", "ff", value, body, globals, stamp)
    otherwise combined continue-tuple action

first-part is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  field is call-member (env, stack, kind, value, "left")
  field
    = "bad" then bad-expr env
    otherwise store-part (env, stack, field, value, body, globals, stamp)

grouped is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, action : String)) -> (List String, List String, String, String, String, String, String)
  action
    = ")" then accept-value (env, tl stack, kind, value, body, globals, stamp)
    otherwise first-part (env, tl stack, kind, value, body, globals, stamp)

# TOPAL-TYPE-LIST-CONSTRUCT-001. Each pending Entry remembers its
# classifier and evaluated head until the matching tail is complete.
entry-classifier is fn ((env : List String, expected : String, kind : String, value : String)) -> String
  key is expected concat kind
  key
    = "2s" then checked-character (one-cluster (exact-string (env, value)))
    = "ni" then literal-kind (find-name (env, "/natural/" concat value))
    otherwise kind

entry-separator is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, action : String)) -> (List String, List String, String, String, String, String, String)
  item is element-of (second stack)
  actual is entry-classifier (env, item, kind, value)
  valid is fold-check (action, ",", fold-check (item, actual, "ok"))
  valid
    = "ok" then (env, (tl stack) prepend value prepend "entry-tail", "remainder", "", body, globals, stamp)
    otherwise bad-expr env

entry-close is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, action : String)) -> (List String, List String, String, String, String, String, String)
  ty is third stack
  valid is fold-check (action, ")", ty)
  tmp is "%r" concat stamp
  code is body concat tmp concat " = call ptr " concat (cons-call (element-of ty, second stack, value)) concat "
"
  valid
    = kind then accept-value (env, more stack, ty, tmp, code, globals, increment stamp)
    otherwise bad-expr env

pattern-append is fn ((prior : String, operand : String)) -> String
  prior
    = "" then operand
    otherwise prior concat ", " concat operand

# TOPAL-COMPILER-PACKAGED-ASSOCIATION-ORDER-001. A call frame
# retains only evaluated operands. Its private table stops before
# the enclosing expression. No argument is looked up as source code.
package-key is fn ((name : String, label : String)) -> String
  "/package/" concat name concat "/" concat label

package-labels is fn ((env : List String, name : String)) -> List String
  start is after-tokens (cut-at (env, "//package/" concat name))
  before-tokens (cut-at (start, "//end-package"))

supply-default is fn ((env : List String, fields : List String, name : String, mode : String, args : String, body : String, stamp : String, valid : String, key : String)) -> (List String, List String, String, String, String, String, String, String)
  ty is find-name (env, key)
  symbol is find-name (env, key concat "/default")
  ref is "%default." concat stamp
  line is ref concat " = call fastcc " concat (carrier ty) concat " " concat symbol concat "()
"
  check is fold-check (mode, "named", usable (symbol, valid))
  (env, fields, name, mode, pattern-append (args, typed-operand (ty, ref)), body concat line, increment stamp, check)

package-argument is fn ((env : List String, fields : List String, name : String, mode : String, args : String, body : String, stamp : String, valid : String), label : String) -> (List String, List String, String, String, String, String, String, String)
  operand is find-name (fields, label)
  operand
    = "" then supply-default (env, fields, name, mode, args, body, stamp, valid, package-key (name, label))
    otherwise (env, fields, name, mode, pattern-append (args, operand), body, stamp, valid)

package-invoke is fn ((env : List String, fields : List String, name : String, mode : String, args : String, body : String, stamp : String, valid : String), tail : List String) -> (List String, List String, String, String, String, String, String)
  ty is find-name (env, package-key (name, "/result"))
  ref is "%r" concat stamp
  suffix is ordinary-suffix (env, name)
  line is ref concat " = call fastcc " concat (carrier ty) concat " @f." concat name concat "(" concat args concat suffix concat ")
"
  checked is suffix-check (suffix, valid)
  checked
    = "ok" then accept-value (env, tl tail, ty, ref, body concat line, hd tail, increment stamp)
    otherwise bad-expr env

# A Record alternative uses the same labeled argument checker as
# a named call. Keep construction order separately from the value
# slots so equality can ignore the display permutation.
constructor-field is fn ((env : List String, fields : List String, tag : String, machine : String, stamp : String, prior : String, position : String, index : String, code : String, check : String), label : String) -> (List String, List String, String, String, String, String, String, String, String, String)
  key is package-key (tag, label)
  ordinal is find-name (env, key concat "/index")
  actual is find-name (fields, "/order/" concat index)
  order is find-name (env, (package-key (tag, actual)) concat "/index")
  operand is find-name (fields, label)
  valid is usable (operand, usable (order, check))
  tmp is "%slot." concat stamp concat "." concat index
  next is code concat tmp concat ".value = insertvalue " concat machine concat " " concat prior concat ", " concat operand concat ", " concat ordinal concat "
" concat tmp concat " = insertvalue " concat machine concat " " concat tmp concat ".value, i32 " concat order concat ", " concat (decimal position) concat "
"
  (env, fields, tag, machine, stamp, tmp, increment position, index concat "p", next, valid)

constructed-slot is fn ((env : List String, fields : List String, tag : String, machine : String, stamp : String, prior : String, position : String, index : String, code : String, check : String), frame : List String) -> (List String, List String, String, String, String, String, String)
  ty is find-name (env, "/label/" concat tag)
  slot is find-name (env, "/slot/" concat tag)
  tmp is "%r" concat stamp
  line is code concat tmp concat ".tag = " concat (tag-value (env, tag, ty)) concat "
" concat tmp concat " = insertvalue " concat (carrier ty) concat " " concat tmp concat ".tag, " concat machine concat " " concat prior concat ", " concat slot concat "
"
  check
    = "ok" then accept-value (env, tl frame, ty, tmp, line, hd frame, increment stamp)
    otherwise bad-expr env

record-constructor is fn ((env : List String, stack : List String, fields : List String, name : String, mode : String, body : String, globals : String, stamp : String, labels : List String)) -> (List String, List String, String, String, String, String, String)
  machine is find-name (env, "/record/" concat name)
  count is labels fold "" { n, x } increment n
  valid is fold-check (mode, "named", usable (machine, "ok"))
  initial is (env, fields, name, machine, stamp, "poison", count, "p", body, valid)
  final is labels fold initial { state, x } state constructor-field x
  final constructed-slot (stack prepend globals)

# TOPAL-COMPILER-SCOPE-PACKAGED-FIELD-001. A Scope operand keeps
# its point of capture until the package has been assembled.
namespace-action is fn ((payload : String, label : String)) -> String
  label
    = "" then payload
    otherwise "namespace"

package-origin is fn ((kind : String, value : String)) -> String
  kind
    = "ns" then value
    = "f" then value
    otherwise typed-operand (kind, value)

package-dispatch is fn ((env : List String, stack : List String, fields : List String, name : String, mode : String, body : String, globals : String, stamp : String, label : String)) -> (List String, List String, String, String, String, String, String)
  mark is (stack prepend mode prepend label prepend "//end-fields")
  args is prepend-all (mark, fields)
  (env, args prepend "snapshot-call", "argument", name, body, globals, stamp)

package-end-call is fn ((env : List String, stack : List String, fields : List String, name : String, mode : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  labels is package-labels (env, name)
  initial is (env, fields, name, mode, "", body, stamp, "ok")
  final is labels fold initial { state, x } state package-argument x
  payload is find-name (env, "/payload/" concat name)
  label is find-name (env, "/package-scope/" concat name)
  action is namespace-action (payload, label)
  action
    = "record" then record-constructor (env, stack, fields, name, mode, body, globals, stamp, labels)
    = "namespace" then package-dispatch (env, stack, fields, name, mode, body, globals, stamp, label)
    otherwise final package-invoke (stack prepend globals)

package-next is fn ((env : List String, stack : List String, name : String, mode : String, index : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  label is find-name (env, package-key (name, "/" concat index))
  frame is stack prepend index prepend mode prepend name
  mode
    = "named" then (env, frame, "package-label", "", body, globals, stamp)
    otherwise (env, frame prepend label prepend "package", "", "", body, globals, stamp)

package-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, action : String)) -> (List String, List String, String, String, String, String, String)
  label is second stack
  name is third stack
  frame is more stack
  mode is hd frame
  index is second frame
  rest is skip-two frame
  parts is cut-at (rest, "//supplied")
  supplied is before-tokens parts
  expected is find-name (env, package-key (name, label))
  fresh is fold-check (find-name (supplied, label), "", id-name label)
  check is fold-check (kind, expected, fold-check (fresh, "ok", action))
  operand is package-origin (kind, value)
  key is key-for label
  order is key-for ("/order/" concat index)
  check
    = "," then package-next (env, rest prepend operand prepend key prepend label prepend order, name, mode, index concat "p", body, globals, stamp)
    = ")" then package-end-call (env, after-tokens parts, supplied prepend operand prepend key prepend label prepend order, name, mode, body, globals, stamp)
    otherwise bad-expr env

boundary is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, action : String)) -> (List String, List String, String, String, String, String, String)
  op is hd stack
  op
    = "entry-head" then entry-separator (env, stack, kind, value, body, globals, stamp, action)
    = "package" then package-value (env, stack, kind, value, body, globals, stamp, action)
    = "entry-tail" then entry-close (env, stack, kind, value, body, globals, stamp, action)
    = "(" then grouped (env, stack, kind, value, body, globals, stamp, action)
    = "," then tuple-field (env, stack, kind, value, body, globals, stamp, action)
    otherwise bad-expr env

push-operator is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String, expected : String)) -> (List String, List String, String, String, String, String, String)
  kind
    = expected then (env, stack prepend value prepend op, "", "", body, globals, stamp)
    otherwise bad-expr env

# TOPAL-STRING-UTF8-BYTE-COUNT-001. Keep the operand until the
# encoding has been checked. An unfinished operation has no result.
count-operand is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  kind
    = "s" then (env, stack prepend value, "encoding", "", body, globals, stamp)
    otherwise bad-expr env

count-encoding is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  code is body concat tmp concat " = call ptr @byte.count(ptr " concat (hd stack) concat ")
"
  x
    = "Utf8" then (env, tl stack, "i", tmp, code, globals, increment stamp)
    otherwise bad-expr env

# A 32-bit identity has no pointer-valued list transform. Keep the
# general transforms separate from construction and observation.
ordinary-item is fn (item : String) -> String
  item
    = "G" then ""
    otherwise item

transform-element is fn (ty : String) -> String
  item is element-of ty
  shape is product-shape item
  shape
    = "i32" then ""
    = "{ptr,ptr}" then ""
    otherwise ordinary-item item

list-input is fn ((op : String, ty : String)) -> String
  item is pair-item ty
  op
    = "append" then item concat (transform-element ty)
    otherwise transform-element ty

list-frame is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String)) -> (List String, List String, String, String, String, String, String)
  item is list-input (op, kind)
  item
    = "" then bad-expr env
    otherwise (env, stack prepend value prepend kind prepend op, "", "", body, globals, stamp)

concat-frame is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  kind
    = "s" then push-operator (env, stack, kind, value, body, globals, stamp, "concat", "s")
    otherwise list-frame (env, stack, kind, value, body, globals, stamp, "list-concat")

reverse-list is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  item is transform-element kind
  tmp is "%r" concat stamp
  code is body concat tmp concat " = call ptr @reverse.into(ptr " concat value concat ", ptr null)
"
  item
    = "" then bad-expr env
    otherwise (env, stack, kind, tmp, code, globals, increment stamp)

range-infix is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  pending is stack prepend value prepend kind prepend x
  op is range-flags x
  op
    = "" then bad-expr env
    otherwise (env, pending prepend "bounds", "", "", body, globals, stamp)

conjunction is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  domain is endpoint-type kind
  domain
    = "" then push-operator (env, stack, kind, value, body, globals, stamp, "and", "b")
    otherwise (env, stack prepend value prepend kind prepend "and" prepend "interval", "", "", body, globals, stamp)

builtin-infix is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "in" then (env, stack prepend value prepend kind prepend x prepend "interval", "", "", body, globals, stamp)
    = "contains" then (env, stack prepend value prepend kind prepend x prepend "interval", "", "", body, globals, stamp)
    = "modulo" then (env, stack, fold-check (integer-base kind, "i", "reduce-number"), value, body, globals, stamp)
    = "collect" then ordered-collection (env, stack, kind, value, body, globals, stamp)
    = "entries" then sequence-unary (env, stack, kind, value, body, globals, stamp, x)
    = "append" then list-frame (env, stack, kind, value, body, globals, stamp, x)
    = "contains-entry" then query-frame (env, stack, kind, value, body, globals, stamp, x, "i", "b")
    = "contains-sequence" then query-frame (env, stack, kind, value, body, globals, stamp, x, "j", "b")
    = "contains-subsequence" then query-frame (env, stack, kind, value, body, globals, stamp, x, "j", "b")
    = "remove-first" then query-frame (env, stack, kind, value, body, globals, stamp, x, "i", "j")
    = "remove-all" then query-frame (env, stack, kind, value, body, globals, stamp, x, "i", "j")
    = "reverse" then reverse-list (env, stack, kind, value, body, globals, stamp)
    otherwise range-infix (env, stack, kind, value, body, globals, stamp, x)

infix-op is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  operator is find-name (env, x)
  operator
    = "function" then (env, stack prepend value prepend kind prepend x prepend "binary", "", "", body, globals, stamp)
    otherwise builtin-infix (env, stack, kind, value, body, globals, stamp, x)

after-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "byte-count" then count-operand (env, stack, kind, value, body, globals, stamp)
    = ")" then boundary (env, stack, kind, value, body, globals, stamp, x)
    = "," then boundary (env, stack, kind, value, body, globals, stamp, x)
    = "+" then integer-frame (env, stack, kind, value, body, globals, stamp, "add", "i")
    = "-" then integer-frame (env, stack, kind, value, body, globals, stamp, "subtract", "i")
    = "*" then integer-frame (env, stack, kind, value, body, globals, stamp, "multiply", "i")
    = "%" then integer-frame (env, stack, kind, value, body, globals, stamp, "modulo", "i")
    = "/%" then integer-frame (env, stack, kind, value, body, globals, stamp, "quotient-modulo", "ii")
    = "/" then integer-frame (env, stack, kind, value, body, globals, stamp, "divide", "q")
    = "^" then integer-frame (env, stack, kind, value, body, globals, stamp, "power", "i")
    = "<=>" then integer-frame (env, stack, kind, value, body, globals, stamp, "compare", "C")
    = "<" then integer-frame (env, stack, kind, value, body, globals, stamp, "less", "b")
    = ">" then integer-frame (env, stack, kind, value, body, globals, stamp, "greater", "b")
    = "<=" then integer-frame (env, stack, kind, value, body, globals, stamp, "at-most", "b")
    = ">=" then integer-frame (env, stack, kind, value, body, globals, stamp, "at-least", "b")
    = "=" then equality-frame (env, stack, kind, value, body, globals, stamp, x)
    = "!=" then equality-frame (env, stack, kind, value, body, globals, stamp, x)
    = "and" then conjunction (env, stack, kind, value, body, globals, stamp)
    = "or" then push-operator (env, stack, kind, value, body, globals, stamp, x, "b")
    = "xor" then push-operator (env, stack, kind, value, body, globals, stamp, x, "b")
    = "concat" then concat-frame (env, stack, kind, value, body, globals, stamp)
    = "normalize" then (env, stack prepend kind, "normalization", value, body, globals, stamp)
    = "character-at" then (env, stack prepend kind, "indexing", value, body, globals, stamp)
    = "canonically-equals" then push-operator (env, stack, kind, value, body, globals, stamp, x, "s")
    = "prepend" then list-frame (env, stack, kind, value, body, globals, stamp, x)
    otherwise infix-op (env, stack, kind, value, body, globals, stamp, x)

# Local names are checked before they can become LLVM identifiers.
invocation is fn (argument : String) -> String
  argument
    = "nullary." then "open-unit"
    = "param." then "function-input"
    = "ns." then "scope-input"
    otherwise ""

nullary-open is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "(" then (env, stack, "close-unit", "", body, globals, stamp)
    otherwise bad-expr env

nullary-close is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = ")" then accept-value (env, stack, "nullary", "@unit", body, globals, stamp)
    otherwise bad-expr env

pending-call is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  argument is find-name (env, x concat "/first")
  pending is stack prepend x prepend "invoke"
  (env, pending, invocation argument, "", body, globals, stamp)

binding-reference is fn ((env : List String, name : String)) -> String
  ref is find-name (env, "/operand/" concat name)
  ref
    = "" then "%x." concat name
    otherwise ref

# A block can shadow any outer name. Its bindings reuse the actual SSA
# value of the initializer, so no inner name can collide with an outer one.
block-reference is fn ((env : List String, name : String)) -> String
  ref is find-name (env, "/local/" concat name)
  ref
    = "" then binding-reference (env, name)
    otherwise ref

plain-reference is fn ((env : List String, name : String)) -> String
  first is hd env
  first
    = "//block" then block-reference (env, name)
    otherwise binding-reference (env, name)

loop-reference is fn ((env : List String, name : String)) -> String
  mark is second env
  item is third env
  acc is second (more env)
  key is key-for name
  key
    = item then "%item." concat mark
    = acc then "%acc." concat mark
    otherwise plain-reference (more (more env), name)

local-reference is fn ((env : List String, name : String)) -> String
  first is hd env
  first
    = "//loop" then loop-reference (env, name)
    otherwise plain-reference (env, name)

# TOPAL-SYN-NUM-001 and TOPAL-NUM-LITERAL-001. A finite integer is a
# canonical signed sequence of decimal digits, distinct from String.
# The group counter accepts groups of three only after the first one.
group-separator is fn (phase : String) -> String
  phase
    = "one" then "next"
    = "two" then "next"
    = "three" then "next"
    = "complete" then "next"
    otherwise "bad"

first-digit is fn (digit : String) -> String
  digit
    = "0" then "zero"
    otherwise "one"

digit-phase is fn ((phase : String, digit : String)) -> String
  phase
    = "start" then first-digit digit
    = "sign" then first-digit digit
    = "one" then "two"
    = "two" then "three"
    = "three" then "many"
    = "many" then "many"
    = "next" then "group-one"
    = "group-one" then "group-two"
    = "group-two" then "complete"
    otherwise "bad"


decimal-sign is fn (phase : String) -> (String, String)
  phase
    = "start" then ("sign", "-")
    otherwise ("bad", "")

append-decimal is fn ((phase : String, digits : String, valid : String, symbol : String)) -> (String, String)
  valid
    = "ok" then (digit-phase (phase, symbol), digits concat symbol)
    otherwise ("bad", "")

decimal-step is fn ((phase : String, digits : String), symbol : String) -> (String, String)
  valid is decimal-digit symbol
  symbol
    = "-" then decimal-sign phase
    = "_" then (group-separator phase, digits)
    otherwise append-decimal (phase, digits, valid, symbol)

decimal-end is fn ((phase : String, digits : String)) -> String
  phase
    = "zero" then "0"
    = "one" then digits
    = "two" then digits
    = "three" then digits
    = "many" then digits
    = "complete" then digits
    otherwise ""

decimal-value is fn (word : String) -> String
  initial is ("start", "")
  final is (unicode-scalar-characters word) fold initial { state, ch } state decimal-step ("" concat ch)
  decimal-end final

# TOPAL-SYN-NUM-001. Validate the entire based lexeme before
# conversion. Accumulate bits from most significant to least significant.
octal-bits is fn (digit : String) -> String
  digit
    = "0" then "000"
    = "1" then "001"
    = "2" then "010"
    = "3" then "011"
    = "4" then "100"
    = "5" then "101"
    = "6" then "110"
    = "7" then "111"
    otherwise ""

low-hex is fn (bits : String) -> String
  bits
    = "" then ""
    otherwise "0" concat bits

hex-bits is fn (digit : String) -> String
  digit
    = "8" then "1000"
    = "9" then "1001"
    = "a" then "1010"
    = "A" then "1010"
    = "b" then "1011"
    = "B" then "1011"
    = "c" then "1100"
    = "C" then "1100"
    = "d" then "1101"
    = "D" then "1101"
    = "e" then "1110"
    = "E" then "1110"
    = "f" then "1111"
    = "F" then "1111"
    otherwise low-hex (octal-bits digit)

binary-digit is fn (digit : String) -> String
  digit
    = "0" then digit
    = "1" then digit
    otherwise ""

radix-bits is fn ((base : String, digit : String)) -> String
  base
    = "b" then binary-digit digit
    = "o" then octal-bits digit
    = "x" then hex-bits digit
    otherwise ""

group-four is fn (phase : String) -> String
  phase
    = "one" then "group"
    = "two" then "group"
    = "three" then "group"
    = "four" then "group"
    = "complete" then "group"
    otherwise "bad"

based-digit is fn (phase : String) -> String
  phase
    = "digits" then "one"
    = "one" then "two"
    = "two" then "three"
    = "three" then "four"
    = "four" then "many"
    = "many" then "many"
    = "group" then "first"
    = "first" then "second"
    = "second" then "third"
    = "third" then "complete"
    otherwise "bad"

based-append is fn ((phase : String, sign : String, base : String, bits : String, more-bits : String)) -> (String, String, String, String)
  more-bits
    = "" then ("bad", "", "", "")
    otherwise (based-digit phase, sign, base, bits concat more-bits)

based-symbol is fn ((phase : String, sign : String, base : String, bits : String, symbol : String)) -> (String, String, String, String)
  symbol
    = "_" then (group-four phase, sign, base, bits)
    otherwise based-append (phase, sign, base, bits, radix-bits (base, symbol))

based-start is fn (symbol : String) -> (String, String, String, String)
  symbol
    = "-" then ("sign", "-", "", "")
    = "0" then ("prefix", "", "", "")
    otherwise ("bad", "", "", "")

based-sign is fn (symbol : String) -> (String, String, String, String)
  symbol
    = "0" then ("prefix", "-", "", "")
    otherwise ("bad", "", "", "")

based-step is fn ((phase : String, sign : String, base : String, bits : String), symbol : String) -> (String, String, String, String)
  phase
    = "start" then based-start symbol
    = "sign" then based-sign symbol
    = "prefix" then ("digits", sign, symbol, "")
    = "bad" then ("bad", "", "", "")
    otherwise based-symbol (phase, sign, base, bits, symbol)

# The running magnitude is a reversed decimal String. A single bit
# doubles it and contributes an initial carry of zero or one.
double-low is fn (digit : String) -> String
  digit
    = "0" then "0"
    = "1" then "2"
    = "2" then "4"
    = "3" then "6"
    = "4" then "8"
    = "5" then "0"
    = "6" then "2"
    = "7" then "4"
    = "8" then "6"
    otherwise "8"

double-high is fn (digit : String) -> String
  digit
    = "0" then "0"
    = "1" then "0"
    = "2" then "0"
    = "3" then "0"
    = "4" then "0"
    otherwise "1"

double-step is fn ((out : String, carry : String), digit : String) -> (String, String)
  low is double-low digit
  high is double-high digit
  carry
    = "1" then (out concat (next-digit low), high)
    otherwise (out concat low, high)

double-end is fn ((digits : String, carry : String)) -> String
  carry
    = "1" then digits concat "1"
    otherwise digits

append-bit is fn (digits : String, bit : String) -> String
  initial is ("", bit)
  final is (unicode-scalar-characters digits) fold initial { state, ch } state double-step ("" concat ch)
  double-end final

from-bits is fn ((sign : String, bits : String)) -> String
  digits is (unicode-scalar-characters bits) fold "0" { state, ch } state append-bit ("" concat ch)
  digits
    = "0" then digits
    otherwise sign concat (reverse-text digits)

based-end is fn ((phase : String, sign : String, base : String, bits : String)) -> String
  phase
    = "one" then from-bits (sign, bits)
    = "two" then from-bits (sign, bits)
    = "three" then from-bits (sign, bits)
    = "four" then from-bits (sign, bits)
    = "many" then from-bits (sign, bits)
    = "complete" then from-bits (sign, bits)
    otherwise ""

based-value is fn (x : String) -> String
  initial is ("start", "", "", "")
  final is (unicode-scalar-characters x) fold initial { state, ch } state based-step ("" concat ch)
  based-end final

integer-value is fn (x : String) -> String
  digits is decimal-value x
  digits
    = "" then based-value x
    otherwise digits


nonzero-sign is fn (valid : String) -> String
  valid
    = "yes" then valid
    otherwise "negative"

literal-sign is fn (digits : String) -> String
  digits
    = "0" then "zero"
    otherwise nonzero-sign (natural-digits digits)

# The active block and loop keep a positional prefix used by
# local-reference. Insert facts outside it, including in a loop
# nested inside a block. Other scopes allow constant-time extension.
literal-details is fn ((env : List String, global : String, digits : String, evidence : String)) -> List String
  key is key-for ("/natural/" concat global)
  exact is key-for ("/digits/" concat global)
  outer is (Empty String) prepend digits prepend exact prepend evidence prepend key
  first is hd env
  first
    = "//block" then (tl env) prepend digits prepend exact prepend evidence prepend key prepend first
    = "//loop" then (ordered env) fold outer { state, x } state prepend x
    otherwise env prepend digits prepend exact prepend evidence prepend key

literal-scope is fn ((env : List String, global : String, digits : String)) -> List String
  literal-details (env, global, digits, literal-sign digits)

sign-agreement is fn (a : String, b : String) -> String
  a
    = b then "yes"
    otherwise "negative"

fraction-sign is fn ((numerator : String, denominator : String, nonzero : String)) -> String
  direction is literal-sign numerator
  sign is literal-sign denominator
  nonzero
    = "0" then "zero"
    otherwise direction sign-agreement sign

# TOPAL-SYN-NUM-001. A fractional group starts after three digits.
# An ungrouped fraction can have any positive length. Preserve the
# adjacent sign even when the integral part by itself is negative zero.
fraction-phase is fn (phase : String) -> String
  phase
    = "point" then "a"
    = "a" then "b"
    = "b" then "c"
    = "c" then "long"
    = "long" then phase
    = "group" then "one"
    = "one" then "two"
    = "two" then "three"
    otherwise "bad"

fraction-separator is fn (phase : String) -> String
  phase
    = "c" then "group"
    = "three" then "group"
    otherwise "bad"

fraction-character is fn ((phase : String, whole : String, digits : String, scale : String, x : String)) -> (String, String, String, String)
  x
    = "_" then (fraction-separator phase, whole, digits, scale)
    otherwise (fold-check (decimal-digit x, "ok", fraction-phase phase), whole, digits concat x, scale concat "0")

whole-digits is fn (text : String) -> String
  text
    = "-0" then text
    otherwise decimal-value text

whole-character is fn ((whole : String, x : String)) -> (String, String, String, String)
  x
    = "." then (usable (decimal-value whole, "point"), whole-digits whole, "", "1")
    otherwise ("whole", whole concat x, "", "1")

fraction-step is fn ((phase : String, whole : String, digits : String, scale : String), x : String) -> (String, String, String, String)
  phase
    = "whole" then whole-character (whole, x)
    = "bad" then (phase, whole, digits, scale)
    otherwise fraction-character (phase, whole, digits, scale, x)

whole-parts is fn (digits : String) -> List String
  digits
    = "" then Empty String
    otherwise (Empty String) prepend "1" prepend digits

fraction-parts is fn ((phase : String, whole : String, digits : String, scale : String)) -> List String
  result is (Empty String) prepend scale prepend (whole concat digits)
  phase
    = "whole" then whole-parts (decimal-value whole)
    = "point" then Empty String
    = "group" then Empty String
    = "bad" then Empty String
    otherwise result

fraction-nonzero is fn (seen : String, ch : String) -> String
  ch
    = "-" then seen
    = "0" then seen
    otherwise "1"

fraction-constant is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, numerator : String, denominator : String)) -> (List String, List String, String, String, String, String, String)
  left is constant-name (env, "@num.", stamp)
  right is constant-name (env, "@den.", stamp)
  data is globals concat left concat " = " concat (encode numerator) concat right concat " = " concat (encode denominator)
  tmp is "%r" concat stamp
  code is body concat (numeric-call (tmp, "q", "ratio.new", left, right))
  fact is (unicode-scalar-characters numerator) fold "0" { state, ch } state fraction-nonzero ("" concat ch)
  scope is literal-details (env, tmp, "", fraction-sign (numerator, denominator, fact))
  valid is usable (numerator, denominator)
  valid
    = "bad" then bad-expr env
    = "" then bad-expr env
    = "0" then bad-expr env
    otherwise accept-value (scope, stack, "q", tmp, code, data, increment stamp)

# TOPAL-NUM-RATIONAL-LITERAL-001. Parse the optional exponent
# separately so neither a sign nor a grouping boundary can migrate
# between the significand and the exponent.
exponent-start is fn (base : String, ch : String) -> (String, String, String, String)
  ch
    = "e" then ("sign", base, "", "")
    = "E" then ("sign", base, "", "")
    otherwise ("base", base concat ch, "", "0")

exponent-sign is fn (base : String, ch : String) -> (String, String, String, String)
  ch
    = "-" then ("digits", base, "-", "")
    = "+" then ("digits", base, "", "")
    otherwise ("digits", base, "", ch)

exponent-digit is fn ((base : String, sign : String, digits : String, ch : String)) -> (String, String, String, String)
  ch
    = "-" then ("digits", base, sign, "bad")
    otherwise ("digits", base, sign, digits concat ch)

exponent-step is fn ((phase : String, base : String, sign : String, digits : String), ch : String) -> (String, String, String, String)
  phase
    = "base" then base exponent-start ch
    = "sign" then base exponent-sign ch
    otherwise exponent-digit (base, sign, digits, ch)

# After each digit d the length is ten times its old value plus d.
# This uses only exact text lengths within the existing arena.
zero-run is fn (ch : String) -> String
  ch
    = "1" then "0"
    = "2" then "00"
    = "3" then "000"
    = "4" then "0000"
    = "5" then "00000"
    = "6" then "000000"
    = "7" then "0000000"
    = "8" then "00000000"
    = "9" then "000000000"
    otherwise ""

extend-run is fn (prior : String, ch : String) -> String
  twice is prior concat prior
  five is twice concat twice concat prior
  five concat five concat (zero-run ch)

shift-parts is fn ((numerator : String, denominator : String, sign : String, exponent : String)) -> List String
  nil is Empty String
  zeros is (unicode-scalar-characters exponent) fold "" { state, ch } state extend-run ("" concat ch)
  sign
    = "-" then nil prepend (denominator concat zeros) prepend numerator
    otherwise nil prepend denominator prepend (numerator concat zeros)

scaled-parts is fn ((parts : List String, sign : String, exponent : String)) -> List String
  n is hd parts
  valid is usable (n, natural-digits exponent)
  nonzero is (unicode-scalar-characters n) fold "0" { state, ch } state fraction-nonzero ("" concat ch)
  key is valid concat nonzero
  key
    = "yes0" then whole-parts "0"
    = "yes1" then shift-parts (n, second parts, sign, exponent)
    otherwise Empty String

exponent-parts is fn ((phase : String, base : String, sign : String, digits : String)) -> List String
  initial is ("whole", "", "", "1")
  final is (unicode-scalar-characters base) fold initial { state, ch } state fraction-step ("" concat ch)
  parts is fraction-parts final
  phase
    = "base" then parts
    = "sign" then Empty String
    otherwise scaled-parts (parts, sign, decimal-value digits)

decimal-parts is fn (x : String) -> List String
  initial is ("base", "", "", "0")
  final is (unicode-scalar-characters x) fold initial { state, ch } state exponent-step ("" concat ch)
  exponent-parts final

fraction-literal is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  parts is decimal-parts x
  fraction-constant (env, stack, body, globals, stamp, hd parts, second parts)

# TOPAL-NUM-INT-RATIONAL-CONVERT-001. A finite Int is already
# reduced when paired with denominator one. Only the two-input
# constructor needs separate evidence for its denominator.
embed-integer is fn ((tmp : String, value : String)) -> String
  numeric-call (tmp, "q", "cons", value, "@ratio.one")

ratio-name is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  base is finite-domain (env, local-reference (env, x), integer-base (find-name (env, x)))
  tmp is "%r" concat stamp
  base
    = "i" then accept-value (env, stack, "q", tmp, body concat (embed-integer (tmp, local-reference (env, x))), globals, increment stamp)
    otherwise after-value (env, stack, "t", "3", body, globals, stamp, x)

ratio-argument is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String, digits : String)) -> (List String, List String, String, String, String, String, String)
  digits
    = "" then ratio-name (env, stack, body, globals, stamp, x)
    otherwise fraction-constant (env, stack, body, globals, stamp, digits, "1")

ratio-type is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "(" then (env, stack, "ratio-first", "", body, globals, stamp)
    otherwise ratio-argument (env, stack, body, globals, stamp, x, integer-value x)

validation-call is fn ((tmp : String, result : String, operand : String, row : String, column : String)) -> String
  tmp concat " = call ptr @validate." concat result concat "(ptr " concat operand concat ", i64 " concat row concat ", i64 " concat column concat ")
"

# TOPAL-NUM-INT-CONSTRUCT-001 and TOPAL-NUM-NAT-CONSTRUCT-001.
# A parameter needs the validator belonging to its actual type.
checked-parameter is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, name : String)) -> (List String, List String, String, String, String, String, String)
  ref is local-reference (env, name)
  input is find-name (env, name)
  output is third stack
  contract is find-name (env, "/parameter/" concat ref)
  shape is fold-check (input, contract, output concat input)
  tmp is "%r" concat stamp
  code is body concat (validation-call (tmp, output, ref, second stack, hd stack))
  shape
    = "iq" then accept-value (env, more stack, "y", tmp, code, globals, increment stamp)
    = "ni" then accept-value (env, more stack, "z", tmp, code, globals, increment stamp)
    = "ii" then accept-value (env, more stack, "i", ref, body, globals, stamp)
    otherwise bad-expr env

constructor-digits is fn (scalar : String, digits : String) -> String
  valid is scalar concat (literal-sign digits)
  valid
    = "nnegative" then ""
    otherwise digits

integer-constructor is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String, scalar : String, digits : String)) -> (List String, List String, String, String, String, String, String)
  global is constant-name (env, "@int.", stamp)
  tag is usable (scalar constructor-digits digits, scalar)
  tag
    = "bad" then after-value (env, stack, kind, value, body, globals, stamp, x)
    otherwise accept-value (literal-scope (env, global, digits), stack, tag, global, body, globals concat global concat " = " concat (encode digits), increment stamp)

integer-type-tail is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String, scalar : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "/check" then (env, stack prepend scalar, "check-row", "", body, globals, stamp)
    otherwise integer-constructor (env, stack, kind, value, body, globals, stamp, x, scalar, integer-value x)

character-base is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  ty is find-name (env, x)
  ty
    = "2" then accept-value (env, stack, "s", local-reference (env, x), body, globals, stamp)
    otherwise after-value (env, stack, kind, value, body, globals, stamp, x)

string-type-tail is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "(" then (env, stack prepend "forget-character" prepend x, "", "", body, globals, stamp)
    otherwise character-base (env, stack, kind, value, body, globals, stamp, x)

type-tail is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  value
    = "1" then integer-type-tail (env, stack, kind, value, body, globals, stamp, x, "i")
    = "2" then integer-type-tail (env, stack, kind, value, body, globals, stamp, x, "n")
    = "3" then ratio-type (env, stack, body, globals, stamp, x)
    = "4" then string-type-tail (env, stack, kind, value, body, globals, stamp, x)
    otherwise after-value (env, stack, kind, value, body, globals, stamp, x)

# TOPAL-NUM-RATIONAL-CONSTRUCT-DYNAMIC-001. A literal pair still
# uses the closed path, including its nonzero proof. A pair of
# named Int operands keeps the position of the constructor product.
make-ratio is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, a : String, b : String)) -> (List String, List String, String, String, String, String, String)
  first is find-name (env, a)
  last is find-name (env, b)
  left is find-name (env, "/parameter/" concat (local-reference (env, a)))
  right is find-name (env, "/parameter/" concat (local-reference (env, b)))
  valid is fold-check (first, "i", fold-check (last, "i", fold-check (left, "i", right)))
  tmp is "%r" concat stamp
  line is located-pair-call (tmp, "ratio.make", local-reference (env, a), local-reference (env, b), second stack, third stack)
  valid
    = "i" then accept-value (env, more stack, "v", tmp, body concat line, globals, increment stamp)
    otherwise bad-expr env

located-ratio is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, a : String, b : String)) -> (List String, List String, String, String, String, String, String)
  numerator is integer-value a
  numerator
    = "" then make-ratio (env, stack, body, globals, stamp, a, b)
    otherwise fraction-constant (env, more stack, body, globals, stamp, numerator, integer-value b)

ratio-components is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, a : String, b : String)) -> (List String, List String, String, String, String, String, String)
  marker is hd stack
  marker
    = "/make" then located-ratio (env, stack, body, globals, stamp, a, b)
    otherwise fraction-constant (env, stack, body, globals, stamp, integer-value a, integer-value b)

ratio-first is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "/make" then (env, stack, "make-row", "", body, globals, stamp)
    otherwise (env, stack prepend x, "ratio-comma", "", body, globals, stamp)

ratio-end is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String, denominator : String)) -> (List String, List String, String, String, String, String, String)
  x
    = ")" then ratio-components (env, tl stack, body, globals, stamp, hd stack, denominator)
    otherwise bad-expr env

# Evidence belongs to this exact literal operand. Arithmetic
# and other calls return fresh operands with their own classifiers.
integer-literal is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  digits is integer-value x
  global is constant-name (env, "@int.", stamp)
  scope is literal-scope (env, global, digits)
  digits
    = "" then fraction-literal (env, stack, body, globals, stamp, x)
    otherwise accept-value (scope, stack, "i", global, body, globals concat global concat " = " concat (encode digits), increment stamp)

# TOPAL-COMPILER-LIST-COMPARISON-CORE-001 and TOPAL-COMPILER-LIST-ENUM-CORE-001.
# Literals, decision tests and display use the declaration order.
named-literal is fn ((env : List String, stack : List String, ty : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  tag is find-name (env, "/index/" concat x)
  accept-value (env, stack, ty, tag, body, globals, stamp)

# TOPAL-COMPILER-SYMBOLIC-CALLABLE-VALUE-001. A retained symbol
# selects the ordinary checked operator. Only its display is a value
# in the generated program.
symbolic-operation is fn (x : String) -> String
  x
    = "+" then x
    = "-" then x
    = "<=>" then x
    = "*" then x
    = "<" then x
    = ">" then x
    = "<=" then x
    = ">=" then x
    = "=" then x
    = "!=" then x
    = "/" then x
    = "/%" then x
    = "%" then x
    = "^" then x
    = ".." then x
    = "<.." then x
    = "..=" then x
    = "<..=" then x
    otherwise ""

offered-symbol is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, ref : String, frame : String)) -> (List String, List String, String, String, String, String, String)
  frame
    = "(" then (env, stack, "f", ref, body, globals, stamp)
    = "package" then (env, stack, "f", ref, body, globals, stamp)
    = "," then (env, stack, "f", ref, body, globals, stamp)
    otherwise bad-expr env

symbolic-literal is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  op is symbolic-operation x
  tag is find-name (env, "/identity/" concat op)
  ref is "@observed." concat tag
  frame is hd stack
  valid is usable (tag, frame)
  op
    = "" then integer-literal (env, stack, body, globals, stamp, x)
    otherwise offered-symbol (env, stack, body, globals, stamp, ref, valid)

builtin-name is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "lang" then (env, stack, "language", "", body, globals, stamp)
    = "@" then (env, stack, "context-member", "", body, globals, stamp)
    = "root" then (env, stack, "qualified-root", "root", body, globals, stamp)
    = "first" then (env, stack prepend x, "", "", body, globals, stamp)
    = "rest" then (env, stack prepend x, "", "", body, globals, stamp)
    = "uncons" then (env, stack prepend x, "", "", body, globals, stamp)
    = "zero" then (env, stack prepend x, "", "", body, globals, stamp)
    = "one" then (env, stack prepend x, "", "", body, globals, stamp)
    = "collect-map" then (env, stack prepend x, "", "", body, globals, stamp)
    = "collect" then (env, stack prepend x, "", "", body, globals, stamp)
    = "unzip" then (env, stack prepend x, "", "", body, globals, stamp)
    = "collect-bag" then (env, stack prepend x, "", "", body, globals, stamp)
    = "collect-set" then (env, stack prepend x, "", "", body, globals, stamp)
    = "array-at?" then (env, stack prepend x prepend "/lookup", "", "", body, globals, stamp)
    = "map-lookup" then (env, stack prepend x prepend "/lookup", "", "", body, globals, stamp)
    = "bag-multiplicity" then (env, stack prepend x prepend "/lookup", "", "", body, globals, stamp)
    = "set-contains?" then (env, stack prepend x prepend "/lookup", "", "", body, globals, stamp)
    = "entry-count" then (env, stack prepend x, "", "", body, globals, stamp)
    = "character-count" then (env, stack prepend x, "", "", body, globals, stamp)
    = "upper" then (env, stack prepend x, "", "", body, globals, stamp)
    = "lower" then (env, stack prepend x, "", "", body, globals, stamp)
    = "case-fold" then (env, stack prepend x, "", "", body, globals, stamp)
    = "empty?" then (env, stack prepend x, "", "", body, globals, stamp)
    = "range-lower" then (env, stack prepend x, "", "", body, globals, stamp)
    = "range-upper" then (env, stack prepend x, "", "", body, globals, stamp)
    = "range-lower-inclusive?" then (env, stack prepend x, "", "", body, globals, stamp)
    = "range-upper-inclusive?" then (env, stack prepend x, "", "", body, globals, stamp)
    = "empty" then (env, stack, "empty-text", "", body, globals, stamp)
    otherwise symbolic-literal (env, stack, body, globals, stamp, x)

# Resolve an alias once. The observation value is never loaded to
# determine which function to call.
function-reference is fn ((env : List String, name : String)) -> String
  ref is local-reference (env, name)
  original is find-name (env, "/source/" concat ref)
  original
    = "" then ref
    otherwise original

sum-literal is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, tag : String)) -> (List String, List String, String, String, String, String, String)
  ty is find-name (env, "/label/" concat tag)
  payload is find-name (env, "/payload/" concat tag)
  tmp is "%r" concat stamp
  code is body concat tmp concat " = " concat (tag-value (env, tag, ty)) concat "
"
  payload
    = "record" then (env, stack prepend "//supplied" prepend tag, "package-open", "", body, globals, stamp)
    = "" then accept-value (env, stack, ty, tmp, code, globals, increment stamp)
    otherwise (env, stack prepend tag prepend "construct", "", "", body, globals, stamp)

# TOPAL-COMPILER-RECORD-001. A field uses a private, label-based
# key. Selection binds before ordinary application. Keeping a pending
# stack entry prevents a bare Record from becoming a scalar operand.
record-key is fn ((name : String, label : String)) -> String
  "/field/" concat name concat "/" concat label

select-field is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, label : String)) -> (List String, List String, String, String, String, String, String)
  key is record-key (value, label)
  ty is find-name (env, key)
  ref is find-name (env, "/operand/" concat key)
  ty
    = "" then bad-expr env
    otherwise accept-value (env, tl stack, ty, ref, body, globals, stamp)

representative is fn ((env : List String, ty : String, digits : String)) -> String
  sign is natural-digits digits
  sign
    = "yes" then digits magnitude-bound (find-name (env, "/max/" concat ty))
    otherwise digits magnitude-bound (find-name (env, "/min/" concat ty))

checked-representative is fn ((env : List String, stack : List String, ty : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  digits is integer-value x
  global is constant-name (env, "@modular.", stamp)
  check is usable (digits, representative (env, ty, digits))
  check
    = "before" then accept-value (env, stack, ty, global, body, globals concat global concat " = " concat (encode digits), increment stamp)
    otherwise bad-expr env

# TOPAL-COMPILER-MODULAR-CONSTRUCTION-001. A dynamic parameter
# retains its original operand, the declaration's two bounds and
# the source position of this particular constructor application.
dynamic-representative is fn ((env : List String, stack : List String, ty : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  ref is local-reference (env, x)
  owner is "@" concat ty
  output is find-name (env, "/checked/" concat ty)
  param is find-name (env, "/parameter/" concat ref)
  valid is fold-check (param, "i", fold-check (find-name (env, x), "i", output))
  tmp is "%r" concat stamp
  line is tmp concat " = call ptr @number.validate(ptr " concat ref concat ", ptr " concat owner concat ".start, ptr " concat owner concat ".end, ptr " concat owner concat ".domain, i64 " concat (second stack) concat ", i64 " concat (hd stack) concat ")
"
  valid
    = "bad" then bad-expr env
    = "" then bad-expr env
    otherwise accept-value (env, skip-two stack, output, tmp, body concat line, globals, increment stamp)

modular-argument is fn ((env : List String, stack : List String, ty : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "(" then (env, stack prepend "(", "representative", ty, body, globals, stamp)
    = "/validate" then (env, stack, "numeric-row", ty, body, globals, stamp)
    otherwise checked-representative (env, stack, ty, body, globals, stamp, x)

static-operand is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  kind is find-name (env, "/constructor/" concat x)
  kind
    = "modular" then (env, stack, "representative", declared-number (x, "E"), body, globals, stamp)
    = "int" then (env, stack prepend x prepend "refine", "", "", body, globals, stamp)
    = "refined" then (env, stack prepend x prepend "refine", "", "", body, globals, stamp)
    otherwise bad-expr env

explicit-reduction is fn ((env : List String, stack : List String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  ty is modular-type (find-name (env, "/type/" concat x))
  tmp is "%r" concat stamp
  valid is finite-domain (env, value, ty)
  valid
    = "" then bad-expr env
    otherwise accept-value (env, stack, ty, tmp, body concat (reduction-line (tmp, ty, value)), globals, increment stamp)

# TOPAL-COMPILER-FUNCTION-CAPTURE-PARAMETER-001. A nested lexical
# name has a known definition and an explicit capture signature.
# No runtime tag is used to choose the target.
nested-operand is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  key is "/operation-input/" concat (third stack)
  label is find-name (env, "/package-scope/" concat (third stack))
  input is fold-check (hd stack, "package", fold-check (second stack, label, find-name (env, key)))
  input
    = "" then (env, stack prepend x prepend "nested-call", "", "", body, globals, stamp)
    = "bad" then (env, stack prepend x prepend "nested-call", "", "", body, globals, stamp)
    otherwise (env, stack, "f", x, body, globals, stamp)

resolve-name is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  ty is find-name (env, x)
  ty
    = "scope" then (env, stack, "qualified-root", find-name (env, "/snapshot/" concat x), body, globals, stamp)
    = "record" then (env, stack prepend "selection", "selection", x, body, globals, stamp)
    = "record-function" then bad-expr env
    = "bound-error" then (env, stack prepend "select-error", "error-field", local-reference (env, x), body, globals, stamp)
    = "variant" then (env, stack prepend "variant", "variant-at", x, body, globals, stamp)
    = "constructor" then sum-literal (env, stack, body, globals, stamp, x)
    = "" then builtin-name (env, stack, kind, value, body, globals, stamp, x)
    = "type-object" then accept-value (env, stack, "t", find-name (env, "/fundamental/" concat x), body, globals, stamp)
    = "static-object" then static-operand (env, stack, body, globals, stamp, x)
    = "promise" then bad-expr env
    = "label" then named-literal (env, stack, find-name (env, "/label/" concat x), body, globals, stamp, x)
    = "nested" then nested-operand (env, stack, body, globals, stamp, x)
    = "function" then pending-call (env, stack, kind, value, body, globals, stamp, x)
    = "packaged" then (env, stack prepend "//supplied" prepend x, "package-open", "", body, globals, stamp)
    = "f" then accept-value (env, stack, ty, function-reference (env, x), body, globals, stamp)
    otherwise accept-value (env, stack, ty, local-reference (env, x), body, globals, stamp)

# A bare nested name otherwise requires its unary argument.
# Keep the first name pending only for an anonymous application.
nested-separator is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  tail is more stack
  opening is fold-check (hd stack, "nested-call", fold-check (third stack, "(", hd tail))
  opening
    = "apply" then (env, tail prepend (second stack) prepend "named-pair", "", "", body, globals, stamp)
    otherwise bad-expr env

nested-pair is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  check is third stack
  check
    = "named-pair" then (env, (more stack) prepend "operators", "ff", second stack, body, globals, stamp)
    otherwise bad-expr env

unit-value is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  opening is hd stack
  opening
    = "nested-call" then nested-pair (env, stack, body, globals, stamp)
    = "(" then accept-value (env, tl stack, "u", "@unit", body, globals, stamp)
    otherwise bad-expr env

nested-entry is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "Empty" then (env, stack, third stack, "null", body, globals, stamp)
    = "Entry" then (env, stack prepend (third stack), "entry-open", "", body, globals, stamp)
    otherwise bad-expr env

entry-open is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "(" then (env, stack prepend "entry-head", "", "", body, globals, stamp)
    otherwise bad-expr env

proof-position is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  tag is hd stack
  tag
    = "refine" then (env, skip-two stack, "proof-row", second stack, body, globals, stamp)
    otherwise bad-expr env

primary is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "_" then bad-expr env
    = "Completed" then accept-value (env, stack, "d", "0", body, globals, stamp)
    = "Effects" then (env, stack, "open-row", "", body, globals, stamp)
    = "/site" then (env, stack, "site-line", "", body, globals, stamp)
    = "/prove" then proof-position (env, stack, body, globals, stamp)
    = "/product" then (env, stack, "site-line", "", body, globals, stamp)
    = "/power" then (env, stack, "site-line", "", body, globals, stamp)
    = "/modulo" then (env, stack, "site-line", "", body, globals, stamp)
    = "Some" then (env, stack prepend x, "", "", body, globals, stamp)
    = "Continue" then (env, stack prepend "0" prepend "control", "", "", body, globals, stamp)
    = "Finish" then (env, stack prepend "1" prepend "control", "", "", body, globals, stamp)
    = "None" then (env, stack, "none", "", body, globals, stamp)
    = "-" then (env, stack prepend ".int.opposite" prepend "i" prepend "i" prepend "call", "", "", body, globals, stamp)
    = "negate" then (env, stack prepend ".int.opposite" prepend "i" prepend "i" prepend "call", "", "", body, globals, stamp)
    = "absolute" then (env, stack prepend ".int.magnitude" prepend "i" prepend "i" prepend "call", "", "", body, globals, stamp)
    = "true" then accept-value (env, stack, "b", "@truth", body, globals, stamp)
    = "false" then accept-value (env, stack, "b", "null", body, globals, stamp)
    = "not" then (env, stack prepend "@truth" prepend "xor", "", "", body, globals, stamp)
    = ")" then unit-value (env, stack, body, globals, stamp)
    = "," then nested-separator (env, stack, body, globals, stamp)
    = "(" then (env, stack prepend "(", "", "", body, globals, stamp)
    = q"""q then (env, stack, "quote", "", body, globals, stamp)
    = "/intern" then (env, stack, "intern", "", body, globals, stamp)
    = "Empty" then (env, stack, "empty", "", body, globals, stamp)
    otherwise resolve-name (env, stack, kind, value, body, globals, stamp, x)

compound-none is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  next is payload-token (hd stack, x)
  next
    = "" then bad-expr env
    = "J" then accept-value (env, tl stack, next, "null", body, globals, stamp)
    = "P" then accept-value (env, tl stack, next, "null", body, globals, stamp)
    = "5" then accept-value (env, tl stack, next, "null", body, globals, stamp)
    otherwise (env, (tl stack) prepend next, "compound-none", "", body, globals, stamp)

absent-value is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  ty is optional-name x
  ty
    = "" then compound-none (env, stack prepend "start", body, globals, stamp, x)
    otherwise accept-value (env, stack, ty, "null", body, globals, stamp)

typed-empty is fn ((env : List String, stack : List String, ty : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  ty
    = "" then bad-expr env
    otherwise accept-value (env, stack, ty, "null", body, globals, stamp)

empty-element is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "Optional" then (env, stack, "empty-optional", "", body, globals, stamp)
    = "(" then (env, stack, "empty-pair", "first", body, globals, stamp)
    = "List" then (env, stack, "empty-pair", "nested", body, globals, stamp)
    otherwise typed-empty (env, stack, list-classifier (env, x), body, globals, stamp)

empty-pair is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  next is pair-token (value, x)
  ty is pair-complete (value, x)
  ty
    = "" then (env, stack, kind, next, body, globals, stamp)
    = "bad" then bad-expr env
    otherwise typed-empty (env, stack, ty, body, globals, stamp)

empty-string is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "List" then (env, stack, "empty", "", body, globals, stamp)
    = "String" then accept-value (env, stack, "s", "@empty", body, globals, stamp)
    otherwise bad-expr env

quoted-value is fn ((env : List String, stack : List String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  global is constant-name (env, "@str.", stamp)
  x
    = "/empty-string" then accept-value (env, stack, "s", "@empty", body, globals, stamp)
    otherwise accept-value (text-operand (env, global, x), stack, "s", global, body, globals concat global concat " = " concat x, increment stamp)

# Only the literal empty row is a value here. It does not evaluate an
# arbitrary expression of type Unit, infer a contract or perform work.
empty-row is fn ((env : List String, stack : List String, kind : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  pair is kind concat x
  pair
    = "open-row(" then (env, stack, "close-row", "", body, globals, stamp)
    = "close-row)" then accept-value (env, stack, "e", "0", body, globals, stamp)
    otherwise bad-expr env

function-operand is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "," then boundary (env, stack, kind, value, body, globals, stamp, x)
    = ")" then boundary (env, stack, kind, value, body, globals, stamp, x)
    otherwise primary (env, stack prepend value prepend "apply", "", "", body, globals, stamp, x)

# TOPAL-COMPILER-NAMESPACE-DATA-001. A snapshot marker points at
# the immutable scope before its binding. Alias chains share the same
# marker. A live selection uses the current declarations instead.
member-scope is fn ((env : List String, origin : String)) -> List String
  origin
    = "root" then env
    otherwise after-tokens (cut-at (env, "//snapshot/" concat origin))

# A dependency pass can move a declaration before an earlier alias.
# Never merge a later overload into a captured function set. A set
# split across the binding is unsupported until separately retained.
visible-header is fn ((scope : List String, origin : String, member : String)) -> String
  following is after-tokens (cut-at (scope, "//position/" concat origin))
  later is split-remaining (cut-at (following, "//function/" concat member))
  later
    = "" then ""
    otherwise find-name (scope, member concat "/first")

snapshot-origin is fn ((env : List String, value : String)) -> String
  alias is find-name (env, "/active-origin")
  alias
    = "" then value
    otherwise alias

qualified-call is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, member : String, scope : List String)) -> (List String, List String, String, String, String, String, String)
  actual is snapshot-origin (env, value)
  header is visible-header (scope, actual, member)
  header
    = "" then bad-expr env
    otherwise pending-call (env, stack, kind, value, body, globals, stamp, member)

live-member is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, member : String)) -> (List String, List String, String, String, String, String, String)
  owner is find-name (env, "/function")
  scope is member-scope (env, value)
  ty is find-name (scope, live-key (owner, member))
  ty
    = "" then qualified-call (env, stack, kind, value, body, globals, stamp, member, scope)
    otherwise accept-value (env, stack, ty, live-ref (owner, member), body, globals, stamp)

namespace-value is fn ((env : List String, stack : List String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  expected is find-name (env, package-key (third stack, second stack))
  mode is fold-check (hd stack, "package", expected)
  mode
    = "ns" then package-value (env, stack, "ns", value, body, globals, stamp, x)
    otherwise boundary (env, stack, "w", "@root.scope", body, globals, stamp, x)

scope-step is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "," then namespace-value (env, stack, value, body, globals, stamp, x)
    = ")" then namespace-value (env, stack, value, body, globals, stamp, x)
    otherwise live-member (env, stack, kind, value, body, globals, stamp, x)

# TOPAL-TYPE-VARIANT-001. A position is a literal selector belonging
# to this declaration. Equal classifiers do not collapse positions.
variant-tag is fn ((env : List String, name : String, index : String)) -> String
  key is name concat "." concat index
  owner is find-name (env, "/position/" concat key)
  owner
    = "" then ""
    otherwise key

variant-at is fn ((env : List String, stack : List String, name : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "at" then (env, stack, "variant-index", name, body, globals, stamp)
    otherwise bad-expr env

variant-index is fn ((env : List String, stack : List String, name : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  tag is variant-tag (env, name, x)
  tag
    = "" then bad-expr env
    otherwise (env, (tl stack) prepend tag prepend "construct", "", "", body, globals, stamp)

# TOPAL-COMPILER-STATIC-INTROSPECTION-001. The initial v0.1 context
# has a single numeric Version. Store the four immutable components
# in the current frame. No pointer-bearing global is needed.
context-revision is fn (env : List String) -> String
  fold-check (find-name (env, "/revision"), "v0.1.0-0", "ok")

version-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  zero is constant-name (env, "@major.", stamp)
  one is constant-name (env, "@minor.", stamp)
  data is globals concat zero concat " = " concat (encode "0") concat one concat " = " concat (encode "1")
  tmp is "%r" concat stamp
  fields is "ptr " concat zero concat ", ptr " concat one concat ", ptr " concat zero concat ", ptr " concat zero
  code is body concat tmp concat " = alloca [4 x ptr], align 8
store [4 x ptr] [" concat fields concat "], ptr " concat tmp concat ", align 8
"
  valid is context-revision env
  valid
    = "ok" then accept-value (env, stack, "V", tmp, code, data, increment stamp)
    otherwise bad-expr env

# TOPAL-COMPILER-LINT-VARIANT-001. This is a closed Scope value.
# It has no root snapshot and no implementation of a lint operation.
lint-namespace is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  feature is find-name (env, "/features")
  global is constant-name (env, "@lint.", stamp)
  feature
    = "lint" then accept-value (env, stack, "w", global, body, globals concat global concat " = " concat (encode "<namespace lang lint>"), increment stamp)
    otherwise bad-expr env

# TOPAL-COMPILER-ERROR-CODE-001 and TOPAL-COMPILER-GENERATOR-ERROR-CODE-001.
# Resolve the complete qualification before producing the sealed tag.
# The two vocabularies have different types even for equal bit patterns.
code-namespace is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "version" then version-value (env, stack, kind, value, body, globals, stamp)
    = "lint" then lint-namespace (env, stack, kind, value, body, globals, stamp)
    = "arithmetic" then (env, stack, "arithmetic-code", "", body, globals, stamp)
    = "generator" then (env, stack, "generator-code", "", body, globals, stamp)
    otherwise bad-expr env

arithmetic-index is fn (x : String) -> String
  x
    = "out-of-range" then "0"
    = "not-representable" then "1"
    = "division-by-zero" then "2"
    = "indeterminate" then "3"
    otherwise ""

arithmetic-code is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  code is arithmetic-index x
  code
    = "" then bad-expr env
    otherwise accept-value (env, stack, "A", code, body, globals, stamp)

# TOPAL-ERROR-FIELD-001. Every arithmetic Error stores its domain
# pointer and code independently. Field selection reads the original.
stored-code is fn (tmp : String, value : String) -> String
  tmp concat ".slot = getelementptr ptr, ptr " concat value concat ", i64 1
" concat tmp concat " = load i32, ptr " concat tmp concat ".slot, align 4
"

optional-error-field is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, field : String, ty : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  read is tmp concat " = call ptr @error." concat field concat "(ptr " concat value concat ")
"
  accept-value (env, tl stack, ty, tmp, body concat read, globals, increment stamp)

error-field is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  domain is tmp concat " = call ptr @left(ptr " concat value concat ")
"
  x
    = "domain" then accept-value (env, tl stack, "a", tmp, body concat domain, globals, increment stamp)
    = "code" then accept-value (env, tl stack, "A", tmp, body concat (tmp stored-code value), globals, increment stamp)
    = "detail" then optional-error-field (env, stack, kind, value, body, globals, stamp, x, "S")
    = "cause" then optional-error-field (env, stack, kind, value, body, globals, stamp, x, "c")
    = "source" then optional-error-field (env, stack, kind, value, body, globals, stamp, x, "o")
    otherwise bad-expr env

# Test the tag before selecting any field from a retained Result.
# In a matched Error action the decision already proved the tag.
field-selection is fn (x : String) -> String
  x
    = "detail" then "field"
    = "cause" then "field"
    = "source" then "field"
    = "code" then "field"
    = "domain" then "field"
    otherwise ""

checked-error is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  code is body concat tmp concat ".tag = load i64, ptr " concat value concat ", align 8
" concat tmp concat ".failed = icmp eq i64 " concat tmp concat ".tag, 1
br i1 " concat tmp concat ".failed, label %error.field." concat stamp concat ", label %error.invalid." concat stamp concat "
error.invalid." concat stamp concat ":
call void @corrupt()
unreachable
error.field." concat stamp concat ":
" concat tmp concat " = call ptr @r(ptr " concat value concat ")
"
  error-field (env, stack prepend "select-error", kind, tmp, code, globals, increment stamp, x)

result-operand is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  field is field-selection x
  field
    = "field" then checked-error (env, stack, kind, value, body, globals, stamp, x)
    otherwise after-value (env, stack, kind, value, body, globals, stamp, x)

location-operand is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  tmp is "%r" concat stamp
  row is tmp concat " = call ptr @left(ptr " concat value concat ")
"
  col is tmp concat " = call ptr @r(ptr " concat value concat ")
"
  x
    = "line" then accept-value (env, stack, "i", tmp, body concat row, globals, increment stamp)
    = "column" then accept-value (env, stack, "i", tmp, body concat col, globals, increment stamp)
    otherwise after-value (env, stack, kind, value, body, globals, stamp, x)

generator-code is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  x
    = "generator-closed" then accept-value (env, stack, "Z", "0", body, globals, stamp)
    otherwise bad-expr env

# TOPAL-CONTEXT-SELECT-001. A defining context is fixed at the
# selecting declaration, even when the dependency pass reorders
# functions. A caller that only forwards a capture needs no lookup.
snapshot-key is fn (name : String) -> String
  "scope." concat name

context-member is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, member : String)) -> (List String, List String, String, String, String, String, String)
  owner is find-name (env, "/function")
  slot is context-slot member
  ty is find-name (env, live-key (owner, slot))
  declared is cut-at (env, "//function/" concat owner)
  visible is cut-at (before-tokens declared, "//position/" concat (snapshot-key member))
  check is (split-remaining declared) concat (split-remaining visible)
  valid is fold-check (check, "", usable (ty, "ok"))
  valid
    = "ok" then accept-value (env, stack, ty, live-ref (owner, slot), body, globals, stamp)
    otherwise bad-expr env

cluster-at is fn ((needle : String, digits : String, selected : String), item : String) -> (String, String, String)
  position is decimal digits
  position
    = needle then (needle, increment digits, item)
    otherwise (needle, increment digits, selected)

cluster-selected is fn ((needle : String, digits : String, selected : String)) -> String
  selected

indexed-character is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  global is constant-name (env, "@character.", stamp)
  value
    = "" then accept-value (env, stack, "3", "null", body, globals, stamp)
    otherwise present-value (env, stack prepend "Some", "2", global, body, globals concat global concat " = " concat (encode value), stamp)

character-index is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  items is closed-clusters (exact-string (env, value))
  index is integer-value x
  initial is (index, "", "")
  final is (tl items) fold initial { state, ch } state cluster-at ch
  valid is fold-check (kind, "s", usable (index, hd items))
  valid
    = "ok" then indexed-character (env, stack, kind, cluster-selected final, body, globals, stamp)
    otherwise bad-expr env

nominal-operand is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  payload is result-number kind
  payload
    = "" then after-value (env, stack, kind, value, body, globals, stamp, x)
    otherwise result-operand (env, stack, kind, value, body, globals, stamp, x)

dynamic-predicate is fn ((env : List String, stack : List String, name : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  ref is local-reference (env, x)
  base is find-name (env, "/base/" concat name)
  output is find-name (env, "/checked/" concat name)
  param is find-name (env, "/parameter/" concat ref)
  valid is fold-check (param, base, fold-check (find-name (env, x), base, usable (base, "ok")))
  tmp is "%r" concat stamp
  test is "%condition." concat stamp
  code is test concat " = call ptr @predicate." concat name concat "(ptr " concat ref concat ")
"
  line is tmp concat " = call ptr @constraint.validate(ptr " concat ref concat ", ptr " concat test concat ", ptr @constraint." concat name concat ".domain, i64 " concat (second stack) concat ", i64 " concat (hd stack) concat ")
"
  valid
    = "ok" then accept-value (env, skip-two stack, output, tmp, body concat code concat line, globals, increment stamp)
    otherwise bad-expr env

expression-token is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String), x : String) -> (List String, List String, String, String, String, String, String)
  kind
    = "t" then type-tail (env, stack, kind, value, body, globals, stamp, x)
    = "ratio-first" then ratio-first (env, stack, body, globals, stamp, x)
    = "make-row" then (env, stack, "make-col", x, body, globals, stamp)
    = "make-col" then (env, stack prepend x prepend value prepend "/make", "ratio-first", "", body, globals, stamp)
    = "check-row" then (env, stack, "check-col", x, body, globals, stamp)
    = "check-col" then (env, stack prepend value prepend x, "check-parameter", "", body, globals, stamp)
    = "check-parameter" then checked-parameter (env, stack, body, globals, stamp, x)
    = "site-line" then (env, stack, "site-column", x, body, globals, stamp)
    = "site-column" then (env, stack prepend x prepend value prepend "located", "", "", body, globals, stamp)
    = "ratio-comma" then (env, stack, fold-check (x, ",", "ratio-last"), "", body, globals, stamp)
    = "ratio-last" then (env, stack, "ratio-end", x, body, globals, stamp)
    = "ratio-end" then ratio-end (env, stack, body, globals, stamp, x, value)
    = "package-open" then (env, stack, fold-check (x, "(", "package-first"), "", body, globals, stamp)
    = "package-first" then (env, stack prepend x, "package-choice", "", body, globals, stamp)
    = "package-label" then (env, stack prepend x prepend "package", "package-is", "", body, globals, stamp)
    = "package-is" then (env, stack, fold-check (x, "is", ""), "", body, globals, stamp)
    = "context-member" then context-member (env, stack, kind, value, body, globals, stamp, x)
    = "language" then code-namespace (env, stack, kind, value, body, globals, stamp, x)
    = "arithmetic-code" then arithmetic-code (env, stack, kind, value, body, globals, stamp, x)
    = "error-field" then error-field (env, stack, kind, value, body, globals, stamp, x)
    = "Y" then error-field (env, stack prepend "select-error", kind, value, body, globals, stamp, x)
    = "x" then location-operand (env, stack, kind, value, body, globals, stamp, x)
    = "p" then result-operand (env, stack, kind, value, body, globals, stamp, x)
    = "6" then result-operand (env, stack, kind, value, body, globals, stamp, x)
    = "v" then result-operand (env, stack, kind, value, body, globals, stamp, x)
    = "y" then result-operand (env, stack, kind, value, body, globals, stamp, x)
    = "z" then result-operand (env, stack, kind, value, body, globals, stamp, x)
    = "generator-code" then generator-code (env, stack, kind, value, body, globals, stamp, x)
    = "selection" then select-field (env, stack, kind, value, body, globals, stamp, x)
    = "variant-at" then variant-at (env, stack, value, body, globals, stamp, x)
    = "variant-index" then variant-index (env, stack, value, body, globals, stamp, x)
    = "bad" then bad-expr env
    = "" then primary (env, stack, kind, value, body, globals, stamp, x)
    = "f" then function-operand (env, stack, kind, value, body, globals, stamp, x)
    = "function-input" then (env, stack prepend "parameter", "argument", x, body, globals, stamp)
    = "scope-input" then (env, stack prepend "scope-argument", "argument", x, body, globals, stamp)
    = "qualified-root" then scope-step (env, stack, kind, value, body, globals, stamp, x)
    = "remainder" then nested-entry (env, stack, kind, value, body, globals, stamp, x)
    = "entry-open" then entry-open (env, stack, kind, value, body, globals, stamp, x)
    = "representative" then modular-argument (env, stack, value, body, globals, stamp, x)
    = "proof-row" then (env, stack prepend x, "proof-col", value, body, globals, stamp)
    = "proof-col" then (env, stack prepend x, "proof-check", value, body, globals, stamp)
    = "proof-check" then dynamic-predicate (env, stack, value, body, globals, stamp, x)
    = "numeric-row" then (env, stack prepend x, "numeric-col", value, body, globals, stamp)
    = "numeric-col" then (env, stack prepend x, "numeric-check", value, body, globals, stamp)
    = "numeric-check" then dynamic-representative (env, stack, value, body, globals, stamp, x)
    = "reduce-number" then explicit-reduction (env, stack, value, body, globals, stamp, x)
    = "empty-text" then empty-string (env, stack, body, globals, stamp, x)
    = "none" then absent-value (env, stack, body, globals, stamp, x)
    = "compound-none" then compound-none (env, stack, body, globals, stamp, x)
    = "string-source" then sequence-unary (env, stack, "l", value, body, globals, stamp, fold-check (x, "String", x))
    = "array-source" then collect-array (env, stack, value, body, globals, stamp, x)
    = "resolve-map" then (env, stack, fold-check (x, "resolving", "policy"), value, body, globals, stamp)
    = "policy" then build-collection (env, stack, "_CM_", value, body, globals, stamp, map-policy (env, value, x))
    = "encoding" then count-encoding (env, stack, body, globals, stamp, x)
    = "empty" then empty-element (env, stack, kind, value, body, globals, stamp, x)
    = "empty-optional" then typed-empty (env, stack, optional-elements (optional-name x), body, globals, stamp)
    = "empty-pair" then empty-pair (env, stack, kind, value, body, globals, stamp, x)
    = "open-unit" then nullary-open (env, stack, body, globals, stamp, x)
    = "open-row" then empty-row (env, stack, kind, body, globals, stamp, x)
    = "close-row" then empty-row (env, stack, kind, body, globals, stamp, x)
    = "close-unit" then nullary-close (env, stack, body, globals, stamp, x)
    = "quote" then quoted-value (env, stack, body, globals, stamp, x)
    = "normalization" then unicode-form (env, tl stack, hd stack, value, body, globals, stamp, x)
    = "indexing" then character-index (env, tl stack, hd stack, value, body, globals, stamp, x)
    = "intern" then accept-value (env, stack, "s", x, body, globals, stamp)
    = "s" then after-value (env, stack, kind, value, body, globals, stamp, x)
    = "l" then after-value (env, stack, kind, value, body, globals, stamp, x)
    = "b" then after-value (env, stack, kind, value, body, globals, stamp, x)
    otherwise nominal-operand (env, stack, kind, value, body, globals, stamp, x)

# Delay the first token only until a label and a positional value
# can be distinguished. A positional expression runs exactly once.
positional-start is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  name is second stack
  ready is package-next (env, skip-two stack, name, "positional", "p", body, globals, stamp)
  first is ready expression-token (hd stack)
  first expression-token x

package-choice is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, x : String)) -> (List String, List String, String, String, String, String, String)
  start is (skip-two stack) prepend "p" prepend "named" prepend (second stack)
  x
    = "is" then (env, start prepend (hd stack) prepend "package", "", "", body, globals, stamp)
    otherwise positional-start (env, stack, kind, value, body, globals, stamp, x)

expression-step is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String), x : String) -> (List String, List String, String, String, String, String, String)
  kind
    = "package-choice" then package-choice (env, stack, kind, value, body, globals, stamp, x)
    otherwise (env, stack, kind, value, body, globals, stamp) expression-token x

observed-value is fn ((kind : String, value : String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  kind
    = "qualified-root" then ("w", "@root.scope", body, globals, stamp)
    otherwise (kind, value, body, globals, stamp)

end-expr is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  stack
    Empty then observed-value (kind, value, body, globals, stamp)
    Entry (one, others) then ("bad", "", "", "", "")

simple-expr is fn ((env : List String, tokens : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  nil is Empty String
  initial is (env, nil, "", "", body, globals, stamp)
  final is tokens fold initial { state, x } state expression-step x
  end-expr final

expr-type is fn ((ty : String, ref : String, code : String, data : String, mark : String)) -> String
  ty

expr-value is fn ((ty : String, ref : String, code : String, data : String, mark : String)) -> String
  ref

expr-code is fn ((ty : String, ref : String, code : String, data : String, mark : String)) -> String
  code

expr-data is fn ((ty : String, ref : String, code : String, data : String, mark : String)) -> String
  data

expr-stamp is fn ((ty : String, ref : String, code : String, data : String, mark : String)) -> String
  mark

# Each loop has a unique stem. The body only contains ordinary
# expressions, so references to enclosing bindings dominate every use.
loop-prefix is fn ((stream : String, ty : String, mark : String)) -> String
  ty
    = "s" then "%text." concat mark concat " = call ptr @flat(ptr " concat stream concat ")
%size." concat mark concat " = load i64, ptr %text." concat mark concat ", align 8
"
    otherwise ""

loop-index is fn ((stream : String, ty : String, mark : String)) -> String
  ty
    = "s" then "i64 [0, %enter." concat mark
    otherwise "ptr [" concat stream concat ", %enter." concat mark

loop-test is fn ((ty : String, mark : String)) -> String
  ty
    = "s" then "i64 %cursor." concat mark concat ", %size." concat mark
    otherwise "ptr %cursor." concat mark concat ", null"

loop-item is fn ((ty : String, mark : String)) -> String
  ty
    = "s" then "call ptr @character(ptr %text." concat mark concat ", i64 %cursor." concat mark concat ")"
    otherwise head-load (ty, "%cursor." concat mark)

loop-next is fn ((ty : String, mark : String)) -> String
  ty
    = "s" then "add i64 %cursor." concat mark concat ", %width." concat mark
    otherwise "call ptr " concat (list-tail ty) concat "(ptr %cursor." concat mark concat ")"

loop-width is fn ((ty : String, mark : String)) -> String
  ty
    = "s" then "%width." concat mark concat " = load i64, ptr %item." concat mark concat ", align 8
"
    otherwise ""

loop-body is fn ((stream : String, ty : String, mark : String, initial : String, state-type : String)) -> String
  entry is "br label %enter." concat mark concat "
enter." concat mark concat ":
" concat (loop-prefix (stream, ty, mark)) concat "br label %loop." concat mark concat "
loop." concat mark concat ":
"
  phis is "%cursor." concat mark concat " = phi " concat (loop-index (stream, ty, mark)) concat "], [%next." concat mark concat ", %each." concat mark concat "]
%acc." concat mark concat " = phi " concat (carrier state-type) concat " [" concat initial concat ", %enter." concat mark concat "], [%update." concat mark concat ", %each." concat mark concat "]
"
  guard is "%end." concat mark concat " = icmp eq " concat (loop-test (ty, mark)) concat "
br i1 %end." concat mark concat ", label %done." concat mark concat ", label %each." concat mark concat "
each." concat mark concat ":
%item." concat mark concat " = " concat (loop-item (ty, mark)) concat "
"
  entry concat phis concat guard concat (loop-width (ty, mark))

loop-end is fn ((ty : String, mark : String, updated : String, state-type : String)) -> String
  "%update." concat mark concat " = " concat (alias-value (state-type, updated)) concat "
%next." concat mark concat " = " concat (loop-next (ty, mark)) concat "
br label %loop." concat mark concat "
done." concat mark concat ":
"

# TOPAL-EXEC-TRAVERSAL-CONTROL-001. Finish exits directly from
# the action block. The ordinary empty edge carries the seed or
# the most recent Continue payload. Neither edge reruns a step.
control-loop is fn ((ty : String, value : String, body : String, data : String, stamp : String), mark : String) -> (String, String, String, String, String)
  result is "%control." concat mark
  exit is result concat ".exit"
  tag is result concat ".tag"
  code is body concat tag concat " = load i64, ptr " concat value concat ", align 8
" concat exit concat " = icmp eq i64 " concat tag concat ", 1
%update." concat mark concat " = call ptr @r(ptr " concat value concat ")
%next." concat mark concat " = " concat (loop-next ("j", mark)) concat "
br i1 " concat exit concat ", label %done." concat mark concat ", label %loop." concat mark concat "
done." concat mark concat ":
" concat result concat " = phi ptr [%acc." concat mark concat ", %loop." concat mark concat "], [%update." concat mark concat ", %each." concat mark concat "]
"
  ("i", result, code, data, stamp)

fold-result is fn ((check : String, ty : String, state-type : String, actual : String)) -> String
  key is ty concat state-type concat actual
  key
    = "ji9" then fold-check (check, "ok", "control")
    otherwise fold-check (actual, state-type, check)

item-type is fn (ty : String) -> String
  ty
    = "s" then "c"
    otherwise element-of ty

# TOPAL-COLLECTION-FOLD-001. A flat pattern projects the current
# product once inside the nonempty branch. The two binders share a
# fresh scope and both projections use the original SSA operands.
loop-binding is fn ((scope : List String, name : String, ty : String, ref : String)) -> List String
  bound is field-scope (scope, name, ty)
  bound prepend ref prepend (key-for ("/operand/" concat name))

project-leaf is fn ((scope : List String, seen : List String, fields : List String, ref : String, machine : String, code : String, valid : String, x : String)) -> (List String, List String, List String, String, String, String, String)
  ty is hd fields
  check is fold-check (parameter-name (seen, x), "ok", fold-check (valid, "field", usable (ty, "comma")))
  next is field-scope (seen, x, ty)
  left is ref concat ".prefix"
  right is ref concat ".field"
  pair is extract-pair (machine, ref, left, right)
  remaining is tl fields
  remaining
    Empty then (loop-binding (scope, x, ty, ref), next, remaining, "", "", code, fold-check (check, "comma", "ok"))
    Entry (one, rest) then (loop-binding (scope, x, ty, right), next, remaining, left, "ptr", code concat pair, check)

project-name is fn ((scope : List String, seen : List String, fields : List String, ref : String, machine : String, code : String, valid : String), x : String) -> (List String, List String, List String, String, String, String, String)
  x
    = "," then (scope, seen, fields, ref, machine, code, fold-check (valid, "comma", "field"))
    otherwise project-leaf (scope, seen, fields, ref, machine, code, valid, x)

# TOPAL-COLLECTION-FOLD-001. A nested group consumes one
# field. Suspend the outer pattern while projecting this group.
# All levels share one name set for duplicate checking.
begin-projection is fn ((scope : List String, seen : List String, fields : List String, ref : String, machine : String, code : String, valid : String, parents : List String)) -> (List String, List String, List String, String, String, String, String, List String)
  inner is row-fields (hd fields, "D")
  check is usable (inner, fold-check (valid, "field", "field"))
  rest is tl fields
  saved is prepend-all (parents prepend "//parent", ordered rest)
  part is ref concat ".field"
  path is ref concat ".prefix"
  next is reversed-fields inner
  load is extract-pair (machine, ref, path, part)
  rest
    Empty then (scope, seen, next, ref, "ptr", code, check, saved prepend "" prepend "ok")
    Entry (one, others) then (scope, seen, next, part, "ptr", code concat load, check, saved prepend path prepend "comma")

end-projection is fn ((scope : List String, seen : List String, code : String, valid : String, parents : List String)) -> (List String, List String, List String, String, String, String, String, List String)
  parts is cut-at (skip-two parents, "//parent")
  checked is usable (hd parents, fold-check (valid, "ok", hd parents))
  (scope, seen, before-tokens parts, second parents, "ptr", code, checked, after-tokens parts)

continue-projection is fn ((scope : List String, seen : List String, fields : List String, ref : String, machine : String, code : String, valid : String), parents : List String) -> (List String, List String, List String, String, String, String, String, List String)
  (scope, seen, fields, ref, machine, code, valid, parents)

projection-step is fn ((scope : List String, seen : List String, fields : List String, ref : String, machine : String, code : String, valid : String, parents : List String), x : String) -> (List String, List String, List String, String, String, String, String, List String)
  x
    = ")" then begin-projection (scope, seen, fields, ref, machine, code, valid, parents)
    = "(" then end-projection (scope, seen, code, valid, parents)
    otherwise ((scope, seen, fields, ref, machine, code, valid) project-name x) continue-projection parents

project-end is fn ((scope : List String, seen : List String, fields : List String, ref : String, machine : String, code : String, valid : String, parents : List String)) -> (List String, List String, String, String)
  (scope, seen, code, fold-check (hd parents, "", valid))

loop-product is fn ((scope : List String, seen : List String, code : String, valid : String, ty : String, ref : String, pattern : List String)) -> (List String, List String, String, String)
  fields is reversed-fields ty
  reversed is ordered (tl pattern)
  start is usable (second fields, fold-check (hd reversed, ")", fold-check (valid, "ok", "field")))
  initial is (scope, seen, fields, ref, carrier ty, code, start, Empty String)
  final is (tl reversed) fold initial { state, x } state projection-step x
  project-end final

loop-group is fn ((scope : List String, seen : List String, code : String, valid : String, ty : String, ref : String, pattern : List String)) -> (List String, List String, String, String)
  x is hd pattern
  check is fold-check (second pattern, "", fold-check (parameter-name (seen, x), "ok", valid))
  x
    = "(" then loop-product (scope, seen, code, valid, ty, ref, pattern)
    otherwise (loop-binding (scope, x, ty, ref), field-scope (seen, x, ty), code, check)

loop-second is fn ((scope : List String, seen : List String, code : String, valid : String), tail : List String) -> (List String, List String, String, String)
  loop-group (scope, seen, code, valid, hd tail, second tail, skip-two tail)

loop-inputs is fn ((scope : List String, seen : List String, code : String, valid : String), frame : List String) -> (String, String, String, String, String)
  mark is hd frame
  ty is second frame
  expected is third frame
  data is hd (more frame)
  step is simple-expr (scope, tl (more frame), code, data, increment mark)
  check is fold-result (valid, ty, expected, expr-type step)
  body is (expr-code step) concat (loop-end (ty, mark, expr-value step, expected))
  check
    = "control" then step control-loop mark
    = "ok" then (expected, "%acc." concat mark, body, expr-data step, expr-stamp step)
    otherwise ("bad", "", "", "", "")

fold-groups is fn (tokens : List String) -> List String
  head is hd tokens
  split is cut-at (tokens, ")")
  second-part is after-tokens split
  first is (before-tokens split)
  head
    = "(" then prepend-all (tl second-part, ((ordered first) prepend ")") prepend (fold-check (hd second-part, ",", "/item")))
    otherwise (skip-two tokens) prepend (fold-check (second tokens, ",", "/item")) prepend head

pattern-fold is fn ((env : List String, stream : String, ty : String, tokens : List String, state-type : String, initial : String, code : String, data : String, mark : String)) -> (String, String, String, String, String)
  parts is cut-at (tokens, "}")
  groups is cut-at (fold-groups (before-tokens parts), "/item")
  prefix is code concat (loop-body (stream, ty, mark, initial, state-type))
  first is loop-group (env, Empty String, prefix, "ok", state-type, "%acc." concat mark, before-tokens groups)
  second-part is (after-tokens groups) prepend ("%item." concat mark) prepend (item-type ty)
  result is (after-tokens parts) prepend data prepend state-type prepend ty prepend mark
  (first loop-second second-part) loop-inputs result

fold-pattern is fn (tokens : List String) -> String
  head is hd tokens
  head
    = "(" then head
    otherwise third tokens

named-fold is fn ((env : List String, stream : String, ty : String, tokens : List String, state-type : String, initial : String, code : String, data : String, mark : String)) -> (String, String, String, String, String)
  acc is hd tokens
  item is third tokens
  rest is more tokens
  a is fold-check (second tokens, ",", id-name acc)
  b is fold-check (hd rest, "}", a)
  local is env prepend state-type prepend (key-for acc)
  names is (Empty String) prepend state-type prepend (key-for acc)
  c is fold-check (vacant (names, item), "ok", b)
  scope is local prepend (item-type ty) prepend (key-for item) prepend mark prepend "//loop"
  prefix is code concat (loop-body (stream, ty, mark, initial, state-type))
  step is simple-expr (scope, tl rest, prefix, data, increment mark)
  valid is fold-result (c, ty, state-type, expr-type step)
  body is (expr-code step) concat (loop-end (ty, mark, expr-value step, state-type))
  valid
    = "control" then step control-loop mark
    = "ok" then (state-type, "%acc." concat mark, body, expr-data step, expr-stamp step)
    otherwise ("bad", "", "", "", "")

# TOPAL-COMPILER-LIST-INT-BOUND-FUNCTIONS-001. The immutable tail
# after the terminator is the exact environment at definition time.
# An application sees the caller only when checking its operands.
result-context is fn ((part : String, before : List String, after : List String), context : String) -> (String, List String, List String)
  context
    = "static" then (part, before, ordered ((ordered after) prepend context prepend (key-for "/context")))
    otherwise (part, before, after)

remember-body is fn ((env : List String, ref : String, tokens : List String)) -> List String
  reversed is ordered tokens
  definition is reversed fold (env prepend "//captured") { state, x } state prepend x
  definition prepend ("//anonymous/" concat ref)

anonymous-record is fn ((env : List String, name : String)) -> (String, List String, List String)
  rest is after-tokens (cut-at (env, "//anonymous/" concat name))
  info is cut-at (rest, "//captured")
  info result-context (find-name (env, "/returned-context/" concat name))

fold-action is fn ((env : List String, stream : String, ty : String, tokens : List String, state-type : String, initial : String, code : String, data : String, mark : String)) -> (String, String, String, String, String)
  kind is fold-pattern tokens
  kind
    = "(" then pattern-fold (env, stream, ty, tokens, state-type, initial, code, data, mark)
    otherwise named-fold (env, stream, ty, tokens, state-type, initial, code, data, mark)

bound-fold is fn ((env : List String, ref : String, tokens : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  reversed is ordered tokens
  name is hd reversed
  info is anonymous-record (env, function-reference (env, name))
  seed is simple-expr (env, ordered (tl reversed), body, globals, stamp)
  check is fold-check (find-name (env, name), "f", expr-type seed)
  valid is usable (expr-value seed, check)
  valid
    = "i" then fold-action (after-tokens info, ref, "j", tl (before-tokens info), "i", expr-value seed, expr-code seed, expr-data seed, expr-stamp seed)
    otherwise ("bad", "", "", "", "")

fold-form is fn ((ty : String, separator : String, valid : String)) -> String
  form is ty concat separator
  form
    = "j{" then "bound"
    otherwise valid

# TOPAL-COLLECTION-FOLD-001. Both a named List and a computed List
# supply one checked operand. The seed follows the receiver's code.
fold-code is fn ((env : List String, ref : String, ty : String, xs : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  parts is cut-at (xs, "{")
  seed is simple-expr (env, before-tokens parts, body, globals, stamp)
  valid is fold-form (ty, split-remaining parts, usable (expr-value seed, "ok"))
  valid
    = "bound" then bound-fold (env, ref, xs, body, globals, stamp)
    = "ok" then fold-action (env, ref, ty, after-tokens parts, expr-type seed, expr-value seed, expr-code seed, expr-data seed, expr-stamp seed)
    otherwise ("bad", "", "", "", "")

list-fold is fn ((env : List String, xs : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  ty is find-name (env, hd xs)
  item is transform-element ty
  item
    = "" then ("bad", "", "", "", "")
    otherwise fold-code (env, local-reference (env, hd xs), ty, skip-two xs, body, globals, stamp)

text-fold is fn ((env : List String, xs : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  rest is more xs
  a is fold-check (hd xs, "(", "ok")
  b is fold-check (hd rest, ")", a)
  valid is fold-check (find-name (env, third xs), "s", fold-check (second rest, "fold", b))
  valid
    = "ok" then fold-code (env, local-reference (env, third xs), "s", skip-two rest, body, globals, stamp)
    otherwise ("bad", "", "", "", "")

# TOPAL-COMPILER-LIST-INT-FUNCTIONS-001. Reuse the fold loop, with
# a private reversed result. The body runs once in forward order.
# For select the predicate controls retention of the original item.
traversal-result is fn (op : String) -> String
  op
    = "map" then "i"
    = "select" then "b"
    otherwise "bad"

traversal-item is fn ((op : String, mark : String, ref : String)) -> String
  tail is ", ptr %acc." concat mark concat ")
"
  op
    = "map" then "call ptr @cons(ptr " concat ref concat tail
    otherwise "call ptr @retain.if(ptr " concat ref concat ", ptr %item." concat mark concat tail

traversal-list is fn ((op : String, receiver : String)) -> String
  op
    = "select" then receiver
    otherwise "j"

traversal-end is fn ((ty : String, ref : String, code : String, data : String, stamp : String, op : String, mark : String, check : String, receiver : String)) -> (String, String, String, String, String)
  valid is usable (ref, fold-check (ty, traversal-result op, check))
  next is "%kept." concat mark
  result is "%ordered." concat mark
  suffix is next concat " = " concat (traversal-item (op, mark, ref)) concat (loop-end (receiver, mark, next, "j"))
  finish is result concat " = call ptr @reverse.into(ptr %acc." concat mark concat ", ptr null)
"
  valid
    = "ok" then (traversal-list (op, receiver), result, code concat suffix concat finish, data, stamp)
    otherwise ("bad", "", "", "", "")

unary-traversal is fn ((env : List String, ref : String, body : String, globals : String, mark : String, op : String, tokens : List String)) -> (String, String, String, String, String)
  item is second tokens
  valid is fold-check (hd tokens, "{", fold-check (third tokens, "}", id-name item))
  scope is env prepend "j" prepend "//unused" prepend "i" prepend (key-for item) prepend mark prepend "//loop"
  prefix is body concat (loop-body (ref, "j", mark, "null", "j"))
  step is simple-expr (scope, more tokens, prefix, globals, increment mark)
  traversal-end (expr-type step, expr-value step, expr-code step, expr-data step, expr-stamp step, op, mark, valid, "j")

# TOPAL-COMPILER-LIST-INT-PAIR-MAP-001. Load the inline fields
# once. Bind their SSA names only in the action and use the ordinary
# immutable Int result builder, even for an empty source.
map-field is fn ((env : List String, name : String, value : String)) -> List String
  env prepend "i" prepend (key-for name) prepend value prepend (key-for ("/local/" concat name))

pair-binders is fn ((tokens : List String, left : String, right : String)) -> String
  middle is more tokens
  a is fold-check (hd tokens, "{", fold-check (second tokens, "(", id-name left))
  b is fold-check (hd middle, ",", fold-check (third middle, ")", id-name right))
  c is fold-check (a, "ok", fold-check (hd (more middle), "}", b))
  left
    = right then "bad"
    otherwise c

pair-traversal is fn ((env : List String, ref : String, body : String, globals : String, mark : String, tokens : List String)) -> (String, String, String, String, String)
  left is third tokens
  right is second (more tokens)
  valid is pair-binders (tokens, left, right)
  a is "%left." concat mark
  b is "%right." concat mark
  scope is (map-field (map-field (env, left, a), right, b)) prepend "//block"
  loop is body concat (loop-body (ref, "F", mark, "null", "j"))
  prefix is loop concat (extract-pair ("{ptr,ptr}", "%item." concat mark, a, b))
  step is simple-expr (scope, tl (more (more tokens)), prefix, globals, increment mark)
  traversal-end (expr-type step, expr-value step, expr-code step, expr-data step, expr-stamp step, "map", mark, valid, "F")

map-action is fn ((env : List String, ref : String, body : String, globals : String, mark : String, op : String, tokens : List String)) -> (String, String, String, String, String)
  op
    = "pair-map" then pair-traversal (env, ref, body, globals, mark, tokens)
    otherwise unary-traversal (env, ref, body, globals, mark, op, tokens)

bound-traversal is fn ((env : List String, name : String, ref : String, body : String, globals : String, stamp : String, op : String)) -> (String, String, String, String, String)
  info is anonymous-record (env, function-reference (env, name))
  map-action (after-tokens info, ref, body, globals, stamp, op, before-tokens info)

apply-traversal is fn ((env : List String, ref : String, body : String, globals : String, stamp : String, op : String, tokens : List String)) -> (String, String, String, String, String)
  name is hd tokens
  bound is fold-check (second tokens, "", find-name (env, name))
  bound
    = "f" then bound-traversal (env, name, ref, body, globals, stamp, op)
    otherwise map-action (env, ref, body, globals, stamp, op, tokens)

# Static index comparisons need only equality against successive
# decimal positions. Advance the lower and upper boundary states
# independently, including when both bounds occur at the same index.
start-index is fn ((digits : String, active : String, inactive : String)) -> String
  natural is natural-digits digits
  natural
    = "yes" then inactive
    otherwise active

index-next is fn ((before : String, position : String, bound : String, reached : String)) -> String
  position
    = bound then reached
    otherwise before

include-index is fn ((before : String, after : String, flags : String)) -> String
  flags
    = "..=" then after
    = ".." then after
    otherwise before

exclude-index is fn ((before : String, after : String, flags : String)) -> String
  flags
    = "..=" then before
    = "<..=" then before
    otherwise after

keep-index is fn ((out : String, symbol : String, accept : String)) -> String
  accept
    = "yesyes" then out concat symbol
    otherwise out

index-letter is fn ((low-end : String, high-end : String, flags : String, lo : String, hi : String, digits : String, out : String), symbol : String) -> (String, String, String, String, String, String, String)
  position is decimal digits
  left is index-next (lo, position, low-end, "yes")
  right is index-next (hi, position, high-end, "no")
  accept is (include-index (lo, left, flags)) concat (exclude-index (hi, right, flags))
  (low-end, high-end, flags, left, right, increment digits, keep-index (out, symbol, accept))

index-byte is fn ((low-end : String, high-end : String, flags : String, lo : String, hi : String, digits : String, out : String), symbol : String) -> (String, String, String, String, String, String, String)
  digits
    = "prefix" then (low-end, high-end, flags, lo, hi, "", out)
    otherwise (low-end, high-end, flags, lo, hi, digits, out) index-letter symbol

index-answer is fn ((low-end : String, high-end : String, flags : String, lo : String, hi : String, digits : String, out : String)) -> List String
  (Empty String) prepend (encode out) prepend q"""q

index-string is fn ((text : String, low-end : String, high-end : String, flags : String)) -> List String
  lo is start-index (low-end, "yes", "no")
  hi is start-index (high-end, "no", "yes")
  initial is (low-end, high-end, flags, lo, hi, "prefix", "")
  final is (unicode-scalar-characters text) fold initial { state, x } state index-byte ("" concat x)
  index-answer final

select-literal is fn ((env : List String, ref : String, body : String, globals : String, stamp : String, tokens : List String)) -> (String, String, String, String, String)
  key is find-name (env, "/closed/" concat ref)
  text is find-name (env, "/literal/" concat key)
  low-end is integer-value (second tokens)
  flags is range-flags (third tokens)
  tail is more tokens
  high-end is integer-value (hd tail)
  a is fold-check (hd tokens, "(", fold-check (second tail, ")", third tail))
  b is fold-check (a, "", usable (low-end, usable (flags, usable (high-end, "ok"))))
  valid is usable (text, b)
  valid
    = "ok" then simple-expr (env, index-string (text, low-end, high-end, third tokens), body, globals, stamp)
    otherwise ("bad", "", "", "", "")

range-index-flag is fn (op : String) -> String
  op
    = "select" then "false"
    otherwise "true"

select-range is fn ((env : List String, ref : String, body : String, globals : String, stamp : String, op : String, tokens : List String)) -> (String, String, String, String, String)
  interval is simple-expr (env, tokens, body, globals, stamp)
  mark is expr-stamp interval
  tmp is "%r" concat mark
  line is tmp concat " = call ptr @range.select(ptr " concat ref concat ", ptr " concat (expr-value interval) concat ", i1 " concat (range-index-flag op) concat ")
"
  ty is expr-type interval
  ty
    = "7" then ("j", tmp, (expr-code interval) concat line, expr-data interval, increment mark)
    otherwise ("bad", "", "", "", "")

selection-head is fn (first : String) -> String
  first
    = "(" then "interval"
    otherwise "select"

selection-kind is fn ((first : String, kind : String)) -> String
  kind
    = "7" then "interval"
    otherwise selection-head first

selection-mode is fn ((env : List String, first : String, kind : String, op : String)) -> String
  key is kind concat op
  input is find-name (env, first)
  key
    = "sselect-index" then "static"
    = "jselect-index" then "interval"
    = "jselect" then selection-kind (first, input)
    otherwise op

# TOPAL-COLLECTION-SELECT-001. Project the pattern in the loop
# and keep the original immutable entry whenever the predicate holds.
row-predicate is fn ((scope : List String, seen : List String, code : String, valid : String), frame : List String) -> (String, String, String, String, String)
  mark is hd frame
  step is simple-expr (scope, more frame, code, third frame, increment mark)
  traversal-end (expr-type step, expr-value step, expr-code step, expr-data step, expr-stamp step, "select", mark, valid, second frame)

row-selection is fn ((env : List String, kind : String, ref : String, body : String, globals : String, mark : String, tokens : List String)) -> (String, String, String, String, String)
  parts is cut-at (tl tokens, "}")
  prefix is body concat (loop-body (ref, kind, mark, "null", kind))
  valid is fold-check (hd tokens, "{", fold-check (split-remaining parts, "", "ok"))
  bind is loop-group (env, Empty String, prefix, valid, element-of kind, "%item." concat mark, before-tokens parts)
  frame is (after-tokens parts) prepend globals prepend kind prepend mark
  bind row-predicate frame

# TOPAL-LIST-BOUNDARY-CHECK-001. Reduce a checked interval to
# [start, stop). Compare decimal digits before using i64 offsets.
position-after is fn (n : String) -> String
  decimal (increment (reverse-text n))

within-list is fn ((a : String, b : String, size : String)) -> String
  bounds is fold-check (a magnitude-bound b, "before", b magnitude-bound size)
  valid is usable (size, usable (a, usable (b, bounds)))
  valid
    = "before" then "ok"
    otherwise "bad"

checked-segment is fn ((source : String, size : String, a : String, b : String, extra : String, ty : String, code : String, data : String, mark : String, check : String)) -> (String, String, String, String, String)
  valid is fold-check (check, "ok", within-list (a, b, size))
  tmp is "%r" concat mark
  pair is tmp concat ".parts"
  call is " = call {ptr,ptr} @segment(ptr " concat source concat ", i64 " concat a concat ", i64 " concat b concat ", ptr " concat extra
  left is code concat pair concat call concat ", i1 false)
" concat tmp concat " = extractvalue {ptr,ptr} " concat pair concat ", 0
"
  both is code concat tmp concat call concat ", i1 true)
"
  kind is usable (extra, fold-check (valid, "ok", ty))
  kind
    = "jj" then (ty, tmp, both, data, increment mark)
    = "j" then (ty, tmp, left, data, increment mark)
    otherwise ("bad", "", "", "", "")

# Inserting an Int and inserting a singleton List share the same
# operation after evaluating the operand once.
insert-segment is fn ((kind : String, value : String, body : String, globals : String, stamp : String), context : List String) -> (String, String, String, String, String)
  source is hd context
  size is second context
  n is third context
  valid is usable (value, fold-check (natural-digits n, "yes", "ok"))
  tmp is "%r" concat stamp
  line is body concat tmp concat " = call ptr @cons(ptr " concat value concat ", ptr null)
"
  kind
    = "i" then checked-segment (source, size, n, n, tmp, "j", line, globals, increment stamp, valid)
    = "j" then checked-segment (source, size, n, n, value, "j", body, globals, stamp, valid)
    otherwise ("bad", "", "", "", "")

range-start is fn (op : String, n : String) -> String
  op
    = "<.." then position-after n
    = "<..=" then position-after n
    otherwise n

range-stop is fn (op : String, n : String) -> String
  op
    = "..=" then position-after n
    = "<..=" then position-after n
    otherwise n

delete-region is fn ((ref : String, size : String, body : String, globals : String, stamp : String, xs : List String)) -> (String, String, String, String, String)
  tail is more xs
  op is third xs
  a is integer-value (second xs)
  b is integer-value (hd tail)
  digits is fold-check (natural-digits a, "yes", fold-check (natural-digits b, "yes", "ok"))
  valid is fold-check (hd xs, "(", fold-check (second tail, ")", fold-check (third tail, "", digits)))
  checked-segment (ref, size, op range-start a, op range-stop b, "null", "j", body, globals, stamp, usable (range-flags op, valid))

list-segment is fn ((env : List String, ref : String, body : String, globals : String, stamp : String, op : String, xs : List String)) -> (String, String, String, String, String)
  size is find-name (env, "/extent/" concat ref)
  n is integer-value (hd xs)
  valid is fold-check (second xs, "", fold-check (natural-digits n, "yes", "ok"))
  op
    = "insert-at" then (simple-expr (env, tl xs, body, globals, stamp)) insert-segment ((Empty String) prepend n prepend size prepend ref)
    = "take" then checked-segment (ref, size, n, size, "null", "j", body, globals, stamp, valid)
    = "drop" then checked-segment (ref, size, "0", n, "null", "j", body, globals, stamp, valid)
    = "remove" then checked-segment (ref, size, n, position-after n, "null", "j", body, globals, stamp, valid)
    = "split-at" then checked-segment (ref, size, n, n, "null", "jj", body, globals, stamp, valid)
    = "remove-indexes" then delete-region (ref, size, body, globals, stamp, xs)
    otherwise ("bad", "", "", "", "")

zip-policy is fn (op : String) -> String
  op
    = "zip-shortest" then "0"
    = "zip-exact" then "1"
    = "zip-longest" then "2"
    otherwise ""

zip-lists is fn ((ty : String, value : String, code : String, data : String, stamp : String), context : List String) -> (String, String, String, String, String)
  policy is hd context
  source is second context
  tmp is "%r" concat stamp
  line is tmp concat " = call ptr @zip(ptr "
  a is extract-pair ("{ptr,ptr}", source, tmp concat ".x", tmp concat ".a")
  b is extract-pair ("{ptr,ptr}", value, tmp concat ".y", tmp concat ".b")
  longest is code concat a concat b concat line concat tmp concat ".x, ptr " concat tmp concat ".y, ptr " concat tmp concat ".a, ptr " concat tmp concat ".b, i8 2, i64 0, i64 0)
"
  usual is code concat line concat source concat ", ptr " concat value concat ", ptr null, ptr null, i8 " concat policy concat ", i64 " concat (hd (more context)) concat ", i64 " concat (second (more context)) concat ")
"
  kind is usable (value, fold-check (ty, third context, policy concat ty))
  kind
    = "2ji" then ("F", tmp, longest, data, increment stamp)
    = "0j" then ("F", tmp, usual, data, increment stamp)
    = "1j" then ("_XZ_", tmp, usual, data, increment stamp)
    otherwise ("bad", "", "", "", "")

# Predicates run inside the loop. A private exact counter gives
# remove-indexes its own zero-based binder independent of the value.
removal-input is fn (op : String, mark : String) -> String
  op
    = "remove-indexes" then "%position." concat mark
    otherwise "%item." concat mark

removal-prefix is fn ((op : String, begin : String, stream : String, step : String)) -> String
  op
    = "remove-indexes" then begin concat stream concat step
    otherwise stream

remove-predicate is fn ((env : List String, ref : String, body : String, globals : String, mark : String, op : String, tokens : List String)) -> (String, String, String, String, String)
  name is second tokens
  valid is fold-check (hd tokens, "{", fold-check (third tokens, "}", id-name name))
  scope is (map-field (env, name, op removal-input mark)) prepend "//block"
  stream is loop-body (ref, "j", mark, "null", "j")
  i is "%ordinal." concat mark
  index is "%position." concat mark
  cell is "%counter." concat mark
  begin is cell concat " = alloca i64
store i64 0, ptr " concat cell concat "
"
  step is i concat " = load i64, ptr " concat cell concat "
" concat index concat " = call ptr @decimal(i64 " concat i concat ")
" concat i concat ".next = add i64 " concat i concat ", 1
store i64 " concat i concat ".next, ptr " concat cell concat "
"
  prefix is body concat (removal-prefix (op, begin, stream, step))
  predicate is simple-expr (scope, more tokens, prefix, globals, increment mark)
  test is "%remove." concat mark
  keep is "%retain." concat mark
  code is (expr-code predicate) concat test concat " = icmp eq ptr " concat (expr-value predicate) concat ", null
" concat keep concat " = select i1 " concat test concat ", ptr @truth, ptr null
"
  traversal-end (expr-type predicate, keep, code, expr-data predicate, expr-stamp predicate, "select", mark, valid, "j")

removal-or-segment is fn ((env : List String, ref : String, body : String, globals : String, stamp : String, op : String, tokens : List String, action : String)) -> (String, String, String, String, String)
  action
    = "remove-indexes" then remove-predicate (env, ref, body, globals, stamp, op, tokens)
    = "remove-values" then remove-predicate (env, ref, body, globals, stamp, op, tokens)
    otherwise list-segment (env, ref, body, globals, stamp, op, tokens)

exact-pairs is fn ((env : List String, kind : String, ref : String, body : String, globals : String, stamp : String, tokens : List String)) -> (String, String, String, String, String)
  site is (Empty String) prepend (third tokens) prepend (second tokens)
  marker is hd tokens
  marker
    = "/zip" then (simple-expr (env, more tokens, body, globals, stamp)) zip-lists (site prepend kind prepend ref prepend "1")
    otherwise ("bad", "", "", "", "")

ordered-list-op is fn ((env : List String, kind : String, ref : String, body : String, globals : String, stamp : String, op : String, tokens : List String)) -> (String, String, String, String, String)
  policy is zip-policy op
  mode is fold-check (hd tokens, "{", op)
  policy
    = "" then removal-or-segment (env, ref, body, globals, stamp, op, tokens, mode)
    = "1" then exact-pairs (env, kind, ref, body, globals, stamp, tokens)
    otherwise (simple-expr (env, tokens, body, globals, stamp)) zip-lists ((Empty String) prepend "0" prepend "0" prepend kind prepend ref prepend policy)

# TOPAL-COLLECTION-FOREACH-001. A discarded expression still
# executes in the item block and has no result outside that block.
action-value is fn ((ty : String, value : String, body : String, globals : String, stamp : String), context : List String) -> (String, String, String, String, String)
  valid is usable (value, fold-check (second context, "ok", third context))
  end is loop-end ("j", hd context, "@unit", "u")
  valid
    = "bad" then ("bad", "", "", "", "")
    = "discard" then ("u", "@unit", body concat end, globals, stamp)
    = ty then ("u", "@unit", body concat end, globals, stamp)
    otherwise ("bad", "", "", "", "")

list-action is fn ((env : List String, ref : String, body : String, globals : String, mark : String, tokens : List String)) -> (String, String, String, String, String)
  item is second tokens
  valid is fold-check (hd tokens, "{", fold-check (third tokens, "}", id-name item))
  scope is (map-field (env, item, "%item." concat mark)) prepend "//block"
  code is body concat (loop-body (ref, "j", mark, "@unit", "u"))
  tail is more tokens
  form is fold-check (hd tail, "  ", fold-check (second tail, "_", third tail))
  frame is (Empty String) prepend "discard" prepend valid prepend mark
  form
    = "is" then (simple-expr (scope, more tail, code, globals, increment mark)) action-value frame
    otherwise (simple-expr (scope, tail, code, globals, increment mark)) action-value ((Empty String) prepend "u" prepend valid prepend mark)

traverse is fn ((env : List String, kind : String, ref : String, body : String, globals : String, stamp : String, op : String, tokens : List String)) -> (String, String, String, String, String)
  mode is selection-mode (env, hd tokens, kind, op)
  mode
    = "row-select" then row-selection (env, kind, ref, body, globals, stamp, tokens)
    = "static" then select-literal (env, ref, body, globals, stamp, tokens)
    = "interval" then select-range (env, ref, body, globals, stamp, op, tokens)
    = "fold" then fold-code (env, ref, kind, tokens, body, globals, stamp)
    = "map" then apply-traversal (env, ref, body, globals, stamp, op, tokens)
    = "pair-map" then apply-traversal (env, ref, body, globals, stamp, op, tokens)
    = "select" then apply-traversal (env, ref, body, globals, stamp, op, tokens)
    = "foreach" then list-action (env, ref, body, globals, stamp, tokens)
    otherwise ordered-list-op (env, kind, ref, body, globals, stamp, op, tokens)

# Inside a product or parenthesized call, consume the whole anonymous
# body up to its enclosing delimiter. Keep pattern commas and inner
# calls in that body. Resume the ordinary operand parser at the delimiter.
resume-expression is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String, String, List String, List String)
  nil is Empty String
  (env, stack, kind, value, body, globals, stamp, "", nil, nil)

traversal-value is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String, pending : List String, closers : List String)) -> (List String, List String, String, String, String, String, String)
  answer is traverse (env, kind, value, body, globals, stamp, op, ordered pending)
  ref is expr-value answer
  ref
    = "" then bad-expr env
    otherwise accept-value (env, stack, expr-type answer, ref, expr-code answer, expr-data answer, expr-stamp answer)

sequence-name is fn (x : String) -> String
  x
    = "insert-at" then x
    = "take" then x
    = "drop" then x
    = "remove" then x
    = "split-at" then x
    = "remove-values" then x
    = "remove-indexes" then x
    = "zip-exact" then x
    = "zip-shortest" then x
    = "zip-longest" then x
    = "foreach" then x
    otherwise ""

traversal-op is fn (x : String) -> String
  x
    = "map" then x
    = "select" then x
    = "select-index" then x
    = "fold" then x
    otherwise sequence-name x

unbound-op is fn ((env : List String, x : String)) -> String
  bound is find-name (env, x)
  bound
    = "" then traversal-op x
    otherwise ""

list-traversal is fn ((env : List String, kind : String, x : String)) -> String
  item is transform-element kind
  item
    = "" then ""
    otherwise unbound-op (env, x)

pair-operation is fn (op : String) -> String
  op
    = "map" then "pair-map"
    otherwise ""

string-traversal is fn ((env : List String, x : String)) -> String
  x
    = "select-index" then unbound-op (env, x)
    otherwise ""

row-traversal is fn ((env : List String, kind : String, x : String)) -> String
  op is unbound-op (env, x)
  item is row-fields (kind, "R")
  check is usable (item, op)
  check
    = "select" then "row-select"
    otherwise ""

possible-row-selection is fn ((env : List String, kind : String, x : String)) -> String
  x
    = "select" then row-traversal (env, kind, x)
    otherwise ""

exact-zip is fn ((env : List String, x : String)) -> String
  x
    = "zip-longest" then unbound-op (env, x)
    otherwise ""

int-traversal is fn ((env : List String, kind : String, x : String)) -> String
  kind
    = "s" then string-traversal (env, x)
    = "ji" then exact-zip (env, x)
    = "j" then unbound-op (env, x)
    = "F" then pair-operation (unbound-op (env, x))
    otherwise possible-row-selection (env, kind, x)

traversal-start is fn ((env : List String, kind : String, x : String)) -> String
  x
    = "fold" then list-traversal (env, kind, x)
    otherwise int-traversal (env, kind, x)

traversal-stack is fn ((closers : List String, x : String)) -> List String
  x
    = "(" then closers prepend ")"
    = "{" then closers prepend "}"
    = ")" then tl closers
    = "}" then tl closers
    otherwise closers

traversal-delimiter is fn ((closers : List String, x : String)) -> String
  closer is hd closers
  closer
    = "" then x
    otherwise ""

scan-traversal is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String, pending : List String, closers : List String, x : String)) -> (List String, List String, String, String, String, String, String, String, List String, List String)
  delimiter is traversal-delimiter (closers, x)
  delimiter
    = "," then resume-expression ((traversal-value (env, stack, kind, value, body, globals, stamp, op, pending, closers)) expression-step x)
    = ")" then resume-expression ((traversal-value (env, stack, kind, value, body, globals, stamp, op, pending, closers)) expression-step x)
    otherwise (env, stack, kind, value, body, globals, stamp, op, pending prepend x, traversal-stack (closers, x))

insert-capture is fn ((out : List String, name : String), x : String) -> (List String, String)
  order is name-order (name, x)
  order
    = "before" then (out prepend name, x)
    otherwise (out prepend x, name)

sorted-captures is fn ((out : List String, name : String)) -> List String
  ordered (out prepend name)

add-capture is fn ((names : List String, name : String)) -> List String
  initial is (Empty String, name)
  final is names fold initial { state, x } state insert-capture x
  sorted-captures final

include-capture is fn ((env : List String, seen : List String, names : List String, unique : String, x : String)) -> (List String, List String, List String)
  unique
    = "yes" then (env, seen prepend "seen" prepend (key-for x), add-capture (names, x))
    otherwise (env, seen, names)

capture-name is fn ((env : List String, seen : List String, names : List String), x : String) -> (List String, List String, List String)
  ty is find-name (env, x)
  unique is fold-check (find-name (seen, x), "", "yes")
  ty
    = "" then (env, seen, names)
    = "label" then (env, seen, names)
    = "constructor" then (env, seen, names)
    = "packaged" then (env, seen, names)
    = "record-function" then (env, seen, names)
    = "type-object" then (env, seen, names)
    = "variant" then (env, seen, names)
    = "function" then (env, seen, names)
    otherwise include-capture (env, seen, names, unique, x)

append-capture is fn ((env : List String, args : String, operand : String)) -> (List String, String)
  args
    = "unsupported" then (env, args)
    otherwise (env, args concat ", " concat operand)

capture-argument is fn ((env : List String, args : String), x : String) -> (List String, String)
  ty is find-name (env, x)
  operand is typed-operand (ty, "%x." concat x)
  ty
    = "record" then (env, "unsupported")
    = "f" then (env, "unsupported")
    otherwise append-capture (env, args, operand)

argument-text is fn ((env : List String, args : String)) -> String
  args

capture-arguments is fn ((env : List String, seen : List String, names : List String)) -> String
  initial is (env, "")
  final is names fold initial { state, x } state capture-argument x
  argument-text final

# TOPAL-COMPILER-ANONYMOUS-PRODUCT-001. Count source parameters
# separately from their leaves. A mixed application has an implicit
# outer pair, giving it the same preorder as the operand's type.
pattern-node is fn ((stack : List String, names : List String, phase : String, token : String)) -> (List String, List String, String)
  valid is parameter-name (Empty String, token)
  next is fold-check (valid, "ok", phase)
  token
    = "(" then (stack prepend phase, names prepend "Q", "left")
    otherwise (stack, names prepend token, next)

pattern-token is fn ((stack : List String, names : List String, phase : String), token : String) -> (List String, List String, String)
  phase
    = "first" then pattern-node (stack, names, "one", token)
    = "one" then (stack, names, fold-check (token, ",", "last"))
    = "last" then pattern-node (stack, names, "two", token)
    = "left" then pattern-node (stack, names, "comma", token)
    = "comma" then (stack, names, fold-check (token, ",", "right"))
    = "right" then pattern-node (stack, names, "close", token)
    = "close" then (tl stack, names, fold-check (token, ")", hd stack))
    otherwise (stack, names, "bad")

pattern-end is fn ((stack : List String, names : List String, phase : String)) -> List String
  phase
    = "one" then (ordered names) prepend "1"
    = "two" then (ordered names) prepend "Q" prepend "2"
    otherwise (Empty String) prepend "bad"

pattern-info is fn (pattern : List String) -> List String
  nil is Empty String
  initial is (nil, nil, "first")
  final is pattern fold initial { state, x } state pattern-token x
  pattern-end final

pattern-name is fn ((env : List String, name : String, ty : String)) -> List String
  name
    = "Q" then env
    otherwise field-scope (env, name, ty)

pattern-scope is fn ((env : List String, names : List String, ty : String)) -> List String
  names fold env { scope, name } pattern-name (scope, name, ty)

hidden-arguments is fn ((env : List String, pattern : List String, tokens : List String)) -> String
  nil is Empty String
  bound is pattern-scope (nil, tl (pattern-info pattern), "bound")
  initial is (env, bound, nil)
  final is tokens fold initial { state, x } state capture-name x
  capture-arguments final

symbolic-right is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String), right : String) -> (List String, List String, String, String, String, String, String)
  frame is hd stack
  frame
    = "integer" then accept-value (env, stack, "i", right, body, globals, stamp)
    = "bounds" then accept-value (env, stack, third stack, right, body, globals, stamp)
    = "=" then accept-value (env, stack, second stack, right, body, globals, stamp)
    = "!=" then accept-value (env, stack, second stack, right, body, globals, stamp)
    otherwise bad-expr env

apply-integral is fn ((env : List String, stack : List String, right : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  op is find-name (env, "/operation/" concat (third stack))
  prior is after-value (env, more stack, "i", second stack, body, globals, stamp, op)
  prior symbolic-right right

apply-symbol-pair is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String)) -> (List String, List String, String, String, String, String, String)
  fields is raw-fields kind
  ty is hd fields
  valid is fold-check (third fields, "", fold-check (second fields, ty, product-kind (env, ty)))
  left is "%left." concat stamp
  right is "%right." concat stamp
  code is body concat (extract-pair (carrier kind, value, left, right))
  prior is after-value (env, skip-two stack, ty, left, code, globals, stamp, op)
  valid
    = "ok" then prior symbolic-right right
    otherwise bad-expr env

apply-symbol is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String)) -> (List String, List String, String, String, String, String, String)
  unary is fold-check (kind, "i", op)
  unary
    = "-" then call-arg (env, skip-two stack, kind, value, body, globals, stamp, "i", "i", ".int.opposite")
    otherwise apply-symbol-pair (env, stack, kind, value, body, globals, stamp, op)

symbol-application is fn ((ty : String, value : String, code : String, data : String, stamp : String), context : List String) -> (String, String, String, String, String)
  valid is usable (value, hd context)
  valid
    = "bad" then ("bad", "", "", "", "")
    otherwise end-expr (apply-symbol (tl context, Empty String, ty, value, code, data, stamp, valid))

guarded-expression is fn ((local : List String, tokens : List String, guards : String, globals : String)) -> (String, String, String, String, String)
  op is find-name (local, "/guarded/" concat (hd tokens))
  op
    = "" then simple-expr (local, tokens, guards, globals, "0")
    otherwise (simple-expr (local, tl tokens, guards, globals, "0")) symbol-application (local prepend op)

# TOPAL-COMPILER-ANONYMOUS-DIRECT-001. Each use gets an exact
# private signature. The explicit operand has already run, so projection
# and capture passing cannot repeat a call or change evaluation order.
specialized-body is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, symbol : String, params : String, args : String, tokens : List String, scope : List String)) -> (List String, List String, String, String, String, String, String)
  local is scope prepend symbol prepend (key-for "/function")
  guards is find-name (scope, "/pattern-guards")
  result is guarded-expression (local, tokens, guards, globals)
  ty is expr-type result
  tmp is "%r" concat stamp
  signature is (carrier ty) concat " @anon." concat symbol concat "("
  definition is "define internal fastcc " concat signature concat params concat ") {
" concat (expr-code result) concat "ret " concat (typed-operand (ty, expr-value result)) concat "
}
"
  call is tmp concat " = call fastcc " concat signature concat args concat ")
"
  valid is usable (expr-value result, ty)
  valid
    = "bad" then bad-expr env
    = "f" then bad-expr env
    otherwise accept-value (env, skip-two stack, ty, tmp, body concat call, (expr-data result) concat definition, increment stamp)

pattern-param is fn ((name : String, mark : String)) -> String
  name
    = "_" then "%drop." concat mark
    otherwise "%x." concat name

# A nested pair consumes one slot in the containing product.
# Restore its standalone classifier when binding the pattern.
bound-member is fn (ty : String) -> String
  ty
    = "Qii" then "ii"
    = "Qis" then "is"
    = "Qsi" then "si"
    = "Qss" then "ss"
    otherwise ty

bound-shape is fn ((env : List String, ty : String)) -> String
  item is bound-member ty
  item
    = ty then product-kind (env, ty)
    otherwise "ok"

specialized-pair is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, symbol : String, outer : List String, pattern : List String, tokens : List String, hidden : String, actual : String)) -> (List String, List String, String, String, String, String, String)
  fields is reversed-fields kind
  a is second fields
  b is hd fields
  left is "%left." concat stamp
  right is "%right." concat stamp
  machine is carrier kind
  code is body concat (extract-pair (machine, value, left, right))
  args is (project-inputs (fields, left, right)) concat actual
  params is (project-inputs (fields, pattern-param (hd pattern, "a"), pattern-param (third pattern, "b"))) concat hidden
  scope is field-scope (field-scope (outer, hd pattern, bound-member a), third pattern, bound-member b)
  pair is fold-check (third fields, "", fold-check (bound-shape (env, a), "ok", bound-shape (env, b)))
  pair
    = "ok" then specialized-body (env, stack, kind, value, code, globals, stamp, symbol, params, args, tokens, scope)
    otherwise bad-expr env

# TOPAL-COMPILER-ANONYMOUS-NESTED-PATTERN-001. Match every node
# before checking the body. Project from the single evaluated operand
# in lexical order, ahead of the immutable capture parameters.
pattern-shape is fn (prior : String, token : String) -> String
  token
    = "Q" then prior concat "Q"
    otherwise prior concat "x"

# TOPAL-COMPILER-ANONYMOUS-REPEATED-AGGREGATE-001. A repeated
# whole-pair binder consumes one projection and one argument per
# occurrence. An explicit subpattern still consumes individual leaves.
whole-pair-types is fn ((kind : String, names : List String, expected : String)) -> List String
  fields is reversed-fields kind
  ty is hd fields
  whole is bound-member ty
  shape is fold-check (expected, "Qxx", fold-check (second names, third names, "ok"))
  valid is fold-check (third fields, "", fold-check (second fields, ty, shape))
  key is fold-check (valid, "ok", whole)
  key
    = ty then Empty String
    = "bad" then Empty String
    otherwise (Empty String) prepend "Q" prepend whole prepend whole

pattern-types is fn ((kind : String, names : List String)) -> List String
  tree is pair-member-code kind
  fields is raw-fields tree
  expected is names fold "" { prior, name } prior pattern-shape name
  actual is (ordered fields) fold "" { prior, token } prior pattern-shape token
  valid is fold-check (actual, expected, tree)
  valid
    = "bad" then whole-pair-types (kind, names, expected)
    otherwise fields

# TOPAL-COMPILER-ANONYMOUS-REPEATED-PATTERN-001. A later
# occurrence gets a machine argument but never a new source binding.
# Admitted scalar leaves have exact representations. No source
# overload or conversion participates in this identity check.
identity-guard is fn ((scope : List String, test : String, mark : String)) -> List String
  prior is find-name (scope, "/pattern-guards")
  next is prior concat "%identical." concat mark concat " = " concat test concat "
br i1 %identical." concat mark concat ", label %matched." concat mark concat ", label %mismatch." concat mark concat "
mismatch." concat mark concat ":
call void @pattern_error(ptr @pattern.message)
unreachable
matched." concat mark concat ":
"
  scope prepend next prepend (key-for "/pattern-guards")

guard-operand is fn ((scope : List String, name : String, ty : String, mark : String)) -> List String
  left is "%x." concat name
  right is "%again." concat mark
  shape is product-shape ty
  comparison is compare-operands (scope, mark, ty, left, right)
  prior is find-name (scope, "/pattern-guards")
  checked is scope prepend (prior concat comparison concat "
") prepend (key-for "/pattern-guards")
  shape
    = "sum" then identity-guard (checked, "freeze i1 %same." concat mark, mark)
    = "{ptr,ptr}" then identity-guard (checked, "freeze i1 %same." concat mark, mark)
    otherwise identity-guard (scope, equality-test (ty, left, right), mark)

pattern-bind is fn ((scope : List String, name : String, ty : String, mark : String, prior : String)) -> List String
  first is field-scope (scope, name, ty)
  prior
    = "" then field-scope (first, "/pattern/" concat name, ty)
    = ty then guard-operand (scope, name, ty, mark)
    otherwise scope prepend "bad" prepend (key-for "/pattern-error")

pattern-prior is fn ((scope : List String, name : String)) -> String
  name
    = "_" then ""
    otherwise find-name (scope, "/pattern/" concat name)

pattern-input is fn ((name : String, mark : String, prior : String)) -> String
  prior
    = "" then pattern-param (name, mark)
    otherwise "%again." concat mark

pattern-project is fn ((scope : List String, names : List String, paths : List String, operand : String, code : String, params : String, args : String, mark : String), ty : String) -> (List String, List String, List String, String, String, String, String, String)
  name is hd names
  tmp is "%field." concat mark
  project is tmp concat " = extractvalue " concat operand concat (hd paths) concat "
"
  prior is pattern-prior (scope, name)
  param is typed-operand (ty, pattern-input (name, mark, prior))
  ty
    = "Q" then (scope, tl names, tl paths, operand, code, params, args, mark)
    otherwise (pattern-bind (scope, name, ty, mark, prior), tl names, tl paths, operand, code concat project, pattern-append (params, param), pattern-append (args, typed-operand (ty, tmp)), mark concat "p")

pattern-bindings is fn ((scope : List String, names : List String, paths : List String, operand : String, code : String, params : String, args : String, mark : String)) -> List String
  scope prepend args prepend params prepend code

# A binder can receive an entire inner product. Keep repeated
# binders and explicit nested patterns on the guarded tree path.
pair-pattern is fn (xs : List String) -> String
  inner is tl xs
  last is more inner
  shape is fold-check (hd xs, "(", fold-check (second inner, ",", fold-check (hd last, ")", hd (tl last))))
  left is hd inner
  right is third inner
  left
    = right then "tree"
    otherwise shape

specialized-tree is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, symbol : String, outer : List String, pattern : List String, tokens : List String, hidden : String, actual : String)) -> (List String, List String, String, String, String, String, String)
  names is tl (pattern-info pattern)
  fields is pattern-types (kind, names)
  initial is (outer, names, ordered (tree-paths fields), typed-operand (kind, value), body, "", "", stamp)
  final is (ordered fields) fold initial { state, ty } state pattern-project ty
  bindings is pattern-bindings final
  params is fold-check (find-name (more bindings, "/pattern-error"), "", second bindings)
  params
    = "bad" then bad-expr env
    = "" then bad-expr env
    otherwise specialized-body (env, stack, kind, value, hd bindings, globals, stamp, symbol, params concat hidden, (third bindings) concat actual, tokens, more bindings)

specialized-pattern is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, symbol : String, outer : List String, pattern : List String, tokens : List String, hidden : String, actual : String)) -> (List String, List String, String, String, String, String, String)
  shape is pair-pattern pattern
  shape
    = "" then specialized-pair (env, stack, kind, value, body, globals, stamp, symbol, outer, tl pattern, tokens, hidden, actual)
    otherwise specialized-tree (env, stack, kind, value, body, globals, stamp, symbol, outer, pattern, tokens, hidden, actual)

parameter-form is fn (pattern : List String) -> String
  first is hd pattern
  next is third pattern
  next
    = first then "pattern"
    otherwise second pattern

pattern-form is fn (prior : String, token : String) -> String
  token
    = "(" then "pattern"
    otherwise prior

checked-shape is fn ((hidden : String, shape : String)) -> String
  hidden
    = "unsupported" then hidden
    otherwise shape

# A compiler-created %held.<stamp>.<symbol> has the same body as
# @returned.<symbol>. Only the operand belongs to this invocation.
# Source names occupy a separate namespace and cannot supply this key.
held-stamp is fn (ch : String) -> (String, String)
  ch
    = "." then ("name", "")
    otherwise ("%held.", "")

held-letter is fn ((phase : String, name : String), ch : String) -> (String, String)
  next is phase concat ch
  phase
    = "name" then (phase, name concat ch)
    = "%held." then held-stamp ch
    otherwise (next, name)

held-source is fn ((phase : String, name : String), original : String) -> String
  phase
    = "name" then "@returned." concat name
    otherwise original

body-source is fn (ref : String) -> String
  final is (unicode-scalar-characters ref) fold ("", "") { state, ch } state held-letter ("" concat ch)
  final held-source ref

returned-scope is fn ((outer : List String, env : List String, source : String, ty : String, extra : String)) -> List String
  first is field-scope (outer, find-name (env, "/capture-name/" concat source), ty)
  shape is ty concat extra
  shape
    = "" then outer
    = ty then first
    otherwise field-scope (first, find-name (env, "/second-name/" concat source), extra)

extra-operand is fn ((ty : String, value : String)) -> String
  ty
    = "" then ""
    otherwise ", " concat (typed-operand (ty, value))

capture-operand is fn ((ref : String, ty : String, extra : String, hidden : String)) -> String
  ty
    = "" then hidden
    otherwise (extra-operand (ty, ref concat ".data")) concat (extra-operand (extra, ref concat ".next"))

apply-anonymous is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  ref is second stack
  source is body-source ref
  ty is find-name (env, "/capture-type/" concat source)
  info is anonymous-record (env, source)
  extra is find-name (env, "/second-type/" concat source)
  outer is returned-scope (after-tokens info, env, source, ty, extra)
  parts is cut-at (tl (before-tokens info), "}")
  pattern is before-tokens parts
  tokens is after-tokens parts
  hidden is hidden-arguments (outer, pattern, tokens)
  actual is capture-operand (ref, ty, extra, hidden)
  symbol is constant-name (env, "call.", stamp)
  params is (typed-operand (kind, pattern-param (hd pattern, "a"))) concat hidden
  args is (typed-operand (kind, value)) concat actual
  scope is field-scope (outer, hd pattern, kind)
  form is pattern fold (parameter-form pattern) { prior, token } prior pattern-form token
  shape is checked-shape (hidden, form)
  shape
    = "unsupported" then bad-expr env
    = "pattern" then specialized-pattern (env, stack, kind, value, body, globals, stamp, symbol, outer, pattern, tokens, hidden, actual)
    = "," then specialized-pair (env, stack, kind, value, body, globals, stamp, symbol, outer, pattern, tokens, hidden, actual)
    otherwise specialized-body (env, stack, kind, value, body, globals, stamp, symbol, params, args, tokens, scope)

# TOPAL-COMPILER-NAMED-FUNCTION-VALUE-001. The retained root name
# selects the original declaration set, including static overloads.
apply-declaration is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, name : String)) -> (List String, List String, String, String, String, String, String)
  inputs is find-name (env, name concat "/first")
  valid is fold-check (kind, "u", inputs)
  valid
    = "nullary." then prefix-call (env, skip-two stack, body, globals, stamp, name, "nullary", "@unit")
    otherwise prefix-call (env, skip-two stack, body, globals, stamp, name, kind, value)

apply-retained is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, name : String)) -> (List String, List String, String, String, String, String, String)
  op is symbolic-operation name
  op
    = "" then apply-declaration (env, stack, kind, value, body, globals, stamp, name)
    otherwise apply-symbol (env, stack, kind, value, body, globals, stamp, op)

apply-function is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  name is find-name (env, "/operation/" concat (second stack))
  name
    = "" then apply-anonymous (env, stack, kind, value, body, globals, stamp)
    otherwise apply-retained (env, stack, kind, value, body, globals, stamp, name)

# Resolve the input against the caller's visible declarations. The
# observation table alone never makes a forward or shadowed name valid.
argument-identity is fn ((env : List String, x : String)) -> String
  ty is find-name (env, x)
  ty
    = "function" then x
    = "f" then find-name (env, "/operation/" concat (function-reference (env, x)))
    otherwise symbolic-operation x

forward-identity is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, tag : String, symbol : String, display : String)) -> (List String, List String, String, String, String, String, String)
  code is body concat "%tag." concat stamp concat " = call fastcc i32 @" concat symbol concat "(i32 " concat tag concat ")
"
  definition is "define internal fastcc i32 @" concat symbol concat "(i32 %operation) {
ret i32 %operation
}
"
  accept-value (env, more stack, "f", display, code, globals concat definition, increment stamp)

parameter-result is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String), expected : String) -> (String, String, String, String, String)
  valid is fold-check (kind, expected, usable (value, "ok"))
  valid
    = "ok" then (kind, value, body, globals, stamp)
    otherwise ("bad", "", "", "", "")

parameter-context is fn ((env : List String, context : String)) -> List String
  context
    = "static" then env prepend context prepend (key-for "/context")
    otherwise env

parameter-call is fn ((env : List String, name : String, anonymous : String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  nil is Empty String
  anonymous
    = "yes" then apply-anonymous (env, nil prepend name prepend "apply", kind, value, body, globals, stamp)
    otherwise apply-retained (env, nil, kind, value, body, globals, stamp, name)

parameter-expression is fn ((caller : List String, outer : List String, tokens : List String, name : String, ty : String, globals : String, symbol : String, anonymous : String)) -> (String, String, String, String, String)
  scope is outer prepend symbol prepend (key-for "/function")
  operand is simple-expr (scope, tokens, "", globals, "0")
  context is find-name (outer, "/context")
  bindings is (parameter-context (caller, context)) prepend symbol prepend (key-for "/function")
  result is parameter-call (bindings, name, anonymous, expr-type operand, expr-value operand, expr-code operand, expr-data operand, expr-stamp operand)
  result parameter-result ty

specialize-parameter is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, tag : String, symbol : String, name : String, ty : String, ref : String, anonymous : String, hidden : String)) -> (List String, List String, String, String, String, String, String)
  info is anonymous-record (env, ref)
  result is parameter-expression (env, after-tokens info, before-tokens info, name, ty, globals, symbol, anonymous)
  signature is (carrier ty) concat " @" concat symbol concat "(i32 "
  definition is "define internal fastcc " concat signature concat "%operation" concat hidden concat ") {
" concat (expr-code result) concat "ret " concat (typed-operand (ty, expr-value result)) concat "
}
"
  tmp is "%r" concat stamp
  code is body concat tmp concat " = call fastcc " concat signature concat tag concat hidden concat ")
"
  valid is expr-value result
  valid
    = "" then bad-expr env
    otherwise accept-value (env, more stack, ty, tmp, code, (expr-data result) concat definition, increment stamp)

# TOPAL-COMPILER-FUNCTION-CAPTURE-PARAMETER-001. Forward the same
# typed hidden operands on both direct calls, without evaluating any
# capture twice. A parameter cannot return a capturing body here.
forward-closed is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, tag : String, symbol : String, name : String, hidden : String)) -> (List String, List String, String, String, String, String, String)
  hidden
    = "" then forward-identity (env, stack, kind, value, body, globals, stamp, tag, symbol, name)
    otherwise bad-expr env

anonymous-input is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, symbol : String, result : String, ref : String)) -> (List String, List String, String, String, String, String, String)
  name is function-reference (env, value)
  tag is find-name (env, "/identity/" concat name)
  info is anonymous-record (env, name)
  parts is cut-at (tl (before-tokens info), "}")
  hidden is hidden-arguments (after-tokens info, before-tokens parts, after-tokens parts)
  valid is fold-check (find-name (env, value), "f", usable (tag, checked-shape (hidden, result)))
  valid
    = "bad" then bad-expr env
    = "unsupported" then bad-expr env
    = "r" then forward-closed (env, stack, kind, value, body, globals, stamp, tag, symbol, name, hidden)
    otherwise specialize-parameter (env, stack, kind, value, body, globals, stamp, tag, symbol, name, result, ref, "yes", hidden)

parameter-target is fn ((name : String, tag : String, result : String)) -> String
  name
    = "" then usable (result, "anonymous")
    otherwise usable (tag, result)

apply-parameter is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  name is argument-identity (env, value)
  tag is find-name (env, "/identity/" concat name)
  callee is third stack
  key is call-key (callee, "param.")
  context is select-mode (env, key)
  result is find-name (env, key concat "/" concat context)
  origin is qualified-symbol (env, callee, "param.", context)
  ref is "@template." concat origin
  symbol is constant-name (env, "specialized." concat origin concat ".", stamp)
  valid is parameter-target (name, tag, result)
  valid
    = "anonymous" then anonymous-input (env, stack, kind, value, body, globals, stamp, symbol, result, ref)
    = "bad" then bad-expr env
    = "" then bad-expr env
    = "r" then forward-identity (env, stack, kind, value, body, globals, stamp, tag, symbol, "@observed." concat tag)
    otherwise specialize-parameter (env, stack, kind, value, body, globals, stamp, tag, symbol, name, result, ref, "", "")

# TOPAL-COMPILER-NAMESPACE-BOUNDARY-001. A call has a statically
# known snapshot. Reverse the binding history once to get declaration
# order. Definitions and forwarding calls use identical hidden operands.
scope-reference is fn ((env : List String, source : String)) -> String
  source
    = "root" then source
    otherwise find-name (env, "/snapshot/" concat source)

scope-argument is fn ((env : List String, source : String)) -> String
  ty is find-name (env, source)
  ty
    = "scope" then scope-reference (env, source)
    otherwise fold-check (source, "root", source)

snapshot-step is fn ((names : List String, prior : String), x : String) -> (List String, String)
  prior
    = "//root-data" then (names prepend x, "")
    otherwise (names, x)

snapshot-names is fn ((names : List String, prior : String)) -> List String
  names

member-parameter is fn ((scope : List String, params : String, args : String), x : String) -> (List String, String, String)
  ty is find-name (scope, live-key (".root", x))
  param is extra-operand (ty, live-ref ("", x))
  ref is extra-operand (ty, live-ref (".root", x))
  (scope, params concat param, args concat ref)

scope-params is fn ((scope : List String, params : String, args : String)) -> String
  params

scope-args is fn ((scope : List String, params : String, args : String)) -> String
  args

scope-result is fn ((env : List String, name : String)) -> String
  find-name (env, (call-key (name, "ns.")) concat "/ordinary")

scope-tokens is fn ((env : List String, key : String)) -> List String
  before-tokens (anonymous-record (env, key))

checked-selection is fn ((kind : String, value : String, body : String, globals : String, stamp : String), ty : String) -> (String, String, String, String, String)
  kind
    = ty then (ty, value, body, globals, stamp)
    otherwise ("bad", "", "", "", "")

# A qualified call uses the captured overload set. Closed arguments
# have a private constant namespace and cannot read caller locals.
scope-selection is fn ((scope : List String, origin : String, tokens : List String, ty : String, symbol : String, globals : String)) -> (String, String, String, String, String)
  member is hd tokens
  header is visible-header (scope, origin, member)
  valid is usable (header, usable (second tokens, "ok"))
  selected is scope prepend symbol prepend (key-for "/function")
  valid
    = "ok" then (simple-expr (selected, tokens, "", globals, "0")) checked-selection ty
    otherwise ("bad", "", "", "", "")

scope-terminal is fn ((scope : List String, origin : String, tokens : List String, ty : String, symbol : String, globals : String)) -> (String, String, String, String, String)
  member is hd tokens
  field is find-name (scope, live-key (".root", member))
  valid is fold-check (second tokens, "", field)
  field
    = "" then scope-selection (scope, origin, tokens, ty, symbol, globals)
    otherwise (valid, live-ref (symbol, member), "", globals, "0") checked-selection ty

# Emit the selected operation first, then its callers from the
# innermost out. Every edge forwards the original sealed tag and
# values without reading the entry frame or repeating an initializer.
scope-wrapper is fn ((stem : String, ty : String, params : String, code : String, ref : String, data : String, prior : String), name : String) -> (String, String, String, String, String, String, String)
  head is (carrier ty) concat " @" concat stem concat "." concat name concat "(i32 "
  signature is head concat params concat ")"
  definition is "define internal fastcc " concat signature concat " {
" concat code concat "ret " concat (typed-operand (ty, ref)) concat "
}
"
  forward is "%forward = call fastcc " concat signature concat "
"
  (stem, ty, params, forward, "%forward", data concat definition, head)

scope-head is fn ((stem : String, ty : String, params : String, code : String, ref : String, data : String, head : String)) -> String
  head

scope-definitions is fn ((stem : String, ty : String, params : String, code : String, ref : String, data : String, head : String)) -> String
  data

emit-scope is fn ((scope : List String, params : String, args : String, env : List String, stack : List String, origin : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  name is third stack
  ty is scope-result (env, name)
  stem is constant-name (env, "scope.", stamp)
  tokens is scope-tokens (env, "/scope-body/" concat name)
  path is ordered (scope-tokens (env, "/scope-path/" concat name))
  terminal is scope-terminal (scope, origin, tokens, ty, stem, globals)
  initial is (stem, ty, "%namespace" concat params, expr-code terminal, expr-value terminal, expr-data terminal, "")
  final is path fold initial { state, x } state scope-wrapper x
  tmp is "%r" concat stamp
  line is tmp concat " = call fastcc " concat (scope-head final) concat "0" concat args concat ")
"
  valid is usable (hd path, usable (expr-value terminal, "ok"))
  valid
    = "ok" then accept-value (env, more stack, ty, tmp, body concat line, scope-definitions final, increment stamp)
    otherwise bad-expr env

apply-scope is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  origin is scope-argument (env, value)
  scope is member-scope (env, origin)
  entries is scope fold (Empty String, "") { state, x } state snapshot-step x
  names is snapshot-names entries
  fields is names fold (scope, "", "") { state, x } state member-parameter x
  valid is fold-check (find-name (env, "/function"), ".root", usable (origin, origin))
  valid
    = "bad" then bad-expr env
    otherwise emit-scope (scope, scope-params fields, scope-args fields, env, stack, origin, body, globals, stamp)

# TOPAL-COMPILER-ANONYMOUS-REPEATED-PATTERN-001. A symbolic
# Function has two separate facts. The body uses the first static
# operation. The guard compares its private tag with the second tag.
operator-argument is fn ((env : List String, ref : String)) -> String
  symbolic-operation (find-name (env, "/operation/" concat ref))

# TOPAL-COMPILER-ANONYMOUS-REPEATED-CAPTURED-FUNCTION-001.
# The crossing carries each evaluated factory result, including
# its tag. Never repeat a factory call to recover captured values.
identity-payload is fn ((ty : String, valid : String)) -> String
  ty
    = "i" then valid
    = "s" then valid
    = "b" then valid
    = "ii" then valid
    = "is" then valid
    = "si" then valid
    = "ss" then valid
    otherwise "bad"

identity-extra is fn ((scope : List String, name : String, extra : String, stamp : String)) -> List String
  extra
    = "" then scope
    otherwise guard-operand (scope, name concat ".next", extra, stamp concat ".next")

identity-types is fn ((ty : String, extra : String, valid : String)) -> String
  check is identity-payload (ty, valid)
  extra
    = "" then check
    otherwise identity-payload (extra, check)

repeated-captures is fn ((env : List String, stack : List String, left : String, right : String, body : String, globals : String, stamp : String, symbol : String, name : String, tokens : List String, scope : List String, valid : String)) -> (List String, List String, String, String, String, String, String)
  source is body-source left
  ty is find-name (env, "/capture-type/" concat source)
  extra is find-name (env, "/second-type/" concat source)
  first is guard-operand (scope, name concat ".data", ty, stamp concat ".data")
  checked is identity-extra (first, name, extra, stamp)
  a is "%x." concat name
  b is "%again." concat stamp
  params is "i32 " concat a concat (capture-operand (a, ty, extra, "")) concat ", i32 " concat b concat (capture-operand (b, ty, extra, ""))
  args is "i32 " concat left concat ".tag" concat (capture-operand (left, ty, extra, "")) concat ", i32 " concat right concat ".tag" concat (capture-operand (right, ty, extra, ""))
  same is fold-check (body-source right, source, fold-check (split-remaining (cut-at (tokens, name)), name, valid))
  check is identity-types (ty, extra, same)
  check
    = "ok" then specialized-body (env, stack, "", "", body, globals, stamp, symbol, params, args, tokens, checked)
    otherwise bad-expr env

# TOPAL-COMPILER-ANONYMOUS-REPEATED-CAPTURED-NAMED-FUNCTION-001.
# Retain the lexical target separately from the two tag operands.
# Use the first hidden operand at the statically selected call site.
named-match is fn ((env : List String, stack : List String, left : String, right : String, body : String, globals : String, stamp : String, symbol : String, name : String, tokens : List String, scope : List String, valid : String)) -> (List String, List String, String, String, String, String, String)
  key is "/nested/" concat left
  other is "/nested/" concat right
  binder is "/nested/" concat name
  ty is find-name (env, key concat "/slot")
  a is find-name (env, "/identity/" concat left)
  b is find-name (env, "/identity/" concat right)
  first is "%x." concat name concat ".data"
  second-ref is "%again." concat stamp concat ".data"
  params is "i32 %x." concat name concat ", i32 %again." concat stamp concat (extra-operand (ty, first)) concat (extra-operand (ty, second-ref))
  args is "i32 " concat a concat ", i32 " concat b concat (find-name (env, key concat "/args")) concat (find-name (env, other concat "/args"))
  guarded is guard-operand (scope, name concat ".data", ty, stamp concat ".data")
  selected is guarded prepend "nested" prepend (key-for name) prepend (find-name (env, key)) prepend (key-for binder)
  input is selected prepend (find-name (env, key concat "/in")) prepend (key-for (binder concat "/in"))
  output is input prepend (find-name (env, key concat "/out")) prepend (key-for (binder concat "/out"))
  bound is output prepend (extra-operand (ty, first)) prepend (key-for (binder concat "/args"))
  shape is fold-check (find-name (env, other concat "/slot"), ty, identity-payload (ty, valid))
  check is usable (a, usable (b, shape))
  check
    = "ok" then specialized-body (env, stack, "", "", body, globals, stamp, symbol, params, args, tokens, bound)
    otherwise bad-expr env

capture-mode is fn (kind : String) -> String
  kind
    = "nested" then "named"
    otherwise "captures"

callable-mode is fn ((op : String, valid : String, kind : String)) -> String
  op
    = "" then capture-mode kind
    otherwise valid

repeated-operators is fn ((env : List String, stack : List String, left : String, right : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  info is anonymous-record (env, second stack)
  parts is cut-at (tl (before-tokens info), "}")
  pattern is before-tokens parts
  names is tl (pattern-info pattern)
  name is second names
  tokens is after-tokens parts
  first is operator-argument (env, left)
  other is operator-argument (env, right)
  a is find-name (env, "/identity/" concat first)
  b is find-name (env, "/identity/" concat other)
  args is "i32 " concat a concat ", i32 " concat b
  params is "i32 %x." concat name concat ", i32 %again." concat stamp
  test is "icmp eq i32 %x." concat name concat ", %again." concat stamp
  outer is after-tokens info
  hidden is hidden-arguments (outer, pattern, tokens)
  scope is identity-guard (outer, test, stamp)
  bound is scope prepend first prepend (key-for ("/guarded/" concat name))
  symbol is constant-name (env, "call.", stamp)
  shape is fold-check (hd names, "Q", fold-check (hd (more names), "", fold-check (third names, name, id-name name)))
  pattern-check is fold-check (hidden, "", shape)
  valid is usable (first, usable (other, usable (a, usable (b, pattern-check))))
  mode is fold-check (hd tokens, name, valid)
  check is callable-mode (first, mode, find-name (env, left))
  check
    = "named" then named-match (env, stack, left, right, body, globals, stamp, symbol, name, tokens, scope, pattern-check)
    = "captures" then repeated-captures (env, stack, left, right, body, globals, stamp, symbol, name, tokens, scope, pattern-check)
    = "ok" then specialized-body (env, stack, "", "", body, globals, stamp, symbol, params, args, tokens, bound)
    otherwise bad-expr env

# Preserve declaration order, inserting the hidden data immediately
# after the namespace tag. Methods keep their checked static headers.
snapshot-parameter is fn ((env : List String, name : String, scope : List String, params : String, extra : String), label : String) -> (List String, String, List String, String, String)
  ty is find-name (env, package-key (name, label))
  operand is typed-operand (ty, "%x." concat label)
  next is pattern-append (params, operand)
  ty
    = "ns" then (env, name, field-scope (scope, label, "scope"), next concat extra, extra)
    = "f" then (env, name, field-scope (scope, label, "f"), pattern-append (params, "i32 %x." concat label concat extra), extra)
    otherwise (env, name, field-scope (scope, label, ty), next, extra)

snapshot-binding is fn ((scope : List String, symbol : String), x : String) -> (List String, String)
  ty is find-name (scope, live-key (".root", x))
  hidden is scope prepend ty prepend (key-for (live-key (symbol, x)))
  (hidden prepend "promise" prepend (key-for x), symbol)

snapshot-environment is fn ((scope : List String, symbol : String)) -> List String
  scope prepend symbol prepend (key-for "/function")

# TOPAL-COMPILER-FUNCTION-PACKAGED-FIELD-001. A call to an
# exact callable parameter uses the existing parameter ABI, including
# hidden immutable operands for a retained anonymous function.
field-result is fn ((env : List String, scope : List String, tokens : List String, ty : String, globals : String, symbol : String)) -> (String, String, String, String, String)
  ref is find-name (scope, "/parameter-source")
  operation is find-name (env, "/operation/" concat ref)
  field is find-name (scope, "/parameter-name")
  valid is fold-check (hd tokens, field, usable (second tokens, operation))
  valid
    = "bad" then ("bad", "", "", "", "")
    = "" then parameter-expression (env, scope, tl tokens, ref, ty, globals, symbol, "yes")
    otherwise parameter-expression (env, scope, tl tokens, operation, ty, globals, symbol, "")

snapshot-result is fn ((env : List String, scope : List String, tokens : List String, ty : String, globals : String, symbol : String)) -> (String, String, String, String, String)
  field is find-name (scope, "/parameter-name")
  field
    = "" then simple-expr (scope, tokens, "", globals, "0")
    otherwise field-result (env, scope, tokens, ty, globals, symbol)

snapshot-method is fn ((env : List String, name : String, scope : List String, params : String, extra : String), frame : List String) -> List String
  symbol is hd frame
  ty is find-name (env, package-key (name, "/result"))
  tokens is scope-tokens (env, "/package-body/" concat name)
  result is snapshot-result (env, scope, tokens, ty, second frame, symbol)
  head is "define internal fastcc " concat (carrier ty) concat " @" concat symbol concat "(" concat params concat ") {
"
  ret is "ret " concat (typed-operand (ty, expr-value result)) concat "
}
"
  code is (expr-data result) concat head concat (expr-code result) concat ret
  checked is fold-check (expr-type result, ty, usable (expr-value result, "ok"))
  (skip-two frame) prepend checked prepend code prepend symbol prepend ty

snapshot-invoke is fn ((env : List String, fields : List String, name : String, mode : String, args : String, body : String, stamp : String, valid : String), tail : List String) -> (List String, List String, String, String, String, String, String)
  ty is hd tail
  symbol is second tail
  globals is third tail
  status is hd (more tail)
  tmp is "%r" concat stamp
  line is tmp concat " = call fastcc " concat (carrier ty) concat " @" concat symbol concat "(" concat args concat ")
"
  check is fold-check (status, "ok", valid)
  check
    = "ok" then accept-value (env, tl (more tail), ty, tmp, body concat line, globals, increment stamp)
    otherwise bad-expr env

special-package is fn ((env : List String, stack : List String, fields : List String, name : String, mode : String, body : String, globals : String, stamp : String, label : String, symbol : String, local : List String, tag : String, extra : String, operands : String)) -> (List String, List String, String, String, String, String, String)
  labels is package-labels (env, name)
  initial is (env, name, local, "", extra)
  params is labels fold initial { state, x } state snapshot-parameter x
  method is params snapshot-method (stack prepend globals prepend symbol)
  actual is fields prepend ("i32 " concat tag concat operands) prepend (key-for label)
  valid is usable (tag, fold-check (checked-shape (extra, "i"), "i", "ok"))
  start is (env, actual, name, mode, "", body, stamp, valid)
  final is labels fold start { state, x } state package-argument x
  final snapshot-invoke method

snapshot-package is fn ((env : List String, stack : List String, fields : List String, name : String, mode : String, body : String, globals : String, stamp : String, label : String, origin : String)) -> (List String, List String, String, String, String, String, String)
  scope is member-scope (env, origin)
  entries is scope fold (Empty String, "") { state, x } state snapshot-step x
  names is snapshot-names entries
  hidden is names fold (scope, "", "") { state, x } state member-parameter x
  symbol is (constant-name (env, "package.", stamp)) concat "." concat name
  masked is names fold (scope, symbol) { state, x } state snapshot-binding x
  snapshot is (snapshot-environment masked) prepend origin prepend (key-for "/active-origin")
  local is snapshot prepend "root" prepend (key-for ("/snapshot/" concat label))
  special-package (env, stack, fields, name, mode, body, globals, stamp, label, symbol, local, "0", scope-params hidden, scope-args hidden)

package-tag is fn ((env : List String, ref : String)) -> String
  direct is find-name (env, "/identity/" concat ref)
  name is find-name (env, "/operation/" concat ref)
  direct
    = "" then find-name (env, "/identity/" concat name)
    otherwise direct

package-function is fn ((env : List String, stack : List String, fields : List String, name : String, mode : String, body : String, globals : String, stamp : String, label : String, ref : String)) -> (List String, List String, String, String, String, String, String)
  tag is package-tag (env, ref)
  info is anonymous-record (env, ref)
  parts is cut-at (tl (before-tokens info), "}")
  extra is hidden-arguments (after-tokens info, before-tokens parts, after-tokens parts)
  symbol is (constant-name (env, "package.", stamp)) concat "." concat name
  scope is after-tokens (anonymous-record (env, "/package-body/" concat name))
  local is scope prepend ref prepend (key-for "/parameter-source") prepend label prepend (key-for "/parameter-name")
  special-package (env, stack, fields, name, mode, body, globals, stamp, label, symbol, local, tag, extra, extra)

snapshot-dispatch is fn ((env : List String, origin : String, ty : String)) -> String
  origin
    = "bad" then "bad"
    otherwise fold-check (find-name (env, "/function"), ".root", usable (origin, ty))

snapshot-default is fn ((env : List String, fields : List String, name : String, label : String, mode : String)) -> String
  key is package-key (name, label)
  omitted is find-name (env, key concat "/default")
  explicit is find-name (fields, label)
  explicit
    = "" then fold-check (mode, "named", usable (omitted, omitted))
    otherwise explicit

# Separate the caller's actual operands from the formal names
# inside each wrapper. The payload parameters are appended once,
# even across a chain of forwarding bodies.
operation-target is fn ((env : List String, ref : String, kind : String, globals : String, stem : String, target-name : String)) -> (String, String, String, String, String)
  local is env prepend stem prepend (key-for "/function")
  op is find-name (env, "/operation/" concat ref)
  frame is (Empty String) prepend ref prepend "nested-call"
  key is "/nested/" concat ref concat "/args"
  bound is local prepend (find-name (env, key concat "/params")) prepend (key-for key)
  target-name
    = "/nested" then end-expr (nested-call (bound, frame, kind, "%arg", "", globals, "0"))
    = "" then end-expr (parameter-call (local, ref, "yes", kind, "%arg", "", globals, "0"))
    otherwise end-expr (parameter-call (local, op, "", kind, "%arg", "", globals, "0"))

operation-identity is fn ((env : List String, ref : String)) -> String
  ty is find-name (env, ref)
  ty
    = "nested" then "/nested"
    otherwise find-name (env, "/operation/" concat ref)

operation-captures is fn ((env : List String, ref : String, identity : String)) -> (String, String)
  key is "/nested/" concat ref concat "/args"
  info is anonymous-record (env, ref)
  parts is cut-at (tl (before-tokens info), "}")
  extra is hidden-arguments (after-tokens info, before-tokens parts, after-tokens parts)
  identity
    = "/nested" then (find-name (env, key concat "/params"), find-name (env, key))
    = "" then (extra, extra)
    otherwise ("", "")

formal-captures is fn ((params : String, operands : String)) -> String
  params

actual-captures is fn ((params : String, operands : String)) -> String
  operands

operation-call is fn ((env : List String, stack : List String, fields : List String, name : String, body : String, globals : String, stamp : String, ref : String, right : String)) -> (List String, List String, String, String, String, String, String)
  identity is operation-identity (env, ref)
  tag is package-tag (env, ref)
  input is find-name (env, package-key (name, right))
  ty is find-name (env, package-key (name, "/result"))
  actual is find-name (fields, right)
  captures is operation-captures (env, ref, identity)
  params is "%operation, " concat (typed-operand (input, "%arg")) concat (formal-captures captures)
  stem is constant-name (env, "parameter.", stamp)
  path is ordered (scope-tokens (env, "/operation-path/" concat name))
  target-code is operation-target (env, ref, input, globals, stem, identity)
  initial is (stem, ty, params, expr-code target-code, expr-value target-code, expr-data target-code, "")
  final is path fold initial { state, x } state scope-wrapper x
  tmp is "%r" concat stamp
  args is tag concat ", " concat actual concat (actual-captures captures)
  line is tmp concat " = call fastcc " concat (scope-head final) concat args concat ")
"
  shape is fold-check (expr-type target-code, ty, usable (expr-value target-code, "ok"))
  checked is usable (hd path, usable (tag, usable (actual, checked-shape (formal-captures captures, shape))))
  checked
    = "ok" then accept-value (env, stack, ty, tmp, body concat line, scope-definitions final, increment stamp)
    otherwise bad-expr env

operation-dispatch is fn ((env : List String, name : String, origin : String, ty : String)) -> String
  right is find-name (env, "/operation-input/" concat name)
  right
    = "" then snapshot-dispatch (env, origin, ty)
    otherwise usable (origin, "operation")

snapshot-call is fn ((env : List String, stack : List String, name : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  parts is cut-at (tl stack, "//end-fields")
  fields is ordered (before-tokens parts)
  rest is after-tokens parts
  label is hd rest
  mode is second rest
  origin is snapshot-default (env, fields, name, label, mode)
  ty is find-name (env, package-key (name, label))
  dispatch is operation-dispatch (env, name, origin, ty)
  dispatch
    = "operation" then operation-call (env, skip-two rest, fields, name, body, globals, stamp, origin, find-name (env, "/operation-input/" concat name))
    = "bad" then bad-expr env
    = "f" then package-function (env, skip-two rest, fields, name, mode, body, globals, stamp, label, origin)
    otherwise snapshot-package (env, skip-two rest, fields, name, mode, body, globals, stamp, label, origin)

finish-application is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String)
  action is usable (value, hd stack)
  action
    = "scope-argument" then apply-scope (env, stack, kind, value, body, globals, stamp)
    = "snapshot-call" then snapshot-call (env, stack, value, body, globals, stamp)
    = "operators" then repeated-operators (env, skip-two stack, second stack, value, body, globals, stamp)
    = "integral-call" then apply-integral (env, stack, value, body, globals, stamp)
    = "apply" then apply-function (env, stack, kind, value, body, globals, stamp)
    = "parameter" then apply-parameter (env, stack, kind, value, body, globals, stamp)
    otherwise (env, stack, kind, value, body, globals, stamp)

scan-ordinary is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String, pending : List String, closers : List String, x : String)) -> (List String, List String, String, String, String, String, String, String, List String, List String)
  operator is traversal-start (env, kind, x)
  prior is (env, stack, kind, value, body, globals, stamp)
  operator
    = "" then resume-expression (finish-application (prior expression-step x))
    otherwise (env, stack, kind, value, body, globals, stamp, operator, pending, closers)

scan-collection is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String, pending : List String, closers : List String), x : String) -> (List String, List String, String, String, String, String, String, String, List String, List String)
  op
    = "" then scan-ordinary (env, stack, kind, value, body, globals, stamp, op, pending, closers, x)
    otherwise scan-traversal (env, stack, kind, value, body, globals, stamp, op, pending, closers, x)

collection-end is fn ((env : List String, stack : List String, kind : String, value : String, body : String, globals : String, stamp : String, op : String, pending : List String, closers : List String)) -> (String, String, String, String, String)
  op
    = "" then end-expr (env, stack, kind, value, body, globals, stamp)
    otherwise end-expr (traversal-value (env, stack, kind, value, body, globals, stamp, op, pending, closers))

traversal-state is fn ((prior : String, op : String)) -> String
  op
    = "" then prior
    otherwise "yes"

language-token is fn ((next : String, token : String)) -> String
  token
    = "lang" then token
    otherwise next

has-traversal is fn (prior : String, token : String) -> String
  next is traversal-state (prior, traversal-op token)
  prior
    = "lang" then prior
    otherwise language-token (next, token)

collection-expr is fn ((env : List String, xs : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  nil is Empty String
  initial is (env, nil, "", "", body, globals, stamp, "", nil, nil)
  final is xs fold initial { state, x } state scan-collection x
  collection-end final

# TOPAL-INTRO-RELATION-001. Resolve directly named primitive Type
# operands before generating any code for them. The two relations
# coincide only for the closed set admitted here.
relation-left is fn ((env : List String, out : List String)) -> String
  start is third out
  ty is find-name (env, second out)
  valid is fold-check (ty, "type-object", context-revision env)
  start
    = "" then valid
    = "(" then valid
    = "," then valid
    otherwise "bad"

relation-begin is fn ((env : List String, out : List String, x : String)) -> (List String, List String, String)
  prior is hd out
  prior
    = "lang" then (env, tl out, relation-left (env, out))
    otherwise (env, out prepend x, "")

relation-value is fn ((left : String, right : String)) -> String
  left
    = right then "true"
    otherwise "false"

relation-right is fn ((env : List String, out : List String, x : String)) -> (List String, List String, String)
  ty is find-name (env, x)
  equal is relation-value (hd out, x)
  ty
    = "type-object" then (env, (tl out) prepend equal, "")
    otherwise (env, out, "bad")

relation-token is fn ((env : List String, out : List String, x : String)) -> (List String, List String, String)
  x
    = "same-object" then relation-begin (env, out, x)
    = "equivalent-type" then relation-begin (env, out, x)
    otherwise (env, out prepend x, "")

relation-step is fn ((env : List String, out : List String, phase : String), x : String) -> (List String, List String, String)
  phase
    = "" then relation-token (env, out, x)
    = "ok" then relation-right (env, out, x)
    otherwise (env, out, "bad")

relation-end is fn ((env : List String, out : List String, phase : String)) -> List String
  phase
    = "" then ordered out
    otherwise Empty String

relation-tokens is fn ((env : List String, xs : List String)) -> List String
  initial is (env, Empty String, "")
  final is xs fold initial { state, x } state relation-step x
  relation-end final

application-expr is fn ((env : List String, xs : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  active is find-name (env, "/callable")
  traversal is xs fold active { state, x } state has-traversal x
  traversal
    = "lang" then collection-expr (env, relation-tokens (env, xs), body, globals, stamp)
    = "yes" then collection-expr (env, xs, body, globals, stamp)
    otherwise simple-expr (env, xs, body, globals, stamp)

# TOPAL-COMPILER-LIST-CHARACTER-CORE-001. The two closed
# traversals preserve the original scalars. Each scalar in
# isolation is one Character. A cluster can carry several scalars.
closed-name is fn ((env : List String, source : String, kind : String)) -> String
  kind
    = "s" then exact-string (env, local-reference (env, source))
    otherwise ""

closed-sequence is fn ((env : List String, tokens : List String, end : String)) -> String
  source is hd tokens
  ty is find-name (env, source)
  key is fold-check (second tokens, end, fold-check (third tokens, "", ty))
  quoted is fold-check (third tokens, end, fold-check (hd (more tokens), "", source))
  quoted
    = q"""q then find-name (env, "/utf/" concat (second tokens))
    otherwise closed-name (env, source, key)

scalar-items is fn (raw : String) -> List String
  nil is Empty String
  items is (unicode-scalar-characters raw) fold nil { state, ch } state prepend ("" concat ch)
  raw
    = "" then nil
    otherwise (tl (ordered items)) prepend "ok"

emit-character is fn ((env : List String, value : String, body : String, globals : String, stamp : String), item : String) -> (List String, String, String, String, String)
  label is constant-name (env, "@entry.", stamp)
  tmp is "%r" concat stamp
  line is tmp concat " = call ptr @cons(ptr " concat label concat ", ptr " concat value concat ")
"
  (env, tmp, body concat line, globals concat label concat " = " concat (encode item), increment stamp)

character-items is fn ((env : List String, value : String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  ("0", value, body, globals, stamp)

character-list is fn ((env : List String, items : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  backwards is ordered (tl items)
  initial is (env, "null", body, globals, stamp)
  ready is hd items
  ready
    = "ok" then character-items (backwards fold initial { state, x } state emit-character x)
    otherwise ("bad", "", "", "", "")

collected-text is fn ((env : List String, xs : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  shape is fold-check (second xs, "(", third xs)
  shape
    = "characters" then character-list (env, closed-clusters (closed-sequence (env, more xs, ")")), body, globals, stamp)
    otherwise application-expr (env, xs, body, globals, stamp)

materialize is fn ((env : List String, xs : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  head is hd xs
  head
    = "collect" then collected-text (env, xs, body, globals, stamp)
    = "unicode-scalar-characters" then character-list (env, scalar-items (closed-sequence (env, tl xs, "")), body, globals, stamp)
    otherwise application-expr (env, xs, body, globals, stamp)

expression is fn ((env : List String, xs : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  op is second xs
  op
    = "fold" then list-fold (env, xs, body, globals, stamp)
    = "unicode-scalar-characters" then text-fold (env, xs, body, globals, stamp)
    otherwise materialize (env, xs, body, globals, stamp)

enum-char is fn (state : String, ch : String) -> String
  low-end is id-char (state, ch)
  low-end
    = "bad" then capital ch
    otherwise low-end

enum-letter is fn (state : String, ch : String) -> String
  state
    = "" then capital ch
    = "ok" then state enum-char ch
    otherwise "bad"

enum-name is fn (name : String) -> String
  spelling is (unicode-scalar-characters name) fold "" { state, ch } state enum-letter ("" concat ch)
  name
    = "Boolean" then "bad"
    = "String" then "bad"
    = "Int" then "bad"
    = "Unit" then "bad"
    = "List" then "bad"
    = "Enum" then "bad"
    = "Union" then "bad"
    = "Variant" then "bad"
    = "Empty" then "bad"
    = "Entry" then "bad"
    = "Rational" then "bad"
    = "Character" then "bad"
    = "Nat" then "bad"
    = "Optional" then "bad"
    = "None" then "bad"
    = "Some" then "bad"
    = "Result" then "bad"
    = "Effect" then "bad"
    = "Effects" then "bad"
    = "Completed" then "bad"
    otherwise spelling

# TOPAL-EVIDENCE-NAME-001. These root names belong to the v0.2
# language context. No claim or proof is inferred from their spelling.
property-name is fn (name : String) -> String
  name
    = "AtomicCommit" then "bad"
    = "Compensates" then "bad"
    = "Consumes" then "bad"
    = "DeadlineMet" then "bad"
    = "Durable" then "bad"
    = "Exclusive" then "bad"
    = "ImmediateHandler" then "bad"
    = "MultiShot" then "bad"
    = "NoAlloc" then "bad"
    = "OAlloc" then "bad"
    = "OExec" then "bad"
    = "Progress" then "bad"
    = "ReleaseJitter" then "bad"
    = "ResourceBound" then "bad"
    = "ResponseWithin" then "bad"
    = "RetrySafe" then "bad"
    = "Specialized" then "bad"
    = "WorstCaseExecution" then "bad"
    otherwise enum-name name

root-name is fn ((revision : String, name : String)) -> String
  revision
    = "v0.2.0-0" then property-name name
    otherwise enum-name name

available-label is fn ((env : List String, name : String)) -> String
  spelling is root-name (find-name (env, "/revision"), name)
  a is fold-check (find-name (env, "/type/" concat name), "", spelling)
  fold-check (find-name (env, name), "", a)

with-label is fn ((env : List String, name : String, ty : String, index : String)) -> List String
  label is env prepend "label" prepend (key-for name)
  typed is label prepend ty prepend (key-for ("/label/" concat name))
  tagged is typed prepend (decimal index) prepend (key-for ("/index/" concat name))
  tagged prepend name prepend ("//enum/" concat ty)

# A Type object is not an enum alternative or a user-defined type.
fundamental-names is fn (unused : String) -> List String
  (Empty String) prepend "Scope" prepend "Unit" prepend "String" prepend "Rational" prepend "Nat" prepend "Int" prepend "Boolean"

fundamental-name is fn ((scope : List String, index : String), name : String) -> (List String, String)
  data is scope prepend "type-object" prepend (key-for name)
  (data prepend index prepend (key-for ("/fundamental/" concat name)), increment index)

fundamental-scope is fn ((scope : List String, index : String)) -> List String
  scope

type-scope is fn (scope : List String) -> List String
  names is fundamental-names ""
  initial is scope prepend "t" prepend (key-for "/type/Type")
  final is names fold (initial, "0") { state, x } state fundamental-name x
  fundamental-scope final

# TOPAL-COMPILER-LAYOUT-POLICY-001. Reuse nominal enum operations
# without creating a runtime policy table or granting layout access.
closed-label is fn ((scope : List String, ty : String, count : String), name : String) -> (List String, String, String)
  (with-label (scope, name, ty, count), ty, increment count)

closed-labels is fn ((scope : List String, ty : String, count : String)) -> List String
  scope prepend count prepend (key-for ("/size/" concat ty))

closed-family-type is fn (name : String) -> String
  name
    = "Comparison" then "C"
    otherwise "E" concat name concat "_"

closed-family is fn ((scope : List String, name : String, labels : List String)) -> List String
  ty is closed-family-type name
  initial is (scope prepend ty prepend (key-for ("/type/" concat name)), ty, "")
  final is (ordered labels) fold initial { state, x } state closed-label x
  closed-labels final

comparison-scope is fn (scope : List String) -> List String
  closed-family (scope, "Comparison", (Empty String) prepend "Less" prepend "Equal" prepend "Greater")

builtin-scope is fn (scope : List String) -> List String
  nil is Empty String
  # Scalar ErrorCode boundaries currently admit arithmetic codes only.
  codes is scope prepend "A" prepend (key-for "/type/ErrorCode")
  a is comparison-scope (type-scope codes)
  b is closed-family (a, "Endian", nil prepend "Little" prepend "Big")
  c is closed-family (b, "Access", nil prepend "ReadWrite" prepend "ReadOnly" prepend "WriteOnly" prepend "Reserved")
  d is closed-family (c, "BitOrder", nil prepend "MostSignificantFirst" prepend "LeastSignificantFirst")
  e is closed-family (d, "Packing", nil prepend "Natural" prepend "Packed")
  f is closed-family (e, "FieldOrder", nil prepend "Declared")
  g is closed-family (f, "PayloadPlacement", nil prepend "AfterTag" prepend "Overlay")
  closed-family (g, "LayoutPolicy", nil prepend "NoLength" prepend "NoTerminator")

add-label is fn ((env : List String, ty : String, count : String, name : String)) -> (List String, String, String, String)
  valid is available-label (env, name)
  valid
    = "ok" then (with-label (env, name, ty, count), ty, increment count, "separator")
    otherwise (env, ty, count, "bad")

enum-separator is fn ((env : List String, ty : String, count : String, x : String)) -> (List String, String, String, String)
  x
    = "," then (env, ty, count, "label")
    = ")" then (env, ty, count, "closed")
    otherwise (env, ty, count, "bad")

enum-step is fn ((env : List String, ty : String, count : String, phase : String), x : String) -> (List String, String, String, String)
  phase
    = "open" then (env, ty, count, fold-check (x, "(", "label"))
    = "label" then add-label (env, ty, count, x)
    = "separator" then enum-separator (env, ty, count, x)
    otherwise (env, ty, count, "bad")

enum-finish is fn ((env : List String, ty : String, count : String, phase : String)) -> List String
  phase
    = "closed" then env prepend count prepend (key-for ("/size/" concat ty))
    otherwise Empty String

enum-declaration is fn ((env : List String, tokens : List String)) -> List String
  name is hd tokens
  ty is "E" concat name concat "_"
  scope is env prepend ty prepend (key-for ("/type/" concat name))
  valid is fold-check (available-label (env, name), "ok", fold-check (second tokens, "is", "open"))
  rest is more tokens
  final is rest fold (scope, ty, "", valid) { state, x } state enum-step x
  enum-finish final

# A function can see its predecessors. Its own signature enters the
# next scope only when its body has returned on every path.
checked-output is fn ((output : String, phase : String)) -> String
  output
    = "bad" then "bad"
    otherwise phase

signature-ok is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String)) -> String
  input is carrier arg
  output is carrier out
  input
    = "bad" then "bad"
    otherwise checked-output (output, phase)

prefix-step is fn ((env : List String, rest : List String, symbol : String, first : String, path : String), name : String) -> (List String, List String, String, String, String)
  next is prefix-path path
  left is prefix-left (rest, first, next)
  key is projection-key (symbol, left, "%x." concat name)
  (env prepend path prepend (key-for key), tl rest, symbol, first, next)

prefix-env is fn ((env : List String, rest : List String, symbol : String, first : String, path : String)) -> List String
  env

parameter-prefixes is fn ((env : List String, first : String, names : List String, symbol : String)) -> List String
  initial is (env, tl names, symbol, first, "%arg")
  final is names fold initial { state, x } state prefix-step x
  prefix-env final

signature-env is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String), symbol : String) -> List String
  machine is carrier arg
  machine
    = "ptr" then parameter-prefixes (env, first, names, symbol)
    otherwise env

signature-input is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String)) -> String
  arg

signature-first is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String)) -> String
  first

signature-second is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String)) -> String
  right

signature-output is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String)) -> String
  out

signature-right is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String)) -> String
  find-name (env, parameter-slot right)

# Keep zero-operand calls distinct from expressions producing Unit.
unique-inputs is fn ((pubs : List String, name : String, inputs : String, mode : String)) -> String
  exists is find-name (pubs, (call-key (name, inputs)) concat "/" concat mode)
  fold-check (exists, "", "ok")

nonempty-overload is fn ((pubs : List String, name : String, inputs : String, mode : String)) -> String
  inputs
    = "ns." then "bad"
    = "param." then "bad"
    = "nullary." then "bad"
    otherwise unique-inputs (pubs, name, inputs, mode)

overload-key is fn ((pubs : List String, name : String, inputs : String, mode : String)) -> String
  first is find-name (pubs, name concat "/first")
  first
    = "" then fold-check (find-name (pubs, name), "", "ok")
    = "ns." then "bad"
    = "param." then "bad"
    = inputs then unique-inputs (pubs, name, inputs, mode)
    = "nullary." then "bad"
    otherwise nonempty-overload (pubs, name, inputs, mode)

declare-name is fn ((pubs : List String, name : String, inputs : String)) -> List String
  prior is find-name (pubs, name)
  prior
    = "function" then pubs prepend "yes" prepend (key-for ("/overloaded/" concat name))
    otherwise pubs prepend "function" prepend (key-for name) prepend inputs prepend (key-for (name concat "/first"))

completion-param is fn (name : String) -> String
  name
    = "_" then ""
    otherwise "%x." concat name concat " = or i8 %arg, 0
"

extract-parameter is fn ((machine : String, name : String, index : String)) -> String
  name
    = "_" then ""
    otherwise "%x." concat name concat " = extractvalue " concat machine concat " %arg, " concat index concat "
"

single-aggregate is fn ((machine : String, first : String)) -> String
  first
    = "_" then ""
    otherwise "%x." concat first concat " = freeze " concat machine concat " %arg
"

# TOPAL-COMPILER-TUPLE-PARAMETER-001. A mixed product can have
# struct fields surrounding an immutable pointer prefix. Project
# each prefix according to its own type, including discarded slots.
parameter-right is fn ((path : String, name : String)) -> String
  name
    = "_" then path concat ".drop"
    otherwise "%x." concat name

unpack-mixed is fn ((fields : List String, names : List String, first : String, path : String, code : String), name : String) -> (List String, List String, String, String, String)
  rest is tl names
  next is prefix-left (rest, first, prefix-path path)
  piece is extract-pair (fields-machine fields, path, next, parameter-right (path, name))
  (tl fields, rest, first, next, code concat piece)

mixed-code is fn ((fields : List String, names : List String, first : String, path : String, code : String)) -> String
  code

multiple-parameters is fn ((arg : String, machine : String, first : String, names : List String)) -> String
  rest is tl names
  rest
    Empty then (extract-parameter (machine, first, "0")) concat (extract-parameter (machine, hd names, "1"))
    Entry (one, others) then mixed-code (names fold (reversed-fields arg, names, first, "%arg", "") { state, x } state unpack-mixed x)

aggregate-parameter is fn ((arg : String, machine : String, first : String, names : List String)) -> String
  names
    Empty then single-aggregate (machine, first)
    Entry (one, rest) then multiple-parameters (arg, machine, first, names)

parameter-copy is fn ((arg : String, first : String, names : List String)) -> String
  machine is carrier arg
  machine
    = "i8" then completion-param first
    = "ptr" then parameters (first, names)
    otherwise aggregate-parameter (arg, machine, first, names)

unary-close is fn (arg : String) -> String
  arg
    = "i" then ") noinline"
    = "n" then ") noinline"
    otherwise ")"

binary-close is fn (env : List String) -> String
  measure is find-name (env, "/measure")
  measure
    = "" then ")"
    otherwise ") noinline"

input-copy is fn ((env : List String, right : String)) -> String
  right
    = ".row" then find-name (env, "/right-code")
    otherwise ""

function-head is fn ((phase : String, env : List String, first : String, names : List String, name : String, arg : String, right : String, out : String, pack : String), suffix : String) -> String
  prefix is (parameter-copy (arg, first, names)) concat (input-copy (env, right))
  start is "(" concat (typed-operand (arg, "%arg"))
  right
    = "" then start concat suffix concat (unary-close arg) concat " {
" concat prefix
    otherwise start concat ", " concat (typed-operand (find-name (env, parameter-slot right), "%x." concat right)) concat suffix concat (binary-close env) concat " {
" concat prefix

bad-file is fn (line : List String) -> (List String, List String, String, String, String, String, String, String, String, List String)
  (line, line, "bad", "", "", "", "", "", "", line)

result-load is fn ((tmp : String, value : String, ty : String)) -> String
  machine is carrier ty
  machine
    = "{ptr,ptr}" then tmp concat ".pair = call ptr @r(ptr " concat value concat ")
" concat tmp concat " = load {ptr,ptr}, ptr " concat tmp concat ".pair, align 8
"
    otherwise tmp concat " = call ptr @r(ptr " concat value concat ")
"

success-close is fn ((expected : String, ty : String, ref : String, code : String)) -> String
  payload is success-type expected
  valid is usable (payload, fold-check (ty, payload, "ok"))
  valid
    = "ok" then code concat (box-success ("%success", ref, ty)) concat "ret ptr %success
}
"
    otherwise ""

normal-close is fn ((expected : String, ty : String, ref : String, code : String)) -> String
  ty
    = expected then code concat "ret " concat (typed-operand (ty, ref)) concat "
}
"
    otherwise success-close (expected, ty, ref, code)

close-function is fn ((mode : String, expected : String, ty : String, ref : String, code : String)) -> String
  mode
    = "initial" then "
"
    = "value" then normal-close (expected, ty, ref, code)
    = "sum-end" then code concat "call void @corrupt()
unreachable
}
"
    = "factory-done" then code
    = "subject-exit" then code concat "}
"
    = "result-exited" then code concat "}
"
    = "exited" then code concat "}
"
    = "returned" then code concat "}
"
    otherwise ""

register-header is fn ((pubs : List String, key : String, mode : String, ty : String)) -> List String
  prior is find-name (pubs, key)
  typed is pubs prepend ty prepend (key-for (key concat "/" concat mode))
  prior
    = "" then typed prepend mode prepend (key-for key)
    otherwise typed

# Keep a prefix projection only when no earlier single-product
# declaration applies in that context. Infix calls still use two inputs.
pair-alias is fn ((env : List String, name : String, ty : String, inputs : String, suffix : String)) -> List String
  unary is (call-key (name, ty concat ".")) concat suffix
  prior is (find-name (env, unary)) concat (find-name (env, pair-key (name, ty, suffix)))
  prior
    = "" then env prepend inputs prepend (key-for (pair-key (name, ty, suffix)))
    otherwise env

pair-overload is fn ((env : List String, name : String, both : String, inputs : String, mode : String)) -> List String
  shared is pair-alias (env, name, both, inputs, "")
  mode
    = "static" then pair-alias (shared, name, both, inputs, "/static")
    otherwise shared

right-overload is fn ((env : List String, name : String, left : String, right : String, inputs : String, mode : String)) -> List String
  right
    = "bad" then env
    otherwise pair-overload (env, name, left concat right, inputs, mode)

pair-header is fn ((env : List String, name : String, left : String, right : String, inputs : String, mode : String)) -> List String
  left
    = "bad" then env
    otherwise right-overload (env, name, left, right, inputs, mode)

natural-parameter is fn ((env : List String, name : String, position : String, ty : String)) -> List String
  ty
    = "n" then env prepend ty prepend (key-for ("/nat-parameter/" concat position concat "/" concat name))
    otherwise env

# TOPAL-SYN-ORDER-001. A Nat argument can also use an Int
# parameter. Record each applicable shape on its first declaration
# so conversion quality cannot reorder the candidates.
infix-alias is fn ((env : List String, name : String, left : String, right : String, inputs : String, suffix : String)) -> List String
  key is infix-key (name, left, right, suffix)
  prior is find-name (env, key)
  prior
    = "" then env prepend inputs prepend (key-for key)
    otherwise env

numeric-alias is fn ((env : List String, name : String, left : String, right : String, inputs : String, mode : String)) -> List String
  pairs is pair-header (env, name, argument-member (env, left), argument-member (env, right), inputs, mode)
  shared is infix-alias (pairs, name, left, right, inputs, "")
  mode
    = "static" then infix-alias (shared, name, left, right, inputs, "/static")
    otherwise shared

right-aliases is fn ((env : List String, name : String, left : String, right : String, inputs : String, mode : String)) -> List String
  exact is numeric-alias (env, name, left, right, inputs, mode)
  right
    = "i" then numeric-alias (exact, name, left, "n", inputs, mode)
    otherwise exact

right-numeric is fn ((env : List String, name : String, left : String, right : String, inputs : String, mode : String)) -> List String
  right
    = "i" then right-aliases (env, name, left, right, inputs, mode)
    = "n" then right-aliases (env, name, left, right, inputs, mode)
    otherwise pair-header (env, name, argument-member (env, left), argument-member (env, right), inputs, mode)

binary-aliases is fn ((env : List String, name : String, left : String, right : String, inputs : String, mode : String)) -> List String
  left
    = "i" then right-aliases (right-aliases (env, name, left, right, inputs, mode), name, "n", right, inputs, mode)
    = "n" then right-aliases (env, name, left, right, inputs, mode)
    otherwise right-numeric (env, name, left, right, inputs, mode)

binary-header is fn ((env : List String, name : String, left : String, right : String, inputs : String, mode : String)) -> List String
  first is natural-parameter (env, name, "left", left)
  scope is natural-parameter (first, name, "right", right)
  binary-aliases (scope, name, left, right, inputs, mode)

register-call is fn ((env : List String, name : String, left : String, right : String, inputs : String, mode : String)) -> List String
  right
    = "" then env
    otherwise binary-header (env, name, left, right, inputs, mode)

body-context is fn ((env : List String, mode : String)) -> List String
  mode
    = "static" then env prepend mode prepend (key-for "/context")
    otherwise env

# Remember a possible direct edge without making the function visible.
# The binding is introduced only after checking the entire fallback.
edge-name is fn ((env : List String, name : String)) -> String
  callee is find-name (env, "/next/" concat name)
  callee
    = "" then name
    otherwise callee

direct-candidate is fn ((env : List String, name : String, param : String)) -> List String
  prior is find-name (env, name)
  valid is fold-check (prior, "", id-name param)
  valid
    = "ok" then env prepend param prepend (key-for "/parameter") prepend (edge-name (env, name)) prepend (key-for "/direct")
    otherwise env

direct-scope is fn ((env : List String, inputs : String, name : String, param : String)) -> List String
  inputs
    = "i." then direct-candidate (env, name, param)
    = "n." then direct-candidate (register-convention (env, find-name (env, "/function"), "fastcc "), name, param)
    otherwise env

# Only an unambiguous flat declaration can abandon a direct operand
# before ordinary overload selection. Keep the arity in the scope.
flat-shape is fn ((env : List String, right : String)) -> String
  right
    = "" then "unary"
    otherwise fold-check (product-kind (env, right), "ok", "binary")

flat-arity is fn ((env : List String, left : String, right : String)) -> String
  shape is product-kind (env, left)
  shape
    = "ok" then flat-shape (env, right)
    otherwise "indirect"

exit-arity is fn ((env : List String, name : String, left : String, right : String)) -> String
  prior is find-name (env, name)
  prior
    = "" then flat-arity (env, left, right)
    otherwise "multiple"

result-kind is fn ((valid : String, ty : String)) -> String
  ty
    = "r" then fold-check (valid, "done", "factory")
    otherwise valid

declaration-kind is fn ((valid : String, ty : String, inputs : String)) -> String
  inputs
    = "ns." then fold-check (valid, "done", "namespace-template")
    = "param." then fold-check (valid, "done", "template")
    otherwise result-kind (valid, ty)

definition-start is fn (suffix : String) -> String
  suffix
    = "" then "define internal "
    otherwise "define internal fastcc "

declared-convention is fn ((pubs : List String, symbol : String, ordinary : String)) -> String
  ordinary
    = "" then find-name (pubs, "/convention/" concat symbol)
    otherwise ordinary

private-convention is fn ((pubs : List String, symbol : String, inputs : String, ordinary : String)) -> String
  mode is inputs concat ordinary
  mode
    = "n." then "fastcc "
    otherwise declared-convention (pubs, symbol, ordinary)

# A named measure must select a parameter in this declaration. Keep
# the position, signature and convention local to the function body.
measure-header is fn ((pubs : List String, measure : String)) -> List String
  measure
    = "" then pubs
    otherwise pubs prepend measure prepend (key-for "/measure")

first-position is fn (right : String) -> String
  right
    = "" then "unary"
    otherwise "left"

measure-position is fn ((measure : String, first : String, second-name : String, left : String, right : String)) -> String
  absolute-measure is "/absolute/" concat second-name
  measure
    = "" then ""
    = "_" then "bad"
    = first then fold-check (integer-base left, "i", first-position right)
    = second-name then fold-check (integer-base right, "i", "right")
    = absolute-measure then fold-check (left, "i", fold-check (right, "i", "euclidean"))
    otherwise "bad"

measure-check is fn ((position : String, valid : String)) -> String
  position
    = "" then valid
    = "bad" then "bad"
    otherwise fold-check (valid, "done", "done")

measure-convention is fn ((position : String, ordinary : String)) -> String
  position
    = "" then ordinary
    otherwise "fastcc "

binary-measure is fn ((env : List String, name : String, position : String, left : String, right : String)) -> List String
  types is env prepend left prepend (key-for "/left-type") prepend right prepend (key-for "/right-type")
  indexed is types prepend position prepend (key-for "/position")
  inside is register-convention (indexed, find-name (env, "/function"), "fastcc ")
  direct-candidate (inside, name, find-name (env, "/measure"))

measure-scope is fn ((env : List String, name : String, position : String, left : String, right : String, param : String, other : String)) -> List String
  position
    = "" then direct-scope (env, left concat "." concat right, name, param)
    = "unary" then direct-candidate (register-convention (env, find-name (env, "/function"), "fastcc "), name, param)
    = "euclidean" then binary-measure (env prepend param prepend (key-for "/dividend") prepend other prepend (key-for "/measure"), name, position, left, right)
    otherwise binary-measure (env, name, position, left, right)

numeric-parameter is fn ((env : List String, ty : String, name : String)) -> List String
  ty
    = "q" then env prepend ty prepend (key-for ("/parameter/%x." concat name))
    = "n" then env prepend ty prepend (key-for ("/parameter/%x." concat name))
    = "b" then env prepend ty prepend (key-for ("/parameter/%x." concat name))
    = "s" then env prepend ty prepend (key-for ("/parameter/%x." concat name))
    = "i" then env prepend ty prepend (key-for ("/parameter/%x." concat name))
    otherwise env

arithmetic-boundary is fn ((env : List String, ty : String, left : String, right : String, first : String, last : String)) -> List String
  payload is success-type ty
  payload
    = "" then env
    otherwise (numeric-parameter (numeric-parameter (env, left, first), right, last)) prepend ty prepend (key-for "/arithmetic-return")

typed-declaration is fn ((pubs : List String, name : String, tokens : List String, code : String, data : String, mode : String, measure : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  nil is Empty String
  initial is ("open", measure-header (pubs prepend "//frame", measure), "", nil, "", "", "", "", "")
  final is tokens fold initial { state, x } state sig-step x
  left is signature-input final
  right is signature-right final
  inputs is left concat "." concat right
  unique is overload-key (pubs, name, inputs, mode)
  position is measure-position (measure, signature-first final, signature-second final, left, right)
  shape is declaration-kind (fold-check (unique, "ok", signature-ok final), signature-output final, inputs)
  valid is measure-check (position, shape)
  arity is exit-arity (pubs, name, left, right)
  scope is (declare-name (pubs, name, inputs)) prepend arity prepend (key-for ("/arity/" concat name))
  ty is signature-output final
  calls is register-call (scope, name, left, right, inputs, mode)
  header is register-header (calls, call-key (name, inputs), mode, ty)
  symbol is qualified-symbol (pubs, name, inputs, mode)
  bindings is (body-context (final signature-env symbol, mode)) prepend symbol prepend (key-for "/function")
  measured is measure-scope (bindings, name, position, left, right, signature-first final, signature-second final)
  checked is arithmetic-boundary (measured, ty, left, right, signature-first final, signature-second final)
  suffix is find-name (pubs, "/hidden/" concat symbol)
  convention is measure-convention (position, private-convention (pubs, symbol, inputs, signature-convention (left, right, ty)))
  declared is register-convention (header, symbol, convention)
  head-code is code concat (definition-start (suffix concat convention)) concat (carrier ty) concat " @f." concat symbol concat (final function-head suffix)
  valid
    = "template" then (declared, checked, "template", ty, "", signature-first final, code, data, "0", nil)
    = "namespace-template" then (declared, checked, "namespace-template", ty, mode, signature-first final, code, data, "0", nil)
    = "factory" then (declared, checked, "factory", ty, left, signature-first final, code, data, signature-second final, nil)
    = "done" then (declared, checked prepend "//function-start", "statements", ty, "", "", head-code, data, "0", nil)
    otherwise bad-file nil

record-field-type is fn ((ty : String, valid : String)) -> String
  ty
    = "n" then valid
    = "q" then valid
    = "C" then valid
    = "A" then valid
    = "t" then valid
    = "i" then valid
    = "0" then valid
    = "2" then valid
    = "3" then valid
    = "s" then valid
    = "b" then valid
    = "d" then valid
    = "e" then valid
    = "u" then valid
    = "I" then valid
    = "4" then valid
    = "S" then valid
    = "B" then valid
    = "U" then valid
    = "ii" then valid
    = "is" then valid
    = "si" then valid
    = "ss" then valid
    otherwise usable ((element-of ty) concat (nominal-field (ty, "E")) concat (modular-type ty) concat (collection-kind ty), valid)

# A field and an ordinary binding use the same complete classifier
# reader. Never infer an initializer from a partially consumed type.
binding-classifier is fn ((env : List String, classifier : List String)) -> String
  initial is ("output", env, "", Empty String, "", "", "", "", "")
  final is classifier fold initial { state, x } state sig-step x
  ty is signature-output final
  valid is usable (ty, signature-ok final)
  valid
    = "done" then ty
    otherwise ""

# TOPAL-COMPILER-CONTAINER-PACKAGED-FIELD-001. One complete
# classifier per operand. Only the return position admits a sequence.
package-type is fn (valid : String, ty : String) -> String
  ty
    = "7" then valid
    = "8" then valid
    = "y" then valid
    = "z" then valid
    = "v" then valid
    = "p" then valid
    = "6" then valid
    otherwise record-field-type (ty, valid)

package-output is fn ((ty : String, valid : String)) -> String
  fields is reversed-fields ty
  fields fold (usable (ty, valid)) { prior, field } prior package-type field

# TOPAL-COMPILER-PACKAGED-OPERAND-001. Validate even an unused
# default in the enclosing declaration scope, before the parameters
# exist. Its private thunk runs only for an omitted field.
field-default is fn ((pubs : List String, scope : List String, name : String, labels : List String, pending : List String, closers : List String, index : String, code : String, data : String, valid : String, field : String, tokens : List String)) -> (List String, List String, String, List String, List String, List String, String, String, String, String)
  key is package-key (name, field)
  ty is find-name (scope, key)
  symbol is ".default." concat name concat "." concat field
  outer is pubs prepend symbol prepend (key-for "/function")
  answer is simple-expr (outer, tokens, "", data, "0")
  check is fold-check (expr-type answer, ty, usable (expr-value answer, valid))
  body is "define internal fastcc " concat (carrier ty) concat " @" concat symbol concat "() {
" concat (expr-code answer) concat "ret " concat (typed-operand (ty, expr-value answer)) concat "
}
"
  updated is scope prepend ("@" concat symbol) prepend (key-for (key concat "/default"))
  (pubs, updated, name, labels, pending, closers, index, code concat body, expr-data answer, check)

# TOPAL-COMPILER-SUM-PACKAGED-FIELD-001. A named payload
# keeps the exact aggregate type of the earlier declaration.
package-field-type is fn ((pubs : List String, ty : String, syntax : String)) -> String
  size is find-name (pubs, "/sum/" concat ty)
  size
    = "" then syntax package-type ty
    otherwise syntax

package-action is fn ((ty : String, missing : String)) -> String
  ty
    = "ns" then "namespace"
    = "f" then "namespace"
    otherwise missing

package-method is fn ((valid : String, label : String)) -> String
  label
    = "" then valid
    otherwise fold-check (valid, "ok", "special")

package-classifier is fn ((pubs : List String, tokens : List String)) -> String
  special is fold-check (second tokens, "", hd tokens)
  special
    = "Scope" then "ns"
    = "Function" then "f"
    otherwise binding-classifier (pubs, tokens)

package-default is fn ((pubs : List String, ty : String, source : String)) -> String
  op is symbolic-operation source
  tag is find-name (pubs, "/identity/" concat op)
  ty
    = "ns" then fold-check (source, "root", source)
    otherwise usable (tag, "@observed." concat tag)

closed-field is fn ((operand : String, valid : String)) -> String
  operand
    = "bad" then "bad"
    otherwise usable (operand, valid)

snapshot-field is fn ((pubs : List String, scope : List String, name : String, labels : List String, index : String, code : String, data : String, syntax : String, field : String, missing : String, tokens : List String)) -> (List String, List String, String, List String, List String, List String, String, String, String, String)
  key is "/package-scope/" concat name
  valid is fold-check (find-name (scope, key), "", syntax)
  next is scope prepend field prepend (key-for key)
  ty is find-name (scope, package-key (name, field))
  operand is package-default (pubs, ty, hd tokens)
  closed is fold-check (second tokens, "", closed-field (operand, valid))
  updated is next prepend operand prepend (key-for ((package-key (name, field)) concat "/default"))
  nil is Empty String
  missing
    = "" then (pubs, updated, name, labels prepend field, nil, nil, index concat "p", code, data, closed)
    otherwise (pubs, next, name, labels prepend field, nil, nil, index concat "p", code, data, valid)

package-member is fn ((pubs : List String, scope : List String, name : String, labels : List String, pending : List String, closers : List String, index : String, code : String, data : String, valid : String)) -> (List String, List String, String, List String, List String, List String, String, String, String, String)
  parts is cut-at (ordered pending, "default")
  header is before-tokens parts
  label is hd header
  key is package-key (name, label)
  ty is package-classifier (pubs, skip-two header)
  syntax is fold-check (second header, ":", fold-check (id-name label, "ok", valid))
  check is fold-check (find-name (scope, key), "", package-field-type (pubs, ty, syntax))
  typed is scope prepend ty prepend (key-for key)
  fields is typed prepend label prepend (key-for (package-key (name, "/" concat index)))
  missing is split-remaining parts
  selection is package-action (ty, missing)
  selection
    = "namespace" then snapshot-field (pubs, fields, name, labels, index, code, data, fold-check (find-name (scope, key), "", syntax), label, missing, after-tokens parts)
    = "" then field-default (pubs, fields, name, labels prepend label, Empty String, closers, index concat "p", code, data, check, label, after-tokens parts)
    otherwise (pubs, fields, name, labels prepend label, Empty String, closers, index concat "p", code, data, check)

# A field default following Int or Nat is a delimiter here.
# Drop only its speculative numeric conversion position.
package-prefix is fn (pending : List String) -> List String
  marker is third pending
  marker
    = "/check" then more pending
    otherwise pending

package-field is fn ((pubs : List String, scope : List String, name : String, labels : List String, pending : List String, closers : List String, index : String, code : String, data : String, valid : String), x : String) -> (List String, List String, String, List String, List String, List String, String, String, String, String)
  token is traversal-delimiter (closers, x)
  token
    = "," then package-member (pubs, scope, name, labels, pending, closers, index, code, data, valid)
    = "default" then (pubs, scope, name, labels, (package-prefix pending) prepend x, closers, index, code, data, valid)
    = ")" then (pubs, scope, name, labels, pending, closers, index, code, data, "bad")
    otherwise (pubs, scope, name, labels, pending prepend x, traversal-stack (closers, x), index, code, data, valid)

package-parameters is fn ((scope : List String, name : String, params : String, local : List String, valid : String), label : String) -> (List String, String, String, List String, String)
  ty is find-name (scope, package-key (name, label))
  operand is typed-operand (ty, "%x." concat label)
  check is fold-check (vacant (local, label), "ok", valid)
  (scope, name, pattern-append (params, operand), field-scope (local, label, ty), check)

package-head is fn ((scope : List String, name : String, params : String, local : List String, valid : String), frame : List String) -> (List String, List String, String, String, String, String, String, String, String, List String)
  ty is hd frame
  code is second frame
  data is third frame
  suffix is find-name (scope, "/hidden/" concat name)
  header is code concat "define internal fastcc " concat (carrier ty) concat " @f." concat name concat "(" concat params concat suffix concat ") {
"
  bindings is local prepend name prepend (key-for "/function") prepend "//function-start"
  label is find-name (scope, "/package-scope/" concat name)
  action is package-method (valid, label)
  action
    = "ok" then (scope, bindings, "statements", ty, "", "", header, data, "0", Empty String)
    = "special" then (scope, bindings, "snapshot-template", ty, "", name, code, data, "0", Empty String)
    otherwise bad-file frame

package-definition is fn ((pubs : List String, scope : List String, name : String, labels : List String, pending : List String, closers : List String, index : String, code : String, data : String, valid : String), ty : String) -> (List String, List String, String, String, String, String, String, String, String, List String)
  names is labels fold (scope prepend "//end-package") { state, label } state prepend label
  header is names prepend ("//package/" concat name) prepend ty prepend (key-for (package-key (name, "/result")))
  declared is header prepend "packaged" prepend (key-for name)
  shape is fold-check (hd closers, "", package-output (ty, valid))
  check is usable (hd labels, shape)
  initial is (declared, name, "", pubs, check)
  final is (ordered labels) fold initial { state, x } state package-parameters x
  final package-head ((Empty String) prepend data prepend code prepend ty)

package-declaration is fn ((pubs : List String, name : String, tokens : List String, code : String, data : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  parts is cut-at (skip-two tokens, "->")
  reversed is ordered (before-tokens parts)
  fields is ordered (skip-two reversed)
  ty is binding-classifier (pubs, after-tokens parts)
  nil is Empty String
  syntax is fold-check (hd reversed, ")", fold-check (second reversed, ")", vacant (pubs, name)))
  initial is (pubs, pubs, name, nil, nil, nil, "p", code, data, syntax)
  final is fields fold initial { state, x } state package-field x
  complete is package-member final
  complete package-definition ty

default-marker is fn (prior : String, token : String) -> String
  token
    = "Decreases" then "measured"
    = "Scope" then "named"
    = "Function" then "named"
    = "default" then "named"
    otherwise prior

record-store is fn ((scope : List String, key : String, ty : String, ref : String)) -> List String
  scope prepend ty prepend (key-for key) prepend ref prepend (key-for ("/operand/" concat key))

# TOPAL-COMPILER-RECORD-BOUNDARY-001. A structural key includes the
# exact classifier of every labeled field, even when two fields have
# the same machine type. Reuse the checked field grammar but exclude
# defaults and bind no field names in the function's lexical scope.
layout-field is fn ((scope : List String, name : String, identity : String, types : String, order : String, index : String), label : String) -> (List String, String, String, String, String, String)
  key is package-key (name, label)
  ty is find-name (scope, key)
  indexed is scope prepend (decimal index) prepend (key-for (key concat "/index"))
  (indexed, name, identity concat "/" concat label concat ":" concat ty, pattern-append (types, carrier ty), order concat ", i32", increment index)

layout-record-end is fn ((scope : List String, name : String, identity : String, types : String, order : String, index : String), valid : String) -> List String
  key is package-key (name, "/shape")
  machine is "{" concat types concat order concat "}"
  descriptor is scope prepend machine prepend (key-for (key concat "/machine"))
  valid
    = "ok" then descriptor prepend identity prepend (key-for key)
    otherwise Empty String

record-descriptor is fn ((pubs : List String, scope : List String, name : String, labels : List String, pending : List String, closers : List String, index : String, code : String, data : String, valid : String)) -> List String
  canonical is labels fold (Empty String) { out, label } add-capture (out, label)
  fields is remember-body (scope, "/schema/" concat name, canonical)
  check is fold-check (code, "", fold-check (hd closers, "", usable (hd labels, valid)))
  initial is (fields, name, "", "", "", "0")
  final is canonical fold initial { state, x } state layout-field x
  final layout-record-end check

record-classifier is fn ((pubs : List String, name : String, tokens : List String)) -> List String
  reversed is ordered (skip-two tokens)
  fields is ordered (tl reversed)
  opening is fold-check (hd tokens, "Record", fold-check (second tokens, "(", "ok"))
  syntax is fold-check (hd reversed, ")", opening)
  nil is Empty String
  initial is (pubs, pubs, name, nil, nil, nil, "p", "", "", syntax)
  final is fields fold initial { state, x } state package-field x
  record-descriptor (package-member final)

record-machine is fn ((scope : List String, name : String)) -> String
  find-name (scope, package-key (name, "/shape/machine"))

record-keys is fn ((scope : List String, name : String)) -> List String
  before-tokens (anonymous-record (scope, "/schema/" concat name))

record-projection is fn ((schema : List String, local : List String, name : String, destination : String, operand : String, prefix : String, code : String), label : String) -> (List String, List String, String, String, String, String, String)
  key is package-key (name, label)
  index is find-name (schema, key concat "/index")
  ref is prefix concat "." concat index
  binding is record-store (local, record-key (destination, label), find-name (schema, key), ref)
  line is ref concat " = extractvalue " concat operand concat ", " concat index concat "
"
  (schema, binding, name, destination, operand, prefix, code concat line)

projected-record is fn ((schema : List String, local : List String, name : String, destination : String, operand : String, prefix : String, code : String)) -> (List String, String)
  (local prepend "record" prepend (key-for destination), code)

project-record is fn ((schema : List String, local : List String, name : String, destination : String, source : String, code : String)) -> (List String, String)
  labels is record-keys (schema, name)
  operand is (record-machine (schema, name)) concat " " concat source
  initial is (schema, local, name, destination, operand, source concat ".field", code)
  final is labels fold initial { state, x } state record-projection x
  projected-record final

record-output is fn ((pubs : List String, schema : List String, name : String, tokens : List String)) -> String
  result is hd tokens
  result
    = "Record" then fold-check (find-name (record-classifier (pubs, name, tokens), package-key (name, "/shape")), find-name (schema, package-key (name, "/shape")), "record")
    otherwise binding-classifier (pubs, tokens)

record-carrier is fn ((ty : String, machine : String)) -> String
  ty
    = "record" then machine
    otherwise carrier ty

record-header is fn ((local : List String, code : String), frame : List String) -> (List String, List String, String, String, String, String, String, String, String, List String)
  ty is hd frame
  parameter is second frame
  data is third frame
  declared is more frame
  ty
    = "record" then (declared, local, "record-body", ty, parameter, "", code, data, "0", Empty String)
    otherwise (declared, local prepend "//function-start", "statements", ty, "", "", code, data, "0", Empty String)

record-result-check is fn ((ty : String, valid : String)) -> String
  ty
    = "record" then valid
    otherwise record-field-type (ty, valid)

record-declaration is fn ((pubs : List String, name : String, tokens : List String, code : String, data : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  parameter is second tokens
  parts is cut-at (more tokens, "->")
  reversed is ordered (before-tokens parts)
  schema is record-classifier (pubs, name, ordered (tl reversed))
  machine is record-machine (schema, name)
  ty is record-output (pubs, schema, name, after-tokens parts)
  result is record-carrier (ty, machine)
  suffix is find-name (pubs, "/hidden/" concat name)
  header is code concat "define internal fastcc " concat result concat " @f." concat name concat "(" concat machine concat " %arg" concat suffix concat ") {
"
  signature is schema prepend ty prepend (key-for (package-key (name, "/result")))
  declared is signature prepend "record-function" prepend (key-for name)
  local is pubs prepend name prepend (key-for "/function") prepend machine prepend (key-for "/record-input")
  syntax is fold-check (hd tokens, "(", fold-check (third tokens, ":", fold-check (hd reversed, ")", vacant (pubs, name))))
  unique is fold-check (vacant (pubs, parameter), "ok", syntax)
  valid is record-result-check (ty, usable (machine, unique))
  valid
    = "ok" then (project-record (schema, local, name, parameter, "%arg", header)) record-header (declared prepend data prepend parameter prepend ty)
    otherwise bad-file tokens

# For a returned input the original aggregate already carries every
# display index. No reconstruction in classifier order is permissible.
record-body is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  machine is find-name (env, "/record-input")
  check is fold-check (third line, "", fold-check (second line, subject-ty, "ok"))
  check
    = "ok" then (pubs, env, "returned", result-ty, "", "", body concat "ret " concat machine concat " %arg
", globals, stamp, Empty String)
    otherwise bad-file line

declaration-form is fn ((kind : String, form : String)) -> String
  form
    = "measured" then form
    otherwise kind

only-measure is fn ((token : String, end : String)) -> String
  end
    = "" then token
    otherwise ""

measure-name is fn (tokens : List String) -> String
  first is hd tokens
  first
    = "(" then only-measure (second tokens, fold-check (third tokens, ")", hd (more tokens)))
    otherwise only-measure (first, second tokens)

absolute-parameter is fn (tokens : List String) -> String
  valid is fold-check (hd tokens, "(", fold-check (hd (more tokens), ")", second (more tokens)))
  name is only-measure (third tokens, valid)
  spelling is id-name name
  spelling
    = "ok" then "/absolute/" concat name
    otherwise ""

checked-measure is fn (tokens : List String) -> String
  unary is second tokens
  name is measure-name tokens
  spelling is id-name name
  unary
    = "absolute" then absolute-parameter tokens
    otherwise only-measure (name, fold-check (spelling, "ok", ""))

measured-declaration is fn ((pubs : List String, name : String, tokens : List String, code : String, data : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  parts is cut-at (tokens, "Decreases")
  prior is ordered (before-tokens parts)
  measure is checked-measure (after-tokens parts)
  valid is fold-check (hd prior, ":", usable (measure, "ok"))
  valid
    = "ok" then typed-declaration (pubs, name, ordered (tl prior), code, data, "ordinary", measure)
    otherwise bad-file tokens

ordinary-declaration is fn ((pubs : List String, name : String, tokens : List String, code : String, data : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  named is find-name (pubs, "/named-call/" concat name)
  form is tokens fold named { state, x } state default-marker x
  kind is fold-check (hd tokens, "(", fold-check (second tokens, "(", form))
  dispatch is declaration-form (kind, form)
  dispatch
    = "measured" then measured-declaration (pubs, name, tokens, code, data)
    = "named" then package-declaration (pubs, name, tokens, code, data)
    otherwise typed-declaration (pubs, name, tokens, code, data, "ordinary", "")

# TOPAL-COMPILER-FUNCTION-CAPTURE-PARAMETER-001. Reuse the
# positional argument checker for (Function, value). Retain a
# distinct declaration marker, since its hidden arguments follow
# both source parameters and its body may forward the operation.
callable-header is fn ((pubs : List String, name : String, tokens : List String, code : String, data : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  parts is cut-at (tokens, "->")
  args is before-tokens parts
  input is more args
  right is third input
  valid is fold-check (third args, ":", fold-check (second input, ",", id-name right))
  shape is fold-check (split-remaining (cut-at (args, "default")), "default", valid)
  key is "/operation-input/" concat name
  scope is pubs prepend right prepend (key-for key)
  start is (Empty String) prepend "("
  group is (prepend-all (start, args)) prepend ")" prepend "->"
  header is ordered (prepend-all (group, after-tokens parts))
  shape
    = "ok" then package-declaration (scope, name, header, code, data)
    otherwise bad-file tokens

callable-shape is fn ((shape : String, form : String)) -> String
  shape
    = "Function" then form
    otherwise shape

dispatch-declaration is fn ((pubs : List String, name : String, tokens : List String, code : String, data : String, shape : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  form is fold-check (second (more tokens), ",", shape)
  action is callable-shape (shape, form)
  action
    = "Function" then callable-header (pubs, name, tokens, code, data)
    = "Record" then record-declaration (pubs, name, tokens, code, data)
    otherwise ordinary-declaration (pubs, name, tokens, code, data)

declare is fn ((pubs : List String, name : String, tokens : List String, code : String, data : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  prefix is hd tokens
  shape is fold-check (prefix, "(", hd (more tokens))
  prefix
    = "static" then typed-declaration (pubs, name, tl tokens, code, data, "static", "")
    = "(" then dispatch-declaration (pubs, name, tokens, code, data, shape)
    otherwise ordinary-declaration (pubs, name, tokens, code, data)

new-function is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  prior is close-function (mode, result-ty, subject-ty, value, body)
  name is hd line
  a is fold-check (second line, "is", id-name name)
  b is fold-check (third line, "fn", a)
  valid is usable (prior, b)
  valid
    = "ok" then declare (pubs, name, more line, prior, globals)
    otherwise bad-file line

binding-name is fn ((env : List String, name : String)) -> String
  name
    = "_" then "discard"
    otherwise vacant (env, name)

binding-check is fn ((expected : String, actual : String, check : String)) -> String
  expected
    = "" then check
    = actual then fold-check (check, "ok", "ok")
    otherwise "bad"

# TOPAL-TYPE-OPTIONAL-CONTEXT-001. Only a classified binding or a
# function result supplies the payload type for a bare None.
absent-result is fn ((expected : String, inner : String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  inner
    = "" then ("bad", "", "", "", "")
    otherwise (expected, "null", body, globals, stamp)

expected-entry is fn ((env : List String, line : List String, body : String, globals : String, stamp : String, expected : String)) -> (String, String, String, String, String)
  item is element-of expected
  nil is Empty String
  initial is (env, nil prepend expected, "entry-open", "", body, globals, stamp)
  tokens is tl line
  final is tokens fold initial { state, x } state expression-step x
  item
    = "" then ("bad", "", "", "", "")
    otherwise end-expr final

natural-evidence is fn (token : String) -> String
  token
    = "/absolute" then "yes"
    otherwise natural-digits (integer-value token)

natural-form is fn ((line : List String, token : String)) -> String
  head is hd line
  head
    = "absolute" then fold-check (third line, "", "/absolute")
    otherwise token

natural-value is fn ((ty : String, value : String, body : String, globals : String, stamp : String), token : String) -> (String, String, String, String, String)
  evidence is fold-check (ty, "i", natural-evidence token)
  evidence
    = "yes" then ("n", value, body, globals, stamp)
    otherwise (ty, value, body, globals, stamp)

ratio-context is fn ((ty : String, value : String, body : String, globals : String, stamp : String), env : List String) -> (String, String, String, String, String)
  base is finite-domain (env, value, integer-base ty)
  tmp is "%r" concat stamp
  base
    = "i" then ("q", tmp, body concat (embed-integer (tmp, value)), globals, increment stamp)
    otherwise (ty, value, body, globals, stamp)

classified-character is fn ((ty : String, value : String, body : String, globals : String, stamp : String), proof : String) -> (String, String, String, String, String)
  ty
    = "s" then (checked-character proof, value, body, globals, stamp)
    otherwise (ty, value, body, globals, stamp)

character-evidence is fn ((env : List String, line : List String)) -> String
  literal is fold-check (hd line, q"""q, fold-check (third line, "", second line))
  one-cluster (find-name (env, "/utf/" concat literal))

scalar-expression is fn ((env : List String, line : List String, body : String, globals : String, stamp : String, expected : String, token : String)) -> (String, String, String, String, String)
  expected
    = "2" then (expression (env, line, body, globals, stamp)) classified-character (character-evidence (env, line))
    = "q" then (expression (env, line, body, globals, stamp)) ratio-context env
    = "v" then (expression (env, line, body, globals, stamp)) ratio-context env
    = "z" then (expression (env, line, body, globals, stamp)) natural-value (natural-form (line, token))
    = "n" then (expression (env, line, body, globals, stamp)) natural-value (natural-form (line, token))
    otherwise expression (env, line, body, globals, stamp)

# TOPAL-NUM-INFINITY-001. A direction needs a single expected
# domain. Store its reserved spelling outside the finite digits.
# An infinite Rational has the same denominator-one wrapper as
# an exact integral embedding, constructed in the current frame.
infinite-value is fn ((env : List String, expected : String, token : String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  ref is constant-name (env, "@infinity.", stamp)
  data is globals concat ref concat " = " concat (encode token)
  next is increment stamp
  expected
    = "i" then ("i", ref, body, data, next)
    = "n" then (fold-check (token, "+Infinity", "n"), ref, body, data, next)
    = "q" then ("i", ref, body, data, next) ratio-context env
    otherwise ("bad", "", "", "", "")

contextual-value is fn ((env : List String, line : List String, body : String, globals : String, stamp : String, expected : String)) -> (String, String, String, String, String)
  only is fold-check (second line, "", hd line)
  only
    = "+Infinity" then infinite-value (env, expected, only, body, globals, stamp)
    = "-Infinity" then infinite-value (env, expected, only, body, globals, stamp)
    = "None" then absent-result (expected, payload-of expected, body, globals, stamp)
    = "Empty" then absent-result (expected, element-of expected, body, globals, stamp)
    otherwise scalar-expression (env, line, body, globals, stamp, expected, only)

plain-expression is fn ((env : List String, line : List String, body : String, globals : String, stamp : String, expected : String)) -> (String, String, String, String, String)
  constructor is hd line
  constructor
    = "Entry" then expected-entry (env, line, body, globals, stamp, expected)
    otherwise contextual-value (env, line, body, globals, stamp, expected)

# TOPAL-NUM-RATIONAL-INT-EXACT-001. Prove a zero remainder
# before projecting the canonical numerator. Only the immediately
# classified initializer can use this proof. Never use a machine
# integer to decide divisibility or truncate a dynamic value.
proof-digit is fn ((digit : String, borrow : String)) -> (String, String)
  digit
    = "0" then ("9", "0")
    = "1" then ("0", borrow)
    = "2" then ("1", borrow)
    = "3" then ("2", borrow)
    = "4" then ("3", borrow)
    = "5" then ("4", borrow)
    = "6" then ("5", borrow)
    = "7" then ("6", borrow)
    = "8" then ("7", borrow)
    otherwise ("8", borrow)

proof-place is fn ((digit : String, borrow : String), prior : String) -> (String, String)
  (digit concat prior, borrow)

proof-next is fn ((digits : String, borrow : String), remaining : List String) -> (List String, String, String)
  (remaining, digits, borrow)

proof-column is fn ((right : List String, prior : String, borrow : String), digit : String) -> (List String, String, String)
  ticks is borrow concat (zero-run (hd right))
  final is (unicode-scalar-characters ticks) fold (digit, "") { state, ch } proof-digit state
  (final proof-place prior) proof-next (tl right)

proof-difference is fn ((right : List String, digits : String, borrow : String)) -> String
  extra is (hd right) concat borrow
  extra
    = "" then digits
    otherwise ""

proof-residue is fn ((right : List String, prior : String), smaller : String) -> (List String, String, String)
  smaller
    = "" then (right, prior, "done")
    otherwise (right, smaller, "")

proof-subtract is fn ((right : List String, prior : String, phase : String)) -> (List String, String, String)
  reversed is reverse-text prior
  final is (unicode-scalar-characters reversed) fold (right, "", "") { state, ch } state proof-column ("" concat ch)
  (right, prior) proof-residue (proof-difference final)

proof-attempt is fn ((right : List String, prior : String, phase : String)) -> (List String, String, String)
  phase
    = "done" then (right, prior, phase)
    otherwise proof-subtract (right, prior, phase)

proof-trim is fn (prior : String, digit : String) -> String
  next is prior concat digit
  next
    = "0" then ""
    otherwise next

# Given 0 <= r < d, appending one digit gives 10*r + k < 10*d.
# Stop on underflow or after nine successful subtractions.
proof-reduce is fn ((right : List String, prior : String, phase : String), digit : String) -> (List String, String, String)
  ticks is "123456789"
  rest is (unicode-scalar-characters prior) fold "" { state, ch } state proof-trim ("" concat ch)
  initial is (right, rest concat digit, "")
  (unicode-scalar-characters ticks) fold initial { state, ch } proof-attempt state

proof-remainder is fn ((right : List String, rest : String, phase : String)) -> String
  nonzero is (unicode-scalar-characters rest) fold "0" { state, ch } state fraction-nonzero ("" concat ch)
  fold-check (nonzero, "0", "ok")

proof-magnitude is fn (digits : String, ch : String) -> String
  ch
    = "-" then digits
    otherwise digits concat ch

checked-remainder is fn (left : String, right : List String) -> String
  initial is (right, "", "")
  final is (unicode-scalar-characters left) fold initial { state, ch } state proof-reduce ("" concat ch)
  proof-remainder final

prove-divisible is fn (numerator : String, denominator : String) -> String
  left is (unicode-scalar-characters numerator) fold "" { state, ch } state proof-magnitude ("" concat ch)
  digits is (unicode-scalar-characters denominator) fold "" { state, ch } state proof-magnitude ("" concat ch)
  right is (unicode-scalar-characters digits) fold (Empty String) { state, ch } state prepend ("" concat ch)
  valid is usable (left, digits)
  valid
    = "" then "bad"
    = "bad" then "bad"
    = "0" then "bad"
    otherwise left checked-remainder right

prove-literal is fn (parts : List String) -> String
  (hd parts) prove-divisible (second parts)

prove-construction is fn ((line : List String, tail : List String)) -> String
  finish is fold-check (third tail, ")", hd (more tail))
  closed is fold-check (hd tail, ",", finish)
  closed
    = "" then (integer-value (third line)) prove-divisible (integer-value (second tail))
    otherwise "bad"

prove-product is fn (line : List String) -> String
  marker is third line
  marker
    = "/make" then prove-construction ((skip-two (more line)) prepend "(" prepend "Rational", more (more line))
    otherwise prove-construction (line, more line)

prove-ratio is fn (line : List String) -> String
  start is second line
  start
    = "(" then prove-product line
    otherwise fold-check (third line, "", usable (integer-value start, "ok"))

prove-plain-quotient is fn (line : List String) -> String
  end is fold-check (second line, "/", hd (more line))
  end
    = "" then (integer-value (hd line)) prove-divisible (integer-value (third line))
    otherwise "bad"

prove-quotient is fn (line : List String) -> String
  marker is third line
  marker
    = "/site" then prove-plain-quotient ((skip-two (more line)) prepend (second line) prepend (hd line))
    otherwise prove-plain-quotient line

prove-initializer is fn ((line : List String, single : String)) -> String
  single
    = "single" then prove-literal (decimal-parts (hd line))
    otherwise prove-quotient line

integer-proof is fn (line : List String) -> String
  first is hd line
  single is fold-check (second line, "", "single")
  first
    = "Rational" then prove-ratio line
    otherwise prove-initializer (line, single)

exact-binding is fn ((value : String, body : String, globals : String, stamp : String, line : List String)) -> (String, String, String, String, String)
  proof is integer-proof line
  tmp is "%r" concat stamp
  code is body concat tmp concat " = call ptr @left(ptr " concat value concat ")
"
  proof
    = "ok" then ("i", tmp, code, globals, increment stamp)
    otherwise ("bad", "", "", "", "")

int-initializer is fn ((ty : String, value : String, body : String, globals : String, stamp : String), line : List String) -> (String, String, String, String, String)
  ty
    = "q" then exact-binding (value, body, globals, stamp, line)
    otherwise (ty, value, body, globals, stamp)

result-contract is fn ((ty : String, value : String, body : String, globals : String, stamp : String), expected : String) -> (String, String, String, String, String)
  payload is success-type expected
  valid is usable (payload, fold-check (ty, payload, "ok"))
  tmp is "%success." concat stamp
  valid
    = "ok" then (expected, tmp, body concat (box-success (tmp, value, ty)), globals, increment stamp)
    otherwise (ty, value, body, globals, stamp)

# TOPAL-TYPE-RESULT-PROJECT-001. A matching classified binding
# inside a function with the same code vocabulary unwraps success
# only after testing the tag. Return the original Result on failure.
project-success is fn ((value : String, body : String, globals : String, stamp : String, payload : String, contract : String)) -> (String, String, String, String, String)
  tmp is "%r" concat stamp
  code is body concat tmp concat ".tag = load i64, ptr " concat value concat ", align 8
" concat tmp concat ".failed = icmp eq i64 " concat tmp concat ".tag, 1
br i1 " concat tmp concat ".failed, label %propagate." concat stamp concat ", label %project." concat stamp concat "
propagate." concat stamp concat ":
ret ptr " concat value concat "
project." concat stamp concat ":
" concat (result-load (tmp, value, payload))
  contract
    = "" then ("bad", "", "", "", "")
    otherwise (payload, tmp, code, globals, increment stamp)

binding-projection is fn ((ty : String, value : String, body : String, globals : String, stamp : String), contract : String) -> (String, String, String, String, String)
  project-success (value, body, globals, stamp, success-type ty, contract)

bound-operand is fn ((env : List String, line : List String, body : String, globals : String, stamp : String, expected : String)) -> (String, String, String, String, String)
  answer is plain-expression (env, line, body, globals, stamp, expected)
  payload is success-type (expr-type answer)
  payload
    = "" then answer
    = expected then answer binding-projection (find-name (env, "/arithmetic-return"))
    otherwise answer

ordinary-binding is fn ((env : List String, line : List String, body : String, globals : String, stamp : String, expected : String)) -> (String, String, String, String, String)
  answer is bound-operand (env, line, body, globals, stamp, expected)
  expected
    = "i" then answer int-initializer line
    = "y" then answer result-contract expected
    = "z" then answer result-contract expected
    = "v" then answer result-contract expected
    = "p" then answer result-contract expected
    = "6" then answer result-contract expected
    otherwise answer

# TOPAL-NUM-RATIONAL-INT-VALIDATE-001. A dynamic initializer
# needs the same check as an explicit Int constructor followed
# by a classified success projection. Preserve closed diagnostics.
initializer-site is fn ((env : List String, line : List String)) -> List String
  token is hd (more line)
  input is find-name (env, "/parameter/" concat (local-reference (env, token)))
  result is find-name (env, "/arithmetic-return")
  valid is usable (input, fold-check (result, "y", "ok"))
  valid
    = "ok" then (tl line) prepend result
    otherwise Empty String

validate-initializer is fn ((ty : String, value : String, body : String, globals : String, stamp : String), line : List String) -> (String, String, String, String, String)
  tmp is "%r" concat stamp
  code is body concat (validation-call (tmp, "i", value, second line, third line))
  project-success (tmp, code, globals, increment stamp, "i", hd line)

located-initializer is fn ((env : List String, line : List String, body : String, globals : String, stamp : String, expected : String)) -> (String, String, String, String, String)
  answer is bound-operand (env, more line, body, globals, stamp, expected)
  actual is expr-type answer
  actual
    = "q" then answer validate-initializer (initializer-site (env, line))
    otherwise answer

binding-expression is fn ((env : List String, line : List String, body : String, globals : String, stamp : String, expected : String)) -> (String, String, String, String, String)
  first is hd line
  first
    = "/narrow" then located-initializer (env, line, body, globals, stamp, expected)
    otherwise ordinary-binding (env, line, body, globals, stamp, expected)

# TOPAL-EXEC-BLOCK-001 and TOPAL-COMPILER-BLOCK-001. Compile each
# initializer against its incoming scope. A child scope stores the
# checked type and the SSA operand separately and is never exported.
block-name is fn ((env : List String, name : String)) -> String
  name
    = "_" then "discard"
    = "" then "unit"
    otherwise fold-check (find-name (env, "/local/" concat name), "", id-name name)

block-check is fn ((kind : String, ty : String, expected : String)) -> String
  kind
    = "unit" then fold-check (ty, "u", "discard")
    otherwise binding-check (expected, ty, kind)

block-bind is fn ((env : List String, name : String, rhs : List String, body : String, globals : String, stamp : String, expected : String)) -> (List String, String, List String, String, String, String)
  answer is binding-expression (env, rhs, body, globals, stamp, expected)
  ty is expr-type answer
  ref is expr-value answer
  valid is usable (ref, block-check (block-name (env, name), ty, expected))
  nil is Empty String
  inner is env prepend ty prepend (key-for name) prepend ref prepend (key-for ("/local/" concat name)) prepend "//block"
  valid
    = "ok" then (inner, "ok", nil, expr-code answer, expr-data answer, expr-stamp answer)
    = "discard" then (env, "ok", nil, expr-code answer, expr-data answer, expr-stamp answer)
    otherwise (env, "bad", nil, "", "", "")

block-typed is fn ((env : List String, line : List String, body : String, globals : String, stamp : String)) -> (List String, String, List String, String, String, String)
  parts is cut-at (skip-two line, "is")
  classifier is before-tokens parts
  nil is Empty String
  initial is ("output", env, "", nil, "", "", "", "", "")
  final is classifier fold initial { state, x } state sig-step x
  ty is signature-output final
  valid is usable (ty, signature-ok final)
  valid
    = "done" then block-bind (env, hd line, after-tokens parts, body, globals, stamp, ty)
    otherwise (env, "bad", nil, "", "", "")

block-line is fn ((env : List String, line : List String, body : String, globals : String, stamp : String)) -> (List String, String, List String, String, String, String)
  op is second line
  op
    = "is" then block-bind (env, hd line, skip-two line, body, globals, stamp, "")
    = ":" then block-typed (env, line, body, globals, stamp)
    otherwise block-bind (env, "", line, body, globals, stamp, "")

block-step is fn ((env : List String, phase : String, pending : List String, body : String, globals : String, stamp : String), x : String) -> (List String, String, List String, String, String, String)
  token is fold-check (phase, "ok", x)
  token
    = "/line" then block-line (env, ordered pending, body, globals, stamp)
    otherwise (env, phase, pending prepend x, body, globals, stamp)

block-end is fn ((env : List String, phase : String, pending : List String, body : String, globals : String, stamp : String), expected : String) -> (String, String, String, String, String)
  phase
    = "ok" then plain-expression (env, ordered pending, body, globals, stamp, expected)
    otherwise ("bad", "", "", "", "")

block-value is fn ((env : List String, line : List String, body : String, globals : String, stamp : String, expected : String)) -> (String, String, String, String, String)
  nil is Empty String
  reversed is ordered (tl line)
  tokens is ordered (tl reversed)
  valid is fold-check (hd reversed, "}", "ok")
  initial is (env, valid, nil, body, globals, stamp)
  final is tokens fold initial { state, x } state block-step x
  tokens
    Empty then ("u", "@unit", body, globals, stamp)
    Entry (one, rest) then final block-end expected

expected-expression is fn ((env : List String, line : List String, body : String, globals : String, stamp : String, expected : String)) -> (String, String, String, String, String)
  first is hd line
  first
    = "{" then block-value (env, line, body, globals, stamp, expected)
    otherwise plain-expression (env, line, body, globals, stamp, expected)

local-initializer is fn ((env : List String, line : List String, body : String, globals : String, stamp : String, expected : String)) -> (String, String, String, String, String)
  first is hd line
  first
    = "{" then block-value (env, line, body, globals, stamp, expected)
    otherwise binding-expression (env, line, body, globals, stamp, expected)

initialized-binding is fn ((local : List String, mode : String, name : String, ty : String)) -> List String
  mode
    = "root" then local prepend ty prepend (key-for (live-key (".root", name))) prepend name prepend "//root-data"
    otherwise local

local-binding is fn ((env : List String, name : String, ty : String, ref : String, mode : String)) -> List String
  local is env prepend ty prepend (key-for name)
  ty
    = "f" then local prepend ref prepend (key-for ("/source/%x." concat name)) prepend "yes" prepend (key-for "/callable")
    otherwise initialized-binding (local, mode, name, ty)

# A checked immutable initializer already has an operand in this
# frame. Keep the binding in scope and reuse its SSA value. Root and
# captured values can cross frames, so retain their named transports.
reusable-local is fn ((env : List String, valid : String)) -> String
  status is (find-name (env, "/locals")) concat valid
  status
    = "reuseok" then "reuse"
    otherwise valid

binding-form is fn ((env : List String, mode : String, ty : String, valid : String)) -> String
  combination is mode concat "." concat ty
  combination
    = "statements.s" then reusable-local (env, valid)
    = "statements.l" then reusable-local (env, valid)
    otherwise valid

# TOPAL-COMPILER-CHARACTER-OBSERVATION-001. Carry the exact text
# independently of its runtime operand. A colon distinguishes the
# known empty String from the absence of a proof.
text-tail is fn ((phase : String, out : String), ch : String) -> (String, String)
  phase
    = "" then ("text", out)
    otherwise (phase, out concat ch)

tail-text is fn ((phase : String, out : String)) -> String
  out

unmarked-text is fn (raw : String) -> String
  final is (unicode-scalar-characters raw) fold ("", "") { state, ch } state text-tail ("" concat ch)
  tail-text final

known-text is fn ((env : List String, xs : List String)) -> String
  head is hd xs
  field is second xs
  ty is find-name (env, head)
  key is record-key (head, field)
  ref is find-name (env, "/operand/" concat key)
  form is fold-check (third xs, "", ty)
  form
    = "record" then exact-string (env, ref)
    otherwise closed-sequence (env, xs, "")

joined-text is fn ((env : List String, xs : List String)) -> String
  parts is cut-at (xs, "concat")
  left is known-text (env, before-tokens parts)
  right is known-text (env, after-tokens parts)
  valid is usable (left, usable (right, "ok"))
  valid
    = "ok" then left concat (unmarked-text right)
    otherwise ""

binding-text is fn ((env : List String, xs : List String)) -> String
  value is known-text (env, xs)
  value
    = "" then joined-text (env, xs)
    otherwise value

keep-text is fn ((scope : List String, ref : String, raw : String)) -> List String
  literal is encode (unmarked-text raw)
  facts is scope prepend raw prepend (key-for ("/utf/" concat literal))
  raw
    = "" then scope
    otherwise facts prepend literal prepend (key-for ("/closed/" concat ref))

field-text is fn ((env : List String, fields : List String, ty : String, ref : String, xs : List String)) -> List String
  ty
    = "s" then keep-text (fields, ref, binding-text (env, xs))
    otherwise fields

# A direction belongs to the exact binding, independently of its
# ordinary numeric type. An alias retains the same evidence.
bound-number is fn ((scope : List String, token : String)) -> String
  digits is integer-value token
  digits
    = "" then find-name (scope, "/exact/%x." concat token)
    otherwise literal-sign digits

bound-direction is fn ((scope : List String, token : String)) -> String
  token
    = "+Infinity" then "+"
    = "-Infinity" then "-"
    otherwise bound-number (scope, token)

number-binding is fn ((scope : List String, name : String, line : List String)) -> List String
  fact is fold-check (third line, "", bound-direction (scope, second line))
  fact
    = "bad" then scope
    = "" then scope
    otherwise scope prepend fact prepend (key-for ("/exact/%x." concat name))

text-evidence is fn ((local : List String, name : String, line : List String, valid : String, ty : String)) -> List String
  valid
    = "yes" then local prepend (third line) prepend (key-for ("/closed/%x." concat name))
    otherwise field-text (local, local, ty, "%x." concat name, tl line)

# Track a finite literal List spine and exact literal Map keys.
# Unknown sources never prove a static extent or a collision policy.
spine-part is fn ((phase : String, count : String, keys : List String, status : String, x : String)) -> (String, String, List String, String)
  key is phase concat "/" concat x
  key
    = "source/Entry" then ("node", increment count, keys, status)
    = "source/one" then ("single", increment count, keys, status)
    = "source/Empty" then ("done", count, keys, status)
    = "node/(" then ("head", count, keys, status)
    = "pair//intern" then ("key", count, keys, status)
    = q"pair/""q then ("key", count, keys, status)
    = "separator/," then ("source", count, keys, status)
    = "value/," then ("amount", count, keys, status)
    = "close/)" then ("separator", count, keys, status)
    = "done/)" then ("done", count, keys, status)
    otherwise ("bad", count, keys, status)

spine-key is fn ((count : String, keys : List String, status : String, x : String)) -> (String, String, List String, String)
  prior is find-name (keys, x)
  prior
    = "" then ("value", count, keys prepend "key" prepend (key-for x), status)
    otherwise ("value", count, keys, "duplicate")

spine-head is fn ((count : String, keys : List String, status : String, x : String)) -> (String, String, List String, String)
  x
    = "(" then ("pair", count, keys, status)
    otherwise (usable (integer-value x, "separator"), count, keys, status)

spine-step is fn ((phase : String, count : String, keys : List String, status : String), x : String) -> (String, String, List String, String)
  phase
    = "key" then spine-key (count, keys, status, x)
    = "amount" then (usable (integer-value x, "close"), count, keys, status)
    = "single" then (usable (integer-value x, "done"), count, keys, status)
    = "head" then spine-head (count, keys, status, x)
    otherwise spine-part (phase, count, keys, status, x)

spine-end is fn ((phase : String, count : String, keys : List String, status : String), scope : List String) -> List String
  name is hd scope
  env is tl scope
  key is "/extent/%x." concat name
  valid is "/unique/%x." concat name
  phase
    = "done" then env prepend (decimal count) prepend (key-for key) prepend status prepend (key-for valid)
    otherwise env

collection-proof is fn ((scope : List String, name : String, line : List String)) -> List String
  tokens is tl line
  initial is ("source", "", Empty String, "unique")
  final is tokens fold initial { state, x } state spine-step x
  final spine-end (scope prepend name)

list-proof is fn ((scope : List String, name : String, line : List String, ty : String)) -> List String
  ty
    = "j" then collection-proof (scope, name, line)
    = "H" then collection-proof (scope, name, line)
    otherwise scope

literal-binding is fn ((local : List String, mode : String, ty : String, name : String, line : List String)) -> List String
  key is mode concat ty
  literal is fold-check (second line, q"""q, fold-check (hd (more line), "", "yes"))
  key
    = "rooti" then number-binding (local, name, line)
    = "rootn" then number-binding (local, name, line)
    = "rootq" then number-binding (local, name, line)
    otherwise text-evidence (list-proof (local, name, line, ty), name, line, fold-check (key, "roots", literal), fold-check (mode, "root", ty))

# TOPAL-SYN-LEX-001. Within this repertoire every permitted
# non-ASCII scalar is an NFC starter with no combining or Hangul
# context. Unknown classes and marks cannot prove an NFC spelling.
# Only extend an identifier if an additional character was proved.
symbol-class is fn (ch : String) -> String
  ch byte-count Utf8
    = 1 then "bad"
    otherwise picture-kind ch

extended-letter is fn ((used : String, ch : String)) -> (String, String)
  class is symbol-class ch
  class
    = "picture" then ("ok", "yes")
    = "ordinary" then ("ok", "yes")
    otherwise ("bad", used)

word-scalar is fn ((phase : String, used : String, ch : String)) -> (String, String)
  next is id-char (phase, ch)
  next
    = "bad" then extended-letter (used, ch)
    otherwise (next, used)

embedded-symbol is fn ((phase : String, used : String), ch : String) -> (String, String)
  ch
    = "+" then (id-hyphen phase, "yes")
    = "?" then (id-hyphen phase, "yes")
    otherwise word-scalar (phase, used, ch)

extended-step is fn ((phase : String, used : String), ch : String) -> (String, String)
  phase
    = "bad" then (phase, used)
    otherwise (phase, used) embedded-symbol ch

extended-proof is fn ((phase : String, used : String)) -> String
  fold-check (phase, "ok", fold-check (used, "yes", "reuse"))

extended-name is fn ((env : List String, name : String)) -> String
  status is (unicode-scalar-characters name) fold ("", "") { state, ch } state extended-step ("" concat ch)
  fold-check (find-name (env, name), "", extended-proof status)

extended-binding is fn ((env : List String, name : String, actual : String, expected : String)) -> String
  valid is binding-check (expected, actual, "ok")
  valid
    = "ok" then extended-name (env, name)
    otherwise "bad"

# Keep the original root binding as the dictionary key. Only the
# already checked SSA operand reaches the immutable reference path.
local-status is fn ((env : List String, mode : String, name : String, actual : String, expected : String, check : String)) -> String
  status is binding-check (expected, actual, check)
  key is mode concat status
  key
    = "rootbad" then extended-binding (env, name, actual, expected)
    otherwise binding-form (env, mode, actual, status)

ordinary-local is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  nil is Empty String
  name is hd line
  answer is local-initializer (env, tl line, body, globals, stamp, subject-ty)
  ty is expr-type answer
  ref is expr-value answer
  code is (expr-code answer) concat "%x." concat name concat " = " concat (alias-value (ty, ref)) concat "
"
  check is binding-name (env, name)
  valid is usable (ref, local-status (env, mode, name, ty, subject-ty, check))
  valid
    = "reuse" then (pubs, env prepend ty prepend (key-for name) prepend ref prepend (key-for ("/operand/" concat name)), mode, result-ty, "", "", expr-code answer, expr-data answer, expr-stamp answer, nil)
    = "discard" then (pubs, env prepend "yes" prepend (key-for "/statement"), mode, result-ty, "", "", expr-code answer, expr-data answer, expr-stamp answer, nil)
    = "ok" then (pubs, literal-binding (local-binding (env, name, ty, ref, mode), mode, ty, name, line), mode, result-ty, "", "", code, expr-data answer, expr-stamp answer, nil)
    otherwise bad-file line

# Check a retained body before accepting its declaration, even when
# unused. Its expressions and globals are emitted only at actual uses.
# These probes check a definition even if it is never used. They
# produce no module data. Every invocation infers its own input types.
probe-parameters is fn ((env : List String, pattern : List String, arity : String, tokens : List String, ty : String)) -> String
  scope is pattern-scope (env, pattern, ty)
  answer is simple-expr (scope, tokens, "", "", "0")
  usable (expr-value answer, arity)

# A forwarding pattern can bind two different classifiers. Use the
# leading callee's checked input fields as a candidate, then check the
# entire body. This probe cannot select an overload for a later call.
probe-side is fn ((left : String, right : String, side : String, ch : String)) -> (String, String, String)
  side
    = "right" then (left, right concat ch, side)
    otherwise (left concat ch, right, side)

probe-letter is fn ((left : String, right : String, side : String), ch : String) -> (String, String, String)
  next is fold-check (ch, ".", "right")
  next
    = "right" then (left, right, "right")
    otherwise probe-side (left, right, side, ch)

probe-types is fn ((left : String, right : String, side : String)) -> List String
  right
    = "" then reversed-fields left
    otherwise (Empty String) prepend left prepend right

probe-fields is fn (inputs : String) -> List String
  final is (unicode-scalar-characters inputs) fold ("", "", "left") { state, ch } state probe-letter ("" concat ch)
  probe-types final

operator-operand is fn ((ty : String, form : String)) -> String
  ty
    = "i" then form
    = "ii" then form
    otherwise "bad"

# A repeated Function binder can be applied to an already checked
# pair. The call site still has to resolve the actual operator.
probe-operator is fn ((env : List String, pattern : List String, arity : String, tokens : List String)) -> String
  name is second pattern
  operand is simple-expr (env, tl tokens, "", "", "0")
  form is fold-check (hd pattern, "Q", fold-check (hd (more pattern), "", id-name name))
  valid is fold-check (hd tokens, name, operator-operand (expr-type operand, form))
  valid
    = "ok" then usable (expr-value operand, arity)
    otherwise "bad"

probe-forward is fn ((env : List String, pattern : List String, arity : String, tokens : List String)) -> String
  inputs is find-name (env, (hd tokens) concat "/first")
  fields is probe-fields inputs
  left is second pattern
  right is third pattern
  head is field-scope (env, left, second fields)
  scope is field-scope (head, right, hd fields)
  answer is simple-expr (scope, tokens, "", "", "0")
  count is fold-check (third fields, "", usable (second fields, arity))
  shape is fold-check (hd pattern, "Q", fold-check (hd (more pattern), "", usable (right, count)))
  left
    = right then probe-operator (env, pattern, arity, tokens)
    otherwise usable (expr-value answer, shape)

probe-logical is fn ((env : List String, pattern : List String, arity : String, tokens : List String)) -> String
  result is probe-parameters (env, pattern, arity, tokens, "b")
  result
    = "bad" then probe-forward (env, pattern, arity, tokens)
    otherwise result

probe-other is fn ((env : List String, pattern : List String, arity : String, tokens : List String)) -> String
  text is probe-parameters (env, pattern, arity, tokens, "s")
  text
    = "bad" then probe-logical (env, pattern, arity, tokens)
    otherwise text

anonymous-arity is fn ((env : List String, tokens : List String)) -> String
  parts is cut-at (tl tokens, "}")
  info is pattern-info (before-tokens parts)
  pattern is tl info
  arity is fold-check (hd tokens, "{", hd info)
  action is after-tokens parts
  result is probe-parameters (env, pattern, arity, action, "i")
  result
    = "bad" then probe-other (env, pattern, arity, action)
    otherwise result

bind-anonymous is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd line
  tokens is tl line
  arity is anonymous-arity (env, tokens)
  definition is remember-body (env, "%x." concat name, tokens)
  tag is increment (find-name (env, "/tag"))
  identity is definition prepend (decimal tag) prepend (key-for ("/identity/%x." concat name)) prepend tag prepend (key-for "/tag")
  local is identity prepend "f" prepend (key-for name) prepend "yes" prepend (key-for "/callable")
  code is body concat "%x." concat name concat " = " concat (alias-value ("f", "@anonymous." concat arity)) concat "
"
  valid is fold-check (vacant (env, name), "ok", arity)
  valid
    = "bad" then bad-file line
    otherwise (pubs, local, mode, result-ty, "", "", code, globals, stamp, Empty String)

braced-local is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  last is hd (ordered line)
  form is fold-check (last, "}", "block")
  form
    = "block" then ordinary-local (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise bind-anonymous (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

callable-spelling is fn (name : String) -> String
  op is symbolic-operation name
  op
    = "!=" then "/="
    = "" then "<fn " concat name concat ">"
    otherwise op

retained-binding is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd line
  operation is second line
  ref is "%x." concat name
  label is constant-name (env, "@callable.", stamp)
  data is globals concat label concat " = " concat (encode (callable-spelling operation))
  code is body concat ref concat " = " concat (alias-value ("f", label)) concat "
"
  scope is env prepend operation prepend (key-for ("/operation/" concat ref))
  local is scope prepend "f" prepend (key-for name) prepend "yes" prepend (key-for "/callable")
  check is binding-check (subject-ty, "f", vacant (env, name))
  check
    = "ok" then (pubs, local, mode, result-ty, "", "", code, data, increment stamp, Empty String)
    otherwise bad-file line

retained-name is fn ((env : List String, x : String)) -> String
  op is symbolic-operation x
  op
    = "" then find-name (env, x)
    otherwise "function"

single-local is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  binding is retained-name (env, second line)
  binding
    = "function" then retained-binding (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise ordinary-local (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

value-binding is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  extra is third line
  extra
    = "" then single-local (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise ordinary-local (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

classified-function is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  initial is second line
  initial
    = "{" then bind-anonymous (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise value-binding (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

# TOPAL-COMPILER-RECORD-001 and TOPAL-COMPILER-RECONSTRUCT-001.
# Keep the label sequence separate from the type and operand maps.
# Every initializer sees the original environment, even if an earlier
# replacement in this statement used the same field of the base.
record-labels is fn ((env : List String, name : String)) -> List String
  before-tokens (anonymous-record (env, "/labels/" concat name))

unchanged-field is fn ((env : List String, scope : List String, name : String, base : String), label : String) -> (List String, List String, String, String)
  source is record-key (base, label)
  key is record-key (name, label)
  present is find-name (scope, key)
  present
    = "" then (env, record-store (scope, key, find-name (env, source), find-name (env, "/operand/" concat source)), name, base)
    otherwise (env, scope, name, base)

record-scope is fn ((env : List String, scope : List String, name : String, base : String), labels : List String) -> List String
  remember-body (scope prepend "record" prepend (key-for name), "/labels/" concat name, labels)

finish-record is fn ((env : List String, scope : List String, name : String, base : String, labels : List String)) -> List String
  initial is (env, scope, name, base)
  fields is labels fold initial { state, x } state unchanged-field x
  fields record-scope labels

display-order is fn ((env : List String, base : String, labels : List String)) -> List String
  base
    = "" then ordered labels
    otherwise record-labels (env, base)

# TOPAL-SYN-GRAMMAR-001 and TOPAL-TYPE-PRODUCT-001. A classifier
# belongs to the field. Its label introduces no lexical binding.
annotated-context is fn ((env : List String, one : String, rest : List String)) -> String
  ty is binding-classifier (env, rest)
  fold-check (one, ":", usable (ty, ty))

field-context is fn ((env : List String, header : List String)) -> String
  header
    Empty then ""
    Entry (one, rest) then annotated-context (env, one, rest)

replacement-context is fn ((env : List String, base : String, label : String)) -> String
  expected is find-name (env, record-key (base, label))
  usable (expected, expected)

record-annotation is fn ((env : List String, base : String, label : String, header : List String)) -> String
  declared is hd header
  base
    = "" then field-context (env, header)
    otherwise fold-check (declared, "", replacement-context (env, base, label))

record-member is fn ((env : List String, scope : List String, name : String, base : String, labels : List String, closers : List String, pending : List String, body : String, globals : String, stamp : String, valid : String)) -> (List String, List String, String, String, List String, List String, List String, String, String, String, String)
  xs is ordered pending
  label is hd xs
  key is record-key (name, label)
  parts is cut-at (tl xs, "is")
  expected is record-annotation (env, base, label, before-tokens parts)
  answer is expected-expression (env, after-tokens parts, body, globals, stamp, expected)
  ty is expr-type answer
  ref is expr-value answer
  syntax is fold-check (split-remaining parts, "", fold-check (id-name label, "ok", valid))
  unique is fold-check (find-name (scope, key), "", syntax)
  check is binding-check (expected, ty, record-field-type (ty, usable (ref, unique)))
  fields is field-text (env, record-store (scope, key, ty, ref), ty, ref, after-tokens parts)
  (env, fields, name, base, labels prepend label, closers, Empty String, expr-code answer, expr-data answer, expr-stamp answer, check)

record-step is fn ((env : List String, scope : List String, name : String, base : String, labels : List String, closers : List String, pending : List String, body : String, globals : String, stamp : String, valid : String), x : String) -> (List String, List String, String, String, List String, List String, List String, String, String, String, String)
  token is fold-check (valid, "ok", traversal-delimiter (closers, x))
  token
    = "," then record-member (env, scope, name, base, labels, closers, pending, body, globals, stamp, valid)
    otherwise (env, scope, name, base, labels, traversal-stack (closers, x), pending prepend x, body, globals, stamp, valid)

record-end is fn ((env : List String, scope : List String, name : String, base : String, labels : List String, closers : List String, pending : List String, body : String, globals : String, stamp : String, valid : String), frame : List String) -> (List String, List String, String, String, String, String, String, String, String, List String)
  order is display-order (env, base, labels)
  final is finish-record (env, scope, name, base, order)
  check is fold-check (hd closers, "", valid)
  check
    = "ok" then (skip-two frame, final, hd frame, second frame, "", "", body, globals, stamp, Empty String)
    otherwise bad-file pending

record-base is fn ((env : List String, base : String, valid : String)) -> String
  base
    = "" then valid
    otherwise fold-check (find-name (env, base), "record", valid)

record-tokens is fn (reversed : List String) -> List String
  last is second reversed
  last
    = "," then ordered (skip-two reversed)
    otherwise ordered (tl reversed)

record-slot is fn ((env : List String, name : String)) -> String
  name
    = "/argument" then "ok"
    otherwise vacant (env, name)

record-binding is fn ((pubs : List String, env : List String, mode : String, result-ty : String, name : String, base : String, body : String, globals : String, stamp : String, xs : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  reversed is ordered (tl xs)
  tokens is record-tokens reversed
  nil is Empty String
  syntax is fold-check (hd xs, "(", fold-check (hd reversed, ")", record-slot (env, name)))
  check is record-base (env, base, syntax)
  initial is (env, env, name, base, nil, nil, nil, body, globals, stamp, check)
  fields is tokens fold initial { state, x } state record-step x
  complete is record-member fields
  complete record-end (pubs prepend result-ty prepend mode)

record-form is fn ((first : String, next : String, label : String)) -> String
  token is fold-check (first, "(", label)
  token
    = "is" then "record"
    = ":" then "record"
    otherwise fold-check (next, "with", "reconstruct")

local-form is fn (line : List String) -> String
  first is second line
  first
    = "{" then "{"
    otherwise record-form (first, third line, hd (more line))

# The field expressions have already run in source order. Insert
# each value in its canonical slot and its index in the next display
# slot. Equal field counts plus unique checked labels give a permutation.
place-record-field is fn ((scope : List String, env : List String, remaining : List String, name : String, source : String, machine : String, prior : String, position : String, body : String, stamp : String, valid : String), label : String) -> (List String, List String, List String, String, String, String, String, String, String, String, String)
  key is package-key (name, label)
  ordinal is find-name (scope, key concat "/index")
  expected is find-name (scope, key)
  binding is record-key (source, label)
  ty is find-name (scope, binding)
  ref is find-name (scope, "/operand/" concat binding)
  checked is fold-check (ty, expected, usable (ordinal, usable (hd remaining, valid)))
  tmp is "%record." concat stamp concat "." concat ordinal
  line is tmp concat ".value = insertvalue " concat machine concat " " concat prior concat ", " concat (typed-operand (ty, ref)) concat ", " concat ordinal concat "
" concat tmp concat " = insertvalue " concat machine concat " " concat tmp concat ".value, i32 " concat ordinal concat ", " concat (decimal position) concat "
"
  (scope, env, tl remaining, name, source, machine, tmp, increment position, body concat line, stamp, checked)

record-local-result is fn ((scope : List String, code : String), frame : List String) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd frame
  mode is second frame
  result-ty is third frame
  rest is more frame
  data is hd rest
  stamp is second rest
  pubs is skip-two rest
  name
    = "/answer" then (pubs, scope, "record-value", result-ty, "record", name, code, data, stamp, Empty String)
    otherwise (pubs, scope, mode, result-ty, "", "", code, data, stamp, Empty String)

record-scalar-result is fn ((env : List String, code : String, ty : String, ref : String, frame : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd frame
  mode is second frame
  result-ty is third frame
  rest is more frame
  data is hd rest
  stamp is second rest
  pubs is skip-two rest
  local is local-binding (env, name, ty, ref, mode)
  bound is code concat "%x." concat name concat " = " concat (alias-value (ty, ref)) concat "
"
  name
    = "/answer" then (pubs, env, "value", result-ty, ty, ref, code, data, stamp, Empty String)
    otherwise (pubs, local, mode, result-ty, "", "", bound, data, stamp, Empty String)

record-destination is fn ((env : List String, name : String)) -> String
  name
    = "/answer" then "ok"
    otherwise vacant (env, name)

finish-record-call is fn ((scope : List String, env : List String, remaining : List String, name : String, source : String, machine : String, prior : String, position : String, body : String, stamp : String, valid : String), frame : List String) -> (List String, List String, String, String, String, String, String, String, String, List String)
  destination is hd frame
  ty is find-name (scope, package-key (name, "/result"))
  result is record-carrier (ty, machine)
  ref is "%received." concat stamp
  suffix is ordinary-suffix (env, name)
  code is body concat ref concat " = call fastcc " concat result concat " @f." concat name concat "(" concat machine concat " " concat prior concat suffix concat ")
"
  local is remember-body (env, "/labels/" concat destination, record-labels (scope, source))
  complete is fold-check (hd remaining, "", fold-check (record-destination (env, destination), "ok", valid))
  check is suffix-check (suffix, fold-check (complete, "ok", ty))
  check
    = "bad" then bad-file frame
    = "record" then (project-record (scope, local, name, destination, ref, code)) record-local-result frame
    otherwise record-scalar-result (env, code, ty, ref, frame)

record-call is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String), context : List String) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd context
  source is second context
  destination is third context
  outer is more context
  fields is record-keys (env, name)
  count is fields fold "0" { n, field } increment n
  machine is record-machine (env, name)
  labels is record-labels (env, source)
  check is fold-check (find-name (env, source), "record", usable (machine, "ok"))
  initial is (env, outer, fields, name, source, machine, "poison", count, body, stamp, check)
  final is labels fold initial { state, x } state place-record-field x
  frame is pubs prepend (increment stamp) prepend globals prepend result-ty prepend mode prepend destination
  mode
    = "bad" then bad-file line
    otherwise final finish-record-call frame

record-application is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  destination is hd line
  name is second line
  source is third line
  context is env prepend destination
  form is hd (more line)
  source
    = "(" then (record-binding (pubs, env, mode, result-ty, "/argument", "", body, globals, stamp, skip-two line)) record-call (context prepend "/argument" prepend name)
    otherwise (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line) record-call (context prepend (fold-check (form, "", source)) prepend name)

call-binding is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  form is fold-check (subject-ty, "", find-name (env, second line))
  form
    = "record-function" then record-application (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise value-binding (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

# TOPAL-COMPILER-STRUCTURAL-COMPARISON-001. Derive a common
# exact numeric order per field. Integer fields already have the
# required value. Promote only the fields of a mixed comparison.
comparable-number is fn (ty : String) -> String
  ty
    = "i" then "i"
    = "n" then "i"
    = "q" then "q"
    otherwise ""

common-numbers is fn ((a : String, b : String)) -> String
  pair is (comparable-number a) concat (comparable-number b)
  pair
    = "ii" then "i"
    = "iq" then "q"
    = "qi" then "q"
    = "qq" then "q"
    otherwise ""

field-order is fn ((a : String, b : String, x : String, y : String, tmp : String)) -> String
  kind is common-numbers (a, b)
  n is tmp concat ".n"
  d is tmp concat ".d"
  p is tmp concat ".p"
  q is tmp concat ".q"
  left is ratio-fields (number-frame a, x, n, d)
  right is ratio-fields (number-frame b, y, p, q)
  kind
    = "i" then numeric-call (tmp, "C", "f..int.compare", x, y)
    = "q" then left concat right concat (ratio-lines ("compare", "C", tmp, n, d, p, q))
    otherwise ""

# Both operands are complete before the first block. The merge
# receives the first unequal Comparison or the final Equal.
ordered-leaf is fn ((left : String, right : String, rest : List String, paths : List String, end : String, mark : String, code : String, arms : String, check : String, token : String)) -> (String, String, List String, List String, String, String, String, String, String)
  path is hd paths
  a is "%a." concat mark
  b is "%b." concat mark
  tmp is "%comparison." concat mark
  test is field-order (token, hd rest, a, b, tmp)
  next is mark concat "p"
  block is "order." concat mark
  lines is code concat block concat ":
" concat a concat " = extractvalue " concat left concat path concat "
" concat b concat " = extractvalue " concat right concat path concat "
" concat test concat "%continue." concat mark concat " = icmp eq i32 " concat tmp concat ", 1
br i1 %continue." concat mark concat ", label %order." concat next concat ", label %" concat end concat "
"
  prior is arms concat "[" concat tmp concat ", %" concat block concat "], "
  (left, right, tl rest, tl paths, end, next, lines, prior, usable (test, check))

ordered-node is fn ((left : String, right : String, rest : List String, paths : List String, end : String, mark : String, code : String, arms : String, check : String), token : String) -> (String, String, List String, List String, String, String, String, String, String)
  token
    = "Q" then (left, right, tl rest, tl paths, end, mark, code, arms, fold-check (hd rest, "Q", check))
    otherwise ordered-leaf (left, right, rest, paths, end, mark, code, arms, check, token)

select-order is fn (op : String) -> String
  op
    = "<" then "ult"
    = ">" then "ugt"
    = "<=" then "ule"
    = ">=" then "uge"
    = "<=>" then "value"
    otherwise ""

ordered-end is fn ((left : String, right : String, rest : List String, paths : List String, end : String, mark : String, code : String, arms : String, check : String), op : String) -> (String, String, String)
  test is select-order op
  tmp is "%value." concat end
  ref is "%answer." concat end
  line is code concat "order." concat mark concat ":
br label %" concat end concat "
" concat end concat ":
" concat tmp concat " = phi i32 " concat arms concat "[1, %order." concat mark concat "]
"
  result is line concat "%accepted." concat end concat " = icmp " concat test concat " i32 " concat tmp concat ", 1
" concat ref concat " = select i1 %accepted." concat end concat ", ptr @truth, ptr null
"
  valid is fold-check (hd rest, "", fold-check (check, "ok", usable (arms, usable (test, test))))
  valid
    = "bad" then ("bad", "", "")
    = "value" then ("C", tmp, line)
    otherwise ("b", ref, result)

structural-value is fn ((ty : String, ref : String, code : String), frame : List String) -> (String, String, String, String, String)
  (ty, ref, (hd frame) concat code, second frame, increment (third frame))

tuple-order is fn ((a : String, b : String, x : String, y : String, op : String, body : String, data : String, stamp : String)) -> (String, String, String, String, String)
  l is pair-member-code a
  r is pair-member-code b
  fields is raw-fields l
  left is typed-operand (a, x)
  right is typed-operand (b, y)
  start is (left, right, ordered (raw-fields r), ordered (tree-paths fields), "ordered." concat stamp, stamp, "br label %order." concat stamp concat "
", "", usable (x, usable (y, "ok")))
  final is (ordered fields) fold start { state, token } state ordered-node token
  frame is (Empty String) prepend stamp prepend data prepend body
  (final ordered-end op) structural-value frame

numeric-label is fn ((a : String, b : String, x : String, y : String, tmp : String, numeric : String, comparison : String)) -> String
  numeric
    = "" then ""
    otherwise (field-order (a, b, x, y, comparison)) concat tmp concat " = icmp eq i32 " concat comparison concat ", 1
"

# Compare corresponding labels after evaluating every field of
# the left Record and then every field of the right Record.
same-label-value is fn ((a : String, b : String, x : String, y : String, tmp : String)) -> String
  numeric is common-numbers (a, b)
  comparison is tmp concat ".order"
  test is tmp concat " = " concat (equality-test (a, x, y)) concat "
"
  pair is a concat b
  pair
    = "ss" then test
    = "bb" then test
    otherwise numeric-label (a, b, x, y, tmp, numeric, comparison)

compare-member is fn ((scope : List String, remaining : List String, mark : String, code : String, prior : String, check : String), label : String) -> (List String, List String, String, String, String, String)
  left is record-key ("/lhs", label)
  right is record-key ("/rhs", label)
  a is find-name (scope, left)
  b is find-name (scope, right)
  x is find-name (scope, "/operand/" concat left)
  y is find-name (scope, "/operand/" concat right)
  tmp is "%aligned." concat mark
  both is tmp concat ".equal"
  test is same-label-value (a, b, x, y, tmp)
  valid is usable (hd remaining, usable (test, check))
  line is code concat test concat both concat " = and i1 " concat prior concat ", " concat tmp concat "
"
  (scope, tl remaining, mark concat "p", line, both, valid)

compared-fields is fn ((scope : List String, remaining : List String, mark : String, code : String, prior : String, check : String), frame : List String) -> (String, String, String, String, String)
  valid is fold-check (hd remaining, "", check)
  ref is "%same.record." concat mark
  result is code concat ref concat " = select i1 " concat prior concat (equality-result (hd frame)) concat "
"
  valid
    = "ok" then ("b", ref, result, second frame, increment (third frame))
    otherwise ("bad", "", "", "", "")

compare-labels is fn ((env : List String, scope : List String, name : String, base : String, labels : List String, closers : List String, pending : List String, body : String, globals : String, stamp : String, valid : String), op : String) -> (String, String, String, String, String)
  left is record-labels (scope, "/lhs")
  initial is (scope, labels, stamp, body, "true", fold-check (hd closers, "", valid))
  final is left fold initial { state, label } state compare-member label
  frame is (Empty String) prepend stamp prepend globals prepend op
  final compared-fields frame

comparison-record is fn ((env : List String, name : String, tokens : List String, body : String, globals : String, stamp : String, valid : String)) -> (List String, List String, String, String, List String, List String, List String, String, String, String, String)
  reversed is ordered (tl tokens)
  fields is record-tokens reversed
  nil is Empty String
  syntax is fold-check (hd tokens, "(", fold-check (hd reversed, ")", valid))
  initial is (env, env, name, "", nil, nil, nil, body, globals, stamp, syntax)
  final is fields fold initial { state, x } state record-step x
  record-member final

right-record is fn ((env : List String, scope : List String, name : String, base : String, labels : List String, closers : List String, pending : List String, body : String, globals : String, stamp : String, valid : String), tail : List String) -> (String, String, String, String, String)
  local is remember-body (scope, "/labels/" concat name, ordered labels)
  check is fold-check (hd closers, "", valid)
  right is comparison-record (local, "/rhs", tl tail, body, globals, stamp, check)
  right compare-labels (hd tail)

labeled-operands is fn ((action : String, parts : List String)) -> List String
  action
    = "record" then parts prepend action
    otherwise Empty String

ordered-operands is fn ((op : String, parts : List String)) -> List String
  op
    = "" then Empty String
    otherwise parts prepend "tuple"

compare-tuples is fn ((env : List String, first : List String, tail : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  left is simple-expr (env, first, body, globals, stamp)
  right is simple-expr (env, tl tail, expr-code left, expr-data left, expr-stamp left)
  tuple-order (expr-type left, expr-type right, expr-value left, expr-value right, hd tail, expr-code right, expr-data right, expr-stamp right)

split-products is fn ((closers : List String, before : List String, after : List String, phase : String), x : String) -> (List String, List String, List String, String)
  depth is traversal-stack (closers, x)
  group is hd depth
  step is fold-check (group, "", "right")
  phase
    = "right" then (closers, before, after prepend x, phase)
    otherwise (depth, before prepend x, after, step)

outer-comma is fn ((closers : List String, shape : String), x : String) -> (List String, String)
  rest is traversal-stack (closers, x)
  single is fold-check (hd closers, ")", fold-check (second closers, "", x))
  single
    = "," then (rest, "pair")
    otherwise (rest, shape)

separated-form is fn ((closers : List String, shape : String)) -> String
  shape

record-side is fn (token : String) -> String
  token
    = ":" then "record"
    = "is" then "record"
    otherwise ""

structural-parts is fn ((closers : List String, before : List String, after : List String, phase : String)) -> List String
  nil is Empty String
  left is ordered before
  tail is ordered after
  op is hd tail
  separated is left fold (nil, "") { state, x } state outer-comma x
  form is fold-check (second tail, "(", op)
  action is record-side (third left)
  parts is prepend-all (tail prepend "/right", before)
  form
    = "=" then labeled-operands (action, parts)
    = "!=" then labeled-operands (action, parts)
    otherwise ordered-operands (select-order (fold-check (separated-form separated, "pair", form)), parts)

possible-order is fn (prior : String, x : String) -> String
  test is select-order x
  test
    = "" then prior
    otherwise "order"

product-comparison is fn (tokens : List String) -> List String
  nil is Empty String
  initial is (nil, nil, nil, "")
  form is tokens fold (record-side (third tokens)) { state, x } state possible-order x
  form
    = "" then nil
    otherwise structural-parts (tokens fold initial { state, x } state split-products x)

comparison-parts is fn (tokens : List String) -> List String
  first is hd tokens
  first
    = "(" then product-comparison tokens
    otherwise Empty String

structural-comparison is fn ((env : List String, parts : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  shape is hd parts
  sides is cut-at (tl parts, "/right")
  first is before-tokens sides
  tail is after-tokens sides
  shape
    = "record" then (comparison-record (env, "/lhs", first, body, globals, stamp, "ok")) right-record tail
    otherwise compare-tuples (env, first, tail, body, globals, stamp)

structural-binding is fn ((pubs : List String, env : List String, mode : String, result-ty : String, expected : String, name : String, body : String, globals : String, stamp : String, parts : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  answer is structural-comparison (env, parts, body, globals, stamp)
  ty is expr-type answer
  ref is expr-value answer
  valid is usable (ref, binding-check (expected, ty, vacant (env, name)))
  code is (expr-code answer) concat "%x." concat name concat " = " concat (alias-value (ty, ref)) concat "
"
  valid
    = "ok" then (pubs, local-binding (env, name, ty, ref, mode), mode, result-ty, "", "", code, expr-data answer, expr-stamp answer, Empty String)
    otherwise bad-file parts

structural-expression is fn ((env : List String, line : List String, body : String, globals : String, stamp : String, result-ty : String, parts : List String)) -> (String, String, String, String, String)
  parts
    Empty then expected-expression (env, line, body, globals, stamp, result-ty)
    Entry (one, rest) then structural-comparison (env, parts, body, globals, stamp)

plain-local-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  opening is fold-check (subject-ty, "", local-form line)
  opening
    = "{" then braced-local (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "record" then record-binding (pubs, env, mode, result-ty, hd line, "", body, globals, stamp, tl line)
    = "reconstruct" then record-binding (pubs, env, mode, result-ty, hd line, second line, body, globals, stamp, more line)
    otherwise call-binding (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

local-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  parts is comparison-parts (tl line)
  parts
    Empty then plain-local-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    Entry (one, rest) then structural-binding (pubs, env, mode, result-ty, subject-ty, hd line, body, globals, stamp, parts)

ordinary-classified is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  tokens is cut-at (skip-two line, "is")
  ty is binding-classifier (env, before-tokens tokens)
  valid is fold-check (split-remaining tokens, "", usable (ty, "done"))
  valid
    = "done" then local-line (pubs, env, mode, result-ty, ty, value, body, globals, stamp, (after-tokens tokens) prepend (hd line))
    otherwise bad-file line

# A classified binding needs evidence for the entire initializer.
# Retain the literal facts through the last expression step and
# forget the evidence only when the base operand is consumed.
evidence-result is fn ((env : List String, stack : List String, ty : String, ref : String, code : String, data : String, mark : String), name : String) -> (String, String, String, String, String)
  path is stack prepend name prepend "refine"
  end-expr (constrained-value (env, path, ty, ref, code, data, mark))

evidence-expression is fn ((env : List String, line : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  tokens is skip-two line
  initial is (env, Empty String, "", "", body, globals, stamp)
  final is tokens fold initial { state, x } state expression-step x
  final evidence-result (second line)

constraint-initializer is fn ((pubs : List String, env : List String, mode : String, result-ty : String, base : String, value : String, body : String, globals : String, stamp : String, line : List String, valid : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd line
  answer is evidence-expression (env, line, body, globals, stamp)
  ref is expr-value answer
  code is (expr-code answer) concat "%x." concat name concat " = " concat (alias-value (base, ref)) concat "
"
  checked is fold-check (valid, "ok", usable (ref, fold-check (expr-type answer, base, vacant (env, name))))
  checked
    = "ok" then (pubs, local-binding (env, name, base, ref, mode), mode, result-ty, "", "", code, expr-data answer, expr-stamp answer, Empty String)
    otherwise bad-file line

constraint-classified is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  ty is third line
  base is find-name (env, "/base/" concat ty)
  source is more line
  valid is fold-check (hd source, "is", fold-check (second source, ty, "ok"))
  refined is env prepend ty prepend (key-for ("/evidence/" concat (hd line)))
  form is fold-check (base, "", "ordinary")
  form
    = "ordinary" then ordinary-classified (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise constraint-initializer (pubs, refined, mode, result-ty, base, value, body, globals, stamp, (tl source) prepend (hd line), valid)

classified-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  ty is fold-check (hd (more line), "is", third line)
  ty
    = "Scope" then local-line (pubs, env, mode, result-ty, "w", value, body, globals, stamp, (tl (more line)) prepend (hd line))
    = "Function" then classified-function (pubs, env, mode, result-ty, "f", value, body, globals, stamp, (tl (more line)) prepend (hd line))
    otherwise constraint-classified (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

# A Record retained as fields has no ordinary value operand.
# Delay only a complete root product until the display boundary.
decomposed-product is fn ((pubs : List String, env : List String, mode : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  reversed is ordered (tl line)
  syntax is fold-check (hd line, "(", fold-check (hd reversed, ")", mode))
  syntax
    = "root" then (pubs, remember-body (env, "/members", record-tokens reversed), "mixed", "root", "", stamp, body, globals, stamp, Empty String)
    otherwise bad-file line

expression-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  nil is Empty String
  answer is structural-expression (env, line, body, globals, stamp, result-ty, comparison-parts line)
  ref is expr-value answer
  ref
    = "" then decomposed-product (pubs, env, mode, body, globals, stamp, line)
    otherwise (pubs, env, "value", result-ty, expr-type answer, ref, expr-code answer, expr-data answer, expr-stamp answer, nil)

call-result is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, head : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  head
    = "record-function" then record-application (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line prepend "/answer")
    otherwise expression-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

value-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  shape is mode concat (second line)
  head is find-name (env, hd line)
  binding is fold-check (shape, "root", head)
  binding
    = "record" then (pubs, env, "record-value", result-ty, "record", hd line, body, globals, stamp, Empty String)
    otherwise call-result (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line, head)

statement-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  binding is second line
  binding
    = "is" then local-line (pubs, env, mode, result-ty, "", value, body, globals, stamp, (skip-two line) prepend (hd line))
    = ":" then classified-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise value-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

# TOPAL-FUNCTION-RETURN-001. A single-statement block can exit
# the surrounding function. Its braces are not part of the operand.
block-operand is fn (xs : List String) -> List String
  reversed is ordered xs
  valid is fold-check (second xs, "return", hd reversed)
  valid
    = "}" then skip-two (ordered (tl reversed))
    otherwise xs

return-operand is fn (xs : List String) -> List String
  head is hd xs
  head
    = "{" then block-operand xs
    otherwise xs

action-operand is fn (xs : List String) -> List String
  head is hd xs
  head
    = "return" then return-operand (tl xs)
    otherwise return-operand xs

block-kind is fn (xs : List String) -> String
  first is second xs
  first
    = "return" then "exited"
    otherwise "returned"

# A following statement is unreachable only if all actions returned.
action-kind is fn (xs : List String) -> String
  head is hd xs
  head
    = "return" then "exited"
    = "{" then block-kind xs
    otherwise "returned"

next-arm is fn ((env : List String, xs : List String)) -> List String
  kind is action-kind xs
  kind
    = "exited" then env
    otherwise env prepend "returned" prepend (key-for "/implicit")

action-end is fn ((env : List String, xs : List String)) -> String
  prior is find-name (env, "/implicit")
  prior
    = "returned" then prior
    otherwise action-kind xs

# A bare returning block may be the subject of a decision. A
# return in an action or an explicit return statement cannot be.
return-state is fn ((env : List String, mode : String, line : List String)) -> String
  direct is fold-check (mode, "statements", hd line)
  direct
    = "{" then "subject-exit"
    otherwise action-end (env, line)

return-in is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, scope : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  nil is Empty String
  raw is expected-expression (scope, action-operand line, body, globals, stamp, result-ty)
  answer is raw result-contract result-ty
  ty is expr-type answer
  code is (expr-code answer) concat "ret " concat (typed-operand (ty, expr-value answer)) concat "
"
  ty
    = result-ty then (pubs, env, return-state (env, mode, line), result-ty, "", "", code, expr-data answer, expr-stamp answer, nil)
    otherwise bad-file line

return-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  return-in (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line, env)

# TOPAL-COMPILER-LEXICAL-RETURN-OPERATOR-001 and
# TOPAL-COMPILER-LEXICAL-RETURN-CALL-001. Check the enclosing form
# before lowering. Only the already evaluated part contributes code.
keep-inner is fn (phase : String) -> String
  phase
    = "inner" then "inner"
    otherwise ""

exit-position is fn (phase : String, token : String) -> String
  token
    = "{" then "opening"
    = "return" then fold-check (phase, "opening", "inner")
    otherwise keep-inner phase

binary-position is fn ((env : List String, op : String)) -> String
  op
    = "+" then "ok"
    = "-" then "ok"
    = "*" then "ok"
    = "=" then "ok"
    = "!=" then "ok"
    = "<" then "ok"
    = "<=" then "ok"
    = ">" then "ok"
    = ">=" then "ok"
    = "<=>" then "ok"
    otherwise fold-check (find-name (env, "/arity/" concat op), "binary", "ok")

# TOPAL-COMPILER-LEXICAL-RETURN-CONSTRAINT-001 and
# TOPAL-COMPILER-LEXICAL-RETURN-MODULAR-001. Resolve the name
# in the incoming scope before entering the returning operand.
declared-constructor is fn ((env : List String, op : String, fallback : String)) -> String
  kind is find-name (env, "/constructor/" concat op)
  kind
    = "int" then "ok"
    = "modular" then "ok"
    otherwise fallback

unary-position is fn ((env : List String, op : String)) -> String
  op
    = "Some" then "ok"
    = "Character" then "ok"
    = "Int" then "ok"
    = "String" then "ok"
    = "Nat" then "ok"
    = "Rational" then "ok"
    = "collect" then fold-check (find-name (env, op), "", "ok")
    = "collect-set" then fold-check (find-name (env, op), "", "ok")
    = "collect-bag" then fold-check (find-name (env, op), "", "ok")
    otherwise declared-constructor (env, op, fold-check (find-name (env, "/arity/" concat op), "unary", "ok"))

# A collection target or collision policy is selected before its
# source. An unknown policy cannot be hidden behind a returning block.
collision-policy is fn (policy : String) -> String
  policy
    = "reject" then "ok"
    = "keep-first" then "ok"
    = "keep-last" then "ok"
    otherwise "bad"

collection-target is fn (target-name : String) -> String
  target-name
    = "Array" then "ok"
    = "String" then "ok"
    otherwise "bad"

exit-suffix is fn ((env : List String, after : List String)) -> String
  op is hd after
  op
    = "modulo" then fold-check (third after, "", fold-check (find-name (env, "/constructor/" concat (second after)), "modular", "ok"))
    = "" then "ok"
    = "collect" then fold-check (find-name (env, op), "", fold-check (third after, "", collection-target (second after)))
    otherwise usable (second after, binary-position (env, op))

single-position is fn ((env : List String, op : String, after : List String)) -> String
  tail is hd after
  op
    = "" then exit-suffix (env, after)
    = "collect-map" then fold-check (find-name (env, op), "", fold-check (tail, "resolving", fold-check (third after, "", collision-policy (second after))))
    otherwise fold-check (tail, "", unary-position (env, op))

exit-start is fn ((valid : String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  valid
    = "ok" then ("u", "@unit", body, globals, stamp)
    otherwise ("bad", "", "", "", "")

preceding-operand is fn ((env : List String, op : String, left : List String, after : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  valid is fold-check (exit-suffix (env, after), "ok", binary-position (env, op))
  valid
    = "ok" then simple-expr (env, left, body, globals, stamp)
    otherwise ("bad", "", "", "", "")

# TOPAL-COMPILER-LEXICAL-RETURN-PRODUCT-001. A field before
# the exit is evaluated as an expression, never as part of a pair.
field-form is fn (xs : List String) -> String
  token is second xs
  token
    = "is" then "record"
    otherwise "tuple"

field-expr is fn ((form : String, xs : List String)) -> List String
  form
    = "record" then skip-two xs
    otherwise xs

check-label is fn ((names : List String, form : String, xs : List String)) -> String
  form
    = "record" then vacant (names, hd xs)
    otherwise "ok"

field-agreement is fn ((style : String, form : String)) -> String
  style
    = "" then form
    = form then form
    otherwise "bad"

# Retain a separate set of field labels. Labels never become
# bindings that a subsequent field could look up.
prefix-field is fn ((env : List String, names : List String, style : String, xs : List String, body : String, globals : String, stamp : String)) -> (List String, List String, String, List String, String, String, String)
  form is field-form xs
  answer is simple-expr (env, field-expr (form, xs), body, globals, stamp)
  check is usable (expr-value answer, check-label (names, form, xs))
  valid is fold-check (check, "ok", field-agreement (style, form))
  nil is Empty String
  valid
    = "bad" then (env, names, "bad", nil, "", "", "")
    otherwise (env, names prepend form prepend (key-for (hd xs)), form, nil, expr-code answer, expr-data answer, expr-stamp answer)

prefix-field-step is fn ((env : List String, names : List String, style : String, pending : List String, body : String, globals : String, stamp : String), x : String) -> (List String, List String, String, List String, String, String, String)
  x
    = "," then prefix-field (env, names, style, ordered pending, body, globals, stamp)
    otherwise (env, names, style, pending prepend x, body, globals, stamp)

field-separator is fn ((style : String, after : List String)) -> String
  token is hd after
  token
    = "," then usable (third after, "ok")
    = ")" then usable (style, fold-check (second after, "", "ok"))
    otherwise "bad"

end-fields is fn ((env : List String, names : List String, style : String, pending : List String, body : String, globals : String, stamp : String), after : List String) -> (String, String, String, String, String)
  xs is ordered pending
  form is field-form xs
  a is fold-check (field-agreement (style, form), form, check-label (names, form, xs))
  b is fold-check (hd (field-expr (form, xs)), "", a)
  c is fold-check (field-separator (style, after), "ok", b)
  exit-start (fold-check (hd (ordered after), ")", c), body, globals, stamp)

exit-fields is fn ((env : List String, xs : List String, after : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  nil is Empty String
  initial is (env, nil, "", nil, body, globals, stamp)
  final is xs fold initial { state, x } state prefix-field-step x
  final end-fields after

exit-operand is fn ((env : List String, before : List String, after : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  last is ordered before
  op is hd last
  first-word is second last
  first-word
    = "" then exit-start (single-position (env, op, after), body, globals, stamp)
    = "at" then exit-start (usable (variant-tag (env, third last, op), fold-check (hd (more last), "", fold-check (hd after, "", "ok"))), body, globals, stamp)
    otherwise preceding-operand (env, op, ordered (tl last), after, body, globals, stamp)

exit-context is fn ((env : List String, before : List String, after : List String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  start is hd before
  start
    = "(" then exit-fields (env, tl before, after, body, globals, stamp)
    otherwise exit-operand (env, before, after, body, globals, stamp)

# A binding initializer is outside its new name's scope. An exit
# retains its declared syntax but produces neither a value nor a slot.
erased-leaf is fn (name : String) -> String
  name
    = "Character" then "ok"
    = "Nat" then "ok"
    = "Rational" then "ok"
    otherwise usable (list-name name, "ok")

erased-pair is fn ((xs : List String, valid : String)) -> String
  tail is more xs
  a is fold-check (second xs, "(", valid)
  b is fold-check (hd tail, ",", a)
  c is fold-check (erased-leaf (second tail), "ok", b)
  d is fold-check (third tail, ")", c)
  fold-check (hd (more tail), "", d)

extent-digit is fn (valid : String, ch : String) -> String
  ch
    = "-" then "bad"
    otherwise valid

erased-extent is fn (token : String) -> String
  digits is integer-value token
  valid is usable (digits, "ok")
  (unicode-scalar-characters digits) fold valid { state, ch } state extent-digit ("" concat ch)

erased-type is fn (xs : List String) -> String
  name is hd xs
  name
    = "Array" then erased-pair (xs, erased-extent (third xs))
    = "Map" then erased-pair (xs, erased-leaf (third xs))
    = "Bag" then fold-check (third xs, "", erased-leaf (second xs))
    = "Set" then fold-check (third xs, "", erased-leaf (second xs))
    otherwise fold-check (second xs, "", erased-leaf name)

abandoned-type is fn ((env : List String, xs : List String)) -> String
  nil is Empty String
  initial is ("output", env, "", nil, "", "", "", "", "")
  final is xs fold initial { state, x } state sig-step x
  phase is signature-ok final
  phase
    = "done" then "ok"
    otherwise declared-constructor (env, fold-check (second xs, "", hd xs), erased-type xs)

exit-binding is fn ((env : List String, xs : List String, check : String)) -> List String
  parts is cut-at (skip-two xs, "is")
  typed is fold-check (check, "ok", abandoned-type (env, before-tokens parts))
  valid is fold-check (split-remaining parts, "", typed)
  valid
    = "ok" then after-tokens parts
    otherwise xs

initializer-exit is fn ((xs : List String, check : String)) -> List String
  check
    = "bad" then xs
    otherwise skip-two xs

exit-prefix is fn ((env : List String, xs : List String)) -> List String
  token is second xs
  check is binding-name (env, hd xs)
  token
    = "is" then initializer-exit (xs, check)
    = ":" then exit-binding (env, xs, check)
    otherwise xs

operand-exit is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  parts is cut-at (line, "{")
  suffix is cut-at (after-tokens parts, "}")
  before is before-tokens parts
  after is after-tokens suffix
  action is before-tokens suffix
  prior is exit-context (env, exit-prefix (env, before), after, body, globals, stamp)
  ok is usable (expr-value prior, fold-check (hd action, "return", "ok"))
  ok
    = "ok" then return-line (pubs, env, mode, result-ty, subject-ty, value, expr-code prior, expr-data prior, expr-stamp prior, action)
    otherwise bad-file line

inner-kind is fn (line : List String) -> String
  first-word is hd line
  tail is hd (ordered line)
  direct is fold-check (first-word, "{", tail)
  direct
    = "}" then "exited"
    otherwise "operand"

statement-class is fn (line : List String) -> String
  marker is fold-check (second line, "is", third line)
  marker
    = "fn" then "nested"
    otherwise action-kind line

statement-kind is fn (line : List String) -> String
  start is hd line
  phase is line fold "" { state, x } state exit-position x
  internal is fold-check (phase, "inner", start)
  internal
    = "bad" then statement-class line
    = "return" then "exited"
    otherwise inner-kind line

# The private dictionary prefixes source bindings with three
# slashes. Metadata keys contain another slash or a separator.
frame-char is fn ((phase : String, name : String), ch : String) -> (String, String)
  phase
    = "///" then (phase, name concat ch)
    = "bad" then (phase, name)
    otherwise (fold-check (ch, "/", phase concat ch), name)

frame-name is fn ((phase : String, name : String)) -> String
  valid is id-name name
  valid
    = "ok" then name
    otherwise ""

# Enumerate the parameter and local keys of just the current
# declaration, then restore their declaration order.
frame-binding is fn ((names : List String, token : String)) -> List String
  final is (unicode-scalar-characters token) fold ("", "") { state, ch } state frame-char ("" concat ch)
  name is frame-name final
  name
    = "" then names
    otherwise names prepend name

nested-data is fn (ty : String) -> String
  ty
    = "i" then "ok"
    = "s" then "ok"
    = "b" then "ok"
    = "q" then "ok"
    = "u" then "ok"
    otherwise "bad"

# Use the original SSA operand at the call and a fresh named
# parameter in the callee. Never inherit a caller-local SSA name
# from an elided copy, even when the explicit parameter shadows it.
frame-skip is fn ((select : String, ty : String)) -> String
  ty
    = "nested" then ty
    otherwise select

frame-slot is fn ((scope : List String, ty : String)) -> List String
  prior is find-name (scope, "/frame-slot")
  scope prepend (fold-check (prior, "", ty)) prepend (key-for "/frame-slot")

frame-field is fn ((env : List String, pubs : List String, scope : List String, param : String, params : String, args : String, valid : String), name : String) -> (List String, List String, List String, String, String, String, String)
  ty is find-name (env, name)
  operand is local-reference (env, name)
  decl is typed-operand (ty, "%x." concat name)
  actual is typed-operand (ty, operand)
  checked is fold-check (nested-data ty, "ok", valid)
  select is fold-check (name, param, "nested")
  skip is frame-skip (select, ty)
  skip
    = "nested" then (env, pubs, scope, param, params, args, valid)
    otherwise (env, pubs, field-scope (frame-slot (scope, ty), name, ty), param, params concat ", " concat decl, args concat ", " concat actual, checked)

frame-definition is fn ((env : List String, pubs : List String, scope : List String, param : String, params : String, args : String, valid : String), state : List String) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd state
  key is "/nested/" concat name
  input is find-name (env, key concat "/in")
  result is find-name (env, key concat "/out")
  symbol is find-name (env, key)
  local is (field-scope (scope, param, input)) prepend symbol prepend (key-for "/function")
  fields is (typed-operand (input, pattern-param (param, "a"))) concat params
  header is "define internal fastcc " concat (carrier result) concat " @nested." concat symbol concat "(" concat fields concat ") {
"
  outer is tl state
  globals is third outer
  answer is simple-expr (local, more (tl outer), header, globals, "0")
  definition is normal-close (result, expr-type answer, expr-value answer, expr-code answer)
  captured is env prepend (find-name (scope, "/frame-slot")) prepend (key-for (key concat "/slot"))
  schema is captured prepend params prepend (key-for (key concat "/args/params"))
  bound is schema prepend args prepend (key-for (key concat "/args")) prepend "nested" prepend (key-for name)
  checked is usable (expr-value answer, usable (definition, valid))
  checked
    = "ok" then (pubs, bound, "statements", hd outer, "", "", second outer, (expr-data answer) concat definition, hd (more outer), Empty String)
    otherwise bad-file state

nested-body is fn ((pubs : List String, env : List String, result-ty : String, name : String, param : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  frame is cut-at (env, "//frame")
  locals is before-tokens frame
  names is locals fold (Empty String) { out, token } frame-binding (out, token)
  initial is (env, pubs, pubs, param, "", "", fold-check (split-remaining frame, "", "ok"))
  final is names fold initial { state, x } state frame-field x
  final frame-definition (line prepend stamp prepend globals prepend body prepend result-ty prepend name)

nested-header is fn ((pubs : List String, env : List String, result-ty : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  nil is Empty String
  name is hd line
  key is "/nested/" concat name
  initial is ("open", nil, "", nil, "", "", "", "", "")
  final is (more line) fold initial { state, x } state sig-step x
  param is signature-first final
  input is signature-input final
  result is signature-output final
  owner is find-name (env, "/function")
  symbol is owner concat "." concat name
  context is (find-name (env, "/context")) concat (signature-second final)
  data is fold-check (nested-data input, "ok", nested-data result)
  form is fold-check (signature-ok final, "done", fold-check (context, "", data))
  bound is fold-check (find-name (pubs, name), "", vacant (env, name))
  valid is fold-check (bound, "ok", form)
  pending is env prepend input prepend (key-for (key concat "/in")) prepend result prepend (key-for (key concat "/out")) prepend symbol prepend (key-for key)
  valid
    = "ok" then (pubs, pending, "nested-body", result-ty, name, param, body, globals, stamp, nil)
    otherwise bad-file line

ordinary-statement is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  kind is statement-kind line
  kind
    = "nested" then nested-header (pubs, env, result-ty, body, globals, stamp, line)
    = "operand" then operand-exit (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "exited" then return-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise statement-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

# TOPAL-COMPILER-FUNCTION-EMPTY-EFFECT-001. All admitted operations
# in these ordinary bodies have the empty row. Preserve an explicit
# upper bound separately from an inferred empty row. Only the first
# statement can consume a bound. It emits no instructions.
effect-bound is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  symbol is find-name (env, "/function")
  inputs is find-name (pubs, symbol concat "/first")
  output is find-name (pubs, (call-key (symbol, inputs)) concat "/ordinary")
  tail is more line
  closing is fold-check (hd tail, ")", fold-check (second tail, "", "ok"))
  row is fold-check (second line, "Effects", fold-check (third line, "(", closing))
  valid is fold-check (context-revision env, "ok", fold-check (output, result-ty, row))
  contract is "lang FunctionView/root." concat symbol concat "/ordinary/" concat inputs concat "/" concat output concat "/Effects ()"
  next is pubs prepend contract prepend (key-for ("/declared-effect/" concat symbol))
  valid
    = "ok" then (next, env, mode, result-ty, subject-ty, value, body, globals, stamp, Empty String)
    otherwise bad-file line

first-statement is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  start is hd line
  start
    = ":" then effect-bound (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise ordinary-statement (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

function-statement is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  marker is hd env
  marker
    = "//function-start" then first-statement (pubs, tl env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise ordinary-statement (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

# Check a trailing result but never emit code after a terminator.
skipped-result is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  checked is expected-expression (env, line, "", "", stamp, result-ty)
  ty is expr-type checked
  ty
    = result-ty then (pubs, env, "returned", result-ty, "", "", body, globals, stamp, Empty String)
    otherwise bad-file line

# The result and a specialized identity parameter use the same order.
# A forwarding call passes the evaluated operands, never the body.
capture-end is fn ((machine : String, tail : String)) -> String
  tail
    = "" then "ret " concat machine concat " %first
}
"
    otherwise "%result = insertvalue " concat machine concat " %first" concat tail concat ", 2
ret " concat machine concat " %result
}
"

capture-body is fn ((machine : String, tag : String, first : String, tail : String)) -> String
  "%tagged = insertvalue " concat machine concat " poison, i32 " concat tag concat ", 0
%first = insertvalue " concat machine concat " %tagged, " concat first concat ", 1
" concat (capture-end (machine, tail))

capture-definition is fn ((start : String, machine : String, tag : String, first : String, tail : String, forward : String)) -> String
  signature is machine concat " @forward." concat forward concat "(i32 "
  inputs is ", " concat first concat tail
  forward
    = "" then start concat (capture-body (machine, tag, first, tail))
    otherwise "define internal fastcc " concat signature concat "%operation" concat inputs concat ") {
" concat (capture-body (machine, "%operation", first, tail)) concat start concat "%result = call fastcc " concat signature concat tag concat inputs concat ")
ret " concat machine concat " %result
}
"

factory-definition is fn ((scope : List String, symbol : String, tag : String, ref : String, ty : String)) -> String
  extra is find-name (scope, "/second-type/" concat ref)
  machine is factory-machine (ty, extra)
  first is typed-operand (ty, "%x." concat (find-name (scope, "/capture-name/" concat ref)))
  tail is extra-operand (extra, "%x." concat (find-name (scope, "/second-name/" concat ref)))
  head is find-name (scope, "/factory-head/" concat ref)
  start is "define internal fastcc " concat machine concat " @f." concat symbol concat "(" concat head concat ") {
"
  forward is find-name (scope, "/forward/" concat ref)
  ty
    = "" then "define internal fastcc i32 @f." concat symbol concat "() {
ret i32 " concat tag concat "
}
"
    otherwise capture-definition (start, machine, tag, first, tail, forward)

publish-factory is fn ((scope : List String, body : String, globals : String, symbol : String, display : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  tag is increment (find-name (scope, "/tag"))
  declarations is scope prepend tag prepend (key-for "/tag") prepend (decimal tag) prepend (key-for ("/identity/@returned." concat symbol))
  ty is find-name (scope, "/capture-type/@returned." concat symbol)
  code is body concat (factory-definition (scope, symbol, decimal tag, "@returned." concat symbol, ty))
  data is globals concat "@returned." concat symbol concat " = " concat (encode display)
  display
    = "" then bad-file scope
    otherwise (declarations, declarations, "factory-done", "r", "", "", code, data, "0", Empty String)

anonymous-display is fn (arity : String) -> String
  arity
    = "bad" then ""
    otherwise "<anonymous fn/" concat arity concat ">"

function-context is fn (env : List String) -> String
  context is find-name (env, "/context")
  context
    = "static" then "static"
    otherwise "ordinary"

known-result is fn ((scope : List String, body : String, globals : String, symbol : String, name : String, valid : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  valid
    = "function" then publish-factory (scope, body, globals, symbol, callable-spelling name)
    otherwise bad-file scope

anonymous-result is fn ((pubs : List String, env : List String, body : String, globals : String, tokens : List String, symbol : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  arity is anonymous-arity (env, tokens)
  ref is "@returned." concat symbol
  retained is remember-body (pubs, ref, tokens)
  context is function-context env
  scope is retained prepend context prepend (key-for ("/returned-context/" concat ref))
  publish-factory (scope, body, globals, symbol, anonymous-display arity)

# Preserve declaration order at the factory boundary, then match the
# anonymous body's sorted, deduplicated free names and exact types.
factory-inputs is fn ((env : List String, left : String, right : String)) -> String
  first is typed-operand (find-name (env, left), "%x." concat left)
  right
    = "" then first
    otherwise first concat (extra-operand (find-name (env, right), "%x." concat right))

register-inputs is fn ((scope : List String, env : List String, ref : String, left : String, right : String)) -> List String
  first is scope prepend (find-name (env, left)) prepend (key-for ("/capture-type/" concat ref)) prepend left prepend (key-for ("/capture-name/" concat ref))
  right
    = "" then first
    otherwise first prepend (find-name (env, right)) prepend (key-for ("/second-type/" concat ref)) prepend right prepend (key-for ("/second-name/" concat ref))

ordered-result is fn ((declared : List String, env : List String, body : String, globals : String, tokens : List String, symbol : String, a : String, b : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  ref is "@returned." concat symbol
  parts is cut-at (tl tokens, "}")
  hidden is hidden-arguments (env, before-tokens parts, after-tokens parts)
  expected is ", " concat (factory-inputs (env, a, b))
  scope is register-inputs (declared, env, ref, a, b)
  valid is fold-check (hd tokens, "{", fold-check (hidden, expected, id-name a))
  valid
    = "ok" then anonymous-result (scope, env, body, globals, tokens, symbol)
    otherwise bad-file tokens

captured-result is fn ((pubs : List String, env : List String, body : String, globals : String, tokens : List String, symbol : String, param : String, right : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  declared is pubs prepend (factory-inputs (env, param, right)) prepend (key-for ("/factory-head/@returned." concat symbol))
  order is name-order (right, param)
  swap is fold-check (id-name right, "ok", order)
  swap
    = "before" then ordered-result (declared, env, body, globals, tokens, symbol, right, param)
    otherwise ordered-result (declared, env, body, globals, tokens, symbol, param, right)

closed-factory is fn ((pubs : List String, env : List String, body : String, globals : String, tokens : List String, symbol : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd tokens
  valid is fold-check (second tokens, "", retained-name (env, name))
  scope is pubs prepend name prepend (key-for ("/operation/@returned." concat symbol))
  name
    = "{" then anonymous-result (pubs, env, body, globals, tokens, symbol)
    otherwise known-result (scope, body, globals, symbol, name, valid)

# A local literal can be returned directly or through a checked
# identity template. Keep its lexical environment in either case.
forward-mode is fn ((callee : String, source : String, next : String, valid : String)) -> String
  next
    = "" then fold-check (callee, source, "direct")
    otherwise valid

forward-result is fn ((pubs : List String, env : List String, body : String, globals : String, tokens : List String, param : String, right : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  callee is hd tokens
  info is anonymous-record (env, "/pending")
  outer is after-tokens info
  symbol is find-name (outer, "/function")
  key is call-key (callee, "param.")
  context is select-mode (outer, key)
  result is find-name (outer, key concat "/" concat context)
  origin is qualified-symbol (outer, callee, "param.", context)
  scope is pubs prepend (symbol concat "." concat origin) prepend (key-for ("/forward/@returned." concat symbol))
  check is fold-check (find-name (outer, callee), "function", result)
  operand is fold-check (second tokens, find-name (env, "/pending-name"), check)
  valid is forward-mode (callee, find-name (env, "/pending-name"), second tokens, fold-check (third tokens, "", operand))
  valid
    = "direct" then captured-result (pubs, outer, body, globals, before-tokens info, symbol, param, right)
    = "r" then captured-result (scope, outer, body, globals, before-tokens info, symbol, param, right)
    otherwise bad-file tokens

pending-result is fn ((pubs : List String, env : List String, body : String, globals : String, tokens : List String, param : String, right : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd tokens
  rest is more tokens
  annotation is fold-check (second tokens, ":", fold-check (third tokens, "Function", vacant (env, name)))
  valid is fold-check (hd rest, "is", annotation)
  stored is remember-body (env, "/pending", tl rest)
  pending is stored prepend name prepend (key-for "/pending-name")
  valid
    = "ok" then (pubs, pending, "factory-forward", "r", "", param, body, globals, right, Empty String)
    otherwise bad-file tokens

factory-form is fn ((ty : String, token : String)) -> String
  ty
    = "nullary" then "closed"
    otherwise fold-check (token, "{", "literal")

factory-result is fn ((pubs : List String, env : List String, body : String, globals : String, tokens : List String, ty : String, param : String, right : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  symbol is find-name (env, "/function")
  action is factory-form (ty, hd tokens)
  action
    = "closed" then closed-factory (pubs, env, body, globals, tokens, symbol)
    = "literal" then captured-result (pubs, env, body, globals, tokens, symbol, param, right)
    otherwise pending-result (pubs, env, body, globals, tokens, param, right)

# TOPAL-COMPILER-FUNCTION-PARAMETER-001. A direct application
# template stores its operand tokens, checked in the declaring scope.
# A forwarding template has no application and returns its input tag.
parameter-action is fn ((env : List String, ty : String, tokens : List String)) -> String
  ty
    = "r" then fold-check (hd tokens, "", "ok")
    otherwise usable (expr-value (simple-expr (env, tokens, "", "", "0")), "ok")

function-template is fn ((pubs : List String, env : List String, ty : String, name : String, body : String, globals : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  symbol is find-name (env, "/function")
  tokens is tl line
  check is fold-check (hd line, name, id-name name)
  valid is fold-check (parameter-action (env, ty, tokens), "ok", check)
  ref is "@template." concat symbol
  retained is remember-body (pubs, ref, tokens)
  scope is retained prepend (function-context env) prepend (key-for ("/returned-context/" concat ref))
  valid
    = "ok" then (scope, scope, "factory-done", ty, "", "", body, globals, "0", Empty String)
    otherwise bad-file line

# TOPAL-TYPE-UNION-001. Collect labels before publishing the nominal
# type. A nullary alternative advances the tag but consumes no slot.
sum-start is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd line
  prior is close-function (mode, result-ty, subject-ty, value, body)
  syntax is fold-check (second line, "is", fold-check (hd (more line), "", available-label (pubs, name)))
  valid is usable (prior, syntax)
  scope is pubs prepend "pending" prepend (key-for ("/type/" concat name))
  valid
    = "ok" then (scope, Empty String, "union", name, "", "", "", globals concat prior, "", Empty String)
    otherwise bad-file line

sum-classifier is fn (name : String) -> String
  name
    = "Int" then "i"
    = "String" then "s"
    = "Boolean" then "b"
    = "Unit" then "u"
    otherwise "bad"

pair-payload is fn (tokens : List String) -> String
  nil is Empty String
  initial is (nil prepend "done", "", "left")
  final is tokens fold initial { state, token } state pair-read token
  result is pair-state final
  fold-check (hd result, "done", second result)

named-payload is fn ((pubs : List String, token : String)) -> String
  ty is find-name (pubs, "/type/" concat token)
  size is find-name (pubs, "/sum/" concat ty)
  size
    = "" then sum-classifier token
    otherwise ty

listed-payload is fn ((pubs : List String, fields : List String)) -> String
  ty is binding-classifier (pubs, fields)
  depth is numeric-depth ty
  ty
    = "j" then ty
    = "L$n_" then ty
    otherwise usable (depth, ty)

payload-type is fn (pubs : List String, line : List String) -> String
  token is third line
  token
    = "(" then pair-payload (more line)
    = "List" then listed-payload (pubs, skip-two line)
    otherwise fold-check (hd (more line), "", named-payload (pubs, token))

sum-payload is fn (pubs : List String, line : List String) -> String
  marker is second line
  marker
    = "" then ""
    = ":" then pubs payload-type line
    otherwise "bad"

alternative-layout is fn ((pubs : List String, tag : String, payload : String)) -> String
  machine is find-name (pubs, "/record/" concat tag)
  payload
    = "record" then (unicode-scalar-characters machine) fold "k" { text, ch } text layout-letter ("" concat ch)
    otherwise slot-layout payload

record-alternative is fn ((pubs : List String, labels : List String, name : String, slots : String, index : String, count : String, globals : String, position : String, tag : String, payload : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  scope is pubs prepend (decimal index) prepend (key-for ("/index/" concat tag))
  next is increment position
  slot is scope prepend payload prepend (key-for ("/payload/" concat tag)) prepend (decimal next) prepend (key-for ("/slot/" concat tag))
  typed is slot prepend "unary" prepend (key-for ("/arity/" concat tag))
  payload
    = "bad" then bad-file labels
    = "" then (scope, labels prepend tag, "union", name, slots, increment index, count concat "x", globals, position, Empty String)
    otherwise (typed, labels prepend tag, "union", name, slots concat (alternative-layout (pubs, tag, payload)), increment index, count concat "x", globals, next, Empty String)

# TOPAL-COMPILER-SUM-EQUALITY-001. Compare fields in canonical
# label order after entering the branch for the matching tag.
slot-member is fn ((env : List String, tag : String, machine : String, body : String, prior : String, valid : String), label : String) -> (List String, String, String, String, String, String)
  key is package-key (tag, label)
  ty is find-name (env, key)
  index is find-name (env, key concat "/index")
  a is "%left." concat index
  b is "%right." concat index
  result is "%equal." concat index
  code is body concat a concat " = extractvalue " concat machine concat " %left, " concat index concat "
" concat b concat " = extractvalue " concat machine concat " %right, " concat index concat "
" concat (compare-operands (env, index, ty, a, b)) concat "
" concat result concat " = and i1 " concat prior concat ", %same." concat index concat "
"
  ty
    = "s" then (env, tag, machine, code, result, valid)
    = "b" then (env, tag, machine, code, result, valid)
    = "i" then (env, tag, machine, code, result, valid)
    otherwise (env, tag, machine, code, result, "bad")

slot-definition is fn ((env : List String, tag : String, machine : String, body : String, prior : String, valid : String)) -> String
  valid
    = "ok" then "define internal fastcc i1 @same.record." concat tag concat "(" concat machine concat " %left, " concat machine concat " %right) {
" concat body concat "ret i1 " concat prior concat "
}
"
    otherwise ""

declared-slot is fn ((scope : List String, labels : List String, name : String, slots : String, index : String, count : String, globals : String, position : String, tag : String, tokens : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  schema is record-classifier (scope, tag, tokens)
  machine is record-machine (schema, tag)
  fields is record-keys (schema, tag)
  initial is (schema, tag, machine, "", "true", usable (machine, "ok"))
  code is slot-definition (fields fold initial { state, x } state slot-member x)
  names is fields fold (schema prepend "//end-package") { state, label } state prepend label
  header is names prepend ("//package/" concat tag) prepend machine prepend (key-for ("/record/" concat tag))
  payload is usable (code, "record")
  record-alternative (header, labels, name, slots, index, count, globals concat code, position, tag, payload)

sum-alternative is fn ((pubs : List String, labels : List String, name : String, slots : String, index : String, count : String, globals : String, position : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  tag is hd line
  valid is available-label (pubs, tag)
  payload is fold-check (valid, "ok", pubs sum-payload line)
  scope is pubs prepend "constructor" prepend (key-for tag)
  form is fold-check (valid, "ok", fold-check (second line, ":", third line))
  form
    = "Record" then declared-slot (scope, labels, name, slots, index, count, globals, position, tag, skip-two line)
    otherwise record-alternative (scope, labels, name, slots, index, count, globals, position, tag, payload)

sum-owner is fn ((env : List String, ty : String), tag : String) -> (List String, String)
  (env prepend ty prepend (key-for ("/label/" concat tag)), ty)

sum-scope is fn ((env : List String, ty : String)) -> List String
  env

# A nested arm calls the earlier type's comparison directly.
# The list of transitive display dependencies is finite because
# pending or later declarations cannot supply a payload.
sum-comparison is fn ((scope : List String, name : String)) -> String
  ty is find-name (scope, "/type/" concat name)
  args is (typed-operand (ty, "%a")) concat ", " concat (typed-operand (ty, "%b"))
  code is compare-sum (scope, "test", ty, "%a", "%b")
  "define internal fastcc i1 @same." concat ty concat "(" concat args concat ") {
" concat code concat "
ret i1 %same.test
}
"

sum-dependency is fn ((pubs : List String, children : List String), tag : String) -> (List String, List String)
  ty is find-name (pubs, "/payload/" concat tag)
  shape is product-shape ty
  shape
    = "sum" then (pubs, (prepend-all (children, scope-tokens (pubs, "/children/" concat ty))) prepend ty)
    otherwise (pubs, children)

sum-children is fn ((pubs : List String, children : List String), ty : String) -> List String
  children
    Empty then pubs
    Entry (one, rest) then remember-body (pubs, "/children/" concat ty, children)

finish-sum is fn ((pubs : List String, labels : List String, name : String, slots : String, count : String)) -> List String
  ty is "N" concat slots concat "_" concat name concat "_"
  scope is pubs prepend ty prepend (key-for ("/type/" concat name)) prepend count prepend (key-for ("/sum/" concat ty))
  initial is scope prepend "//end-options"
  options is labels fold initial { state, x } state prepend x
  named is options prepend ("//options/" concat ty)
  final is labels fold (named, ty) { state, tag } state sum-owner tag
  paths is labels fold (sum-scope final, Empty String) { state, x } state sum-dependency x
  paths sum-children ty

variant-separator is fn (x : String) -> String
  x
    = "," then "member"
    = ")" then "closed"
    otherwise "bad"

variant-member is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, x : String, tag : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  final is line pair-next x
  status is hd final
  status
    = "done" then record-alternative (pubs, env, result-ty, subject-ty, value, body, globals, stamp, tag, second final)
    = "bad" then bad-file line
    otherwise (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, final)

variant-start is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, x : String, tag : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  initial is line prepend "done" prepend "" prepend "left"
  x
    = "(" then (pubs, env, "pair", result-ty, subject-ty, value, body, globals, stamp, initial)
    otherwise record-alternative (pubs, env, result-ty, subject-ty, value, body, globals, stamp, tag, named-payload (pubs, x))

variant-step is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String), x : String) -> (List String, List String, String, String, String, String, String, String, String, List String)
  index is decimal value
  tag is result-ty concat "." concat index
  scope is pubs prepend index prepend (key-for ("/position/" concat tag))
  mode
    = "member" then variant-start (scope, env, mode, result-ty, subject-ty, value, body, globals, stamp, line, x, tag)
    = "pair" then variant-member (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line, x, tag)
    = "union" then (pubs, env, variant-separator x, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise bad-file line

variant-end is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  scope is finish-sum (pubs, env, result-ty, subject-ty, body)
  mode
    = "closed" then (scope, scope, "initial", "", "", "", "", globals concat (sum-comparison (scope, result-ty)), "", Empty String)
    otherwise bad-file line

variant-declaration is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd line
  prior is close-function (mode, result-ty, subject-ty, value, body)
  tokens is more line
  syntax is fold-check (second line, "is", fold-check (hd tokens, "(", available-label (pubs, name)))
  valid is usable (prior, fold-check (syntax, "ok", "member"))
  scope is pubs prepend "variant" prepend (key-for name)
  members is tl tokens
  initial is (scope, Empty String, valid, name, "", "", "", globals concat prior, "", Empty String)
  final is members fold initial { state, x } state variant-step x
  variant-end final

# Keep the operation and its forwarding path in the checked header.
# Only a direct selection depends on the caller's snapshot. Check a
# closed argument or an earlier forwarding signature even if unused.
scope-operation is fn (tokens : List String) -> String
  member is hd tokens
  args is tl tokens
  label is id-name member
  args
    Empty then label
    Entry (one, rest) then usable (expr-value (simple-expr (Empty String, args, "", "", "0")), label)

scope-forward is fn ((pubs : List String, line : List String, name : String, ty : String, symbol : String)) -> List String
  callee is hd line
  path is scope-tokens (pubs, "/scope-path/" concat callee)
  result is scope-result (pubs, callee)
  check is fold-check (second line, name, fold-check (third line, "", usable (hd path, "ok")))
  valid is fold-check (result, ty, check)
  valid
    = "ok" then path prepend symbol
    otherwise Empty String

scope-path is fn ((pubs : List String, line : List String, name : String, ty : String, symbol : String)) -> List String
  first is hd line
  first
    = name then (Empty String) prepend symbol
    otherwise scope-forward (pubs, line, name, ty, symbol)

scope-body is fn ((pubs : List String, line : List String, name : String)) -> List String
  first is hd line
  first
    = name then tl line
    otherwise scope-tokens (pubs, "/scope-body/" concat first)

checked-template is fn ((scope : List String, ty : String, valid : String, body : String, globals : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  valid
    = "ok" then (scope, scope, "factory-done", ty, "", "", body, globals, "0", Empty String)
    otherwise bad-file scope

scope-template is fn ((pubs : List String, env : List String, ty : String, mode : String, name : String, body : String, globals : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  symbol is find-name (env, "/function")
  tokens is scope-body (pubs, line, name)
  path is scope-path (pubs, line, name, ty, symbol)
  check is fold-check (scope-operation tokens, "ok", id-name name)
  valid is fold-check (mode, "ordinary", usable (hd path, check))
  retained is remember-body (pubs, "/scope-body/" concat symbol, tokens)
  scope is (remember-body (retained, "/scope-path/" concat symbol, path)) prepend "yes" prepend (key-for "/callable")
  ty
    = "r" then bad-file line
    otherwise checked-template (scope, ty, valid, body, globals)

result-tail is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  checked is expression (env, line, "", "", stamp)
  ref is expr-value checked
  ref
    = "" then bad-file line
    otherwise (pubs, env, "returned", result-ty, "", "", body, globals, stamp, Empty String)

# A retained path ends in a direct application. Every forwarding
# edge must preserve both classifiers, both arguments and their
# order. Only a previously checked path can be extended.
forwarded-operation is fn ((pubs : List String, name : String, operation : String, right : String, ty : String, line : List String)) -> List String
  callee is hd line
  tail is more line
  input is find-name (pubs, package-key (name, right))
  other is find-name (pubs, "/operation-input/" concat callee)
  prior is scope-tokens (pubs, "/operation-path/" concat callee)
  signature is fold-check (find-name (pubs, package-key (callee, other)), input, find-name (pubs, package-key (callee, "/result")))
  call is fold-check (second line, "(", fold-check (third line, operation, fold-check (hd tail, ",", fold-check (second tail, right, "ok"))))
  end is fold-check (third tail, ")", fold-check (hd (more tail), "", usable (hd prior, "ok")))
  check is fold-check (signature, ty, fold-check (call, "ok", end))
  check
    = "ok" then prior prepend name
    otherwise Empty String

operation-path is fn ((pubs : List String, name : String, operation : String, right : String, ty : String, line : List String)) -> List String
  call is hd line
  matches is fold-check (second line, right, fold-check (third line, "", fold-check (call, operation, "direct")))
  matches
    = "direct" then (Empty String) prepend name
    otherwise forwarded-operation (pubs, name, operation, right, ty, line)

callable-template is fn ((pubs : List String, name : String, ty : String, code : String, data : String, line : List String, right : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  labels is package-labels (pubs, name)
  operation is hd labels
  path is operation-path (pubs, name, operation, right, ty, line)
  scope is remember-body (pubs, "/operation-path/" concat name, path)
  valid is fold-check (third labels, "", fold-check (second labels, right, usable (hd path, "ok")))
  checked-template (scope prepend "yes" prepend (key-for "/callable"), ty, valid, code, data)

snapshot-template is fn ((pubs : List String, name : String, ty : String, code : String, data : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  right is find-name (pubs, "/operation-input/" concat name)
  retained is remember-body (pubs, "/package-body/" concat name, line)
  scope is retained prepend "yes" prepend (key-for "/callable")
  right
    = "" then checked-template (scope, ty, usable (hd line, "ok"), code, data)
    otherwise callable-template (pubs, name, ty, code, data, line, right)

statement is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  mode
    = "record-body" then record-body (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "namespace-template" then scope-template (pubs, env, result-ty, subject-ty, value, body, globals, tl line)
    = "snapshot-template" then snapshot-template (pubs, value, result-ty, body, globals, tl line)
    = "union" then sum-alternative (pubs, env, result-ty, subject-ty, value, body, globals, stamp, tl line)
    = "factory" then factory-result (pubs, env, body, globals, tl line, subject-ty, value, stamp)
    = "factory-forward" then forward-result (pubs, env, body, globals, tl line, value, stamp)
    = "template" then function-template (pubs, env, result-ty, value, body, globals, tl line)
    = "statements" then function-statement (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, tl line)
    = "subject-exit" then skipped-result (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, tl line)
    = "exited" then skipped-result (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, tl line)
    = "result-exited" then result-tail (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, tl line)
    otherwise bad-file line

# Lower delayed actions in their own blocks. An empty list never
# reaches the entry block, so projections require a live list cell.
branch-in is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, test : String, next-mode : String, scope : List String, projection : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  nil is Empty String
  begin is body concat "%t." concat stamp concat "=" concat test concat "
br i1 %t." concat stamp concat ",label %y" concat stamp concat ",label %n" concat stamp concat "
y" concat stamp concat ":
"
  raw is expected-expression (scope, action-operand line, begin concat projection, globals, increment stamp, result-ty)
  answer is raw result-contract result-ty
  ty is expr-type answer
  code is (expr-code answer) concat "ret " concat (typed-operand (ty, expr-value answer)) concat "
n" concat stamp concat ":
"
  ty
    = result-ty then (pubs, next-arm (env, line), next-mode, result-ty, subject-ty, value, code, expr-data answer, expr-stamp answer, nil)
    otherwise bad-file line

branch is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, test : String, next-mode : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  branch-in (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line, test, next-mode, env, "")

string-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, operand-name : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  test is "call i1 @equal(ptr " concat value concat ", ptr " concat operand-name concat ")"
  separator-word is hd line
  separator-word
    = "then" then branch (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, tl line, test, "cases")
    otherwise bad-file line

bound-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is second line
  ty is find-name (env, name)
  ty
    = "s" then string-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, skip-two line, local-reference (env, name))
    otherwise bad-file line

case-key is fn (line : List String) -> String
  which is second line
  which
    = q"""q then "/literal/" concat (third line)
    = "/intern" then "/literal/" concat (third line)
    otherwise "/bound/" concat which

literal-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  label is constant-name (env, "@key.", stamp)
  key is third line
  key
    = "/empty-string" then string-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, more line, "@empty")
    otherwise string-case (pubs, env, mode, result-ty, subject-ty, value, body, globals concat label concat " = " concat key, stamp, more line, label)

fresh-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  which is second line
  which
    = q"""q then literal-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "/intern" then string-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, more line, third line)
    otherwise bound-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

comparison-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  key is case-key line
  seen is find-name (env, key)
  scope is env prepend "seen" prepend (key-for key)
  seen
    = "seen" then bad-file line
    otherwise fresh-case (pubs, scope, mode, result-ty, subject-ty, value, body, globals, stamp, line)

default-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  mode
    = "cases" then return-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, tl line)
    otherwise bad-file line

text-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  matcher is hd line
  matcher
    = "=" then comparison-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "otherwise" then default-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise bad-file line

# TOPAL-DECISION-LIST-001. Entry bindings belong exclusively to
# the nonempty edge, in either source order.
empty-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  valid is fold-check (second line, "then", mode)
  valid
    = "value" then branch (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, skip-two line, "icmp eq ptr " concat value concat ", null", "entry")
    = "empty-arm" then return-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, skip-two line)
    otherwise bad-file line

entry-arm is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, scope : List String, projection : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  mode
    = "value" then branch-in (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line, "icmp ne ptr " concat value concat ", null", "empty-arm", scope, projection)
    = "entry" then return-in (pubs, env, mode, result-ty, subject-ty, value, body concat projection, globals, stamp, line, scope)
    otherwise bad-file line

entry-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  left is third line
  tail is more line
  right is second tail
  rest is more tail
  a is fold-check (hd line, "Entry", vacant (env, left))
  b is fold-check (second line, "(", a)
  c is fold-check (hd tail, ",", b)
  d is fold-check (third tail, ")", c)
  e is fold-check (hd rest, "then", d)
  scope is env prepend (element-of subject-ty) prepend (key-for left)
  valid is fold-check (vacant (scope, right), "ok", e)
  code is "%x." concat left concat " = " concat (head-load (subject-ty, value)) concat "
%x." concat right concat " = call ptr " concat (list-tail subject-ty) concat "(ptr " concat value concat ")
"
  valid
    = "ok" then entry-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, tl rest, scope prepend subject-ty prepend (key-for right), code)
    otherwise bad-file line

list-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  pattern is hd line
  pattern
    = "Empty" then empty-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "Entry" then entry-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise bad-file line

list-rest is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  pattern is hd line
  pattern
    = "otherwise" then return-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, tl line)
    otherwise list-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

# TOPAL-DECISION-BOOLEAN-001. A rule action is evaluated only on
# its selected edge. The second edge must cover the remaining value.
boolean-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  tag is hd line
  tail is skip-two line
  valid is fold-check (second line, "then", tag)
  valid
    = "true" then branch (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, tail, "icmp ne ptr " concat value concat ", null", "false")
    = "false" then branch (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, tail, "icmp eq ptr " concat value concat ", null", "true")
    otherwise bad-file line

finish-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, valid : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  valid
    = mode then return-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise bad-file line

remaining-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  tag is hd line
  valid is fold-check (second line, "then", tag)
  tag
    = "otherwise" then return-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, tl line)
    otherwise finish-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, skip-two line, valid)

# TOPAL-DECISION-COMPARISON-001 and TOPAL-DECISION-OPERAND-EXPRESSION-001.
# The operand starts on the preceding nonmatching edge. Use the same
# typed operations as ordinary expressions on the saved subject.
order-name is fn (op : String) -> String
  op
    = "<" then "less"
    = ">" then "greater"
    = "<=" then "at-most"
    = ">=" then "at-least"
    otherwise ""

checked-order is fn ((fn-name : String, stack : List String, ty : String, right : String, code : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  nil is Empty String
  fn-name
    = "" then ("bad", "", "", "", "")
    otherwise end-expr (integer-op (nil, stack, ty, right, code, globals, stamp))

test-integer is fn ((op : String, base : String, left : String, ty : String, right : String, code : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  nil is Empty String
  fn-name is order-name op
  equality is nil prepend left prepend base prepend op
  order is nil prepend left prepend "b" prepend fn-name prepend (number-frame base)
  op
    = "=" then end-expr (equality-op (nil, equality, ty, right, code, globals, stamp))
    = "/=" then end-expr (equality-op (nil, equality, ty, right, code, globals, stamp))
    otherwise checked-order (fn-name, order, ty, right, code, globals, stamp)

# TOPAL-FUNCTION-RECURSION-INT-001 and its increasing dual. Only
# the first rule over the original Int parameter can prove a bound.
progress-op is fn (op : String) -> String
  op
    = "<=" then "-"
    = ">=" then "+"
    otherwise "bad"

# TOPAL-COMPILER-RECURSION-EUCLIDEAN-001. The complementary
# branch proves a nonzero divisor only for this exact zero test.
euclidean-base is fn ((env : List String, line : List String)) -> String
  base is more line
  name is find-name (env, "/dividend")
  test is fold-check (hd line, "=", fold-check (integer-value (second line), "0", "modulo"))
  value is fold-check (hd base, "absolute", fold-check (second base, name, test))
  fold-check (third base, "", value)

decision-progress is fn ((env : List String, line : List String)) -> String
  position is find-name (env, "/position")
  position
    = "euclidean" then euclidean-base (env, line)
    otherwise progress-op (hd line)

direct-rule is fn ((env : List String, mode : String, value : String, line : List String)) -> String
  param is find-name (env, "/parameter")
  first is fold-check (hd env, key-for "/direct", decision-progress (env, line))
  subject is fold-check (value, "%x." concat param, first)
  bound is usable (integer-value (second line), subject)
  literal is fold-check (third line, "then", bound)
  fold-check (mode, "value", literal)

# Recognize the whole argument (parameter +/- positive-literal) at
# every occurrence. The base action never sees the recursive binding.
# TOPAL-COMPILER-RECURSION-NAT-001. Compare canonical decimal
# lengths before digits. The limit can carry beyond any machine width.
step-width is fn (digits : String) -> String
  (unicode-scalar-characters digits) fold "" { state, ch } state concat "1"

within-limit is fn ((digits : String, limit : String)) -> String
  a is step-width digits
  b is step-width limit
  a
    = b then fold-check (name-order (digits, limit), "before", "close")
    otherwise fold-check (name-order (a, b), "before", "close")

step-limit is fn ((input : String, op : String, bound : String)) -> String
  key is input concat op
  key
    = "n-" then fold-check (natural-digits bound, "yes", decimal (increment (reverse-text bound)))
    otherwise "/unbounded"

bounded-step is fn ((digits : String, limit : String)) -> String
  limit
    = "/unbounded" then "close"
    = "bad" then "bad"
    otherwise within-limit (digits, limit)

positive-step is fn ((token : String, limit : String)) -> String
  literal is integer-value token
  literal
    = "" then "bad"
    = "0" then "bad"
    otherwise fold-check (natural-digits literal, "yes", bounded-step (literal, limit))

step-start is fn ((name : String, token : String)) -> String
  token
    = name then "open"
    = "{" then "bad"
    = "return" then "bad"
    otherwise "scan"

proof-first is fn (position : String) -> String
  position
    = "right" then "before"
    otherwise "parameter"

proof-close is fn ((position : String, token : String)) -> String
  position
    = "left" then fold-check (token, ",", "after")
    otherwise fold-check (token, ")", "scan")

# A flat unmeasured field may vary independently. Reject nested
# application packages until their calls can be checked separately.
other-argument is fn ((name : String, phase : String, token : String)) -> String
  token
    = name then "bad"
    = "return" then "bad"
    = "{" then "bad"
    = "(" then "bad"
    = "," then fold-check (phase, "before", "parameter")
    = ")" then fold-check (phase, "after", "scan")
    otherwise phase

proof-transition is fn ((name : String, param : String, op : String, limit : String, position : String, phase : String, token : String)) -> String
  phase
    = "scan" then step-start (name, token)
    = "open" then fold-check (token, "(", proof-first position)
    = "parameter" then fold-check (token, param, "operation")
    = "operation" then fold-check (token, op, "literal")
    = "literal" then positive-step (token, limit)
    = "close" then proof-close (position, token)
    = "before" then other-argument (name, phase, token)
    = "after" then other-argument (name, phase, token)
    otherwise "bad"

proof-step is fn ((name : String, param : String, op : String, limit : String, position : String, phase : String), token : String) -> (String, String, String, String, String, String)
  next is proof-transition (name, param, op, limit, position, phase, token)
  (name, param, op, limit, position, next)

proof-end is fn ((name : String, param : String, op : String, limit : String, position : String, phase : String)) -> String
  phase

edge-result is fn ((env : List String, name : String, ty : String)) -> String
  result is find-name (env, "/result/" concat name)
  result
    = "" then ty
    otherwise result

edge-scope is fn ((env : List String, name : String, ty : String, inputs : String)) -> List String
  prior is find-name (env, name)
  prior
    = "" then register-header (declare-name (env, name, inputs), call-key (name, inputs), function-context env, edge-result (env, name, ty))
    otherwise env

# The syntax check covers every use of this one callee in the
# fallback. No other function receives the proven Int to Nat step.
unary-edge is fn ((env : List String, name : String, ty : String, input : String)) -> List String
  input
    = "n" then edge-scope (env prepend name prepend (key-for "/restore"), name, ty, "n.")
    otherwise edge-scope (env, name, ty, "i.")

measured-edge is fn ((env : List String, name : String, ty : String, position : String)) -> List String
  left is find-name (env, "/left-type")
  right is find-name (env, "/right-type")
  inputs is left concat "." concat right
  key is position concat "/" concat name
  scope is edge-scope (env prepend key prepend (key-for "/restore"), name, ty, inputs)
  register-call (scope, name, left, right, inputs, "ordinary")

checked-edge is fn ((env : List String, name : String, ty : String, input : String, position : String)) -> List String
  position
    = "" then unary-edge (env, name, ty, input)
    otherwise measured-edge (env, name, ty, position)

check-edges is fn ((env : List String, ty : String, line : List String, op : String)) -> List String
  name is find-name (env, "/direct")
  param is find-name (env, "/parameter")
  input is find-name (env, param)
  position is find-name (env, "/position")
  initial is (name, param, op, find-name (env, "/limit"), position, "scan")
  final is line fold initial { state, x } state proof-step x
  valid is proof-end final
  valid
    = "scan" then checked-edge (env, name, ty, input, position)
    otherwise env

three-tokens is fn ((line : List String, a : String, b : String, c : String, valid : String)) -> String
  fold-check (hd line, a, fold-check (second line, b, fold-check (third line, c, valid)))

euclidean-edge is fn ((env : List String, ty : String, line : List String)) -> List String
  name is find-name (env, "/direct")
  left is find-name (env, "/dividend")
  right is find-name (env, "/parameter")
  start is three-tokens (line, "otherwise", name, "(", "ok")
  args is more line
  operands is three-tokens (args, right, ",", left, start)
  last is more args
  end is three-tokens (last, "%", right, ")", operands)
  valid is fold-check (hd (more last), "", end)
  scope is env prepend ("%x." concat right) prepend (key-for "/nonzero")
  valid
    = "ok" then measured-edge (scope, name, ty, "euclidean")
    otherwise env

fallback-scope is fn ((env : List String, ty : String, line : List String)) -> List String
  op is find-name (env, "/step")
  op
    = "modulo" then euclidean-edge (env, ty, line)
    = "-" then check-edges (env, ty, line, op)
    = "+" then check-edges (env, ty, line, op)
    otherwise env

integer-matcher is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  nil is Empty String
  initial is ("then", nil, nil)
  rest is tl line
  parts is rest fold initial { state, x } state split-tokens x
  operand is expression (env, before-tokens parts, body, globals, stamp)
  matched is test-integer (hd line, integer-base subject-ty, value, expr-type operand, expr-value operand, expr-code operand, expr-data operand, expr-stamp operand)
  direction is direct-rule (env, mode, value, line)
  limit is step-limit (subject-ty, direction, integer-value (second line))
  next is env prepend limit prepend (key-for "/limit") prepend direction prepend (key-for "/step")
  ty is expr-type matched
  test is "icmp ne ptr " concat (expr-value matched) concat ", null"
  ty
    = "b" then branch (pubs, next, mode, result-ty, subject-ty, value, expr-code matched, expr-data matched, expr-stamp matched, after-tokens parts, test, "cases")
    otherwise bad-file line

integer-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  matcher is hd line
  matcher
    = "otherwise" then default-case (pubs, fallback-scope (env, result-ty, line), mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise integer-matcher (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

enum-branch is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, tag : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  index is find-name (env, "/index/" concat tag)
  branch (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line, "icmp eq i32 " concat value concat ", " concat index, "cases")

enum-arm is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  tag is hd line
  seen is increment (find-name (env, "/matched"))
  size is enum-size (env, subject-ty)
  labeled is env prepend "yes" prepend (key-for ("/matched/" concat tag))
  scope is labeled prepend seen prepend (key-for "/matched")
  seen
    = size then return-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, skip-two line)
    otherwise enum-branch (pubs, scope, mode, result-ty, subject-ty, value, body, globals, stamp, skip-two line, tag)

# TOPAL-DECISION-ENUM-001. Count only distinct alternatives of the
# subject's declared enum. The final untested label completes the table.
enum-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  tag is hd line
  already is find-name (env, "/matched/" concat tag)
  classifier is find-name (env, "/label/" concat tag)
  distinct is fold-check (already, "", fold-check (classifier, subject-ty, "ok"))
  valid is fold-check (second line, "then", distinct)
  valid
    = "ok" then enum-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise bad-file line

# TOPAL-DECISION-OPTIONAL-001. A Some cell is read exclusively on
# the present edge. The next arm receives the original lexical scope.
payload-code is fn ((name : String, slot : String)) -> String
  name
    = "_" then ""
    otherwise slot

unbox-payload is fn ((ty : String, name : String, value : String)) -> String
  tmp is "%x." concat name
  cell is "%entry.pair." concat name
  item is cell concat ".item"
  tail is cell concat ".tail"
  payload is payload-of ty
  shape is boxed-product payload
  shape
    = "pair" then cell concat " = call ptr @left(ptr " concat value concat ")
" concat (extract-pair ("ptr", cell, item, tail)) concat (pair-code (carrier payload, tmp, item, tail, "i", hd (raw-fields payload)))
    otherwise tmp concat " = call ptr @left(ptr " concat value concat ")
"

present-arm is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is second line
  scope is field-scope (env, name, payload-of subject-ty)
  slot is unbox-payload (subject-ty, name, value)
  projection is payload-code (name, slot)
  mode
    = "value" then branch-in (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, more line, "icmp ne ptr " concat value concat ", null", "none-arm", scope, projection)
    = "some-arm" then return-in (pubs, env, mode, result-ty, subject-ty, value, body concat projection, globals, stamp, more line, scope)
    otherwise bad-file line

some-arm is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  valid is fold-check (third line, "then", parameter-name (env, second line))
  valid
    = "ok" then present-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise bad-file line

none-arm is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  valid is fold-check (second line, "then", mode)
  valid
    = "value" then branch (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, skip-two line, "icmp eq ptr " concat value concat ", null", "some-arm")
    = "none-arm" then return-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, skip-two line)
    otherwise bad-file line

optional-arm is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  pattern is hd line
  pattern
    = "Some" then some-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "None" then none-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise bad-file line

optional-rest is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  pattern is hd line
  pattern
    = "otherwise" then return-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, tl line)
    otherwise optional-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

# TOPAL-DECISION-UNION-001. A payload projection is dominated by
# its tag match. Repeated binder spellings in different arms need
# separate SSA operands and must never enter the following scope.
sum-pattern is fn ((env : List String, payload : String, line : List String)) -> String
  payload
    = "record" then "bad"
    = "" then fold-check (second line, "then", "ok")
    otherwise fold-check (third line, "then", parameter-name (env, second line))

sum-next is fn ((env : List String, ty : String, seen : String)) -> String
  size is find-name (env, "/sum/" concat ty)
  seen
    = size then "sum-end"
    otherwise "cases"

sum-arm is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, tag : String, payload : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  seen is (find-name (env, "/matched")) concat "x"
  next is sum-next (env, subject-ty, seen)
  matched is env prepend seen prepend (key-for "/matched") prepend "yes" prepend (key-for ("/matched/" concat tag))
  operand is typed-operand (subject-ty, value)
  code is body concat "%tag." concat stamp concat " = extractvalue " concat operand concat ", 0
"
  test is "icmp eq i32 %tag." concat stamp concat ", " concat (find-name (env, "/index/" concat tag))
  name is second line
  ref is "%payload." concat stamp
  slot is find-name (env, "/slot/" concat tag)
  project is ref concat " = extractvalue " concat operand concat ", " concat slot concat "
"
  local is field-scope (env, name, payload)
  scope is local prepend ref prepend (key-for ("/local/" concat name)) prepend "//block"
  payload
    = "" then branch (pubs, matched, mode, result-ty, subject-ty, value, code, globals, stamp, skip-two line, test, next)
    otherwise branch-in (pubs, matched, mode, result-ty, subject-ty, value, code, globals, stamp, more line, test, next, scope, payload-code (name, project))

sum-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  tag is hd line
  owner is find-name (env, "/label/" concat tag)
  prior is find-name (env, "/matched/" concat tag)
  payload is find-name (env, "/payload/" concat tag)
  distinct is fold-check (prior, "", fold-check (owner, subject-ty, "ok"))
  valid is fold-check (distinct, "ok", sum-pattern (env, payload, line))
  valid
    = "ok" then sum-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line, tag, payload)
    otherwise bad-file line

sum-match is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  form is find-name (env, hd line)
  tag is variant-tag (env, hd line, third line)
  valid is fold-check (second line, "at", tag)
  form
    = "variant" then sum-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, (more line) prepend valid)
    = "constructor" then sum-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise bad-file line

enum-match is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  token is hd line
  token
    = "otherwise" then default-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise enum-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

nominal-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  size is find-name (env, "/sum/" concat subject-ty)
  size
    = "" then enum-match (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise sum-match (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

# TOPAL-DECISION-RESULT-001 and TOPAL-DECISION-ERROR-CODE-001.
# The arm labels identify disjoint alternatives. The table keeps
# one scope for coverage and creates a fresh payload scope only
# while checking the selected action.
qualified-error is fn (line : List String) -> String
  middle is more line
  tail is more middle
  code is arithmetic-index (hd tail)
  finish is fold-check (third tail, "then", fold-check (second tail, ")", code))
  ns is fold-check (second middle, "lang", fold-check (third middle, "arithmetic", finish))
  label is fold-check (third line, "code", fold-check (hd middle, "is", ns))
  fold-check (hd line, "Error", fold-check (second line, "(", label))

result-pattern is fn (line : List String) -> String
  token is hd line
  token
    = "Ok" then token
    = "Error" then token
    otherwise "bad"

result-alternative is fn ((env : List String, line : List String)) -> String
  token is second line
  token
    = "(" then qualified-error line
    otherwise fold-check (third line, "then", fold-check (parameter-name (env, token), "ok", result-pattern line))

# One Ok and either a complete vocabulary or a final whole Error.
error-coverage is fn (env : List String) -> String
  count is find-name (env, "/tested-codes")
  count
    = "4" then "seen"
    otherwise find-name (env, "/arm/Error")

result-coverage is fn (env : List String) -> String
  ok is find-name (env, "/arm/Ok")
  ok
    = "seen" then error-coverage env
    otherwise ""

result-available is fn ((env : List String, label : String)) -> String
  seen is find-name (env, "/arm/" concat label)
  label
    = "bad" then "bad"
    = "" then "bad"
    = "Ok" then seen
    otherwise seen concat (error-coverage env)

mark-result-arm is fn ((env : List String, label : String)) -> List String
  marked is env prepend "seen" prepend (key-for ("/arm/" concat label))
  prior is find-name (env, "/tested-codes")
  cases is (find-name (env, "/switch")) concat "  i32 " concat label concat ", label %result." concat label concat "
"
  label
    = "Ok" then marked
    = "Error" then marked
    otherwise marked prepend (increment prior) prepend (key-for "/tested-codes") prepend cases prepend (key-for "/switch")

switch-default is fn (fallback : String) -> String
  fallback
    = "seen" then "Error"
    otherwise "invalid"

switch-end is fn (fallback : String) -> String
  fallback
    = "seen" then ""
    otherwise "result.invalid:
call void @corrupt()
unreachable
"

result-dispatch is fn ((env : List String, value : String)) -> String
  cases is find-name (env, "/switch")
  fallback is find-name (env, "/arm/Error")
  dispatch is "%result.tag = load i64, ptr " concat value concat ", align 8
%result.success = icmp eq i64 %result.tag, 0
br i1 %result.success, label %result.Ok, label %result."
  code is "%result.code" stored-code "%result.problem"
  cases
    = "" then dispatch concat "Error
"
    otherwise dispatch concat "test
result.test:
%result.problem = call ptr @r(ptr " concat value concat ")
" concat code concat "switch i32 %result.code, label %result." concat (switch-default fallback) concat " [
" concat cases concat "]
" concat (switch-end fallback)

join-item is fn ((prior : String, ref : String, label : String)) -> String
  item is "[ " concat ref concat ", %edge." concat label concat " ]"
  prior
    = "" then item
    otherwise prior concat ", " concat item

# TOPAL-COMPILER-LEXICAL-RETURN-RESULT-DECISION-ACTIONS-001.
# Each value crosses a named edge, so even actions with internal
# control flow contribute exactly one predecessor to the typed join.
result-join is fn ((env : List String, value : String, ty : String)) -> String
  arms is find-name (env, "/arms")
  incoming is find-name (env, "/incoming")
  machine is carrier ty
  (result-dispatch (env, value)) concat arms concat "result.join:
%result.answer = phi " concat machine concat " " concat incoming concat "
ret " concat machine concat " %result.answer
"

result-style is fn (style : String) -> String
  style
    = "exited" then "result-exited"
    otherwise "returned"

result-finish is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, style : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  covered is result-coverage env
  nil is Empty String
  covered
    = "seen" then (pubs, env, result-style style, result-ty, "", "", body concat (result-join (env, value, result-ty)), globals, stamp, nil)
    otherwise (pubs, env, "result-table", result-ty, subject-ty, value, body, globals, stamp, nil)

consistent-style is fn ((earlier : String, style : String, valid : String)) -> String
  earlier
    = "" then valid
    = style then valid
    otherwise "bad"

result-action is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, label : String, scope : List String, projection : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  prefix is "result." concat label concat ":
" concat projection
  raw is expected-expression (scope, action-operand line, prefix, globals, increment stamp, result-ty)
  answer is raw result-contract result-ty
  ty is expr-type answer
  style is action-kind line
  earlier is find-name (env, "/action-style")
  valid is consistent-style (earlier, style, fold-check (ty, result-ty, "ok"))
  incoming is join-item (find-name (env, "/incoming"), expr-value answer, label)
  code is (find-name (env, "/arms")) concat (expr-code answer) concat "br label %edge." concat label concat "
edge." concat label concat ":
br label %result.join
"
  next is (mark-result-arm (env, label)) prepend style prepend (key-for "/action-style")
  saved is next prepend code prepend (key-for "/arms") prepend incoming prepend (key-for "/incoming")
  valid
    = "ok" then result-finish (pubs, saved, mode, result-ty, subject-ty, value, body, expr-data answer, expr-stamp answer, line, style)
    otherwise bad-file line

result-binding is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, label : String, ty : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is second line
  ref is "%payload." concat stamp
  scope is (field-scope (env, name, ty)) prepend ref prepend (key-for ("/operand/" concat name))
  slot is result-load (ref, value, ty)
  result-action (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, more line, label, scope, payload-code (name, slot))

result-choice is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String, label : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  label
    = "Ok" then result-binding (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line, label, success-type subject-ty)
    = "Error" then result-binding (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line, label, "bound-error")
    otherwise result-action (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, more (more (more line)), label, env, "")

result-arm is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  label is result-alternative (env, line)
  invalid is result-available (env, label)
  invalid
    = "" then result-choice (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line, label)
    otherwise bad-file line

typed-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  inner is payload-of subject-ty
  inner
    = "" then nominal-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise optional-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

nominal-decision is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  payload is result-number subject-ty
  payload
    = "" then typed-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise result-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

container-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  item is element-of subject-ty
  item
    = "" then nominal-decision (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise list-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

initial-case is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  subject-ty
    = "b" then boolean-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "i" then integer-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "n" then integer-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "q" then integer-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "y" then result-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "z" then result-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "v" then result-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "p" then result-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "6" then result-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "s" then text-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise container-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

# TOPAL-COMPILER-LEXICAL-RETURN-COMPLETE-DECISION-SUBJECT-001.
# Check the grammar and completeness of a table without resolving
# its matcher operands, binding a pattern or generating an action.
bare-pattern is fn ((xs : List String, tag : String)) -> String
  fold-check (second xs, "", tag)

named-pattern is fn (xs : List String) -> String
  name is parameter-name (Empty String, second xs)
  shape is fold-check (third xs, "", name)
  fold-check (shape, "ok", hd xs)

list-pattern is fn (xs : List String) -> String
  tail is more xs
  a is fold-check (second xs, "(", parameter-name (Empty String, third xs))
  b is fold-check (hd tail, ",", a)
  c is fold-check (parameter-name (Empty String, second tail), "ok", b)
  d is fold-check (third tail, ")", c)
  e is fold-check (hd (more tail), "", d)
  fold-check (e, "ok", "Entry")

exit-pattern is fn (xs : List String) -> String
  tag is hd xs
  comparison is usable (second xs, "comparison")
  tag
    = "true" then bare-pattern (xs, tag)
    = "false" then bare-pattern (xs, tag)
    = "Empty" then bare-pattern (xs, tag)
    = "None" then bare-pattern (xs, tag)
    = "Entry" then list-pattern xs
    = "Some" then named-pattern xs
    = "Ok" then named-pattern xs
    = "Error" then named-pattern xs
    = "<" then comparison
    = ">" then comparison
    = "=" then comparison
    = "<=" then comparison
    = ">=" then comparison
    = "!=" then comparison
    otherwise "bad"

exit-rule is fn (line : List String) -> String
  nil is Empty String
  pieces is line fold ("then", nil, nil) { state, x } state split-tokens x
  usable (hd (after-tokens pieces), exit-pattern (before-tokens pieces))

other-pattern is fn (tag : String) -> String
  tag
    = "true" then "false"
    = "false" then "true"
    = "Some" then "None"
    = "None" then "Some"
    = "Ok" then "Error"
    = "Error" then "Ok"
    = "Entry" then "Empty"
    = "Empty" then "Entry"
    otherwise "fallback"

# TOPAL-COMPILER-LEXICAL-RETURN-FALLBACK-DECISION-SUBJECT-001.
# Mixed alternatives require a final fallback. A two-case table
# with complementary alternatives is already complete.
exit-progress is fn ((required : String, tag : String)) -> String
  required
    = "" then other-pattern tag
    = tag then "done"
    otherwise "fallback"

exit-match is fn ((required : String, tag : String)) -> String
  tag
    = "bad" then "bad"
    otherwise exit-progress (required, tag)

exit-table-state is fn ((required : String, line : List String)) -> String
  tag is hd line
  tag
    = "otherwise" then usable (required, usable (second line, "done"))
    otherwise exit-match (required, exit-rule line)

exit-table is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  pending is exit-table-state (subject-ty, line)
  nil is Empty String
  pending
    = "bad" then bad-file line
    = "done" then (pubs, env, "exited", result-ty, "", "", body, globals, stamp, nil)
    otherwise (pubs, env, "pending-exit", result-ty, pending, "", body, globals, stamp, nil)

decision-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  mode
    = "nested-body" then nested-body (pubs, env, result-ty, subject-ty, value, body, globals, stamp, line)
    = "subject-exit" then exit-table (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "pending-exit" then exit-table (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "some-arm" then optional-rest (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "none-arm" then optional-rest (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "result-table" then result-arm (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "true" then remaining-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "false" then remaining-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "value" then initial-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "empty-arm" then list-rest (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "entry" then list-rest (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "cases" then initial-case (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise bad-file line

# TOPAL-COMPILER-NAMESPACE-FUNCTION-ALIAS-001 and
# TOPAL-COMPILER-NAMESPACE-USE-001. A Scope binding at source root
# retains a marker in the compiler's environment. It emits no code.
scope-origin is fn ((name : String, source : String)) -> String
  source
    = "root" then snapshot-key name
    otherwise source

scope-binding is fn ((pubs : List String, env : List String, name : String, source : String, body : String, globals : String, stamp : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  origin is scope-origin (name, source)
  valid is usable (origin, vacant (env, name))
  snapshot is env prepend ("//snapshot/" concat (snapshot-key name)) prepend origin prepend (key-for ("/snapshot/" concat name))
  next is snapshot prepend "scope" prepend (key-for name)
  valid
    = "ok" then (pubs, next, "root", "root", "", "", body, globals, stamp, Empty String)
    otherwise bad-file env

scope-input is fn (xs : List String) -> List String
  token is hd xs
  token
    = "use" then tl xs
    otherwise xs

scope-source is fn ((env : List String, xs : List String)) -> String
  tokens is scope-input xs
  origin is scope-reference (env, hd tokens)
  fold-check (second tokens, "", usable (origin, origin))

static-operation is fn (tokens : List String) -> String
  op is second tokens
  op
    = "context" then "static-object"
    = "identity" then "static-object"
    = "view" then "static-object"
    otherwise "bad"

root-initializer is fn ((env : List String, tokens : List String)) -> String
  first is hd tokens
  first
    = "lang" then static-operation tokens
    otherwise scope-source (env, tokens)

root-action is fn ((env : List String, line : List String)) -> String
  form is second line
  tail is more line
  form
    = "is" then root-initializer (env, skip-two line)
    = ":" then fold-check (third line, "Scope", fold-check (hd tail, "is", scope-source (env, tl tail)))
    otherwise "bad"

published-line is fn (line : List String) -> List String
  form is third line
  form
    = "is" then tl line
    = ":" then tl line
    otherwise Empty String

root-tokens is fn (line : List String) -> List String
  first is hd line
  first
    = "pub" then published-line line
    otherwise line

use-scope is fn ((pubs : List String, env : List String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  source is scope-source (env, line)
  source
    = "bad" then bad-file line
    otherwise (pubs, env, "value", "root", "w", "@root.scope", body, globals, stamp, Empty String)

root-form is fn ((name : String, source : String)) -> String
  name
    = "use" then "use"
    = "" then "invalid"
    otherwise source

# A static object reserves a source name but never enters the
# initialized root data snapshot. Its kind and identity remain in
# the checker only. Runtime name resolution rejects all such values.
function-view is fn ((env : List String, name : String)) -> String
  many is find-name (env, "/overloaded/" concat name)
  contract is find-name (env, "/declared-effect/" concat name)
  fold-check (many, "", usable (contract, contract))

checked-view is fn ((env : List String, name : String, ty : String)) -> String
  ty
    = "type-object" then "lang TypeView/primitive/type:" concat name
    = "function" then function-view (env, name)
    otherwise "bad"

static-query is fn ((env : List String, tokens : List String)) -> String
  name is second tokens
  ty is find-name (env, name)
  op is fold-check (third tokens, "", hd tokens)
  op
    = "context" then fold-check (name, "", "lang LanguageContext/topal/v0.1.0-0/(" concat (find-name (env, "/features")) concat ")")
    = "identity" then fold-check (ty, "type-object", "lang Identity/Type/type:" concat name)
    = "view" then checked-view (env, name, ty)
    otherwise "bad"

static-status is fn ((query : String, valid : String)) -> String
  query
    = "bad" then "bad"
    otherwise valid

static-binding is fn ((pubs : List String, env : List String, body : String, globals : String, stamp : String, tokens : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd tokens
  query is static-query (env, more tokens)
  direct is fold-check (second tokens, "is", fold-check (third tokens, "lang", context-revision env))
  valid is fold-check (direct, "ok", binding-name (env, name))
  status is static-status (query, valid)
  next is env prepend query prepend (key-for ("/static/" concat name)) prepend "static-object" prepend (key-for name)
  status
    = "ok" then (pubs, next, "root", "root", "", "", body, globals, stamp, Empty String)
    = "discard" then (pubs, env, "root", "root", "", "", body, globals, stamp, Empty String)
    otherwise bad-file tokens

# A separately named Constraint value has its own identity.
# Only its display descriptor is needed at run time. Keep the
# predicate and its classifier reachable in the checked scope.
constraint-binding is fn ((pubs : List String, env : List String, body : String, globals : String, stamp : String, tokens : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd tokens
  source is more tokens
  owner is second source
  kind is find-name (env, "/constructor/" concat owner)
  a is fold-check (second tokens, ":", fold-check (hd source, "is", third source))
  b is fold-check (a, "", fold-check (kind, "int", vacant (env, name)))
  label is "@constraint." concat name
  data is globals concat label concat " = " concat (encode ("<Constraint " concat name concat ">"))
  scope is env prepend "!" prepend (key-for name) prepend label prepend (key-for ("/operand/" concat name))
  next is scope prepend owner prepend (key-for ("/evidence/" concat name))
  b
    = "ok" then (pubs, next, "root", "root", "", "", body, data, stamp, Empty String)
    otherwise bad-file tokens

constraint-form is fn ((line : List String, form : String)) -> String
  field is fold-check (second line, ":", third line)
  field
    = "Constraint" then "//rule"
    otherwise form

# TOPAL-COMPILER-CAPABILITY-COMPOSE-001. A sorted sequence of
# letters denotes one set of promises. A sorted, duplicate-free
# List of those sequences denotes the alternatives. Their private
# spellings never become target symbols or runtime values.
promise-code is fn (name : String) -> String
  name
    = "Equality" then "e"
    = "Foldable" then "f"
    = "Indexed" then "i"
    = "Keyed" then "k"
    = "Membership" then "m"
    = "Ordering" then "o"
    otherwise ""

promise-label is fn (letter : String) -> String
  letter
    = "e" then "Equality"
    = "f" then "Foldable"
    = "i" then "Indexed"
    = "k" then "Keyed"
    = "m" then "Membership"
    otherwise "Ordering"

promise-separator is fn ((prior : String, separator : String, text : String)) -> String
  prior
    = "" then text
    otherwise prior concat separator concat text

promise-choice is fn (prior : String, group : String) -> String
  text is (unicode-scalar-characters group) fold "" { out, ch } promise-separator (out, " and ", promise-label ("" concat ch))
  promise-separator (prior, " or ", text)

promise-insert is fn (groups : List String, item : String) -> List String
  missing is split-remaining (cut-at (groups, item))
  missing
    = "" then groups
    otherwise add-capture (groups, item)

promise-pair is fn ((groups : List String, left : String), right : String) -> (List String, String)
  both is left concat right
  letters is (unicode-scalar-characters both) fold (Empty String) { out, ch } out promise-insert ("" concat ch)
  item is letters fold "" { text, letter } text concat letter
  (groups promise-insert item, left)

promise-groups is fn ((groups : List String, left : String)) -> List String
  groups

promise-cross is fn ((groups : List String, right : List String), left : String) -> (List String, List String)
  final is right fold (groups, left) { state, x } state promise-pair x
  (promise-groups final, right)

promise-product is fn ((groups : List String, right : List String)) -> List String
  groups

promise-combine is fn ((left : List String, op : String, right : List String)) -> List String
  nil is Empty String
  valid is usable (hd right, op)
  valid
    = "start" then right
    = "and" then promise-product (left fold (nil, right) { state, x } state promise-cross x)
    = "or" then right fold left { out, x } out promise-insert x
    otherwise nil

promise-atom is fn ((env : List String, token : String)) -> List String
  code is promise-code token
  code
    = "" then scope-tokens (env, "/promise/" concat token)
    otherwise (Empty String) prepend code

promise-operator is fn (token : String) -> String
  token
    = "and" then token
    = "or" then token
    otherwise "bad"

# The pending operator and the alternatives to its left are
# restored together. Both operators associate to the left.
promise-after is fn ((env : List String, stack : List String, prior : List String, token : String)) -> (List String, List String, List String, String)
  saved is cut-at (tl stack, "/open")
  left is ordered (before-tokens saved)
  terms is promise-combine (left, hd stack, prior)
  token
    = ")" then (env, after-tokens saved, terms, usable (hd terms, "next"))
    otherwise (env, stack, prior, promise-operator token)

promise-next is fn ((env : List String, stack : List String, prior : List String, op : String), token : String) -> (List String, List String, List String, String)
  terms is promise-combine (prior, op, promise-atom (env, token))
  saved is prior fold (stack prepend "/open") { out, x } out prepend x
  token
    = "(" then (env, saved prepend op, Empty String, "start")
    otherwise (env, stack, terms, usable (hd terms, "next"))

promise-step is fn ((env : List String, stack : List String, prior : List String, op : String), token : String) -> (List String, List String, List String, String)
  op
    = "bad" then (env, stack, prior, op)
    = "next" then promise-after (env, stack, prior, token)
    otherwise (env, stack, prior, op) promise-next token

promise-end is fn ((env : List String, stack : List String, prior : List String, op : String)) -> List String
  valid is fold-check (hd stack, "", op)
  valid
    = "next" then prior
    otherwise Empty String

promise-expression is fn (tokens : List String) -> List String
  marker is second tokens
  marker
    = "is" then skip-two tokens
    = ":" then tl (more tokens)
    otherwise tokens

promise-head is fn (prior : String, token : String) -> String
  prior
    = "(" then token
    otherwise prior

promise-route is fn ((kind : String, form : String)) -> String
  kind
    = "promise" then "//promise"
    otherwise form

promise-form is fn ((env : List String, line : List String, form : String)) -> String
  token is (promise-expression line) fold "(" { prior, x } prior promise-head x
  code is promise-code token
  kind is find-name (env, token)
  mode is usable (code, "promise")
  mode
    = "promise" then "//promise"
    otherwise promise-route (kind, form)

promise-name is fn ((env : List String, name : String)) -> String
  capitalized is enum-name name
  valid is fold-check (find-name (env, name), "", fold-check (promise-code name, "", capitalized))
  valid
    = "ok" then valid
    otherwise binding-name (env, name)

promise-binding is fn ((env : List String, line : List String)) -> String
  a is fold-check (third line, "Capability", fold-check (hd (more line), "is", "ok"))
  key is second line
  key
    = "is" then promise-name (env, hd line)
    = ":" then fold-check (a, "ok", promise-name (env, hd line))
    otherwise "observe"

promise-line is fn ((pubs : List String, env : List String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  nil is Empty String
  tokens is promise-expression line
  final is tokens fold (env, nil, nil, "start") { state, x } state promise-step x
  terms is promise-end final
  name is hd line
  scope is env prepend "promise" prepend (key-for name)
  next is remember-body (scope, "/promise/" concat name, terms)
  allowed is fold-check (find-name (env, "/features"), "", context-revision env)
  valid is fold-check (allowed, "ok", usable (hd terms, promise-binding (env, line)))
  valid
    = "observe" then (pubs, env, "promise", "root", "", terms fold "" { prior, x } prior promise-choice x, body, globals, stamp, nil)
    = "discard" then (pubs, env, "root", "root", "", "", body, globals, stamp, nil)
    = "ok" then (pubs, next, "root", "root", "", "", body, globals, stamp, nil)
    otherwise bad-file line

root-statement is fn ((pubs : List String, env : List String, body : String, globals : String, stamp : String, tokens : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  line is root-tokens tokens
  source is root-action (env, line)
  name is hd line
  form is promise-form (env, line, constraint-form (line, root-form (name, source)))
  form
    = "//promise" then promise-line (pubs, env, body, globals, stamp, line)
    = "//rule" then constraint-binding (pubs, env, body, globals, stamp, tokens)
    = "static-object" then static-binding (pubs, env, body, globals, stamp, tokens)
    = "invalid" then bad-file tokens
    = "use" then use-scope (pubs, env, body, globals, stamp, line)
    = "bad" then statement-line (pubs, env, "root", "root", "", "", body, globals, stamp, line)
    otherwise scope-binding (pubs, env, name, source, body, globals, stamp)

# Root expressions use the same locals, calls and checked operators
# as any function. Keep display formatting at the module boundary.
root-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  bindings is pubs prepend ".root" prepend (key-for "/function")
  prior is close-function (mode, result-ty, subject-ty, value, body)
  prior
    = "" then bad-file line
    otherwise root-statement (pubs, bindings, "", globals concat prior, "0", line)

enum-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  next is enum-declaration (pubs, line)
  prior is close-function (mode, result-ty, subject-ty, value, body)
  valid is usable (prior, usable (hd next, "ok"))
  valid
    = "ok" then (next, next, "initial", "", "", "", "", globals concat prior, "", Empty String)
    otherwise bad-file line

# TOPAL-COMPILER-CONSTRAINT-VALIDATE-001. A retained declaration
# checks the predicate in a scope containing only its typed argument.
predicate-input is fn (family : String) -> String
  family
    = "Boolean" then "b"
    = "String" then "s"
    = "Int" then "i"
    = "Nat" then "n"
    = "Rational" then "q"
    otherwise ""

constraint-family is fn (family : String) -> String
  family
    = "Int" then "int"
    otherwise usable (predicate-input family, "refined")

constraint-syntax is fn (tokens : List String) -> String
  form is more tokens
  param is third form
  tail is more form
  a is fold-check (hd form, "constraint", fold-check (second form, "{", id-name param))
  b is fold-check (a, "ok", fold-check (hd tail, "}", constraint-family (third tokens)))
  usable (hd (tl tail), b)

# A closed comparison against zero needs only direction and
# zero evidence. Keep an arbitrary canonical Int bound for other
# integer comparisons. Unsupported proofs cannot admit a literal.
string-proof is fn ((op : String, terms : List String)) -> String
  kind is hd terms
  literal is second terms
  direct is fold-check (kind, q"""q, fold-check (literal, "/empty-string", op))
  kind
    = "/intern" then fold-check (literal, "@empty", op)
    otherwise direct

predicate-limit is fn ((ty : String, op : String, terms : List String)) -> String
  x is hd terms
  check is fold-check (second terms, "", "ok")
  ty
    = "b" then fold-check (op, "", "true")
    = "s" then fold-check (third terms, "", string-proof (op, terms))
    otherwise fold-check (check, "ok", usable (integer-value x, op))

predicate-proof is fn ((ty : String, param : String, terms : List String)) -> String
  operator is predicate-limit (ty, second terms, skip-two terms)
  fold-check (hd terms, param, operator)

predicate-output is fn (ty : String) -> String
  ty
    = "b" then "~b_"
    = "s" then "~s_"
    = "i" then "y"
    = "n" then "z"
    = "q" then "v"
    otherwise ""

predicate-module is fn ((name : String, param : String, family : String, ref : String, code : String)) -> String
  label is "@constraint." concat name concat ".domain"
  declaration is label concat " = " concat (encode ("root." concat name concat "(" concat family concat ")"))
  declaration concat "define internal ptr @predicate." concat name concat "(ptr %x." concat param concat ") {
" concat code concat "ret ptr " concat ref concat "
}
"

# The same binding supplies the executable predicate and the
# evidence for checking closed operands. It cannot capture a root.
predicate-definition is fn ((env : List String, name : String, line : List String, data : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  family is third line
  ty is predicate-input family
  param is third (more line)
  terms is tl (more (more line))
  local is (Empty String) prepend ty prepend (key-for param) prepend (".predicate." concat name) prepend (key-for "/function")
  answer is simple-expr (local, terms, "", "", "0")
  code is predicate-module (name, param, family, expr-value answer, expr-code answer)
  scope is env prepend ty prepend (key-for ("/base/" concat name)) prepend (predicate-output ty) prepend (key-for ("/checked/" concat name))
  bound is integer-value (third terms)
  facts is scope prepend bound prepend (key-for ("/bound/" concat name)) prepend (literal-sign bound) prepend (key-for ("/bound-sign/" concat name))
  fields is facts prepend (predicate-proof (ty, param, terms)) prepend (key-for ("/predicate/" concat name))
  valid is fold-check (expr-type answer, "b", usable (expr-value answer, "ok"))
  valid
    = "ok" then (fields, fields, "initial", "", "", "", "", data concat (expr-data answer) concat code, "", Empty String)
    otherwise bad-file line

# A nonempty finite interval containing zero needs no comparison
# of arbitrary magnitudes. ModNat additionally fixes its lower bound.
modular-start is fn ((family : String, low-end : String)) -> String
  positive is natural-digits low-end
  valid is fold-check (family, "ModInt", usable (low-end, "modular"))
  low-end
    = "0" then "modular"
    otherwise fold-check (positive, "bad", valid)

# Normalize only a parenthesized lower literal. Check both
# delimiters before exposing the ordinary inclusive-bound grammar.
canonical-limits is fn (tokens : List String) -> List String
  open is fold-check (hd tokens, "(", second tokens)
  close is hd (more tokens)
  valid is fold-check (close, ")", open)
  valid
    = "(" then (tl (more tokens)) prepend (third tokens) prepend "("
    otherwise tokens

# TOPAL-COMPILER-MODULAR-001. The exact bounds belong to the
# nominal type. Display uses the declaration name even when a
# different declaration has exactly the same representatives.
modular-display is fn ((ty : String, name : String)) -> String
  label is "@" concat ty concat ".name"
  text is label concat " = " concat (encode (name concat " "))
  text concat "define internal ptr @" concat ty concat ".text(ptr %value) {
  %shown = call ptr @join(ptr " concat label concat ", ptr %value)
  ret ptr %shown
}
"

# Subtract the origin, reduce modulo high - low + 1 and
# restore the origin. No finite width enters the calculation.
modular-runtime is fn ((ty : String, first : String, last : String)) -> String
  start is "@" concat ty concat ".start"
  end is "@" concat ty concat ".end"
  one is "@" concat ty concat ".one"
  a is start concat " = " concat (encode first)
  b is end concat " = " concat (encode last)
  c is one concat " = " concat (encode "1")
  a concat b concat c concat "define internal ptr @" concat ty concat ".reduce(ptr %value) {
  %span = call ptr @f..int.subtract(ptr " concat end concat ", ptr " concat start concat ")
  %size = call ptr @f..int.add(ptr %span, ptr " concat one concat ")
  %index = call ptr @f..int.subtract(ptr %value, ptr " concat start concat ")
  %relative = call ptr @f..int.modulo(ptr %index, ptr %size)
  %digits = call ptr @f..int.add(ptr %relative, ptr " concat start concat ")
  %canonical = call ptr @flat(ptr %digits)
  ret ptr %canonical
}
"

modular-definition is fn ((env : List String, name : String, tokens : List String, data : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  ty is declared-number (name, "E")
  first is integer-value (second tokens)
  last is integer-value (hd (more tokens))
  scope is env prepend ty prepend (key-for ("/type/" concat name))
  fields is scope prepend first prepend (key-for ("/min/" concat ty)) prepend last prepend (key-for ("/max/" concat ty))
  checked is fields prepend ("~" concat name concat "_") prepend (key-for ("/checked/" concat ty))
  domain is "@" concat ty concat ".domain = " concat (encode ("root." concat name concat "(Int)"))
  library is (modular-display (ty, name)) concat (modular-runtime (ty, first, last))
  (checked, checked, "initial", "", "", "", "", data concat domain concat library, "", Empty String)

modular-limits is fn ((family : String, tokens : List String)) -> String
  low-end is integer-value (second tokens)
  tail is more tokens
  high-end is integer-value (hd tail)
  a is fold-check (hd tokens, "(", fold-check (third tokens, "..=", second tail))
  b is fold-check (a, ")", fold-check (third tail, "", natural-digits high-end))
  fold-check (b, "yes", modular-start (family, low-end))

# Resolve only earlier finite inclusive range declarations. Keep
# all later occurrences bound to that checked lexical source.
declared-limits is fn ((env : List String, tokens : List String)) -> List String
  tail is second tokens
  tail
    = "" then scope-tokens (env, "/interval/" concat (hd tokens))
    otherwise canonical-limits tokens

interval-definition is fn ((pubs : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd line
  reversed is ordered (skip-two line)
  bounds is (ordered (reversed prepend ")")) prepend "("
  free is fold-check (second line, "is", available-label (pubs, name))
  valid is fold-check (free, "ok", modular-limits ("ModInt", bounds))
  scope is pubs prepend "static-object" prepend (key-for name)
  fields is remember-body (scope, "/interval/" concat name, bounds)
  prior is close-function (mode, result-ty, subject-ty, value, body)
  form is usable (prior, valid)
  form
    = "modular" then (fields, fields, "initial", "", "", "", "", globals concat prior, "", Empty String)
    otherwise bad-file line

constructor-family is fn (pubs : List String, line : List String) -> String
  family is third line
  family
    = "ModNat" then modular-limits (family, declared-limits (pubs, more line))
    = "ModInt" then modular-limits (family, declared-limits (pubs, more line))
    otherwise constraint-syntax line

constructor-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  name is hd line
  a is fold-check (second line, "is", available-label (pubs, name))
  kind is fold-check (a, "ok", pubs constructor-family line)
  scope is pubs prepend "static-object" prepend (key-for name)
  definition is remember-body (scope, "/nominal/" concat name, skip-two line)
  next is definition prepend kind prepend (key-for ("/constructor/" concat name))
  prior is close-function (mode, result-ty, subject-ty, value, body)
  valid is usable (prior, kind)
  valid
    = "modular" then modular-definition (next, name, declared-limits (pubs, more line), globals concat prior)
    = "bad" then bad-file line
    otherwise predicate-definition (next, name, line, globals concat prior)

constraint-head is fn (tail : String) -> String
  tail
    = "constraint" then "//constructor"
    otherwise ""

declaration-head is fn ((form : String, tail : String)) -> String
  form
    = "ModInt" then "//constructor"
    = "ModNat" then "//constructor"
    = "Int" then constraint-head tail
    = "Nat" then constraint-head tail
    = "String" then constraint-head tail
    = "Rational" then constraint-head tail
    = "Boolean" then constraint-head tail
    otherwise form

interval-declaration is fn (line : List String) -> String
  valid is enum-name (hd line)
  valid
    = "ok" then "//interval"
    otherwise declaration-head (third line, "..=")

numeric-declaration is fn (line : List String) -> String
  tail is hd (more line)
  tail
    = "..=" then interval-declaration line
    otherwise declaration-head (third line, tail)

top-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  head is numeric-declaration line
  head
    = "//interval" then interval-definition (pubs, mode, result-ty, subject-ty, value, body, globals, line)
    = "//constructor" then constructor-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "Union" then sum-start (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "Variant" then variant-declaration (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "Enum" then enum-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "fn" then new-function (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise root-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

# A Union declaration can follow evaluated entry bindings. Retain
# the entry's code and SSA position while checking its alternatives.
entry-union is fn ((env : List String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  key is "/entry/" concat (hd line)
  saved is env prepend body prepend (key-for (key concat "/body")) prepend stamp prepend (key-for key)
  sum-start (saved, saved, "initial", "", "", "", "", globals, "", line)

root-declaration is fn ((pubs : List String, env : List String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  form is fold-check (second line, "is", third line)
  form
    = "Union" then entry-union (env, body, globals, stamp, line)
    otherwise root-statement (pubs, env, body, globals, stamp, line)

resume-sum is fn ((scope : List String, name : String, globals : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  key is "/entry/" concat name
  stamp is find-name (scope, key)
  data is globals concat (sum-comparison (scope, name))
  stamp
    = "" then top-line (scope, scope, "initial", "", "", "", "", data, "", line)
    otherwise root-declaration (scope, scope, find-name (scope, key concat "/body"), data, stamp, line)

after-sum is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  scope is finish-sum (pubs, env, result-ty, subject-ty, body)
  env
    Empty then bad-file line
    Entry (one, rest) then resume-sum (scope, result-ty, globals, line)

unindented is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  mode
    = "union" then after-sum (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "root" then root-declaration (pubs, env, body, globals, stamp, line)
    otherwise top-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

read-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  indent-word is hd line
  indent-word
    = "  " then statement (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    = "    " then decision-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, tl line)
    = "" then (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise unindented (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

# Keep the file state intact between tokens. Repacking the ten
# fields just to dispatch every token consumes the scratch arena.
token-action is fn (x : String) -> String
  x
    = "
" then "line"
    otherwise "token"

file-action is fn (mode : String, x : String) -> String
  mode
    = "bad" then "bad"
    otherwise token-action x

source-line is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  action is fold-check (hd line, "}", fold-check (third line, "{", hd (more line)))
  action
    = "foreach" then (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise read-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, ordered line)

file-step is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String), x : String) -> (List String, List String, String, String, String, String, String, String, String, List String)
  action is mode file-action x
  action
    = "bad" then bad-file line
    = "line" then source-line (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)
    otherwise (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line prepend x)

# Native private values. The code generator constructs these LLVM
# definitions as ordinary text. No Topal function gets a raw address.
display-loop is fn ((label : String, params : String, advance : String, render : String)) -> String
  "define internal ptr " concat label concat "(ptr %list" concat params concat ") {
entry:
  br label %walk
walk:
  %xs = phi ptr [%list, %entry], [%tail, %item]
  %start = phi ptr [@empty, %entry], [%added, %item]
  %end = phi ptr [@empty.text, %entry], [%closed, %item]
  %empty = icmp eq ptr %xs, null
  br i1 %empty, label %done, label %item
item:
  %tail = call ptr " concat advance concat "(ptr %xs)
" concat render concat "
  %opened = call ptr @join(ptr %start, ptr @entry.text)
  %shown = call ptr @join(ptr %opened, ptr %text)
  %added = call ptr @join(ptr %shown, ptr @separator)
  %closed = call ptr @join(ptr %end, ptr @end.text)
  br label %walk
done:
  %result = call ptr @join(ptr %start, ptr %end)
  ret ptr %result
}
"

list-display-loop is fn ((label : String, projection : String, machine : String)) -> String
  render is "  %head = " concat projection concat "
  %text = call ptr %render(" concat machine concat " %head)"
  display-loop (label, ", ptr %render", "@r", render)

count-loop is fn ((label : String, advance : String)) -> String
  "define internal ptr " concat label concat "(ptr %list) {
entry:
  br label %walk
walk:
  %current = phi ptr [%list, %entry], [%tail, %item]
  %length = phi i64 [0, %entry], [%next, %item]
  %empty = icmp eq ptr %current, null
  br i1 %empty, label %done, label %item
item:
  %tail = call ptr " concat advance concat "(ptr %current)
  %next = add i64 %length, 1
  br label %walk
done:
  %count = call ptr @decimal(i64 %length)
  ret ptr %count
}
"

runtime is fn (program : String) -> String
  definitions is llvm"@empty = private constant {i64, [0 x i8]} {i64 0, [0 x i8] c""}, align 8
@unit = private constant {i64, [2 x i8]} {i64 2, [2 x i8] c"()"}, align 8
@completed = private constant {i64, [9 x i8]} {i64 9, [9 x i8] c"Completed"}, align 8
@effect = private constant {i64, [10 x i8]} {i64 10, [10 x i8] c"Effects ()"}, align 8
@truth = private constant i8 1
@anonymous.1 = private constant {i64, [16 x i8]} {i64 16, [16 x i8] c"<anonymous fn/1>"}, align 8
@anonymous.2 = private constant {i64, [16 x i8]} {i64 16, [16 x i8] c"<anonymous fn/2>"}, align 8
@true-text = private constant {i64, [4 x i8]} {i64 4, [4 x i8] c"true"}, align 8
@false-text = private constant {i64, [5 x i8]} {i64 5, [5 x i8] c"false"}, align 8
@none.text = private constant {i64, [4 x i8]} {i64 4, [4 x i8] c"None"}, align 8
@some.text = private constant {i64, [5 x i8]} {i64 5, [5 x i8] c"Some "}, align 8
@entry.text = private constant {i64, [8 x i8]} {i64 8, [8 x i8] c"Entry ( "}, align 8
@empty.text = private constant {i64, [5 x i8]} {i64 5, [5 x i8] c"Empty"}, align 8
@end.text = private constant {i64, [2 x i8]} {i64 2, [2 x i8] c" )"}, align 8
@separator = private constant {i64, [2 x i8]} {i64 2, [2 x i8] c", "}, align 8
@opening = private constant {i64, [1 x i8]} {i64 1, [1 x i8] c"("}, align 8
@closing = private constant {i64, [1 x i8]} {i64 1, [1 x i8] c")"}, align 8
@arena = internal global [134217728 x i8] zeroinitializer, align 8
; Reserve the four pointer tables inside the private arena. Place
; the 32768 short String slots last so their size is independent of
; the immutable product, linked String and List tables before them.
; Products and Lists have 8192 slots each, linked Strings 16384.
@used = internal global i64 524288, align 8
declare void @exhausted() noreturn
declare void @corrupt() noreturn
declare void @pattern_error(ptr) noreturn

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

define internal i1 @optional.equal(ptr %left, ptr %right, i1 %flag) {
entry:
  %a = icmp ne ptr %left, null
  %b = icmp ne ptr %right, null
  %both = and i1 %a, %b
  br i1 %both, label %present, label %tags
tags:
  %same = icmp eq i1 %a, %b
  ret i1 %same
present:
  %x = call ptr @left(ptr %left)
  %y = call ptr @left(ptr %right)
  br i1 %flag, label %boolean, label %text
boolean:
  %eq = icmp eq ptr %x, %y
  ret i1 %eq
text:
  %exact = call i1 @equal(ptr %x, ptr %y)
  ret i1 %exact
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

define internal ptr @retain.if(ptr %predicate, ptr %x, ptr %tail) {
  %keep = icmp ne ptr %predicate, null
  br i1 %keep, label %take, label %skip
take:
  %added = call ptr @cons(ptr %x, ptr %tail)
  ret ptr %added
skip:
  ret ptr %tail
}

define internal ptr @reverse.into(ptr %source, ptr %destination) {
entry:
  br label %walk
walk:
  %xs = phi ptr [%source, %entry], [%tail, %item]
  %ys = phi ptr [%destination, %entry], [%next, %item]
  %empty = icmp eq ptr %xs, null
  br i1 %empty, label %done, label %item
item:
  %head = call ptr @left(ptr %xs)
  %tail = call ptr @r(ptr %xs)
  %next = call ptr @cons(ptr %head, ptr %ys)
  br label %walk
done:
  ret ptr %ys
}

define internal ptr @list.concat(ptr %left, ptr %right) {
  %backwards = call ptr @reverse.into(ptr %left, ptr null)
  %result = call ptr @reverse.into(ptr %backwards, ptr %right)
  ret ptr %result
}

define internal ptr @list.append(ptr %xs, ptr %x) {
  %last = call ptr @cons(ptr %x, ptr null)
  %result = call ptr @list.concat(ptr %xs, ptr %last)
  ret ptr %result
}

define internal ptr @singleton.cons(i8 %value, ptr %tail) {
  %node = call ptr @cell(ptr null, ptr %tail)
  store i8 %value, ptr %node, align 8
  ret ptr %node
}

define internal ptr @singleton.append(ptr %xs, i8 %value) {
  %last = call ptr @singleton.cons(i8 %value, ptr null)
  %result = call ptr @list.concat(ptr %xs, ptr %last)
  ret ptr %result
}

define internal i1 @same.length(ptr %left, ptr %right) {
entry:
  br label %walk
walk:
  %xs = phi ptr [%left, %entry], [%next.x, %item]
  %ys = phi ptr [%right, %entry], [%next.y, %item]
  %a = icmp eq ptr %xs, null
  %b = icmp eq ptr %ys, null
  %end = or i1 %a, %b
  br i1 %end, label %done, label %item
item:
  %next.x = call ptr @r(ptr %xs)
  %next.y = call ptr @r(ptr %ys)
  br label %walk
done:
  %equal = icmp eq i1 %a, %b
  ret i1 %equal
}

define internal i1 @list.equal(ptr %left, ptr %right, i1 %flag) {
entry:
  br label %walk
walk:
  %xs = phi ptr [%left, %entry], [%next.x, %item]
  %ys = phi ptr [%right, %entry], [%next.y, %item]
  %same = call i1 @optional.equal(ptr %xs, ptr %ys, i1 %flag)
  %more = icmp ne ptr %xs, null
  %advance = and i1 %same, %more
  br i1 %advance, label %item, label %done
item:
  %next.x = call ptr @r(ptr %xs)
  %next.y = call ptr @r(ptr %ys)
  br label %walk
done:
  ret i1 %same
}

define internal i1 @list.option.equal(ptr %x, ptr %y) {
  %a = icmp eq ptr %x, null
  %b = icmp eq ptr %y, null
  %missing = or i1 %a, %b
  br i1 %missing, label %tags, label %both
tags:
  %same = icmp eq i1 %a, %b
  ret i1 %same
both:
  %xs = call ptr @left(ptr %x)
  %ys = call ptr @left(ptr %y)
  %equal = call i1 @list.equal(ptr %xs, ptr %ys, i1 false)
  ret i1 %equal
}

define internal ptr @identity.text(ptr %x) {
  ret ptr %x
}

define internal ptr @completed.text(ptr %x) {
  ret ptr @completed
}

define internal ptr @effect.text(ptr %x) {
  ret ptr @effect
}

define internal ptr @boolean.text(ptr %x) {
  %flag = icmp ne ptr %x, null
  %result = select i1 %flag, ptr @true-text, ptr @false-text
  ret ptr %result
}

"llvm concat (list-display-loop ("@list.text", "call ptr @left(ptr %xs)", "ptr")) concat (count-loop ("@entry.count", "@r")) concat llvm"

define internal ptr @byte.count(ptr %text) {
entry:
  %size = call i64 @size(ptr %text)
  %count = call ptr @decimal(i64 %size)
  ret ptr %count
}

; The descriptor length fits in i64. Its decimal spelling needs
; at most 20 bytes, including the single digit for an empty value.
define internal ptr @decimal(i64 %size) {
entry:
  %digits = alloca [20 x i8], align 1
  br label %digit
digit:
  %n = phi i64 [%size, %entry], [%quotient, %digit]
  %end = phi i64 [20, %entry], [%index, %digit]
  %index = sub i64 %end, 1
  %remainder = urem i64 %n, 10
  %low = trunc i64 %remainder to i8
  %ascii = add i8 %low, 48
  %pos = getelementptr i8, ptr %digits, i64 %index
  store i8 %ascii, ptr %pos
  %quotient = udiv i64 %n, 10
  %done = icmp eq i64 %quotient, 0
  br i1 %done, label %finish, label %digit
finish:
  %length = sub i64 20, %index
  %bytes = add i64 %length, 8
  %out = call ptr @reserve(i64 %bytes)
  store i64 %length, ptr %out, align 8
  br label %move
move:
  %i = phi i64 [0, %finish], [%next, %move]
  %from = getelementptr i8, ptr %pos, i64 %i
  %value = load i8, ptr %from
  %offset = add i64 %i, 8
  %to = getelementptr i8, ptr %out, i64 %offset
  store i8 %value, ptr %to
  %next = add i64 %i, 1
  %last = icmp eq i64 %next, %length
  br i1 %last, label %return, label %move
return:
  ret ptr %out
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
  %table = getelementptr i8, ptr @arena, i64 262144
  %slot = getelementptr ptr, ptr %table, i64 %index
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
  %fits = icmp ule i64 %size, 134217720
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
  %table = getelementptr i8, ptr @arena, i64 131072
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
  br label %walk
walk:
  %current = phi ptr [%s, %begin], [%a, %push], [%b, %pop]
  %top = phi i64 [%base, %begin], [%higher, %push], [%lower, %pop]
  %offset = phi i64 [0, %begin], [%offset, %push], [%next, %pop]
  %n = load i64, ptr %current, align 8
  %node = icmp slt i64 %n, 0
  br i1 %node, label %check, label %copy
check:
  %room = icmp ule i64 %top, 134217720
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

; Storage filled in by the caller must always be fresh.
define internal ptr @cell(ptr %x, ptr %y) {
  %node = call ptr @reserve(i64 16)
  store ptr %x, ptr %node, align 8
  %link = getelementptr ptr, ptr %node, i64 1
  store ptr %y, ptr %link, align 8
  ret ptr %node
}
define internal ptr @left(ptr %p) {
  %x = load ptr, ptr %p, align 8
  ret ptr %x
}
define internal ptr @r(ptr %p) {
  %q = getelementptr ptr, ptr %p, i64 1
  %y = load ptr, ptr %q, align 8
  ret ptr %y
}

; Immutable products and List entries have separate reuse tables.
; Reserve the first 64 KiB of the table region for List entries.
define internal ptr @cons(ptr %x, ptr %y) {
  %node = call ptr @immutable.cell(ptr %x, ptr %y, i64 0)
  ret ptr %node
}
define internal ptr @p(ptr %x, ptr %y) {
  %node = call ptr @immutable.cell(ptr %x, ptr %y, i64 65536)
  ret ptr %node
}
; Mix only offsets within a page so relocation cannot affect reuse.
; Both fields must be identical. A collision replaces the table slot,
; never a cell or either of its already evaluated operands.
define internal ptr @immutable.cell(ptr %x, ptr %y, i64 %base) {
  %a = ptrtoint ptr %x to i64
  %b = ptrtoint ptr %y to i64
  %lo = and i64 %a, 4095
  %hi = and i64 %b, 4095
  %first.mix = mul i64 %lo, 251
  %second.mix = mul i64 %hi, 37
  %hash = xor i64 %first.mix, %second.mix
  %offset = and i64 %hash, 65528
  %table = getelementptr i8, ptr @arena, i64 %base
  %slot = getelementptr i8, ptr %table, i64 %offset
  %prior = load ptr, ptr %slot, align 8
  %empty = icmp eq ptr %prior, null
  br i1 %empty, label %make, label %compare
compare:
  %left = call ptr @left(ptr %prior)
  %right = call ptr @r(ptr %prior)
  %first = icmp eq ptr %x, %left
  %second = icmp eq ptr %y, %right
  %hit = and i1 %first, %second
  br i1 %hit, label %reuse, label %make
reuse:
  ret ptr %prior
make:
  %node = call ptr @cell(ptr %x, ptr %y)
  store ptr %node, ptr %slot, align 8
  ret ptr %node
}
"llvm
  diagnostic is encode "error[E-ANONYMOUS-PATTERN-IDENTITY]: repeated pattern values differ
"
  target (definitions concat "@pattern.message = " concat diagnostic concat program)

# TOPAL-BOOT-PROFILE-005. A named pure reporter is private to the
# compiler entry. A transform may also define a function with this
# spelling. The link-time flag keeps it inert for ordinary programs.
diagnostic-entry is fn (pubs : List String) -> String
  key is call-key ("compiler-diagnostic", "s.")
  output is find-name (pubs, key concat "/ordinary")
  hidden is find-name (pubs, "/hidden/compiler-diagnostic")
  many is find-name (pubs, "/overloaded/compiler-diagnostic")
  fold-check (hidden concat many, "", output)

diagnostic-header is fn (report : String) -> String
  report
    = "s" then "@topal_diagnostics_enabled = external hidden constant i8
declare void @topal_diagnostic(ptr) noreturn
"
    otherwise ""

diagnostic-branch is fn (report : String) -> String
  report
    = "s" then "  %empty = icmp eq i64 %bytes, 0
  %flag = load i8, ptr @topal_diagnostics_enabled, align 1
  %enabled = icmp ne i8 %flag, 0
  %report = and i1 %enabled, %empty
  br i1 %report, label %diagnose, label %done
diagnose:
  %detail = call ptr @f.compiler-diagnostic(ptr %input)
  %count = call i64 @size(ptr %detail)
  %bounded = icmp ule i64 %count, 2097152
  br i1 %bounded, label %check, label %fail
check:
  %silent = icmp eq i64 %count, 0
  br i1 %silent, label %done, label %write
write:
  %message = call ptr @flat(ptr %detail)
  call void @topal_diagnostic(ptr %message)
  unreachable
done:
"
    otherwise ""

text-module is fn ((program : String, entry : String, report : String)) -> String
  adapter is llvm"@topal_output_limit = external hidden constant i64
"llvm concat (diagnostic-header report) concat llvm"define ptr @solve(ptr %input) {
  %value = call ptr "llvm concat entry concat llvm"(ptr %input)
  %bytes = call i64 @size(ptr %value)
  %limit = load i64, ptr @topal_output_limit, align 8
  %fits = icmp ule i64 %bytes, %limit
  br i1 %fits, label %ok, label %fail
fail:
  call void @exhausted()
  unreachable
ok:
"llvm concat (diagnostic-branch report) concat llvm"  %result = call ptr @flat(ptr %value)
  ret ptr %result
}
"llvm
  runtime (adapter concat program)

function-end is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> String
  code is close-function (mode, result-ty, subject-ty, value, body)
  key is call-key ("solve", "s.")
  context is select-mode (pubs, key)
  output is find-name (pubs, key concat "/" concat context)
  entry is "@f." concat (qualified-symbol (pubs, "solve", "s.", context))
  valid is usable (code, fold-check (output, "s", "ok"))
  valid
    = "ok" then text-module (globals concat code, entry, diagnostic-entry pubs)
    otherwise ""

boolean-result is fn ((value : String, body : String, globals : String)) -> String
  records is ir"@yes = private constant {i64, [5 x i8]} {i64 5, [5 x i8] c"true\0A"}, align 8
@no = private constant {i64, [6 x i8]} {i64 6, [6 x i8] c"false\0A"}, align 8
"ir
  start is "define i1 @answer() {
"
  ending is "%answer = icmp ne ptr " concat value concat ", null
ret i1 %answer
}
define ptr @solve(ptr %input) {
%value = call i1 @answer()
%record = select i1 %value, ptr @yes, ptr @no
ret ptr %record
}
"
  runtime (records concat globals concat start concat body concat ending)

text-result is fn ((value : String, body : String, globals : String)) -> String
  prefix is ir"@linefeed = private constant {i64, [1 x i8]} {i64 1, [1 x i8] c"\0A"}, align 8
define internal ptr @f..answer(ptr %input) {
"ir
  ending is "%record = call ptr @join(ptr " concat value concat ", ptr @linefeed)
ret ptr %record
}
"
  text-module (globals concat prefix concat body concat ending, "@f..answer", "")

# Keep each scope independent. The private definitions have neither
# a solve entry nor visible names in the importing program.
library-end is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> String
  code is close-function (mode, result-ty, subject-ty, value, body)
  code
    = "" then ""
    otherwise globals concat code

private-library is fn ((source : String, namespace : String)) -> String
  nil is Empty String
  scope is comparison-scope (nil prepend namespace prepend (key-for "/unit"))
  start is (scope, scope, "initial", "", "", "", "", "", "", nil)
  tokens is lex-source source
  final is tokens fold start { state, x } state file-step x
  tokens
    Empty then ""
    Entry (one, rest) then library-end final

# The smallest usable delimiter is empty unless the value contains
# a quote. Grow the preferred tag only on an exact closing collision.
display-source is fn (unused : String) -> String
  show"open-tag is fn (tag : String) -> String
  tag
    = "" then "text"
    otherwise tag

extend is fn ((tag : String, candidate : String)) -> (String, String)
  candidate
    = tag then (tag concat "_", candidate)
    otherwise (tag, candidate)

scan is fn ((tag : String, prefix : String), symbol : String) -> (String, String)
  symbol
    = q"""q then (open-tag tag, "")
    otherwise extend (tag, prefix concat symbol)

delimiter is fn ((tag : String, prefix : String)) -> String
  tag

render is fn (value : String) -> String
  initial is ("", ".")
  final is (unicode-scalar-characters value) fold initial { state, ch } state scan ("" concat ch)
  tag is delimiter final
  tag concat q"""q concat value concat q"""q concat tag
"show

display-needed is fn (state : String, field : String) -> String
  field
    = "N" then "yes"
    = "G" then "yes"
    = "H" then "yes"
    = "2" then "yes"
    = "0" then "yes"
    = "3" then "yes"
    = "M" then "yes"
    = "W" then "yes"
    = "5" then "yes"
    = "6" then "yes"
    = "X" then "yes"
    = "R" then "yes"
    = "l" then "yes"
    = "s" then "yes"
    = "S" then "yes"
    otherwise state

string-display-library is fn (ty : String) -> String
  required is (unicode-scalar-characters ty) fold "no" { state, ch } state display-needed ("" concat ch)
  required
    = "yes" then private-library (display-source "", ".display.")
    otherwise "
"

# A flat product is stored as nested pairs. Render the fields from
# right to left, holding the first field until no pair remains.
pair-tail-display is fn ((ty : String, slot : String)) -> String
  ty
    = "is" then slot concat ".tail = call ptr @f..display.render(ptr " concat slot concat ".right)
"
    otherwise slot concat ".tail = call ptr @list.text(ptr " concat slot concat ".right, ptr @identity.text)
"

pair-display is fn ((ty : String, value : String, mark : String)) -> String
  slot is "%pair." concat mark
  project is extract-pair ("ptr", value, slot concat ".left", slot concat ".right")
  project concat slot concat ".first = call ptr @join(ptr @opening, ptr " concat slot concat ".left)
" concat slot concat ".next = call ptr @join(ptr " concat slot concat ".first, ptr @separator)
" concat (pair-tail-display (ty, slot)) concat slot concat ".text = call ptr @join(ptr " concat slot concat ".next, ptr " concat slot concat ".tail)
%show." concat mark concat " = call ptr @join(ptr " concat slot concat ".text, ptr @closing)
"

nominal-text is fn ((ty : String, value : String, slot : String)) -> String
  ty
    = "" then ""
    otherwise slot concat " = call ptr @" concat ty concat ".text(i32 " concat value concat ")
"

number-result-text is fn ((ty : String, value : String, slot : String)) -> String
  success is result-number ty
  success
    = "b" then slot concat " = call ptr @result.text(ptr " concat value concat ", ptr @boolean.text)
"
    = "s" then slot concat " = call ptr @result.text(ptr " concat value concat ", ptr @f..display.render)
"
    = "" then nominal-text (nominal-field (ty, "E"), value, slot)
    otherwise slot concat " = call ptr @result.text(ptr " concat value concat ", ptr @" concat success concat ".text)
"

numeric-text is fn ((ty : String, value : String, slot : String)) -> String
  nominal is modular-type ty
  nominal
    = "" then number-result-text (ty, value, slot)
    otherwise slot concat " = call ptr @" concat ty concat ".text(ptr " concat value concat ")
"

scalar-display is fn ((ty : String, value : String, mark : String)) -> String
  slot is "%show." concat mark
  ty
    = "V" then slot concat " = getelementptr i8, ptr @version.text, i64 0
"
    = "A" then slot concat " = call ptr @arithmetic.text(i32 " concat value concat ")
"
    = "t" then slot concat " = call ptr @fundamental.text(i32 " concat value concat ")
"
    = "C" then slot concat " = call ptr @comparison.text(i32 " concat value concat ")
"
    = "Z" then slot concat " = getelementptr i8, ptr @generator.closed, i64 0
"
    = "ij" then pair-display (ty, value, mark)
    = "is" then pair-display (ty, value, mark)
    = "G" then slot concat " = call ptr @pair.is.text(ptr " concat value concat ")
"
    = "j" then slot concat " = call ptr @list.text(ptr " concat value concat ", ptr @identity.text)
"
    = "d" then slot concat " = getelementptr i8, ptr @completed, i64 0
"
    = "e" then slot concat " = getelementptr i8, ptr @effect, i64 0
"
    = "i" then slot concat " = getelementptr i8, ptr " concat value concat ", i64 0
"
    = "n" then slot concat " = getelementptr i8, ptr " concat value concat ", i64 0
"
    = "q" then slot concat " = call ptr @ratio.text(ptr " concat value concat ")
"
    = "a" then slot concat " = getelementptr i8, ptr " concat value concat ", i64 0
"
    = "x" then slot concat " = call ptr @source.text(ptr " concat value concat ")
"
    = "Y" then slot concat " = call ptr @error.text(ptr " concat value concat ")
"
    = "y" then slot concat " = call ptr @result.text(ptr " concat value concat ", ptr @identity.text)
"
    = "z" then slot concat " = call ptr @result.text(ptr " concat value concat ", ptr @identity.text)
"
    = "v" then slot concat " = call ptr @result.text(ptr " concat value concat ", ptr @ratio.text)
"
    = "p" then slot concat " = call ptr @result.text(ptr " concat value concat ", ptr @result.pair.text)
"
    = "6" then slot concat " = call ptr @result.text(ptr " concat value concat ", ptr @result.row.text)
"
    = "7" then slot concat " = call ptr @range.text(ptr " concat value concat ", ptr @identity.text)
"
    = "8" then slot concat " = call ptr @range.text(ptr " concat value concat ", ptr @ratio.text)
"
    = "9" then slot concat " = call ptr @control.text(ptr " concat value concat ")
"
    = "s" then slot concat " = call ptr @f..display.render(ptr " concat value concat ")
"
    = "2" then slot concat " = call ptr @f..display.render(ptr " concat value concat ")
"
    = "u" then slot concat " = getelementptr i8, ptr @unit, i64 0
"
    = "b" then "%flag." concat mark concat " = icmp ne ptr " concat value concat ", null
" concat slot concat " = select i1 %flag." concat mark concat ", ptr @true-text, ptr @false-text
"
    otherwise numeric-text (ty, value, slot)

show-option is fn ((inner : String, value : String, mark : String)) -> String
  present is "%has." concat mark
  slot is "%payload." concat mark
  show is scalar-display (inner, slot, "p" concat mark)
  test is "%tag." concat mark concat " = icmp ne ptr " concat value concat ", null
br i1 %tag." concat mark concat ", label " concat present concat ", label %absent." concat mark concat "
absent." concat mark concat ":
br label %shown." concat mark concat "
has." concat mark concat ":
" concat slot concat " = call ptr @left(ptr " concat value concat ")
"
  test concat show concat "%some." concat mark concat " = call ptr @join(ptr @some.text, ptr %show.p" concat mark concat ")
br label %shown." concat mark concat "
shown." concat mark concat ":
%show." concat mark concat " = phi ptr [@none.text, %absent." concat mark concat "], [%some." concat mark concat ", " concat present concat "]
"

renderer-needed is fn ((prior : String, field : String, item : String)) -> String
  field
    = item then "yes"
    otherwise prior

optional-renderer is fn ((types : String, item : String, element : String)) -> String
  needed is (raw-fields types) fold "" { prior, field } renderer-needed (prior, field, item)
  needed
    = "yes" then "define internal ptr @optional." concat element concat ".text(ptr %value) {
" concat (show-option (element, "%value", "entry")) concat "ret ptr %show.entry
}
"
    otherwise ""

display-library is fn (ty : String) -> String
  library is string-display-library ty
  library
    = "" then ""
    otherwise library concat (optional-renderer (ty, "O", "i")) concat (optional-renderer (ty, "R", "s")) concat (optional-renderer (ty, "1", "q"))

number-renderer is fn (item : String) -> String
  ty is modular-type item
  ty
    = "" then "@identity.text"
    otherwise "@" concat ty concat ".text"

list-renderer is fn (item : String) -> String
  item
    = "I" then "@optional.i.text"
    = "4" then "@optional.q.text"
    = "q" then "@ratio.text"
    = "S" then "@optional.s.text"
    = "e" then "@effect.text"
    = "d" then "@completed.text"
    = "s" then "@f..display.render"
    = "2" then "@f..display.render"
    = "b" then "@boolean.text"
    otherwise number-renderer item

list-text is fn ((item : String, value : String, mark : String)) -> String
  shape is product-shape item
  shape
    = "{ptr,ptr}" then "%show." concat mark concat " = call ptr @pair." concat item concat ".text(ptr " concat value concat ")
"
    = "i32" then "%show." concat mark concat " = call ptr @tag.list.text(ptr " concat value concat ", ptr @" concat item concat ".text)
"
    otherwise "%show." concat mark concat " = call ptr @list.text(ptr " concat value concat ", ptr " concat (list-renderer item) concat ")
"

plain-display is fn ((ty : String, value : String, mark : String)) -> String
  item is element-of ty
  key is nested-key (item, numeric-depth ty)
  key
    = "/nested" then "%show." concat mark concat " = call ptr @levels.v" concat (numeric-depth ty) concat ".text(ptr " concat value concat ")
"
    = "G" then "%show." concat mark concat " = call ptr @rows.text(ptr " concat value concat ")
"
    = "A" then "%show." concat mark concat " = call ptr @tag.list.text(ptr " concat value concat ", ptr @arithmetic.text)
"
    = "t" then "%show." concat mark concat " = call ptr @tag.list.text(ptr " concat value concat ", ptr @fundamental.text)
"
    = "C" then "%show." concat mark concat " = call ptr @tag.list.text(ptr " concat value concat ", ptr @comparison.text)
"
    = "" then scalar-display (ty, value, mark)
    otherwise list-text (item, value, mark)

base-display is fn ((ty : String, value : String, mark : String)) -> String
  inner is payload-of ty
  inner
    = "" then plain-display (ty, value, mark)
    otherwise show-option (inner, value, mark)

collection-text is fn ((ty : String, value : String, mark : String)) -> String
  kind is collection-kind ty
  kind
    = "" then base-display (ty, value, mark)
    otherwise "%show." concat mark concat " = call ptr @collection.show." concat ty concat "(ptr " concat value concat ")
"

sequence-display is fn ((ty : String, value : String, mark : String)) -> String
  start is "%show." concat mark concat " = call ptr "
  arg is "(ptr " concat value concat ")
"
  ty
    = "_XI_" then start concat "@entries.text" concat arg
    = "_XZ_" then start concat "@zip.text" concat arg
    otherwise collection-text (ty, value, mark)

ordinary-display is fn ((ty : String, value : String, mark : String)) -> String
  fields is row-family ty
  fields
    = "" then sequence-display (ty, value, mark)
    otherwise "%show." concat mark concat " = call ptr @row." concat ty concat "(ptr " concat value concat ")
"

tree-join is fn ((stack : List String, mark : String)) -> String
  prefix is "%join." concat mark
  prefix concat ".a = call ptr @join(ptr @opening, ptr " concat (hd stack) concat ")
" concat prefix concat ".b = call ptr @join(ptr " concat prefix concat ".a, ptr @separator)
" concat prefix concat ".c = call ptr @join(ptr " concat prefix concat ".b, ptr " concat (second stack) concat ")
%show." concat mark concat " = call ptr @join(ptr " concat prefix concat ".c, ptr @closing)
"

tree-show is fn ((paths : List String, value : String, stack : List String, code : String, mark : String), token : String) -> (List String, String, List String, String, String)
  item is "%leaf." concat mark
  text is "%show." concat mark
  next is mark concat "p"
  token
    = "Q" then (tl paths, value, (skip-two stack) prepend text, code concat (tree-join (stack, mark)), next)
    otherwise (tl paths, value, stack prepend text, code concat item concat " = extractvalue " concat value concat (hd paths) concat "
" concat (ordinary-display (token, item, mark)), next)

tree-text is fn ((paths : List String, value : String, stack : List String, code : String, mark : String), result : String) -> String
  code concat "%show." concat result concat " = freeze ptr " concat (hd stack) concat "
"

show-tree is fn ((ty : String, value : String, mark : String)) -> String
  tokens is raw-fields ty
  initial is (tree-paths tokens, typed-operand (ty, value), Empty String, "", mark concat "p")
  final is tokens fold initial { state, token } state tree-show token
  final tree-text mark

field-display is fn ((ty : String, value : String, mark : String)) -> String
  shape is product-shape ty
  shape
    = "tree" then show-tree (ty, value, mark)
    = "sum" then "%show." concat mark concat " = call fastcc ptr @show." concat ty concat "(" concat (typed-operand (ty, value)) concat ")
"
    otherwise ordinary-display (ty, value, mark)

display-machine is fn ((fields : List String, mark : String)) -> String
  direct is fold-check (third fields, "", mark)
  direct
    = "v" then carrier ((second fields) concat (hd fields))
    otherwise fields-machine fields

render-field is fn ((fields : List String, path : String, suffix : String, code : String, mark : String, ty : String)) -> (List String, String, String, String, String)
  item is "%item." concat mark
  parent is "%rest." concat mark
  project is extract-pair (display-machine (fields, mark), path, parent, item)
  show is field-display (ty, item, mark)
  joined is "%joined." concat mark
  more-text is "%tail." concat mark
  rendered is joined concat " = call ptr @join(ptr %show." concat mark concat ", ptr " concat suffix concat ")
" concat more-text concat " = call ptr @join(ptr @separator, ptr " concat joined concat ")
"
  show
    = "" then (Empty String, "", "", "", "")
    otherwise (tl fields, parent, more-text, code concat project concat show concat rendered, mark concat "v")

display-step is fn ((fields : List String, path : String, suffix : String, code : String, mark : String), ty : String) -> (List String, String, String, String, String)
  remaining is tl fields
  remaining
    Empty then (fields, path, suffix, code, mark)
    Entry (one, rest) then render-field (fields, path, suffix, code, mark, ty)

display-end is fn ((fields : List String, path : String, suffix : String, code : String, mark : String), index : String) -> String
  show is field-display (hd fields, path, mark)
  ending is "%fields" concat index concat " = call ptr @join(ptr %show." concat mark concat ", ptr " concat suffix concat ")
%product" concat index concat " = call ptr @join(ptr @opening, ptr %fields" concat index concat ")
"
  show
    = "" then ""
    otherwise code concat show concat ending

flat-display is fn ((payload : String, item : String, index : String)) -> String
  fields is raw-fields payload
  initial is (fields, item, "@closing", "", "slot." concat index)
  final is fields fold initial { state, ty } state display-step ty
  code is final display-end index
  code concat "%show." concat index concat " = freeze ptr %product" concat index concat "
"

plain-payload is fn ((payload : String, item : String, index : String)) -> String
  ty is slot-code payload
  ty
    = "/flat" then flat-display (payload, item, index)
    = payload then plain-display (payload, item, index)
    otherwise show-tree (ty, item, index)

# Emit one private display function per observed nominal type. A switch
# reads the tag first and only the selected block reads a payload slot.
# Pack the rendered labels in canonical slots. The stored permutation
# selects those slots in the order of the original constructor.
record-piece is fn ((env : List String, tag : String, operand : String, vector : String, prior : String, code : String), label : String) -> (List String, String, String, String, String, String)
  key is package-key (tag, label)
  ordinal is find-name (env, key concat "/index")
  ty is find-name (env, key)
  mark is tag concat "." concat ordinal
  item is "%field." concat mark
  next is "%packed." concat mark
  line is code concat item concat " = extractvalue " concat operand concat ", " concat ordinal concat "
" concat (scalar-display (ty, item, mark)) concat "%piece." concat mark concat " = call ptr @join(ptr @label.sum." concat tag concat "." concat label concat ", ptr %show." concat mark concat ")
" concat next concat " = insertelement " concat vector concat " " concat prior concat ", ptr %piece." concat mark concat ", i32 " concat ordinal concat "
"
  (env, tag, operand, vector, next, line)

record-permutation is fn ((env : List String, tag : String, operand : String, vector : String, prior : String, code : String), position : String) -> (String, String, String, String, String, String, String)
  (operand, vector concat " " concat prior, tag, position, "@opening", code, "")

record-position is fn ((operand : String, vector : String, tag : String, position : String, prior : String, code : String, separator : String), label : String) -> (String, String, String, String, String, String, String)
  mark is "%display." concat tag concat "." concat label
  prefix is code concat mark concat ".order = extractvalue " concat operand concat ", " concat (decimal position) concat "
" concat mark concat ".part = extractelement " concat vector concat ", i32 " concat mark concat ".order
" concat mark concat " = call ptr @join(ptr " concat prior concat ", ptr " concat mark concat ".part)
" concat mark concat ".next = call ptr @join(ptr " concat mark concat ", ptr @separator)
"
  (operand, vector, tag, increment position, mark concat ".next", prefix, mark)

record-ending is fn ((operand : String, vector : String, tag : String, position : String, prior : String, code : String, last : String), index : String) -> String
  code concat "%show." concat index concat " = call ptr @join(ptr " concat last concat ", ptr @closing)
"

record-slot-text is fn ((env : List String, tag : String, item : String, index : String)) -> String
  labels is package-labels (env, tag)
  count is labels fold "" { n, x } increment n
  machine is find-name (env, "/record/" concat tag)
  initial is (env, tag, machine concat " " concat item, "<" concat (decimal count) concat " x ptr>", "poison", "")
  pieces is labels fold initial { state, x } state record-piece x
  start is pieces record-permutation count
  final is labels fold start { state, x } state record-position x
  final record-ending index

piece-label is fn ((tag : String, data : String), label : String) -> (String, String)
  next is data concat "@label.sum." concat tag concat "." concat label concat " = " concat (encode (label concat " is "))
  (tag, next)

piece-data is fn ((tag : String, data : String)) -> String
  data

slot-labels is fn ((env : List String, payload : String, tag : String, data : String)) -> String
  labels is package-labels (env, tag)
  payload
    = "record" then piece-data (labels fold (tag, data) { state, label } state piece-label label)
    otherwise data

active-payload is fn ((payload : String, item : String, index : String)) -> String
  shape is product-shape payload
  shape
    = "sum" then "%show." concat index concat " = call fastcc ptr @show." concat payload concat "(" concat (typed-operand (payload, item)) concat ")
"
    otherwise plain-payload (payload, item, index)

show-payload is fn ((env : List String, tag : String, payload : String, item : String, index : String)) -> String
  payload
    = "record" then record-slot-text (env, tag, item, index)
    otherwise active-payload (payload, item, index)

show-alternative is fn ((env : List String, ty : String, tag : String, index : String, payload : String)) -> String
  ref is "@alternative." concat tag
  item is "%active." concat index
  slot is find-name (env, "/slot/" concat tag)
  prefix is item concat " = extractvalue " concat (carrier ty) concat " %value, " concat slot concat "
"
  payload
    = "" then "ret ptr " concat ref concat "
"
    otherwise prefix concat (show-payload (env, tag, payload, item, index)) concat "%out." concat index concat " = call ptr @join(ptr " concat ref concat ", ptr %show." concat index concat ")
ret ptr %out." concat index concat "
"

labeled-name is fn ((tag : String, payload : String)) -> String
  payload
    = "" then tag
    otherwise tag concat " "

alternative-name is fn ((env : List String, tag : String, payload : String)) -> String
  index is find-name (env, "/position/" concat tag)
  index
    = "" then labeled-name (tag, payload)
    otherwise "at " concat index concat " "

show-label is fn ((env : List String, ty : String, constants : String, cases : String, blocks : String), tag : String) -> (List String, String, String, String, String)
  index is find-name (env, "/index/" concat tag)
  payload is find-name (env, "/payload/" concat tag)
  label is constants concat "@alternative." concat tag concat " = " concat (encode (alternative-name (env, tag, payload)))
  table is cases concat "i32 " concat index concat ", label %case." concat index concat "
"
  arm is blocks concat "case." concat index concat ":
" concat (show-alternative (env, ty, tag, index, payload))
  (env, ty, slot-labels (env, payload, tag, label), table, arm)

show-definition is fn ((env : List String, ty : String, constants : String, cases : String, blocks : String)) -> String
  machine is carrier ty
  constants concat "define internal fastcc ptr @show." concat ty concat "(" concat machine concat " %value) {
%tag = extractvalue " concat machine concat " %value, 0
switch i32 %tag, label %invalid [
" concat cases concat "]
invalid:
call void @corrupt()
unreachable
" concat blocks concat "}
"

sum-renderer is fn ((env : List String, ty : String)) -> String
  labels is sum-labels (env, ty)
  initial is (env, ty, "", "", "")
  final is labels fold initial { state, x } state show-label x
  show-definition final

# Include only the labels needed for the observed vocabulary. Error
# provenance and generator state are independent of these constants.
result-display is fn (prefix : String) -> String
  first is prefix concat "@error.begin = " concat (encode "Error ( domain is ")
  middle is first concat "@error.separator = " concat (encode ", code is ")
  labels is middle concat "@error.end = " concat (encode " )")
  labels concat llvm"define internal ptr @result.pair.text(ptr %pair) {
  %q = call ptr @left(ptr %pair)
  %r = call ptr @r(ptr %pair)
  %a = call ptr @join(ptr @opening, ptr %q)
  %b = call ptr @join(ptr %a, ptr @separator)
  %c = call ptr @join(ptr %b, ptr %r)
  %out = call ptr @join(ptr %c, ptr @closing)
  ret ptr %out
}
define internal ptr @result.text(ptr %result, ptr %render) {
  %tag = load i64, ptr %result, align 8
  %payload = call ptr @r(ptr %result)
  %failed = icmp eq i64 %tag, 1
  br i1 %failed, label %error, label %ok
ok:
  %text = call ptr %render(ptr %payload)
  ret ptr %text
error:
  %problem = call ptr @error.text(ptr %payload)
  ret ptr %problem
}
define internal ptr @error.text(ptr %payload) {
  %domain = call ptr @left(ptr %payload)
  %slot = getelementptr ptr, ptr %payload, i64 1
  %code = load i32, ptr %slot, align 4
  %name = call ptr @arithmetic.text(i32 %code)
  %a = call ptr @join(ptr @error.begin, ptr %domain)
  %b = call ptr @join(ptr %a, ptr @error.separator)
  %c = call ptr @join(ptr %b, ptr %name)
  %message = call ptr @join(ptr %c, ptr @error.end)
  ret ptr %message
}
"llvm

arithmetic-display is fn (prefix : String) -> String
  first is prefix concat "@arithmetic.range = " concat (encode "out-of-range")
  second-label is first concat "@arithmetic.exact = " concat (encode "not-representable")
  third-label is second-label concat "@arithmetic.zero = " concat (encode "division-by-zero")
  labels is third-label concat "@arithmetic.unknown = " concat (encode "indeterminate")
  labels concat "define internal ptr @arithmetic.text(i32 %tag) {
%zero = icmp eq i32 %tag, 0
%one = icmp eq i32 %tag, 1
%two = icmp eq i32 %tag, 2
%high = select i1 %two, ptr @arithmetic.zero, ptr @arithmetic.unknown
%rest = select i1 %one, ptr @arithmetic.exact, ptr %high
%text = select i1 %zero, ptr @arithmetic.range, ptr %rest
ret ptr %text
}
"

# The same ordered names define the private input tags and their
# display. The source identities remain independent of these numbers.
identity-label is fn ((family : String, code : String, cases : String, arms : String, index : String), name : String) -> (String, String, String, String, String)
  number is decimal index
  label is "@" concat family concat "." concat number
  data is code concat label concat " = " concat (encode name)
  arm is "type." concat number
  table is cases concat "i32 " concat number concat ", label %" concat arm concat "
"
  (family, data, table, arms concat arm concat ":
ret ptr " concat label concat "
", increment index)

identity-switch is fn ((family : String, code : String, cases : String, arms : String, index : String)) -> String
  code concat "define internal ptr @" concat family concat ".text(i32 %tag) {
switch i32 %tag, label %invalid [
" concat cases concat "]
" concat arms concat "invalid:
unreachable
}
"

identity-display is fn ((family : String, prefix : String, names : List String)) -> String
  final is names fold (family, prefix, "", "", "0") { state, x } state identity-label x
  identity-switch final

# Tags were pushed in declaration order. Collecting from the most
# recent member restores the order used to assign their ordinals.
enum-option is fn ((key : String, prior : String, names : List String), x : String) -> (String, String, List String)
  prior
    = key then (key, x, names prepend x)
    otherwise (key, x, names)

enum-options is fn ((key : String, prior : String, names : List String)) -> List String
  names

enum-family is fn (ty : String) -> String
  ty
    = "C" then "comparison"
    otherwise ty

named-display is fn ((env : List String, code : String, key : String, ty : String)) -> (List String, String)
  initial is ("//enum/" concat ty, "", Empty String)
  final is env fold initial { state, x } state enum-option x
  (env prepend "rendered" prepend (key-for key), identity-display (enum-family ty, code, enum-options final))

enum-display is fn ((env : List String, code : String, key : String, ty : String)) -> (List String, String)
  size is enum-size (env, ty)
  size
    = "" then (env, code)
    otherwise named-display (env, code, key, ty)

pair-list-display is fn (item : String) -> String
  fields is raw-fields item
  render is "  %a = call ptr @left(ptr %xs)
  %b = call ptr @r(ptr %xs)
" concat (scalar-display (second fields, "%a", "a")) concat (scalar-display (hd fields, "%b", "b")) concat "  %prefix = call ptr @join(ptr @opening, ptr %show.a)
  %separator = call ptr @join(ptr %prefix, ptr @separator)
  %pair = call ptr @join(ptr %separator, ptr %show.b)
  %text = call ptr @join(ptr %pair, ptr @closing)"
  pair is display-loop ("@pair." concat item concat ".text", "", "@pair.tail", render)
  item
    = "is" then pair concat (display-loop ("@rows.text", "", "@r", "  %row = call ptr @left(ptr %xs)
  %text = call ptr @pair.is.text(ptr %row)"))
    otherwise pair

extra-renderer is fn ((env : List String, code : String, key : String, ty : String)) -> (List String, String)
  item is pair-item ty
  item
    = "" then enum-display (env, code, key, ty)
    otherwise (env prepend "rendered" prepend (key-for key), code concat (pair-list-display item))

source-display is fn (prefix : String) -> String
  first is prefix concat "@source.line = " concat (encode "(line is ")
  labels is first concat "@source.column = " concat (encode ", column is ")
  labels concat llvm"define internal ptr @source.text(ptr %location) {
  %line = call ptr @left(ptr %location)
  %column = call ptr @r(ptr %location)
  %a = call ptr @join(ptr @source.line, ptr %line)
  %b = call ptr @join(ptr %a, ptr @source.column)
  %c = call ptr @join(ptr %b, ptr %column)
  %text = call ptr @join(ptr %c, ptr @closing)
  ret ptr %text
}
"llvm

control-display is fn (code : String) -> String
  labels is code concat "@advance = " concat (encode "Continue ") concat "@stop = " concat (encode "Finish ")
  labels concat llvm"define internal ptr @control.text(ptr %control) {
  %tag = load i64, ptr %control, align 8
  %stop = icmp eq i64 %tag, 1
  %prefix = select i1 %stop, ptr @stop, ptr @advance
  %value = call ptr @r(ptr %control)
  %text = call ptr @join(ptr %prefix, ptr %value)
  ret ptr %text
}
"llvm

collection-title is fn (kind : String) -> String
  kind
    = "M" then "Map ("
    = "B" then "Bag ("
    = "S" then "Set ("
    otherwise "Array ("

collection-row-text is fn (kind : String) -> String
  kind
    = "M" then "  %key = call ptr @left(ptr %item)
  %text = call ptr @f..display.render(ptr %key)
"
    otherwise "  %text = call ptr @left(ptr %item)
"

collection-item-text is fn (kind : String) -> String
  kind
    = "A" then "  %text = call ptr @left(ptr %current)
  %piece = freeze ptr %text
"
    = "S" then "  %item = call ptr @left(ptr %current)
  %piece = call ptr @left(ptr %item)
"
    otherwise "  %item = call ptr @left(ptr %current)
" concat (collection-row-text kind) concat "  %value = call ptr @r(ptr %item)
  %a = call ptr @join(ptr @opening, ptr %text)
  %b = call ptr @join(ptr %a, ptr @separator)
  %c = call ptr @join(ptr %b, ptr %value)
  %piece = call ptr @join(ptr %c, ptr @closing)
"

collection-display is fn ((label : String, kind : String)) -> String
  title is label concat ".title"
  title concat " = " concat (encode (collection-title kind)) concat "define internal ptr " concat label concat "(ptr %header) {
entry:
  %list = call ptr @r(ptr %header)
  br label %walk
walk:
  %current = phi ptr [%list, %entry], [%tail, %emit]
  %prefix = phi ptr [" concat title concat ", %entry], [%next, %emit]
  %sep = phi ptr [@empty, %entry], [@separator, %emit]
  %end = icmp eq ptr %current, null
  br i1 %end, label %done, label %emit
emit:
" concat (collection-item-text kind) concat "  %joined = call ptr @join(ptr %prefix, ptr %sep)
  %next = call ptr @join(ptr %joined, ptr %piece)
  %tail = call ptr @r(ptr %current)
  br label %walk
done:
  %result = call ptr @join(ptr %prefix, ptr @closing)
  ret ptr %result
}
"

collection-renderer is fn ((env : List String, code : String, key : String, ty : String)) -> (List String, String)
  kind is collection-kind ty
  label is "@collection.show." concat ty
  kind
    = "" then extra-renderer (env, code, key, ty)
    otherwise (env prepend "rendered" prepend (key-for key), code concat (collection-display (label, kind)))

entries-runtime is fn (empty : String) -> String
  llvm"define internal ptr @entries(ptr %source) {
entry:
  %first = alloca ptr
  br label %walk
walk:
  %xs = phi ptr [%source, %entry], [%tail, %step]
  %i = phi i64 [0, %entry], [%more, %step]
  %slot = phi ptr [%first, %entry], [%next, %step]
  %done = icmp eq ptr %xs, null
  br i1 %done, label %finish, label %step
step:
  %node = call ptr @reserve(i64 32)
  %index = call ptr @decimal(i64 %i)
  %value = call ptr @left(ptr %xs)
  %field = getelementptr ptr, ptr %node, i64 1
  %order = getelementptr ptr, ptr %node, i64 2
  %next = getelementptr ptr, ptr %node, i64 3
  store ptr %node, ptr %slot
  store ptr %index, ptr %node
  store ptr %value, ptr %field
  store [2 x i32] [i32 0, i32 1], ptr %order
  %tail = call ptr @r(ptr %xs)
  %more = add i64 %i, 1
  br label %walk
finish:
  store ptr null, ptr %slot
  %result = load ptr, ptr %first
  ret ptr %result
}

define internal ptr @entries.tail(ptr %xs) {
  %link = getelementptr ptr, ptr %xs, i64 3
  %tail = load ptr, ptr %link
  ret ptr %tail
}
"llvm

# A helper is needed only for a unit using the corresponding
# operation. Keep result display separate from construction.
zip-text is fn (code : String) -> String
  code concat llvm"define internal ptr @zip.text(ptr %result) {
  %tag = load i64, ptr %result
  %value = call ptr @r(ptr %result)
  %failed = icmp eq i64 %tag, 1
  br i1 %failed, label %error, label %success
error:
  %problem = call ptr @error.text(ptr %value)
  ret ptr %problem
success:
  %out = call ptr @pair.ii.text(ptr %value)
  ret ptr %out
}
"llvm

entries-text is fn (code : String) -> String
  labels is "@indices = " concat (encode "(index is ") concat "@values = " concat (encode ", value is ")
  render is "  %i = call ptr @left(ptr %xs)
  %x = call ptr @r(ptr %xs)
  %a = call ptr @join(ptr @indices, ptr %i)
  %b = call ptr @join(ptr %a, ptr @values)
  %c = call ptr @join(ptr %b, ptr %x)
  %text = call ptr @join(ptr %c, ptr @closing)"
  code concat labels concat (display-loop ("@entries.text", "", "@entries.tail", render))

code-renderer is fn ((env : List String, code : String, key : String, ty : String)) -> (List String, String)
  next is env prepend "rendered" prepend (key-for key)
  ty
    = "_XI_" then (next, entries-text code)
    = "_XZ_" then (next, zip-text code)
    = "9" then (next, control-display code)
    = "o" then (next, source-display code)
    = "V" then (next, code concat "@version.text = " concat (encode "v0.1"))
    = "A" then (next, arithmetic-display code)
    = "t" then (next, identity-display ("fundamental", code, fundamental-names ""))
    = "Z" then (next, code concat "@generator.closed = " concat (encode "generator-closed"))
    otherwise collection-renderer (env, code, key, ty)

renderer-field is fn ((field : String, element : String)) -> String
  element
    = "" then field
    otherwise element

nominal-renderer is fn (field : String) -> String
  payload is result-number field
  payload
    = "" then renderer-field (field, enum-element field)
    otherwise "A"

renderer-type is fn (field : String) -> String
  field
    = "W" then "G"
    = "X" then "G"
    = "K" then "C"
    = "D" then "A"
    = "v" then "A"
    = "p" then "A"
    = "6" then "A"
    = "Y" then "A"
    = "c" then "A"
    = "x" then "o"
    = "y" then "A"
    = "z" then "A"
    = "T" then "t"
    otherwise nominal-renderer field

base-renderer is fn ((env : List String, code : String), field : String) -> (List String, String)
  ty is renderer-type field
  key is "/sum/" concat ty
  size is find-name (env, key)
  size
    = "" then code-renderer (env, code, key, ty)
    = "rendered" then (env, code)
    otherwise (env prepend "rendered" prepend (key-for key), code concat (sum-renderer (env, ty)))

result-renderer is fn ((env : List String, code : String)) -> (List String, String)
  key is "/render/result"
  known is find-name (env, key)
  known
    = "rendered" then (env, code)
    otherwise (env prepend "rendered" prepend (key-for key), result-display code)

result-row-renderer is fn ((env : List String, code : String)) -> (List String, String)
  key is "/render/row"
  known is find-name (env, key)
  known
    = "rendered" then (env, code)
    otherwise (env prepend "rendered" prepend (key-for key), code concat llvm"define internal ptr @result.row.text(ptr %pair) {
  %first = call ptr @left(ptr %pair)
  %second = call ptr @r(ptr %pair)
  %quoted = call ptr @f..display.render(ptr %second)
  %row = call ptr @cons(ptr %first, ptr %quoted)
  %text = call ptr @result.pair.text(ptr %row)
  ret ptr %text
}
"llvm)

error-renderer is fn (field : String) -> String
  field
    = "Y" then "error"
    = "c" then "error"
    otherwise success-type field

render-dependencies is fn ((env : List String, code : String, field : String)) -> (List String, String)
  children is scope-tokens (env, "/children/" concat field)
  initial is (env, code)
  children fold initial { state, ty } state base-renderer ty

render-with-children is fn ((env : List String, code : String, field : String)) -> (List String, String)
  shape is product-shape field
  shape
    = "sum" then (render-dependencies (env, code, field)) base-renderer field
    otherwise (env, code) base-renderer field

sequence-renderer is fn ((env : List String, code : String, field : String)) -> (List String, String)
  base is render-with-children (env, code, field)
  field
    = "_XZ_" then result-renderer ((base base-renderer "F") base-renderer "A")
    otherwise base

require-renderer is fn ((env : List String, code : String), field : String) -> (List String, String)
  base is sequence-renderer (env, code, field)
  payload is error-renderer field
  payload
    = "" then base
    = "is" then result-row-renderer (result-renderer base)
    otherwise result-renderer base


# Each compound field is represented by a separate private routine.
# A present Optional and a List entry both point to the same immutable
# row. All its fields are observed in their declared order.
row-text-body is fn ((label : String, fields : List String)) -> String
  initial is (fields, "%value", "@closing", "", "slot")
  final is fields fold initial { state, ty } state display-step ty
  code is final display-end ".row"
  "define internal ptr " concat label concat ".entry(ptr %value) {
" concat code concat "ret ptr %product.row
}
"

row-routine is fn ((label : String, fields : List String)) -> String
  remaining is tl fields
  remaining
    Empty then "define internal ptr " concat label concat ".entry(ptr %value) {
" concat (field-display (hd fields, "%value", "slot")) concat "ret ptr %show.slot
}
"
    Entry (one, rest) then row-text-body (label, fields)

row-text-list is fn (label : String) -> String
  render is "  %cell = call ptr @left(ptr %xs)
  %text = call ptr " concat label concat ".entry(ptr %cell)"
  display-loop (label, "", "@r", render)

row-text-optional is fn (label : String) -> String
  "define internal ptr " concat label concat "(ptr %value) {
  %none = icmp eq ptr %value, null
  br i1 %none, label %empty, label %some
empty:
  ret ptr @none.text
some:
  %row = call ptr @left(ptr %value)
  %text = call ptr " concat label concat ".entry(ptr %row)
  %result = call ptr @join(ptr @some.text, ptr %text)
  ret ptr %result
}
"

row-box is fn ((label : String, fields : String)) -> String
  fields
    = "" then row-text-optional label
    otherwise "define internal ptr " concat label concat "(ptr %value) {
  %text = call ptr " concat label concat ".entry(ptr %value)
  ret ptr %text
}
"

row-text-kind is fn ((label : String, ty : String)) -> String
  list is row-fields (ty, "R")
  list
    = "" then row-box (label, row-fields (ty, "D"))
    otherwise row-text-list label

emit-row-text is fn ((seen : List String, pending : List String, code : String, ty : String, fields : List String)) -> (List String, List String, String)
  label is "@row." concat ty
  support is row-routine (label, fields)
  next is prepend-all (pending, fields)
  (seen prepend "done" prepend (key-for ("/row-text/" concat ty)), next, code concat support concat (row-text-kind (label, ty)))

include-field is fn ((env : List String, code : String), rest : List String) -> (List String, List String, String)
  (env, rest, code)

row-text-field is fn ((seen : List String, rest : List String, code : String, ty : String)) -> (List String, List String, String)
  fields is row-family ty
  valid is usable (fields, find-name (seen, "/row-text/" concat ty))
  valid
    = "bad" then ((seen, code) require-renderer ty) include-field rest
    = "" then emit-row-text (seen, rest, code, ty, raw-fields fields)
    otherwise (seen, rest, code)

row-text-step is fn ((seen : List String, pending : List String, code : String), x : String) -> (List String, List String, String)
  pending
    Empty then (seen, pending, code)
    Entry (ty, rest) then row-text-field (seen, rest, code, ty)

row-text-end is fn ((seen : List String, pending : List String, code : String)) -> String
  code

# The spelling contains at least one character per node. A single
# work list therefore visits even deeply nested fields in finite time.
row-text is fn ((env : List String, globals : String, types : String)) -> String
  initial is (env, raw-fields types, globals)
  final is (unicode-scalar-characters types) fold initial { state, ch } state row-text-step ("" concat ch)
  row-text-end final

product-result is fn ((fields : List String, value : String, body : String, globals : String)) -> String
  initial is (fields, value, "@closing", body, "v")
  final is fields fold initial { state, ty } state display-step ty
  code is final display-end ""
  code
    = "" then ""
    otherwise text-result ("%product", code, globals)

aggregate-result is fn ((ty : String, value : String, body : String, globals : String)) -> String
  fields is reversed-fields ty
  remaining is tl fields
  remaining
    Empty then text-result ("%show.v", body concat (field-display (ty, value, "v")), globals)
    Entry (one, rest) then product-result (fields, value, body, globals)

closed-result is fn ((mode : String, ty : String, value : String, body : String, globals : String)) -> String
  valid is fold-check (mode, "value", ty)
  valid
    = "b" then boolean-result (value, body, globals)
    = "i" then text-result (value, body, globals)
    = "!" then text-result (value, body, globals)
    = "s" then text-result ("%display", body concat "%display = call ptr @f..display.render(ptr " concat value concat ")
", globals)
    = "d" then text-result ("@completed", body, globals)
    = "e" then text-result ("@effect", body, globals)
    = "u" then text-result (value, body, globals)
    = "bad" then ""
    otherwise aggregate-result (ty, value, body, globals)

# Keep nominal fields intact until their renderer has been selected.
start-type is fn ((out : String, ch : String)) -> (String, String)
  ch
    = "n" then (out concat "i", "")
    = "w" then (out concat "i", "")
    = "f" then (out concat "i", "")
    = "E" then (out concat ch, "name")
    = "L" then (out concat ch, "name")
    = "_" then (out concat ch, "name")
    = "$" then (out concat ch, "name")
    = "~" then (out concat ch, "name")
    = "N" then (out concat ch, "slots")
    otherwise (out concat ch, "")

keep-type is fn ((out : String, state : String, next : String, ch : String)) -> (String, String)
  ch
    = "_" then (out concat ch, next)
    otherwise (out concat ch, state)

display-type is fn ((out : String, state : String), ch : String) -> (String, String)
  state
    = "slots" then keep-type (out, state, "name", ch)
    = "name" then keep-type (out, state, "", ch)
    otherwise start-type (out, ch)

display-types is fn ((out : String, state : String)) -> String
  out

# Render in construction order. Replacements retain this order even
# when they were evaluated in a different order.
record-field-display is fn ((ty : String, ref : String, mark : String)) -> String
  shape is product-shape ty
  shape
    = "{ptr,ptr}" then show-tree ("Q" concat ty, ref, mark)
    otherwise ordinary-display (ty, ref, mark)

show-field is fn ((env : List String, name : String, types : String, prior : String, prefix : String, body : String, globals : String), label : String) -> (List String, String, String, String, String, String, String)
  key is record-key (name, label)
  ty is find-name (env, key)
  ref is find-name (env, "/operand/" concat key)
  symbol is (find-name (env, "/display")) concat label
  mark is "record." concat symbol concat "."
  show is record-field-display (ty, ref, mark)
  data is globals concat "@label." concat symbol concat " = " concat (encode (prefix concat label concat " is "))
  named is "%named." concat symbol
  next is "%text." concat mark
  code is body concat show concat named concat " = call ptr @join(ptr " concat prior concat ", ptr @label." concat symbol concat ")
" concat next concat " = call ptr @join(ptr " concat named concat ", ptr %show." concat mark concat ")
"
  (env, name, types concat ty, next, ", ", code, data)

record-text is fn ((env : List String, name : String, types : String, prior : String, prefix : String, body : String, globals : String)) -> String
  support is display-library types
  data is row-text (env, globals, types)
  code is body concat "%product = call ptr @join(ptr " concat prior concat ", ptr @closing)
"
  support
    = "" then ""
    otherwise text-result ("%product", code, data concat support)

record-result is fn ((env : List String, name : String, body : String, globals : String)) -> String
  labels is record-labels (env, name)
  initial is (env, name, "", "@empty", "(", body, globals)
  final is labels fold initial { state, x } state show-field x
  record-text final

# TOPAL-COMPILER-RECORD-001. For a terminal Tuple, a decomposed
# Record or wide product needs no new machine boundary. Evaluate
# each member once, in order, and keep disjoint projection names.
observed-record is fn ((env : List String, name : String, types : String, prior : String, prefix : String, body : String, globals : String), mark : String) -> (String, String, String, String, String)
  ref is "%row." concat mark
  code is body concat ref concat " = call ptr @join(ptr " concat prior concat ", ptr @closing)
"
  (types, ref, code, globals, increment mark)

observe-record is fn ((env : List String, name : String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  labels is record-labels (env, name)
  scope is env prepend (stamp concat ".") prepend (key-for "/display")
  initial is (scope, name, "", "@empty", "(", body, globals)
  final is labels fold initial { state, x } state show-field x
  final observed-record stamp

observed-type is fn (ty : String) -> String
  shape is product-shape ty
  fields is reversed-fields ty
  both is record-field-type (hd fields, record-field-type (second fields, "ok"))
  shape
    = "{ptr,ptr}" then both
    otherwise record-field-type (ty, "ok")

observe-product is fn ((fields : List String, ty : String, ref : String, body : String, data : String, stamp : String)) -> (String, String, String, String, String)
  initial is (fields, ref, "@closing", body, "member." concat stamp)
  final is fields fold initial { state, field } state display-step field
  code is final display-end stamp
  valid is usable (code, package-output (ty, "ok"))
  valid
    = "ok" then (ty, "%product" concat stamp, code, data, increment stamp)
    otherwise ("", "", "", "", "")

observe-small is fn ((ty : String, ref : String, body : String, data : String, stamp : String)) -> (String, String, String, String, String)
  mark is "member." concat stamp
  show is record-field-display (ty, ref, mark)
  valid is usable (ref, usable (show, observed-type ty))
  valid
    = "ok" then (ty, "%show." concat mark, body concat show, data, increment stamp)
    otherwise ("", "", "", "", "")

observe-field is fn ((ty : String, ref : String, body : String, data : String, stamp : String)) -> (String, String, String, String, String)
  fields is reversed-fields ty
  many is third fields
  many
    = "" then observe-small (ty, ref, body, data, stamp)
    otherwise observe-product (fields, ty, ref, body, data, stamp)

# TOPAL-COMPILER-ANONYMOUS-REPEATED-AGGREGATE-001. Derive a
# canonical schema from the first Record. Check and pack both operands
# against it, retaining each operand's own display permutation.
inferred-slot is fn ((scope : List String, source : String, valid : String), label : String) -> (List String, String, String)
  ty is find-name (scope, record-key (source, label))
  key is package-key ("/match", label)
  (scope prepend ty prepend (key-for key), source, record-field-type (ty, valid))

inferred-schema is fn ((scope : List String, source : String, valid : String)) -> List String
  nil is Empty String
  record-descriptor (nil, scope, "/match", record-labels (scope, source), nil, nil, "", "", "", valid)

packed-record is fn ((scope : List String, env : List String, remaining : List String, name : String, source : String, machine : String, prior : String, position : String, body : String, stamp : String, valid : String)) -> (String, String)
  check is fold-check (hd remaining, "", valid)
  check
    = "ok" then (prior, body)
    otherwise ("", "")

packed-ref is fn ((ref : String, body : String)) -> String
  ref

packed-code is fn ((ref : String, body : String)) -> String
  body

match-operand is fn ((schema : List String, source : String, stamp : String)) -> (String, String)
  fields is record-keys (schema, "/match")
  count is fields fold "0" { n, field } increment n
  machine is record-machine (schema, "/match")
  labels is record-labels (schema, source)
  check is fold-check (find-name (schema, source), "record", usable (machine, "ok"))
  initial is (schema, Empty String, fields, "/match", source, machine, "poison", count, "", stamp, check)
  final is labels fold initial { state, x } state place-record-field x
  packed-record final

# Compare only the values, in canonical order. Display positions
# are metadata and cannot affect the guard.
match-label is fn ((schema : List String, machine : String, left : String, code : String, prior : String), label : String) -> (List String, String, String, String, String)
  key is package-key ("/match", label)
  ty is find-name (schema, key)
  position is find-name (schema, key concat "/index")
  a is "%a." concat position
  b is "%b." concat position
  both is "%both." concat position
  test is compare-operands (schema, position, ty, a, b)
  line is a concat " = extractvalue " concat machine concat " " concat left concat ", " concat position concat "
" concat b concat " = extractvalue " concat machine concat " %again, " concat position concat "
" concat test concat "
" concat both concat " = and i1 " concat prior concat ", %same." concat position concat "
"
  (schema, machine, left, code concat line, both)

match-guard is fn ((schema : List String, machine : String, left : String, code : String, prior : String)) -> String
  scope is schema prepend code prepend (key-for "/pattern-guards")
  guarded is identity-guard (scope, "freeze i1 " concat prior, "end")
  find-name (guarded, "/pattern-guards")

matched-display is fn ((scope : List String, code : String), context : List String) -> (String, String, String, String, String)
  observe-record (scope, "/matched", code, hd context, second context)

match-binder is fn ((env : List String, name : String)) -> String
  info is anonymous-record (env, function-reference (env, name))
  parts is cut-at (tl (before-tokens info), "}")
  names is tl (pattern-info (before-tokens parts))
  binder is second names
  tokens is after-tokens parts
  shape is fold-check (hd names, "Q", fold-check (hd (more names), "", fold-check (third names, binder, id-name binder)))
  valid is fold-check (hd tokens, binder, fold-check (second tokens, "", shape))
  valid
    = "ok" then binder
    otherwise ""

observe-match is fn ((env : List String, tokens : List String, body : String, data : String, stamp : String)) -> (String, String, String, String, String)
  source is third tokens
  rest is more tokens
  labels is record-labels (env, source)
  fields is labels fold (env, source, "ok") { state, label } state inferred-slot label
  schema is inferred-schema fields
  machine is record-machine (schema, "/match")
  keys is record-keys (schema, "/match")
  binder is match-binder (env, hd tokens)
  left is "%x." concat binder
  final is keys fold (schema, machine, left, "", "true") { state, label } state match-label label
  signature is machine concat " @anon.match." concat stamp concat "(" concat machine concat " "
  definition is "define internal fastcc " concat signature concat left concat ", " concat machine concat " %again) {
" concat (match-guard final) concat "ret " concat machine concat " " concat left concat "
}
"
  a is match-operand (schema, source, stamp concat ".a")
  b is match-operand (schema, second rest, stamp concat ".b")
  ref is "%matched." concat stamp
  code is body concat (packed-code a) concat (packed-code b) concat ref concat " = call fastcc " concat signature concat (packed-ref a) concat ", " concat machine concat " " concat (packed-ref b) concat ")
"
  local is remember-body (env, "/labels//matched", labels)
  valid is fold-check (third rest, ")", fold-check (hd (more rest), "", usable (binder, usable (packed-ref a, usable (packed-ref b, "ok")))))
  valid
    = "ok" then (project-record (schema, local, "/match", "/matched", ref, code)) matched-display ((Empty String) prepend stamp prepend (data concat definition))
    otherwise ("", "", "", "", "")

member-form is fn ((env : List String, fields : List String)) -> String
  first is find-name (env, hd fields)
  check is fold-check (second fields, "(", fold-check (first, "f", hd (more fields)))
  check
    = "," then fold-check (find-name (env, third fields), "record", "match")
    otherwise fold-check (second fields, "", first)

observe-member is fn ((env : List String, tokens : List String, kind : String, body : String, data : String, stamp : String)) -> (String, String, String, String, String)
  kind
    = "record" then observe-record (env, hd tokens, body, data, stamp)
    = "match" then observe-match (env, tokens, body, data, stamp)
    otherwise observe-field (expression (env, tokens, body, data, stamp))

first-member is fn (kind : String) -> String
  kind
    = "aggregate" then "single"
    otherwise "plain"

more-members is fn ((status : String, kind : String)) -> String
  kind
    = "aggregate" then "aggregate"
    otherwise status

before-member is fn ((prior : String, sep : String)) -> String
  prior
    = "" then sep concat " = freeze ptr @opening
"
    otherwise sep concat " = call ptr @join(ptr " concat prior concat ", ptr @separator)
"

member-status is fn ((status : String, kind : String)) -> String
  status
    = "bad" then "bad"
    = "" then first-member kind
    = "single" then "aggregate"
    otherwise more-members (status, kind)

observed-width is fn (ty : String) -> String
  many is third (reversed-fields ty)
  many
    = "" then "plain"
    otherwise "aggregate"

observed-shape is fn ((kind : String, ty : String)) -> String
  kind
    = "record" then "aggregate"
    = "match" then "aggregate"
    otherwise observed-width ty

mixed-member is fn ((env : List String, pending : List String, closers : List String, status : String, types : String, prior : String, body : String, globals : String, stamp : String)) -> (List String, List String, List String, String, String, String, String, String, String)
  fields is ordered pending
  kind is member-form (env, fields)
  value is observe-member (env, fields, kind, body, globals, stamp)
  next is "%more." concat stamp
  sep is "%sep." concat stamp
  start is before-member (prior, sep)
  code is (expr-code value) concat start concat next concat " = call ptr @join(ptr " concat sep concat ", ptr " concat (expr-value value) concat ")
"
  shape is observed-shape (kind, expr-type value)
  ok is usable (expr-value value, member-status (status, shape))
  (env, Empty String, closers, ok, types concat (expr-type value), next, code, expr-data value, expr-stamp value)

member-step is fn ((env : List String, pending : List String, closers : List String, status : String, types : String, prior : String, body : String, globals : String, stamp : String), x : String) -> (List String, List String, List String, String, String, String, String, String, String)
  action is traversal-delimiter (closers, x)
  action
    = "," then mixed-member (env, pending, closers, status, types, prior, body, globals, stamp)
    otherwise (env, pending prepend x, traversal-stack (closers, x), status, types, prior, body, globals, stamp)

mixed-end is fn ((env : List String, pending : List String, closers : List String, status : String, types : String, prior : String, body : String, globals : String, stamp : String)) -> String
  checked is fold-check (hd closers, "", status)
  checked
    = "aggregate" then record-text (env, "", types, prior, "", body, globals)
    otherwise ""

mixed-result is fn ((env : List String, body : String, globals : String, stamp : String)) -> String
  tokens is scope-tokens (env, "/members")
  nil is Empty String
  initial is (env, nil, nil, "", "", "", body, globals, stamp)
  final is tokens fold initial { state, x } state member-step x
  mixed-end (mixed-member final)

ordinary-result is fn ((env : List String, mode : String, ty : String, value : String, body : String, globals : String)) -> String
  result is (unicode-scalar-characters ty) fold ("", "") { state, ch } state display-type ("" concat ch)
  types is display-types result
  support is display-library types
  data is row-text (env, globals, types)
  support
    = "" then ""
    otherwise closed-result (mode, types, value, body, data concat support)

root-result is fn ((env : List String, mode : String, ty : String, value : String, body : String, globals : String)) -> String
  mode
    = "mixed" then mixed-result (env, body, globals, value)
    = "promise" then text-result ("@observation", body, globals concat "@observation = " concat (encode value))
    = "record-value" then record-result (env, value, body, globals)
    otherwise ordinary-result (env, mode, ty, value, body, globals)

file-end is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> String
  complete is fold-check (hd line, "", result-ty)
  complete
    = "bad" then ""
    = "root" then root-result (env, mode, subject-ty, value, body, globals)
    otherwise function-end (pubs, env, mode, result-ty, subject-ty, value, body, globals, stamp, line)

# TOPAL-NUM-INT-001. Compile this private Topal source through the
# normal frontend. Distinguish infinities before finite operations.
# Digits travel through the ordinary immutable String and List primitives.
integer-source is fn (unused : String) -> String
  arithmetic"# An integer has one sign and at least one decimal digit.
collect is fn (digits : String, digit : String) -> String
  digit
    = "-" then digits
    otherwise digits concat digit

magnitude is fn (n : String) -> String
  n
    = "-Infinity" then "+Infinity"
    otherwise (unicode-scalar-characters n) fold "" { digits, ch } digits collect ("" concat ch)

find-sign is fn (sign : String, digit : String) -> String
  digit
    = "-" then "-"
    otherwise sign

polarity is fn (n : String) -> String
  (unicode-scalar-characters n) fold "" { sign, ch } sign find-sign ("" concat ch)

invert is fn (sign : String) -> String
  sign
    = "-" then ""
    otherwise "-"

infinite-sign is fn (sign : String) -> String
  sign
    = "-" then "-Infinity"
    otherwise "+Infinity"

signed is fn (sign : String, digits : String) -> String
  digits
    = "0" then digits
    = "+Infinity" then infinite-sign sign
    otherwise sign concat digits

opposite is fn (n : String) -> String
  sign is invert (polarity n)
  sign signed (magnitude n)

nonzero is fn (digit : String) -> String
  digit
    = "0" then ""
    otherwise digit

trim-digit is fn (result : String, digit : String) -> String
  result
    = "" then nonzero digit
    otherwise result concat digit

canonical is fn (n : String) -> String
  short is (unicode-scalar-characters n) fold "" { digits, ch } digits trim-digit ("" concat ch)
  short
    = "" then "0"
    otherwise short

reversed is fn (n : String) -> List String
  (unicode-scalar-characters n) fold (Empty String) { digits, ch } digits prepend ("" concat ch)

front is fn (xs : List String) -> String
  xs
    Empty then "0"
    Entry (digit, rest) then digit

tail is fn (xs : List String) -> List String
  xs
    Empty then xs
    Entry (digit, rest) then rest

# A step count has at most nine characters. An incoming carry adds
# at most one step, so the carry can change from zero to one only once.
steps is fn (digit : String) -> String
  digit
    = "0" then ""
    = "1" then "."
    = "2" then ".."
    = "3" then "..."
    = "4" then "...."
    = "5" then "....."
    = "6" then "......"
    = "7" then "......."
    = "8" then "........"
    otherwise "........."

complement is fn (digit : String) -> String
  digit
    = "0" then "9"
    = "1" then "8"
    = "2" then "7"
    = "3" then "6"
    = "4" then "5"
    = "5" then "4"
    = "6" then "3"
    = "7" then "2"
    = "8" then "1"
    otherwise "0"

advance is fn ((digit : String, carry : String)) -> (String, String)
  digit
    = "0" then ("1", carry)
    = "1" then ("2", carry)
    = "2" then ("3", carry)
    = "3" then ("4", carry)
    = "4" then ("5", carry)
    = "5" then ("6", carry)
    = "6" then ("7", carry)
    = "7" then ("8", carry)
    = "8" then ("9", carry)
    otherwise ("0", "1")

adjusted is fn (op : String, digit : String) -> String
  op
    = "-" then complement digit
    otherwise digit

column is fn ((left : String, right : String, carry : String)) -> (String, String)
  ticks is (steps right) concat (steps carry)
  (unicode-scalar-characters ticks) fold (left, "0") { state, ch } advance state

carry-out is fn ((digit : String, carry : String)) -> String
  carry

place is fn ((digit : String, carry : String)) -> String
  digit

# Walk the longer magnitude by consuming the left list first, then
# the unconsumed suffix of the right list with implicit left zeros.
add-column is fn ((op : String, pending : List String, carry : String, result : String), digit : String) -> (String, List String, String, String)
  right is op adjusted (front pending)
  value is column (digit, right, carry)
  (op, tail pending, carry-out value, (place value) concat result)

remaining is fn ((op : String, pending : List String, carry : String, result : String)) -> List String
  pending

difference-end is fn ((carry : String, result : String)) -> String
  carry
    = "1" then canonical result
    otherwise ""

finish is fn ((op : String, pending : List String, carry : String, result : String)) -> String
  op
    = "-" then difference-end (carry, result)
    otherwise canonical (carry concat result)

combine is fn ((left : String, right : String, op : String, carry : String)) -> String
  digits is reversed left
  seed is (op, reversed right, carry, "")
  first is digits fold seed { state, digit } state add-column digit
  rest is remaining first
  last is rest fold first { state, digit } state add-column "0"
  finish last

# Subtraction adds the nines' complement and one. A missing carry
# indicates that the magnitude must be recomputed in reverse order.
difference is fn ((left : String, right : String, sign : String)) -> String
  positive is combine (left, right, "-", "1")
  positive
    = "" then (invert sign) signed (combine (right, left, "-", "1"))
    otherwise sign signed positive

sum is fn ((a : String, b : String, left : String, right : String)) -> String
  a
    = b then a signed (combine (left, right, "+", "0"))
    otherwise difference (left, right, a)

infinite is fn (value : String) -> Boolean
  value
    = "-Infinity" then true
    = "+Infinity" then true
    otherwise false

finite-left is fn (left : String, right : String) -> String
  infinite right
    true then right
    false then sum (polarity left, polarity right, magnitude left, magnitude right)

add is fn (left : String, right : String) -> String
  infinite left
    true then left
    false then left finite-left right

subtract is fn (left : String, right : String) -> String
  left add (opposite right)

multiply-digit is fn ((product : String, factor : String, digit : String)) -> String
  count is steps digit
  shifted is product concat "0"
  (unicode-scalar-characters count) fold shifted { state, ch } combine (state, factor, "+", "0")

unsigned-product is fn (left : String, right : String) -> String
  result is (unicode-scalar-characters left) fold "0" { state, ch } multiply-digit (state, right, "" concat ch)
  canonical result

product-sign is fn (left : String, right : String) -> String
  left
    = right then ""
    otherwise "-"

infinite-factor is fn (left : String, right : String) -> Boolean
  infinite left
    true then true
    false then infinite right

multiply is fn (left : String, right : String) -> String
  sign is (polarity left) product-sign (polarity right)
  left infinite-factor right
    true then infinite-sign sign
    false then sign signed ((magnitude left) unsigned-product (magnitude right))

order-delta is fn (left : String, right : String) -> String
  left
    = right then "0"
    otherwise left subtract right

less is fn (left : String, right : String) -> Boolean
  (polarity (left order-delta right)) = "-"

greater is fn (left : String, right : String) -> Boolean
  right less left

at-most is fn (left : String, right : String) -> Boolean
  not (right less left)

at-least is fn (left : String, right : String) -> Boolean
  not (left less right)

describe-order is fn (sign : String) -> Comparison
  sign
    = "-" then Less
    otherwise Greater

# TOPAL-NUM-THREE-WAY-COMPARE-001. Decide from the exact difference.
compare is fn (left : String, right : String) -> Comparison
  delta is left order-delta right
  sign is polarity delta
  delta
    = "0" then Equal
    otherwise describe-order sign
"arithmetic

# TOPAL-NUM-INT-MODULO-001 and TOPAL-NUM-INT-QUOTIENT-MODULO-001.
# Feed one decimal digit at a time. If r < d, then 10*r + digit
# is below 10*d, so nine subtractions suffice for a quotient digit.
division-source is fn (unused : String) -> String
  division"try-subtract is fn ((divisor : String, digit : String, rest : String, smaller : String)) -> (String, String, String, String)
  smaller
    = "" then (divisor, digit, rest, "done")
    otherwise (divisor, place (advance (digit, "0")), smaller, "more")

reduce-column is fn ((divisor : String, digit : String, rest : String, phase : String)) -> (String, String, String, String)
  phase
    = "done" then (divisor, digit, rest, phase)
    otherwise try-subtract (divisor, digit, rest, combine (rest, divisor, "-", "1"))

save-column is fn ((divisor : String, digit : String, rest : String, phase : String), prior : String) -> (String, String, String)
  (divisor, prior concat digit, rest)

divide-column is fn ((divisor : String, prior : String, rest : String), digit : String) -> (String, String, String)
  seed is (divisor, "0", canonical (rest concat digit), "more")
  ticks is "123456789"
  final is (unicode-scalar-characters ticks) fold seed { state, ch } reduce-column state
  final save-column prior

# A negative dividend with nonzero remainder requires the next
# larger quotient magnitude and the complementary remainder.
correct-division is fn ((divisor : String, quotient : String, rest : String, sign : String, adjustment : String)) -> (String, String)
  adjustment
    = "-" then (sign signed (quotient add "1"), divisor subtract rest)
    otherwise (sign signed quotient, rest)

division-end is fn ((divisor : String, quotient : String, rest : String), sign : String) -> (String, String)
  direction is sign product-sign (polarity divisor)
  q is canonical quotient
  rest
    = "0" then (direction signed q, rest)
    otherwise correct-division (magnitude divisor, q, rest, direction, sign)

with-sign is fn ((divisor : String, quotient : String, rest : String), original : String) -> (String, String, String)
  (original, quotient, rest)

quotient-modulo is fn (left : String, right : String) -> (String, String)
  seed is (magnitude right, "", "0")
  digits is magnitude left
  final is (unicode-scalar-characters digits) fold seed { state, ch } state divide-column ("" concat ch)
  (final with-sign right) division-end (polarity left)

remainder is fn ((quotient : String, rest : String)) -> String
  rest

modulo is fn (left : String, right : String) -> String
  remainder (left quotient-modulo right)

# Maintain acc * factor^count. Each step consumes one binary
# digit from the exact decimal magnitude. Stop before computing
# an unused square when only the last factor remains.
odd-factor is fn ((acc : String, factor : String, odd : String)) -> String
  odd
    = "0" then acc
    otherwise acc multiply factor

square-factor is fn ((acc : String, factor : String, count : String)) -> (String, String, String)
  halves is count quotient-modulo "2"
  next is odd-factor (acc, factor, remainder halves)
  (next, factor multiply factor, place halves)

power-step is fn ((acc : String, factor : String, count : String)) -> (String, String, String)
  count
    = "0" then (acc, factor, count)
    = "1" then (acc multiply factor, factor, "0")
    otherwise square-factor (acc, factor, count)

power-answer is fn ((acc : String, factor : String, count : String)) -> String
  acc

power is fn (left : String, right : String) -> String
  digits is magnitude right
  twice is digits concat digits
  ticks is twice concat twice
  initial is ("1", left, digits)
  final is (unicode-scalar-characters ticks) fold initial { state, ch } power-step state
  power-answer final
"division

# TOPAL-COMPILER-EXACT-001. A positive d-digit denominator is
# smaller than 2^(4*d). Every two Euclidean steps at least halve
# the second operand. Keep the final state once it reaches zero.
fraction-source is fn (unused : String) -> String
  rational"reduce-ratio is fn ((a : String, b : String)) -> (String, String)
  b
    = "0" then (a, b)
    otherwise (b, a modulo b)

common-divisor is fn (a : String, b : String) -> String
  twice is b concat b
  four is twice concat twice
  ticks is four concat four
  final is (unicode-scalar-characters ticks) fold (a, b) { state, ch } reduce-ratio state
  place final

finite-ratio is fn (left : String, right : String) -> (String, String)
  a is canonical (magnitude left)
  b is canonical (magnitude right)
  divisor is a common-divisor b
  n is place (a quotient-modulo divisor)
  d is place (b quotient-modulo divisor)
  sign is (polarity left) product-sign (polarity right)
  (sign signed n, d)

ratio is fn (left : String, right : String) -> (String, String)
  infinite left
    true then (left, "1")
    false then left finite-ratio right

ratio-text is fn (n : String, d : String) -> String
  infinite n
    true then n
    false then "Rational ( " concat n concat ", " concat d concat " )"
"rational

# TOPAL-COMPILER-LIST-OPTIONAL-RATIONAL-CORE-001. A present
# Entry may contain None. Compare alternatives before payloads.
ratio-entries is fn ((name : String, test : String)) -> String
  compare is "  %x = call ptr @left(ptr %xs)
  %y = call ptr @left(ptr %ys)
  %equal = call i1 " concat test concat "(ptr %x, ptr %y)"
  entry-comparison (name, "@r", compare)

ratio-support is fn (library : String) -> String
  library
    = "" then ""
    otherwise library concat (ratio-entries ("@ratios.equal", "@ratio.equal")) concat (ratio-entries ("@optional.ratios.equal", "@optional.ratio.equal")) concat llvm"@ratio.one = private constant {i64, [1 x i8]} {i64 1, [1 x i8] c"1"}, align 8
define internal ptr @ratio.new(ptr %n, ptr %d) {
  %pair = call fastcc {ptr,ptr} @f..int.ratio(ptr %n, ptr %d)
  %a = extractvalue {ptr,ptr} %pair, 0
  %b = extractvalue {ptr,ptr} %pair, 1
  %num = call ptr @flat(ptr %a)
  %den = call ptr @flat(ptr %b)
  %out = call ptr @cons(ptr %num, ptr %den)
  ret ptr %out
}
define internal i1 @ratio.equal(ptr %left, ptr %right) {
  %a = call ptr @left(ptr %left)
  %b = call ptr @r(ptr %left)
  %c = call ptr @left(ptr %right)
  %d = call ptr @r(ptr %right)
  %same.n = call i1 @equal(ptr %a, ptr %c)
  %same.d = call i1 @equal(ptr %b, ptr %d)
  %same = and i1 %same.n, %same.d
  ret i1 %same
}
; TOPAL-COMPILER-OPTIONAL-RATIONAL-001. A null alternative has
; no payload. Only two present entries reach the exact comparator.
define internal i1 @optional.ratio.equal(ptr %left, ptr %right) {
  %a = icmp ne ptr %left, null
  %b = icmp ne ptr %right, null
  %both = and i1 %a, %b
  br i1 %both, label %present, label %tags
tags:
  %same = icmp eq i1 %a, %b
  ret i1 %same
present:
  %x = call ptr @left(ptr %left)
  %y = call ptr @left(ptr %right)
  %equal = call i1 @ratio.equal(ptr %x, ptr %y)
  ret i1 %equal
}
define internal ptr @ratio.text(ptr %value) {
  %n = call ptr @left(ptr %value)
  %d = call ptr @r(ptr %value)
  %out = call ptr @f..int.ratio-text(ptr %n, ptr %d)
  ret ptr %out
}
define internal ptr @ratio.int.magnitude(ptr %value) {
  %n = call ptr @left(ptr %value)
  %d = call ptr @r(ptr %value)
  %a = call ptr @f..int.magnitude(ptr %n)
  %out = call ptr @cons(ptr %a, ptr %d)
  ret ptr %out
}
define internal ptr @ratio.int.opposite(ptr %value) {
  %n = call ptr @left(ptr %value)
  %d = call ptr @r(ptr %value)
  %a = call ptr @f..int.opposite(ptr %n)
  %out = call ptr @cons(ptr %a, ptr %d)
  ret ptr %out
}
"llvm

# A search cursor is a suffix of an input List. All calls are direct
# and every fold state is one existing pointer, including the Boolean.
search-source is fn (unused : String) -> String
  search"contains-entry is fn (xs : List Int, sought : Int) -> Boolean
  xs fold false { found, x } found or (x = sought)

starts is fn (xs : List Int, x : Int) -> Boolean
  xs
    Empty then false
    Entry (head, tail) then head = x

advance is fn (xs : List Int) -> List Int
  xs
    Empty then xs
    Entry (head, tail) then tail

skip-match is fn (xs : List Int, matched : Boolean) -> List Int
  matched
    true then advance xs
    false then xs

contains-subsequence is fn (xs : List Int, pattern : List Int) -> Boolean
  pending is xs fold pattern { cursor, x } cursor skip-match (cursor starts x)
  empty? pending

require-match is fn (xs : List Int, matched : Boolean) -> List Int
  matched
    true then advance xs
    false then Empty Int

# The cursor is empty on mismatch and on an exact match to the
# end. Test equality to distinguish those cases.
prefix-match is fn (xs : List Int, pattern : List Int) -> Boolean
  pending is pattern fold xs { cursor, x } cursor require-match (cursor starts x)
  (xs = pattern) or (not (empty? pending))

# Empty marks success. On failure keep the last nonempty suffix
# so exhaustion remains distinct from success.
next-start is fn (xs : List Int, matched : Boolean) -> List Int
  next is advance xs
  matched
    true then Empty Int
    false then xs skip-match (not (empty? next))

contains-sequence is fn (xs : List Int, pattern : List Int) -> Boolean
  pending is xs fold xs { cursor, x } cursor next-start (cursor prefix-match pattern)
  (empty? pattern) or ((not (empty? xs)) and (empty? pending))
"search

removal-source is fn (unused : String) -> String
  removal"retain is fn ((xs : List Int, x : Int, equal : Boolean)) -> List Int
  equal
    true then xs
    false then xs prepend x

remove-all is fn (xs : List Int, sought : Int) -> List Int
  back is xs reverse
  back fold (Empty Int) { kept, x } retain (kept, x, x = sought)

removed is fn ((done : Boolean, xs : List Int)) -> Boolean
  done

saved is fn ((done : Boolean, xs : List Int)) -> List Int
  xs

retain-after-first is fn ((done : Boolean, xs : List Int, x : Int, equal : Boolean)) -> (Boolean, List Int)
  drop is (not done) and equal
  drop
    true then (true, xs)
    false then (done, xs prepend x)

restore is fn ((done : Boolean, xs : List Int), original : List Int) -> List Int
  done
    true then xs reverse
    false then original

remove-first is fn (xs : List Int, sought : Int) -> List Int
  result is xs fold (false, Empty Int) { state, x } retain-after-first (removed state, saved state, x, x = sought)
  result restore xs
"removal

needs-search is fn (needed : String, token : String) -> String
  token
    = "contains-entry" then "yes"
    = "contains-sequence" then "yes"
    = "contains-subsequence" then "yes"
    otherwise needed

needs-removal is fn (needed : String, token : String) -> String
  token
    = "remove-first" then "yes"
    = "remove-all" then "yes"
    otherwise needed

needs-integers is fn (needed : String, token : String) -> String
  token
    = "Array" then "yes"
    = "collect-set" then "yes"
    = "collect-bag" then "yes"
    = "collect-map" then "yes"
    = "%" then "division"
    = "/%" then "division"
    = "^" then "division"
    = "+" then "yes"
    = "-" then "yes"
    = "*" then "yes"
    = "negate" then "yes"
    = "absolute" then "yes"
    = "<=>" then "yes"
    = "<" then "yes"
    = ">" then "yes"
    = "<=" then "yes"
    = ">=" then "yes"
    otherwise needed

# TOPAL-FUNCTION-FORWARD-DECLARATION-001. A dependency-ordered unit
# needs no extra work. Collect explicitly typed functions even when
# interleaved with bindings. Keep all initializers in their original
# order and never attach an indented continuation to a prior function.
mark-start is fn ((out : List String, names : List String, entry-tokens : List String, x : String)) -> (String, String, List String, List String, List String)
  x
    = "  " then ("body", "", out prepend x, names, entry-tokens)
    = "    " then ("body", "", out prepend x, names, entry-tokens)
    otherwise ("name", x, out, names, entry-tokens)

mark-name is fn ((name : String, out : List String, names : List String, entry-tokens : List String, x : String)) -> (String, String, List String, List String, List String)
  x
    = "is" then ("kind", name, out, names, entry-tokens)
    = ":" then ("binding", "", out, names, entry-tokens prepend name prepend x)
    otherwise ("root", "", out, names, entry-tokens prepend name prepend x)

mark-binding is fn ((out : List String, names : List String, entry-tokens : List String, x : String)) -> (String, String, List String, List String, List String)
  x
    = "
" then ("next", "", out, names, entry-tokens prepend x)
    otherwise ("binding", "", out, names, entry-tokens prepend x)

after-binding is fn ((out : List String, names : List String, entry-tokens : List String, x : String)) -> (String, String, List String, List String, List String)
  x
    = "  " then ("root", "", out, names, entry-tokens prepend x)
    = "    " then ("root", "", out, names, entry-tokens prepend x)
    otherwise ("name", x, out, names, entry-tokens)

mark-kind is fn ((name : String, out : List String, names : List String, entry-tokens : List String, x : String)) -> (String, String, List String, List String, List String)
  x
    = "fn" then ("body", "", out prepend "/end" prepend name prepend "is" prepend "fn", names prepend name, entry-tokens)
    otherwise mark-binding (out, names, entry-tokens prepend name prepend "is", x)

mark-body is fn ((out : List String, names : List String, entry-tokens : List String, x : String)) -> (String, String, List String, List String, List String)
  x
    = "
" then ("line", "", out prepend x, names, entry-tokens)
    otherwise ("body", "", out prepend x, names, entry-tokens)

mark-step is fn ((phase : String, name : String, out : List String, names : List String, entry-tokens : List String), x : String) -> (String, String, List String, List String, List String)
  phase
    = "line" then mark-start (out, names, entry-tokens, x)
    = "name" then mark-name (name, out, names, entry-tokens, x)
    = "kind" then mark-kind (name, out, names, entry-tokens, x)
    = "binding" then mark-binding (out, names, entry-tokens, x)
    = "next" then after-binding (out, names, entry-tokens, x)
    = "root" then ("root", "", out, names, entry-tokens prepend x)
    otherwise mark-body (out, names, entry-tokens, x)

pending-name is fn ((key : String, found : String, name : String)) -> String
  name
    = key then "yes"
    otherwise found

mentions is fn ((names : List String, found : String, word : String)) -> String
  found
    = "yes" then found
    otherwise names fold "no" { state, x } pending-name (word, state, x)

depends is fn ((names : List String, tokens : List String)) -> String
  tokens fold "no" { state, x } mentions (names, state, x)

# Each pass emits all functions that depend only on earlier passes.
# Unknown identifiers and bad signatures still fail in the type checker.
place-block is fn ((names : List String, ready : List String, pending : List String, later : List String, block : List String)) -> (List String, List String, List String, List String, List String)
  nil is Empty String
  wait is mentions (later, depends (names, more block), hd block)
  wait
    = "yes" then (names, ready, (prepend-all (pending, block)) prepend "/end", later prepend (hd block), nil)
    otherwise (names, prepend-all (ready, block), pending, later, nil)

order-step is fn ((names : List String, ready : List String, pending : List String, later : List String, block : List String), x : String) -> (List String, List String, List String, List String, List String)
  x
    = "/end" then place-block (names, ready, pending, later, ordered block)
    otherwise (names, ready, pending, later, block prepend x)

order-end is fn ((names : List String, ready : List String, pending : List String, later : List String, block : List String), prior : List String) -> (List String, List String, List String)
  nil is Empty String
  # A pass with no ready declaration found a dependency cycle.
  ready
    Empty then (nil, nil, nil)
    Entry (one, rest) then (later, prepend-all (prior, ordered ready), ordered pending)

order-round is fn ((names : List String, ready : List String, tokens : List String)) -> (List String, List String, List String)
  nil is Empty String
  initial is (names, nil, nil, nil, nil)
  final is tokens fold initial { state, x } state order-step x
  final order-end ready

order-pass is fn ((names : List String, ready : List String, tokens : List String), unused : String) -> (List String, List String, List String)
  names
    Empty then (names, ready, tokens)
    Entry (one, rest) then order-round (names, ready, tokens)

complete-order is fn ((names : List String, ready : List String, pending : List String)) -> List String
  names
    Empty then ready
    Entry (one, rest) then Empty String

order-functions is fn ((names : List String, prefix : List String, blocks : List String, entry-tokens : List String)) -> List String
  initial is (names, prefix, blocks)
  final is names fold initial { state, x } state order-pass x
  ready is complete-order final
  ready
    Empty then Empty String
    Entry (one, rest) then ordered (prepend-all (ready, ordered entry-tokens))

# TOPAL-COMPILER-RECURSION-INT-MUTUAL-001. A candidate has one
# successor. Count distinct names separately from checking every call.
member-name is fn ((member : String, x : String)) -> String
  member
    = "yes" then x
    otherwise ""

same-member is fn ((member : String, prior : String)) -> String
  member
    = "yes" then "/invalid"
    otherwise prior

next-member is fn ((names : List String, prior : String, x : String)) -> String
  member is mentions (names, "no", x)
  prior
    = "" then member-name (member, x)
    = x then prior
    otherwise same-member (member, prior)

candidate-edge is fn ((names : List String, param : String, lines : List String, input : String)) -> (String, String)
  subject is fold-check (hd lines, "  ", fold-check (second lines, param, third lines))
  split is cut-at (more lines, "
")
  guard is before-tokens split
  action is after-tokens split
  bound is usable (integer-value (third guard), hd (more guard))
  base is fold-check (bound, "then", depends (names, guard))
  op is fold-check (base, "no", progress-op (second guard))
  body is fold-check (hd guard, "    ", fold-check (hd action, "    ", second action))
  first is fold-check (subject, "
", fold-check (body, "otherwise", op))
  rest is cut-at (skip-two action, "
")
  line is before-tokens rest
  callee is line fold "" { state, x } next-member (names, state, x)
  limit is step-limit (input, first, integer-value (third guard))
  steps is line fold (callee, param, first, limit, "", "scan") { state, x } state proof-step x
  single is fold-check (hd (after-tokens rest), "", proof-end steps)
  (callee, fold-check (single, "scan", first))

# An invalid header or absent edge never contributes an empty table slot.
candidate-value is fn (value : String) -> String
  value
    = "" then "/invalid"
    otherwise value

save-candidate is fn ((callee : String, op : String), info : List String) -> List String
  name is hd info
  output is second info
  input is third info
  table is more info
  prior is find-name (table, "/candidate/" concat name)
  distinct is fold-check (prior, "", input)
  edge is table prepend (candidate-value callee) prepend (key-for ("/successor/" concat name))
  typed is edge prepend (candidate-value output) prepend (key-for ("/output/" concat name))
  typed prepend (distinct concat op) prepend (key-for ("/candidate/" concat name))

candidate is fn ((names : List String, table : List String, block : List String)) -> List String
  nil is Empty String
  parts is cut-at (more block, "
")
  header is before-tokens parts
  initial is ("open", nil, "", nil, "", "", "", "", "")
  final is header fold initial { state, x } state sig-step x
  param is signature-first final
  fresh is fold-check (mentions (names, "no", param), "no", id-name param)
  unary is fold-check (signature-right final, "", fold-check (signature-ok final, "done", fresh))
  input is fold-check (unary, "ok", signature-input final)
  info is table prepend input prepend (signature-output final) prepend (hd block)
  (candidate-edge (names, param, after-tokens parts, input)) save-candidate info

candidate-step is fn ((names : List String, table : List String, block : List String), x : String) -> (List String, List String, List String)
  x
    = "/end" then (names, candidate (names, table, ordered block), Empty String)
    otherwise (names, table, block prepend x)

# Follow at most the number of declarations. Success means a return
# to this start with one classifier and direction on the entire path.
close-edge is fn ((start : String, next : String)) -> String
  next
    = start then "/closed"
    = "" then "/invalid"
    otherwise next

follow-member is fn ((table : List String, kind : String, start : String, current : String)) -> String
  next is find-name (table, "/successor/" concat current)
  actual is find-name (table, "/candidate/" concat current)
  actual
    = kind then close-edge (start, next)
    otherwise "/invalid"

cycle-step is fn ((table : List String, kind : String, start : String, current : String), unused : String) -> (List String, String, String, String)
  current
    = "/closed" then (table, kind, start, current)
    = "/invalid" then (table, kind, start, current)
    otherwise (table, kind, start, follow-member (table, kind, start, current))

cycle-end is fn ((table : List String, kind : String, start : String, current : String)) -> String
  kind
    = "i-" then current
    = "i+" then current
    = "n-" then current
    = "n+" then current
    otherwise "/invalid"

cycle-scope is fn ((proofs : List String, table : List String, name : String)) -> List String
  callee is find-name (table, "/successor/" concat name)
  output is find-name (table, "/output/" concat name)
  edge is proofs prepend callee prepend (key-for ("/next/" concat name))
  typed is edge prepend output prepend (key-for ("/result/" concat name))
  register-convention (typed, name, "fastcc ")

# Reserve only certified members. Sort remaining functions as usual,
# including consumers declared before the mutually recursive group.
partition-block is fn ((names : List String, table : List String, proofs : List String, ready : List String, later : List String, pending : List String, block : List String)) -> (List String, List String, List String, List String, List String, List String, List String)
  nil is Empty String
  name is hd block
  kind is find-name (table, "/candidate/" concat name)
  initial is (table, kind, name, name)
  final is names fold initial { state, x } state cycle-step x
  status is cycle-end final
  status
    = "/closed" then (names, table, cycle-scope (proofs, table, name), prepend-all (ready, block), later, pending, nil)
    otherwise (names, table, proofs, ready, later prepend name, (prepend-all (pending, block)) prepend "/end", nil)

partition-step is fn ((names : List String, table : List String, proofs : List String, ready : List String, later : List String, pending : List String, block : List String), x : String) -> (List String, List String, List String, List String, List String, List String, List String)
  x
    = "/end" then partition-block (names, table, proofs, ready, later, pending, ordered block)
    otherwise (names, table, proofs, ready, later, pending, block prepend x)

partition-end is fn ((names : List String, table : List String, proofs : List String, ready : List String, later : List String, pending : List String, block : List String), entries : List String) -> (List String, List String)
  (order-functions (later, ready, ordered pending, entries), proofs)

order-cycles is fn ((names : List String, table : List String, block : List String), blocks : List String) -> (List String, List String, List String, List String, List String, List String, List String)
  nil is Empty String
  initial is (names, table, nil, nil, nil, nil, nil)
  blocks fold initial { state, x } state partition-step x

with-visibility is fn ((tokens : List String, proofs : List String), scope : List String) -> (List String, List String)
  (tokens, prepend-all (proofs, ordered scope))

order-declarations is fn ((phase : String, name : String, out : List String, names : List String, entries : List String), scope : List String) -> (List String, List String)
  nil is Empty String
  blocks is tl (ordered (out prepend "/end"))
  initial is (names, nil, nil)
  result is ((blocks fold initial { state, x } state candidate-step x) order-cycles blocks) partition-end entries
  result with-visibility scope

declaration-order is fn ((tokens : List String, scope : List String)) -> (List String, List String)
  nil is Empty String
  initial is ("line", "", nil, nil, nil)
  final is tokens fold initial { state, x } state mark-step x
  final order-declarations scope

# TOPAL-COMPILER-FUNCTION-ROOT-DATA-FORWARD-001. Check the headers
# and infer the entry bindings in order before emitting any callable
# definitions. No generated instructions from this pass are published.
header-table is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> List String
  mode
    = "statements" then pubs
    = "record-body" then pubs
    otherwise Empty String

header-block is fn ((pubs : List String, block : List String)) -> List String
  header is before-tokens (cut-at (block, "
"))
  name is hd header
  valid is fold-check (find-name (pubs, name), "", hd (more header))
  valid
    = "static" then Empty String
    = "(" then header-table (declare (pubs, name, more header, "", ""))
    otherwise Empty String

header-step is fn ((pubs : List String, pending : List String), x : String) -> (List String, List String)
  nil is Empty String
  word is usable (hd pubs, x)
  word
    = "/end" then (header-block (pubs, ordered pending), nil)
    otherwise (pubs, pending prepend x)

entry-table is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String)) -> List String
  mode
    = "value" then env
    = "mixed" then env
    = "record-value" then env
    otherwise Empty String

entry-types is fn ((pubs : List String, pending : List String), entries : List String) -> List String
  initial is (pubs, pubs, "initial", "", "", "", "", "", "", pending)
  final is entries fold initial { state, x } state file-step x
  pubs
    Empty then Empty String
    Entry (one, rest) then entry-table final

member-state is fn (state : String) -> String
  state
    = "start" then "name"
    otherwise "rest"

order-member is fn ((names : List String, prior : String, state : String)) -> (List String, String, String)
  state
    = "name" then (names prepend prior, "", "rest")
    otherwise (names, "", "rest")

member-order is fn ((names : List String, prior : String, state : String), x : String) -> (List String, String, String)
  x
    = "
" then (names, "", "start")
    = "is" then order-member (names, prior, state)
    = ":" then order-member (names, prior, state)
    otherwise (names, x, member-state state)

ordered-members is fn ((names : List String, prior : String, state : String)) -> List String
  ordered names

# The function order is the same acyclic order used for direct calls.
# At each use include the requirements of every already checked callee.
transmitted is fn ((ty : String, needed : String)) -> String
  ty
    = "" then needed
    otherwise "yes"

root-use is fn ((scope : List String, member : String, slot : String, qualifier : String, prior : String, needed : String), x : String) -> (List String, String, String, String, String, String)
  direct is fold-check (prior, qualifier, fold-check (x, member, "yes"))
  inherited is find-name (scope, live-key (x, slot))
  direct
    = "yes" then (scope, member, slot, qualifier, x, "yes")
    otherwise (scope, member, slot, qualifier, x, transmitted (inherited, needed))

root-needed is fn ((scope : List String, member : String, slot : String, qualifier : String, prior : String, needed : String)) -> String
  needed

# TOPAL-COMPILER-CONTEXT-CAPTURE-FORWARD-001. A context selection
# and a live selection can refer to the same entry value. Keep
# separate slots and preserve declaration order within each group.
slot-source is fn ((scope : List String, member : String, slot : String)) -> List String
  slot
    = member then scope
    otherwise scope prepend member prepend (key-for ("/context-source/" concat slot))

hidden-dependency is fn ((scope : List String, types : List String, owner : String, tokens : List String, names : List String, suffix : String, member : String, slot : String, qualifier : String)) -> (List String, List String, String, List String, List String, String)
  initial is (scope, member, slot, qualifier, "", "")
  final is tokens fold initial { state, x } state root-use x
  needed is root-needed final
  ty is find-name (types, live-key (".root", member))
  next is scope prepend ty prepend (key-for (live-key (owner, slot)))
  param is typed-operand (ty, live-ref (owner, slot))
  include is usable (ty, needed)
  include
    = "yes" then (slot-source (next, member, slot), types, owner, tokens, names prepend slot, suffix concat ", " concat param)
    otherwise (scope, types, owner, tokens, names, suffix)

context-dependency is fn ((scope : List String, types : List String, owner : String, tokens : List String, names : List String, suffix : String), member : String) -> (List String, List String, String, List String, List String, String)
  hidden-dependency (scope, types, owner, tokens, names, suffix, member, context-slot member, "@")

root-dependency is fn ((scope : List String, types : List String, owner : String, tokens : List String, names : List String, suffix : String), member : String) -> (List String, List String, String, List String, List String, String)
  hidden-dependency (scope, types, owner, tokens, names, suffix, member, member, "root")

root-parameters is fn ((scope : List String, types : List String, owner : String, tokens : List String, names : List String, suffix : String)) -> List String
  members is names fold (scope prepend "//end-members") { state, x } state prepend x
  suffix
    = "" then scope
    otherwise members prepend ("//members/" concat owner) prepend suffix prepend (key-for ("/hidden/" concat owner))

plan-function is fn ((scope : List String, types : List String, names : List String, block : List String)) -> List String
  tokens is after-tokens (cut-at (block, "
"))
  initial is (scope, types, hd block, tokens, Empty String, "")
  captured is names fold initial { state, x } state context-dependency x
  final is names fold captured { state, x } state root-dependency x
  root-parameters final

dependency-step is fn ((scope : List String, types : List String, names : List String, pending : List String), x : String) -> (List String, List String, List String, List String)
  x
    = "/end" then (plan-function (scope, types, names, ordered pending), types, names, Empty String)
    otherwise (scope, types, names, pending prepend x)

dependencies is fn ((scope : List String, types : List String, names : List String, pending : List String)) -> List String
  types
    Empty then Empty String
    Entry (one, rest) then scope

# TOPAL-COMPILER-RECURSIVE-SCALAR-ENVIRONMENT-001. Acyclic
# dependencies close in one pass over the ordered functions. For
# certified cycles, propagate each requirement over at most one edge
# per declaration. Recompute the suffix in the original member order.
capture-cycle is fn ((scope : List String, status : String), name : String) -> (List String, String)
  proof is find-name (scope, "/next/" concat name)
  proof
    = "" then (scope, status)
    otherwise (scope, "cycle")

capture-cycle-mode is fn ((scope : List String, status : String)) -> String
  status

capture-pass is fn ((scope : List String, types : List String, names : List String, pending : List String), blocks : List String) -> (List String, List String, List String, List String)
  initial is (scope, types, names, pending)
  blocks fold initial { state, x } state dependency-step x

capture-closure is fn ((scope : List String, types : List String, names : List String, blocks : List String, functions : List String)) -> List String
  mode is capture-cycle-mode (functions fold (scope, "") { state, x } state capture-cycle x)
  initial is (scope, types, names, Empty String)
  mode
    = "cycle" then dependencies (functions fold initial { state, x } state capture-pass blocks)
    otherwise dependencies (initial capture-pass blocks)

live-scope is fn ((phase : String, name : String, out : List String, functions : List String, entries : List String), scope : List String) -> List String
  nil is Empty String
  blocks is tl (ordered (out prepend "/end"))
  headers is blocks fold (scope, nil) { state, x } state header-step x
  program is ordered entries
  types is headers entry-types program
  root-order is program fold (nil, "", "start") { state, x } state member-order x
  names is ordered-members root-order
  capture-closure (scope, types, names, blocks, functions)

root-token is fn (status : String, token : String) -> String
  token
    = "@" then "live"
    = "root" then "live"
    otherwise status

# Only functions that refer to root or @ need the hidden-argument pass.
# Entry-only qualification can use ordinary static and overload rules.
live-header is fn (status : String) -> String
  status
    = "live" then status
    otherwise "header"

live-body-start is fn (token : String) -> String
  token
    = "
" then "body"
    otherwise "header"

live-body-use is fn ((status : String, token : String)) -> String
  status
    = "header" then live-body-start token
    otherwise status root-token token

live-body-token is fn (status : String, token : String) -> String
  token
    = "/end" then live-header status
    otherwise live-body-use (status, token)

plan-live is fn ((phase : String, name : String, out : List String, functions : List String, entries : List String), scope : List String) -> List String
  needs is (ordered out) fold "header" { state, x } state live-body-token x
  needs
    = "live" then (phase, name, out, functions, entries) live-scope scope
    otherwise scope

live-file is fn ((scope : List String, support : String, tokens : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  nil is Empty String
  initial is ("line", "", nil, nil, nil)
  marked is tokens fold initial { state, x } state mark-step x
  planned is marked plan-live scope
  data is support concat "@root.scope = " concat (encode "<namespace root>")
  planned
    Empty then bad-file nil
    Entry (one, rest) then (planned, planned, "initial", "", "", "", "", data, "", nil)

# Give source identities private observation tags independently of
# which specialized calls are later needed. Only sources mentioning
# Function need this table. It grants no visibility to declarations.
tag-mode is fn (mode : String) -> String
  mode
    = "live" then mode
    otherwise "yes"

# A braced initializer can bind an anonymous function without any
# Function classifier. Preserve named locals in such units as well.
binding-mode is fn (mode : String, x : String) -> String
  marker is mode concat x
  marker
    = "is" then "binding"
    = "binding{" then "named"
    otherwise ""

retain-mode is fn (mode : String, x : String) -> String
  mode
    = "" then mode binding-mode x
    = "binding" then mode binding-mode x
    otherwise mode

tag-required is fn (mode : String, x : String) -> String
  x
    = "@" then "live"
    = "root" then "live"
    = "Function" then tag-mode mode
    otherwise mode retain-mode x

declaration-token is fn ((names : List String, prior : String, last : String), x : String) -> (List String, String, String)
  marker is fold-check (last, "is", x)
  marker
    = "fn" then (names prepend prior, last, x)
    otherwise (names, last, x)

observation-order is fn ((names : List String, prior : String, last : String)) -> List String
  all is names prepend "+" prepend "-" prepend "<=>" prepend "=" prepend "!=" prepend "<" prepend ">" prepend "<=" prepend ">=" prepend "*"
  extended is all prepend "/" prepend "/%" prepend "%" prepend "^" prepend ".." prepend "<.." prepend "..=" prepend "<..="
  ordered extended

observation-step is fn ((env : List String, data : String, count : String), name : String) -> (List String, String, String)
  key is "/identity/" concat name
  seen is find-name (env, key)
  tag is decimal count
  ref is "@observed." concat tag
  next is env prepend tag prepend (key-for key) prepend name prepend (key-for ("/operation/" concat ref))
  seen
    = "" then (next, data concat ref concat " = " concat (encode (callable-spelling name)), increment count)
    otherwise (env, data, count)

initial-observations is fn ((env : List String, data : String, count : String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  scope is env prepend count prepend (key-for "/tag") prepend "yes" prepend (key-for "/callable")
  (scope, scope, "initial", "", "", "", "", data, "", Empty String)

observation-table is fn ((env : List String, support : String, tokens : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  initial is (Empty String, "", "")
  collected is tokens fold initial { state, x } state declaration-token x
  names is observation-order collected
  final is names fold (env, support, "1") { state, x } state observation-step x
  initial-observations final

initial-file is fn ((scope : List String, support : String, tokens : List String)) -> (List String, List String, String, String, String, String, String, String, String, List String)
  mode is tokens fold "" { state, x } state tag-required x
  direct is scope prepend "reuse" prepend (key-for "/locals")
  mode
    = "live" then live-file (scope, support, tokens)
    = "yes" then observation-table (scope, support, tokens)
    = "named" then (scope, scope, "initial", "", "", "", "", support, "", Empty String)
    otherwise (direct, direct, "initial", "", "", "", "", support, "", Empty String)

# Preserve source order separately from dependency order. Only the
# retry for a source containing root or @ needs this visibility sequence.
source-notice is fn ((out : List String, line : List String)) -> List String
  tokens is root-tokens line
  name is hd tokens
  form is fold-check (second tokens, "is", third tokens)
  form
    = "fn" then out prepend ("//function/" concat name)
    otherwise out prepend ("//position/" concat (snapshot-key name))

source-order-step is fn ((out : List String, line : List String), x : String) -> (List String, List String)
  x
    = "
" then (source-notice (out, ordered line), Empty String)
    otherwise (out, line prepend x)

source-order-end is fn ((out : List String, line : List String)) -> List String
  ordered out

source-order is fn (tokens : List String) -> List String
  nil is Empty String
  final is tokens fold (nil, nil) { state, x } state source-order-step x
  source-order-end final

retry-scope is fn (tokens : List String) -> List String
  needs is tokens fold "" { state, x } state root-token x
  needs
    = "live" then source-order tokens
    otherwise Empty String

language-scope is fn ((order : List String, context : List String)) -> List String
  scope is (ordered (skip-two context)) fold order { state, x } state prepend x
  base is scope prepend (hd context) prepend (key-for "/revision")
  feature is second context
  feature
    = "" then base
    otherwise base prepend feature prepend (key-for "/features")

# Only prepare the name index for units with labeled arguments.
# A following open parenthesis always starts a fresh candidate.
association-token is fn ((prior : String, token : String)) -> String
  token
    = "(" then "open"
    = "is" then fold-check (prior, "label", "named")
    otherwise fold-check (prior, "open", "label")

named-argument is fn (prior : String, token : String) -> String
  prior
    = "named" then prior
    otherwise association-token (prior, token)

named-callee is fn ((scope : List String, name : String, opening : String, label : String), token : String) -> (List String, String, String, String)
  marker is fold-check (opening, "(", token)
  marker
    = "is" then (scope prepend "named" prepend (key-for ("/named-call/" concat name)), opening, label, token)
    otherwise (scope, opening, label, token)

callee-scope is fn ((scope : List String, name : String, opening : String, label : String)) -> List String
  scope

package-scope is fn ((scope : List String, tokens : List String)) -> List String
  mode is tokens fold "" { state, x } state named-argument x
  mode
    = "named" then callee-scope (tokens fold (scope, "", "", "") { state, x } state named-callee x)
    otherwise scope

lower-unit is fn ((tokens : List String, support : String, context : List String, order : List String)) -> String
  scope is package-scope (builtin-scope (language-scope (order, context)), tokens)
  start is initial-file (scope, support, tokens)
  final is tokens fold start { state, x } state file-step x
  file-end final

# Keep leading constraint definitions in front of reordered
# functions. Reorder only the suffix, leaving the initializer
# order and forward-reference checks in that suffix intact.
prefix-line is fn ((prefix : List String, pending : List String, rest : List String, mode : String, x : String)) -> (List String, List String, List String, String)
  line is ordered pending
  form is hd (more line)
  form
    = "constraint" then ((prepend-all (prefix, line)) prepend x, Empty String, rest, mode)
    otherwise (prefix, Empty String, (prepend-all (rest, line)) prepend x, "rest")

prefix-word is fn ((prefix : List String, pending : List String, rest : List String, mode : String, x : String)) -> (List String, List String, List String, String)
  mode
    = "rest" then (prefix, pending, rest prepend x, mode)
    otherwise (prefix, pending prepend x, rest, mode)

constraint-prefix-step is fn ((prefix : List String, pending : List String, rest : List String, mode : String), x : String) -> (List String, List String, List String, String)
  phase is fold-check (mode, "", x)
  phase
    = "
" then prefix-line (prefix, pending, rest, mode, x)
    otherwise prefix-word (prefix, pending, rest, mode, x)

restore-prefix is fn ((tokens : List String, scope : List String), prefix : List String) -> (List String, List String)
  (prepend-all (tokens, prefix), scope)

prefix-end is fn ((prefix : List String, pending : List String, rest : List String, mode : String), scope : List String) -> (List String, List String)
  suffix is ordered (prepend-all (rest, ordered pending))
  (declaration-order (suffix, scope)) restore-prefix prefix

ordered-prefix is fn (tokens : List String, scope : List String) -> (List String, List String)
  nil is Empty String
  initial is (nil, nil, nil, "")
  final is tokens fold initial { state, x } state constraint-prefix-step x
  final prefix-end scope

dependency-order is fn (tokens : List String) -> (List String, List String)
  first is hd (more tokens)
  scope is retry-scope tokens
  first
    = "constraint" then tokens ordered-prefix scope
    otherwise declaration-order (tokens, scope)

ordered-retry is fn ((tokens : List String, scope : List String), context : List String) -> String
  lower-unit (tokens, hd context, tl context, scope)

ordered-unit is fn ((tokens : List String, support : String, context : List String)) -> String
  module is lower-unit (tokens, support, context, Empty String)
  module
    = "" then (dependency-order tokens) ordered-retry (context prepend support)
    otherwise module

# Share identical immutable String data across functions and matchers.
# Only the lexer can produce a quotation marker. The internal marker
# and its generated name are never derived from source identifiers.
intern-text is fn ((seen : List String, out : List String, data : String, stamp : String, text : String)) -> (String, List String, String, String, List String)
  existing is find-name (seen, text)
  label is "@s." concat stamp
  existing
    = "" then ("", seen prepend label prepend (key-for text), data concat label concat " = " concat text, increment stamp, out prepend label)
    otherwise ("", seen, data, stamp, out prepend existing)

intern-action is fn (mode : String, x : String) -> String
  x
    = q"""q then "marker"
    otherwise mode

# Keep the reversed output last so the common transition can reuse
# the complete input prefix, including the pool and constant data.
intern-step is fn ((mode : String, seen : List String, data : String, stamp : String, out : List String), x : String) -> (String, List String, String, String, List String)
  action is mode intern-action x
  action
    = "" then (mode, seen, data, stamp, out prepend x)
    = "quote" then intern-text (seen, out, data, stamp, x)
    otherwise ("quote", seen, data, stamp, out prepend "/intern")

intern-end is fn ((mode : String, seen : List String, data : String, stamp : String, out : List String), context : List String) -> String
  mode
    = "" then ordered-unit (ordered out, data, context)
    otherwise ""

intern-unit is fn ((tokens : List String, support : String, context : List String)) -> String
  nil is Empty String
  initial is ("", nil prepend "@empty" prepend (key-for "/empty-string"), support, "0", nil)
  final is tokens fold initial { state, x } state intern-step x
  final intern-end context

# The parenthesized scalar traversal followed by fold reads text
# dynamically. Only direct materialization needs the raw literals.
open-index is fn (prior : String) -> String
  prior
    = "index" then prior
    = "characters" then prior
    = "direct" then prior
    otherwise "("

scalar-index is fn (prior : String) -> String
  prior
    = "(" then ""
    otherwise "index"

continue-index is fn (prior : String) -> String
  prior
    = "(" then ""
    otherwise prior

needs-index is fn (prior : String, x : String) -> String
  x
    = "(" then open-index prior
    = "unicode-scalar-characters" then scalar-index prior
    = "characters" then "characters"
    = "Character" then "index"
    = "character-at" then "index"
    = "constraint" then "index"
    = "character-count" then "index"
    = "entry-count" then "index"
    = "select-index" then "index"
    = "upper" then "index"
    = "lower" then "index"
    = "case-fold" then "index"
    = "normalize" then "index"
    = "canonically-equals" then "index"
    otherwise continue-index prior

# Returns can suppress arbitrary operands and their constants. Keep
# emitting those units on demand until exit analysis precedes pooling.
literal-mode is fn (mode : String, x : String) -> String
  x
    = "return" then "direct"
    otherwise mode needs-index x

ordinary-unit is fn ((tokens : List String, support : String, context : List String)) -> String
  mode is tokens fold "share" { state, x } state literal-mode x
  mode
    = "direct" then ordered-unit (tokens, support, context)
    = "index" then ordered-unit (tokens, support, context)
    = "characters" then ordered-unit (tokens, support, context)
    otherwise intern-unit (tokens, support, context)

# TOPAL-COMPILER-COMPOUND-PACKAGED-OPERAND-001. Keep each
# operand's declared labels until its own explicit arguments have
# been checked. The ordinary package checker handles the combined
# field list, default dependencies and flattened call convention.
package-interior is fn (tokens : List String) -> List String
  reversed is ordered tokens
  ok is fold-check (hd tokens, "(", hd reversed)
  ok
    = ")" then tl (ordered (tl reversed))
    otherwise Empty String

operand-declaration is fn (tokens : List String) -> List String
  open is hd tokens
  open
    = "(" then package-interior tokens
    otherwise tokens

accumulate-operand is fn ((group : List String, left : List String, right : List String, phase : String, x : String)) -> (List String, List String, List String, String)
  phase
    = "left" then (group, left prepend x, right, phase)
    otherwise (group, left, right prepend x, phase)

package-shape is fn ((a : String, b : String)) -> String
  a
    = "(" then "package"
    otherwise fold-check (b, "(", "package")

partition-operands is fn ((closers : List String, left : List String, right : List String, phase : String), x : String) -> (List String, List String, List String, String)
  item is traversal-delimiter (closers, x)
  group is traversal-stack (closers, x)
  split is fold-check (item, ",", phase)
  split
    = "left" then (group, left, right, "right")
    = "right" then (group, left, right, "invalid")
    otherwise accumulate-operand (group, left, right, phase, x)

operand-parts is fn ((closers : List String, left : List String, right : List String, phase : String)) -> List String
  valid is fold-check (hd closers, "", phase)
  valid
    = "right" then prepend-all ((ordered right) prepend "/rhs", left)
    otherwise Empty String

operand-header is fn ((env : List String, output : List String, original : List String, parts : List String)) -> (List String, List String)
  cut is cut-at (parts, "/rhs")
  name is hd original
  a is before-tokens cut
  b is after-tokens cut
  first is operand-declaration a
  last is operand-declaration b
  both is package-shape (hd a, hd b)
  valid is usable (hd first, usable (hd last, both))
  key is "/operands/" concat name
  head is output prepend name prepend "is" prepend "fn" prepend "(" prepend "("
  fields is prepend-all ((prepend-all (head, first)) prepend ",", last)
  result is after-tokens (cut-at (original, "->"))
  header is prepend-all (fields prepend ")" prepend ")" prepend "->", result)
  scope is remember-body (remember-body (env, key concat "/a", a), key concat "/b", b)
  valid
    = "package" then (scope prepend "compound" prepend (key-for name), header)
    otherwise (env, prepend-all (output, original))

package-signature is fn ((env : List String, output : List String, line : List String)) -> (List String, List String)
  params is before-tokens (cut-at (more line, "->"))
  args is package-interior params
  nil is Empty String
  initial is (nil, nil, nil, "left")
  split is args fold initial { state, x } state partition-operands x
  operand-header (env, output, line, operand-parts split)

# Read the field names in declaration order. Parentheses of
# types, constructor defaults and calls shield internal commas.
operand-names is fn ((closers : List String, names : List String, phase : String), x : String) -> (List String, List String, String)
  next is traversal-stack (closers, x)
  item is traversal-delimiter (closers, x)
  form is fold-check (phase, "field", "label")
  select is fold-check (item, ",", "field")
  form
    = "label" then (next, names prepend x, "type")
    otherwise (next, names, select)

operand-labels is fn ((closers : List String, names : List String, phase : String)) -> List String
  ordered names

field-allowed is fn ((names : List String, label : String)) -> String
  names fold "" { prior, x } pending-name (label, prior, x)

explicit-field is fn ((names : List String, remaining : List String, mode : String, out : List String, pending : List String, closers : List String, check : String)) -> (List String, List String, String, List String, List String, List String, String)
  source is ordered pending
  label is hd source
  positional is hd remaining
  delimiter is second source
  next is out prepend positional prepend "is"
  allowed is field-allowed (names, label)
  named is fold-check (delimiter, "is", fold-check (allowed, "yes", usable (third source, check)))
  valid is usable (positional, usable (label, check))
  mode
    = "named" then (names, tl remaining, mode, (prepend-all (out, source)) prepend ",", Empty String, closers, named)
    otherwise (names, tl remaining, mode, (prepend-all (next, source)) prepend ",", Empty String, closers, valid)

explicit-step is fn ((names : List String, remaining : List String, mode : String, out : List String, pending : List String, closers : List String, check : String), x : String) -> (List String, List String, String, List String, List String, List String, String)
  delimiter is traversal-delimiter (closers, x)
  delimiter
    = "," then explicit-field (names, remaining, mode, out, pending, closers, check)
    otherwise (names, remaining, mode, out, pending prepend x, traversal-stack (closers, x), check)

explicit-check is fn ((missing : String, count : String, valid : String)) -> String
  count
    = "" then valid
    otherwise fold-check (missing, "ok", valid)

explicit-end is fn ((names : List String, remaining : List String, mode : String, out : List String, pending : List String, closers : List String, check : String)) -> List String
  missing is fold-check (mode, "named", "ok")
  valid is fold-check (hd closers, "", check)
  count is hd remaining
  final is explicit-check (missing, count, valid)
  final
    = "ok" then ordered (tl out)
    otherwise Empty String

expand-package is fn ((decl : List String, operand : List String)) -> List String
  nil is Empty String
  parts is package-interior decl
  fields is parts fold (nil, nil, "field") { state, x } state operand-names x
  names is operand-labels fields
  terms is package-interior operand
  style is fold-check (second terms, "is", "named")
  initial is (names, names, style, nil, nil, nil, "ok")
  final is terms fold initial { state, x } state explicit-step x
  explicit-end (explicit-field final)

explicit-operand is fn ((decl : List String, operand : List String)) -> List String
  first is hd decl
  first
    = "(" then expand-package (decl, operand)
    otherwise operand prepend "is" prepend first

# At an infix name the left operand is the nearest complete
# group or atom. Scan the right operand until its matching close.
left-bracket is fn (x : String) -> String
  x
    = ")" then "("
    = "(" then ")"
    = "}" then "{"
    = "{" then "}"
    otherwise x

left-group is fn ((closers : List String, value : List String, rest : List String, phase : String), x : String) -> (List String, List String, List String, String)
  group is traversal-stack (closers, left-bracket x)
  next is fold-check (hd group, "", "done")
  phase
    = "done" then (closers, value, rest prepend x, phase)
    otherwise (group, value prepend x, rest, next)

left-cut is fn ((closers : List String, value : List String, rest : List String, phase : String)) -> List String
  phase
    = "done" then prepend-all ((ordered rest) prepend "/before", ordered value)
    otherwise Empty String

begin-operands is fn ((env : List String, out : List String, name : String)) -> (List String, List String, String, List String, List String, List String)
  nil is Empty String
  initial is (nil, nil, nil, "")
  final is out fold initial { state, x } state left-group x
  parts is cut-at (left-cut final, "/before")
  (env, after-tokens parts, name, before-tokens parts, nil, nil)

finish-operands is fn ((env : List String, out : List String, name : String, left : List String, right : List String)) -> (List String, List String, String, List String, List String, List String)
  key is "/operands/" concat name
  a is explicit-operand (scope-tokens (env, key concat "/a"), left)
  b is explicit-operand (scope-tokens (env, key concat "/b"), right)
  first is prepend-all (out prepend name prepend "(", a)
  all is (prepend-all (first prepend ",", b)) prepend ")"
  valid is usable (hd left, usable (hd right, usable (hd a, usable (hd b, "ok"))))
  nil is Empty String
  valid
    = "ok" then (env, all, "", nil, nil, nil)
    otherwise (env, out prepend "/invalid", "", nil, nil, nil)

take-right is fn ((env : List String, out : List String, name : String, left : List String, right : List String, closers : List String, x : String)) -> (List String, List String, String, List String, List String, List String)
  group is traversal-stack (closers, x)
  last is hd group
  last
    = "" then finish-operands (env, out, name, left, ordered (right prepend x))
    otherwise (env, out, name, left, right prepend x, group)

operand-token is fn ((env : List String, out : List String, name : String, left : List String, right : List String, closers : List String), x : String) -> (List String, List String, String, List String, List String, List String)
  kind is fold-check (name, "", find-name (env, x))
  kind
    = "compound" then begin-operands (env, out, x)
    = "" then (env, out prepend x, name, left, right, closers)
    otherwise take-right (env, out, name, left, right, closers, x)

operand-line is fn ((env : List String, out : List String, name : String, left : List String, right : List String, closers : List String)) -> (List String, List String)
  name
    = "" then (env, out)
    otherwise (env, out prepend "/invalid")

compound-call is fn ((env : List String, out : List String, line : List String)) -> (List String, List String)
  nil is Empty String
  initial is (env, out, "", nil, nil, nil)
  final is line fold initial { state, x } state operand-token x
  env
    Empty then (env, prepend-all (out, line))
    Entry (one, rest) then operand-line final

compound-row is fn ((env : List String, out : List String, line : List String)) -> (List String, List String)
  form is fold-check (second line, "is", third line)
  form
    = "fn" then package-signature (env, out, line)
    otherwise compound-call (env, out, line)

compound-newline is fn ((env : List String, out : List String), x : String) -> (List String, List String, List String)
  (env, out prepend x, Empty String)

compound-line is fn ((env : List String, out : List String, pending : List String), x : String) -> (List String, List String, List String)
  x
    = "
" then (compound-row (env, out, ordered pending)) compound-newline x
    otherwise (env, out, pending prepend x)

compound-end is fn ((env : List String, out : List String, pending : List String)) -> List String
  env
    Empty then Empty String
    Entry (one, rest) then ordered out

compound-program is fn (tokens : List String) -> List String
  nil is Empty String
  initial is (nil, nil, nil)
  final is tokens fold initial { state, x } state compound-line x
  compound-end final

compound-unit is fn ((tokens : List String, support : String, context : List String)) -> String
  expanded is compound-program tokens
  expanded
    Empty then ""
    Entry (one, rest) then ordinary-unit (expanded, support, context)

package-candidate is fn (prior : String, x : String) -> String
  x
    = "default" then "named"
    otherwise prior named-argument x

check-compound is fn ((tokens : List String, support : String, context : List String)) -> String
  mode is tokens fold "" { state, x } state package-candidate x
  mode
    = "named" then compound-unit (tokens, support, context)
    otherwise ""

compile-unit is fn ((tokens : List String, support : String, context : List String)) -> String
  module is ordinary-unit (tokens, support, context)
  module
    = "" then check-compound (tokens, support, context)
    otherwise module

guarded-arithmetic is fn (source : String) -> String
  library is private-library (source, ".int.")
  zero is "@guard.zero = " concat (encode "0")
  library
    = "" then ""
    otherwise library concat zero concat llvm"define internal void @number.guard(ptr %a, ptr %b, i8 %operation) {
  %left = call ptr @f..int.infinite(ptr %a)
  %right = call ptr @f..int.infinite(ptr %b)
  %x = icmp ne ptr %left, null
  %y = icmp ne ptr %right, null
  %any = or i1 %x, %y
  br i1 %any, label %check, label %valid
check:
  switch i8 %operation, label %invalid [
    i8 1, label %sum
    i8 2, label %sum
    i8 3, label %product
  ]
sum:
  %both = and i1 %x, %y
  %equal = call i1 @equal(ptr %a, ptr %b)
  %add = icmp eq i8 %operation, 1
  %conflict = xor i1 %equal, %add
  %bad = and i1 %both, %conflict
  br i1 %bad, label %invalid, label %valid
product:
  %factor = select i1 %x, ptr %b, ptr %a
  %zero = call i1 @equal(ptr %factor, ptr @guard.zero)
  br i1 %zero, label %invalid, label %valid
invalid:
  call void @corrupt()
  unreachable
valid:
  ret void
}
"llvm

selected-library is fn (name : String) -> String
  name
    = "fraction" then ratio-support (guarded-arithmetic ((integer-source "") concat (division-source "") concat (fraction-source "")))
    = "division" then guarded-arithmetic ((integer-source "") concat (division-source ""))
    = "int" then guarded-arithmetic (integer-source "")
    = "search" then private-library (search-source "", ".list.")
    = "removal" then private-library (removal-source "", ".list.")
    otherwise ""

required-library is fn ((needed : String, name : String)) -> String
  needed
    = "fraction" then selected-library "fraction"
    = "division" then selected-library "division"
    = "yes" then selected-library name
    otherwise "
"

# A null head is a present List entry holding None. Test the List
# nodes before projecting either head. Stop at the first mismatch.
needs-optional-comparison is fn (prior : String, token : String) -> String
  token
    = "Some" then "yes"
    = "None" then "yes"
    = "Optional" then "yes"
    = "one" then "yes"
    otherwise prior

# A present row can contain a null inner List. Test presence
# before reading either payload and compare only the inner Lists.
row-support is fn (unused : String) -> String
  compare is "  %x = call ptr @left(ptr %xs)
  %y = call ptr @left(ptr %ys)
  %equal = call i1 @pair.entries.equal(ptr %x, ptr %y)"
  rows is entry-comparison ("@rows.equal", "@r", compare)
  rows concat (count-loop ("@rows.count", "@r")) concat "define internal i1 @pair.option.equal(ptr %xs, ptr %ys) {
  %a = icmp eq ptr %xs, null
  %b = icmp eq ptr %ys, null
  %missing = or i1 %a, %b
  br i1 %missing, label %tags, label %both
tags:
  %same = icmp eq i1 %a, %b
  ret i1 %same
both:
" concat compare concat "
  ret i1 %equal
}
"

# Pair nodes inline both immutable fields. The link follows the
# second field, so every traversal uses the same offset.
pair-list-support is fn (unused : String) -> String
  storage is "define internal ptr @pair.cons({ptr,ptr} %fields, ptr %tail) {
  %node = call ptr @reserve(i64 24)
  store {ptr,ptr} %fields, ptr %node, align 8
  %link = getelementptr ptr, ptr %node, i64 2
  store ptr %tail, ptr %link, align 8
  ret ptr %node
}
define internal ptr @pair.tail(ptr %node) {
  %link = getelementptr ptr, ptr %node, i64 2
  %tail = load ptr, ptr %link, align 8
  ret ptr %tail
}
define internal ptr @pair.reverse.into(ptr %source, ptr %seed) {
entry:
  br label %walk
walk:
  %current = phi ptr [%source, %entry], [%tail, %item]
  %result = phi ptr [%seed, %entry], [%next, %item]
  %empty = icmp eq ptr %current, null
  br i1 %empty, label %done, label %item
item:
  %fields = load {ptr,ptr}, ptr %current, align 8
  %tail = call ptr @pair.tail(ptr %current)
  %next = call ptr @pair.cons({ptr,ptr} %fields, ptr %result)
  br label %walk
done:
  ret ptr %result
}
define internal ptr @pair.append(ptr %xs, {ptr,ptr} %fields) {
  %last = call ptr @pair.cons({ptr,ptr} %fields, ptr null)
  %reversed = call ptr @pair.reverse.into(ptr %xs, ptr null)
  %result = call ptr @pair.reverse.into(ptr %reversed, ptr %last)
  ret ptr %result
}
"
  test is "  %a = call ptr @left(ptr %xs)
  %b = call ptr @left(ptr %ys)
  %first = call i1 @equal(ptr %a, ptr %b)
  br i1 %first, label %second, label %different
second:
  %c = call ptr @r(ptr %xs)
  %d = call ptr @r(ptr %ys)
  %equal = call i1 @equal(ptr %c, ptr %d)"
  pairs is storage concat (count-loop ("@pair.count", "@pair.tail")) concat (entry-comparison ("@pair.entries.equal", "@pair.tail", test))
  pairs concat (row-support "")

list-marker is fn (x : String) -> String
  x
    = "List" then "container"
    = "Empty" then "container"
    = "zip-longest" then "yes"
    = "zip-shortest" then "yes"
    = "zip-exact" then "yes"
    = "unzip" then "yes"
    otherwise ""

pending-list is fn (x : String) -> String
  x
    = "(" then "yes"
    otherwise list-marker x

pair-list-needed is fn (prior : String, x : String) -> String
  prior
    = "yes" then prior
    = "container" then pending-list x
    otherwise list-marker x

pair-list-library is fn (tokens : List String) -> String
  needed is tokens fold "" { state, x } state pair-list-needed x
  needed
    = "yes" then pair-list-support ""
    otherwise ""

optional-product-test is fn (prefix : String) -> String
  prefix concat llvm"define internal i1 @optional.product.equal(ptr %left, ptr %right) {
  %a = icmp eq ptr %left, null
  %b = icmp eq ptr %right, null
  %missing = or i1 %a, %b
  br i1 %missing, label %tags, label %both
tags:
  %same = icmp eq i1 %a, %b
  ret i1 %same
both:
  %x = call ptr @left(ptr %left)
  %y = call ptr @left(ptr %right)
  %i = call ptr @left(ptr %x)
  %j = call ptr @left(ptr %y)
  %m = call i1 @equal(ptr %i, ptr %j)
  %s = call ptr @r(ptr %x)
  %t = call ptr @r(ptr %y)
  %n = call i1 @equal(ptr %s, ptr %t)
  %same.pair = and i1 %m, %n
  ret i1 %same.pair
}
"llvm

optional-comparison is fn (tokens : List String) -> String
  required is tokens fold "" { state, x } state needs-optional-comparison x
  required
    = "yes" then optional-product-test (entry-comparison ("@optional.entries.equal", "@r", "  %x = call ptr @left(ptr %xs)
  %y = call ptr @left(ptr %ys)
  %equal = call i1 @optional.equal(ptr %x, ptr %y, i1 false)"))
    otherwise ""

# TOPAL-COMPILER-LIST-TYPE-CORE-001 and
# TOPAL-COMPILER-LIST-ERROR-CODE-CORE-001 and Comparison use one i32 identity
# and a tail per node. Comparison and display both load a typed head.
nominal-container is fn (x : String) -> String
  spelling is enum-name x
  spelling
    = "ok" then "yes"
    otherwise list-marker x

tag-element is fn (x : String) -> String
  x
    = "Comparison" then "yes"
    = "Type" then "yes"
    = "ErrorCode" then "yes"
    otherwise nominal-container x

needs-tag-list is fn (prior : String, x : String) -> String
  prior
    = "yes" then prior
    = "container" then tag-element x
    otherwise list-marker x

tag-list-library is fn (tokens : List String) -> String
  required is tokens fold "" { state, x } state needs-tag-list x
  make is "define internal ptr @tag.cons(i32 %value, ptr %tail) {
  %node = call ptr @cell(ptr null, ptr %tail)
  store i32 %value, ptr %node, align 8
  ret ptr %node
}
"
  equal is "  %x = load i32, ptr %xs, align 8
  %y = load i32, ptr %ys, align 8
  %equal = icmp eq i32 %x, %y"
  required
    = "yes" then make concat (entry-comparison ("@tag.entries.equal", "@r", equal)) concat (list-display-loop ("@tag.list.text", "load i32, ptr %xs, align 8", "i32"))
    otherwise ""

# TOPAL-COMPILER-RESULT-001. Select the failure path before any
# division. The domain, code and source coordinate are independent
# fields. Zero initialization leaves detail and cause absent.
arithmetic-failures is fn (unused : String) -> String
  source is "@divide.file = " concat (encode "<stdin>")
  zero is "@divide.zero = " concat (encode "0")
  source concat zero concat llvm"%topal.ErrorStorage = type {ptr, i32, i32, ptr, ptr, ptr, i64, i64}
define internal ptr @result.ok(ptr %value) {
  %ok = call ptr @cell(ptr null, ptr %value)
  store i64 0, ptr %ok, align 8
  ret ptr %ok
}
define internal ptr @result.error(ptr %domain, i32 %number, i64 %line, i64 %column) {
  %error = call ptr @reserve(i64 56)
  store %topal.ErrorStorage zeroinitializer, ptr %error, align 8
  store ptr %domain, ptr %error, align 8
  %code = getelementptr %topal.ErrorStorage, ptr %error, i32 0, i32 1
  store i32 %number, ptr %code, align 4
  %file = getelementptr %topal.ErrorStorage, ptr %error, i32 0, i32 5
  store ptr @divide.file, ptr %file, align 8
  %row = getelementptr %topal.ErrorStorage, ptr %error, i32 0, i32 6
  store i64 %line, ptr %row, align 8
  %col = getelementptr %topal.ErrorStorage, ptr %error, i32 0, i32 7
  store i64 %column, ptr %col, align 8
  %bad = call ptr @cell(ptr null, ptr %error)
  store i64 1, ptr %bad, align 8
  ret ptr %bad
}
"llvm

quotient-runtime is fn (unused : String) -> String
  domain is "@divide.domain = " concat (encode "root./(Rational,Rational)")
  domain concat llvm"define internal ptr @ratio.divide(ptr %left, ptr %right, i64 %line, i64 %column) {
  %c = call ptr @left(ptr %right)
  %zero = call i1 @equal(ptr %c, ptr @divide.zero)
  br i1 %zero, label %failure, label %success
failure:
  %bad = call ptr @result.error(ptr @divide.domain, i32 2, i64 %line, i64 %column)
  ret ptr %bad
success:
  %a = call ptr @left(ptr %left)
  %b = call ptr @r(ptr %left)
  %d = call ptr @r(ptr %right)
  %n = call ptr @f..int.multiply(ptr %a, ptr %d)
  %den = call ptr @f..int.multiply(ptr %b, ptr %c)
  %ratio = call ptr @ratio.new(ptr %n, ptr %den)
  %ok = call ptr @result.ok(ptr %ratio)
  ret ptr %ok
}
"llvm

# TOPAL-NUM-RATIONAL-CONSTRUCT-DYNAMIC-001. A directionless
# zero denominator has two distinct outcomes. Never pass it to
# normalization, even in the zero numerator case.
construction-runtime is fn (unused : String) -> String
  domain is "@construct.domain = " concat (encode "root.Rational(Int,Int)")
  domain concat llvm"define internal ptr @ratio.make(ptr %n, ptr %d, i64 %line, i64 %column) {
  %zero = call i1 @equal(ptr %d, ptr @divide.zero)
  br i1 %zero, label %failure, label %success
failure:
  %indeterminate = call i1 @equal(ptr %n, ptr @divide.zero)
  %code = select i1 %indeterminate, i32 3, i32 2
  %bad = call ptr @result.error(ptr @construct.domain, i32 %code, i64 %line, i64 %column)
  ret ptr %bad
success:
  %ratio = call ptr @ratio.new(ptr %n, ptr %d)
  %ok = call ptr @result.ok(ptr %ratio)
  ret ptr %ok
}
"llvm

# TOPAL-NUM-RAT-NEG-POW-001. Test the sign separately from
# exponentiation, which uses the arbitrary-precision magnitude.
power-runtime is fn (unused : String) -> String
  domain is "@power.domain = " concat (encode "root.^(Rational,Int)")
  minus is "@power.minus = " concat (encode "-")
  domain concat minus concat llvm"define internal ptr @ratio.power(ptr %base, ptr %e, i64 %line, i64 %column) {
  %n = call ptr @left(ptr %base)
  %d = call ptr @r(ptr %base)
  %sign = call ptr @f..int.polarity(ptr %e)
  %inverse = call i1 @equal(ptr %sign, ptr @power.minus)
  %zero = call i1 @equal(ptr %n, ptr @divide.zero)
  %invalid = and i1 %zero, %inverse
  br i1 %invalid, label %failure, label %success
failure:
  %bad = call ptr @result.error(ptr @power.domain, i32 2, i64 %line, i64 %column)
  ret ptr %bad
success:
  %a = select i1 %inverse, ptr %d, ptr %n
  %b = select i1 %inverse, ptr %n, ptr %d
  %x = call ptr @f..int.power(ptr %a, ptr %e)
  %y = call ptr @f..int.power(ptr %b, ptr %e)
  %ratio = call ptr @ratio.new(ptr %x, ptr %y)
  %ok = call ptr @result.ok(ptr %ratio)
  ret ptr %ok
}
"llvm

validation-runtime is fn (unused : String) -> String
  integer is "@validate.int = " concat (encode "root.Int(Rational)")
  natural is "@validate.nat = " concat (encode "root.Nat(Int)")
  one is "@validate.one = " concat (encode "1")
  minus is "@validate.minus = " concat (encode "-")
  integer concat natural concat one concat minus concat llvm"define internal ptr @validate.i(ptr %q, i64 %line, i64 %column) {
  %d = call ptr @r(ptr %q)
  %exact = call i1 @equal(ptr %d, ptr @validate.one)
  br i1 %exact, label %success, label %failure
failure:
  %bad = call ptr @result.error(ptr @validate.int, i32 1, i64 %line, i64 %column)
  ret ptr %bad
success:
  %n = call ptr @left(ptr %q)
  %ok = call ptr @result.ok(ptr %n)
  ret ptr %ok
}
define internal ptr @validate.n(ptr %n, i64 %line, i64 %column) {
  %sign = call ptr @f..int.polarity(ptr %n)
  %negative = call i1 @equal(ptr %sign, ptr @validate.minus)
  br i1 %negative, label %failure, label %success
failure:
  %bad = call ptr @result.error(ptr @validate.nat, i32 0, i64 %line, i64 %column)
  ret ptr %bad
success:
  %ok = call ptr @result.ok(ptr %n)
  ret ptr %ok
}
"llvm

modulo-runtime is fn (unused : String) -> String
  modulo is "@modulo.domain = " concat (encode "root.%(Int,Int)")
  pair is "@quotient.domain = " concat (encode "root./%(Int,Int)")
  modulo concat pair concat llvm"define internal ptr @try.modulo(ptr %left, ptr %right, i64 %line, i64 %column) {
  %zero = call i1 @equal(ptr %right, ptr @divide.zero)
  br i1 %zero, label %failure, label %success
failure:
  %bad = call ptr @result.error(ptr @modulo.domain, i32 2, i64 %line, i64 %column)
  ret ptr %bad
success:
  %remainder = call ptr @f..int.modulo(ptr %left, ptr %right)
  %ok = call ptr @result.ok(ptr %remainder)
  ret ptr %ok
}
define internal ptr @try.quotient-modulo(ptr %left, ptr %right, i64 %line, i64 %column) {
  %zero = call i1 @equal(ptr %right, ptr @divide.zero)
  br i1 %zero, label %failure, label %success
failure:
  %bad = call ptr @result.error(ptr @quotient.domain, i32 2, i64 %line, i64 %column)
  ret ptr %bad
success:
  %qr = call fastcc {ptr,ptr} @f..int.quotient-modulo(ptr %left, ptr %right)
  %pair = call ptr @reserve(i64 16)
  store {ptr,ptr} %qr, ptr %pair, align 8
  %ok = call ptr @result.ok(ptr %pair)
  ret ptr %ok
}
"llvm

# TOPAL-COMPILER-ERROR-OPTIONAL-FIELDS-001. Slots 2 and 3 hold
# nullable detail and cause. Slot 4 proves the presence of the source
# descriptor. Convert only present coordinates to canonical Int digits.
provenance-runtime is fn (unused : String) -> String
  llvm"define internal ptr @error.optional(ptr %error, i64 %index) {
  %slot = getelementptr ptr, ptr %error, i64 %index
  %value = load ptr, ptr %slot, align 8
  %absent = icmp eq ptr %value, null
  br i1 %absent, label %none, label %some
none:
  ret ptr null
some:
  %option = call ptr @cons(ptr %value, ptr null)
  ret ptr %option
}
define internal ptr @error.detail(ptr %error) {
  %value = call ptr @error.optional(ptr %error, i64 2)
  ret ptr %value
}
define internal ptr @error.cause(ptr %error) {
  %value = call ptr @error.optional(ptr %error, i64 3)
  ret ptr %value
}
define internal ptr @error.source(ptr %error) {
  %file.slot = getelementptr ptr, ptr %error, i64 4
  %file = load ptr, ptr %file.slot, align 8
  %absent = icmp eq ptr %file, null
  br i1 %absent, label %none, label %some
none:
  ret ptr null
some:
  %line.slot = getelementptr ptr, ptr %error, i64 5
  %column.slot = getelementptr ptr, ptr %error, i64 6
  %line = load i64, ptr %line.slot, align 8
  %column = load i64, ptr %column.slot, align 8
  %row = call ptr @decimal(i64 %line)
  %col = call ptr @decimal(i64 %column)
  %source = call ptr @cons(ptr %row, ptr %col)
  %option = call ptr @cons(ptr %source, ptr null)
  ret ptr %option
}
"llvm

arithmetic-site is fn (needed : List String, token : String) -> List String
  token
    = "Result" then needed prepend "yes" prepend (key-for "/provenance")
    = "Error" then needed prepend "yes" prepend (key-for "/provenance")
    = "/modulo" then needed prepend "yes" prepend (key-for token)
    = "/check" then needed prepend "yes" prepend (key-for "/check")
    = "/narrow" then needed prepend "yes" prepend (key-for "/check")
    = "/site" then needed prepend "yes" prepend (key-for token)
    = "/make" then needed prepend "yes" prepend (key-for token)
    = "/power" then needed prepend "yes" prepend (key-for token)
    = "/product" then needed prepend "yes" prepend (key-for token)
    = "/validate" then needed prepend "yes" prepend (key-for token)
    = "/prove" then needed prepend "yes" prepend (key-for token)
    otherwise needed

# Confirm the distinguished operand before checking the other
# factor. A zero selects a located indeterminate Error. Only a
# successful product can form a denominator-one Rational.
product-runtime is fn ((suffix : String, domain : String, wrap : String, payload : String)) -> String
  label is "@multiply." concat suffix
  declaration is label concat " = " concat (encode domain)
  declaration concat "define internal ptr @try.multiply." concat suffix concat "(ptr %a, ptr %b, i64 %line, i64 %column) {
  %x = call ptr @f..int.infinite(ptr %a)
  %y = call ptr @f..int.infinite(ptr %b)
  %first = icmp ne ptr %x, null
  %last = icmp ne ptr %y, null
  %valid = or i1 %first, %last
  br i1 %valid, label %test, label %invalid
invalid:
  call void @corrupt()
  unreachable
test:
  %factor = select i1 %first, ptr %b, ptr %a
  %zero = call i1 @equal(ptr %factor, ptr @divide.zero)
  br i1 %zero, label %failure, label %success
failure:
  %bad = call ptr @result.error(ptr " concat label concat ", i32 3, i64 %line, i64 %column)
  ret ptr %bad
success:
  %n = call ptr @f..int.multiply(ptr %a, ptr %b)
" concat wrap concat "  %ok = call ptr @result.ok(ptr " concat payload concat ")
  ret ptr %ok
}
"

include-products is fn (needed : String) -> String
  wrap is "  %q = call ptr @cons(ptr %n, ptr @ratio.one)
"
  needed
    = "yes" then (product-runtime ("y", "root.*(Int,Int)", "", "%n")) concat (product-runtime ("v", "root.*(Rational,Rational)", wrap, "%q"))
    otherwise ""

include-construction is fn (needed : String) -> String
  needed
    = "yes" then construction-runtime ""
    otherwise ""

include-division is fn (needed : String) -> String
  needed
    = "yes" then quotient-runtime ""
    otherwise ""

include-power is fn (needed : String) -> String
  needed
    = "yes" then power-runtime ""
    otherwise ""

include-validation is fn (needed : String) -> String
  needed
    = "yes" then validation-runtime ""
    otherwise ""

include-modulo is fn (needed : String) -> String
  needed
    = "yes" then modulo-runtime ""
    otherwise ""

include-provenance is fn (needed : String) -> String
  needed
    = "yes" then (provenance-runtime "") concat llvm"define internal i1 @result.row.equal(ptr %left, ptr %right) {
  %a = load i64, ptr %left, align 8
  %b = load i64, ptr %right, align 8
  %tag = or i64 %a, %b
  %both = icmp eq i64 %tag, 0
  br i1 %both, label %success, label %failure
failure:
  ret i1 false
success:
  %x = call ptr @r(ptr %left)
  %y = call ptr @r(ptr %right)
  %i = call ptr @left(ptr %x)
  %j = call ptr @left(ptr %y)
  %m = call i1 @equal(ptr %i, ptr %j)
  %s = call ptr @r(ptr %x)
  %t = call ptr @r(ptr %y)
  %n = call i1 @equal(ptr %s, ptr %t)
  %same = and i1 %m, %n
  ret i1 %same
}
"llvm
    otherwise ""

nominal-validation is fn (needed : String) -> String
  needed
    = "yes" then llvm"define internal ptr @number.validate(ptr %v, ptr %lo, ptr %hi, ptr %domain, i64 %line, i64 %column) {
  %below = call ptr @f..int.less(ptr %v, ptr %lo)
  %above = call ptr @f..int.less(ptr %hi, ptr %v)
  %a = icmp ne ptr %below, null
  %b = icmp ne ptr %above, null
  %outside = or i1 %a, %b
  br i1 %outside, label %failure, label %success
failure:
  %bad = call ptr @result.error(ptr %domain, i32 0, i64 %line, i64 %column)
  ret ptr %bad
success:
  %ok = call ptr @result.ok(ptr %v)
  ret ptr %ok
}
"llvm
    otherwise ""

# A successful constraint carries the unchanged operand. The
# predicate and its exact domain are fixed at the call site.
constraint-validation is fn (needed : String) -> String
  needed
    = "yes" then llvm"define internal ptr @constraint.validate(ptr %v, ptr %test, ptr %domain, i64 %line, i64 %column) {
  %accepted = icmp ne ptr %test, null
  br i1 %accepted, label %success, label %failure
failure:
  %bad = call ptr @result.error(ptr %domain, i32 0, i64 %line, i64 %column)
  ret ptr %bad
success:
  %ok = call ptr @result.ok(ptr %v)
  ret ptr %ok
}
"llvm
    otherwise ""

decimal-marker is fn (ch : String) -> String
  ch
    = "." then "fraction"
    = "e" then "fraction"
    = "E" then "fraction"
    = "_" then "decimal"
    otherwise fold-check (decimal-digit ch, "ok", "decimal")

first-marker is fn (ch : String) -> String
  ch
    = "-" then "sign"
    otherwise fold-check (decimal-digit ch, "ok", "decimal")

# A hexadecimal digit E, a name or quoted text does not select
# the fraction library. Only inspect decimal prefixes.
fraction-marker is fn (phase : String, ch : String) -> String
  phase
    = "start" then first-marker ch
    = "sign" then fold-check (decimal-digit ch, "ok", "decimal")
    = "decimal" then decimal-marker ch
    otherwise phase

decimal-library is fn (needed : String, token : String) -> String
  tag is (unicode-scalar-characters token) fold "start" { state, ch } state fraction-marker ("" concat ch)
  tag
    = "fraction" then tag
    otherwise needed

numeric-library is fn (needed : String, token : String) -> String
  token
    = "ModInt" then "division"
    = "ModNat" then "division"
    = "/power" then "fraction"
    = "/prove" then "fraction"
    = "/product" then "fraction"
    = "/check" then "fraction"
    = "/narrow" then "fraction"
    = q"""q then needed concat "-quoted"
    = "Rational" then needed concat "-type"
    = "Result" then needed concat "-domain"
    = "Optional" then needed concat "-domain"
    = "None" then needed concat "-domain"
    = ":" then needed concat "-domain"
    = "->" then needed concat "-domain"
    = "one" then needed concat "-domain"
    = "zero" then needed concat "-domain"
    = "/" then "fraction"
    otherwise needed decimal-library token

number-library is fn (needed : String, token : String) -> String
  needed
    = "division" then needed numeric-library token
    otherwise (needed needs-integers token) numeric-library token

# The name of a type in an introspection query needs no runtime.
# Look for a constructor operand or a domain in a type position.
named-use is fn (needed : String, token : String) -> String
  valid is id-name token
  valid
    = "ok" then "fraction"
    otherwise needed number-library token

number-use is fn ((needed : String, token : String, number : String)) -> String
  number
    = "" then needed named-use token
    otherwise "fraction"

constructor-library is fn (needed : String, token : String) -> String
  number is integer-value token
  token
    = "lang" then needed
    = "(" then "fraction"
    otherwise number-use (needed, token, number)

domain-library is fn (needed : String, token : String) -> String
  token
    = "List" then needed concat "-domain"
    = "(" then needed concat "-domain"
    = "Rational" then "fraction"
    otherwise needed number-library token

arithmetic-library is fn (needed : String, token : String) -> String
  needed
    = "fraction" then needed
    = "no-quoted" then "no"
    = "yes-quoted" then "yes"
    = "division-quoted" then "division"
    = "no-type" then "no" constructor-library token
    = "yes-type" then "yes" constructor-library token
    = "division-type" then "division" constructor-library token
    = "no-domain" then "no" domain-library token
    = "yes-domain" then "yes" domain-library token
    = "division-domain" then "division" domain-library token
    otherwise needed number-library token

# TOPAL-COMPILER-RANGE-001. A range retains both original bounds.
# Each bound pairs an endpoint with its inclusive Boolean. Pass the
# exact comparator directly so Int endpoints stay Int.
range-runtime is fn (prefix : String) -> String
  a is prefix concat "@range.closed = " concat (encode " ..= ") concat "@range.open = " concat (encode " <.. ")
  b is a concat "@range.first = " concat (encode " .. ") concat "@range.last = " concat (encode " <..= ")
  b concat llvm"define internal ptr @range.make(ptr %lo, ptr %hi, ptr %l, ptr %r) {
  %a = call ptr @cons(ptr %lo, ptr %l)
  %b = call ptr @cons(ptr %hi, ptr %r)
  %value = call ptr @cons(ptr %a, ptr %b)
  ret ptr %value
}
define internal i32 @range.compare(ptr %x, ptr %y) {
  %a = call ptr @left(ptr %x)
  %b = call ptr @r(ptr %x)
  %c = call ptr @left(ptr %y)
  %d = call ptr @r(ptr %y)
  %ad = call ptr @f..int.multiply(ptr %a, ptr %d)
  %bc = call ptr @f..int.multiply(ptr %b, ptr %c)
  %sign = call i32 @f..int.compare(ptr %ad, ptr %bc)
  ret i32 %sign
}
; Less, Equal and Greater have the Comparison ordinals 0, 1 and 2.
define internal i1 @range.accept(ptr %bound, ptr %value, i32 %wanted, ptr %cmp) {
  %endpoint = call ptr @left(ptr %bound)
  %flag = call ptr @r(ptr %bound)
  %order = call i32 %cmp(ptr %endpoint, ptr %value)
  %strict = icmp eq i32 %order, %wanted
  %same = icmp eq i32 %order, 1
  %closed = icmp ne ptr %flag, null
  %included = and i1 %same, %closed
  %test = or i1 %strict, %included
  ret i1 %test
}
define internal ptr @range.contains(ptr %interval, ptr %value, ptr %cmp) {
  %lo = call ptr @left(ptr %interval)
  %hi = call ptr @r(ptr %interval)
  %a = call i1 @range.accept(ptr %lo, ptr %value, i32 0, ptr %cmp)
  %b = call i1 @range.accept(ptr %hi, ptr %value, i32 2, ptr %cmp)
  %both = and i1 %a, %b
  %result = select i1 %both, ptr @truth, ptr null
  ret ptr %result
}
define internal ptr @range.empty(ptr %interval, ptr %cmp) {
  %lo = call ptr @left(ptr %interval)
  %hi = call ptr @r(ptr %interval)
  %l = call ptr @left(ptr %lo)
  %r = call ptr @left(ptr %hi)
  %a = call i1 @range.accept(ptr %lo, ptr %r, i32 0, ptr %cmp)
  %b = call i1 @range.accept(ptr %hi, ptr %l, i32 2, ptr %cmp)
  %both = and i1 %a, %b
  %result = select i1 %both, ptr null, ptr @truth
  ret ptr %result
}
; On a tie, choose the excluded endpoint when either side is open.
define internal ptr @range.tighter(ptr %a, ptr %b, i32 %wanted, ptr %cmp) {
  %value = call ptr @left(ptr %a)
  %use.a = call i1 @range.accept(ptr %b, ptr %value, i32 %wanted, ptr %cmp)
  %result = select i1 %use.a, ptr %a, ptr %b
  ret ptr %result
}
define internal ptr @range.meet(ptr %x, ptr %y, ptr %cmp) {
  %xl = call ptr @left(ptr %x)
  %xr = call ptr @r(ptr %x)
  %yl = call ptr @left(ptr %y)
  %yr = call ptr @r(ptr %y)
  %a = call ptr @range.tighter(ptr %xl, ptr %yl, i32 0, ptr %cmp)
  %b = call ptr @range.tighter(ptr %xr, ptr %yr, i32 2, ptr %cmp)
  %result = call ptr @cons(ptr %a, ptr %b)
  ret ptr %result
}
define internal ptr @range.text(ptr %interval, ptr %show) {
  %lo = call ptr @left(ptr %interval)
  %hi = call ptr @r(ptr %interval)
  %l = call ptr @left(ptr %lo)
  %r = call ptr @left(ptr %hi)
  %a = call ptr @r(ptr %lo)
  %b = call ptr @r(ptr %hi)
  %first = icmp ne ptr %a, null
  %last = icmp ne ptr %b, null
  %closed = select i1 %last, ptr @range.closed, ptr @range.first
  %open = select i1 %last, ptr @range.last, ptr @range.open
  %sep = select i1 %first, ptr %closed, ptr %open
  %x = call ptr %show(ptr %l)
  %y = call ptr %show(ptr %r)
  %start = call ptr @join(ptr %x, ptr %sep)
  %result = call ptr @join(ptr %start, ptr %y)
  ret ptr %result
}
"llvm

range-use is fn (prior : String, x : String) -> String
  x
    = "Range" then "yes"
    = "..=" then "yes"
    = ".." then "yes"
    = "<.." then "yes"
    = "<..=" then "yes"
    otherwise prior

# TOPAL-COMPILER-RANGE-SELECTION-001. Read only the original
# List during selection. The private reverse builder restores the
# chosen entries in order without changing a retained input.
range-list-library is fn (prefix : String) -> String
  prefix concat llvm"define internal ptr @range.select(ptr %values, ptr %interval, i1 %by.index) {
entry:
  br label %walk
walk:
  %xs = phi ptr [%values, %entry], [%rest, %advance]
  %out = phi ptr [null, %entry], [%kept, %advance]
  %i = phi i64 [0, %entry], [%next, %advance]
  %end = icmp eq ptr %xs, null
  br i1 %end, label %done, label %read
read:
  %value = call ptr @left(ptr %xs)
  br i1 %by.index, label %position, label %advance
position:
  %index = call ptr @decimal(i64 %i)
  br label %advance
advance:
  %key = phi ptr [%index, %position], [%value, %read]
  %match = call ptr @range.contains(ptr %interval, ptr %key, ptr @f..int.compare)
  %kept = call ptr @retain.if(ptr %match, ptr %value, ptr %out)
  %rest = call ptr @r(ptr %xs)
  %next = add i64 %i, 1
  br label %walk
done:
  %ordered = call ptr @reverse.into(ptr %out, ptr null)
  ret ptr %ordered
}
"llvm

selection-runtime is fn ((mode : String, prefix : String)) -> String
  mode
    = "yes" then range-list-library prefix
    otherwise prefix

needs-selection is fn (prior : String, x : String) -> String
  x
    = "select-index" then "yes"
    = "select" then "yes"
    otherwise prior

range-library is fn (tokens : List String) -> String
  mode is tokens fold "" { state, x } state needs-selection x
  selection-runtime (mode, range-runtime (selected-library "fraction"))

range-support is fn ((tokens : List String, numbers : String)) -> String
  needed is tokens fold "" { state, x } state range-use x
  needed
    = "yes" then range-library tokens
    otherwise required-library (numbers, "int")

# Instantiate a finite chain of direct equality and display routines.
# The same immutable node layout applies at every numeric List depth.
level-library is fn ((prior : String, depth : String, code : String)) -> String
  name is "@levels." concat depth
  nested is "  %item.value = call ptr @left(ptr %xs)
  %text = call ptr " concat prior concat ".text(ptr %item.value)"
  eq is name concat ".equal"
  render is name concat ".text"
  prior
    = "" then code concat (ratio-entries (eq, "@equal")) concat (display-loop (render, "", "@r", "  %text = call ptr @left(ptr %xs)"))
    otherwise code concat (ratio-entries (eq, prior concat ".equal")) concat (display-loop (render, "", "@r", nested))

prior-library is fn (depth : String) -> String
  depth
    = "" then ""
    otherwise "@levels." concat depth

level-step is fn ((depth : String, seen : List String, code : String), x : String) -> (String, List String, String)
  prior is prior-library depth
  next is depth concat "v"
  made is find-name (seen, next)
  made
    = "" then (next, seen prepend "yes" prepend (key-for next), level-library (prior, next, code))
    otherwise (next, seen, code)

level-token is fn ((depth : String, seen : List String, code : String), x : String) -> (String, List String, String)
  x
    = "List" then (depth, seen, code) level-step x
    otherwise ("", seen, code)

level-end is fn ((depth : String, seen : List String, code : String)) -> String
  code

nested-token is fn (status : String, x : String) -> String
  x
    = "List" then status concat "v"
    otherwise ""

nested-use is fn (status : String, x : String) -> String
  status
    = "vv" then status
    otherwise status nested-token x

nested-library is fn (tokens : List String) -> String
  needed is tokens fold "" { state, x } state nested-use x
  needed
    = "vv" then level-end (tokens fold ("", Empty String, "") { state, x } state level-token x)
    otherwise ""

# TOPAL-COMPILER-FUNDAMENTAL-CONTAINERS-001. A header holds the
# exact count and the ordered items or the fresh key/value list.
# Construction never changes the source. Only fresh cells may be
# updated, before the header becomes reachable by its caller.
collection-runtime is fn (empty : String) -> String
  llvm"define internal ptr @collection.find(ptr %list, ptr %key) {
entry:
  br label %walk
walk:
  %current = phi ptr [%list, %entry], [%tail, %advance]
  %end = icmp eq ptr %current, null
  br i1 %end, label %absent, label %item
item:
  %pair = call ptr @left(ptr %current)
  %first = call ptr @left(ptr %pair)
  %same = call i1 @equal(ptr %first, ptr %key)
  br i1 %same, label %found, label %advance
advance:
  %tail = call ptr @r(ptr %current)
  br label %walk
found:
  ret ptr %pair
absent:
  ret ptr null
}

define internal ptr @collection.make(ptr %source, i8 %kind) {
entry:
  %array = icmp eq i8 %kind, 0
  br i1 %array, label %indexed, label %build
indexed:
  %length = call ptr @entry.count(ptr %source)
  %result = call ptr @cons(ptr %length, ptr %source)
  ret ptr %result
build:
  %bag = icmp eq i8 %kind, 2
  %map = icmp uge i8 %kind, 3
  %last = icmp eq i8 %kind, 4
  %stride = select i1 %map, i64 2, i64 1
  %one = call ptr @decimal(i64 1)
  br label %walk
walk:
  %current = phi ptr [%source, %build], [%tail, %advance]
  %items = phi ptr [null, %build], [%next, %advance]
  %total = phi i64 [0, %build], [%count, %advance]
  %end = icmp eq ptr %current, null
  br i1 %end, label %done, label %item
item:
  %key = call ptr @left(ptr %current)
  %second = call ptr @r(ptr %current)
  %value = select i1 %map, ptr %second, ptr %one
  %prior = call ptr @collection.find(ptr %items, ptr %key)
  %new = icmp eq ptr %prior, null
  br i1 %new, label %insert, label %existing
insert:
  %fresh = call ptr @cell(ptr %key, ptr %value)
  %node = call ptr @cell(ptr %fresh, ptr %items)
  br label %advance
existing:
  %replace = or i1 %last, %bag
  br i1 %replace, label %update, label %advance
update:
  %slot = getelementptr ptr, ptr %prior, i64 1
  br i1 %bag, label %occurrence, label %overwrite
occurrence:
  %old = load ptr, ptr %slot, align 8
  %more = call ptr @f..int.add(ptr %old, ptr %one)
  br label %overwrite
overwrite:
  %replacement = phi ptr [%value, %update], [%more, %occurrence]
  store ptr %replacement, ptr %slot, align 8
  br label %advance
advance:
  %next = phi ptr [%node, %insert], [%items, %existing], [%items, %overwrite]
  %add = or i1 %new, %bag
  %step = zext i1 %add to i64
  %count = add i64 %total, %step
  %link = getelementptr ptr, ptr %current, i64 %stride
  %tail = load ptr, ptr %link, align 8
  br label %walk
done:
  %ordered = call ptr @reverse.into(ptr %items, ptr null)
  %size = call ptr @decimal(i64 %total)
  %header = call ptr @cons(ptr %size, ptr %ordered)
  ret ptr %header
}

define internal ptr @collection.at(ptr %header, ptr %index) {
entry:
  %list = call ptr @r(ptr %header)
  br label %walk
walk:
  %current = phi ptr [%list, %entry], [%tail, %advance]
  %position = phi i64 [0, %entry], [%next, %advance]
  %end = icmp eq ptr %current, null
  br i1 %end, label %done, label %item
item:
  %i = call ptr @decimal(i64 %position)
  %same = call i1 @equal(ptr %index, ptr %i)
  br i1 %same, label %done, label %advance
advance:
  %tail = call ptr @r(ptr %current)
  %next = add i64 %position, 1
  br label %walk
done:
  ret ptr %current
}

define internal ptr @collection.lookup(ptr %header, ptr %key, i8 %kind) {
entry:
  %items = call ptr @r(ptr %header)
  %match = call ptr @collection.find(ptr %items, ptr %key)
  %missing = icmp eq ptr %match, null
  %bag = icmp eq i8 %kind, 2
  br i1 %missing, label %absent, label %found
absent:
  %zero = call ptr @decimal(i64 0)
  %default = select i1 %bag, ptr %zero, ptr null
  ret ptr %default
found:
  %value = call ptr @r(ptr %match)
  %set = icmp eq i8 %kind, 1
  %map = icmp eq i8 %kind, 3
  br i1 %map, label %present, label %direct
present:
  %option = call ptr @cons(ptr %value, ptr null)
  ret ptr %option
direct:
  %result = select i1 %set, ptr @truth, ptr %value
  ret ptr %result
}
"llvm

collection-use is fn (status : String, x : String) -> String
  x
    = "Array" then "yes"
    = "collect-map" then "yes"
    = "collect-bag" then "yes"
    = "collect-set" then "yes"
    otherwise status

collection-library is fn (tokens : List String) -> String
  needed is tokens fold "" { state, x } state collection-use x
  needed
    = "yes" then collection-runtime ""
    otherwise ""

# TOPAL-COMPILER-LIST-SEQUENCE-001. Checked offsets are bounded
# by the length of a concrete List and fit the native cursor. Link
# only fresh nodes through the private next slot. The untouched tail
# remains available both to the source and to the constructed List.
segment-runtime is fn (empty : String) -> String
  llvm"define internal {ptr,ptr} @segment(ptr %list, i64 %start, i64 %stop, ptr %extra, i1 %split) {
entry:
  %first = alloca ptr
  br label %walk
walk:
  %i = phi i64 [0, %entry], [%next, %step]
  %xs = phi ptr [%list, %entry], [%tail, %step]
  %link = phi ptr [%first, %entry], [%slot, %step]
  %done = icmp eq i64 %i, %stop
  br i1 %done, label %finish, label %test
test:
  %keep = icmp ult i64 %i, %start
  br i1 %keep, label %copy, label %step
copy:
  %head = call ptr @left(ptr %xs)
  %node = call ptr @cell(ptr %head, ptr null)
  store ptr %node, ptr %link
  %end = getelementptr ptr, ptr %node, i64 1
  br label %step
step:
  %slot = phi ptr [%link, %test], [%end, %copy]
  %tail = call ptr @r(ptr %xs)
  %next = add i64 %i, 1
  br label %walk
finish:
  %suffix = select i1 %split, ptr null, ptr %xs
  %added = call ptr @list.concat(ptr %extra, ptr %suffix)
  store ptr %added, ptr %link
  %prefix = load ptr, ptr %first
  %left = insertvalue {ptr,ptr} poison, ptr %prefix, 0
  %parts = insertvalue {ptr,ptr} %left, ptr %xs, 1
  ret {ptr,ptr} %parts
}

define internal ptr @join.items(ptr %source) {
entry:
  br label %walk
walk:
  %xs = phi ptr [%source, %entry], [%tail, %step]
  %text = phi ptr [@empty, %entry], [%more, %step]
  %done = icmp eq ptr %xs, null
  br i1 %done, label %finish, label %step
step:
  %head = call ptr @left(ptr %xs)
  %more = call ptr @join(ptr %text, ptr %head)
  %tail = call ptr @r(ptr %xs)
  br label %walk
finish:
  ret ptr %text
}
"llvm

# In a zip, defaults are used only by the longest policy. A
# missing pair under the exact policy is a runtime Result error.
zip-runtime is fn (empty : String) -> String
  llvm"define internal {ptr,ptr} @zip.item(ptr %xs, ptr %default) {
  %missing = icmp eq ptr %xs, null
  br i1 %missing, label %pad, label %entry.item
pad:
  %only = insertvalue {ptr,ptr} zeroinitializer, ptr %default, 0
  ret {ptr,ptr} %only
entry.item:
  %item = load {ptr,ptr}, ptr %xs
  ret {ptr,ptr} %item
}

define internal ptr @zip(ptr %left, ptr %right, ptr %a, ptr %b, i8 %policy, i64 %line, i64 %column) {
entry:
  %long = icmp eq i8 %policy, 2
  %exact = icmp eq i8 %policy, 1
  %first = alloca ptr
  br label %walk
walk:
  %xs = phi ptr [%left, %entry], [%xt, %pair]
  %ys = phi ptr [%right, %entry], [%yt, %pair]
  %link = phi ptr [%first, %entry], [%next, %pair]
  %ex = icmp eq ptr %xs, null
  %ey = icmp eq ptr %ys, null
  %both = and i1 %ex, %ey
  %either = or i1 %ex, %ey
  %done = select i1 %long, i1 %both, i1 %either
  br i1 %done, label %finish, label %pair
pair:
  %x = call {ptr,ptr} @zip.item(ptr %xs, ptr %a)
  %y = call {ptr,ptr} @zip.item(ptr %ys, ptr %b)
  %u = extractvalue {ptr,ptr} %x, 0
  %v = extractvalue {ptr,ptr} %y, 0
  %xt = extractvalue {ptr,ptr} %x, 1
  %yt = extractvalue {ptr,ptr} %y, 1
  %p = insertvalue {ptr,ptr} poison, ptr %u, 0
  %q = insertvalue {ptr,ptr} %p, ptr %v, 1
  %node = call ptr @pair.cons({ptr,ptr} %q, ptr null)
  store ptr %node, ptr %link
  %next = getelementptr ptr, ptr %node, i64 2
  br label %walk
finish:
  store ptr null, ptr %link
  %value = load ptr, ptr %first
  br i1 %exact, label %result, label %ordinary
ordinary:
  ret ptr %value
result:
  br i1 %both, label %success, label %error
success:
  %wrapped = call ptr @result.ok(ptr %value)
  ret ptr %wrapped
error:
  %problem = call ptr @result.error(ptr @zip.domain, i32 0, i64 %line, i64 %column)
  ret ptr %problem
}

define internal {ptr,ptr} @unzip(ptr %source) {
entry:
  %first = alloca ptr
  %second = alloca ptr
  br label %walk
walk:
  %xs = phi ptr [%source, %entry], [%tail, %step]
  %l = phi ptr [%first, %entry], [%al, %step]
  %r = phi ptr [%second, %entry], [%bl, %step]
  %done = icmp eq ptr %xs, null
  br i1 %done, label %finish, label %step
step:
  %x = call ptr @left(ptr %xs)
  %y = call ptr @r(ptr %xs)
  %a = call ptr @cell(ptr %x, ptr null)
  %b = call ptr @cell(ptr %y, ptr null)
  store ptr %a, ptr %l
  store ptr %b, ptr %r
  %al = getelementptr ptr, ptr %a, i64 1
  %bl = getelementptr ptr, ptr %b, i64 1
  %tail = call ptr @pair.tail(ptr %xs)
  br label %walk
finish:
  store ptr null, ptr %l
  store ptr null, ptr %r
  %left = load ptr, ptr %first
  %right = load ptr, ptr %second
  %p = insertvalue {ptr,ptr} poison, ptr %left, 0
  %q = insertvalue {ptr,ptr} %p, ptr %right, 1
  ret {ptr,ptr} %q
}
"llvm concat "@zip.domain = " concat (encode "root.zip-exact(List,List)")

sequence-present is fn ((status : String, op : String)) -> String
  op
    = "" then status
    otherwise "yes"

sequence-use is fn (status : String, x : String) -> String
  op is sequence-name x
  x
    = "collect" then "yes"
    = "entries" then "yes"
    otherwise sequence-present (status, op)

zip-use is fn (status : String, x : String) -> String
  x
    = "unzip" then "yes"
    otherwise sequence-present (status, zip-policy x)

sequence-library is fn (tokens : List String) -> String
  needed is tokens fold "" { state, x } state sequence-use x
  needed
    = "yes" then (segment-runtime "") concat (entries-runtime "")
    otherwise ""

zip-library is fn (tokens : List String) -> String
  needed is tokens fold "" { state, x } state zip-use x
  needed
    = "yes" then zip-runtime ""
    otherwise ""

arithmetic-results is fn (tokens : List String) -> String
  sites is tokens fold (Empty String) { state, x } state arithmetic-site x
  division is include-division (find-name (sites, "/site"))
  make is include-construction (find-name (sites, "/make"))
  power is include-power (find-name (sites, "/power"))
  checks is include-validation (find-name (sites, "/check"))
  modulo is include-modulo (find-name (sites, "/modulo"))
  fields is include-provenance (find-name (sites, "/provenance"))
  products is include-products (find-name (sites, "/product"))
  validations is nominal-validation (find-name (sites, "/validate"))
  evidence is constraint-validation (find-name (sites, "/prove"))
  code is division concat make concat power concat checks concat modulo concat products concat validations concat evidence concat (zip-library tokens)
  code
    = "" then fields
    otherwise fields concat (arithmetic-failures "") concat code

with-libraries is fn ((tokens : List String, arithmetic : String, search : String, removal : String)) -> String
  valid is usable (arithmetic, usable (search, usable (removal, "ok")))
  valid
    = "ok" then arithmetic concat search concat removal concat (optional-comparison tokens) concat (tag-list-library tokens) concat (pair-list-library tokens) concat (arithmetic-results tokens)
    otherwise ""

program-support is fn (tokens : List String) -> String
  numbers is tokens fold "no" { state, x } state arithmetic-library x
  queries is tokens fold "no" { state, x } state needs-search x
  changes is tokens fold "no" { state, x } state needs-removal x
  support is with-libraries (tokens, range-support (tokens, numbers), required-library (queries, "search"), required-library (changes, "removal"))
  support
    = "" then ""
    otherwise support concat (nested-library tokens) concat (collection-library tokens) concat (sequence-library tokens)

program-source is fn ((tokens : List String, context : List String)) -> String
  support is program-support tokens
  support
    = "" then ""
    otherwise compile-unit (tokens, support, context)

# TOPAL-SYN-CONTEXT-001. The private builder remains a v0.1 subset.
# Application input may select either revision of the shared grammar.
language-revision is fn (token : String) -> String
  token
    = "v0.1" then "v0.1.0-0"
    = "v0.1.0" then "v0.1.0-0"
    = "v0.1.0-0" then "v0.1.0-0"
    = "v0.2" then "v0.2.0-0"
    = "v0.2.0" then "v0.2.0-0"
    = "v0.2.0-0" then "v0.2.0-0"
    otherwise ""

# TOPAL-SYN-CONTEXT-001 and TOPAL-COMPILER-LINT-VARIANT-001.
# Keep the first unsupported identity for a diagnostic. Repeating
# a feature does not change the canonical set.
feature-name is fn ((selected : String, x : String)) -> String
  selected
    = "" then x
    = "lint" then x
    otherwise selected

feature-step is fn ((phase : String, selected : String), x : String) -> (String, String)
  phase
    = "name" then (id-name x, feature-name (selected, x))
    = "ok" then (fold-check (x, ",", "name"), selected)
    otherwise ("bad", "")

feature-set is fn ((phase : String, selected : String)) -> String
  phase
    = "bad" then "/bad"
    otherwise selected

feature-list is fn (tokens : List String) -> String
  initial is ("name", "")
  final is tokens fold initial { state, x } state feature-step x
  feature-set final

context-end is fn ((revision : String, features : String, suffix : List String)) -> (String, String, List String)
  valid is fold-check (hd suffix, ")", fold-check (second suffix, "
", "ok"))
  valid
    = "ok" then (revision, features, skip-two suffix)
    otherwise ("", "", Empty String)

version-field is fn (tokens : List String) -> String
  valid is fold-check (hd tokens, "version", second tokens)
  valid
    = "is" then language-revision (third tokens)
    otherwise ""

feature-tail is fn ((features : String, suffix : List String)) -> (String, String, List String)
  separator is hd suffix
  separator
    = "," then context-end (version-field (tl suffix), features, more (tl suffix))
    otherwise ("", "", Empty String)

feature-field is fn ((revision : String, tokens : List String)) -> (String, String, List String)
  a is fold-check (hd tokens, "features", second tokens)
  b is fold-check (a, "is", third tokens)
  parts is cut-at (more tokens, ")")
  features is feature-list (before-tokens parts)
  suffix is after-tokens parts
  status is fold-check (b, "(", fold-check (split-remaining parts, "", revision))
  status
    = "bad" then ("", "", Empty String)
    = "" then feature-tail (features, suffix)
    otherwise context-end (revision, features, suffix)

version-tail is fn ((revision : String, suffix : List String, next : String)) -> (String, String, List String)
  next
    = "ok" then feature-field (revision, tl suffix)
    otherwise context-end (revision, "", suffix)

context-fields is fn (tokens : List String) -> (String, String, List String)
  first is hd tokens
  suffix is more tokens
  revision is version-field tokens
  next is fold-check (hd suffix, ",", usable (revision, "ok"))
  first
    = "features" then feature-field ("", tokens)
    otherwise version-tail (revision, suffix, next)

selected-source is fn (tokens : List String) -> (String, String, List String)
  a is fold-check (hd tokens, "use", "ok")
  b is fold-check (second tokens, "language", a)
  valid is fold-check (third tokens, "(", b)
  valid
    = "ok" then context-fields (more tokens)
    otherwise ("", "", Empty String)

context-label is fn ((revision : String, features : String)) -> String
  features
    = "" then revision
    = "lint" then fold-check (revision, "v0.1.0-0", revision concat ", features (lint)")
    otherwise "bad"

# TOPAL-SYN-DIAG-001 and TOPAL-COMPILER-DIAGNOSTIC-CONTROL-001.
# Check controls in source order before moving declarations. With
# no configurable warnings to emit, valid controls leave no IR.
control-action is fn (op : String) -> String
  op
    = "disable-warning" then "next"
    = "push-disable-warning" then "push"
    = "pop-disable-warning" then "pop"
    = "disable-diagnostic" then "next"
    = "push-disable-diagnostic" then "push"
    = "pop-disable-diagnostic" then "pop"
    otherwise ""

control-scan is fn (status : String, x : String) -> String
  status
    = "" then control-action x
    otherwise status

# Keep the entire registered identity. Matching the final component
# alone would make unrelated namespaces interchangeable.
control-registry is fn (path : String) -> String
  path
    = "lang best-practice task state-machine" then path
    = "lang best-practice task declaration-order" then path
    = "lang best-practice design-pattern ap-03-algebraic-state" then path
    = "lang best-practice design-pattern ap-04-typestate-protocol" then path
    otherwise ""

control-structured is fn (parts : List String) -> String
  outer is hd parts
  rest is more parts
  a is fold-check (outer, "(", fold-check (third rest, ")", "ok"))
  valid is fold-check (hd (more rest), "", a)
  path is (second parts) concat " " concat (third parts) concat " " concat (hd rest) concat " " concat (second rest)
  valid
    = "ok" then control-registry path
    otherwise ""

control-warning is fn (parts : List String) -> String
  first is hd parts
  valid is fold-check (second parts, "", id-name first)
  valid
    = "ok" then first
    otherwise ""

control-identity is fn ((op : String, parts : List String)) -> String
  op
    = "disable-warning" then control-warning parts
    = "push-disable-warning" then control-warning parts
    = "pop-disable-warning" then control-warning parts
    otherwise control-structured parts

# A frame contains the pending next-statement control followed
# by the region stack. Each identity retains the ordinal of its
# source 'lang' token so the diagnostic pass can locate the span.
control-frame is fn (active : List String) -> List String
  active prepend "" prepend ""

control-error is fn ((where : String, index : String, code : String, message : String)) -> List String
  detail is "error[E-DIAGNOSTIC-CONTROL" concat code concat "]: " concat message
  (Empty String) prepend "" prepend detail prepend index prepend where

control-unclosed is fn ((active : String, index : String)) -> List String
  active
    = "" then Empty String
    otherwise control-error ("identity", index, "-UNCLOSED", "diagnostic suppression for `" concat active concat "` remains active at the context boundary")

control-boundary is fn (frame : List String) -> List String
  pending is hd frame
  active is third frame
  pending
    = "" then control-unclosed (active, hd (more frame))
    otherwise control-error ("keyword", second frame, "-TARGET", "diagnostic suppression for `" concat pending concat "` has no following statement")

control-pop is fn ((frame : List String, identity : String, index : String)) -> (List String, List String)
  active is third frame
  rest is skip-two (skip-two frame)
  active
    = "" then (frame, control-error ("keyword", index, "-UNDERFLOW", "cannot pop an empty diagnostic-suppression stack"))
    = identity then (rest prepend (second frame) prepend (hd frame), Empty String)
    otherwise (frame, control-error ("identity", index, "-MISMATCH", "cannot pop diagnostic `" concat identity concat "` while `" concat active concat "` is active"))

control-change is fn ((frame : List String, action : String, identity : String, index : String)) -> (List String, List String)
  operation is usable (identity, action)
  active is skip-two frame
  operation
    = "next" then (active prepend index prepend identity, Empty String)
    = "push" then (active prepend index prepend identity prepend (second frame) prepend (hd frame), Empty String)
    = "pop" then control-pop (frame, identity, index)
    otherwise (frame, control-error ("keyword", index, "", "expected a known diagnostic identity"))

control-count is fn (index : String, x : String) -> String
  x
    = "lang" then increment index
    otherwise index

control-updated is fn ((frame : List String, issue : List String)) -> List String
  frame

control-issue is fn ((frame : List String, issue : List String)) -> List String
  issue

control-apply is fn ((frame : List String, action : String, words : List String, index : String, out : List String, parent : List String, count : String)) -> (List String, List String, List String, List String, String, List String)
  identity is control-identity (second words, skip-two words)
  updated is control-change (frame, action, identity, index)
  (out, Empty String, control-updated updated, parent, count, control-issue updated)

control-keep is fn ((out : List String, line : List String, frame : List String, parent : List String, index : String)) -> (List String, List String, List String, List String, String, List String)
  next is (prepend-all (out, line)) prepend "
"
  clear is control-frame (skip-two frame)
  head is third (root-tokens line)
  head
    = "fn" then (next, Empty String, control-frame (Empty String), clear, index, Empty String)
    otherwise (next, Empty String, clear, parent, index, Empty String)

control-command is fn (line : List String) -> String
  first is hd line
  first
    = "lang" then control-action (second line)
    otherwise ""

control-other is fn ((out : List String, line : List String, frame : List String, parent : List String, index : String)) -> (List String, List String, List String, List String, String, List String)
  count is line fold index { state, x } state control-count x
  control-keep (out, line, frame, parent, count)

control-line is fn ((out : List String, line : List String, frame : List String, parent : List String, index : String, words : List String)) -> (List String, List String, List String, List String, String, List String)
  action is control-command words
  count is line fold index { state, x } state control-count x
  action
    = "" then control-keep (out, line, frame, parent, count)
    otherwise control-apply (frame, action, words, index, out, parent, count)

control-root is fn ((out : List String, line : List String, frame : List String, parent : List String, index : String, issue : List String)) -> (List String, List String, List String, List String, String, List String)
  issue
    Empty then control-line (out, line, frame, parent, index, line)
    Entry (one, rest) then (out, Empty String, frame, parent, index, issue)

control-top is fn ((out : List String, line : List String, frame : List String, parent : List String, index : String)) -> (List String, List String, List String, List String, String, List String)
  parent
    Empty then control-line (out, line, frame, parent, index, line)
    Entry (one, rest) then control-root (out, line, parent, Empty String, index, control-boundary frame)

control-body is fn ((out : List String, line : List String, frame : List String, parent : List String, index : String)) -> (List String, List String, List String, List String, String, List String)
  parent
    Empty then control-other (out, line, frame, parent, index)
    Entry (one, rest) then control-line (out, line, frame, parent, index, tl line)

control-read is fn ((out : List String, line : List String, frame : List String, parent : List String, index : String)) -> (List String, List String, List String, List String, String, List String)
  indent is hd line
  indent
    = "  " then control-body (out, line, frame, parent, index)
    = "    " then control-other (out, line, frame, parent, index)
    = "      " then control-other (out, line, frame, parent, index)
    otherwise control-top (out, line, frame, parent, index)

control-next is fn ((out : List String, line : List String, frame : List String, parent : List String, index : String, x : String)) -> (List String, List String, List String, List String, String, List String)
  x
    = "
" then control-read (out, ordered line, frame, parent, index)
    otherwise (out, line prepend x, frame, parent, index, Empty String)

control-step is fn ((out : List String, line : List String, frame : List String, parent : List String, index : String, issue : List String), x : String) -> (List String, List String, List String, List String, String, List String)
  issue
    Empty then control-next (out, line, frame, parent, index, x)
    Entry (one, rest) then (out, line, frame, parent, index, issue)

control-close is fn ((issue : List String, parent : List String)) -> List String
  issue
    Empty then control-boundary parent
    Entry (one, rest) then issue

control-finish is fn ((out : List String, line : List String, frame : List String, parent : List String, index : String, issue : List String)) -> (List String, List String)
  issue
    Empty then (ordered out, control-close (control-boundary frame, parent))
    Entry (one, rest) then (Empty String, issue)

control-filter is fn (tokens : List String) -> (List String, List String)
  nil is Empty String
  initial is (nil, nil, control-frame nil, nil, "", nil)
  final is tokens fold initial { state, x } state control-step x
  control-finish final

controlled is fn (tokens : List String) -> (List String, List String)
  active is tokens fold "" { state, x } state control-scan x
  active
    = "" then (tokens, Empty String)
    otherwise control-filter tokens

# TOPAL-COMPILER-GENERATOR-SINGLE-YIELD-001 through
# TOPAL-COMPILER-GENERATOR-RESUME-BINDING-001. A closed declaration,
# its sole application and its consumer form one finite sequence.
# Keep the start operand in a typed binding. Splice a checked action
# at each suspension before introducing any resumed local. No source
# Generator or continuation object survives this specialization.
line-parts is fn (tokens : List String) -> (String, List String, List String)
  cut-at (tokens, "
")

first-row is fn (tokens : List String) -> List String
  before-tokens (line-parts tokens)

later-rows is fn (tokens : List String) -> List String
  after-tokens (line-parts tokens)

put-tokens is fn ((out : List String, tokens : List String)) -> List String
  tokens fold out { acc, x } acc reverse-step x

put-row is fn ((out : List String, tokens : List String)) -> List String
  (put-tokens (out, tokens)) prepend "
"

single-word is fn (token : String) -> List String
  (Empty String) prepend token

row-key is fn (tokens : List String) -> String
  tokens fold "" { text, x } text concat " " concat x

# Quoted text is already encoded by the lexer. Prove a one-scalar
# literal by re-encoding a candidate, never by counting LLVM escapes
# or treating an arbitrary String as a Character.
literal-scalar is fn ((data : String, valid : String), symbol : String) -> (String, String)
  encoded-value is encode symbol
  data
    = encoded-value then (data, "ok")
    otherwise (data, valid)

literal-proof is fn ((data : String, valid : String)) -> String
  valid

one-character is fn (expr : List String) -> String
  data is second expr
  start is (data, "bad")
  proof is (unicode-scalar-characters data) fold start { state, ch } state literal-scalar ("" concat ch)
  fold-check (hd expr, q"""q, fold-check (third expr, "", literal-proof proof))

# Only a proven Character can share the immutable String descriptor.
direction-type is fn (ty : List String) -> List String
  key is row-key ty
  key
    = " Character" then single-word "String"
    otherwise ty

direction-binding is fn ((out : List String, name : String, ty : List String, expr : List String)) -> List String
  start is put-tokens (out prepend name prepend ":", direction-type ty)
  put-row (start prepend "is", expr)

generator-input is fn ((ty : List String, expr : List String)) -> String
  key is row-key ty
  key
    = " Character" then one-character expr
    otherwise usable (hd ty, usable (hd expr, "ok"))

# The consumer is a single Unit action. Its only free value must be
# the yielded parameter. Check even the dormant action on completion
# before the first yield. Remaining operand tokens are type checked
# by the ordinary expression reader after the substitution.
closed-operand is fn (valid : String, token : String) -> String
  name is id-name token
  name
    = "ok" then "bad"
    otherwise valid

action-tail is fn ((ty : String, rest : List String)) -> String
  operator is hd rest
  check is (tl rest) fold "ok" { state, token } state closed-operand token
  op is ty concat operator
  op
    = " Int+" then usable (second rest, check)
    = " Nat+" then usable (second rest, check)
    = " Rational+" then usable (second rest, check)
    = " Character=" then "bad"
    otherwise fold-check (operator, "=", usable (second rest, check))

empty-argument is fn ((scope : List String, expr : List String)) -> String
  source is find-name (scope, second expr)
  valid is fold-check (hd expr, "empty?", fold-check (third expr, "", source))
  valid
    = " String" then "ok"
    otherwise "bad"

action-shape is fn ((ty : String, name : String, tokens : List String)) -> String
  op is hd tokens
  sole is fold-check (second tokens, name, fold-check (third tokens, "", "ok"))
  op
    = "String" then fold-check (ty, " Character", sole)
    = "empty?" then fold-check (ty, " String", sole)
    = "entry-count" then fold-check (ty, " List Int", sole)
    = "not" then fold-check (ty, " Boolean", sole)
    = name then action-tail (ty, tl tokens)
    otherwise "bad"

consume-shape is fn ((ty : String, name : String, tokens : List String)) -> String
  first is hd tokens
  prefix is fold-check (first, "_", second tokens)
  prefix
    = "is" then action-shape (ty, name, skip-two tokens)
    otherwise fold-check (ty, " Unit", fold-check (first, name, fold-check (second tokens, "", "ok")))

# A distinct binder for every suspension avoids re-evaluating the
# yield operand. Caller and generator locals never enter the action.
consumer-expr is fn ((item : String, tokens : List String)) -> List String
  expr is skip-two tokens
  op is hd expr
  op
    = "" then single-word item
    = "String" then single-word item
    = "not" then (single-word item) prepend op
    = "empty?" then (single-word item) prepend op
    = "entry-count" then (single-word item) prepend op
    otherwise (tl expr) prepend item

yield-kind is fn ((scope : List String, ty : String, expr : List String)) -> String
  kind is find-name (scope, hd expr)
  literal is fold-check (hd expr, q"""q, ty)
  literal
    = " String" then usable (second expr, fold-check (third expr, "", "ok"))
    = "bad" then fold-check (kind, ty, fold-check (second expr, "", "ok"))
    otherwise fold-check (ty, " Character", one-character expr)

resume-local is fn ((out : List String, name : String)) -> List String
  name
    = "_" then out
    otherwise out prepend name prepend "is" prepend "(" prepend ")" prepend "
"

generator-yield is fn ((out : List String, scope : List String, ty : List String, action : List String, stamp : String, name : String, expr : List String)) -> (List String, List String, String, String)
  key is row-key ty
  valid is yield-kind (scope, key, expr)
  item is "suspended-value-" concat stamp
  bound is direction-binding (out, item, ty, expr)
  used is put-row (bound prepend "_" prepend "is", consumer-expr (item, action))
  next is resume-local (used, name)
  valid
    = "ok" then (next, scope prepend " Unit" prepend (key-for name), increment stamp, "resumed")
    otherwise (out, scope, stamp, "bad")

generator-local is fn ((out : List String, scope : List String, stamp : String, phase : String, line : List String)) -> (List String, List String, String, String)
  name is hd line
  ty is third line
  expr is skip-two (skip-two line)
  initial is hd expr
  kind is find-name (scope, initial)
  check is fold-check (second line, ":", hd (more line))
  form is fold-check (check, "is", ty)
  copied is fold-check (kind, " Character", fold-check (second expr, "", form))
  valid is fold-check (form, "Boolean", empty-argument (scope, expr))
  choice is copied concat "." concat valid
  choice
    = "Character.bad" then (direction-binding (out, name, single-word ty, expr), scope prepend kind prepend (key-for name), stamp, phase)
    = "bad.ok" then (put-row (out, line), scope prepend " Boolean" prepend (key-for name), stamp, phase)
    otherwise (out, scope, stamp, "bad")

generator-statement is fn ((out : List String, scope : List String, ty : List String, action : List String, stamp : String, phase : String, line : List String)) -> (List String, List String, String, String)
  name is hd line
  form is fold-check (second line, "is", third line)
  form
    = "yield" then generator-yield (out, scope, ty, action, stamp, name, more line)
    = "empty?" then (put-row (out, line), scope, stamp, fold-check (name, "_", fold-check (empty-argument (scope, skip-two line), "ok", phase)))
    otherwise generator-local (out, scope, stamp, phase, line)

# Only source locals can be referenced from the final expression.
# A private suspension binding is never a source declaration.
generator-role is fn ((name : String, token : String)) -> String
  token
    = "append" then "operation"
    otherwise name

generator-reference is fn ((scope : List String, valid : String), token : String) -> (List String, String)
  name is id-name token
  bound is find-name (scope, token)
  role is generator-role (name, token)
  role
    = "ok" then (scope, usable (bound, valid))
    otherwise (scope, valid)

generator-proof is fn ((scope : List String, valid : String)) -> String
  valid

# TOPAL-COMPILER-GENERATOR-NAT-001 supplies a Nat context for
# the exact successor. Keep the general mixed Nat/Int rule intact.
generator-successor is fn ((scope : List String, result : List String, expr : List String)) -> List String
  left is hd expr
  ty is fold-check (row-key result, " Nat", find-name (scope, left))
  right is fold-check (ty, " Nat", row-key (tl expr))
  right
    = " + 1" then (single-word ")") prepend "1" prepend "Nat" prepend "(" prepend "+" prepend left
    otherwise expr

generator-final is fn ((out : List String, scope : List String, result : List String, stamp : String, expr : List String)) -> (List String, List String, String, String)
  start is (scope, generator-input (result, expr))
  check is generator-proof (expr fold start { state, token } state generator-reference token)
  bound is direction-binding (out, "completed-value", result, generator-successor (scope, result, expr))
  final is put-row (bound, single-word "completed-value")
  check
    = "ok" then (final, scope, stamp, "complete")
    otherwise (out, scope, stamp, "bad")

explicit-final is fn ((first : String, line : List String)) -> List String
  first
    = "return" then tl line
    otherwise line

# TOPAL-COMPILER-GENERATOR-FINAL-DECISION-001. A Boolean
# subject followed by two String arms selects a final value only
# after resumption. Use the ordinary Boolean decision compiler.
generator-exit is fn ((out : List String, scope : List String, result : List String, stamp : String, phase : String, line : List String)) -> (List String, List String, String, String)
  subject is hd line
  known is fold-check (second line, "", find-name (scope, subject))
  final is fold-check (phase, "resumed", fold-check (known, " Boolean", row-key result))
  final
    = " String" then (out, scope prepend subject, stamp, "condition")
    otherwise generator-final (out, scope, result, stamp, explicit-final (subject, line))

guard-then is fn ((word : String, tokens : List String)) -> List String
  word
    = "then" then tokens
    otherwise Empty String

choice-expression is fn ((test : String, tokens : List String)) -> List String
  first is hd tokens
  test
    = "otherwise" then tokens
    otherwise guard-then (first, tl tokens)

choice-arm is fn ((row : List String, test : String)) -> String
  expr is choice-expression (test, skip-two row)
  a is fold-check (hd row, "    ", fold-check (second row, test, hd expr))
  b is fold-check (a, q"""q, third expr)
  fold-check (b, "", usable (second expr, "ok"))

choice-call is fn ((out : List String, scope : List String, row : List String)) -> List String
  # The private helper takes only the already evaluated subject.
  signature is lex-source "generator-choice is fn (item : Boolean) -> String
  item"
  yes is (single-word (hd scope)) prepend q"""q prepend "then" prepend "true" prepend "    "
  declaration is put-row (put-row (ordered signature, yes), row)
  body is put-tokens (declaration, ordered out)
  put-row (body, (single-word (second scope)) prepend "generator-choice")

generator-row is fn ((out : List String, scope : List String, ty : List String, action : List String, result : List String, stamp : String, phase : String, line : List String)) -> (List String, List String, String, String)
  second-word is second line
  second-word
    = "is" then generator-statement (out, scope, ty, action, stamp, phase, line)
    = ":" then generator-local (out, scope, stamp, phase, line)
    otherwise generator-exit (out, scope, result, stamp, phase, line)

resume-sequence is fn ((out : List String, scope : List String, stamp : String, phase : String), context : List String) -> (List String, List String, String, String, List String, List String)
  (out, scope, stamp, phase, context, Empty String)

sequence-phase is fn ((phase : String, row : List String)) -> String
  phase
    = "condition" then fold-check (choice-arm (row, "true"), "ok", phase)
    = "default" then fold-check (choice-arm (row, "otherwise"), "ok", phase)
    otherwise fold-check (hd row, "  ", phase)

sequence-row is fn ((out : List String, scope : List String, stamp : String, phase : String, context : List String, row : List String)) -> (List String, List String, String, String, List String, List String)
  ty is first-row context
  tail is later-rows context
  action is first-row tail
  result is later-rows tail
  start is sequence-phase (phase, row)
  start
    = "condition" then (out, scope prepend (second (more row)), stamp, "default", context, Empty String)
    = "default" then (choice-call (out, scope, row), scope, stamp, "complete", context, Empty String)
    = "start" then (generator-row (out, scope, ty, action, result, stamp, phase, tl row)) resume-sequence context
    = "resumed" then (generator-row (out, scope, ty, action, result, stamp, phase, tl row)) resume-sequence context
    otherwise (out, scope, stamp, "bad", context, Empty String)

sequence-token is fn ((out : List String, scope : List String, stamp : String, phase : String, context : List String, row : List String), token : String) -> (List String, List String, String, String, List String, List String)
  token
    = "
" then sequence-row (out, scope, stamp, phase, context, ordered row)
    otherwise (out, scope, stamp, phase, context, row prepend token)

sequence-end is fn ((out : List String, scope : List String, stamp : String, phase : String, context : List String, row : List String)) -> List String
  phase
    = "complete" then ordered out
    otherwise Empty String

# Split only at a physical root statement. Layout and quoting have
# already been checked, including the distinction between a literal
# newline and the line delimiter.
body-start is fn ((before : List String, after : List String, x : String)) -> (String, List String, List String)
  x
    = "  " then ("row", before prepend x, after)
    = "    " then ("row", before prepend x, after)
    = "      " then ("row", before prepend x, after)
    otherwise ("", before, after prepend x)

body-phase is fn (x : String) -> String
  x
    = "
" then "start"
    otherwise "row"

body-token is fn ((phase : String, before : List String, after : List String), x : String) -> (String, List String, List String)
  next is body-phase x
  phase
    = "" then ("", before, after prepend x)
    = "start" then body-start (before, after, x)
    otherwise (next, before prepend x, after)

body-parts is fn (tokens : List String) -> (String, List String, List String)
  nil is Empty String
  tokens fold ("start", nil, nil) { state, x } state body-token x

generator-consumer is fn ((ty : List String, name : String, rows : List String)) -> List String
  loop is first-row rows
  rest is later-rows rows
  action is first-row rest
  binder is hd (more loop)
  a is fold-check (hd loop, name, fold-check (second loop, "foreach", id-name binder))
  b is fold-check (third loop, "{", fold-check (row-key (tl (more loop)), " }", a))
  c is fold-check (hd (later-rows rest), "", fold-check (hd action, "  ", b))
  d is consume-shape (row-key ty, binder, tl action)
  valid is fold-check (c, "ok", d)
  valid
    = "ok" then tl action
    otherwise Empty String

generator-owner is fn ((name : String, owner : String)) -> String
  owner
    = name then "bad"
    otherwise id-name owner

# TOPAL-COMPILER-NAMESPACE-GENERATOR-001. Resolve the visible
# declaration through root or a later alias. Only remove the scope
# operand after checking both the qualifier and the member.
qualified-start is fn ((name : String, alias : String, rows : List String)) -> List String
  owner is hd rows
  rest is more rows
  a is fold-check (second rows, "is", fold-check (third rows, alias, hd rest))
  b is fold-check (a, name, generator-owner (alias, owner))
  b
    = "ok" then rest prepend "is" prepend owner
    otherwise Empty String

direct-site is fn ((name : String, member : String, rows : List String)) -> List String
  member
    = "root" then qualified-start (name, "root", rows)
    otherwise rows

generator-site is fn ((name : String, rows : List String)) -> List String
  alias is hd rows
  member is third rows
  declaration is first-row rows
  prefix is fold-check (row-key (tl declaration), " is root", generator-owner (name, alias))
  prefix
    = "ok" then qualified-start (name, alias, later-rows rows)
    otherwise direct-site (name, member, rows)

generator-start is fn ((name : String, param : String, input : List String, ty : List String, result : List String, actions : List String, use-site : List String)) -> List String
  call is first-row use-site
  owner is hd call
  argument is more call
  action is generator-consumer (ty, owner, later-rows use-site)
  nil is Empty String
  a is fold-check (second call, "is", fold-check (third call, name, generator-owner (name, owner)))
  b is fold-check (id-name param, "ok", fold-check (id-name name, "ok", a))
  c is usable (hd action, fold-check (b, "ok", generator-input (input, argument)))
  scope is nil prepend (row-key input) prepend (key-for param)
  out is direction-binding (nil, param, input, argument)
  context is ordered (put-tokens (put-row (put-row (nil, ty), action), result))
  initial is (out, scope, "1", "start", context, nil)
  c
    = "ok" then sequence-end (actions fold initial { state, x } state sequence-token x)
    otherwise nil

# TOPAL-COMPILER-CUSTOM-GENERATOR-RESULT-001 and
# TOPAL-COMPILER-CUSTOM-GENERATOR-PARAMETER-001. A single
# suspension can cross a factory, a consumer, or both. Unify the
# full directions before specializing either ordinary function.
transfer-parameter is fn (header : List String) -> String
  fields is more header
  name is second fields
  a is fold-check (second header, "is", fold-check (third header, "fn", id-name (hd header)))
  b is fold-check (hd fields, "(", fold-check (third fields, ":", id-name name))
  check is fold-check (a, "ok", b)
  check
    = "ok" then name
    otherwise ""

transfer-shape is fn ((header : List String, input : List String, directions : String, result : List String)) -> String
  signature is row-key (more (more header))
  factory is (row-key input) concat " ) ->" concat directions
  consumer is directions concat " ) ->" concat (row-key result)
  signature
    = factory then "factory"
    = consumer then "consumer"
    otherwise "bad"

direct-traversal is fn ((line : List String, tail : List String)) -> List String
  tail
    Empty then tl line
    Entry (one, rest) then Empty String

bound-traversal-line is fn ((valid : String, tokens : List String, param : String)) -> List String
  check is fold-check (hd tokens, param, valid)
  check
    = "ok" then tl tokens
    otherwise Empty String

# A result binding inside the consumer must name the declared
# result and be the value returned after traversal.
transfer-loop is fn ((param : String, result : List String, line : List String, tail : List String)) -> List String
  name is hd line
  parts is cut-at (skip-two line, "is")
  ty is row-key (before-tokens parts)
  a is fold-check (second line, ":", fold-check (ty, row-key result, generator-owner (param, name)))
  b is fold-check (hd tail, "  ", fold-check (hd (tl tail), name, fold-check (third tail, "", a)))
  name
    = param then direct-traversal (line, tail)
    otherwise bound-traversal-line (b, after-tokens parts, param)

transfer-use is fn ((param : String, result : List String, rows : List String, owner : String)) -> List String
  line is first-row rows
  rest is later-rows rows
  tail is later-rows rest
  body is first-row rest
  loop is transfer-loop (param, result, tl line, first-row tail)
  a is fold-check (hd body, "    ", fold-check (hd line, "  ", hd loop))
  b is fold-check (hd (later-rows tail), "", a)
  ready is put-row (Empty String, loop prepend owner)
  b
    = "foreach" then ordered (put-row (ready, (tl body) prepend "  "))
    otherwise Empty String

linear-call is fn ((callee : String, consumer : String, param : String, result : List String, body : List String, rows : List String)) -> List String
  call is first-row rows
  use-site is later-rows rows
  owner is hd call
  last is first-row use-site
  a is fold-check (hd last, consumer, fold-check (second last, owner, third last))
  b is fold-check (second call, "is", fold-check (third call, callee, generator-owner (consumer, owner)))
  c is fold-check (a, "", fold-check (hd (later-rows use-site), "", b))
  consumed is transfer-use (param, result, body, owner)
  c
    = "ok" then put-tokens (consumed, put-row (Empty String, call))
    otherwise Empty String

consumer-source is fn ((name : String, callee : String, input : List String, directions : String, result : List String, rows : List String)) -> List String
  header is first-row rows
  consumer is hd header
  param is transfer-parameter header
  parts is body-parts (later-rows rows)
  shape is transfer-shape (header, input, directions, result)
  a is fold-check (generator-owner (name, consumer), "ok", generator-owner (callee, consumer))
  check is fold-check (a, "ok", fold-check (id-name param, "ok", shape))
  check
    = "consumer" then (linear-call (callee, consumer, param, result, before-tokens parts, after-tokens parts)) prepend consumer
    otherwise Empty String

factory-source is fn ((name : String, callee : String, input : List String, directions : String, result : List String, rows : List String)) -> List String
  form is third rows
  form
    = "fn" then consumer-source (name, callee, input, directions, result, rows)
    otherwise rows prepend "-"

factory-body is fn ((name : String, callee : String, param : String, rows : List String)) -> String
  body is first-row rows
  a is fold-check (hd body, "  ", fold-check (second body, name, third body))
  b is fold-check (a, param, fold-check (hd (more body), "", id-name param))
  fold-check (b, "ok", generator-owner (name, callee))

transfer-source is fn ((name : String, input : List String, ty : List String, result : List String, rows : List String)) -> List String
  header is first-row rows
  callee is hd header
  rest is later-rows rows
  directions is " Generator" concat (row-key ty) concat " Unit" concat (row-key result)
  shape is transfer-shape (header, input, directions, result)
  valid is factory-body (name, callee, transfer-parameter header, rest)
  key is shape concat "." concat valid
  key
    = "factory.ok" then (factory-source (name, callee, input, directions, result, later-rows rest)) prepend callee
    = "consumer.bad" then (consumer-source (name, name, input, directions, result, rows)) prepend "-"
    otherwise Empty String

transfer-callee is fn ((name : String, factory : String)) -> String
  factory
    = "-" then name
    otherwise factory

suspension is fn ((param : String, actions : List String)) -> String
  line is first-row actions
  rest is later-rows actions
  a is fold-check (hd line, "  ", fold-check (second line, "_", third line))
  b is fold-check (a, "is", fold-check (hd (more line), "yield", second (more line)))
  c is fold-check (b, param, fold-check (third (more line), "", hd (later-rows rest)))
  fold-check (c, "", usable (hd rest, "ok"))

transfer-plan is fn ((name : String, param : String, input : List String, ty : List String, result : List String, actions : List String, rows : List String)) -> List String
  transfer is transfer-source (name, input, ty, result, rows)
  factory is hd transfer
  consumer is second transfer
  callee is transfer-callee (name, factory)
  plan is generator-start (callee, param, input, ty, result, actions, skip-two transfer)
  a is fold-check (id-name name, "ok", suspension (param, actions))
  valid is usable (hd plan, usable (consumer, a))
  valid
    = "ok" then plan prepend consumer prepend factory prepend "//transfer"
    otherwise Empty String

# TOPAL-COMPILER-GENERATOR-CLOSE-001. Validate an entire Unit
# action, including its indentation and the end of its expression.
unit-action is fn ((tokens : List String, indent : String)) -> String
  actual is fold-check (hd tokens, indent, row-key (tl tokens))
  fold-check (actual, " ( )", "ok")

close-arm is fn ((line : List String, kind : String)) -> String
  binder is third line
  a is fold-check (hd line, "    ", fold-check (second line, kind, id-name binder))
  b is fold-check (row-key (more line), " then ( )", a)
  b

close-fallback is fn (rows : List String) -> String
  rest is later-rows rows
  error is close-arm (first-row rows, "Error")
  success is close-arm (first-row rest, "Ok")
  fold-check (hd (later-rows rest), "", fold-check (error, "ok", success))

# TOPAL-COMPILER-GENERATOR-CLOSE-CODE-PATTERN-001. Match only
# the nominal generator code. Still check the dormant fallback and
# the successful resumption, neither of which executes on this edge.
handler-choice is fn (rows : List String) -> String
  first is first-row rows
  pattern is fold-check (hd first, "    ", row-key (tl first))
  pattern
    = " Error ( code is lang generator generator-closed ) then ( )" then fold-check (close-fallback (later-rows rows), "ok", "code")
    otherwise fold-check (close-fallback rows, "ok", "error")

handler-site is fn ((name : String, param : String, line : List String, rows : List String, mode : String)) -> List String
  subject is first-row rows
  binding is second line
  tail is more line
  site is skip-two tail
  a is fold-check (hd line, "  ", fold-check (third line, "is", hd tail))
  b is fold-check (a, "yield", fold-check (second tail, param, hd site))
  c is fold-check (b, "/yield-site", fold-check (hd (more site), "", generator-owner (param, binding)))
  d is fold-check (hd subject, "  ", fold-check (second subject, binding, fold-check (third subject, "", c)))
  choice is fold-check (d, "ok", mode)
  choice
    = "bad" then Empty String
    otherwise (single-word (third site)) prepend (second site) prepend choice prepend name

close-behavior is fn ((name : String, param : String, actions : List String)) -> List String
  line is first-row actions
  rest is later-rows actions
  plain is fold-check (suspension (param, actions), "ok", unit-action (first-row rest, "  "))
  plain
    = "ok" then (single-word "discard") prepend name
    otherwise handler-site (name, param, line, rest, handler-choice (later-rows rest))

# Only a function boundary can abandon the sole suspended instance.
# The transfer form consumes the caller binding. The local form
# creates its instance inside the function from the caller argument.
close-parameter is fn ((generator-name : String, callee : String, rows : List String)) -> List String
  call is first-row rows
  use-site is later-rows rows
  last is first-row use-site
  owner is hd call
  arg is more call
  a is fold-check (second call, "is", fold-check (third call, generator-name, generator-owner (generator-name, owner)))
  b is fold-check (hd last, callee, fold-check (second last, owner, fold-check (third last, "", a)))
  c is fold-check (hd (later-rows use-site), "", fold-check (generator-owner (callee, owner), "ok", b))
  valid is fold-check (c, "ok", one-character arg)
  valid
    = "ok" then (single-word (second arg)) prepend "parameter"
    otherwise Empty String

close-local is fn ((generator-name : String, callee : String, param : String, rows : List String)) -> List String
  start is first-row rows
  owner is second start
  rest is later-rows rows
  call is later-rows rest
  argument is tl (first-row call)
  a is fold-check (hd start, "  ", fold-check (third start, "is", hd (more start)))
  b is fold-check (a, generator-name, fold-check (second (more start), param, third (more start)))
  c is fold-check (b, "", fold-check (generator-owner (param, owner), "ok", unit-action (first-row rest, "  ")))
  d is fold-check (hd call, callee, fold-check (hd (later-rows call), "", c))
  valid is fold-check (d, "ok", one-character argument)
  valid
    = "ok" then (single-word (second argument)) prepend "local"
    otherwise Empty String

parameter-abandonment is fn ((mode : String, name : String, callee : String, rows : List String)) -> List String
  mode
    = "discard" then close-parameter (name, callee, rows)
    otherwise Empty String

close-binding is fn ((name : String, callee : String, header : List String, rest : List String, behavior : List String)) -> List String
  param is transfer-parameter header
  signature is row-key (more (more header))
  a is fold-check (generator-owner (name, callee), "ok", id-name param)
  simple is fold-check (unit-action (first-row rest, "  "), "ok", second behavior)
  shape is fold-check (a, "ok", signature)
  shape
    = " Character ) -> Unit" then close-local (name, callee, param, rest)
    = " Generator Character Unit Unit ) -> Unit" then parameter-abandonment (simple, name, callee, later-rows rest)
    otherwise Empty String

close-plan is fn ((name : String, param : String, input : List String, ty : List String, result : List String, actions : List String, rows : List String)) -> List String
  callee is hd rows
  directions is (row-key input) concat "." concat (row-key ty) concat "." concat (row-key result)
  behavior is close-behavior (name, param, actions)
  binding is close-binding (name, callee, first-row rows, later-rows rows, behavior)
  a is fold-check (id-name param, "ok", fold-check (id-name name, "ok", directions))
  valid is usable (hd binding, usable (hd behavior, a))
  valid
    = " Character. Character. Unit" then (put-tokens (behavior, ordered binding)) prepend callee prepend "//abandon"
    otherwise Empty String

function-plan is fn ((name : String, param : String, input : List String, ty : List String, result : List String, actions : List String, rows : List String)) -> List String
  owned is transfer-plan (name, param, input, ty, result, actions, rows)
  owned
    Empty then close-plan (name, param, input, ty, result, actions, rows)
    Entry (one, rest) then owned

# TOPAL-COMPILER-GENERATOR-RESULT-001. A total integer embedding
# proves success. Keep its evaluated Rational beside the promoted
# Result so resumption needs neither a second evaluation nor an
# unchecked projection. The action compares a binding with itself.
reflexive-use is fn ((owner : String, rows : List String)) -> String
  loop is first-row rows
  rest is later-rows rows
  action is first-row rest
  binder is hd (more loop)
  a is fold-check (hd loop, owner, fold-check (second loop, "foreach", third loop))
  b is fold-check (a, "{", fold-check (row-key (tl (more loop)), " }", id-name binder))
  c is fold-check (hd action, "  ", fold-check (second action, "_", third action))
  expr is more action
  d is fold-check (c, "is", fold-check (hd expr, binder, second expr))
  e is fold-check (d, "=", fold-check (third expr, binder, hd (more expr)))
  fold-check (hd (later-rows rest), "", fold-check (e, "", b))

# A slash carries its own source site. Preserve that site when
# changing the left operand from the parameter to its known payload.
division-tail is fn ((param : String, line : List String)) -> List String
  tail is skip-two line
  operand is tl (more tail)
  a is fold-check (hd line, "  ", fold-check (second line, param, hd tail))
  b is fold-check (a, "/", fold-check (second tail, "/site", hd operand))
  c is fold-check (b, "(", fold-check (second operand, "Rational", integer-value (third operand)))
  d is fold-check (row-key (more operand), " )", usable (c, c))
  d
    = "bad" then Empty String
    otherwise tail

rational-sequence is fn ((name : String, param : String, input : List String, actions : List String, rows : List String)) -> List String
  call is first-row rows
  owner is hd call
  arg is more call
  tail is division-tail (param, first-row (later-rows actions))
  a is fold-check (second call, "is", fold-check (third call, name, generator-owner (name, owner)))
  b is fold-check (id-name param, "ok", fold-check (id-name name, "ok", a))
  c is fold-check (hd arg, "(", fold-check (second arg, "Rational", row-key (more arg)))
  d is fold-check (c, " )", usable (integer-value (third arg), suspension (param, actions)))
  e is fold-check (b, "ok", fold-check (d, "ok", reflexive-use (owner, later-rows rows)))
  payload is param concat "-payload"
  held is param concat "-suspended"
  nil is Empty String
  fields is (single-word "->") prepend ")" prepend "Rational" prepend ":" prepend "bottom" prepend "," prepend "Rational" prepend ":" prepend "top" prepend "("
  header is put-row (nil prepend "generator-divide" prepend "is" prepend "fn", ordered (put-tokens (ordered fields, input)))
  operation is (single-word "bottom") prepend (hd (more tail)) prepend (third tail) prepend (second tail) prepend (hd tail) prepend "top" prepend "  "
  seed is direction-binding (put-row (header, operation), payload, single-word "Rational", arg)
  promoted is direction-binding (seed, param, input, single-word payload)
  suspended is direction-binding (promoted, held, input, single-word param)
  action is put-row (suspended prepend "_" prepend "is", single-word "true")
  arguments is (tl (more tail)) prepend "," prepend payload prepend "(" prepend "generator-divide"
  valid is usable (hd tail, e)
  valid
    = "ok" then ordered (put-row (put-tokens (action, arguments), single-word ")"))
    otherwise nil

# TOPAL-COMPILER-GENERATOR-RANGE-001. Closed inclusive Int
# operands only. Keep the two constructions on opposite sides
# of the membership action.
inclusive-operand is fn (tokens : List String) -> String
  reversed is ordered tokens
  check is fold-check (hd tokens, "(", hd reversed)
  inner is tl (ordered (tl reversed))
  a is fold-check (check, ")", fold-check (second inner, "..=", hd (more inner)))
  fold-check (a, "", usable (integer-value (hd inner), usable (integer-value (third inner), "ok")))

range-plan is fn ((name : String, param : String, actions : List String, rows : List String)) -> List String
  ty is (single-word "Int") prepend "Range"
  call is first-row rows
  owner is hd call
  loops is later-rows rows
  loop is first-row loops
  binder is hd (more loop)
  rest is later-rows loops
  action is first-row rest
  test is more action
  result is first-row (later-rows actions)
  a is fold-check (id-name param, "ok", fold-check (id-name name, "ok", generator-owner (name, owner)))
  b is fold-check (second call, "is", fold-check (third call, name, inclusive-operand (more call)))
  c is fold-check (hd loop, owner, fold-check (second loop, "foreach", fold-check (third loop, "{", id-name binder)))
  d is fold-check (row-key (tl (more loop)), " }", fold-check (hd (later-rows rest), "", c))
  e is fold-check (hd action, "  ", fold-check (second action, "_", third action))
  f is fold-check (e, "is", usable (integer-value (hd test), fold-check (second test, "in", third test)))
  g is fold-check (f, binder, fold-check (hd (more test), "", d))
  h is fold-check (hd result, "  ", fold-check (second result, param, third result))
  i is fold-check (h, "and", inclusive-operand (more result))
  j is fold-check (a, "ok", fold-check (b, "ok", fold-check (g, "ok", i)))
  valid is fold-check (suspension (param, actions), "ok", j)
  start is direction-binding (Empty String, param, ty, more call)
  used is put-row (start prepend "_" prepend "is" prepend (hd test) prepend "in", single-word param)
  valid
    = "ok" then ordered (put-row (used, tl result))
    otherwise Empty String

# TOPAL-COMPILER-GENERATOR-RECURSIVE-NOMINAL-001. Check the
# recursive classifier in all three directions. Only a successful
# Result and a present Optional with the same label are admitted.
recursive-label is fn (tokens : List String) -> String
  members is more tokens
  a is fold-check (hd tokens, "(", fold-check (second tokens, "Some", hd members))
  b is fold-check (a, ",", fold-check (third members, ")", hd (more members)))
  label is third tokens
  fold-check (b, "", fold-check (second members, label, label))

recursive-action is fn ((owner : String, rows : List String)) -> String
  loop is first-row rows
  rest is later-rows rows
  action is first-row rest
  binder is hd (more loop)
  a is fold-check (hd loop, owner, fold-check (second loop, "foreach", id-name binder))
  b is fold-check (third loop, "{", fold-check (row-key (tl (more loop)), " }", a))
  c is fold-check (hd (later-rows rest), "", fold-check (hd action, "  ", b))
  d is fold-check (second action, "_", fold-check (third action, "is", c))
  test is more action
  e is fold-check (hd test, binder, fold-check (second test, "=", d))
  fold-check (e, "ok", recursive-label (skip-two test))

recursive-sequence is fn ((name : String, param : String, actions : List String, rows : List String)) -> List String
  call is first-row rows
  owner is hd call
  source is recursive-label (more call)
  compared is recursive-action (owner, later-rows rows)
  result is first-row (later-rows actions)
  last is recursive-label (tl result)
  a is fold-check (id-name param, "ok", fold-check (id-name name, "ok", generator-owner (name, owner)))
  b is fold-check (second call, "is", fold-check (third call, name, a))
  c is fold-check (suspension (param, actions), "ok", fold-check (hd result, "  ", b))
  valid is fold-check (source, compared, c)
  valid
    = "ok" then (Empty String) prepend last prepend compared prepend source prepend owner prepend param prepend name prepend "//recursive"
    otherwise Empty String

direct-plan is fn ((name : String, param : String, input : List String, ty : List String, result : List String, actions : List String, rows : List String)) -> List String
  source is row-key input
  same is fold-check (row-key ty, source, fold-check (row-key result, source, source))
  same
    = " ( Optional Choice , Result ( Choice , lang arithmetic ArithmeticErrorCode ) )" then recursive-sequence (name, param, actions, rows)
    = " Result ( Rational , lang arithmetic ArithmeticErrorCode )" then rational-sequence (name, param, input, actions, rows)
    = " Range Int" then range-plan (name, param, actions, rows)
    otherwise generator-start (name, param, input, ty, result, actions, generator-site (name, rows))

# TOPAL-COMPILER-GENERATOR-LOCAL-FUNCTION-001. Validate the
# nominal parameter against the generator's own declaration. Only
# the argument literal and checked action belong to the caller.
local-enum is fn ((line : List String, header : List String, output : String)) -> List String
  ty is second line
  labels is enum-declaration (Empty String, tl line)
  signature is row-key (more (more (tl header)))
  expected is " " concat ty concat " ) -> " concat output
  shape is fold-check (hd line, "  ", hd (more line))
  a is fold-check (shape, "Enum", fold-check (hd header, "  ", transfer-parameter (tl header)))
  size is enum-size (labels, "E" concat ty concat "_")
  valid is fold-check (size, "2", fold-check (signature, expected, usable (a, a)))
  valid
    = "bad" then Empty String
    otherwise labels

local-case is fn ((out : List String, row : List String)) -> List String
  put-row (out, (tl row) prepend "    ")

local-label is fn ((labels : List String, row : List String)) -> String
  name is second row
  known is find-name (labels, "/label/" concat name)
  a is fold-check (hd row, "      ", fold-check (third row, "then", hd (more row)))
  b is fold-check (a, q"""q, fold-check (third (more row), "", usable (second (more row), "ok")))
  fold-check (b, "ok", usable (known, "ok"))

boolean-input is fn (literal : String) -> String
  literal
    = "true" then "ok"
    = "false" then "ok"
    otherwise "bad"

local-decision is fn ((param : String, decl : List String, header : List String, body : List String, rows : List String)) -> List String
  labels is local-enum (decl, header, "String")
  subject is first-row body
  rest is later-rows body
  first is first-row rest
  later is later-rows rest
  second-arm is first-row later
  actions is later-rows later
  call is first-row (later-rows actions)
  action is generator-consumer (single-word "Boolean", hd rows, later-rows rows)
  arg is more (first-row rows)
  local-name is second header
  a is fold-check (hd subject, "    ", fold-check (third subject, "", second subject))
  b is fold-check (a, transfer-parameter (tl header), local-label (labels, first))
  c is fold-check (b, "ok", local-label (labels, second-arm))
  d is fold-check (hd call, "  ", fold-check (second call, local-name, hd (more call)))
  e is fold-check (d, "", usable (find-name (labels, "/label/" concat (third call)), c))
  f is fold-check (e, "ok", suspension (param, actions))
  g is fold-check (f, "ok", usable (hd action, id-name param))
  literal is fold-check (second arg, "", fold-check (g, "ok", hd arg))
  checked is boolean-input literal
  nil is Empty String
  signature is put-row (put-row (nil, tl decl), tl header)
  terms is put-row (signature, (tl subject) prepend "  ")
  definition is local-case (local-case (terms, first), second-arm)
  seed is direction-binding (definition, param, single-word "Boolean", arg)
  used is put-row (seed prepend "_" prepend "is", consumer-expr (param, action))
  checked
    = "ok" then ordered (put-row (used, tl call))
    otherwise nil

# TOPAL-COMPILER-GENERATOR-LOCAL-CLOSE-001. Validate both
# calls in the saved scope before specializing the close edge.
cleanup-call is fn ((labels : List String, callee : String, line : List String, prefix : String)) -> String
  terms is ordered line
  tag is find-name (labels, "/index/" concat (hd terms))
  pattern is row-key (ordered (skip-two terms))
  a is fold-check (second terms, callee, fold-check (hd line, "    ", pattern))
  fold-check (a, prefix, usable (tag, tag))

cleanup-plan is fn ((labels : List String, callee : String, name : String, param : String, actions : List String, rows : List String)) -> List String
  line is first-row actions
  subject is later-rows actions
  arms is later-rows subject
  rest is later-rows arms
  success is later-rows rest
  ok-row is first-row success
  close is cleanup-call (labels, callee, first-row arms, "      Error ( code is lang generator generator-closed ) then")
  ok is cleanup-call (labels, callee, ok-row, "      Ok " concat (third ok-row) concat " then")
  fallback is close-arm (first-row rest, "Error")
  valid is fold-check (hd (later-rows success), "", fold-check (id-name (third ok-row), "ok", fallback))
  known is fold-check (decimal-digit ok, "ok", close)
  check is fold-check (valid, "ok", known)
  behavior is handler-site (name, param, line, subject, "code")
  owner is hd rows
  binding is close-binding (name, owner, first-row rows, later-rows rows, behavior)
  plan is (put-tokens (behavior, ordered binding)) prepend owner prepend "//abandon"
  edge is fold-check (hd binding, "local", usable (hd behavior, check))
  edge
    = "bad" then Empty String
    otherwise ordered ((ordered plan) prepend callee prepend close)

local-mode is fn ((source : String, caller : String, body : List String)) -> String
  source
    = " Boolean. Boolean. String" then fold-check (caller, "ok", source)
    = " Character. Character. Unit" then fold-check (unit-action (body, "    "), "ok", source)
    otherwise "bad"

local-generator is fn ((name : String, param : String, shape : String, actions : List String, rows : List String)) -> List String
  decl is first-row actions
  functions is later-rows actions
  header is first-row functions
  body is later-rows functions
  labels is local-enum (decl, header, "Unit")
  valid is fold-check (id-name name, "ok", generator-owner (name, second header))
  initial is first-row rows
  caller is fold-check (third initial, name, fold-check (second initial, "is", generator-owner (name, hd initial)))
  source is fold-check (valid, "ok", fold-check (id-name param, "ok", shape))
  mode is local-mode (source, caller, first-row body)
  mode
    = " Boolean. Boolean. String" then local-decision (param, decl, header, body, rows)
    = " Character. Character. Unit" then cleanup-plan (labels, second header, name, param, later-rows body, rows)
    otherwise Empty String

# TOPAL-COMPILER-GENERATOR-OVERLOAD-001. Within this ordered
# pair of declarations, arity determines the only candidate. Check
# its full signature before evaluating either call. The private
# specialization includes the checked prefix and the consumer, so
# each argument is evaluated once and the result becomes visible
# only on return.
overload-argument is fn ((ty : String, args : List String)) -> String
  literal is usable (integer-value (hd args), fold-check (second args, "", "ok"))
  a is fold-check (hd args, "(", usable (integer-value (second args), third args))
  b is fold-check (a, ",", fold-check (hd (more args), q"""q, usable (second (more args), "ok")))
  pair is fold-check (row-key (skip-two (more args)), " )", b)
  ty
    = "Int" then literal
    otherwise pair

overload-loop is fn ((name : String, ty : String, rows : List String)) -> List String
  call is first-row rows
  owner is hd call
  last is later-rows rows
  line is first-row last
  parts is cut-at (skip-two line, "is")
  loop is after-tokens parts
  action is first-row (later-rows last)
  use-site is put-row (put-row (Empty String, loop), action)
  body is generator-consumer (single-word ty, owner, ordered use-site)
  a is fold-check (second call, "is", fold-check (third call, name, generator-owner (name, owner)))
  b is fold-check (row-key (before-tokens parts), " String", fold-check (second line, ":", generator-owner (owner, hd line)))
  c is fold-check (a, "ok", fold-check (b, "ok", overload-argument (ty, more call)))
  c
    = "ok" then body
    otherwise Empty String

overload-body is fn ((out : List String, param : String, actions : List String, action : List String)) -> List String
  result is first-row (later-rows actions)
  a is fold-check (hd result, "  ", fold-check (second result, q"""q, hd (more result)))
  b is fold-check (a, "", usable (third result, suspension (param, actions)))
  step is put-row (out prepend "  " prepend "_" prepend "is", consumer-expr (param, action))
  valid is usable (hd action, b)
  valid
    = "ok" then put-row (step, result)
    otherwise Empty String

overload-binding is fn ((out : List String, name : String, rows : List String)) -> List String
  result is hd (later-rows rows)
  arg is more (first-row rows)
  put-row (out prepend result prepend ":" prepend "String" prepend "is" prepend name, arg)

overload-pair is fn ((name : String, param : String, actions : List String, header : List String, binary : List String, rows : List String)) -> List String
  second-call is later-rows (later-rows (later-rows rows))
  final is later-rows (later-rows (later-rows second-call))
  left is hd (later-rows rows)
  right is hd (later-rows second-call)
  frame is more header
  other is second frame
  suffix is third (more frame)
  rest is later-rows binary
  prefix is first-row binary
  first-body is overload-loop (name, "Int", rows)
  second-body is overload-loop (name, "String", second-call)
  unary is name concat "-unary"
  pair is name concat "-binary"
  nil is Empty String
  signature is (single-word "String") prepend "->" prepend ")" prepend "Int" prepend ":" prepend param prepend "("
  first is overload-body (put-row (nil prepend unary prepend "is" prepend "fn", signature), param, actions, first-body)
  second-head is put-tokens (first prepend pair prepend "is" prepend "fn", frame)
  typed is put-row (second-head prepend "->", single-word "String")
  second-definition is overload-body (put-row (typed, prefix), suffix, rest, second-body)
  out is overload-binding (overload-binding (second-definition, unary, rows), pair, second-call)
  a is fold-check (id-name param, "ok", fold-check (id-name name, "ok", id-name other))
  b is fold-check (a, "ok", generator-owner (other, suffix))
  c is fold-check (hd prefix, "  ", fold-check (consume-shape (" Int", other, tl prefix), "ok", third (tl prefix)))
  d is fold-check (c, other, fold-check (hd (more (tl prefix)), "+", b))
  owner is hd rows
  next is hd second-call
  first-check is fold-check (generator-owner (left, next), "ok", generator-owner (owner, right))
  owners is fold-check (first-check, "ok", generator-owner (owner, next))
  key is " ( " concat left concat " , " concat right concat " )"
  f is fold-check (row-key (first-row final), key, fold-check (hd (later-rows final), "", owners))
  check is usable (hd first, usable (hd second-definition, fold-check (f, "ok", d)))
  check
    = "ok" then ordered (put-row (out, first-row final))
    otherwise nil

overload-plan is fn ((name : String, param : String, shape : String, actions : List String, rows : List String)) -> List String
  header is first-row rows
  frame is more header
  other is second frame
  suffix is third (more frame)
  fields is " ( " concat other concat " : Int , " concat suffix concat " : String )"
  yield-rows is later-rows rows
  resumes is later-rows yield-rows
  returns is later-rows resumes
  parts is body-parts (later-rows returns)
  a is fold-check (hd header, name, fold-check (second header, "is", row-key frame))
  b is fold-check (a, fields, row-key (first-row yield-rows))
  c is fold-check (b, "    yields String", row-key (first-row resumes))
  d is fold-check (c, "    resumes Unit", row-key (first-row returns))
  valid is fold-check (d, "    -> String", shape)
  valid
    = " Int. Int. String" then overload-pair (name, param, actions, header, before-tokens parts, after-tokens parts)
    otherwise Empty String

ordinary-generator is fn ((name : String, param : String, input : List String, ty : List String, result : List String, actions : List String, rows : List String)) -> List String
  form is third rows
  form
    = "fn" then function-plan (name, param, input, ty, result, actions, rows)
    = "generator" then overload-plan (name, param, (row-key input) concat "." concat (row-key ty) concat "." concat (row-key result), actions, rows)
    otherwise direct-plan (name, param, input, ty, result, actions, rows)

generator-plan is fn ((name : String, param : String, input : List String, ty : List String, result : List String, actions : List String, rows : List String)) -> List String
  shape is (row-key input) concat "." concat (row-key ty) concat "." concat (row-key result)
  first is hd (more actions)
  first
    = "Enum" then local-generator (name, param, shape, actions, rows)
    otherwise ordinary-generator (name, param, input, ty, result, actions, rows)

custom-sequence is fn ((header : List String, rows : List String)) -> List String
  fields is tl (more header)
  input is ordered (tl (ordered (skip-two fields)))
  yields-row is first-row rows
  resume-rows is later-rows rows
  return-rows is later-rows resume-rows
  result-row is first-row return-rows
  parts is body-parts (later-rows return-rows)
  a is fold-check (second header, "is", fold-check (hd (more header), "(", second fields))
  resumes-row is first-row resume-rows
  mode is fold-check (hd resumes-row, "  ", row-key (tl resumes-row))
  b is fold-check (a, ":", fold-check (hd (ordered header), ")", mode))
  c is fold-check (b, " resumes Unit", fold-check (hd yields-row, "  ", second yields-row))
  d is fold-check (c, "yields", fold-check (hd result-row, "  ", second result-row))
  d
    = "->" then generator-plan (hd header, hd fields, input, skip-two yields-row, skip-two result-row, before-tokens parts, after-tokens parts)
    otherwise Empty String

enum-plan is fn ((declaration : List String, plan : List String)) -> List String
  flag is hd plan
  flag
    = "//recursive" then ordered (put-tokens (ordered plan, declaration))
    otherwise put-tokens (plan, put-row (Empty String, declaration))

enum-sequence is fn ((tokens : List String, rows : List String)) -> List String
  kind is third rows
  kind
    = "generator" then enum-plan (first-row tokens, custom-sequence (first-row rows, later-rows rows))
    otherwise tokens

custom-source is fn (tokens : List String) -> List String
  kind is third tokens
  kind
    = "generator" then custom-sequence (first-row tokens, later-rows tokens)
    = "Enum" then enum-sequence (tokens, later-rows tokens)
    otherwise tokens

# TOPAL-COMPILER-GENERATOR-ITERATE-CONSTRUCT-001 and
# TOPAL-COMPILER-GENERATOR-UNFOLD-CONSTRUCT-001. A construction
# evaluates only the seed. The checked bodies are deliberately
# absent from the returned module when no traversal follows.
generator-display is fn ((body : String, globals : String)) -> String
  descriptor is "@generator.description = " concat (encode "<Generator Int Unit Unit>")
  text-result ("@generator.description", body, globals concat descriptor)

# Only the private tail of a fresh result is updated. The seed List
# is never used for storage. The empty path leaves the head null.
collection-start is fn (prefix : String) -> String
  prefix concat "%collection = alloca ptr, align 8
store ptr null, ptr %collection, align 8
"

collection-tail is fn (prefix : String) -> String
  prefix concat "%tail = phi ptr [%collection, %begin], [%link, %advance]
"

collection-entry is fn (prefix : String) -> String
  prefix concat "%entry = call ptr @cons(ptr %candidate, ptr null)
store ptr %entry, ptr %tail, align 8
%link = getelementptr ptr, ptr %entry, i64 1
"

collection-result is fn ((env : List String, body : String, globals : String)) -> String
  code is body concat "%list = load ptr, ptr %collection, align 8
"
  ordinary-result (env, "value", "j", "%list", code, globals)

# TOPAL-COMPILER-GENERATOR-UNFOLD-COLLECT-001. Specialize exactly
# the uncons step. Read a head and advance only after testing Empty.
uncons-loop is fn ((env : List String, value : String, body : String, globals : String)) -> String
  prefix is (collection-start body) concat "br label %begin
begin:
br label %unfold
unfold:
%seed = phi ptr [" concat value concat ", %begin], [%rest, %advance]
"
  loop is (collection-tail prefix) concat "%done = icmp eq ptr %seed, null
br i1 %done, label %finish, label %advance
advance:
%candidate = call ptr @left(ptr %seed)
"
  code is (collection-entry loop) concat "%rest = call ptr @r(ptr %seed)
br label %unfold
finish:
"
  collection-result (env, code, globals)

unfold-use is fn ((env : List String, name : String, consumer : List String, value : String, body : String, globals : String)) -> String
  head is hd consumer
  form is fold-check (second consumer, name, fold-check (third consumer, "", head))
  observe is fold-check (second consumer, "", fold-check (head, name, "observe"))
  choice is form concat "." concat observe
  choice
    = "collect.bad" then uncons-loop (env, value, body, globals)
    = "bad.observe" then generator-display (body, globals)
    otherwise ""

uncons-step is fn ((source : String, line : List String)) -> String
  suffix is more line
  parameter is third suffix
  tail is more suffix
  a is fold-check (hd suffix, "unfold", fold-check (second suffix, "{", id-name parameter))
  b is fold-check (hd tail, "}", fold-check (second tail, "uncons", a))
  c is fold-check (third tail, parameter, fold-check (hd (more tail), "", b))
  d is fold-check (third line, source, fold-check (second line, "is", c))
  owner is hd line
  owner
    = source then "bad"
    otherwise fold-check (id-name owner, "ok", d)

unfold-program is fn ((env : List String, seed : List String, rows : List String)) -> String
  name is hd seed
  line is first-row rows
  rest is later-rows rows
  valid is fold-check (second (more seed), "is", fold-check (id-name name, "ok", uncons-step (name, line)))
  support is program-support seed
  init is expected-expression (env, skip-two (more seed), "", support, "0", "j")
  check is usable (support, fold-check (hd (later-rows rest), "", fold-check (expr-type init, "j", usable (expr-value init, valid))))
  check
    = "ok" then unfold-use (env, hd line, first-row rest, expr-value init, expr-code init, expr-data init)
    otherwise ""

# TOPAL-COMPILER-GENERATOR-ITERATE-COLLECT-001 and
# TOPAL-COMPILER-GENERATOR-ITERATE-FOREACH-001. Typecheck each
# operation in an independent scope. The next expression is placed
# after the action, on the accepted edge only.
iteration-expression is fn ((env : List String, tokens : List String, data : String, stamp : String, expected : String)) -> (String, String, String, String, String)
  item is second tokens
  valid is fold-check (hd tokens, "{", fold-check (third tokens, "}", id-name item))
  scope is (map-field (env, item, "%candidate")) prepend "//block"
  expr is simple-expr (scope, more tokens, "", data, stamp)
  check is fold-check (expr-type expr, expected, usable (expr-value expr, valid))
  check
    = "ok" then expr
    otherwise ("bad", "", "", "", "")

iteration-header is fn ((kind : String, value : String, body : String)) -> String
  start is "br label %begin
begin:
br label %iterate
iterate:
%candidate = phi ptr [" concat value concat ", %begin], [%successor, %advance]
"
  kind
    = "collect" then collection-tail ((collection-start body) concat start)
    otherwise body concat start

iteration-output is fn ((env : List String, kind : String, code : String, globals : String)) -> String
  kind
    = "collect" then collection-result (env, code, globals)
    = "foreach" then text-result ("@unit", code, globals)
    otherwise ""

iteration-code is fn ((env : List String, kind : String, prefix : String, predicate : String, action : String, next : String, value : String, data : String)) -> String
  code is prefix concat "%accepted = icmp ne ptr " concat predicate concat ", null
br i1 %accepted, label %visit, label %finish
visit:
" concat action concat "br label %advance
advance:
" concat next concat "%successor = freeze ptr " concat value concat "
br label %iterate
finish:
"
  iteration-output (env, kind, code, data)

iteration-discard is fn ((ty : String, value : String, body : String, globals : String, stamp : String)) -> (String, String, String, String, String)
  ty
    = "i" then ("u", "@unit", body, globals, stamp)
    otherwise ("bad", "", "", "", "")

iteration-action is fn ((env : List String, kind : String, tokens : List String, data : String, stamp : String)) -> (String, String, String, String, String)
  kind
    = "collect" then ("u", "@unit", collection-entry "", data, stamp)
    = "observe" then ("u", "@unit", "", data, stamp)
    otherwise iteration-discard (iteration-expression (env, tokens, data, stamp, "i"))

iteration-support is fn ((kind : String, next : List String, predicate : List String, action : List String)) -> String
  steps is put-tokens (ordered next, predicate)
  kind
    = "observe" then "dormant"
    otherwise program-support (ordered (put-tokens (steps, action)))

iterate-prefix is fn ((env : List String, seed : String, kind : String, next : List String, predicate : List String, action : List String)) -> String
  start is simple-expr (env, single-word seed, "", "", "0")
  test is iteration-expression (env, predicate, expr-data start, expr-stamp start, "b")
  visit is iteration-action (env, kind, action, expr-data test, expr-stamp test)
  step is iteration-expression (env, next, expr-data visit, expr-stamp visit, "i")
  prefix is iteration-header (kind, expr-value start, expr-code start)
  check is (expr-type start) concat (expr-type test) concat (expr-type visit) concat (expr-type step)
  support is iteration-support (kind, next, predicate, action)
  valid is usable (support, fold-check (check, "ibui", kind))
  valid
    = "observe" then generator-display (expr-code start, expr-data start)
    = "bad" then ""
    otherwise iteration-code (env, kind, prefix concat (expr-code test), expr-value test, expr-code visit, expr-code step, expr-value step, support concat (expr-data step))

iterate-open is fn ((env : List String, seed : String, next : List String)) -> String
  start is simple-expr (env, single-word seed, "", "", "0")
  step is iteration-expression (env, next, expr-data start, expr-stamp start, "i")
  valid is (expr-type start) concat (expr-type step)
  valid
    = "ii" then generator-display (expr-code start, expr-data start)
    otherwise ""

# Grouping belongs to the source pipeline, not the anonymous body.
ungroup is fn (tokens : List String) -> List String
  reversed is ordered tokens
  pair is fold-check (hd tokens, "(", hd reversed)
  pair
    = ")" then tl (ordered (tl reversed))
    otherwise Empty String

bounded-iteration is fn ((env : List String, kind : String, pipeline : List String, action : List String)) -> String
  seed is hd pipeline
  parts is cut-at (skip-two pipeline, "take-while")
  first is before-tokens parts
  steps is ungroup first
  predicate is ungroup (after-tokens parts)
  checked is fold-check (second pipeline, "iterate", usable (integer-value seed, kind))
  select is (split-remaining parts) concat "." concat checked
  select
    = "take-while.observe" then iterate-open (env, seed, first)
    = ".observe" then iterate-prefix (env, seed, kind, steps, predicate, action)
    = ".collect" then iterate-prefix (env, seed, kind, steps, predicate, action)
    = ".foreach" then iterate-prefix (env, seed, kind, steps, predicate, action)
    otherwise ""

iteration-consumer is fn ((env : List String, owner : String, pipeline : List String, rows : List String)) -> String
  line is first-row rows
  rest is later-rows rows
  body is first-row rest
  tail is later-rows rest
  result is hd line
  loop is tl (more line)
  item is second loop
  a is fold-check (second line, "is", fold-check (third line, owner, generator-owner (owner, result)))
  b is fold-check (hd (more line), "foreach", fold-check (hd loop, "{", fold-check (third loop, "}", a)))
  c is fold-check (hd (more loop), "", fold-check (hd body, "  ", fold-check (second body, "_", b)))
  d is fold-check (third body, "is", fold-check (row-key (first-row tail), " " concat result, c))
  valid is fold-check (hd (later-rows tail), "", d)
  action is (more body) prepend "}" prepend item prepend "{"
  valid
    = "ok" then bounded-iteration (env, "foreach", pipeline, action)
    otherwise ""

iterate-result is fn ((env : List String, head : String, tokens : List String)) -> String
  head
    = "collect" then bounded-iteration (env, "collect", ungroup (tl tokens), Empty String)
    otherwise bounded-iteration (env, "observe", tokens, Empty String)

iterate-program is fn ((env : List String, line : List String, rows : List String)) -> String
  name is hd line
  first is third line
  valid is fold-check (second line, "is", id-name name)
  same is fold-check (row-key (first-row rows), " " concat name, hd (later-rows rows))
  shape is valid concat "." concat same
  shape
    = "ok." then iterate-result (env, first, skip-two line)
    = "ok.bad" then iteration-consumer (env, name, skip-two line, rows)
    otherwise ""

generation-env is fn (context : List String) -> List String
  scope is builtin-scope (language-scope (Empty String, context))
  scope prepend ".root" prepend (key-for "/function")

unfold-source is fn ((tokens : List String, context : List String)) -> String
  rest is later-rows tokens
  shape is fold-check (hd (more tokens), "Int", hd (more rest))
  shape
    = "unfold" then unfold-program (generation-env context, first-row tokens, rest)
    otherwise program-source (tokens, context)

generation-mode is fn ((second-word : String, head : String, next : String, tail : String)) -> String
  collected is fold-check (head, "collect", fold-check (next, "(", tail))
  shape is second-word concat head
  shape
    = ":List" then "list"
    = "iscollect" then collected
    otherwise fold-check (second-word, "is", next)

# The private token represents ownership only. Carry the retained
# operand through an explicit hidden parameter, exactly as for a
# captured value. No target register assignment or stored callback.
generator-factory is fn ((factory : String, ty : String)) -> String
  factory
    = "-" then ""
    otherwise "define internal fastcc i32 @f." concat factory concat "(" concat (carrier ty) concat " %initial) {
ret i32 0
}
"

factory-application is fn ((factory : String, operand : String)) -> String
  factory
    = "-" then "%owned = freeze i32 0
"
    otherwise "%owned = call fastcc i32 @f." concat factory concat "(" concat operand concat ")
"

transfer-result is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String), frame : List String) -> String
  consumer is hd frame
  operand is second frame
  caller is third frame
  target-name is "@f." concat consumer
  output is carrier subject-ty
  returned is "define internal fastcc " concat output concat " " concat target-name concat "(i32 %token, " concat operand concat ") {
" concat body concat "ret " concat (typed-operand (subject-ty, value)) concat "
}
"
  call is caller concat "%returned = call fastcc " concat output concat " " concat target-name concat "(i32 %owned, " concat operand concat ")
"
  valid is fold-check (mode, "value", consumer)
  valid
    = "bad" then ""
    = "-" then ordinary-result (env, mode, subject-ty, value, caller concat body, globals)
    otherwise ordinary-result (env, mode, subject-ty, "%returned", call, globals concat returned)

transfer-body is fn ((pubs : List String, env : List String, mode : String, result-ty : String, subject-ty : String, value : String, body : String, globals : String, stamp : String, line : List String), frame : List String) -> String
  name is third frame
  factory is hd frame
  consumer is second frame
  ty is find-name (env, name)
  operand is typed-operand (ty, "%x." concat name)
  caller is body concat (factory-application (factory, operand))
  data is globals concat (generator-factory (factory, ty))
  initial is (pubs, env, mode, result-ty, subject-ty, value, "", data, stamp, line)
  rows is more frame
  final is rows fold initial { state, x } state file-step x
  valid is fold-check (mode, "root", usable (ty, "ok"))
  valid
    = "ok" then final transfer-result ((single-word caller) prepend operand prepend consumer)
    otherwise ""

transfer-module is fn ((tokens : List String, context : List String)) -> String
  rows is more tokens
  parts is line-parts rows
  first is before-tokens parts
  support is program-support rows
  scope is generation-env context
  init is (scope, scope, "root", "root", "", "", "", support, "0", Empty String)
  frame is (after-tokens parts) prepend (hd first) prepend (third tokens) prepend (second tokens)
  prefix is put-row (Empty String, first)
  argument is (ordered prefix) fold init { state, x } state file-step x
  support
    = "" then ""
    otherwise argument transfer-body frame

generation-body is fn ((tokens : List String, context : List String)) -> String
  rest is more tokens
  mode is generation-mode (second tokens, third tokens, hd rest, third rest)
  mode
    = "iterate" then iterate-program (generation-env context, first-row tokens, later-rows tokens)
    = "list" then unfold-source (tokens, context)
    otherwise program-source (tokens, context)

# TOPAL-COMPILER-GENERATOR-CLOSE-HANDLER-001. The lexical Error
# domain is root. Keep the declaration on the plan independently.
# Only a named handler observes the failure, so an effect-free
# discarded close needs no Error storage.
close-action is fn ((choice : String, row : String, column : String)) -> String
  choice
    = "discard" then ""
    otherwise "%closed = call ptr @result.error(ptr @generator.domain, i32 0, i64 " concat row concat ", i64 " concat column concat ")
%failure = call ptr @r(ptr %closed)
%code = getelementptr %topal.ErrorStorage, ptr %failure, i32 0, i32 1
%generator.closed = load i32, ptr %code, align 4
"

close-support is fn (choice : String) -> String
  choice
    = "discard" then ""
    otherwise (arithmetic-failures "") concat "@generator.domain = " concat (encode "root")

cleanup-action is fn ((action : String, callee : String, tag : String)) -> String
  callee
    = "" then action
    otherwise action concat "%selected = icmp eq i32 %generator.closed, 0
br i1 %selected, label %cleanup, label %done
cleanup:
call fastcc void @local." concat callee concat "(i32 " concat tag concat ")
br label %done
done:
"

cleanup-support is fn (callee : String) -> String
  callee
    = "" then ""
    otherwise "define internal fastcc void @local." concat callee concat "(i32 %choice) noinline {
ret void
}
"

abandon-module is fn (tokens : List String) -> String
  function is "@f." concat (second tokens)
  kind is third tokens
  parts is more tokens
  provenance is tl parts
  choice is second provenance
  location is more provenance
  callee is second location
  action is cleanup-action (close-action (choice, third provenance, hd location), callee, third location)
  support is "@initial = " concat (hd parts) concat (close-support choice) concat (cleanup-support callee)
  body is "define internal fastcc void " concat function
  end is ") {
" concat action concat "ret void
}
"
  caller is "call fastcc void " concat function
  kind
    = "local" then text-result ("@unit", caller concat "(ptr @initial)
", support concat body concat "(ptr %initial" concat end)
    = "parameter" then text-result ("@unit", "%initial = freeze ptr @initial
" concat caller concat "(i32 0)
", support concat body concat "(i32 %owned" concat end)
    otherwise ""

# Each inlined action is the checked discard of String character.
# The conversion preserves its input descriptor. Keep the ordered
# SSA bindings even though the action has no machine side effects.
cluster-bind is fn ((globals : String, body : String, stamp : String), item : String) -> (String, String, String)
  label is "cluster." concat stamp
  data is globals concat "@" concat label concat " = " concat (encode item)
  code is body concat "%" concat label concat " = freeze ptr @" concat label concat "
"
  (data, code, increment stamp)

cluster-definitions is fn ((globals : String, body : String, stamp : String)) -> String
  globals

cluster-actions is fn ((globals : String, body : String, stamp : String)) -> String
  body

cluster-literal is fn (literal : String) -> String
  literal
    = "/empty-string" then "@empty"
    otherwise "@initial"

cluster-initial is fn (literal : String) -> String
  literal
    = "/empty-string" then ""
    otherwise "@initial = " concat literal

# TOPAL-COMPILER-STRING-CHARACTERS-CLOSE-001 and
# TOPAL-COMPILER-STRING-CHARACTERS-PARAMETER-001. A transferred
# but unused root.characters continuation closes at Unit return.
# The observation token represents ownership only. Close requires
# no generated action for this builtin with no allocated state.
cluster-parameter is fn ((name : String, globals : String, body : String, caller : String)) -> String
  declaration is "define internal fastcc void @f." concat name concat "(i32 %owned) {
" concat body concat "ret void
}
"
  call is caller concat "call fastcc void @f." concat name concat "(i32 %token)
"
  text-result ("@unit", call, globals concat declaration)

cluster-factory is fn ((name : String, globals : String, source : String, body : String)) -> String
  declaration is "define internal fastcc i32 @f." concat name concat "(ptr %source) {
ret i32 0
}
"
  call is "%token = call fastcc i32 @f." concat name concat "(ptr %source)
"
  text-result ("@unit", source concat call concat body, globals concat declaration)

cluster-program is fn ((mode : String, name : String, literal : String, items : List String)) -> String
  initial is (cluster-initial literal, "", "0")
  final is items fold initial { state, x } state cluster-bind x
  data is cluster-definitions final
  actions is cluster-actions final
  source is "%source = freeze ptr " concat (cluster-literal literal) concat "
"
  owner is source concat "%token = freeze i32 0
"
  mode
    = "parameter" then cluster-parameter (name, data, actions, owner)
    = "factory" then cluster-factory (name, data, source, actions)
    = "named" then text-result ("@unit", owner concat actions, data)
    = "direct" then text-result ("@unit", source concat actions, data)
    otherwise ""

# TOPAL-COMPILER-STRING-CHARACTERS-COLLECT-001. Only an unchanged
# direct traversal can forward its one closed String descriptor.
cluster-checked is fn ((mode : String, name : String, literal : String, items : List String, context : List String)) -> String
  source is (single-word literal) prepend q"""q
  mode
    = "collect" then program-source (ordered (put-row (Empty String, source)), context)
    = "close" then cluster-parameter (name, cluster-initial literal, "", "%source = freeze ptr " concat (cluster-literal literal) concat "
%token = freeze i32 0
")
    otherwise cluster-program (mode, name, literal, items)

cluster-source is fn ((mode : String, name : String, arg : List String, context : List String)) -> String
  literal is second arg
  raw is find-name (skip-two context, "/utf/" concat literal)
  items is closed-clusters raw
  valid is fold-check (hd arg, q"""q, fold-check (third arg, "", hd items))
  valid
    = "ok" then cluster-checked (mode, name, literal, tl items, context)
    otherwise ""

cluster-owner is fn (tokens : List String) -> String
  owner is hd tokens
  typed is row-key (tl tokens)
  status is generator-owner ("characters", owner)
  typed
    = "" then status
    = " : Generator Character Unit Unit" then status
    otherwise "bad"

cluster-binding is fn ((producer : String, line : List String)) -> List String
  parts is cut-at (line, "is")
  call is after-tokens parts
  owner is hd line
  a is fold-check (hd call, producer, cluster-owner (before-tokens parts))
  valid is fold-check (a, "ok", generator-owner (producer, owner))
  valid
    = "ok" then (tl call) prepend owner
    otherwise Empty String

cluster-loop is fn ((mode : String, name : String, binding : List String, rows : List String, context : List String)) -> String
  owner is hd binding
  action is generator-consumer (single-word "Character", owner, rows)
  check is usable (owner, hd action)
  check
    = "_" then cluster-source (mode, name, tl binding, context)
    otherwise ""

direct-characters is fn ((line : List String, rest : List String, context : List String)) -> String
  tail is more line
  literal is (single-word (third line)) prepend (second line)
  final is fold-check (hd rest, "", row-key tail)
  loop is put-row (Empty String, tail prepend "characters")
  rows is ordered (put-tokens (loop, rest))
  final
    = " collect String" then cluster-source ("collect", "", literal, context)
    otherwise cluster-loop ("direct", "", literal prepend "characters", rows, context)

# TOPAL-COMPILER-STRING-CHARACTERS-RESULT-001. A factory must
# transfer a fresh generator derived from its sole String parameter.
factory-characters is fn ((name : String, param : String, body : List String, rows : List String, context : List String)) -> String
  source is fold-check (hd body, "  ", row-key (tl body))
  binding is cluster-binding (name, first-row rows)
  signature is " characters " concat param
  source
    = signature then cluster-loop ("factory", name, binding, later-rows rows, context)
    otherwise ""

cluster-transfer is fn ((mode : String, name : String, rows : List String, context : List String)) -> String
  binding is cluster-binding ("characters", first-row rows)
  owner is hd binding
  rest is later-rows rows
  call is first-row rest
  a is fold-check (hd call, name, fold-check (second call, owner, third call))
  b is fold-check (hd (later-rows rest), "", generator-owner (name, owner))
  valid is fold-check (a, "", b)
  valid
    = "ok" then cluster-source (mode, name, tl binding, context)
    otherwise ""

cluster-consume is fn ((name : String, param : String, body : List String, rows : List String, context : List String)) -> String
  action is first-row rows
  arg is put-row (put-row (Empty String, body), action)
  loop is transfer-use (param, single-word "Unit", ordered arg, param)
  accepted is generator-consumer (single-word "Character", param, loop)
  valid is hd accepted
  valid
    = "_" then cluster-transfer ("parameter", name, later-rows rows, context)
    otherwise ""

cluster-function is fn ((name : String, param : String, header : List String, rows : List String, context : List String)) -> String
  body is first-row rows
  tail is later-rows rows
  shape is transfer-shape (header, single-word "String", " Generator Character Unit Unit", single-word "Unit")
  close is unit-action (body, "  ")
  key is shape concat close
  key
    = "factorybad" then factory-characters (name, param, body, tail, context)
    = "consumerok" then cluster-transfer ("close", name, tail, context)
    = "consumerbad" then cluster-consume (name, param, body, tail, context)
    otherwise ""

character-declaration is fn ((key : String, name : String, param : String, line : List String, rows : List String, context : List String)) -> String
  key
    = "ok" then cluster-function (name, param, line, rows, context)
    otherwise cluster-loop ("named", "", cluster-binding ("characters", line), rows, context)

character-rows is fn ((line : List String, rows : List String, context : List String)) -> String
  name is hd line
  param is transfer-parameter line
  shape is fold-check (name, "characters", "direct")
  key is usable (param, generator-owner ("characters", name))
  shape
    = "direct" then direct-characters (line, rows, context)
    otherwise character-declaration (key, name, param, line, rows, context)

character-unit is fn ((tokens : List String, context : List String)) -> String
  specialized is character-rows (first-row tokens, later-rows tokens, context)
  specialized
    = "" then generation-body (tokens, context)
    otherwise specialized

character-route is fn ((tokens : List String, context : List String)) -> String
  enabled is find-name (skip-two context, "/graphemes")
  enabled
    = "yes" then character-unit (tokens, context)
    otherwise generation-body (tokens, context)

# Both wrappers own a distinct aligned enum box. In a present
# Optional the first word points to the box. In a successful Result
# the first word is the zero discriminator and the second is the box.
recursive-values is fn (family : String) -> String
  llvm"define internal fastcc {ptr,ptr} @recursive.make(i32 %tag) {
  %optional.box = call ptr @reserve(i64 4)
  store i32 %tag, ptr %optional.box, align 4
  %some = call ptr @cons(ptr %optional.box, ptr null)
  %result.box = call ptr @reserve(i64 4)
  store i32 %tag, ptr %result.box, align 4
  %ok = call ptr @cell(ptr null, ptr %result.box)
  store i64 0, ptr %ok, align 8
  %one = insertvalue {ptr,ptr} poison, ptr %some, 0
  %both = insertvalue {ptr,ptr} %one, ptr %ok, 1
  ret {ptr,ptr} %both
}
define internal fastcc i1 @recursive.equal({ptr,ptr} %a, {ptr,ptr} %b) {
  %x = extractvalue {ptr,ptr} %a, 0
  %y = extractvalue {ptr,ptr} %b, 0
  %p = extractvalue {ptr,ptr} %a, 1
  %q = extractvalue {ptr,ptr} %b, 1
  %left.some = icmp ne ptr %x, null
  %right.some = icmp ne ptr %y, null
  %both.some = and i1 %left.some, %right.some
  %left.tag = load i64, ptr %p, align 8
  %right.tag = load i64, ptr %q, align 8
  %left.ok = icmp eq i64 %left.tag, 0
  %right.ok = icmp eq i64 %right.tag, 0
  %both.ok = and i1 %left.ok, %right.ok
  %present = and i1 %both.some, %both.ok
  br i1 %present, label %payload, label %mismatch
payload:
  %l = call ptr @left(ptr %x)
  %r = call ptr @left(ptr %y)
  %lt = load i32, ptr %l, align 4
  %rt = load i32, ptr %r, align 4
  %same = icmp eq i32 %lt, %rt
  br i1 %same, label %result, label %mismatch
result:
  %c = call ptr @r(ptr %p)
  %d = call ptr @r(ptr %q)
  %ct = load i32, ptr %c, align 4
  %dt = load i32, ptr %d, align 4
  %equal = icmp eq i32 %ct, %dt
  ret i1 %equal
mismatch:
  ret i1 false
}
define internal fastcc ptr @recursive.text({ptr,ptr} %both) {
  %some = extractvalue {ptr,ptr} %both, 0
  %ok = extractvalue {ptr,ptr} %both, 1
  %a = call ptr @left(ptr %some)
  %b = call ptr @r(ptr %ok)
  %x = load i32, ptr %a, align 4
  %y = load i32, ptr %b, align 4
  %l = call ptr @"llvm concat family concat ".text(i32 %x)
  %r = call ptr @" concat family concat ".text(i32 %y)
  %shown = call ptr @join(ptr @some.text, ptr %l)
  %first = call ptr @join(ptr @opening, ptr %shown)
  %sep = call ptr @join(ptr %first, ptr @separator)
  %next = call ptr @join(ptr %sep, ptr %r)
  %end = call ptr @join(ptr %next, ptr @closing)
  ret ptr %end
}
"

recursive-program is fn ((family : String, names : List String, initial : String, compared : String, last : String)) -> String
  code is identity-display (family, "", names)
  start is "  %captured = alloca {ptr,ptr}, align 8
  %yielded = alloca {ptr,ptr}, align 8
  %initial = call fastcc {ptr,ptr} @recursive.make(i32 " concat initial concat ")
  store {ptr,ptr} %initial, ptr %captured, align 8
  %owner = freeze i32 1
  br label %suspend
suspend:
  store {ptr,ptr} %initial, ptr %yielded, align 8
  %operand = call fastcc {ptr,ptr} @recursive.make(i32 " concat compared concat ")
  %discarded = call fastcc i1 @recursive.equal({ptr,ptr} %initial, {ptr,ptr} %operand)
  br label %resume
resume:
  %final = call fastcc {ptr,ptr} @recursive.make(i32 " concat last concat ")
  %rendered = call fastcc ptr @recursive.text({ptr,ptr} %final)
"
  text-result ("%rendered", start, code concat (recursive-values family))

# This direction has an intentionally closed vocabulary. Check
# declaration identity and ordinals before constructing the boxes.
recursive-module is fn (tokens : List String) -> String
  args is tl (more tokens)
  decl is more args
  env is enum-declaration (Empty String, decl)
  family is find-name (env, "/type/" concat (hd decl))
  initial is find-name (env, "/index/" concat (hd args))
  compared is find-name (env, "/index/" concat (second args))
  last is find-name (env, "/index/" concat (third args))
  key is "//enum/" concat family
  labels is env fold (key, "", Empty String) { state, x } state enum-option x
  names is enum-options labels
  a is fold-check (family, "EChoice_", fold-check (row-key names, " First Second", initial))
  b is fold-check (a, "0", fold-check (compared, initial, last))
  valid is fold-check (third decl, "Enum", b)
  valid
    = "1" then recursive-program (family, names, initial, compared, last)
    otherwise ""

generation-source is fn ((tokens : List String, context : List String)) -> String
  first is hd tokens
  first
    = "//transfer" then transfer-module (tokens, context)
    = "//recursive" then recursive-module tokens
    = "//abandon" then abandon-module tokens
    otherwise character-route (tokens, context)

# TOPAL-COMPILER-FUNCTION-INTERFACE-001. Compare classifiers,
# independent of parameter spelling and operation order. Retain the
# nominal identity and the role-to-declaration map in the checked
# context. Only the implementation rows enter ordinary lowering.
role-shape is fn (line : List String) -> String
  nil is Empty String
  initial is ("open", nil, "", nil, "", "", "", "", "")
  final is (more line) fold initial { state, x } state sig-step x
  inputs is (signature-input final) concat "." concat (signature-right final)
  shape is inputs concat "/" concat (signature-output final)
  pattern is fold-check (second line, "is", fold-check (third line, "fn", id-name (hd line)))
  status is fold-check (pattern, "ok", fold-check (signature-ok final, "done", hd (more line)))
  status
    = "(" then shape
    otherwise ""

role-row is fn ((scope : List String, pending : List String, out : List String, phase : String, words : List String)) -> (List String, List String, List String, String, List String)
  nil is Empty String
  name is hd words
  key is "/role/" concat name
  shape is role-shape words
  required is find-name (scope, key)
  unique is find-name (scope, "/selected/" concat name)
  declared is fold-check (required, "", "shape")
  selected is fold-check (unique, "", fold-check (required, shape, usable (hd pending, "body")))
  mode is usable (shape, phase)
  next is (register-convention (scope, name, "fastcc ")) prepend ("root." concat name concat "/" concat shape) prepend (key-for ("/selected/" concat name))
  mode
    = "shape" then (scope prepend shape prepend (key-for key), pending prepend name, out, declared, nil)
    = "body" then (next, tl pending, put-row (out, words), selected, nil)
    otherwise (scope, pending, out, "bad", nil)

implementation-row is fn ((scope : List String, pending : List String, out : List String, phase : String, row : List String)) -> (List String, List String, List String, String, List String)
  head is hd row
  kept is put-row (out, row)
  nil is Empty String
  head
    = "  " then role-row (scope, pending, out, phase, tl row)
    = "    " then (scope, pending, put-row (out, (tl row) prepend "  "), phase, nil)
    = "      " then (scope, pending, put-row (out, (tl row) prepend "    "), phase, nil)
    otherwise (scope, pending, kept, "tail", nil)

interface-row is fn ((scope : List String, pending : List String, out : List String, phase : String, row : List String)) -> (List String, List String, List String, String, List String)
  nil is Empty String
  selected is fold-check (hd row, find-name (scope, "/interface"), fold-check (second row, "", usable (hd pending, "body")))
  mode is hd row
  mode
    = "  " then role-row (scope, pending, out, phase, tl row)
    otherwise (scope, pending, out, selected, nil)

interface-line is fn ((scope : List String, pending : List String, out : List String, phase : String, row : List String)) -> (List String, List String, List String, String, List String)
  phase
    = "shape" then interface-row (scope, pending, out, phase, row)
    = "body" then implementation-row (scope, pending, out, phase, row)
    otherwise (scope, pending, put-row (out, row), phase, Empty String)

interface-token is fn ((scope : List String, pending : List String, out : List String, phase : String, line : List String), token : String) -> (List String, List String, List String, String, List String)
  token
    = "
" then interface-line (scope, pending, out, phase, ordered line)
    otherwise (scope, pending, out, phase, line prepend token)

interface-end is fn ((scope : List String, pending : List String, out : List String, phase : String, line : List String)) -> String
  checked is fold-check (hd pending, "", fold-check (hd line, "", phase))
  context is scope prepend "" prepend "v0.1.0-0"
  checked
    = "body" then program-source (ordered out, context)
    = "tail" then program-source (ordered out, context)
    otherwise ""

interface-unit is fn ((tokens : List String, context : List String)) -> String
  header is first-row tokens
  name is hd header
  nil is Empty String
  version is fold-check (hd context, "v0.1.0-0", fold-check (second context, "", "shape"))
  valid is fold-check (enum-name name, "ok", fold-check (second header, "is", fold-check (hd (more header), "", version)))
  scope is (skip-two context) prepend name prepend (key-for "/interface")
  start is (scope, nil, nil, valid, nil)
  final is (later-rows tokens) fold start { state, x } state interface-token x
  interface-end final

declaration-module is fn ((tokens : List String, context : List String)) -> String
  form is third tokens
  form
    = "Interface" then interface-unit (tokens, context)
    otherwise generation-source (tokens, context)

versioned-module is fn ((tokens : List String, context : List String, label : String)) -> String
  module is declaration-module (tokens, context)
  module
    = "" then ""
    otherwise module concat "
; Topal " concat label concat ", Unicode 17.0.0
"

controlled-module is fn ((tokens : List String, issue : List String), context : List String) -> String
  label is context-label (hd context, second context)
  issue
    Empty then versioned-module (custom-source tokens, context, label)
    Entry (one, rest) then ""

# TOPAL-COMPILER-RANGE-SELECTION-001. Preserve the normalized
# literal only for closed String selection. Prefix the raw value
# so even empty text and private key spellings remain unambiguous.
# In normalized ASCII each grapheme consists of one byte.
ascii-indexable is fn (status : String, ch : String) -> String
  ch byte-count Utf8
    = 1 then status
    otherwise "bad"

remember-text is fn ((scope : List String, text : String)) -> List String
  state is (unicode-scalar-characters text) fold "ok" { prior, ch } prior ascii-indexable ("" concat ch)
  encoded-value is encode text
  key is "/literal/" concat encoded-value
  raw is scope prepend (":" concat text) prepend (key-for ("/utf/" concat encoded-value))
  state
    = "ok" then raw prepend (":" concat text) prepend (key-for key)
    otherwise raw

token-mode is fn ((env : List String, token : String)) -> (String, List String)
  token
    = "/text" then ("raw", env)
    otherwise ("", env)

literal-index is fn ((mode : String, env : List String), token : String) -> (String, List String)
  mode
    = "raw" then ("", remember-text (env, token))
    otherwise token-mode (env, token)

index-context is fn ((mode : String, env : List String)) -> List String
  env

index-scope is fn ((mode : String, raw : List String)) -> List String
  nil is Empty String
  mode
    = "characters" then (index-context (raw fold ("", nil) { state, x } state literal-index x)) prepend "yes" prepend (key-for "/graphemes")
    = "index" then index-context (raw fold ("", nil) { state, x } state literal-index x)
    otherwise nil

checked-source is fn ((revision : String, features : String, tokens : List String), raw : List String) -> String
  label is context-label (revision, features)
  mode is tokens fold "" { state, x } state needs-index x
  context is (index-scope (mode, raw)) prepend features prepend revision
  valid is usable (revision, label)
  valid
    = "bad" then ""
    otherwise (controlled tokens) controlled-module context

# TOPAL-SYN-STRING-001. After checking the rejected token stream,
# locate the selected word or delimiter in the source. Count normalized
# lines and scalar columns from one. The start of a tagged literal
# includes the tag, even when its closing delimiter spans later lines.
at-source is fn ((message : String, line : String, column : String)) -> String
  message concat "
 --> <stdin>:" concat (decimal line) concat ":" concat (decimal column) concat "
"

diagnostic-feature is fn ((revision : String, features : String)) -> List String
  revision
    = "" then Empty String
    otherwise (Empty String) prepend features prepend "features"

# Only seek a feature error after checking the actual file selection.
# The two paths distinguish a missing vocabulary item from a request
# for an unsupported feature, even if both words appear in the file.
feature-diagnostic is fn ((revision : String, features : String)) -> List String
  nil is Empty String
  selected is usable (revision, features)
  selected
    = "" then nil prepend "namespace"
    = "/bad" then nil
    = "lint" then nil
    otherwise diagnostic-feature (revision, features)

# TOPAL-MAP-COLLECT-001. Reuse the same closed literal evidence
# when locating the first rejected Map construction. An unknown
# key set never establishes that a duplicate exists.
map-source-proof is fn ((scope : List String, line : List String)) -> List String
  name is hd line
  parts is cut-at (skip-two line, "is")
  types is before-tokens parts
  source is (after-tokens parts) prepend name
  ty is binding-classifier (Empty String, types)
  check is fold-check (second line, ":", fold-check (third line, "List", ty))
  check
    = "j" then collection-proof (scope, name, source)
    = "H" then collection-proof (scope, name, source)
    otherwise scope

check-map-site is fn ((scope : List String, policy : String, source : String, count : String, found : String)) -> String
  prior is find-name (scope, "/unique/%x." concat source)
  duplicate is fold-check (policy, "reject", fold-check (prior, "duplicate", found))
  duplicate
    = "" then count
    otherwise found

map-site-word is fn ((scope : List String, line : List String, source : String, phase : String, count : String, found : String, x : String)) -> (List String, List String, String, String, String, String)
  phase
    = "start" then (scope, line prepend x, x, "policy", count, found)
    = "policy" then (scope, line prepend x, source, fold-check (x, "resolving", "end"), count, found)
    = "end" then (scope, line prepend x, "", "", count, check-map-site (scope, x, source, count, found))
    otherwise (scope, line prepend x, "", "", count, found)

map-site-step is fn ((scope : List String, line : List String, source : String, phase : String, count : String, found : String), x : String) -> (List String, List String, String, String, String, String)
  x
    = "
" then (map-source-proof (scope, ordered line), Empty String, "", "", count, found)
    = "collect-map" then (scope, line prepend x, "", "start", increment count, found)
    otherwise map-site-word (scope, line, source, phase, count, found, x)

map-site-end is fn ((scope : List String, line : List String, source : String, phase : String, count : String, found : String), site : List String) -> List String
  found
    = "" then site
    otherwise (Empty String) prepend "1" prepend found prepend "collision"

map-diagnostic is fn ((site : List String, tokens : List String)) -> List String
  nil is Empty String
  initial is (nil, nil, "", "", "", "")
  final is tokens fold initial { state, x } state map-site-step x
  final map-site-end site

map-report is fn ((site : List String, tokens : List String)) -> List String
  mode is fold-check (hd site, "namespace", mentions (tokens, "no", "reject"))
  mode
    = "yes" then map-diagnostic (site, tokens)
    otherwise site

# Recheck closed positions for diagnostics only. Track occurrences
# separately from the normalized token stream so comments and text
# never contribute a source location.
boundary-name is fn (x : String) -> String
  x
    = "insert-at" then x
    = "take" then x
    = "drop" then x
    = "split-at" then x
    = "remove" then x
    = "remove-indexes" then x
    otherwise ""

boundary-range is fn ((xs : List String, size : String)) -> String
  a is integer-value (second xs)
  op is third xs
  b is integer-value (hd (more xs))
  digits is fold-check (natural-digits a, "yes", fold-check (natural-digits b, "yes", hd xs))
  proven is usable (range-flags op, digits)
  proven
    = "(" then within-list (op range-start a, op range-stop b, size)
    otherwise ""

checked-boundary is fn ((n : String, size : String)) -> String
  digits is natural-digits n
  digits
    = "yes" then within-list ("0", n, size)
    otherwise ""

checked-index-number is fn ((n : String, size : String)) -> String
  digits is natural-digits n
  digits
    = "yes" then within-list (n, position-after n, size)
    otherwise ""

boundary-limit is fn ((xs : List String, op : String, size : String)) -> String
  n is integer-value (hd xs)
  status is usable (size, op)
  status
    = "bad" then ""
    = "remove-indexes" then boundary-range (xs, size)
    = "remove" then checked-index-number (n, size)
    otherwise checked-boundary (n, size)

next-boundary is fn ((scope : List String, line : List String, rest : List String, count : String, found : String, x : String)) -> (List String, List String, List String, String, String)
  x
    = "
" then (map-source-proof (scope, ordered line), Empty String, rest, count, found)
    otherwise (scope, line prepend x, rest, count, found)

boundary-check is fn ((scope : List String, line : List String, rest : List String, count : String, op : String)) -> (List String, List String, List String, String, String)
  size is find-name (scope, "/extent/%x." concat (hd line))
  check is boundary-limit (rest, op, size)
  check
    = "bad" then (scope, line, rest, count, count)
    otherwise (scope, line prepend op, rest, count, "")

boundary-token is fn ((scope : List String, line : List String, rest : List String, count : String, found : String), x : String) -> (List String, List String, List String, String, String)
  op is boundary-name x
  form is fold-check (found, "", op)
  form
    = "" then next-boundary (scope, line, tl rest, count, found, x)
    = "bad" then (scope, line, tl rest, count, found)
    otherwise boundary-check (scope, line, tl rest, increment count, x)

boundary-end is fn ((scope : List String, line : List String, rest : List String, count : String, found : String), site : List String) -> List String
  found
    = "" then site
    otherwise (Empty String) prepend "1" prepend found prepend "boundary"

check-boundaries is fn ((site : List String, tokens : List String)) -> List String
  initial is (Empty String, Empty String, tokens, "", "")
  final is tokens fold initial { state, x } state boundary-token x
  final boundary-end site

boundary-report is fn ((site : List String, tokens : List String)) -> List String
  active is tokens fold "" { state, x } sequence-present (state, boundary-name x)
  issue is fold-check (hd site, "namespace", active)
  issue
    = "yes" then check-boundaries (site, tokens)
    otherwise site

source-diagnostic is fn ((revision : String, features : String, tokens : List String)) -> List String
  issue is control-issue (controlled tokens)
  issue
    Empty then boundary-report (map-report (feature-diagnostic (revision, features), tokens), tokens)
    Entry (one, rest) then issue

found-site is fn ((message : String, line : String, column : String)) -> List String
  (Empty String) prepend (at-source (message, line, column)) prepend "found"

feature-site is fn ((requested : String, word : String, line : String, column : String, site : List String)) -> List String
  word
    = requested then found-site ("error[E-COMPILER-UNSUPPORTED]: the native compiler increment does not support the `" concat word concat "` language feature", line, column)
    otherwise site

namespace-site is fn ((word : String, symbol : String, site : List String)) -> List String
  eligible is fold-check (symbol, " ", word)
  eligible
    = "lang" then (Empty String) prepend "member"
    otherwise site

member-site is fn ((word : String, line : String, column : String)) -> List String
  word
    = "lint" then found-site ("error[E-LINT-VARIANT]: the `lang lint` namespace requires the `lint` language feature", line, column)
    otherwise (Empty String) prepend "namespace"

feature-open is fn ((site : List String, word : String)) -> List String
  word
    = "features" then (tl site) prepend "item"
    otherwise site

control-point is fn ((site : List String, point : String, seen : String, line : String, column : String)) -> List String
  nil is Empty String
  message is third site
  point
    = "keyword" then found-site (message, line, column)
    = "identity" then nil prepend message prepend "operation"
    otherwise nil prepend (increment seen) prepend message prepend (second site) prepend (hd site)

# Count only complete source words. Quoted and commented occurrences
# never consume an ordinal. A structured identity starts at its first
# component, after the operation and opening parenthesis.
control-position is fn ((site : List String, word : String, line : String, column : String)) -> List String
  seen is hd (more site)
  point is fold-check (seen, second site, hd site)
  word
    = "lang" then control-point (site, point, seen, line, column)
    otherwise site

control-component is fn ((site : List String, word : String, line : String, column : String)) -> List String
  word
    = "" then site
    otherwise found-site (second site, line, column)

collision-site is fn ((site : List String, word : String, line : String, column : String)) -> List String
  phase is fold-check (word, "collect-map", third site)
  requested is second site
  phase
    = requested then found-site ("error[E-MAP-KEY-COLLISION]: duplicate key with reject policy", line, column)
    = "bad" then site
    otherwise (Empty String) prepend (increment phase) prepend requested prepend "collision"

boundary-site is fn ((site : List String, word : String, line : String, column : String)) -> List String
  requested is second site
  phase is usable (boundary-name word, third site)
  phase
    = "bad" then site
    = requested then found-site ("error[E-LIST-BOUNDARY-OUT-OF-RANGE]: use a boundary no greater than the List length and an index strictly below it", line, column)
    otherwise (Empty String) prepend (increment phase) prepend requested prepend "boundary"

diagnostic-token is fn ((site : List String, word : String, symbol : String, line : String, column : String)) -> List String
  phase is hd site
  phase
    = "boundary" then boundary-site (site, word, line, column)
    = "collision" then collision-site (site, word, line, column)
    = "keyword" then control-position (site, word, line, column)
    = "identity" then control-position (site, word, line, column)
    = "operation" then (tl site) prepend "component"
    = "component" then control-component (site, word, line, column)
    = "namespace" then namespace-site (word, symbol, site)
    = "member" then member-site (word, line, column)
    = "features" then feature-open (site, word)
    = "item" then feature-site (second site, word, line, column, site)
    otherwise site

diagnostic-emitted is fn ((pending : String, frame : List String)) -> List String
  mode is hd frame
  mode
    = "literal" then skip-two frame
    = "tag" then more frame
    otherwise tl frame

# The source coordinates of words and opening parentheses are
# independent of layout and String literal coalescing. A punctuation
# event can also complete the preceding word on the same step.
word-position is fn ((sites : List String, word : String, row : String, col : String)) -> List String
  word
    = "" then sites
    otherwise sites prepend word prepend (decimal row) prepend (decimal col)

punctuation-site is fn ((sites : List String, token : String, line : String, column : String)) -> List String
  token
    = "(" then word-position (sites, token, line, column)
    otherwise sites

positions-at is fn ((tokens : List String, sites : List String, word : String, row : String, col : String, line : String, column : String)) -> List String
  next is word-position (sites, word, row, col)
  token is fold-check (second tokens, "/text", "quoted")
  token
    = "quoted" then sites
    otherwise punctuation-site (next, hd tokens, line, column)

diagnostic-point is fn ((mode : String, pending : String, tag : String, suffix : String, line : String, column : String, start-line : String, start-column : String, site : List String, symbol : String)) -> (String, String, String, String, String, String, String, String, List String)
  symbol
    = "
" then (mode, pending, tag, suffix, increment line, "1", start-line, start-column, site)
    otherwise (mode, pending, tag, suffix, line, increment column, start-line, start-column, site)

diagnostic-word is fn ((mode : String, pending : String)) -> String
  mode
    = "code" then pending
    otherwise ""

diagnostic-mode is fn ((pending : String, frame : List String)) -> String
  hd frame

diagnostic-pending is fn ((pending : String, frame : List String)) -> String
  diagnostic-word (hd frame, pending)

diagnostic-tag is fn ((pending : String, frame : List String)) -> String
  mode is hd frame
  mode
    = "literal" then second frame
    = "tag" then second frame
    otherwise ""

diagnostic-suffix is fn ((pending : String, frame : List String)) -> String
  mode is hd frame
  mode
    = "tag" then third frame
    otherwise ""

# Replay one transition with no retained output from earlier
# symbols, so only tokens emitted at this position are observed.
diagnostic-frame is fn ((mode : String, tag : String, suffix : String)) -> List String
  nil is Empty String
  mode
    = "literal" then nil prepend tag prepend mode
    = "tag" then nil prepend suffix prepend tag prepend mode
    otherwise nil prepend mode

emitted-site is fn ((tokens : List String, site : List String, mode : String, pending : String, symbol : String, row : String, col : String, line : String, column : String)) -> List String
  phase is hd site
  phase
    = "positions" then (positions-at (tokens, tl site, diagnostic-word (mode, pending), row, col, line, column)) prepend phase
    otherwise diagnostic-token (site, pending, symbol, row, col)

source-site is fn ((tokens : List String, site : List String, mode : String, pending : String, symbol : String, row : String, col : String, line : String, column : String)) -> List String
  tokens
    Empty then site
    Entry (one, rest) then emitted-site (tokens, site, mode, pending, symbol, row, col, line, column)

diagnostic-start is fn ((mode : String, pending : String)) -> String
  mode
    = "code" then fold-check (pending, "", "start")
    = "start" then "start"
    = "indent" then "start"
    otherwise ""

diagnostic-step is fn ((mode : String, pending : String, tag : String, suffix : String, line : String, column : String, start-line : String, start-column : String, site : List String), symbol : String) -> (String, String, String, String, String, String, String, String, List String)
  next is (pending, diagnostic-frame (mode, tag, suffix)) lex-step symbol
  start is diagnostic-start (mode, pending)
  found is source-site (diagnostic-emitted next, site, mode, pending, symbol, start-line, start-column, line, column)
  start
    = "start" then diagnostic-point (diagnostic-mode next, diagnostic-pending next, diagnostic-tag next, diagnostic-suffix next, line, column, line, column, found, symbol)
    otherwise diagnostic-point (diagnostic-mode next, diagnostic-pending next, diagnostic-tag next, diagnostic-suffix next, line, column, start-line, start-column, found, symbol)

diagnostic-report is fn (site : List String) -> String
  phase is hd site
  phase
    = "found" then second site
    otherwise ""

diagnostic-end is fn ((mode : String, pending : String, tag : String, suffix : String, line : String, column : String, start-line : String, start-column : String, site : List String)) -> String
  message is at-source ("error[E-UNTERMINATED-STRING]: string literal has no matching closing delimiter", start-line, start-column)
  mode
    = "literal" then message
    = "tag" then message
    otherwise diagnostic-report site

compiler-diagnostic is fn (source : String) -> String
  site is source-diagnostic (selected-source (lex-source source))
  initial is ("start", "", "", "", "1", "1", "1", "1", site)
  text is source concat "
"
  final is (unicode-scalar-characters text) fold initial { state, ch } state diagnostic-step ("" concat ch)
  diagnostic-end final

position-list is fn ((mode : String, pending : String, tag : String, suffix : String, line : String, column : String, start-line : String, start-column : String, site : List String)) -> List String
  ordered (tl site)

constructor-position is fn ((out : List String, token : String, row : String, col : String)) -> List String
  token
    = "(" then out prepend token prepend "/make" prepend row prepend col
    otherwise out prepend token

power-position is fn ((out : List String, token : String, prior : List String)) -> List String
  token
    = "^" then out prepend token prepend "/power" prepend (second prior) prepend (third prior)
    otherwise out prepend token

checked-position is fn ((out : List String, token : String, row : String, col : String, marker : String)) -> List String
  valid is id-name token
  valid
    = "ok" then out prepend marker prepend row prepend col prepend token
    otherwise out prepend token

initializer-position is fn ((out : List String, token : String, row : String, col : String)) -> List String
  before is fold-check (second out, "Int", third out)
  before
    = ":" then checked-position (out, token, row, col, "/narrow")
    otherwise out prepend token

yield-position is fn ((out : List String, token : String, prior : List String)) -> List String
  binding is third out
  binding
    = "_" then out prepend token
    otherwise out prepend token prepend "/yield-site" prepend (second prior) prepend (third prior)

positioned-token is fn ((out : List String, token : String, row : String, col : String, prior : List String)) -> List String
  before is hd out
  before
    = "yield" then yield-position (out, token, prior)
    = "is" then initializer-position (out, token, row, col)
    = "Int" then checked-position (out, token, row, col, "/check")
    = "Nat" then checked-position (out, token, row, col, "/check")
    = "/" then out prepend "/site" prepend row prepend col prepend token
    = "%" then out prepend "/modulo" prepend row prepend col prepend token
    = "/%" then out prepend "/modulo" prepend row prepend col prepend token
    = "Rational" then constructor-position (out, token, row, col)
    otherwise power-position (out, token, prior)

# Retain the column of the actual operand when a named numeric
# constructor is used. Definition order is checked by the type pass.
constructor-site is fn ((names : List String, prior : String, before : String, earlier : String), x : String) -> (List String, String, String, String)
  key is prior concat "/" concat x
  key
    = "is/ModNat" then (names prepend "yes" prepend (key-for before), x, prior, before)
    = "is/ModInt" then (names prepend "yes" prepend (key-for before), x, prior, before)
    = "Int/constraint" then (names prepend "proof" prepend (key-for earlier), x, prior, before)
    = "Nat/constraint" then (names prepend "proof" prepend (key-for earlier), x, prior, before)
    = "Boolean/constraint" then (names prepend "proof" prepend (key-for earlier), x, prior, before)
    = "Rational/constraint" then (names prepend "proof" prepend (key-for earlier), x, prior, before)
    = "String/constraint" then (names prepend "proof" prepend (key-for earlier), x, prior, before)
    otherwise (names, x, prior, before)

site-names is fn ((names : List String, prior : String, before : String, earlier : String)) -> List String
  names

nominal-site is fn ((sites : List String, out : List String, prior : List String, names : List String, token : String)) -> List String
  known is find-name (names, hd out)
  tag is fold-check (token, "constraint", "declaration")
  site is fold-check (tag, "bad", known)
  site
    = "bad" then out prepend token
    = "yes" then checked-position (out, token, second sites, third sites, "/validate")
    = "proof" then checked-position (out, token, second sites, third sites, "/prove")
    otherwise positioned-token (out, token, second sites, third sites, prior)

# A dynamic infinity product reports the original operator site.
# Keep both the token and its position until overload selection.
source-operator is fn ((token : String, product : String)) -> String
  token
    = "zip-exact" then token
    otherwise product

located-token is fn ((sites : List String, out : List String, prior : List String, mode : String, token : String, names : List String)) -> List String
  product is fold-check (mode, "infinity", token)
  action is source-operator (token, product)
  action
    = "zip-exact" then out prepend token prepend "/zip" prepend (second prior) prepend (third prior)
    = "*" then out prepend token prepend "/product" prepend (second sites) prepend (third sites)
    otherwise nominal-site (sites, out, prior, names, token)

position-step is fn ((sites : List String, out : List String, prior : List String, mode : String, names : List String), token : String) -> (List String, List String, List String, String, List String)
  word is hd sites
  token
    = word then (more sites, located-token (sites, out, prior, mode, token, names), sites, mode, names)
    otherwise (sites, out prepend token, prior, mode, names)

position-end is fn ((sites : List String, out : List String, prior : List String, mode : String, names : List String)) -> List String
  sites
    Empty then ordered out
    Entry (one, rest) then Empty String

located-source is fn ((source : String, tokens : List String, mode : String)) -> List String
  nil is Empty String
  initial is ("start", "", "", "", "1", "1", "1", "1", nil prepend "positions")
  text is source concat "
"
  final is (unicode-scalar-characters text) fold initial { state, ch } state diagnostic-step ("" concat ch)
  constructors is tokens fold (nil, "", "", "") { state, token } state constructor-site token
  paired is tokens fold (position-list final, nil, nil, mode, site-names constructors) { state, token } state position-step token
  position-end paired

location-yield is fn (prior : String) -> String
  prior
    = "yes" then prior
    otherwise "suspended"

location-handler is fn (prior : String) -> String
  prior
    = "suspended" then "yes"
    otherwise prior

location-token is fn (prior : String, token : String) -> String
  token
    = "+Infinity" then "infinity"
    = "-Infinity" then "infinity"
    = "zip-exact" then "yes"
    = "yield" then location-yield prior
    = "Error" then location-handler prior
    = "Result" then "yes"
    otherwise prior

location-need is fn (prior : String, token : String) -> String
  prior
    = "infinity" then prior
    otherwise prior location-token token

source-tokens is fn (source : String, tokens : List String) -> List String
  needs is tokens fold "" { state, token } state location-need token
  needs
    = "yes" then located-source (source, tokens, needs)
    = "infinity" then located-source (source, tokens, needs)
    otherwise tokens

solve is fn (source : String) -> String
  raw is raw-source source
  (selected-source (source source-tokens (encode-tokens raw))) checked-source raw
