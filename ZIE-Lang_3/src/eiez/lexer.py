# src/eiez/lexer.py  (v3)
# Adiciona tokens NEQ, LTE, GTE, LT, GT para condições ricas

import ply.lex as lex

reserved = {
    'EIEZ': 'EIEZ', 'qreg': 'QREG', 'creg': 'CREG',
    'gate': 'GATE', 'let': 'LET',
    'optimize': 'OPTIMIZE', 'using': 'USING', 'as': 'AS',
    'for': 'FOR', 'in': 'IN', 'range': 'RANGE', 'to': 'TO',
    'while': 'WHILE', 'repeat': 'REPEAT', 'until': 'UNTIL', 'if': 'IF',
    'measure': 'MEASURE',
    'pi': 'PI', 'tau': 'TAU', 'euler': 'EULER',
    'sin': 'SIN', 'cos': 'COS', 'tan': 'TAN',
    'sqrt': 'SQRT', 'exp': 'EXP', 'ln': 'LN', 'abs': 'ABS',
}

tokens = list(dict.fromkeys([
    'ID', 'INT', 'FLOAT',
    'LBRACKET', 'RBRACKET', 'LPAREN', 'RPAREN', 'LBRACE', 'RBRACE',
    'COMMA', 'SEMI', 'ARROW',
    # comparação — todos ativos agora
    'EQ', 'NEQ', 'LTE', 'GTE', 'LT', 'GT',
    # aritmética
    'PLUS', 'MINUS', 'TIMES', 'DIVIDE', 'POWER',
    'ASSIGN',
] + list(reserved.values())))

t_LBRACKET = r'\['
t_RBRACKET = r'\]'
t_LPAREN   = r'\('
t_RPAREN   = r'\)'
t_LBRACE   = r'\{'
t_RBRACE   = r'\}'
t_COMMA    = r','
t_SEMI     = r';'
t_ARROW    = r'->'

# Ordem importa: tokens mais longos primeiro
t_EQ     = r'=='
t_NEQ    = r'!='
t_LTE    = r'<='
t_GTE    = r'>='
t_LT     = r'<'
t_GT     = r'>'
t_POWER  = r'\*\*'
t_TIMES  = r'\*'
t_PLUS   = r'\+'
t_MINUS  = r'-'
t_DIVIDE = r'/'
t_ASSIGN = r'='
t_ignore = ' \t\r'

def t_FLOAT(t):
    r'[0-9]+\.[0-9]+'
    t.value = float(t.value); return t

def t_INT(t):
    r'[0-9]+'
    t.value = int(t.value); return t

def t_ID(t):
    r'[a-zA-Z_][a-zA-Z0-9_]*'
    t.type = reserved.get(t.value, 'ID'); return t

def t_COMMENT(t):
    r'//[^\n]*'
    pass

def t_BLOCK_COMMENT(t):
    r'/\*(.|\n)*?\*/'
    t.lexer.lineno += t.value.count('\n')

def t_newline(t):
    r'\n+'
    t.lexer.lineno += len(t.value)

def t_error(t):
    from .ir import EIEZError
    char = t.value[0]
    suggestion = ""
    if char == '@': suggestion = "Use 'optimize' para parâmetros adaptativos."
    elif char == '#': suggestion = "Use '//' para comentários."
    elif char == '!': suggestion = "Para diferente use '!=' na condição."
    raise EIEZError(
        f"caractere inesperado '{char}'",
        line=t.lexer.lineno,
        snippet=t.value[:40].split('\n')[0],
        suggestion=suggestion or f"Remova ou substitua '{char}'.",
    )

def build_lexer():
    return lex.lex()
