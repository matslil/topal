//! TOPAL-SYSTEMS-BOOT-DOMAIN-RECORD-REENTRY-001. Private interrupted publication.
use crate::{CompileError, systems_user_extent::Owners};
use object::{Object, ObjectSection, ObjectSymbol, RelocationTarget, SymbolKind};
pub(crate) const ROLE: &str = "boot-domain-record-reentry-runtime";
pub(crate) const ADAPTER: &str = "boot-domain-record-reentry-adapter";
pub(crate) const RULE: &str = "TOPAL-SYSTEMS-BOOT-DOMAIN-RECORD-REENTRY-001";
pub(crate) const HELPERS: [&str; 3] = ["q.record.before", "q.record.partial", "q.record.complete"];
const PROBE: &str = super::terminal_reentry::PROBE;
const OBSERVE: &str = super::terminal_reentry::OBSERVE;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum Case { BeforeRecord = 0, PartialRecord = 1, BeforeAck = 2 }
impl Case {
    pub(crate) const ALL: [Self; 3] = [Self::BeforeRecord, Self::PartialRecord, Self::BeforeAck];
    pub(crate) fn helper(self) -> &'static str { HELPERS[self as usize] }
}
fn invalid(message: &str) -> CompileError { CompileError::Tool(format!("E-SYSTEMS-RECORD-REENTRY: {message}")) }
pub(super) fn case_in_object(file: &object::File<'_>) -> Result<Case, CompileError> {
    let cases=Case::ALL.into_iter().filter(|case|file.symbol_by_name(case.helper()).is_some()).collect::<Vec<_>>();
    if cases.len()!=1 { return Err(invalid("one exact record-stage helper is required")); }
    Ok(cases[0])
}
pub(crate) fn runtime(owners: &Owners, case: Case) -> Result<String, CompileError> {
    let mut text=super::returned_terminal::runtime(owners)?;
    let entry="define internal void @d.record(i64 %slot,i64 %vector,i64 %frame,i64 %first,ptr %context) nounwind noinline noredzone noimplicitfloat {\n";
    let partial="  call void @d.store(i64 %frame_at,i64 %frame)\n  br label %words";
    if text.matches(entry).count()!=1 || text.matches(partial).count()!=1 {
        return Err(invalid("changed original record boundaries"));
    }
    let helper=case.helper();
    text=text.replacen(entry,&format!("{entry}  call void @{helper}(i64 0,i64 %slot)\n"),1)
        .replacen(partial,&format!("  call void @d.store(i64 %frame_at,i64 %frame)\n  call void @{helper}(i64 1,i64 %slot)\n  br label %words"),1);
    let barrier="  call void asm sideeffect \"\",\"~{memory},~{dirflag},~{fpsr},~{flags}\"()\n";
    let gate=if case==Case::BeforeAck {format!("{barrier}  ret void\n")} else {
        format!("{barrier}  %stage_ok = icmp eq i64 %stage,{}\n  %peer = icmp eq i64 %slot,1\n  %selected = and i1 %stage_ok,%peer\n  br i1 %selected,label %probe,label %done\nprobe:\n  call void @{PROBE}()\n  unreachable\ndone:\n  ret void\n",case as u8)
    };
    text+=&format!("\ndefine internal void @{helper}(i64 %stage,i64 %slot) nounwind noinline noredzone noimplicitfloat {{\n{gate}}}\n");
    if case==Case::BeforeAck {
        let header=format!("define void @{OBSERVE}(i64 %kind,i64 %slot)");
        let start=text.find(&header).ok_or_else(||invalid("missing original observation boundary"))?;
        let end=start+text[start..].find("\n}\n").ok_or_else(||invalid("missing observation end"))?+3;
        let body=format!("{header} nounwind noinline noredzone noimplicitfloat {{\n{barrier}  %record = icmp eq i64 %kind,2\n  %peer = icmp eq i64 %slot,1\n  %selected = and i1 %record,%peer\n  br i1 %selected,label %probe,label %done\nprobe:\n  call void @{PROBE}()\n  unreachable\ndone:\n  ret void\n}}\n");
        text=text[..start].to_owned()+&body+&text[end..];
    }
    text+=&format!("\ndefine internal void @{PROBE}() nounwind noinline noreturn noredzone noimplicitfloat {{\n  call void asm sideeffect \"ud2\",\"~{{memory}},~{{dirflag}},~{{fpsr}},~{{flags}}\"()\n  unreachable\n}}\n");
    Ok(text)
}
pub(crate) fn inspect(bytes: &[u8], disassembly: &str) -> Result<serde_json::Value, CompileError> {
    let mut proof=super::returned_terminal::inspect_with_record_reentry(bytes,disassembly)?;
    let file=object::File::parse(bytes).map_err(|e|invalid(&e.to_string()))?;
    let case=case_in_object(&file)?;let helper=case.helper();
    let caller=if case==Case::BeforeAck {OBSERVE} else {helper};
    for (name,children) in proof["calls"].as_object().ok_or_else(||invalid("missing graph"))? {
        let children=children.as_array().ok_or_else(||invalid("invalid graph"))?;
        if children.iter().any(|v|v==PROBE)!=(name==caller) {
            return Err(invalid("diagnostic has a caller outside its selected boundary"));
        }
        if children.iter().any(|v|v==helper)!=(name=="d.record") {
            return Err(invalid("stage helper has a caller outside original record publication"));
        }
    }
    if proof["calls"][PROBE]!=serde_json::json!([]) ||
        proof["calls"][helper]!=if case==Case::BeforeAck {serde_json::json!([])} else {serde_json::json!([PROBE])} ||
        proof["calls"][OBSERVE]!=if case==Case::BeforeAck {serde_json::json!([PROBE])} else {serde_json::json!([])} {
        return Err(invalid("changed diagnostic closure"));
    }
    let symbol=file.symbol_by_name(PROBE).ok_or_else(||invalid("missing probe"))?;
    let section=file.section_by_index(symbol.section_index().ok_or_else(||invalid("missing probe section"))?)
        .map_err(|e|invalid(&e.to_string()))?;
    if symbol.address()!=0 || symbol.size()!=6 || section.data().map_err(|e|invalid(&e.to_string()))?!=[0x55,0x48,0x89,0xe5,0x0f,0x0b]
        || section.relocations().next().is_some() {return Err(invalid("probe must be one exact reference-free UD2"));}
    inspect_predicates(&file,disassembly,helper)?;
    proof["qualification_role"]=ROLE.into();proof["record_reentry"]=contract(case);
    proof["predicate_shared_memory_access"]=false.into();Ok(proof)
}

