# EIEZ-Lang — Linguagem de Script Quântico

**EIEZ-Lang** é uma DSL (Domain-Specific Language) de nível médio para programação quântica,
projetada para ser expressiva, legível e diretamente compilável para OpenQASM 2.0 e 3.0.

Ela ocupa o espaço entre o assembly quântico puro (QASM) e os SDKs de alto nível (Qiskit, Cirq):
você ainda pensa em gates e registradores, mas com controle de fluxo real, expressões aritméticas,
gates parametrizados e um sistema de otimização de parâmetros integrado.

```
EIEZ 3.0;
qreg q[2];
creg c[2];

optimize q[0], q[1] using coherence as tau;
let phase = tau * 2;

gate bell(theta) a, b {
    h a;
    rx(theta) a;
    cx a, b;
}

bell(phase) q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
```

---

## ⚠️ Aviso Importante

Este repositório contém a **versão comunitária (open-source)** do EIEZ-Lang.

Ela **não inclui**:
- O motor de otimização EIE/ZIE (patenteado — BR 10 2025 024459 4)
- Algoritmos proprietários de calibração de hardware
- Fórmulas ou modelos teóricos avançados relacionados ao EIE/ZIE

O módulo `_zie_engine.py` incluído opera em **modo fallback determinístico**:
usa apenas a estrutura do circuito para calcular métricas, sem acesso a dados
reais de hardware. Isso é suficiente para uso educacional e geração de QASM.

---

## Funcionalidades

### Linguagem
- Declaração de registradores quânticos e clássicos (`qreg`, `creg`)
- Gates primitivos: `h`, `x`, `y`, `z`, `s`, `t`, `cx`, `cz`, `swap`, `rx`, `ry`, `rz`, `u1`, `u2`
- Gates customizados com parâmetros formais (`gate nome(theta) a, b { ... }`)
- Expressões aritméticas: `+`, `-`, `*`, `/`, `**`, funções `sin`, `cos`, `sqrt`, `ln`, `exp`, `abs`
- Constantes: `pi`, `tau`, `euler`
- Variáveis locais: `let nome = expressão;`
- Otimização de parâmetros: `optimize qargs using métrica as variável;`
- Controle de fluxo: `for`, `while`, `repeat...until`, `if`
- Condições ricas: `==`, `!=`, `<`, `<=`, `>`, `>=`
- Múltiplos registradores quânticos e clássicos no mesmo programa

### Compilador
- Análise léxica (PLY)
- Parser LALR (PLY) com erros ricos e sugestões
- Análise semântica completa (bounds, variáveis não declaradas, aridade de gates)
- Validação de topologia de hardware (coupling map IBM)
- Geração para OpenQASM 2.0 e OpenQASM 3.0
- Simulador statevector local

### Motor ZIE (modo community)
Métricas disponíveis via `optimize ... using <métrica>`:

| Métrica | Descrição |
|---|---|
| `coherence` | Estimador baseado em T2 / razão áurea |
| `stability` | Estimador baseado em T1 / razão áurea |
| `balance` | Combinação simétrica T1 + T2 |
| `uniformity` | Uniformidade relativa entre qubits |
| `gate_fidelity` | Fidelidade de gates de 2 qubits |
| `crosstalk` | Estimativa de ruído por acoplamento |
| `readout_bias` | Viés assimétrico de readout |
| `t1_margin` | Margem de relaxação disponível |
| `t2_margin` | Margem de coerência disponível |

---

## Instalação

Veja o arquivo `INSTALL.txt` para instruções completas.

Instalação rápida:

```bash
pip install ply
```

Estrutura de diretórios esperada:

```
ZIE-Lang_2/
├── src/
│   └── eiez/
│       ├── __init__.py
│       ├── _zie_engine.py
│       ├── generator_qasm.py
│       ├── generator_qasm3.py
│       ├── ir.py
│       ├── lexer.py
│       ├── optimizer_interface.py
│       ├── parser.py
│       ├── semantic_analyzer.py
│       └── simulator.py
└── testar_eiez.py
```

---

## Uso rápido

### Compilar para QASM

```python
from eiez import compile_source

source = """
EIEZ 3.0;
qreg q[2];
creg c[2];
h q[0];
cx q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
"""

# OpenQASM 2.0
print(compile_source(source, target="qasm2"))

# OpenQASM 3.0
print(compile_source(source, target="qasm3"))
```

### Simular localmente

