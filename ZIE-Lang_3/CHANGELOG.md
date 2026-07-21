# Changelog — EIEZ-Lang

Todas as mudanças relevantes entre versões são documentadas aqui.

---

## [3.0.0] — 2025

### Adicionado

**Linguagem**
- `CondExpr`: expressão de condição completa para `while` e `repeat...until`
  - Operadores suportados: `==`, `!=`, `<`, `<=`, `>`, `>=`
  - `while(c[0] != 1) { ... }`
  - `repeat { ... } until(c[0] >= 1);`
  - `if(c[0] != 0) x q[1];`
- `if` com bloco de statements: `if(c[0] == 1) { x q[1]; z q[1]; }`
- Múltiplos registradores quânticos e clássicos com offsets corretos

**Motor ZIE v3**
- Métricas adicionais: `gate_fidelity`, `crosstalk`, `readout_bias`, `t1_margin`, `t2_margin`
- Leitura de `gate_error` para CX/ECR/CZ (gates de 2 qubits)
- Leitura assimétrica de `readout_error_0` e `readout_error_1`
- Estimativa de crosstalk via correlação de frequências entre qubits vizinhos
- `configure_hardware(backend)`: integração com IBMBackend real
- `reset_hardware()`, `hardware_info()`: controle do estado do motor

**Compilador**
- `EIEZTopologyError`: erro específico para violações de coupling map IBM
- Validação de aridade de gates customizados no analisador semântico
- Aliases históricos de métricas: `eie_ratio` → `coherence`, `tau_max` → `stability`

**API**
- `simulate()`: compilação + simulação local em uma chamada
- `compile_source()`: suporte a `ibm_backend` para validação de topologia

### Corrigido (v3.0.0 — bug fixes v1)

- `LetStmt.name`: era `var`, corrigido para `name`
- `UnaryOp.operand`: era `expr`, corrigido para `operand` em `eval_expr`
- `generator_qasm3._emit_optimize`: indentação incorreta com 4 espaços em vez de 8
- `ZIEBackend.compute`: chamava `run_metric()` inexistente; corrigido para `run()`
- `__init__.simulate()`: função não existia na versão anterior
- `optimizer_interface`: qargs formais (idx==-1) filtragem antes de `validate_topology`

---

## [3.0.1] — 2025

### Corrigido (bug fixes v2 — 11 bugs)

**Críticos**
- `simulator.py` — `WhileLoop`/`RepeatUntil`: closures `_creg_slice`/`_creg_slice2`
  substituídas por expressões inline; eliminava risco de sobrescrita silenciosa
  em loops aninhados ou sequências WhileLoop + RepeatUntil
- `__init__.py` — `simulate(shots=N)`: retornava apenas `{"output": str}`,
  tornando `shots > 1` inútil; agora retorna também `creg` e `probs` por shot

**Altos**
- `generator_qasm3.py` — `_emit_gate_decl`: `self.lines.extend(inner.lines)`
  ignorava `self._indent`; corrigido para aplicar offset correto via `prefix`
- `_zie_engine.py` — `run()`: sem guarda de `None` antes de `_apply_metric`;
  causava `TypeError` quando `_compute_hardware_aware` retornava `None`
- `parser.py` — `_source_lines` global substituído por `threading.local()`;
  `parse()` agora é thread-safe; parser PLY cacheado com lock entre chamadas

**Médios**
- `generator_qasm.py` — `_emit_gate_decl`: parâmetros formais do gate
  (ex: `theta`) eram injetados como `0.0` no env, gerando `rx(0)` em vez
  de `rx(theta)` no corpo da declaração; corrigido para remover params formais
  do env do inner generator, emitindo o nome simbólico correto
- `simulator.py` — `ForLoop`: não salvava/restaurava `self.params[stmt.var]`,
  corrompendo variáveis de mesmo nome declaradas antes do loop
- `_zie_engine.py` — `crosstalk` com N=1: retornava `0.0` em modo fallback
  mas `tau * 0.05` em modo hardware-aware; unificado para `0.0` em ambos

**Baixos**
- `optimizer_interface.py` — `_walk`: `IfStmt` com body não-lista (`GateCall`
  direto) bloqueava recursão; `OptimizeStmt` dentro do if nunca era processado
- `ir.py` — `EIEZError.__reduce__`: ausente, causava falha na serialização
  pickle em multiprocessing e logging estruturado; adicionado
- `parser.py` — `build_parser()` reconstruído a cada `parse()`; adicionado
  cache com `threading.Lock` para reutilizar as tabelas LALR do PLY

### Testes

- Suite de testes expandida: **72 testes** (56 originais + 16 novos)
- Suite 8 — Bug Fixes v2: 14 testes cobrindo todos os 11 bugs acima
- Suite 5 — Retrocompat: 2 testes adicionais verificando `rx(theta)` simbólico
  no corpo de gates parametrizados (QASM2 e QASM3)
- Flag `--suite fix2` adicionada ao CLI do test runner

---

## [2.0.0] — 2025 (versão interna)

### Adicionado
- `WhileLoop` e `RepeatUntil` com condição básica `(creg, index, value)`
- `ForLoop` com variável de loop e range
- `GateDecl` com parâmetros formais e corpo expandível
- `OptimizeStmt` com métricas `coherence`, `stability`, `balance`, `uniformity`
- Gerador QASM 3.0 (`generator_qasm3.py`)
- `SemanticAnalyzer`: validação de bounds, registradores e variáveis
- `ZIEBackend` com suporte a coupling map IBM

---

## [1.0.0] — 2025 (versão inicial comunitária)

### Adicionado
- Linguagem EIEZ básica: `qreg`, `creg`, gates primitivos, `measure`, `if`
- Gerador QASM 2.0
- Motor ZIE em modo fallback determinístico
- Suite inicial de testes

### Nota sobre a versão 1.0.0
A versão inicial foi intencionalmente minimalista e não incluía algoritmos
proprietários, fórmulas ou mecanismos relacionados ao EIE/ZIE. Toda a lógica
de otimização era fictícia e determinística, servindo como marcador para a
versão comunitária. Esse princípio é mantido nas versões subsequentes.
