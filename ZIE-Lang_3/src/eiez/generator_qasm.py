# src/eiez/generator_qasm.py  (v3 — fix parâmetros formais em GateDecl)
# Correção: parâmetros formais do gate (theta, angle, etc.) são emitidos
# como nomes simbólicos dentro do corpo da declaração, não resolvidos como
# números. A resolução numérica ocorre apenas na chamada do gate.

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
    try:
        return f"{eval_expr(expr, env):.6g}"
    except Exception:
        return str(expr)

def _fmt_expr_in_gate(expr, formal_params: set, env: dict) -> str:
    """
    Formata uma expressão dentro do corpo de um GateDecl.
    Se a expressão é uma VarRef que nomeia um parâmetro formal do gate,
    emite o nome simbólico — nunca resolve para número.
    Isso é correto em QASM 2.0: o corpo de 'gate' é uma definição abstrata
    e os parâmetros formais são substituídos apenas na chamada.
    """
    from .ir import VarRef, Const, BinOp, UnaryOp
    if isinstance(expr, VarRef) and expr.name in formal_params:
        return expr.name   # emite o nome simbólico, ex: "theta"
    try:
        return f"{eval_expr(expr, env):.6g}"
    except Exception:
        return str(expr)


class QASMGenerator:
    def __init__(self, program, optimizer=None):
        self.program        = program
        self.optimizer      = optimizer or NullBackend()
        self.lines          = []
        self._gates         = []
        self._env           = {}
        self._formal_params = set()   # parâmetros formais do gate atual (se dentro de GateDecl)

    def generate(self):
        self._env.update(self.optimizer.apply_all(self.program))
        out = ["OPENQASM 2.0;", 'include "qelib1.inc";']
        for qr in self.program.qregs: out.append(f"qreg {qr.name}[{qr.size}];")
        for cr in self.program.cregs: out.append(f"creg {cr.name}[{cr.size}];")
        out.append("")
        for stmt in self.program.body:
            if isinstance(stmt, GateDecl): self._emit_gate_decl(stmt)
        if self._gates: out.append("")
        for stmt in self.program.body:
            if not isinstance(stmt, GateDecl): self._visit(stmt)
        out.extend(self.lines)
        return "\n".join(l for l in out if l.strip() or l == "")

    def _visit(self, stmt):
        dispatch = {
            "GateCall":     self._emit_gate_call,
            "Measure":      self._emit_measure,
            "IfStmt":       self._emit_if,
            "ForLoop":      self._emit_for_loop,
            "WhileLoop":    self._emit_while,
            "RepeatUntil":  self._emit_repeat_until,
            "OptimizeStmt": self._emit_optimize_comment,
            "LetStmt":      self._emit_let,
        }
        h = dispatch.get(stmt.__class__.__name__)
        if h: h(stmt)
        else: self.lines.append(f"// <unhandled {stmt.__class__.__name__}>")

    def _emit_let(self, stmt):
        try:
            val = eval_expr(stmt.expr, self._env)
        except EIEZError as e:
            val = 0.0
            self.lines.append(f"// ERRO let {stmt.name}: {e.message}")
        self._env[stmt.name] = val
        self.lines.append(f"// let {stmt.name} = {val:.6g}")

    def _emit_gate_decl(self, stmt):
        self.lines.append(
            f"gate {stmt.name.lower()}"
            f"({', '.join(stmt.params)}) "
            f"{', '.join(stmt.qargs)} {{"
        )

        # Inner generator para o corpo do gate.
        # Compartilha _env para acessar variáveis do escopo externo,
        # mas marca os parâmetros formais para NÃO serem resolvidos.
        inner = QASMGenerator(self.program, self.optimizer)
        inner._env           = self._env          # referência compartilhada
        inner._formal_params = set(stmt.params)   # ex: {"theta", "phi"}

        for s in stmt.body:
            inner._visit(s)

        for l in inner.lines:
            self.lines.append("    " + l.strip())
        self.lines.append("}")
        self._gates.append(stmt)

    def _emit_gate_call(self, stmt):
        name = stmt.name.lower()
        if stmt.params:
            # FIX: usa _fmt_expr_in_gate para respeitar parâmetros formais
            # quando esta chamada está dentro de um corpo de GateDecl.
            ps = "(" + ", ".join(
                _fmt_expr_in_gate(p, self._formal_params, self._env)
                for p in stmt.params
            ) + ")"
        else:
            ps = ""
        qs = ", ".join(_fmt_qarg(q) for q in stmt.qargs)
        self.lines.append(f"{name}{ps} {qs};")

    def _emit_measure(self, stmt):
        self.lines.append(f"measure {_fmt_qarg(stmt.qarg)} -> {_fmt_qarg(stmt.carg)};")

    def _emit_optimize_comment(self, stmt):
        val = self._env.get(stmt.varname, 0.0)
        qs  = ", ".join(_fmt_qarg(q) for q in stmt.qargs)
        self.lines.append(f"// optimize {stmt.varname} [{stmt.metric}] on {qs} -> {val:.6g}")

    def _emit_for_loop(self, stmt):
        self.lines.append(f"// FOR {stmt.var} in {stmt.start}..{stmt.end-1}")
        for i in range(stmt.start, stmt.end):
            self.lines.append(f"// ITER {stmt.var}={i}")
            for s in stmt.body:
                self._visit(self._sub_var(s, stmt.var, i))

    def _emit_while(self, stmt):
        cond = stmt.cond
        self.lines.append(f"// WHILE {cond} (max {stmt.max_iter} iters — runtime clássico)")
        for i in range(min(stmt.max_iter, 3)):
            self.lines.append(f"// WHILE-ITER {i+1}")
            for s in stmt.body: self._visit(s)
        if stmt.max_iter > 3:
            self.lines.append(f"// ... (até {stmt.max_iter} iterações no runtime)")

    def _emit_repeat_until(self, stmt):
        cond = stmt.cond
        self.lines.append(f"// REPEAT-UNTIL {cond}")
        self.lines.append("// -- iteração 1 (garantida) --")
        for s in stmt.body: self._visit(s)
        self.lines.append(f"// -- se {cond.creg}[{cond.index}] {cond.op} {cond.value}: repete --")

    def _emit_if(self, stmt):
        # QASM 2.0 só compara o registrador INTEIRO: if(creg==n).
        # Um teste de bit só é exprimível se o registrador tiver 1 bit.
        def erro(msg, dica):
            raise EIEZError(msg, line=stmt.line, suggestion=dica)

        reg = self.program.creg_by_name(stmt.creg)
        if reg.size != 1:
            erro(f"QASM 2.0 não testa um bit isolado de '{stmt.creg}[{reg.size}]'.",
                 "Use um registrador de 1 bit por condição (ex.: creg m0[1];).")

        aceitos = [v for v in (0, 1) if stmt.cond.evaluate([v])]
        if not aceitos:
            self.lines.append(f"// if({stmt.cond}) nunca é verdadeiro: bloco omitido")
            return
        prefixo = f"if({stmt.creg}=={aceitos[0]}) " if len(aceitos) == 1 else ""

        stmts = stmt.body if isinstance(stmt.body, list) else [stmt.body]
        alterado = False
        for s in stmts:
            if not isinstance(s, (GateCall, Measure)):
                erro(f"{s.__class__.__name__} dentro de 'if' não é suportado em QASM 2.0.",
                     "Deixe apenas gates e medições dentro do bloco.")
            if alterado:
                erro(f"O bloco altera '{stmt.creg}' e continua depois: "
                     "em QASM 2.0 a condição seria reavaliada.",
                     "Meça em outro registrador ou faça essa medição por último.")
            antes = len(self.lines)
            self._visit(s)
            self.lines[antes:] = [prefixo + l for l in self.lines[antes:]]
            alterado = isinstance(s, Measure) and s.carg[0] == stmt.creg

    def _sub_var(self, stmt, var, value):
        if isinstance(stmt, GateCall):
            new_q = [(r, value if isinstance(i, str) and i == var else i)
                     for r, i in stmt.qargs]
            return GateCall(stmt.name, stmt.params, new_q)
        return stmt


def generate_qasm(program, optimizer=None):
    return QASMGenerator(program, optimizer).generate()