```python
from eiez import simulate

results = simulate(source, shots=10)
for r in results:
    print(r["creg"])   # ex: [1, 1]
    print(r["probs"])  # ex: {"00": 0.0, "11": 1.0}
```

### Com backend IBM (hardware-aware)

```python
from qiskit_ibm_runtime import QiskitRuntimeService
from eiez import compile_source
import eiez._zie_engine as engine

service = QiskitRuntimeService(token="SEU_TOKEN")
backend = service.backend("ibm_kingston")

engine.configure_hardware(backend)
qasm = compile_source(source, backend="zie", ibm_backend=backend)
```

---

## Sintaxe da Linguagem

### Estrutura básica

```
EIEZ <versão>;
qreg <nome>[<tamanho>];
creg <nome>[<tamanho>];
<statements>
```

### Gates

```
# Gate primitivo
h q[0];
cx q[0], q[1];
rx(pi / 2) q[0];

# Gate customizado
gate meu_gate(theta, phi) a, b {
    rx(theta) a;
    rz(phi) b;
    cx a, b;
}
meu_gate(pi, pi/2) q[0], q[1];
```

### Variáveis e otimização

```
let angulo = pi / 4;
optimize q[0], q[1] using coherence as tau;
let fase = tau * 2;
rx(fase) q[0];
```

### Controle de fluxo

```
# For
for i in range 0 to 3 {
    h q[i];
}

# While
while(c[0] != 1) {
    h q[0];
    measure q[0] -> c[0];
}

# Repeat-until
repeat {
    h q[0];
    measure q[0] -> c[0];
} until(c[0] >= 1);

# If (com operadores ricos)
if(c[0] == 1) x q[1];
if(c[0] != 0) { z q[1]; x q[1]; }
```

### Medição

```
measure q[0] -> c[0];
```

---

## Testes

```bash
# Suite completa (72 testes)
python testar_eiez.py --simular

# Por suite específica
python testar_eiez.py --suite bugs    # bug fixes v1
python testar_eiez.py --suite sem     # análise semântica
python testar_eiez.py --suite cond    # CondExpr
python testar_eiez.py --suite topo    # topologia IBM
python testar_eiez.py --suite retro   # retrocompatibilidade
python testar_eiez.py --suite fix2    # bug fixes v2 (11 bugs)

# Com saída QASM
python testar_eiez.py --verbose
```

---

## Estrutura do Projeto

```
src/eiez/
├── __init__.py          # API pública: compile_source(), simulate()
├── lexer.py             # Análise léxica (PLY)
├── parser.py            # Parser LALR (PLY), thread-safe com cache
├── ir.py                # AST / IR: todos os nós da linguagem
├── semantic_analyzer.py # Validação semântica
├── optimizer_interface.py # Backends de otimização (Null, ZIE)
├── _zie_engine.py       # Motor ZIE (modo community / fallback)
├── generator_qasm.py    # Gerador OpenQASM 2.0
├── generator_qasm3.py   # Gerador OpenQASM 3.0
└── simulator.py         # Simulador statevector local
```

---

## Exemplos

### Bell State

```
EIEZ 1.0;
qreg q[2];
creg c[2];
h q[0];
cx q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
```

### GHZ State

```
EIEZ 1.0;
qreg q[3];
creg c[3];
h q[0];
cx q[0], q[1];
cx q[0], q[2];
measure q[0] -> c[0];
measure q[1] -> c[1];
measure q[2] -> c[2];
```

### Teleportação Quântica

```
EIEZ 1.0;
qreg q[3];
creg c[3];
h q[0];
h q[1];
cx q[1], q[2];
cx q[0], q[1];
h q[0];
measure q[0] -> c[0];
measure q[1] -> c[1];
if(c[0] == 1) z q[2];
if(c[1] == 1) x q[2];
measure q[2] -> c[2];
```

### Múltiplos registradores

```
EIEZ 1.0;
qreg data[4];
qreg ancilla[2];
creg result[4];
creg flag[2];
h data[0];
cx data[0], ancilla[0];
measure data[0] -> result[0];
measure ancilla[0] -> flag[0];
```

---

## Licença

Apache License 2.0 — veja `LICENSE` para o texto completo.

Este projeto é de código aberto e livre para uso educacional, pesquisa e
desenvolvimento de ferramentas derivadas, nos termos da licença.

O nome **EIE/ZIE** e os algoritmos de otimização avançados associados
são propriedade intelectual registrada (BR 10 2025 024459 4) e não estão
incluídos neste repositório.
