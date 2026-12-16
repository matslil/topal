//! Compile one whole directory scan. The result carries no publication authority.
use super::{
    Bounds, CompileError, CompilerExpression, CompilerFunction, CompilerType, HEADER_BYTES, K,
    NumericPolicy, SystemsNumericAllocationBound, SystemsSourceLibraryInput, Value,
    check_numeric_source, cost_add, invalid,
};
use crate::{artifact::sha256, systems_library::modules::MAX_BYTES};
use num_bigint::BigInt;
use serde::Serialize;
use std::collections::BTreeMap;

pub(crate) const CAPACITY: usize = 64;
const EXPORT: &str = "directory-window";
// Limit analysis work across all lengths, separately from runtime allocation.
const MAX_EXPRESSION_VISITS: usize = 262_144;

/// One bound for each input length, plus the conservative whole-domain bound.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct SystemsDirectoryWindowComponent {
    pub schema: String,
    pub qualification: String,
    pub target: String,
    pub source_export: String,
    pub source_sha256: String,
    pub checked_client_sha256: String,
    pub allocation: SystemsNumericAllocationBound,
    pub bytes_by_length: Vec<u64>,
    pub llvm_sha256: String,
    pub llvm: String,
}

/// Compile the directory reader's ordered selection over an in-memory source.
/// The returned LLVM and allocation bounds cannot be selected by a kernel root.
///
/// # Errors
///
/// Rejects imports, mismatched signatures, unsupported steps and unproven
/// result ranges or allocation bounds at any admitted length.
pub fn emit_systems_directory_window_component(
    source: &str,
) -> Result<SystemsDirectoryWindowComponent, CompileError> {
    if source.len() > MAX_BYTES || !topal_language::modules::declared_libraries(source).is_empty() {
        return Err(invalid(
            "expected one directory source of at most 1 MiB without imports",
        ));
    }
    let input = SystemsSourceLibraryInput {
        source: "vfs/directory.t".into(),
        source_name: "vfs/directory.t".into(),
        text: source.into(),
        modules: Vec::new(),
    };
    let unit = check_numeric_source(NumericPolicy::DirectoryWindow, EXPORT, &input)?;
    let llvm = crate::codegen::emit_numeric_kernel_library(&unit)?;
    Ok(SystemsDirectoryWindowComponent {
        schema: "topal.directory-window-component.x86_64/1".into(),
        qualification: "allocation and IR only, execution and publication unqualified".into(),
        target: "x86_64-unknown-none".into(),
        source_export: EXPORT.into(),
        source_sha256: sha256(source.as_bytes()),
        checked_client_sha256: sha256(unit.program.source.as_str().as_bytes()),
        allocation: unit.allocation,
        bytes_by_length: unit.window_totals,
        llvm_sha256: sha256(llvm.as_bytes()),
        llvm,
    })
}

pub(crate) fn result_type() -> CompilerType {
    use CompilerType::{Boolean, Int, Tuple};
    Tuple(vec![Int, Int, Boolean, Boolean, Boolean])
}

pub(super) fn flat_tuple(ty: &CompilerType) -> bool {
    matches!(ty, CompilerType::Tuple(fields) if (3..=6).contains(&fields.len())
        && fields.iter().all(|field| matches!(field, CompilerType::Int | CompilerType::Boolean)))
}

pub(super) fn input_bytes(length: usize) -> u64 {
    // Three scalar conversions, then one integer and one List node per width.
    3 * 24 + length as u64 * (24 + 16)
}

pub(super) struct Scan {
    parameter: String,
    length: usize,
    folded: bool,
    visits: usize,
}

impl Scan {
    pub(super) fn visit(&mut self) -> Result<(), CompileError> {
        self.visits += 1;
        if self.visits > MAX_EXPRESSION_VISITS {
            return Err(invalid("directory allocation analysis budget exceeded"));
        }
        Ok(())
    }
}