pub(super) fn inspect_predicates(file: &object::File<'_>,disassembly: &str,helper: &str) -> Result<(),CompileError> {
    let probe=file.symbol_by_name(PROBE).ok_or_else(||invalid("missing probe"))?;
    for name in [helper,OBSERVE] {
        let symbol=file.symbol_by_name(name).ok_or_else(||invalid("missing predicate"))?;
        let section=file.section_by_index(symbol.section_index().ok_or_else(||invalid("missing predicate section"))?)
            .map_err(|e|invalid(&e.to_string()))?;
        let code=section.data().map_err(|e|invalid(&e.to_string()))?;
        for (offset,relocation) in section.relocations() {
            let RelocationTarget::Symbol(index)=relocation.target() else {return Err(invalid("unknown predicate reference"));};
            let target=file.symbol_by_index(index).map_err(|e|invalid(&e.to_string()))?;
            if offset==0 || code.get(offset as usize-1)!=Some(&0xe8) || relocation.addend()!=-4 ||
                target.section_index()!=probe.section_index() ||
                !(target.kind()==SymbolKind::Section || target.name().is_ok_and(|n|n==PROBE)) {
                return Err(invalid("predicate has a reference other than its exact diagnostic call"));
            }
        }
    }
    let mut function="";let mut seen=std::collections::BTreeSet::new();
    for line in disassembly.lines() {
        if line.ends_with(">:") && let Some((_,name))=line.split_once(" <") {function=name.trim_end_matches(">:");}
        if ![helper,OBSERVE].contains(&function) {continue;}
        let Some((address,body))=line.split_once(':') else {continue;};
        if address.trim().is_empty() || !address.trim().chars().all(|v|v.is_ascii_hexdigit()) {continue;}
        let fields=body.split_whitespace().collect::<Vec<_>>();let Some(op)=fields.first().copied() else {continue;};
        seen.insert(function);
        let operands=fields[1..].join("");
        let admitted=match op {
            "pushq"|"popq"=>operands=="%rbp",
            "movq"=>operands=="%rsp,%rbp",
            "xorq"|"orq"|"testq"|"cmpq"=>{
                let values=operands.split(',').collect::<Vec<_>>();
                values.len()==2 && ["%rdi","%rsi"].contains(&values[1]) &&
                    (["%rdi","%rsi"].contains(&values[0]) || values[0].strip_prefix('$').is_some_and(|v|
                        !v.is_empty() && v.trim_start_matches("0x").chars().all(|c|c.is_ascii_hexdigit())))
            },
            "je"|"jne"|"jmp"|"callq"=>!operands.contains('*') && !operands.contains('('),
            "retq"=>operands.is_empty(),
            "nop"|"nopl"|"nopw"=>true,
            _=>false,
        };
        if !admitted {return Err(invalid("predicate may only compare argument registers, manage its frame and call the diagnostic"));}
    }
    if seen!=[helper,OBSERVE].into_iter().collect() {return Err(invalid("incomplete predicate instructions"));}
    Ok(())
}
pub(crate) fn adapter() -> Result<String, CompileError> {super::returned_terminal::adapter()}
pub(crate) fn inspect_adapter(bytes: &[u8], disassembly: &str) -> Result<serde_json::Value, CompileError> {
    let mut proof=super::returned_terminal::inspect_adapter(bytes,disassembly)?;
    proof["qualification_role"]=ADAPTER.into();Ok(proof)
}
pub(crate) fn entry_contract() -> serde_json::Value {
    let mut c=super::entry_anchor::contract();c["schema"]="topal.boot-domain.record-reentry-entry.x86_64/1".into();
    c["rule"]=RULE.into();c["adapter_role"]=ADAPTER.into();c
}
pub(crate) fn contract(case: Case) -> serde_json::Value {
    serde_json::json!({"schema":"topal.boot-domain.record-reentry.x86_64/1","rule":RULE,
        "runtime":ROLE,"adapter":ADAPTER,"case":case as u8,"helper":case.helper(),"probe":PROBE,
        "peer":1,"original_case":1,"ack_mask":1,"pending_mask":2,"expected_record_state":case as u8,
        "test_only":true,"shared_probe_effects":false,"native_qualified":false,
        "public_initialization":false,"production_qualified":false})
}

#[cfg(test)]
#[path = "systems_boot_domain_record_reentry_tests.rs"]
mod tests;
