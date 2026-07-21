# src/eiez_lang/simulator.py  (v3 — correções de bugs)
"""
Simulador statevector EIEZ v3.

Correções v3:
  - Bug 1 (_exec_in_gate): lista morta removida; lógica de mapeamento qmap
    estava duplicada com ramificações idênticas, tornando o código anterior
    inoperante. Agora usa apenas o loop correto.
  - Bug 2 (_exec/IfStmt): condição sempre avaliada como '==' ignorando stmt.op.
    Corrigido para usar stmt.cond.evaluate(), consistente com WhileLoop/RepeatUntil.
  - Bug 3 (Simulator.measure): precedência de operadores em Python causava
    '& 1 != result' ser interpretado como '& (1 != result)', rompendo o colapso
    do estado quando result==1. Corrigido com parênteses: '((... & 1) != result)'.
"""

from __future__ import annotations
import cmath, math, random
from typing import Dict, List, Tuple

from .ir import eval_expr, EIEZError

I = complex(0, 1)

def _h():
    s = 1/math.sqrt(2)
    return [[s,s],[s,-s]]

def _rx(t): c,s=math.cos(t/2),math.sin(t/2); return [[c,-I*s],[-I*s,c]]
def _ry(t): c,s=math.cos(t/2),math.sin(t/2); return [[c,-s],[s,c]]
def _rz(t): return [[cmath.exp(-I*t/2),0],[0,cmath.exp(I*t/2)]]

GATES_1Q = {
    "h":  _h,
    "x":  lambda: [[0,1],[1,0]],
    "y":  lambda: [[0,-I],[I,0]],
    "z":  lambda: [[1,0],[0,-1]],
    "s":  lambda: [[1,0],[0,I]],
    "t":  lambda: [[1,0],[0,cmath.exp(I*math.pi/4)]],
    "rx": _rx, "ry": _ry, "rz": _rz,
    "u1": lambda t: [[1,0],[0,cmath.exp(I*t)]],
    "u2": lambda p,l: [[1/math.sqrt(2), -cmath.exp(I*l)/math.sqrt(2)],
                        [cmath.exp(I*p)/math.sqrt(2), cmath.exp(I*(p+l))/math.sqrt(2)]],
}

GATES_2Q = {"cx", "cnot", "cz", "swap", "cy"}


class Simulator:
    def __init__(self, n_qubits: int):
        self.n    = n_qubits
        self.dim  = 2 ** n_qubits
        self.state = [complex(0)] * self.dim
        self.state[0] = complex(1)
        self.measurements: Dict[int, int] = {}

    def apply_gate(self, name: str, qubit: int, params: list = None):
        name = name.lower()
        if name not in GATES_1Q:
            return False   # gate desconhecido
        fn = GATES_1Q[name]
        params = params or []
        matrix = fn(*params) if params else fn()
        self._apply_1q(matrix, qubit)
        return True

    def apply_cx(self, ctrl: int, tgt: int):
        new = [complex(0)] * self.dim
        for idx in range(self.dim):
            c = (idx >> (self.n - 1 - ctrl)) & 1
            if c:
                new[idx ^ (1 << (self.n - 1 - tgt))] += self.state[idx]
            else:
                new[idx] += self.state[idx]
        self.state = new

    def apply_cz(self, ctrl: int, tgt: int):
        new = list(self.state)
        for idx in range(self.dim):
            if ((idx >> (self.n-1-ctrl)) & 1) and ((idx >> (self.n-1-tgt)) & 1):
                new[idx] = -self.state[idx]
        self.state = new

    def apply_swap(self, q0: int, q1: int):
        self.apply_cx(q0, q1)
        self.apply_cx(q1, q0)
        self.apply_cx(q0, q1)

    def measure(self, qubit: int) -> int:
        prob1 = sum(abs(self.state[i])**2
                    for i in range(self.dim) if (i >> (self.n-1-qubit)) & 1)
        result = 1 if random.random() < prob1 else 0
        self.measurements[qubit] = result
        for i in range(self.dim):
            if ((i >> (self.n-1-qubit)) & 1) != result:
                self.state[i] = complex(0)
        norm = math.sqrt(sum(abs(a)**2 for a in self.state))
        if norm > 1e-12:
            self.state = [a/norm for a in self.state]
        return result

    def probabilities(self) -> Dict[str, float]:
        return {
            format(i, f"0{self.n}b"): round(abs(self.state[i])**2, 4)
            for i in range(self.dim) if abs(self.state[i])**2 > 1e-6
        }

    def _apply_1q(self, matrix, qubit):
        new = [complex(0)] * self.dim
        for idx in range(self.dim):
            bit  = (idx >> (self.n-1-qubit)) & 1
            idx0 = idx & ~(1 << (self.n-1-qubit))
            idx1 = idx |  (1 << (self.n-1-qubit))
            if bit == 0:
                new[idx0] += matrix[0][0] * self.state[idx]
                new[idx1] += matrix[1][0] * self.state[idx]
            else:
                new[idx0] += matrix[0][1] * self.state[idx]
                new[idx1] += matrix[1][1] * self.state[idx]
        self.state = new


