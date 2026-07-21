# EIEZ-Lang — Arquitetura do Compilador

Documento técnico descrevendo o pipeline de compilação, os módulos
e as decisões de design do EIEZ-Lang v3.

---

## Pipeline de Compilação

```
Código fonte (.eiez)
        │
        ▼
   ┌─────────┐
   │  Lexer  │  lexer.py — PLY lex
   └─────────┘
        │  tokens
        ▼
   ┌─────────┐
   │  Parser │  parser.py — PLY LALR(1)
   └─────────┘
        │  ProgramIR (AST)
        ▼
   ┌──────────────────┐
   │ SemanticAnalyzer │  semantic_analyzer.py
   └──────────────────┘
        │  ProgramIR validado
        ▼
   ┌────────────────────┐
   │ OptimizerBackend   │  optimizer_interface.py
   │  NullBackend       │    → ZIEBackend (se disponível)
   │  ZIEBackend        │    → _zie_engine.py
   └────────────────────┘
        │  env: Dict[str, float]  (variáveis otimizadas)
        ▼
   ┌─────────────────────────┐
   │  Generator              │
   │   QASMGenerator         │  generator_qasm.py   → QASM 2.0
   │   QASM3Generator        │  generator_qasm3.py  → QASM 3.0
   └─────────────────────────┘
        │  string QASM
        ▼
     Saída
```

Para a simulação local, o pipeline é o mesmo até o `OptimizerBackend`,
depois o `SimRunner` (simulator.py) executa diretamente o `ProgramIR`.

---

## Módulos

### `ir.py` — Intermediate Representation

A fonte de verdade para todos os nós da AST. Nenhum outro módulo define
estruturas de dados da linguagem — tudo está aqui.

**Hierarquia de nós:**

```
IRNode
├── Expr
│   ├── Const           (literal numérico)
│   ├── VarRef          (referência a variável)
│   ├── BinOp           (op binário: +, -, *, /, **)
│   └── UnaryOp         (op unário: -, sin, cos, sqrt...)
│
├── CondExpr            (condição clássica: creg[i] op value)
│
├── QRegDecl            (declaração qreg)
├── CRegDecl            (declaração creg)
├── ProgramIR           (raiz da AST)
│
├── LetStmt             (let nome = expr)
├── GateCall            (nome(params) qargs)
├── GateDecl            (gate nome(params) qargs { body })
├── Measure             (measure qarg -> carg)
├── IfStmt              (if(cond) body)
├── ForLoop             (for var in range s to e { body })
├── WhileLoop           (while(cond) { body })
├── RepeatUntil         (repeat { body } until(cond))
└── OptimizeStmt        (optimize qargs using métrica as var)
```

**Função `eval_expr(expr, env)`:** avalia uma `Expr` dado um dicionário
de variáveis. Lança `EIEZError` para variáveis não declaradas ou divisão
por zero.

---

### `lexer.py` — Análise Léxica

Construído com PLY `lex`. Define:

- Tokens de palavras reservadas: `EIEZ`, `qreg`, `creg`, `gate`, `let`,
  `optimize`, `using`, `as`, `for`, `in`, `range`, `to`, `while`,
  `repeat`, `until`, `if`, `measure`, `pi`, `tau`, `euler`,
  `sin`, `cos`, `tan`, `sqrt`, `exp`, `ln`, `abs`
- Tokens de operadores: `EQ` (`==`), `NEQ` (`!=`), `LTE` (`<=`),
  `GTE` (`>=`), `LT` (`<`), `GT` (`>`), `PLUS`, `MINUS`, `TIMES`,
  `DIVIDE`, `POWER`, `ASSIGN`, `ARROW`
- Tokens de delimitadores: `LBRACKET`, `RBRACKET`, `LPAREN`, `RPAREN`,
  `LBRACE`, `RBRACE`, `COMMA`, `SEMI`
- Tokens literais: `INT`, `FLOAT`, `ID`
- Comentários de linha (`//`) e bloco (`/* */`) são ignorados

