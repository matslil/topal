//! TOPAL-BOOT-COMP-001. Validate the whole private profile before lowering.
use std::collections::BTreeMap;
use topal_source::{SourceText, Span};
use topal_syntax::{
    AnonymousPattern, CallableKind, DecisionMatcher, Expression as E, FunctionClauses,
    FunctionParameter, Statement as S, TokenKind, lex, parse,
};

type Checked<T> = Result<T, String>;
#[derive(Clone, Debug, PartialEq, Eq)]
enum Type {
    Text,
    Character,
    Strings,
    Product(Vec<Self>),
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Revision {
    One,
    Two,
    Three,
    Four,
    Five,
    Six,
    Seven,
    Eight,
}

impl Revision {
    pub fn utf8(self) -> bool {
        !matches!(self, Self::One | Self::Two)
    }

    pub fn diagnostics(self) -> bool {
        matches!(self, Self::Five | Self::Six | Self::Seven | Self::Eight)
    }

    pub fn source_bytes(self) -> usize {
        if self == Self::Eight {
            2 << 20
        } else {
            1 << 20
        }
    }
}

#[derive(Debug, PartialEq, Eq)]
pub enum Key {
    Text(String),
    Bound(usize),
    Width(u8),
    Empty,
}

#[derive(Debug)]
pub struct Function {
    #[cfg(test)]
    pub name: String,
    /// Binding slots per operand, in declaration order. A destructured
    /// operand supplies one slot for each immediate field.
    pub parameters: Vec<Vec<usize>>,
    /// Only flat products of Strings and String Lists may be results.
    pub result_fields: Option<usize>,
    pub body: Expr,
}

#[derive(Debug)]
pub enum Expr {
    Empty,
    Text(String),
    Value(usize),
    Field(Box<Self>, usize),
    Product(Vec<Self>),
    Prepend(Box<Self>, Box<Self>),
    Concat(Box<Self>, Box<Self>),
    Call(usize, Vec<Self>),
    Match(Box<Self>, Vec<(Key, Self)>, Box<Self>),
    Bind(usize, Box<Self>, Box<Self>),
    Fold(Box<Self>, Box<Self>, usize, usize, Box<Self>),
    ListFold(Box<Self>, Box<Self>, usize, usize, Box<Self>),
}

pub struct Program {
    pub functions: Vec<Function>,
    pub entry: usize,
    pub reporter: Option<usize>,
}

type Names = BTreeMap<String, (Type, usize)>;
type Signature = (Vec<Type>, Type, usize);
struct Checker<'a> {
    revision: Revision,
    source: &'a SourceText,
    functions: BTreeMap<String, Signature>,
    next: usize,
}

#[cfg(test)]
pub fn check(source: &str) -> Checked<Program> {
    for_revision(source, Revision::Two)
}

pub fn for_revision(source: &str, revision: Revision) -> Checked<Program> {
    let source = SourceText::new(source).map_err(|e| e.message)?;
    let tokens = lex(&source);
    let mut depth = 0_u32;
    for token in &tokens.tokens {
        match token.kind {
            TokenKind::LeftParen | TokenKind::LeftBrace | TokenKind::LeftBracket => depth += 1,
            TokenKind::RightParen | TokenKind::RightBrace | TokenKind::RightBracket => {
                depth = depth.saturating_sub(1);
            }
            _ => {}
        }
        if depth > 64 {
            return Err("bootstrap nesting limit exceeded".into());
        }
    }
    let parsed = parse(&source, &tokens);
    if let Some(error) = parsed.diagnostics.first() {
        return Err(format!(
            "{} at byte {}: {}",
            error.code, error.span.start, error.message
        ));
    }
    let [
        S::LanguageSelection {
            version, features, ..
        },
        declarations @ ..,
    ] = &parsed.statements[..]
    else {
        return Err("expected explicit v0.1 language selection".into());
    };
    if source.slice(*version) != "v0.1" || !features.is_empty() {
        return Err("expected v0.1 without features".into());
    }
    let mut checker = Checker {
        revision,
        source: &source,
        functions: BTreeMap::new(),
        next: 0,
    };
    let mut functions = Vec::new();
    for declaration in declarations {
        functions.push(checker.function(declaration)?);
    }
    let Some((parameters, Type::Text, entry)) = checker.functions.get("solve") else {
        return Err("expected solve with a String result".into());
    };
    if parameters != &[Type::Text] {
        return Err("solve must take one String".into());
    }
    Ok(Program {
        functions,
        entry: *entry,
        reporter: match checker.functions.get("compiler-diagnostic") {
            Some((args, Type::Text, index)) if revision.diagnostics() && args == &[Type::Text] => {
                Some(*index)
            }
            _ => None,
        },
    })
}

