# EIEZ-Lang — Referência da Linguagem

Versão 3.0 | Referência completa de sintaxe, semântica e comportamento.

---

## Índice

1. [Estrutura de um programa](#1-estrutura-de-um-programa)
2. [Registradores](#2-registradores)
3. [Gates primitivos](#3-gates-primitivos)
4. [Gates customizados](#4-gates-customizados)
5. [Expressões aritméticas](#5-expressões-aritméticas)
6. [Variáveis — let](#6-variáveis--let)
7. [Otimização — optimize](#7-otimização--optimize)
8. [Medição](#8-medição)
9. [Controle de fluxo](#9-controle-de-fluxo)
10. [Erros e diagnósticos](#10-erros-e-diagnósticos)
11. [Saída QASM](#11-saída-qasm)
12. [Limitações conhecidas](#12-limitações-conhecidas)

---

## 1. Estrutura de um programa

Todo programa EIEZ começa com a declaração de versão, seguida dos
registradores e depois os statements.

```
EIEZ <versão>;
<declarações de registradores>
<statements>
```

**Exemplo mínimo:**

```
EIEZ 3.0;
qreg q[1];
creg c[1];
h q[0];
measure q[0] -> c[0];
```

**Versão:** número de ponto flutuante (ex: `1.0`, `3.0`). Atualmente
não altera o comportamento do compilador, mas é obrigatório.

**Comentários:**

```
// Comentário de linha

/* Comentário
   de bloco */
```

---

## 2. Registradores

### Registrador quântico

```
qreg <nome>[<tamanho>];
```

Declara `tamanho` qubits, todos iniciados em |0⟩.

```
qreg q[3];        // 3 qubits: q[0], q[1], q[2]
qreg ancilla[2];  // 2 qubits adicionais
```

### Registrador clássico

```
creg <nome>[<tamanho>];
```

Declara `tamanho` bits clássicos, todos iniciados em 0.

```
creg c[3];
creg flag[2];
```

### Regras

- Todo programa deve ter ao menos um `qreg` e um `creg`
- Nomes devem ser identificadores válidos (`[a-zA-Z_][a-zA-Z0-9_]*`)
- Nomes de `qreg` e `creg` não podem colidir entre si
- Redeclaração do mesmo nome causa erro semântico
- Múltiplos registradores são permitidos e têm offsets automáticos no simulador

---

## 3. Gates primitivos

### Gates de 1 qubit

| Gate | Descrição | Parâmetros |
|---|---|---|
| `h` | Hadamard | nenhum |
| `x` | Pauli-X (NOT) | nenhum |
| `y` | Pauli-Y | nenhum |
| `z` | Pauli-Z | nenhum |
| `s` | Phase S (√Z) | nenhum |
| `t` | Phase T (⁴√Z) | nenhum |
| `rx(θ)` | Rotação em X | ângulo em radianos |
| `ry(θ)` | Rotação em Y | ângulo em radianos |
| `rz(θ)` | Rotação em Z | ângulo em radianos |
| `u1(λ)` | Phase gate | ângulo em radianos |
| `u2(φ,λ)` | Rotação 2 parâmetros | 2 ângulos |

### Gates de 2 qubits

| Gate | Descrição |
|---|---|
| `cx` / `cnot` | CNOT (controle-alvo) |
| `cz` | Controlled-Z |
| `swap` | SWAP |

### Sintaxe

```
# Sem parâmetros
h q[0];
cx q[0], q[1];

# Com parâmetro
rx(pi / 2) q[0];
rz(1.5708) q[0];
u2(0, pi) q[0];

# Usando variáveis
let theta = pi / 4;
rx(theta) q[0];
```

---

## 4. Gates customizados

```
gate <nome>(<params>) <qargs> {
    <body>
}
```

Define um gate reutilizável com parâmetros formais e qubits formais.

```
gate bell(theta) a, b {
    h a;
    rx(theta) a;
    cx a, b;
}

// Chamada
let angle = pi / 4;
bell(angle) q[0], q[1];
```

### Regras

- Os parâmetros formais (`theta`, `phi`...) são nomes simbólicos dentro
  do corpo — não são resolvidos numericamente na declaração, apenas na chamada
- Os qubits formais (`a`, `b`...) são mapeados para qubits reais na chamada
- A aridade é validada: número de qubits na chamada deve ser igual ao da declaração
- Gates customizados podem chamar outros gates primitivos e customizados
- Declarações de gates podem aparecer em qualquer posição no programa

---

## 5. Expressões aritméticas

### Operadores

| Operador | Descrição | Exemplo |
|---|---|---|
| `+` | Adição | `pi + 1` |
| `-` | Subtração / negação | `pi - 0.5`, `-theta` |
| `*` | Multiplicação | `2 * pi` |
| `/` | Divisão | `pi / 2` |
| `**` | Potência | `2 ** 8` |

### Constantes

| Constante | Valor |
|---|---|
| `pi` | 3.141592653589793 |
| `tau` | 6.283185307179586 |
| `euler` | 2.718281828459045 |

### Funções matemáticas

| Função | Descrição |
|---|---|
| `sin(x)` | Seno |
| `cos(x)` | Cosseno |
| `tan(x)` | Tangente |
| `sqrt(x)` | Raiz quadrada |
| `exp(x)` | Exponencial (eˣ) |
| `ln(x)` | Logaritmo natural |
| `abs(x)` | Valor absoluto |

### Precedência (maior → menor)

1. `**` (direita para esquerda)
2. negação unária `-`
3. `*`, `/`
4. `+`, `-`

```
// Exemplos
let a = pi / 2;           // 1.5707...
let b = sin(pi / 6);      // 0.5
let c = 2 ** 8;           // 256.0
let d = sqrt(2) * pi;     // 4.4428...
let e = -1 * euler;       // -2.7182...
```

---

## 6. Variáveis — let

```
let <nome> = <expressão>;
```

Declara uma variável com valor calculado em tempo de compilação.

```
let half_pi  = pi / 2;
let root2    = sqrt(2);
let angle    = half_pi * root2;  // usa variáveis anteriores
```

### Regras

- Variáveis devem ser declaradas antes de serem usadas
- Uma variável pode referenciar variáveis declaradas anteriormente
- Divisão por zero causa erro em tempo de compilação
- O tipo é sempre `float` (64 bits)
- Escopo: global para o programa; dentro de `GateDecl`, parâmetros formais
  têm escopo local

---

## 7. Otimização — optimize

```
optimize <qargs> using <métrica> as <variável>;
```

Calcula um valor de otimização para os qubits especificados usando o motor ZIE,
armazenando o resultado na variável indicada.

```
optimize q[0], q[1] using coherence as tau;
let phase = tau * 2 * pi;
rz(phase) q[0];
```

### Métricas disponíveis

| Métrica | Faixa típica | Descrição |
|---|---|---|
| `coherence` | 0.7 – 0.8 | Estimador baseado em T2 |
| `stability` | 1.1 – 1.2 | Estimador baseado em T1 |
| `balance` | 0.8 – 0.9 | Combinação simétrica T1+T2 |
| `uniformity` | 0.9 – 1.0 | Uniformidade entre qubits |
| `gate_fidelity` | 0.99 – 1.0 | Fidelidade de gates CX/ECR |
| `crosstalk` | 0.0 – 0.1 | Ruído por acoplamento entre vizinhos |
| `readout_bias` | 0.0 – 0.05 | Viés assimétrico de medição |
| `t1_margin` | 0.3 – 0.5 | Margem de relaxação disponível |
| `t2_margin` | 0.3 – 0.5 | Margem de coerência disponível |

Em modo community (sem IBM backend), os valores são calculados por um
estimador determinístico baseado na estrutura do circuito.

---

## 8. Medição

```
measure <qarg> -> <carg>;
```

Mede um qubit e armazena o resultado (0 ou 1) no bit clássico.

```
measure q[0] -> c[0];
measure q[1] -> c[1];
```

No simulador local, a medição colapsa o estado quântico probabilisticamente
e atualiza o registrador clássico.

---

## 9. Controle de fluxo

### For

```
for <var> in range <início> to <fim> {
    <body>
}
```

Itera a variável de `início` até `fim - 1` (exclusivo no fim, como `range()` do Python).

```
for i in range 0 to 4 {
    h q[i];
}
// Aplica H em q[0], q[1], q[2], q[3]
```

A variável de loop pode ser usada como índice de qubit.
Após o loop, a variável é removida do escopo (ou restaurada ao valor anterior,
se existia antes do loop).

### While

```
while(<condição>) {
    <body>
}
```

Executa o corpo enquanto a condição for verdadeira.
Limite padrão de 1000 iterações (proteção contra loop infinito).

```
while(c[0] != 1) {
    h q[0];
    measure q[0] -> c[0];
}
```

**Condição:** `<creg>[<índice>] <op> <valor>`
Onde `<op>` ∈ `{ ==, !=, <, <=, >, >= }`

Em QASM 2.0: emitido como comentário (não há `while` nativo).
Em QASM 3.0: emitido como `while` nativo.

### Repeat-Until

```
repeat {
    <body>
} until(<condição>);
```

Executa o corpo ao menos uma vez, repete até a condição ser verdadeira.
Semântica equivalente ao `do...while` invertido: para quando `condição == true`.

```
repeat {
    h q[0];
    measure q[0] -> c[0];
} until(c[0] >= 1);
```

Em QASM 3.0: emitido como bloco + `while` com condição invertida:

```qasm3
// repeat-until c[0] >= 1
h q[0];
c[0] = measure q[0];
while (c[0] < 1) {
    h q[0];
    c[0] = measure q[0];
}
```

### If

```
// Gate único
if(<condição>) <gate>;

// Bloco
if(<condição>) {
    <statements>
}
```

```
if(c[0] == 1) x q[1];
if(c[1] != 0) { z q[2]; x q[2]; }
```

Em QASM 2.0: apenas `==` é suportado nativamente; outros operadores
geram comentário informativo.
Em QASM 3.0: todos os operadores são emitidos nativamente.

---

## 10. Erros e diagnósticos

O compilador produz mensagens de erro estruturadas com:
- Número de linha
- Trecho do código problemático
- Mensagem descritiva
- Sugestão de correção

**Exemplo:**

```
  Erro EIEZ (linha 7): registrador quântico 'q2' não declarado.
  | cx q[0], q2[1];
  → Adicione: qreg q2[N];
```

### Erros semânticos detectados

- Índice de qubit fora dos limites (`q[5]` em `qreg q[3]`)
- Registrador não declarado (`qreg` ou `creg`)
- Variável usada antes de ser declarada
- Redeclaração de registrador
- Aridade incorreta em chamada de gate customizado
- Divisão por zero em expressão `let`
- Violação de coupling map IBM (`EIEZTopologyError`)

---

## 11. Saída QASM

### OpenQASM 2.0

```python
from eiez import compile_source
qasm = compile_source(source, target="qasm2")
```

- Cabeçalho: `OPENQASM 2.0;` + `include "qelib1.inc";`
- `while` e `repeat-until`: emitidos como comentários com 3 iterações de exemplo
- `if`: somente `==` é suportado nativamente; outros operadores são comentados
- Gate declarations: corpo com parâmetros simbólicos preservados
- `optimize` e `let`: emitidos como comentários (`// optimize ...`, `// let ...`)

### OpenQASM 3.0

```python
qasm3 = compile_source(source, target="qasm3")
```

- Cabeçalho: `OPENQASM 3.0;` + `include "stdgates.inc";`
- `while` e `repeat-until`: suporte nativo completo com condições ricas
- `if`: todos os operadores suportados nativamente
- Variáveis: emitidas como `float[64] nome = valor;`
- Gate parameters: `angle[32] theta`

---

## 12. Limitações conhecidas

### Linguagem
- Não há tipos além de `float` para variáveis e `int` para índices
- Não há funções de primeira classe nem closures
- Variáveis não podem ser reatribuídas (imutáveis após `let`)
- Não há suporte a arrays de parâmetros em gates
- Expressões condicionais em `if`/`while`/`repeat` aceitam apenas
  `creg[int] op int` — não expressões aritméticas gerais

### Compilador
- `while` em QASM 2.0 não é executável; é apenas documentação do circuito
- Gates com mais de 2 qubits formais não são expandidos automaticamente
  pelo simulador (precisam ser decompostos manualmente)
- O parser não é reentrante: use instâncias separadas para compilação
  paralela (o cache do parser é compartilhado com lock)

### Simulador
- Simulador statevector puro (sem ruído)
- Complexidade O(2ⁿ) em memória e tempo — prático até ~20 qubits
- Não implementa `u2` e `u1` no simulador (são ignorados com aviso)
- Sem suporte a reset de qubits ou barreiras
