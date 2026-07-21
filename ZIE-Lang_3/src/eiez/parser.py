# src/eiez/parser.py  (v3)
# Fix: WhileLoop/RepeatUntil usam CondExpr com operadores !=, <, <=, >, >=
# Fix: parse() thread-safe via threading.local para _source_lines

import threading
import ply.yacc as yacc
from .lexer import build_lexer, tokens  # noqa: F401
from . import ir
from .ir import (
    EIEZError, Const, VarRef, BinOp, UnaryOp,
    LetStmt, GateCall, GateDecl, Measure,
    IfStmt, ForLoop, WhileLoop, RepeatUntil, OptimizeStmt,
    QRegDecl, CRegDecl, ProgramIR, CondExpr,
)

precedence = (
    ('left',  'PLUS', 'MINUS'),
    ('left',  'TIMES', 'DIVIDE'),
    ('right', 'UMINUS'),
    ('right', 'POWER'),
)

# FIX alto: substituir variável global mutável por threading.local
# para que parse() seja seguro em ambientes multi-thread (servidores web,
# compilação paralela etc.). Anteriormente _source_lines era uma lista global
# sobrescrita a cada chamada — race condition em acessos concorrentes.
_tls = threading.local()

def _get_source_lines():
    return getattr(_tls, "source_lines", [])


# ── Programa ─────────────────────────────────────────────────

def p_program(p):
    'program : EIEZ FLOAT SEMI reg_decl_list statement_list'
    qregs = [r for r in p[4] if isinstance(r, QRegDecl)]
    cregs = [r for r in p[4] if isinstance(r, CRegDecl)]
    if not qregs:
        raise EIEZError("nenhum 'qreg' declarado", line=p.lineno(1),
                        suggestion="Adicione: qreg q[N];")
    if not cregs:
        raise EIEZError("nenhum 'creg' declarado", line=p.lineno(1),
                        suggestion="Adicione: creg c[N];")
    prog = ProgramIR(version=p[2], qregs=qregs, cregs=cregs, body=p[5])
    prog.line = p.lineno(1); p[0] = prog


# ── Registradores ─────────────────────────────────────────────

def p_reg_decl_list_multi(p):
    'reg_decl_list : reg_decl reg_decl_list'
    p[0] = [p[1]] + p[2]

def p_reg_decl_list_empty(p):
    'reg_decl_list : '
    p[0] = []

def p_reg_decl_qreg(p):
    'reg_decl : QREG ID LBRACKET INT RBRACKET SEMI'
    n = QRegDecl(p[2], p[4]); n.line = p.lineno(1); p[0] = n

def p_reg_decl_creg(p):
    'reg_decl : CREG ID LBRACKET INT RBRACKET SEMI'
    n = CRegDecl(p[2], p[4]); n.line = p.lineno(1); p[0] = n


# ── Statements ────────────────────────────────────────────────

def p_statement_list_multi(p):
    'statement_list : statement statement_list'
    p[0] = [p[1]] + p[2]

def p_statement_list_single(p):
    'statement_list : statement'
    p[0] = [p[1]]

def p_statement(p):
    '''statement : gate_call
                 | gate_decl
                 | let_stmt
                 | measure_stmt
                 | if_stmt
                 | for_loop
                 | while_loop
                 | repeat_until
                 | optimize_stmt'''
    p[0] = p[1]


# ── Let ───────────────────────────────────────────────────────

def p_let_stmt(p):
    'let_stmt : LET any_id ASSIGN expr SEMI'
    n = LetStmt(p[2], p[4]); n.line = p.lineno(1); p[0] = n


# ── Expressões aritméticas ────────────────────────────────────

def p_expr_binop(p):
    '''expr : expr PLUS   expr
            | expr MINUS  expr
            | expr TIMES  expr
            | expr DIVIDE expr
            | expr POWER  expr'''
    n = BinOp(p[2], p[1], p[3]); n.line = p.lineno(2); p[0] = n

def p_expr_uminus(p):
    'expr : MINUS expr %prec UMINUS'
    n = UnaryOp("-", p[2]); n.line = p.lineno(1); p[0] = n

def p_expr_paren(p):
    'expr : LPAREN expr RPAREN'
    p[0] = p[2]

def p_expr_float(p):
    'expr : FLOAT'
    n = Const(p[1]); n.line = p.lineno(1); p[0] = n

def p_expr_int(p):
    'expr : INT'
    n = Const(float(p[1])); n.line = p.lineno(1); p[0] = n

def p_expr_id(p):
    'expr : ID'
    n = VarRef(p[1]); n.line = p.lineno(1); p[0] = n

def p_expr_pi(p):
    'expr : PI'
    n = Const(3.141592653589793); n.line = p.lineno(1); p[0] = n

def p_expr_tau(p):
    'expr : TAU'
    n = Const(6.283185307179586); n.line = p.lineno(1); p[0] = n

