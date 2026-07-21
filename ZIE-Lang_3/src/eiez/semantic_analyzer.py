# src/eiez/semantic_analyzer.py  (v3)
# Fix: node.operand em vez de node.expr para UnaryOp
# Fix: ordem de declaração validada (var usada antes do let)
# Novo: validação de GateDecl (parâmetros formais vs chamada)

from __future__ import annotations
from typing import Dict, Set, List, Tuple
from .ir import (
    ProgramIR, EIEZError,
    GateCall, GateDecl, Measure,
    WhileLoop, RepeatUntil, ForLoop, IfStmt,
    LetStmt, OptimizeStmt,
    VarRef, BinOp, UnaryOp, Const,
    CondExpr,
)


class SemanticAnalyzer:
    def __init__(self, program: ProgramIR):
        self.program = program
        self.qregs:         Dict[str, int] = {}
        self.cregs:         Dict[str, int] = {}
        self.declared_vars: Set[str]       = set()
        self.gate_decls:    Dict[str, GateDecl] = {}

    def analyze(self):
        # 1. Registradores quânticos
        for qreg in self.program.qregs:
            if qreg.name in self.qregs:
                raise EIEZError(
                    f"Redeclaração do registrador quântico '{qreg.name}'.",
                    line=qreg.line,
                    suggestion=f"Renomeie o segundo '{qreg.name}'.",
                )
            self.qregs[qreg.name] = qreg.size

        # 2. Registradores clássicos
        for creg in self.program.cregs:
            if creg.name in self.cregs:
                raise EIEZError(
                    f"Redeclaração do registrador clássico '{creg.name}'.",
                    line=creg.line,
                    suggestion=f"Renomeie o segundo '{creg.name}'.",
                )
            if creg.name in self.qregs:
                raise EIEZError(
                    f"Nome '{creg.name}' colide com registrador quântico.",
                    line=creg.line,
                    suggestion="Use nomes distintos para qreg e creg.",
                )
            self.cregs[creg.name] = creg.size

        # 3. Pré-registra GateDecls (podem ser usadas antes da declaração no corpo)
        for stmt in self.program.body:
            if isinstance(stmt, GateDecl):
                self.gate_decls[stmt.name.lower()] = stmt

        # 4. Analisa o corpo
        self._analyze_statements(self.program.body)

    # ── Corpo de statements ───────────────────────────────────

    def _analyze_statements(self, stmts: list):
        for stmt in stmts:
            cn = stmt.__class__.__name__

            if cn == "LetStmt":
                # Valida a expressão ANTES de declarar a variável
                self._validate_expr(stmt.expr, stmt.line)
                self.declared_vars.add(stmt.name)

            elif cn == "OptimizeStmt":
                for qarg in stmt.qargs:
                    self._validate_qarg(qarg, stmt.line)
                # varname fica disponível após este ponto
                self.declared_vars.add(stmt.varname)

            elif cn == "GateCall":
                name = stmt.name.lower()
                for qarg in stmt.qargs:
                    if isinstance(qarg, tuple) and qarg[1] != -1:
                        self._validate_qarg(qarg, stmt.line)
                for param in stmt.params:
                    self._validate_expr(param, stmt.line)
                # Valida aridade do gate customizado
                if name in self.gate_decls:
                    decl = self.gate_decls[name]
                    formal_q = len(decl.qargs)
                    actual_q = sum(1 for q in stmt.qargs if isinstance(q,tuple) and q[1] != -1)
                    if formal_q > 0 and actual_q != formal_q:
                        raise EIEZError(
                            f"Gate '{name}' espera {formal_q} qubit(s), recebeu {actual_q}.",
                            line=stmt.line,
                            suggestion=f"Forneça exatamente {formal_q} qarg(s).",
                        )

            elif cn == "GateDecl":
                # Dentro de GateDecl, parâmetros formais são vars locais
                saved = set(self.declared_vars)
                for p in stmt.params:
                    self.declared_vars.add(p)
                self._analyze_statements(stmt.body)
                self.declared_vars = saved

            elif cn == "Measure":
                self._validate_qarg(stmt.qarg, stmt.line)
                self._validate_carg(stmt.carg, stmt.line)

            elif cn == "IfStmt":
                self._validate_cond_simple(stmt.creg, stmt.index, stmt.line)
                body = stmt.body if isinstance(stmt.body, list) else [stmt.body]
                self._analyze_statements(body)

            elif cn == "ForLoop":
                saved = set(self.declared_vars)
                self.declared_vars.add(stmt.var)
                self._analyze_statements(stmt.body)
                self.declared_vars = saved

            elif cn in ("WhileLoop", "RepeatUntil"):
                self._validate_cond_expr(stmt.cond, stmt.line)
                self._analyze_statements(stmt.body)

    # ── Validadores ───────────────────────────────────────────

    def _validate_qarg(self, qarg: tuple, line: int):
        if not isinstance(qarg, tuple) or len(qarg) != 2:
            return
        reg, idx = qarg
        if reg not in self.qregs:
            raise EIEZError(
                f"Registrador quântico '{reg}' não declarado.",
                line=line,
                suggestion=f"Adicione: qreg {reg}[N];",
            )
        if isinstance(idx, int) and not (0 <= idx < self.qregs[reg]):
            raise EIEZError(
                f"Índice {idx} fora dos limites para '{reg}[{self.qregs[reg]}]'.",
                line=line,
                suggestion=f"Use índices entre 0 e {self.qregs[reg]-1}.",
            )

    def _validate_carg(self, carg: tuple, line: int):
        if not isinstance(carg, tuple) or len(carg) != 2:
            return
        reg, idx = carg
        if reg not in self.cregs:
            raise EIEZError(
                f"Registrador clássico '{reg}' não declarado.",
                line=line,
                suggestion=f"Adicione: creg {reg}[N];",
            )
        if isinstance(idx, int) and not (0 <= idx < self.cregs[reg]):
            raise EIEZError(
                f"Índice {idx} fora dos limites para '{reg}[{self.cregs[reg]}]'.",
                line=line,
                suggestion=f"Use índices entre 0 e {self.cregs[reg]-1}.",
            )

    def _validate_cond_simple(self, creg: str, index: int, line: int):
        """Valida condição de if (creg[index])."""
        if creg not in self.cregs:
            raise EIEZError(
                f"Registrador clássico '{creg}' não declarado na condição.",
                line=line,
                suggestion=f"Adicione: creg {creg}[N];",
            )
        size = self.cregs[creg]
        if not (0 <= index < size):
            raise EIEZError(
                f"Índice {index} fora dos limites para '{creg}[{size}]' na condição.",
                line=line,
                suggestion=f"Use índices entre 0 e {size-1}.",
            )

    def _validate_cond_expr(self, cond: CondExpr, line: int):
        """Valida CondExpr de while/repeat."""
        self._validate_cond_simple(cond.creg, cond.index, line)

    def _validate_expr(self, node, line: int):
        """Valida referências de variáveis em expressões."""
        if node is None:
            return
        cn = node.__class__.__name__

        if cn == "VarRef":
            # Ignora constantes matemáticas built-in
            from .ir import MATH_CONSTS
            if node.name in MATH_CONSTS:
                return
            if node.name not in self.declared_vars:
                raise EIEZError(
                    f"Variável '{node.name}' usada antes de ser declarada.",
                    line=line,
                    suggestion=f"Declare antes: let {node.name} = <valor>;"
                               f" ou optimize ... as {node.name};",
                )

        elif cn == "BinOp":
            self._validate_expr(node.left,  line)
            self._validate_expr(node.right, line)

        elif cn == "UnaryOp":
            self._validate_expr(node.operand, line)  # FIX: era node.expr

        # Const não precisa de validação