impl Bounds<'_> {
    pub(super) fn directory_costs(
        &mut self,
        entry: &CompilerFunction,
    ) -> Result<(u64, Vec<u64>), CompileError> {
        let mut totals = Vec::with_capacity(CAPACITY + 1);
        let mut maximum = 0;
        self.window = Some(Scan {
            parameter: entry.parameters[0].name.clone(),
            length: 0,
            folded: false,
            visits: 0,
        });
        for length in 0..=CAPACITY {
            let scan = self
                .window
                .as_mut()
                .ok_or_else(|| invalid("missing scan domain"))?;
            scan.length = length;
            scan.folded = false;
            let mut arguments = NumericPolicy::DirectoryWindow.arguments();
            let Value::List(entries) = &mut arguments[0] else {
                return Err(invalid("missing directory input domain"));
            };
            entries.truncate(length);
            let result = self.function(&entry.symbol, arguments)?;
            if !self.window.as_ref().is_some_and(|scan| scan.folded) {
                return Err(invalid("missing directory width fold"));
            }
            let Value::Fields(fields) = result.value else {
                return Err(invalid("missing directory result bounds"));
            };
            let [next, size, Value::Boolean, Value::Boolean, Value::Boolean] = fields.as_slice()
            else {
                return Err(invalid("unexpected directory result shape"));
            };
            for field in [next, size] {
                let range = field.number()?;
                if range.0 < BigInt::from(0) || range.1 > BigInt::from(u64::MAX) {
                    return Err(invalid("directory result exceeds unsigned word range"));
                }
            }
            maximum = maximum.max(result.bytes);
            let bytes = cost_add(result.bytes, input_bytes(length))?;
            totals.push(cost_add(bytes, HEADER_BYTES)?);
        }
        Ok((maximum, totals))
    }

    pub(super) fn directory_fold(
        &mut self,
        expression: &CompilerExpression,
        env: &BTreeMap<String, Value>,
    ) -> Result<(Value, u64), CompileError> {
        let K::ListFold {
            list,
            initial,
            parameters,
            body,
        } = &expression.kind
        else {
            return Err(invalid("expected directory fold"));
        };
        let scan = self
            .window
            .as_mut()
            .ok_or_else(|| invalid("missing scan domain"))?;
        if scan.folded
            || self.active.len() != 1
            || !matches!(&list.kind, K::Local(name) if name == &scan.parameter)
        {
            return Err(invalid("expected one direct fold of the directory widths"));
        }
        scan.folded = true;
        let length = scan.length;
        let source = self.expression(list, env)?;
        let Value::List(entries) = source.value else {
            return Err(invalid("unbounded directory widths"));
        };
        let CompilerType::Tuple(types) = &initial.value_type else {
            return Err(invalid("expected tuple directory state"));
        };
        if entries.len() != length
            || !flat_tuple(&initial.value_type)
            || parameters.len() != types.len() + 1
            || !parameters
                .iter()
                .map(|p| &p.value_type)
                .eq(types.iter().chain([&CompilerType::Int]))
        {
            return Err(invalid(
                "directory fold requires flat state fields and an Int entry",
            ));
        }
        let seed = self.expression(initial, env)?;
        let mut state = seed.value;
        let mut bytes = cost_add(source.bytes, seed.bytes)?;
        for entry in entries {
            let Value::Fields(fields) = state else {
                return Err(invalid("missing directory state bounds"));
            };
            if fields.len() != types.len() {
                return Err(invalid("directory fold state arity changed"));
            }
            let mut local = env.clone();
            for (parameter, value) in parameters.iter().zip(fields.into_iter().chain([entry])) {
                if !parameter.discarded {
                    local.insert(parameter.name.clone(), value);
                }
            }
            let step = self.block(body, &mut local)?;
            bytes = cost_add(bytes, step.bytes)?;
            state = step.value;
        }
        Ok((state, bytes))
    }
}

#[cfg(test)]
#[path = "systems_directory_window_tests.rs"]
mod tests;