def p_expr_euler(p):
    'expr : EULER'
    n = Const(2.718281828459045); n.line = p.lineno(1); p[0] = n

def p_expr_func(p):
    '''expr : SIN  LPAREN expr RPAREN
            | COS  LPAREN expr RPAREN
            | TAN  LPAREN expr RPAREN
            | SQRT LPAREN expr RPAREN
            | EXP  LPAREN expr RPAREN
            | LN   LPAREN expr RPAREN
            | ABS  LPAREN expr RPAREN'''
    n = UnaryOp(p[1], p[3]); n.line = p.lineno(1); p[0] = n


# ── CondExpr — condição de while/repeat/if (v3) ───────────────

def p_cond_expr_eq(p):
    'cond_expr : ID LBRACKET INT RBRACKET EQ INT'
    p[0] = CondExpr(p[1], p[3], "==", p[6]); p[0].line = p.lineno(1)

def p_cond_expr_neq(p):
    'cond_expr : ID LBRACKET INT RBRACKET NEQ INT'
    p[0] = CondExpr(p[1], p[3], "!=", p[6]); p[0].line = p.lineno(1)

def p_cond_expr_lt(p):
    'cond_expr : ID LBRACKET INT RBRACKET LT INT'
    p[0] = CondExpr(p[1], p[3], "<", p[6]); p[0].line = p.lineno(1)

def p_cond_expr_lte(p):
    'cond_expr : ID LBRACKET INT RBRACKET LTE INT'
    p[0] = CondExpr(p[1], p[3], "<=", p[6]); p[0].line = p.lineno(1)

def p_cond_expr_gt(p):
    'cond_expr : ID LBRACKET INT RBRACKET GT INT'
    p[0] = CondExpr(p[1], p[3], ">", p[6]); p[0].line = p.lineno(1)

def p_cond_expr_gte(p):
    'cond_expr : ID LBRACKET INT RBRACKET GTE INT'
    p[0] = CondExpr(p[1], p[3], ">=", p[6]); p[0].line = p.lineno(1)


# ── Gate call ─────────────────────────────────────────────────

def p_gate_call_no_param(p):
    'gate_call : ID qarg_list SEMI'
    n = GateCall(p[1], [], p[2]); n.line = p.lineno(1); p[0] = n

def p_gate_call_with_param(p):
    'gate_call : ID LPAREN param_list RPAREN qarg_list SEMI'
    n = GateCall(p[1], p[3], p[5]); n.line = p.lineno(1); p[0] = n

def p_param_list_multi(p):
    'param_list : expr COMMA param_list'
    p[0] = [p[1]] + p[3]

def p_param_list_single(p):
    'param_list : expr'
    p[0] = [p[1]]

def p_qarg_list_multi(p):
    'qarg_list : qarg COMMA qarg_list'
    p[0] = [p[1]] + p[3]

def p_qarg_list_single(p):
    'qarg_list : qarg'
    p[0] = [p[1]]

def p_qarg_int(p):
    'qarg : ID LBRACKET INT RBRACKET'
    p[0] = (p[1], p[3])

def p_qarg_var(p):
    'qarg : ID LBRACKET ID RBRACKET'
    p[0] = (p[1], p[3])


# ── Measure ───────────────────────────────────────────────────

def p_measure_stmt(p):
    'measure_stmt : MEASURE qarg ARROW qarg SEMI'
    n = Measure(p[2], p[4]); n.line = p.lineno(1); p[0] = n


# ── If — single gate e bloco ──────────────────────────────────

def p_if_stmt_single(p):
    'if_stmt : IF LPAREN cond_expr RPAREN gate_call'
    cond = p[3]
    n = IfStmt(cond.creg, cond.index, cond.value, p[5], op=cond.op)
    n.line = p.lineno(1); p[0] = n

def p_if_stmt_block(p):
    'if_stmt : IF LPAREN cond_expr RPAREN LBRACE statement_list RBRACE'
    cond = p[3]
    n = IfStmt(cond.creg, cond.index, cond.value, p[6], op=cond.op)
    n.line = p.lineno(1); p[0] = n


# ── For ───────────────────────────────────────────────────────

def p_for_loop(p):
    'for_loop : FOR ID IN RANGE INT TO INT LBRACE statement_list RBRACE'
    n = ForLoop(p[2], p[5], p[7], p[9]); n.line = p.lineno(1); p[0] = n


# ── While — v3 com CondExpr ───────────────────────────────────

def p_while_loop(p):
    'while_loop : WHILE LPAREN cond_expr RPAREN LBRACE statement_list RBRACE'
    n = WhileLoop(cond=p[3], body=p[6])
    n.line = p.lineno(1); p[0] = n


# ── Repeat-until — v3 com CondExpr ───────────────────────────

def p_repeat_until(p):
    'repeat_until : REPEAT LBRACE statement_list RBRACE UNTIL LPAREN cond_expr RPAREN SEMI'
    n = RepeatUntil(body=p[3], cond=p[7])
    n.line = p.lineno(1); p[0] = n