class SimRunner:
    def __init__(self, program, params: Dict[str, float]):
        self.program = program
        self.params  = dict(params)     # ambiente de variáveis
        self.sim     = Simulator(program.total_qubits())
        # creg unificado: offset por registrador
        self._creg_offsets = {}
        offset = 0
        for cr in program.cregs:
            self._creg_offsets[cr.name] = offset
            offset += cr.size
        self.creg = [0] * program.total_cbits()

        # Tabela de GateDecl para expansão
        self._gate_decls: Dict[str, object] = {}

        # Tabela de offsets de qreg
        self._qreg_offsets = {}
        offset = 0
        for qr in program.qregs:
            self._qreg_offsets[qr.name] = offset
            offset += qr.size

    def run(self):
        self._banner()
        # Registra gate decls antes de executar
        for stmt in self.program.body:
            if stmt.__class__.__name__ == "GateDecl":
                self._gate_decls[stmt.name.lower()] = stmt
        for stmt in self.program.body:
            self._exec(stmt)
        self._show_results()

    def _qubit_idx(self, qarg, loop_var=None, loop_val=None):
        reg, idx = qarg
        if isinstance(idx, str) and idx == loop_var:
            idx = loop_val
        base = self._qreg_offsets.get(reg, 0)
        return base + idx

    def _cbit_idx(self, carg):
        reg, idx = carg
        base = self._creg_offsets.get(reg, 0)
        return base + idx

    def _resolve_param(self, p):
        if p is None:
            return None
        try:
            return float(eval_expr(p, self.params))
        except Exception:
            if isinstance(p, (int, float)):
                return float(p)
            return self.params.get(str(p), 0.0)

    def _exec(self, stmt, loop_var=None, loop_val=None, local_env=None):
        n = stmt.__class__.__name__

        if n == "LetStmt":
            env = {**self.params, **(local_env or {})}
            try:
                val = eval_expr(stmt.expr, env)
            except EIEZError:
                val = 0.0
            self.params[stmt.name] = val
            self._log(f"  📝 let {stmt.name} = {val:.4f}")

        elif n == "GateCall":
            name   = stmt.name.lower()
            qubits = [self._qubit_idx(q, loop_var, loop_val) for q in stmt.qargs]
            params = [self._resolve_param(p) for p in stmt.params]

            # Gate de 2 qubits nativo
            # Label com nome original do registrador
            def _qlabel(qarg, qi, lv, lval):
                reg, idx = qarg
                if isinstance(idx, str) and idx == lv: idx = lval
                return f"{reg}[{idx}]"
            qlabels = [_qlabel(q, qi, loop_var, loop_val)
                       for q, qi in zip(stmt.qargs, qubits)]

            if name in ("cx","cnot") and len(qubits) == 2:
                self._log(f"  🔧 CX              {qlabels[0]}, {qlabels[1]}")
                self.sim.apply_cx(qubits[0], qubits[1])
            elif name == "cz" and len(qubits) == 2:
                self._log(f"  🔧 CZ              {qlabels[0]}, {qlabels[1]}")
                self.sim.apply_cz(qubits[0], qubits[1])
            elif name == "swap" and len(qubits) == 2:
                self._log(f"  🔧 SWAP            {qlabels[0]}, {qlabels[1]}")
                self.sim.apply_swap(qubits[0], qubits[1])
            elif len(qubits) == 1:
                label = f"{name.upper()}({params[0]:.4f})" if params else name.upper()
                self._log(f"  🔧 {label:<14} {qlabels[0]}")
                self.sim.apply_gate(name, qubits[0], params if params else [])
            elif name in self._gate_decls:
                # Gate customizado declarado — expande
                decl = self._gate_decls[name]
                self._log(f"  🔧 {name.upper()} (customizado) — expandindo")
                local = {p: v for p, v in zip(decl.params, params)}
                # mapeia qargs formais → qubits reais
                qmap = {fq: qubits[i] for i, fq in enumerate(decl.qargs)}
                for s in decl.body:
                    self._exec_in_gate(s, qmap, local)
            else:
                self._log(f"  ⚠ Gate '{name}' nao suportado — pulando")

        elif n == "Measure":
            qi = self._qubit_idx(stmt.qarg, loop_var, loop_val)
            ci = self._cbit_idx(stmt.carg)
            result = self.sim.measure(qi)
            self.creg[ci] = result
            qreg_n, qidx = stmt.qarg
            creg_n, cidx = stmt.carg
            if isinstance(qidx, str) and qidx == loop_var: qidx = loop_val
            self._log(f"  📏 measure {qreg_n}[{qidx}] -> {creg_n}[{cidx}] = {result}")

        elif n == "ForLoop":
            self._log(f"\n  🔄 FOR {stmt.var} in {stmt.start}..{stmt.end-1}")
            # FIX médio: salvar e restaurar params[stmt.var] para não corromper
            # variáveis do escopo externo com o mesmo nome após o loop
            _MISSING = object()
            saved = self.params.get(stmt.var, _MISSING)
            for i in range(stmt.start, stmt.end):
                self.params[stmt.var] = i
                for s in stmt.body:
                    self._exec(s, stmt.var, i)
            if saved is _MISSING:
                self.params.pop(stmt.var, None)
            else:
                self.params[stmt.var] = saved

        elif n == "WhileLoop":
            cond  = stmt.cond
            base  = self._creg_offsets.get(cond.creg, 0)
            size  = sum(r.size for r in self.program.cregs
                        if r.name == cond.creg)
            iters = 0
            self._log(f"\n  🔁 WHILE {cond}")
            # FIX crítico: inline em vez de closure — evita captura de variável
            # mutável e sobrescrita silenciosa entre WhileLoop/RepeatUntil aninhados
            while cond.evaluate(self.creg[base:base+size]) and iters < stmt.max_iter:
                iters += 1
                self._log(f"  🔁  iter {iters}")
                for s in stmt.body:
                    self._exec(s)
            self._log(f"  🔁 WHILE encerrado ({iters} iters)")

        elif n == "RepeatUntil":
            cond  = stmt.cond
            base  = self._creg_offsets.get(cond.creg, 0)
            size  = sum(r.size for r in self.program.cregs
                        if r.name == cond.creg)
            iters = 0
            self._log(f"\n  🔂 REPEAT-UNTIL {cond}")
            # FIX crítico: inline em vez de closure — mesmo motivo acima
            while True:
                iters += 1
                for s in stmt.body:
                    self._exec(s)
                if cond.evaluate(self.creg[base:base+size]) or iters >= stmt.max_iter:
                    break
            self._log(f"  🔂 REPEAT encerrado ({iters} iters)")

        elif n == "IfStmt":
            base  = self._creg_offsets.get(stmt.creg, 0)
            size  = sum(r.size for r in self.program.cregs if r.name == stmt.creg)
            creg_slice = self.creg[base:base + size]
            cond  = stmt.cond.evaluate(creg_slice)
            actual = self.creg[base + stmt.index]
            arrow = "✓ TRUE" if cond else f"✗ FALSE (c={actual})"
            self._log(f"  {'✓' if cond else '✗'} if {stmt.creg}[{stmt.index}] {stmt.op} {stmt.value} → {arrow}")
            if cond:
                body = stmt.body if isinstance(stmt.body, list) else [stmt.body]
                for s in body:
                    self._exec(s)

        elif n == "OptimizeStmt":
            val = self.params.get(stmt.varname, 0.0)
            self._log(f"  ⚙ optimize {stmt.varname} [{stmt.metric}] = {val:.4f}")

        elif n == "GateDecl":
            pass   # já registrado no início de run()

    def _exec_in_gate(self, stmt, qmap: dict, local_env: dict):
        """Executa statement dentro de GateDecl com qubits mapeados."""
        n = stmt.__class__.__name__
        if n == "GateCall":
            name   = stmt.name.lower()
            # Para qargs formais (idx==-1), o reg é o nome do parâmetro formal
            # mapeado via qmap → índice real no simulador.
            qubits = []
            for reg, idx in stmt.qargs:
                if idx == -1:
                    qubits.append(qmap.get(reg, 0))
                else:
                    base = self._qreg_offsets.get(reg, 0)
                    qubits.append(base + idx)

            env    = {**self.params, **local_env}
            params = []
            for p in stmt.params:
                try:
                    params.append(float(eval_expr(p, env)))
                except Exception:
                    params.append(local_env.get(str(p), 0.0))

            if name in ("cx","cnot") and len(qubits) == 2:
                self.sim.apply_cx(qubits[0], qubits[1])
            elif name == "cz" and len(qubits) == 2:
                self.sim.apply_cz(qubits[0], qubits[1])
            elif len(qubits) == 1:
                self.sim.apply_gate(name, qubits[0], params)

    def _log(self, msg):
        print(msg)

    def _banner(self):
        nq = self.program.total_qubits()
        nc = self.program.total_cbits()
        print()
        print("=" * 56)
        print(f"  EIEZ Simulator v3 — {nq} qubit{'s' if nq>1 else ''}")
        regs_q = " + ".join(f"{r.name}[{r.size}]" for r in self.program.qregs)
        regs_c = " + ".join(f"{r.name}[{r.size}]" for r in self.program.cregs)
        print(f"  qreg: {regs_q}")
        print(f"  creg: {regs_c}")
        print("=" * 56)
        print(f"  Estado inicial: |{'0'*nq}⟩\n")
        print("  ── Executando circuito ──")

    def _show_results(self):
        print()
        print("  ── Resultados ──")
        creg_str = "".join(str(b) for b in self.creg)
        print(f"  📊 creg = {creg_str}  ({int(creg_str,2) if creg_str else 0} decimal)")
        probs = self.sim.probabilities()
        print()
        print("  ── Probabilidades do estado final ──")
        for state, prob in sorted(probs.items(), key=lambda x: -x[1]):
            bar = "█" * int(prob*30) + "░" * (30-int(prob*30))
            print(f"  |{state}⟩  {bar}  {prob*100:5.1f}%")
        print()
        print("=" * 56)
        print()
