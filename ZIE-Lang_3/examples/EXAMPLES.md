# EIEZ-Lang — Exemplos

Coleção de exemplos prontos para usar com o EIEZ-Lang v3.

---

## Básicos

### Hello Quantum — superposição simples

```
EIEZ 1.0;
qreg q[1];
creg c[1];

h q[0];
measure q[0] -> c[0];
```

Cria uma superposição 50/50 e mede.
Resultado esperado: `c[0] = 0` ou `c[0] = 1`, cada um com 50% de probabilidade.

---

### Bell State (emaranhamento)

```
EIEZ 1.0;
qreg q[2];
creg c[2];

h q[0];
cx q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
```

Resultado esperado: `00` ou `11`, nunca `01` ou `10`.

---

### GHZ State (emaranhamento de 3 qubits)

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

Resultado: `000` ou `111`.

---

## Parametrizados

### Rotação controlada

```
EIEZ 3.0;
qreg q[1];
creg c[1];

let angulo = pi / 3;
rx(angulo) q[0];
rz(angulo * 2) q[0];
measure q[0] -> c[0];
```

---

### Gate customizado com parâmetro

```
EIEZ 3.0;
qreg q[2];
creg c[2];

gate emaranhado(theta) a, b {
    h a;
    rx(theta) a;
    cx a, b;
}

let fase = pi / 4;
emaranhado(fase) q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
```

---

### Otimização de parâmetro com ZIE

```
EIEZ 3.0;
qreg q[2];
creg c[2];

// Motor ZIE calcula o melhor ângulo para esses qubits
optimize q[0], q[1] using coherence as tau;

// Usa o valor otimizado como fase
let fase = tau * 2 * pi;
rx(fase) q[0];
cx q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
```

---

## Algoritmos

### Teleportação Quântica

```
EIEZ 1.0;
qreg q[3];   // q[0]=Alice, q[1]=Bell par A, q[2]=Bell par B (Bob)
creg c[3];

// Preparar estado de Alice (estado arbitrário em q[0])
h q[0];

// Criar par de Bell entre q[1] e q[2]
h q[1];
cx q[1], q[2];

// Operação de Bell de Alice
cx q[0], q[1];
h q[0];

// Medir qubits de Alice
measure q[0] -> c[0];
measure q[1] -> c[1];

// Correções clássicas em Bob (q[2])
if(c[0] == 1) z q[2];
if(c[1] == 1) x q[2];

measure q[2] -> c[2];
```

---

### Deutsch-Jozsa simplificado (1 qubit)

```
EIEZ 3.0;
qreg q[2];   // q[0]=entrada, q[1]=ancilla
creg c[1];

// Inicializar ancilla em |->
x q[1];
h q[1];

// Hadamard no qubit de entrada
h q[0];

// Oráculo: função constante f(x)=1 → aplica X no ancilla
// (substitua por cx q[0], q[1] para função balanceada)
x q[1];

// Hadamard final
h q[0];

measure q[0] -> c[0];
// c[0]=0 → função constante; c[0]=1 → função balanceada
```

---

### Bernstein-Vazirani (cadeia oculta s="101")

```
EIEZ 3.0;
qreg q[4];   // q[0..2]=entrada, q[3]=ancilla
creg c[3];

// Inicializar ancilla em |->
x q[3];
h q[3];

// Hadamard nos qubits de entrada
for i in range 0 to 3 {
    h q[i];
}

// Oráculo para s="101": aplica CX nos bits 1 da cadeia secreta
cx q[0], q[3];
cx q[2], q[3];

// Hadamard final nos qubits de entrada
for i in range 0 to 3 {
    h q[i];
}

measure q[0] -> c[0];
measure q[1] -> c[1];
measure q[2] -> c[2];
// Resultado esperado: c = 101
```

---

## Controle de Fluxo

### For — Hadamard em todos os qubits

```
EIEZ 3.0;
qreg q[5];
creg c[5];

for i in range 0 to 5 {
    h q[i];
}

for i in range 0 to 5 {
    measure q[i] -> c[i];
}
```

---

### While — medição repetida até obter 1

```
EIEZ 3.0;
qreg q[1];
creg c[1];

while(c[0] != 1) {
    h q[0];
    measure q[0] -> c[0];
}
// Garante que c[0] = 1 ao final
```

---

### Repeat-Until — ao menos uma tentativa

```
EIEZ 3.0;
qreg q[1];
creg c[1];

repeat {
    h q[0];
    measure q[0] -> c[0];
} until(c[0] >= 1);
```

---

## Múltiplos Registradores

### Código de detecção de erro simples

```
EIEZ 3.0;
qreg data[3];
qreg ancilla[2];
creg sindrome[2];
creg resultado[3];

// Preparar estado lógico |0_L>
h data[0];
cx data[0], data[1];
cx data[0], data[2];

// Medir síndromes (detecção de erro)
cx data[0], ancilla[0];
cx data[1], ancilla[0];
cx data[1], ancilla[1];
cx data[2], ancilla[1];

measure ancilla[0] -> sindrome[0];
measure ancilla[1] -> sindrome[1];

// Medir qubits de dados
measure data[0] -> resultado[0];
measure data[1] -> resultado[1];
measure data[2] -> resultado[2];
```

---

### Múltiplos gates otimizados

```
EIEZ 3.0;
qreg q[4];
creg c[4];

// Otimizar cada par de qubits separadamente
optimize q[0], q[1] using coherence as tau01;
optimize q[2], q[3] using stability as tau23;

let fase1 = tau01 * pi;
let fase2 = tau23 * pi;

h q[0];
rx(fase1) q[0];
cx q[0], q[1];

h q[2];
rx(fase2) q[2];
cx q[2], q[3];

measure q[0] -> c[0];
measure q[1] -> c[1];
measure q[2] -> c[2];
measure q[3] -> c[3];
```

---

## Como Usar os Exemplos

### Compilar

```python
import sys
sys.path.insert(0, "src")
from eiez import compile_source

with open("meu_exemplo.eiez") as f:
    source = f.read()

# QASM 2.0
print(compile_source(source, target="qasm2"))

# QASM 3.0
print(compile_source(source, target="qasm3"))
```

### Simular

```python
from eiez import simulate

with open("meu_exemplo.eiez") as f:
    source = f.read()

results = simulate(source, shots=100)

# Contar resultados
from collections import Counter
contagem = Counter(
    "".join(str(b) for b in r["creg"])
    for r in results
)
print(contagem)
# Ex: Counter({'11': 51, '00': 49})
```

### Inline (sem arquivo)

```python
from eiez import compile_source

source = """
EIEZ 1.0;
qreg q[2];
creg c[2];
h q[0];
cx q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
"""

print(compile_source(source))
```
