//! Lower checked bootstrap functions to LLVM. Source names never become IR.
use crate::check::{Expr, Function, Key, Program};
use std::collections::BTreeMap;
use std::fmt::Write;

pub const TARGET: &str = r#"target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-unknown-linux-gnu"
"#;

pub fn module(program: &Program) -> String {
    let mut emitter = Emitter {
        functions: &program.functions,
        ..Emitter::default()
    };
    let mut functions = String::new();
    for (index, function) in program.functions.iter().enumerate() {
        emitter.locals.clear();
        emitter.local_words = if function.result_fields.is_none() {
            32
        } else {
            0
        };
        let mut args = Vec::new();
        for &i in function.parameters.iter().flatten() {
            args.push(format!("ptr %a{i}"));
            emitter.locals.insert(i, format!("%a{i}"));
        }
        emitter.label("start");
        let destination = function.result_fields.map(|_| {
            args.push("ptr %out".into());
            "%out"
        });
        let value = emitter.lower_into(&function.body, destination);
        writeln!(
            functions,
            "define internal ptr @f{index}({}) {{\n{}  ret ptr {value}\n}}",
            args.join(", "),
            emitter.code
        )
        .unwrap();
        emitter.code.clear();
    }
    let (diagnostics, report) = program.reporter.map_or_else(
        || ("", String::new()),
        |index| {
            (
                "@topal_diagnostics_enabled = external hidden constant i8
declare void @topal_diagnostic(ptr) noreturn
",
                format!(
                    "  %empty = icmp eq i64 %bytes, 0
  %flag = load i8, ptr @topal_diagnostics_enabled, align 1
  %enabled = icmp ne i8 %flag, 0
  %report = and i1 %enabled, %empty
  br i1 %report, label %diagnose, label %done
diagnose:
  %detail = call ptr @f{index}(ptr %input)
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
                ),
            )
        },
    );
    format!(
        "{TARGET}{}
{}
{functions}
@topal_output_limit = external hidden constant i64
{diagnostics}define ptr @solve(ptr %input) {{
  %result = call ptr @f{}(ptr %input)
  %bytes = call i64 @size(ptr %result)
  %limit = load i64, ptr @topal_output_limit, align 8
  %fits = icmp ule i64 %bytes, %limit
  br i1 %fits, label %ok, label %fail
fail:
  call void @exhausted()
  unreachable
ok:
{report}  %text = call ptr @flat(ptr %result)
  ret ptr %text
}}
",
        emitter.constants,
        crate::runtime::SUPPORT,
        program.entry
    )
}

#[derive(Default)]
struct Emitter<'a> {
    functions: &'a [Function],
    constants: String,
    strings: BTreeMap<String, String>,
    code: String,
    block: String,
    locals: BTreeMap<usize, String>,
    local_words: usize,
    count: usize,
}

