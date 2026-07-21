# src/eiez/generator_qasm3.py  (v3)
# Fix: indentação correta em _emit_optimize
# Atualizado: CondExpr em while/repeat/if

from __future__ import annotations
from typing import Dict, List, Tuple
from .ir import (
    ProgramIR, GateCall, GateDecl, Measure,
    IfStmt, ForLoop, WhileLoop, RepeatUntil,
    OptimizeStmt, LetStmt, eval_expr, EIEZError,
)
from .optimizer_interface import OptimizerBackend, NullBackend

QArg = Tuple[str, int]

def _fmt_qarg(qarg):
    reg, idx = qarg
    return reg if idx == -1 else f"{reg}[{idx}]"

def _fmt_expr(expr, env):
    try:   return f"{eval_expr(expr, env):.6g}"
    except: return str(expr)


class QASM3Generator:
    def __init__(self, program, optimizer=None):
        self.program   = program
        self.optimizer = optimizer or NullBackend()
        self.lines:    List[str] = []
        self._env:     Dict[str, float] = {}
        self._indent   = 0

    def _emit(self, line: str):
        self.lines.append("  " * self._indent + line)

    def _block(self, stmts, indent=True):
        if indent: self._indent += 1
        for s in stmts: self._visit(s)
        if indent: self._indent -= 1

    def generate(self) -> str:
        self._env.update(self.optimizer.apply_all(self.program))
        out = ["OPENQASM 3.0;", 'include "stdgates.inc";', ""]
        for qr in self.program.qregs: out.append(f"qubit[{qr.size}] {qr.name};")
        for cr in self.program.cregs: out.append(f"bit[{cr.size}] {cr.name};")
        out.append("")
        for stmt in self.program.body:
            if isinstance(stmt, GateDecl): self._emit_gate_decl(stmt)
        if self._env:
            self._emit("// --- parâmetros ZIE ---")
            for k, v in self._env.items():
                if not k.startswith("_"): self._emit(f"// {k} = {v:.6g}")
            self._emit("")
        for stmt in self.program.body:
            if not isinstance(stmt, GateDecl): self._visit(stmt)
        out.extend(self.lines)
        return "\n".join(l for l in out if l.strip() or l == "")

    def _visit(self, stmt):
        dispatch = {
            "LetStmt":     self._emit_let,
            "GateCall":    self._emit_gate_call,
            "Measure":     self._emit_measure,
            "IfStmt":      self._emit_if,
            "ForLoop":     self._emit_for,
            "WhileLoop":   self._emit_while,
            "RepeatUntil": self._emit_repeat_until,
            "OptimizeStmt":self._emit_optimize,
        }
        h = dispatch.get(stmt.__class__.__name__)
        if h: h(stmt)
        else: self._emit(f"// <unhandled {stmt.__class__.__name__}>")

    def _emit_let(self, stmt):
        try:   val = eval_expr(stmt.expr, self._env)
        except EIEZError: val = 0.0
        self._env[stmt.name] = val
        self._emit(f"float[64] {stmt.name} = {val:.6g};")

    def _emit_gate_decl(self, stmt):
        params = ", ".join(f"angle[32] {p}" for p in stmt.params)
        qargs  = ", ".join(f"qubit {q}" for q in stmt.qargs)
        sig    = f"gate {stmt.name.lower()}"
        if params: sig += f"({params})"
        sig += f" {qargs}"
        self._emit(f"{sig} {{")
        inner = QASM3Generator(self.program, self.optimizer)
        inner._env = dict(self._env); inner._indent = self._indent + 1
        for s in stmt.body: inner._visit(s)
        # FIX alto: aplicar o offset de indentação atual ao estender as linhas
        # do inner. Anteriormente self.lines.extend(inner.lines) ignorava
        # self._indent, gerando recuo errado se _emit_gate_decl fosse chamado
        # com _indent > 0.
        prefix = "  " * self._indent
        for line in inner.lines:
            self.lines.append(prefix + line if line.strip() else line)
        self._emit("}")
        self._emit("")

    def _emit_gate_call(self, stmt):
        name = stmt.name.lower()
        ps   = f"({', '.join(_fmt_expr(p, self._env) for p in stmt.params)})" if stmt.params else ""
        qs   = ", ".join(_fmt_qarg(q) for q in stmt.qargs)
        self._emit(f"{name}{ps} {qs};")

    def _emit_measure(self, stmt):
        self._emit(f"{_fmt_qarg(stmt.carg)} = measure {_fmt_qarg(stmt.qarg)};")

    def _emit_if(self, stmt):
        # QASM 3: suporta todos os operadores
        cond = f"{stmt.creg}[{stmt.index}] {stmt.op} {stmt.value}"
        body = stmt.body if isinstance(stmt.body, list) else [stmt.body]
        self._emit(f"if ({cond}) {{")
        self._block(body)
        self._emit("}")

    def _emit_for(self, stmt):
        self._emit(f"for int {stmt.var} in [{stmt.start}:{stmt.end-1}] {{")
        self._block(stmt.body)
        self._emit("}")

    def _emit_while(self, stmt):
        # QASM 3: while nativo com CondExpr completa
        cond = stmt.cond
        self._emit(f"while ({cond.creg}[{cond.index}] {cond.op} {cond.value}) {{")
        self._block(stmt.body)
        self._emit("}")

    def _emit_repeat_until(self, stmt):
        cond = stmt.cond
        # Emite como: bloco + while com condição invertida
        self._emit(f"// repeat-until {cond}")
        self._block(stmt.body, indent=False)
        # Inverte a condição para o while
        inv = {"==":"!=","!=":"==","<":">=","<=":">",">":"<=",">=":"<"}
        inv_op = inv.get(cond.op, f"!({cond.op})")
        self._emit(f"while ({cond.creg}[{cond.index}] {inv_op} {cond.value}) {{")
        self._block(stmt.body)
        self._emit("}")

    def _emit_optimize(self, stmt):
        # FIX: indentação correta (estava com 4 espaços em vez de 8)
        val = self._env.get(stmt.varname, 0.0)
        qs  = ", ".join(_fmt_qarg(q) for q in stmt.qargs)
        self._emit(f"// optimize {stmt.varname} [{stmt.metric}] on {qs} -> {val:.6g}")
        self._emit(f"float[64] {stmt.varname} = {val:.6g};")


def generate_qasm3(program, optimizer=None):
    return QASM3Generator(program, optimizer).generate()
