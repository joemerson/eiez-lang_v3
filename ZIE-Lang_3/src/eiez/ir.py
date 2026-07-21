# src/eiez/ir.py
"""
IR — Intermediate Representation da linguagem EIEZ  (v3)

Fonte da verdade para todos os nós da AST.

Novidades v3:
  - CondExpr: expressão de condição para WhileLoop e RepeatUntil
    Suporta operadores: ==, !=, <, <=, >, >=
  - WhileLoop e RepeatUntil agora usam CondExpr em vez de (creg,index,value)
  - EIEZTopologyError: erro de topologia de hardware
  - Bug fix: LetStmt.name = name (era 'var')
"""

from __future__ import annotations
import math
from typing import List, Optional, Tuple


# ---------------------------------------------------------------------------
# Exceções públicas
# ---------------------------------------------------------------------------

class EIEZError(Exception):
    def __init__(self, message: str, line: int = 0,
                 snippet: str = "", suggestion: str = ""):
        self.message    = message
        self.line       = line
        self.snippet    = snippet
        self.suggestion = suggestion
        super().__init__(self._format())

    def _format(self) -> str:
        parts = [f"\n  Erro EIEZ (linha {self.line}): {self.message}"]
        if self.snippet:
            parts.append(f"  | {self.snippet}")
        if self.suggestion:
            parts.append(f"  → {self.suggestion}")
        return "\n".join(parts)

    # FIX baixo: Exception.__reduce__ usa self.args (apenas 1 elemento após
    # super().__init__(self._format())), causando TypeError na desserialização
    # pickle em contextos de multiprocessing, logging estruturado etc.
    def __reduce__(self):
        return (
            self.__class__,
            (self.message, self.line, self.snippet, self.suggestion),
        )


class EIEZTopologyError(EIEZError):
    """Lançado quando uma instrução viola restrições físicas do hardware."""
    pass


# ---------------------------------------------------------------------------
# Base
# ---------------------------------------------------------------------------

class IRNode:
    line: int = 0

    def to_dict(self) -> dict:
        out = {"_type": self.__class__.__name__, "_line": self.line}
        for k, v in self.__dict__.items():
            if k.startswith("_"):
                continue
            if isinstance(v, IRNode):
                out[k] = v.to_dict()
            elif isinstance(v, list):
                out[k] = [i.to_dict() if isinstance(i, IRNode) else i for i in v]
            else:
                out[k] = v
        return out


# ---------------------------------------------------------------------------
# Expressões aritméticas
# ---------------------------------------------------------------------------

class Expr(IRNode):
    pass

class Const(Expr):
    def __init__(self, value: float):
        self.value = value
    def __repr__(self):
        return str(self.value)

class VarRef(Expr):
    def __init__(self, name: str):
        self.name = name
    def __repr__(self):
        return self.name

class BinOp(Expr):
    def __init__(self, op: str, left: Expr, right: Expr):
        self.op = op; self.left = left; self.right = right
    def __repr__(self):
        return f"({self.left} {self.op} {self.right})"

class UnaryOp(Expr):
    def __init__(self, op: str, operand: Expr):
        self.op = op; self.operand = operand
    def __repr__(self):
        return f"{self.op}({self.operand})"


# ---------------------------------------------------------------------------
# CondExpr — condição para while/repeat (NOVO v3)
# ---------------------------------------------------------------------------

class CondExpr(IRNode):
    """
    Expressão de condição clássica.

    Representa: creg[index] OP value
    Onde OP ∈ { ==, !=, <, <=, >, >= }

    Exemplos:
        while(c[0] != 1)   → CondExpr("c", 0, "!=", 1)
        while(c[0] == 0)   → CondExpr("c", 0, "==", 0)
        repeat...until(c[0] >= 1) → CondExpr("c", 0, ">=", 1)
    """
    VALID_OPS = {"==", "!=", "<", "<=", ">", ">="}

    def __init__(self, creg: str, index: int, op: str, value: int):
        if op not in self.VALID_OPS:
            raise EIEZError(
                f"operador de condição inválido: '{op}'",
                suggestion=f"Use um de: {', '.join(sorted(self.VALID_OPS))}",
            )
        self.creg  = creg
        self.index = index
        self.op    = op
        self.value = value

    def evaluate(self, creg_bits: list) -> bool:
        """Avalia a condição dado o estado atual do registrador clássico."""
        try:
            actual = creg_bits[self.index]
        except IndexError:
            return False
        op = self.op
        v  = self.value
        if op == "==": return actual == v
        if op == "!=": return actual != v
        if op == "<":  return actual <  v
        if op == "<=": return actual <= v
        if op == ">":  return actual >  v
        if op == ">=": return actual >= v
        return False

    def __repr__(self):
        return f"{self.creg}[{self.index}] {self.op} {self.value}"


# ---------------------------------------------------------------------------
# Constantes e funções matemáticas
# ---------------------------------------------------------------------------

MATH_CONSTS = {"pi": math.pi, "tau": math.tau, "euler": math.e}
MATH_FUNCS  = {"sin", "cos", "tan", "sqrt", "exp", "ln", "abs"}


