//! TOPAL-SYN-LIBRARY-001. Resolve declared ordinary libraries per file.
use super::{Session, SourceModule, TraceSink, child_scope, collect_selected_source_modules};
use crate::{Diagnostic, Value};
use std::collections::{BTreeMap, BTreeSet};
use std::path::Path;
use topal_semantics::LanguageVersion;
use topal_source::SourceText;
use topal_syntax::{Statement, lex, parse};

type Identity = Vec<String>;
type Scopes = BTreeMap<Identity, Session>;

/// A source file paired with just its declared source-library namespaces.
pub struct ResolvedFile<'a> {
    text: &'a str,
    imports: BTreeMap<String, Session>,
}

impl ResolvedFile<'_> {
    /// Evaluate this file in the caller's session.
    ///
    /// # Errors
    /// Reports ordinary source diagnostics, including missing dependencies.
    pub fn evaluate(
        self,
        session: &mut Session,
        trace: &mut impl TraceSink,
    ) -> Result<Value, Diagnostic> {
        if self.imports.is_empty() {
            session.evaluate_source_file(self.text, trace)
        } else {
            session.evaluate_importing(self.text, self.imports, trace)
        }
    }
}

fn selected(
    text: &str,
    root: &Path,
    pending: &mut Vec<SourceModule>,
    builtins: &mut BTreeSet<String>,
) -> Result<Vec<Identity>, String> {
    let mut modules = Vec::new();
    let Ok(source) = SourceText::new(text) else {
        return Ok(modules);
    };
    let parsed = parse(&source, &lex(&source));
    // Let file preparation report invalid headers before reading dependencies.
    if !parsed.diagnostics.is_empty()
        || !matches!(
            parsed.statements.first(),
            Some(Statement::LanguageSelection { version, .. })
                if source.slice(*version).parse::<LanguageVersion>().is_ok_and(LanguageVersion::is_supported_core)
        )
    {
        return Ok(modules);
    }
    let mut closed = false;
    let mut names = BTreeSet::new();
    for statement in parsed.statements.iter().skip(1) {
        if let Statement::LibrarySelection { name, version, .. } = statement {
            let name = source.slice(*name);
            if closed || source.slice(*version) != "v0.1" || !names.insert(name) {
                return Ok(modules);
            }
        } else {
            closed = true;
        }
    }
    for name in names {
        if Path::new(name).file_name() != Some(name.as_ref()) {
            continue;
        }
        let directory = root.join(name);
        match directory.symlink_metadata() {
            Ok(meta) if !meta.is_dir() => continue,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => continue,
            Err(error) => return Err(format!("cannot read {}: {error}", directory.display())),
            Ok(_) => {}
        }
        // A built-in is loaded as one complete namespace, but selecting
        // std must not evaluate every other library in the configured root.
        if matches!(name, "std" | "advent-of-code") {
            builtins.insert(name.to_owned());
            modules.push(vec![name.to_owned()]);
            continue;
        }
        let start = pending.len();
        collect_selected_source_modules(text, name, &directory, &directory, pending, true)
            .map_err(|error| error.to_string())?;
        modules.extend(pending[start..].iter().map(|m| m.identity.clone()));
    }
    Ok(modules)
}

fn namespaces(
    dependencies: &[Identity],
    evaluated: &Scopes,
    trace: &mut impl TraceSink,
) -> Result<BTreeMap<String, Session>, String> {
    // Fold child modules into their parents from the leaves upwards. A
    // selected facade and a selected child can share the same parent.
    let mut scopes: Scopes = dependencies
        .iter()
        .map(|name| (name.clone(), evaluated[name].clone()))
        .collect();
    let mut imports = BTreeMap::new();
    while let Some((mut path, child)) = scopes.pop_last() {
        let name = path.pop().expect("a selected module has a library name");
        if path.is_empty() {
            imports.insert(name, child);
        } else {
            scopes
                .entry(path)
                .or_default()
                .attach_module(&name, child, trace)
                .map_err(|error| error.to_string())?;
        }
    }
    Ok(imports)
}

/// Resolve the declared source modules reachable from a configured file.
/// Keep the dependency graph private to one evaluation. Only a completely
/// evaluated graph can supply namespaces to the requesting file.
///
/// # Errors
/// Returns selection, dependency cycle or path-qualified module failures.
pub fn resolve_source_file<'a>(
    text: &'a str,
    root: Option<&Path>,
    trace: &mut impl TraceSink,
) -> Result<ResolvedFile<'a>, String> {
    let Some(root) = root else {
        return Ok(ResolvedFile {
            text,
            imports: BTreeMap::new(),
        });
    };
    let mut pending = Vec::new();
    let mut builtins = BTreeSet::new();
    let direct = selected(text, root, &mut pending, &mut builtins)?;
    let mut modules = BTreeMap::new();
    while let Some(module) = pending.pop() {
        let key = module.identity.clone();
        if let Some((previous, _)) = modules.get(&key) {
            if previous != &module {
                return Err(format!("ambiguous source module {}", key.join(".")));
            }
            continue;
        }
        let names = selected(&module.source, root, &mut pending, &mut builtins)?;
        modules.insert(key, (module, names));
    }

    let mut evaluated = Scopes::new();
    for name in builtins {
        let scope = child_scope(&root.join(&name), None, trace)?;
        evaluated.insert(vec![name], scope);
    }
    while !modules.is_empty() {
        let Some(key) = modules
            .iter()
            .find(|(_, (_, deps))| deps.iter().all(|dep| evaluated.contains_key(dep)))
            .map(|(key, _)| key.clone())
        else {
            return Err(format!(
                "cyclic source library dependencies: {}",
                modules
                    .keys()
                    .map(|name| name.join("."))
                    .collect::<Vec<_>>()
                    .join(", ")
            ));
        };
        let Some((module, dependencies)) = modules.remove(&key) else {
            return Err(format!("missing source module {}", key.join(".")));
        };
        let imports = namespaces(&dependencies, &evaluated, trace)?;
        let mut session = Session::new();
        trace.push_source(&module.source_name, &module.source);
        let result = session.evaluate_importing(&module.source, imports, trace);
        trace.pop_source();
        result.map_err(|error| error.render(&module.source_name))?;
        evaluated.insert(key, session);
    }
    Ok(ResolvedFile {
        text,
        imports: namespaces(&direct, &evaluated, trace)?,
    })
}