**Ordem de tokens:** tokens mais longos são definidos primeiro para
evitar ambiguidade (`<=` antes de `<`, `**` antes de `*`).

---

### `parser.py` — Parser LALR(1)

Construído com PLY `yacc`. Gramática completa em notação BNF embutida
nas funções `p_*`.

**Decisões de design:**

- `write_tables=False`: evita arquivos `parser.out` e `parsetab.py`
  no diretório do usuário
- Cache global com `threading.Lock`: o parser PLY é caro de construir
  (~30ms); a instância é reutilizada entre chamadas
- `threading.local()` para `_source_lines`: garante thread-safety das
  mensagens de erro sem serializar as chamadas de parse
- Novo lexer por chamada: barato (não recompila tabelas), garante
  estado limpo de `lineno` e buffer por thread

**Tratamento de erros:**

A função `p_error()` lê `_tls.source_lines` para exibir o trecho de
código exato da linha do erro, com sugestões contextuais por tipo de token.

---

### `semantic_analyzer.py` — Análise Semântica

Percorre o `ProgramIR` em uma única passagem e valida:

1. Unicidade e validade dos registradores (`qreg`, `creg`)
2. Bounds de índices de qubits e bits clássicos
3. Variáveis referenciadas antes de serem declaradas
4. Registradores referenciados mas não declarados
5. Aridade de chamadas a gates customizados
6. Parâmetros formais de `GateDecl` têm escopo local

**Pré-registro de GateDecl:** antes de analisar o corpo, o analisador
registra todas as declarações de gates para permitir forward references
(um gate pode ser chamado antes de ser declarado no código).

---

### `optimizer_interface.py` — Backends de Otimização

Define a interface `OptimizerBackend` (ABC) com dois métodos:

- `compute(qargs, metric) -> float`: calcula o valor da métrica
- `validate_topology(qargs, line)`: valida se o gate é realizável fisicamente

**`NullBackend`:** retorna 0.0 para todas as métricas. Não lança
`EIEZTopologyError`. Usado quando o motor ZIE não está disponível.

**`ZIEBackend`:**
- Conecta ao `_zie_engine` para cálculo de métricas
- Extrai `coupling_map` do IBM backend para validação de topologia
- Filtra qargs formais (idx==-1) antes de validar (fix v3)
- Passa o IBM backend ao motor ZIE via `configure_hardware()`

**`_walk(stmts, result)`:** percorre recursivamente o `ProgramIR`
coletando todos os `OptimizeStmt` e calculando seus valores antes
da geração de código. Normaliza `body` para lista antes de iterar
(fix v2 — `IfStmt` com body não-lista).

---

### `_zie_engine.py` — Motor ZIE (modo community)

Motor de otimização interno. Em modo community, usa um estimador
determinístico baseado na razão áurea (_PHI) e na estrutura do circuito.

**Modo hardware-aware** (requer `configure_hardware(ibm_backend)`):
- Lê T1, T2, frequência de cada qubit via `qubit_properties()`
- Lê `gate_error` para gates 1Q (SX, X, RZ) e 2Q (CX, ECR, CZ)
- Lê `readout_error_0` e `readout_error_1` separadamente
- Calcula qualidade por qubit: `coerencia * relaxacao * fidelidade`
- Aplica campo de energia ponderado com decaimento exponencial por distância

**Modo fallback** (sem IBM backend):
- Usa `_field_energy(N, K)` baseado em senos da razão áurea
- Resultado é determinístico para o mesmo número de qubits

**`_apply_metric(tau, metric, qargs)`:** mapeia o valor `tau` calculado
para a métrica específica solicitada via fator de escala ou cálculo derivado.

---

### `generator_qasm.py` — Gerador QASM 2.0

**`QASMGenerator`:** visitor pattern sobre o `ProgramIR`.

**Pontos de design:**

- `generate()` chama `optimizer.apply_all()` para popular `self._env`
  antes de emitir qualquer statement