# ── Optimize ──────────────────────────────────────────────────

def p_optimize_stmt(p):
    'optimize_stmt : OPTIMIZE qarg_list USING any_id AS any_id SEMI'
    n = OptimizeStmt(p[2], p[4], p[6]); n.line = p.lineno(1); p[0] = n


# ── Gate decl ─────────────────────────────────────────────────

def p_gate_decl(p):
    'gate_decl : GATE ID LPAREN opt_param_list RPAREN formal_qarg_list LBRACE statement_list RBRACE'
    n = GateDecl(p[2], p[4], p[6], p[8]); n.line = p.lineno(1); p[0] = n

def p_formal_qarg_list_multi(p):
    'formal_qarg_list : ID COMMA formal_qarg_list'
    p[0] = [p[1]] + p[3]

def p_formal_qarg_list_single(p):
    'formal_qarg_list : ID'
    p[0] = [p[1]]

def p_opt_param_list_multi(p):
    'opt_param_list : ID COMMA opt_param_list'
    p[0] = [p[1]] + p[3]

def p_opt_param_list_single(p):
    'opt_param_list : ID'
    p[0] = [p[1]]

def p_opt_param_list_empty(p):
    'opt_param_list : '
    p[0] = []


# ── any_id ────────────────────────────────────────────────────

def p_any_id_id(p):    'any_id : ID';   p[0] = p[1]
def p_any_id_pi(p):    'any_id : PI';   p[0] = "pi_const"
def p_any_id_tau(p):   'any_id : TAU';  p[0] = "tau"
def p_any_id_euler(p): 'any_id : EULER';p[0] = "euler_const"


# ── Gate call formal (dentro de GateDecl) ─────────────────────

def p_formal_gate_call_no_param(p):
    'gate_call : ID formal_qarg_call_list SEMI'
    qargs = [(name, -1) for name in p[2]]
    n = GateCall(p[1], [], qargs); n.line = p.lineno(1); p[0] = n

def p_formal_gate_call_with_param(p):
    'gate_call : ID LPAREN param_list RPAREN formal_qarg_call_list SEMI'
    qargs = [(name, -1) for name in p[5]]
    n = GateCall(p[1], p[3], qargs); n.line = p.lineno(1); p[0] = n

def p_formal_qarg_call_list_multi(p):
    'formal_qarg_call_list : ID COMMA formal_qarg_call_list'
    p[0] = [p[1]] + p[3]

def p_formal_qarg_call_list_single(p):
    'formal_qarg_call_list : ID'
    p[0] = [p[1]]


# ── Erro rico ─────────────────────────────────────────────────

def p_error(p):
    if p is None:
        raise EIEZError("fim de arquivo inesperado", line=0,
                        suggestion="Verifique se todos os blocos '{}' estão fechados.")
    lineno  = p.lineno
    source_lines = _get_source_lines()
    snippet = source_lines[lineno-1].strip() if 0 < lineno <= len(source_lines) else ""
    hints = {
        "SEMI":   "Ponto-e-vírgula inesperado.",
        "RBRACE": "Chave '}' inesperada — verifique se o bloco foi aberto.",
        "ASSIGN": "Use 'let nome = valor;' para atribuições.",
    }
    suggestion = hints.get(p.type,
        f"Token inesperado '{p.value}' ({p.type}). Verifique a sintaxe.")
    raise EIEZError(f"erro de sintaxe próximo de '{p.value}'",
                    line=lineno, snippet=snippet, suggestion=suggestion)


# ── Cache de lexer/parser (bug baixo: reconstrução a cada chamada) ─────────
# FIX baixo: build_lexer() e build_parser() são caros (PLY gera tabelas LALR).
# Cacheamos as instâncias no módulo; o lexer é clonado por thread via clone()
# para garantir estado independente (lineno, token buffer) entre chamadas
# concorrentes sem reconstruir as tabelas.
_parser_cache = None
_parser_lock  = threading.Lock()

def _get_parser():
    global _parser_cache
    if _parser_cache is None:
        with _parser_lock:
            if _parser_cache is None:
                _parser_cache = build_parser()
    return _parser_cache


def build_parser():
    return yacc.yacc(debug=False, write_tables=False)

def parse(source: str) -> ProgramIR:
    # FIX alto: armazenar source_lines em threading.local em vez de global
    _tls.source_lines = source.splitlines()
    # Novo lexer por chamada (barato — só instancia, não recompila tabelas)
    lex    = build_lexer()
    parser = _get_parser()
    try:
        result = parser.parse(source, lexer=lex)
    except EIEZError:
        raise
    except SyntaxError as e:
        raise EIEZError(str(e), line=0) from e
    if result is None:
        raise EIEZError("parser retornou vazio", line=0,
                        suggestion="Verifique se começa com 'EIEZ <versão>;'")
    return result