impl Emitter<'_> {
    fn fresh(&mut self) -> usize {
        self.count += 1;
        self.count
    }

    fn label(&mut self, label: &str) {
        label.clone_into(&mut self.block);
        writeln!(self.code, "{label}:").unwrap();
    }

    fn instruction(&mut self, operation: &str) -> String {
        let reg = format!("%v{}", self.fresh());
        writeln!(self.code, "  {reg} = {operation}").unwrap();
        reg
    }

    fn literal(&mut self, text: &str) -> String {
        // A shared descriptor also lets repeated joins of literal operands
        // reuse the same immutable node. Assign labels in encounter order.
        if let Some(name) = self.strings.get(text) {
            return name.clone();
        }
        let name = format!("@s{}", self.fresh());
        self.strings.insert(text.to_owned(), name.clone());
        let n = text.len();
        write!(
            self.constants,
            "{name} = private constant {{ i64, [{n} x i8] }} {{ i64 {n}, [{n} x i8] c\""
        )
        .unwrap();
        for b in text.bytes() {
            write!(self.constants, "\\{b:02X}").unwrap();
        }
        self.constants.push_str("\" }, align 8\n");
        name
    }

    fn field(&mut self, product: &str, index: usize) -> String {
        let address = self.instruction(&format!("getelementptr ptr, ptr {product}, i64 {index}"));
        self.instruction(&format!("load ptr, ptr {address}, align 8"))
    }

    // TOPAL-BOOT-COMP-001. Flatten only parameters the checker
    // destructures. Keep List operands intact. Evaluate products once.
    fn call(&mut self, index: usize, operands: &[Expr], into: Option<&str>) -> String {
        let mut args = Vec::new();
        let parameters = &self.functions[index].parameters;
        assert_eq!(parameters.len(), operands.len());
        for (slots, operand) in parameters.iter().zip(operands) {
            if slots.len() == 1 {
                args.push(format!("ptr {}", self.lower(operand)));
            } else if let Expr::Product(fields) = operand {
                assert_eq!(slots.len(), fields.len());
                for field in fields {
                    args.push(format!("ptr {}", self.lower(field)));
                }
            } else {
                let value = self.lower(operand);
                for i in 0..slots.len() {
                    args.push(format!("ptr {}", self.field(&value, i)));
                }
            }
        }
        if let Some(fields) = self.functions[index].result_fields {
            let local = into.is_none().then(|| self.temporary(fields)).flatten();
            args.push(format!(
                "ptr {}",
                into.or(local.as_deref()).unwrap_or("null")
            ));
        }
        self.instruction(&format!("call ptr @f{index}({})", args.join(", ")))
    }

    // TOPAL-BOOT-COMP-001. Each direct product-valued step receives
    // a private destination distinct from the initial value. No field
    // can retain the previous product itself. All fields are immutable
    // Strings or String Lists. The last result can outlive the fold.
    fn fold_destination(&mut self, step: &Expr) -> Option<String> {
        let Expr::Call(index, _) = step else {
            return None;
        };
        let fields = self.functions[*index].result_fields?;
        Some(self.product_storage(fields))
    }

    // Neither String nor List String can retain a product. In a function
    // returning either, reserve at most 32 pointer slots for once-entered
    // sites. Each has a distinct lifetime through the entire invocation.
    fn temporary(&mut self, fields: usize) -> Option<String> {
        self.local_words = self.local_words.checked_sub(fields)?;
        Some(self.instruction(&format!("alloca [{fields} x ptr], align 8")))
    }

    fn product_storage(&mut self, fields: usize) -> String {
        self.temporary(fields)
            .unwrap_or_else(|| self.instruction(&format!("call ptr @reserve(i64 {})", fields * 8)))
    }

    fn fold_step(&mut self, step: &Expr, destination: Option<&str>) -> String {
        // A step can run repeatedly and pass its result to the next
        // iteration. Never place an alloca in the loop, even for nested folds.
        let saved = std::mem::take(&mut self.local_words);
        let value = self.lower_into(step, destination);
        self.local_words = saved;
        value
    }

    fn lower(&mut self, expr: &Expr) -> String {
        self.lower_into(expr, None)
    }

    fn lower_into(&mut self, expr: &Expr, into: Option<&str>) -> String {
        match expr {
            Expr::Empty => "null".into(),
            Expr::Text(text) => self.literal(text),
            Expr::Value(index) => self.locals[index].clone(),
            Expr::Bind(index, value, body) => {
                let v = self.lower(value);
                self.locals.insert(*index, v);
                self.lower_into(body, into)
            }
            Expr::Field(value, index) => {
                let product = self.lower(value);
                self.field(&product, *index)
            }
            Expr::Prepend(tail, head) => {
                let rest = self.lower(tail);
                let item = self.lower(head);
                self.instruction(&format!("call ptr @cons(ptr {item}, ptr {rest})"))
            }
            Expr::Product(fields) => {
                // Later fields may still read the previous iteration.
                let values: Vec<_> = fields.iter().map(|field| self.lower(field)).collect();
                let bytes = fields.len() * 8;
                let product = match into {
                    Some(out) => {
                        self.instruction(&format!("call ptr @product(ptr {out}, i64 {bytes})"))
                    }
                    None => self.product_storage(fields.len()),
                };
                for (i, v) in values.iter().enumerate() {
                    let address =
                        self.instruction(&format!("getelementptr ptr, ptr {product}, i64 {i}"));
                    writeln!(self.code, "  store ptr {v}, ptr {address}, align 8").unwrap();
                }
                product
            }
            Expr::Concat(a, b) => {
                let left = self.lower(a);
                let right = self.lower(b);
                self.instruction(&format!("call ptr @join(ptr {left}, ptr {right})"))
            }
            Expr::Call(index, args) => self.call(*index, args, into),
            Expr::Match(subject, arms, fallback) => self.decision(subject, arms, fallback, into),
            Expr::Fold(text, initial, state, item, step) => {
                let input = self.lower(text);
                let input = self.instruction(&format!("call ptr @flat(ptr {input})"));
                let start = self.lower(initial);
                let destination = self.fold_destination(step);
                let size = self.instruction(&format!("load i64, ptr {input}, align 8"));
                let k = self.fresh();
                let before = self.block.clone();
                writeln!(self.code, "  br label %loop{k}").unwrap();
                self.label(&format!("loop{k}"));
                writeln!(self.code, "  %i{k} = phi i64 [0, %{before}], [%next{k}, %back{k}]\n  %state{k} = phi ptr [{start}, %{before}], [%step{k}, %back{k}]\n  %more{k} = icmp ult i64 %i{k}, {size}\n  br i1 %more{k}, label %body{k}, label %end{k}").unwrap();
                self.label(&format!("body{k}"));
                let scalar =
                    self.instruction(&format!("call ptr @character(ptr {input}, i64 %i{k})"));
                let width = self.instruction(&format!("load i64, ptr {scalar}, align 8"));
                self.locals.insert(*item, scalar);
                self.locals.insert(*state, format!("%state{k}"));
                let result = self.fold_step(step, destination.as_deref());
                writeln!(self.code, "  br label %back{k}").unwrap();
                self.label(&format!("back{k}"));
                writeln!(self.code, "  %step{k} = getelementptr i8, ptr {result}, i64 0\n  %next{k} = add i64 %i{k}, {width}\n  br label %loop{k}").unwrap();
                self.label(&format!("end{k}"));
                format!("%state{k}")
            }
            Expr::ListFold(list, initial, state, item, step) => {
                let input = self.lower(list);
                let start = self.lower(initial);
                let destination = self.fold_destination(step);
                let k = self.fresh();
                let before = self.block.clone();
                writeln!(self.code, "  br label %loop{k}").unwrap();
                self.label(&format!("loop{k}"));
                writeln!(self.code, "  %cell{k} = phi ptr [{input}, %{before}], [%next{k}, %back{k}]\n  %state{k} = phi ptr [{start}, %{before}], [%step{k}, %back{k}]\n  %more{k} = icmp ne ptr %cell{k}, null\n  br i1 %more{k}, label %body{k}, label %end{k}").unwrap();
                self.label(&format!("body{k}"));
                let head = self.instruction(&format!("load ptr, ptr %cell{k}, align 8"));
                self.locals.insert(*item, head);
                self.locals.insert(*state, format!("%state{k}"));
                let result = self.fold_step(step, destination.as_deref());
                writeln!(self.code, "  br label %back{k}").unwrap();
                self.label(&format!("back{k}"));
                writeln!(self.code, "  %step{k} = getelementptr i8, ptr {result}, i64 0\n  %tail{k} = getelementptr ptr, ptr %cell{k}, i64 1\n  %next{k} = load ptr, ptr %tail{k}, align 8\n  br label %loop{k}").unwrap();
                self.label(&format!("end{k}"));
                format!("%state{k}")
            }
        }
    }

    // The checker guarantees that a width test has only width keys.
    // Measure the subject once before choosing the first matching arm.
    fn decision(
        &mut self,
        subject: &Expr,
        arms: &[(Key, Expr)],
        fallback: &Expr,
        into: Option<&str>,
    ) -> String {
        let value = self.lower(subject);
        let value = if matches!(arms.first(), Some((Key::Width(_), _))) {
            self.instruction(&format!("call i64 @size(ptr {value})"))
        } else {
            value
        };
        let end = format!("done{}", self.fresh());
        let mut incoming = Vec::new();
        for (text, arm) in arms {
            let k = self.fresh();
            let test = self.test(&value, text);
            writeln!(self.code, "  br i1 {test}, label %yes{k}, label %no{k}").unwrap();
            self.label(&format!("yes{k}"));
            let result = self.lower_into(arm, into);
            incoming.push(format!("[{result}, %{}]", self.block));
            writeln!(self.code, "  br label %{end}").unwrap();
            self.label(&format!("no{k}"));
        }
        let result = self.lower_into(fallback, into);
        incoming.push(format!("[{result}, %{}]", self.block));
        writeln!(self.code, "  br label %{end}").unwrap();
        self.label(&end);
        self.instruction(&format!("phi ptr {}", incoming.join(", ")))
    }

    fn test(&mut self, value: &str, key: &Key) -> String {
        let word = match key {
            Key::Text(s) => self.literal(s),
            Key::Bound(index) => self.locals[index].clone(),
            Key::Width(n) => return self.instruction(&format!("icmp eq i64 {value}, {n}")),
            Key::Empty => return self.instruction(&format!("icmp eq ptr {value}, null")),
        };
        self.instruction(&format!("call i1 @equal(ptr {value}, ptr {word})"))
    }
}