def eval_expr(expr: Expr, env: dict) -> float:
    if isinstance(expr, Const):
        return float(expr.value)

    if isinstance(expr, VarRef):
        if expr.name in MATH_CONSTS:
            return MATH_CONSTS[expr.name]
        if expr.name not in env:
            raise EIEZError(
                f"variável '{expr.name}' usada antes de ser definida",
                line=expr.line,
                suggestion=f"Declare com: let {expr.name} = <valor>;"
                           f" ou optimize ... as {expr.name};",
            )
        return float(env[expr.name])

    if isinstance(expr, BinOp):
        l = eval_expr(expr.left,  env)
        r = eval_expr(expr.right, env)
        if expr.op == "+":  return l + r
        if expr.op == "-":  return l - r
        if expr.op == "*":  return l * r
        if expr.op == "/":
            if r == 0:
                raise EIEZError("divisão por zero", line=expr.line)
            return l / r
        if expr.op == "**": return l ** r
        raise EIEZError(f"operador desconhecido '{expr.op}'", line=expr.line)

    if isinstance(expr, UnaryOp):
        v = eval_expr(expr.operand, env)   # FIX: era .expr
        if expr.op == "-":    return -v
        if expr.op == "sin":  return math.sin(v)
        if expr.op == "cos":  return math.cos(v)
        if expr.op == "tan":  return math.tan(v)
        if expr.op == "sqrt": return math.sqrt(v)
        if expr.op == "exp":  return math.exp(v)
        if expr.op == "ln":   return math.log(v)
        if expr.op == "abs":  return abs(v)
        raise EIEZError(f"função desconhecida '{expr.op}'", line=expr.line)

    raise EIEZError(
        f"expressão inválida: {type(expr).__name__}",
        line=getattr(expr, "line", 0),
    )


# ---------------------------------------------------------------------------
# Declarações de registradores
# ---------------------------------------------------------------------------

class QRegDecl(IRNode):
    def __init__(self, name: str, size: int):
        self.name = name; self.size = size

class CRegDecl(IRNode):
    def __init__(self, name: str, size: int):
        self.name = name; self.size = size


# ---------------------------------------------------------------------------
# ProgramIR
# ---------------------------------------------------------------------------

class ProgramIR(IRNode):
    def __init__(self, version: float,
                 qregs=None, cregs=None, body=None):
        self.version = version
        self.qregs: List[QRegDecl] = qregs or []
        self.cregs: List[CRegDecl] = cregs or []
        self.body:  List[IRNode]   = body  or []

    @property
    def qreg(self): return self.qregs[0] if self.qregs else None
    @property
    def creg(self): return self.cregs[0] if self.cregs else None

    def qreg_by_name(self, name):
        return next((r for r in self.qregs if r.name == name), None)
    def creg_by_name(self, name):
        return next((r for r in self.cregs if r.name == name), None)
    def total_qubits(self): return sum(r.size for r in self.qregs)
    def total_cbits(self):  return sum(r.size for r in self.cregs)


# ---------------------------------------------------------------------------
# Tipos de argumento
# ---------------------------------------------------------------------------

QArg = Tuple[str, int]


# ---------------------------------------------------------------------------
# Statements
# ---------------------------------------------------------------------------

class LetStmt(IRNode):
    def __init__(self, name: str, expr: Expr):
        self.name = name   # FIX: era 'var'
        self.expr = expr


class GateCall(IRNode):
    def __init__(self, name: str, params, qargs):
        self.name   = name
        self.params = params or []
        self.qargs  = qargs  or []


class GateDecl(IRNode):
    def __init__(self, name: str, params, qargs, body):
        self.name   = name
        self.params = params or []
        self.qargs  = qargs  or []
        self.body   = body   or []


class Measure(IRNode):
    def __init__(self, qarg: QArg, carg: QArg):
        self.qarg = qarg; self.carg = carg


class IfStmt(IRNode):
    """
    Suporta condição simples (creg[i] == v) e bloco de statements.
    Mantém retrocompatibilidade: creg/index/value ainda existem.
    """
    def __init__(self, creg: str, index: int, value: int, body,
                 op: str = "=="):
        self.creg  = creg
        self.index = index
        self.value = value
        self.op    = op
        self.body  = body

    @property
    def cond(self) -> CondExpr:
        return CondExpr(self.creg, self.index, self.op, self.value)


class ForLoop(IRNode):
    def __init__(self, var: str, start: int, end: int, body):
        self.var = var; self.start = start
        self.end = end; self.body  = body or []


class WhileLoop(IRNode):
    """
    v3: aceita CondExpr como condição.
    Retrocompatibilidade: ainda aceita (creg, index, value) — converte para CondExpr.
    """
    def __init__(self, cond, body, max_iter: int = 1000):
        # cond pode ser CondExpr (v3) ou tuple (creg, index, value) (retrocompat)
        if isinstance(cond, CondExpr):
            self.cond = cond
        elif isinstance(cond, tuple) and len(cond) == 3:
            self.cond = CondExpr(cond[0], cond[1], "==", cond[2])
        else:
            raise EIEZError("WhileLoop: cond deve ser CondExpr ou (creg, index, value)")
        self.body     = body or []
        self.max_iter = max_iter

    # Retrocompatibilidade com código que acessa .creg/.index/.value
    @property
    def creg(self):  return self.cond.creg
    @property
    def index(self): return self.cond.index
    @property
    def value(self): return self.cond.value


class RepeatUntil(IRNode):
    """
    v3: aceita CondExpr como condição de parada.
    Semântica: executa ao menos uma vez, para quando cond é True.
    """
    def __init__(self, body, cond, max_iter: int = 1000):
        if isinstance(cond, CondExpr):
            self.cond = cond
        elif isinstance(cond, tuple) and len(cond) == 3:
            self.cond = CondExpr(cond[0], cond[1], "==", cond[2])
        else:
            raise EIEZError("RepeatUntil: cond deve ser CondExpr ou (creg, index, value)")
        self.body     = body or []
        self.max_iter = max_iter

    @property
    def creg(self):  return self.cond.creg
    @property
    def index(self): return self.cond.index
    @property
    def value(self): return self.cond.value


class OptimizeStmt(IRNode):
    def __init__(self, qargs, metric: str, varname: str):
        self.qargs   = qargs or []
        self.metric  = metric
        self.varname = varname