impl Checker<'_> {
    fn name(&self, span: Span) -> Checked<String> {
        let name = self.source.slice(span);
        if !name.starts_with(|c: char| c.is_ascii_lowercase())
            || !name
                .bytes()
                .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'-')
            || matches!(
                name,
                "concat"
                    | "fold"
                    | "unicode-scalar-characters"
                    | "is"
                    | "then"
                    | "otherwise"
                    | "fn"
            )
            || self.functions.contains_key(name)
        {
            return Err(format!(
                "unsupported or repeated name {name} at byte {}",
                span.start
            ));
        }
        Ok(name.into())
    }

    fn bind(&mut self, names: &mut Names, span: Span, ty: Type) -> Checked<usize> {
        let name = self.name(span)?;
        let slot = self.next;
        self.next += 1;
        if names.insert(name.clone(), (ty, slot)).is_some() {
            return Err(format!("duplicate binding {name}"));
        }
        Ok(slot)
    }

    fn simple_type(&self, text: &str) -> Checked<Type> {
        match text.trim() {
            "String" => Ok(Type::Text),
            "List String" if self.revision != Revision::One => Ok(Type::Strings),
            _ => Err(format!("unsupported classifier {text}")),
        }
    }

    fn classifier(&self, span: Span) -> Checked<Type> {
        let text = self.source.slice(span).trim();
        if let Some(fields) = text.strip_prefix('(').and_then(|s| s.strip_suffix(')')) {
            let fields = fields
                .split(',')
                .map(|s| self.simple_type(s))
                .collect::<Checked<Vec<_>>>()?;
            if fields.len() >= 2 {
                return Ok(Type::Product(fields));
            }
        }
        self.simple_type(text)
    }

    fn parameter(&self, p: &FunctionParameter) -> Checked<Type> {
        if p.qualifier.is_some() || p.default.is_some() {
            return Err("qualified or default parameter".into());
        }
        if p.fields.is_empty() {
            return self.classifier(p.classifier);
        }
        let fields = p
            .fields
            .iter()
            .map(|f| self.parameter(f))
            .collect::<Checked<Vec<_>>>()?;
        if fields.len() < 2 {
            return Err("expected product parameter".into());
        }
        Ok(Type::Product(fields))
    }

    fn function(&mut self, declaration: &S) -> Checked<Function> {
        let S::Function {
            name,
            is_static: false,
            parameters,
            result,
            effect_bound: None,
            clauses,
            body,
            ..
        } = declaration
        else {
            return Err("expected an ordinary function declaration".into());
        };
        let name = self.name(*name)?;
        if **clauses != FunctionClauses::default() || parameters.is_empty() {
            return Err(format!("unsupported signature of {name}"));
        }
        self.next = parameters.len();
        let mut names = Names::new();
        let mut bindings = Vec::new();
        let mut types = Vec::new();
        let mut slots = Vec::new();
        let mut unpacked = 0;
        for (index, parameter) in parameters.iter().enumerate() {
            let ty = self.parameter(parameter)?;
            if parameter.fields.is_empty() {
                let key = self.name(parameter.name)?;
                if names.insert(key.clone(), (ty.clone(), index)).is_some() {
                    return Err(format!("duplicate parameter {key}"));
                }
                slots.push(vec![index]);
            } else {
                let mut fields = Vec::new();
                for part in &parameter.fields {
                    fields.push(self.bind(&mut names, part.name, self.parameter(part)?)?);
                }
                unpacked += fields.len();
                slots.push(fields);
            }
            types.push(ty);
        }
        let Some((S::Expression(last), locals)) = body.split_last() else {
            return Err(format!("missing result in {name}"));
        };
        if locals.len() + unpacked > 128 {
            return Err(format!("bootstrap binding limit exceeded in {name}"));
        }
        for local in locals {
            let S::Binding {
                name,
                classifier: None,
                value,
            } = local
            else {
                return Err("expected an immutable local binding".into());
            };
            let (ty, value) = self.expression(value, &names)?;
            let index = self.bind(&mut names, *name, ty)?;
            bindings.push((index, value));
        }
        if names.contains_key(&name) {
            return Err(format!("shadowed function {name}"));
        }
        let (ty, mut body) = self.expression(last, &names)?;
        if self.classifier(*result)? != ty {
            return Err(format!("wrong result type in {name}"));
        }
        for (index, value) in bindings.into_iter().rev() {
            body = Expr::Bind(index, Box::new(value), Box::new(body));
        }
        let function = Function {
            #[cfg(test)]
            name: name.clone(),
            parameters: slots,
            result_fields: match &ty {
                Type::Product(fields) => Some(fields.len()),
                _ => None,
            },
            body,
        };
        self.functions
            .insert(name, (types, ty, self.functions.len()));
        Ok(function)
    }

    fn literal(&self, span: Span) -> Checked<String> {
        let token = self.source.slice(span);
        let (tag, text) = token.split_once('"').ok_or("missing string delimiter")?;
        let text = text
            .strip_suffix(tag)
            .and_then(|s| s.strip_suffix('"'))
            .ok_or("bad string delimiter")?;
        if !matches!(
            self.revision,
            Revision::Six | Revision::Seven | Revision::Eight
        ) && !text.is_ascii()
        {
            return Err("non-ASCII bootstrap literal".into());
        }
        Ok(text.into())
    }

    // TOPAL-BOOT-PROFILE-003. The only numeric use is a decision on
    // prospective UTF-8 size. No general Int values enter the builder.
    fn width_subject<'a>(&self, subject: &'a E) -> Option<&'a E> {
        if self.revision.utf8()
            && let E::Application { items, .. } = subject
            && let [value, E::Identifier(op), E::Identifier(encoding)] = &items[..]
            && self.source.slice(*op) == "byte-count"
            && self.source.slice(*encoding) == "Utf8"
        {
            return Some(value);
        }
        None
    }

    fn expression(&mut self, e: &E, names: &Names) -> Checked<(Type, Expr)> {
        match e {
            E::String(span) => Ok((Type::Text, Expr::Text(self.literal(*span)?))),
            E::Identifier(span) => {
                let name = self.source.slice(*span);
                let (ty, slot) = names
                    .get(name)
                    .ok_or_else(|| format!("unknown value {name}"))?;
                Ok((ty.clone(), Expr::Value(*slot)))
            }
            E::Product { fields, .. }
                if fields.len() >= 2 && fields.iter().all(|f| f.label.is_none()) =>
            {
                let mut values = Vec::new();
                let mut types = Vec::new();
                for field in fields {
                    let (ty, value) = self.expression(&field.value, names)?;
                    values.push(value);
                    types.push(ty);
                }
                Ok((Type::Product(types), Expr::Product(values)))
            }
            E::DecisionTable { subject, rules, .. } => {
                let width = self.width_subject(subject);
                let (ty, subject) = self.expression(width.unwrap_or(subject), names)?;
                if ty == Type::Strings && width.is_none() {
                    return self.list_decision(subject, rules, names);
                }
                if ty != Type::Text {
                    return Err("expected String subject".into());
                }
                let Some((last, cases)) = rules.split_last() else {
                    return Err("empty decision".into());
                };
                if !matches!(last.matcher, DecisionMatcher::Otherwise(_)) || cases.is_empty() {
                    return Err("expected a final otherwise".into());
                }
                let (ty, fallback) = self.expression(&last.action, names)?;
                let mut choices = Vec::new();
                for rule in cases {
                    let DecisionMatcher::Comparison {
                        kind: CallableKind::Equal,
                        operand,
                        ..
                    } = &rule.matcher
                    else {
                        return Err("expected an equality pattern".into());
                    };
                    let key = match operand {
                        E::Integer(span) if width.is_some() => match self.source.slice(*span) {
                            "1" => Key::Width(1),
                            "2" => Key::Width(2),
                            "3" => Key::Width(3),
                            _ => return Err("expected a width of 1, 2 or 3".into()),
                        },
                        _ if width.is_some() => return Err("expected a byte width".into()),
                        E::String(span) => Key::Text(self.literal(*span)?),
                        E::Identifier(span) if self.revision != Revision::One => {
                            let Some((Type::Text, slot)) = names.get(self.source.slice(*span))
                            else {
                                return Err("expected bound String matcher".into());
                            };
                            Key::Bound(*slot)
                        }
                        _ => return Err("expected String matcher".into()),
                    };
                    if choices.iter().any(|(s, _)| *s == key) {
                        return Err("duplicate pattern".into());
                    }
                    let (arm, value) = self.expression(&rule.action, names)?;
                    if arm != ty {
                        return Err("decision result mismatch".into());
                    }
                    choices.push((key, value));
                }
                Ok((
                    ty,
                    Expr::Match(Box::new(subject), choices, Box::new(fallback)),
                ))
            }
            E::Application { items, .. } => self.application(items, names),
            _ => Err(format!("unsupported expression at byte {}", e.span().start)),
        }
    }

    fn list_decision(
        &mut self,
        subject: Expr,
        rules: &[topal_syntax::DecisionRule],
        names: &Names,
    ) -> Checked<(Type, Expr)> {
        let [empty, entry] = rules else {
            return Err("expected Empty and Entry".into());
        };
        let (DecisionMatcher::ListEmpty(_), DecisionMatcher::ListEntry { first, rest, .. }) =
            (&empty.matcher, &entry.matcher)
        else {
            return Err("expected Empty then Entry".into());
        };
        let slot = self.next;
        self.next += 1;
        let (ty, fallback) = self.expression(&empty.action, names)?;
        let mut scope = names.clone();
        let head = self.bind(&mut scope, *first, Type::Text)?;
        let tail = self.bind(&mut scope, *rest, Type::Strings)?;
        let (other, action) = self.expression(&entry.action, &scope)?;
        if ty != other {
            return Err("list decision result mismatch".into());
        }
        let field = |i| Box::new(Expr::Field(Box::new(Expr::Value(slot)), i));
        let body = Expr::Bind(tail, field(1), Box::new(action));
        let body = Expr::Bind(head, field(0), Box::new(body));
        let result = Expr::Match(
            Box::new(Expr::Value(slot)),
            vec![(Key::Empty, fallback)],
            Box::new(body),
        );
        Ok((ty, Expr::Bind(slot, Box::new(subject), Box::new(result))))
    }

    fn application(&mut self, items: &[E], names: &Names) -> Checked<(Type, Expr)> {
        if items.len() > 257 {
            return Err("bootstrap application limit exceeded".into());
        }
        if let [
            input,
            E::Identifier(op),
            start,
            E::AnonymousFunction {
                parameters, body, ..
            },
        ] = items
            && self.source.slice(*op) == "fold"
            && let [
                AnonymousPattern::Binding(state),
                AnonymousPattern::Binding(character),
            ] = &parameters[..]
        {
            let (item_type, text, fold) = if let E::Application { items: fields, .. } = input
                && let [E::Identifier(scalars), text] = &fields[..]
                && self.source.slice(*scalars) == "unicode-scalar-characters"
            {
                let (ty, value) = self.expression(text, names)?;
                if ty != Type::Text {
                    return Err("fold requires String input".into());
                }
                (Type::Character, value, Expr::Fold as fn(_, _, _, _, _) -> _)
            } else {
                let (ty, value) = self.expression(input, names)?;
                if ty != Type::Strings {
                    return Err("expected List String".into());
                }
                (Type::Text, value, Expr::ListFold as fn(_, _, _, _, _) -> _)
            };
            let (ty, initial) = self.expression(start, names)?;
            let mut scope = names.clone();
            let acc = self.bind(&mut scope, *state, ty.clone())?;
            let item = self.bind(&mut scope, *character, item_type)?;
            let (next, step) = self.expression(body, &scope)?;
            if next != ty {
                return Err("fold changes state type".into());
            }
            return Ok((
                ty,
                fold(Box::new(text), Box::new(initial), acc, item, Box::new(step)),
            ));
        }
        if let [E::Identifier(name), argument] = items {
            let name = self.source.slice(*name);
            if self.revision != Revision::One
                && name == "Empty"
                && matches!(argument, E::Identifier(id) if self.source.slice(*id)=="String")
            {
                return Ok((Type::Strings, Expr::Empty));
            }
            let Some((parameters, result, index)) = self.functions.get(name).cloned() else {
                return Err(format!("unknown function {name}"));
            };
            let (ty, value) = self.expression(argument, names)?;
            if parameters != [ty] {
                return Err(format!("incorrect argument to {name}"));
            }
            return Ok((result, Expr::Call(index, vec![value])));
        }
        let [first, rest @ ..] = items else {
            return Err("empty expression".into());
        };
        let (mut ty, mut result) = self.expression(first, names)?;
        for chunk in rest.chunks(2) {
            let [E::Identifier(op), rhs] = chunk else {
                return Err("expected concat".into());
            };
            let (other, right) = self.expression(rhs, names)?;
            if self.source.slice(*op) == "prepend" && ty == Type::Strings && other == Type::Text {
                result = Expr::Prepend(Box::new(result), Box::new(right));
                continue;
            }
            if let Some((parameters, output, index)) = self.functions.get(self.source.slice(*op)) {
                if parameters.as_slice() != [ty, other] {
                    return Err(format!("incorrect operands at byte {}", op.start));
                }
                result = Expr::Call(*index, vec![result, right]);
                ty = output.clone();
                continue;
            }
            if self.source.slice(*op) != "concat"
                || ty != Type::Text
                || !matches!(other, Type::Text | Type::Character)
            {
                return Err(format!("unsupported operation at byte {}", op.start));
            }
            result = Expr::Concat(Box::new(result), Box::new(right));
            ty = Type::Text;
        }
        Ok((ty, result))
    }
}