- GateDecls são emitidas primeiro (antes dos statements do corpo)
- `_emit_gate_decl()`: cria um inner generator com cópia do env externo,
  mas **remove** os parâmetros formais do inner env para que sejam emitidos
  como nomes simbólicos (`rx(theta)`) e não como valores numéricos (`rx(0)`)
- `_emit_for_loop()`: unroll completo em tempo de compilação (QASM 2.0
  não tem for nativo)
- `_emit_while()`: emite comentários com 3 iterações de exemplo
- `_fmt_expr(expr, env)`: tenta `eval_expr`; em caso de exceção, retorna
  `str(expr)` — isso é o mecanismo que preserva nomes simbólicos de
  parâmetros formais de gates

---

### `generator_qasm3.py` — Gerador QASM 3.0

**`QASM3Generator`:** similar ao QASM 2.0 mas com suporte nativo a
estruturas de controle.

**Diferenças do QASM 2.0:**

- Usa `_emit(line)` com controle de indentação via `self._indent`
- `_emit_gate_decl()`: aplica `prefix = "  " * self._indent` ao estender
  linhas do inner (fix v2 — indentação correta em qualquer nível)
- `_emit_while()`: emite `while (cond) { ... }` nativo
- `_emit_repeat_until()`: emite bloco + `while` com condição invertida
- `_emit_if()`: suporte a todos os operadores de comparação
- Variáveis emitidas como `float[64] nome = valor;`
- Gate parameters como `angle[32] theta`

---

### `simulator.py` — Simulador Statevector Local

**`Simulator`:** implementação de statevector puro em Python.

- Estado representado como `list[complex]` de tamanho 2ⁿ
- `_apply_1q(matrix, qubit)`: aplica gate unitário 2×2 ao qubit especificado
- `apply_cx(ctrl, tgt)`, `apply_cz(ctrl, tgt)`, `apply_swap(q0, q1)`:
  gates de 2 qubits implementados diretamente
- `measure(qubit)`: colapso probabilístico + renormalização do estado
- `probabilities()`: retorna dict `{estado_binário: probabilidade}`

**`SimRunner`:** executa um `ProgramIR` no `Simulator`.

- Gerencia offsets de múltiplos registradores (`_qreg_offsets`, `_creg_offsets`)
- `_exec(stmt)`: dispatch por `stmt.__class__.__name__` sobre todos os tipos de node
- `_exec_in_gate(stmt, qmap, local_env)`: executa statements dentro de `GateDecl`
  com qubits mapeados de formais para reais
- `ForLoop`: salva/restaura `self.params[var]` para isolamento de escopo (fix v2)
- `WhileLoop`/`RepeatUntil`: condição avaliada inline sem closures (fix v2)
- Gates customizados: expandidos no simulador via `_gate_decls` table

---

## Decisões de Design Notáveis

### Por que PLY e não um parser handwritten?

PLY gera um parser LALR(1) com tratamento de conflitos explícito e
mensagens de erro com número de linha. Facilita a evolução da gramática
sem risco de introduzir ambiguidades silenciosas.

### Por que o simulador usa `list[complex]` e não NumPy?

Para manter a dependência mínima (apenas PLY obrigatório). NumPy
aceleraria significativamente para N > 10 qubits, mas o simulador
é educacional — circuitos com mais de ~15 qubits são inviáveis de
qualquer forma em Python puro.

### Por que `_fmt_expr` usa try/except para nomes simbólicos?

O mecanismo `try: eval_expr(...) except: return str(expr)` é intencional:
quando um parâmetro formal de gate não está no env (porque foi removido
deliberadamente), a exceção é capturada e o nome literal é retornado.
Isso é simples, previsível e não requer um type system separado para
distinguir "valor numérico" de "nome simbólico".

### Por que threading.local() e não Lock no parse()?

Um `Lock` serializaria todas as chamadas de parse, eliminando o benefício
do paralelismo. `threading.local()` mantém o estado `source_lines` separado
por thread sem serialização, enquanto o `_parser_cache` (compartilhado) é
protegido por Lock apenas na inicialização (one-time cost).
