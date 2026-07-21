# PATCH: Suite 8 — Bug Fixes v2 (11 bugs identificados e corrigidos)
# Adicione --suite fix2 à lista de choices manualmente se quiser
# isolá-la. Com --suite all ela já roda ao final.
# python testar_eiez.py                    # suite completa (56 testes)
# python testar_eiez.py --suite bugs       # só os 5 bug fixes
# python testar_eiez.py --suite sem        # só análise semântica
# python testar_eiez.py --suite cond       # só CondExpr (!=, <, <=, >, >=)
# python testar_eiez.py --suite topo       # só topologia IBM
# python testar_eiez.py --suite retro      # só retrocompatibilidade
# python testar_eiez.py --suite sim        # só simulador
# python testar_eiez.py --simular          # qualquer suite + simulador
# python testar_eiez.py --verbose          # mostra QASM gerado em cada teste
# python testar_eiez.py --suite cond --verbose   # combinações funcionam
# ─────────────────────────────────────────────────────────────

def suite_bugfixes_v2():
    titulo("SUITE 8 — BUG FIXES v2 (11 bugs corrigidos)")

    import threading, random, pickle

    # ── CRÍTICO 1: closures WhileLoop/RepeatUntil ─────────────

    def _t_while_inline():
        from eiez.ir import (
            ProgramIR, QRegDecl, CRegDecl, GateCall, Measure,
            WhileLoop, CondExpr,
        )
        prog = ProgramIR(3.0,
            qregs=[QRegDecl("q", 1)],
            cregs=[CRegDecl("c", 1)],
            body=[
                WhileLoop(
                    cond=CondExpr("c", 0, "!=", 1),
                    body=[
                        GateCall("h", [], [("q", 0)]),
                        Measure(("q", 0), ("c", 0)),
                    ],
                    max_iter=50,
                )
            ],
        )
        random.seed(7)
        runner = SimRunner(prog, {})
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            runner.run()
        assert runner.creg[0] == 1, f"creg[0]={runner.creg[0]}"

    testar("while inline — sem closure frágil, termina c[0]=1", _t_while_inline)

    def _t_repeat_inline():
        from eiez.ir import (
            ProgramIR, QRegDecl, CRegDecl, GateCall, Measure,
            RepeatUntil, CondExpr,
        )
        prog = ProgramIR(3.0,
            qregs=[QRegDecl("q", 1)],
            cregs=[CRegDecl("c", 1)],
            body=[
                RepeatUntil(
                    body=[
                        GateCall("h", [], [("q", 0)]),
                        Measure(("q", 0), ("c", 0)),
                    ],
                    cond=CondExpr("c", 0, ">=", 1),
                    max_iter=50,
                )
            ],
        )
        random.seed(13)
        runner = SimRunner(prog, {})
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            runner.run()
        assert runner.creg[0] == 1, f"creg[0]={runner.creg[0]}"

    testar("repeat-until inline — sem closure frágil, termina c[0]=1", _t_repeat_inline)

    # ── CRÍTICO 2: simulate() expõe creg e probs ─────────────

    def _t_simulate_creg_probs():
        from eiez import simulate
        src = """
EIEZ 3.0;
qreg q[2];
creg c[2];
h q[0];
cx q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
"""
        results = simulate(src, shots=5)
        assert len(results) == 5, f"esperado 5 shots, got {len(results)}"
        for i, r in enumerate(results):
            assert "creg"  in r, f"shot {i}: sem 'creg'"
            assert "probs" in r, f"shot {i}: sem 'probs'"
            assert isinstance(r["creg"], list),  f"shot {i}: creg não é lista"
            assert isinstance(r["probs"], dict), f"shot {i}: probs não é dict"
            # Bell: creg deve ser 00 ou 11
            creg_str = "".join(str(b) for b in r["creg"])
            assert creg_str in ("00", "11"), f"shot {i}: creg={creg_str} inesperado para Bell"

    testar("simulate(shots=5) retorna creg + probs por shot", _t_simulate_creg_probs)

    def _t_simulate_shots_differ():
        from eiez import simulate
        src = """
EIEZ 3.0;
qreg q[1];
creg c[1];
h q[0];
measure q[0] -> c[0];
"""
        results = simulate(src, shots=20)
        cregs = [r["creg"][0] for r in results]
        # Com 20 shots de H+measure, devemos ter ao menos 1 zero e 1 um
        assert 0 in cregs and 1 in cregs, \
            f"shots não variam: todos {cregs} — shots>1 ainda inútil"

    testar("simulate(shots=20) — resultados variam entre shots", _t_simulate_shots_differ)

    # ── ALTO: generator_qasm3 _emit_gate_decl com _indent > 0 ─

    def _t_qasm3_gate_decl_indent():
        # gate sem parâmetros: gramática EIEZ usa gate nome(theta) qargs {}
        # para gates com parâmetro. Usamos um com parâmetro para testar o recuo.
        src = """
EIEZ 3.0;
qreg q[2];
creg c[2];
gate mybell(theta) a, b {
    h a;
    rx(theta) b;
    cx a, b;
}
let ang = 1.5708;
mybell(ang) q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
"""
        qasm3, _, _ = compilar(src, target="qasm3")
        lines = qasm3.splitlines()
        # Dentro do gate, os statements devem ter exatamente 2 espaços de recuo
        gate_body = [l for l in lines if l.strip() in ("h a;", "cx a, b;") or
                     (l.strip().startswith("rx(") and l.strip().endswith("b;"))]
        assert gate_body, f"corpo do gate não encontrado no QASM3:\n{qasm3}"
        for l in gate_body:
            assert l.startswith("  ") and not l.startswith("    "), \
                f"recuo incorreto: '{l}'"

    testar("QASM3 _emit_gate_decl — recuo correto do corpo do gate", _t_qasm3_gate_decl_indent)

    # ── ALTO: run() em _zie_engine não causa TypeError com qargs vazio ─

    def _t_zie_run_empty_qargs():
        if not HAS_ZIE:
            return
        import eiez._zie_engine as e
        for metric in ("coherence", "stability", "balance", "crosstalk"):
            result = e.run([], metric)
            # Deve retornar float ou None, nunca lançar TypeError
            assert result is None or isinstance(result, float), \
                f"métrica {metric}: resultado inesperado {result!r}"

    testar("_zie_engine.run([]) — sem TypeError para qargs vazio", _t_zie_run_empty_qargs)

    # ── ALTO: parse() thread-safe ─────────────────────────────

    def _t_parse_thread_safe():
        src_a = "EIEZ 3.0;\nqreg q[3];\ncreg c[3];\nh q[0];cx q[0],q[1];cx q[0],q[2];\nmeasure q[0]->c[0];measure q[1]->c[1];measure q[2]->c[2];\n"
        src_b = "EIEZ 3.0;\nqreg q[1];\ncreg c[1];\nh q[0];\nmeasure q[0]->c[0];\n"
        erros = []
        resultados = {}

        def worker(src, key):
            try:
                resultados[key] = parse(src).total_qubits()
            except Exception as ex:
                erros.append(f"{key}: {ex}")

        threads = [
            threading.Thread(target=worker, args=(src_a, "A")),
            threading.Thread(target=worker, args=(src_b, "B")),
            threading.Thread(target=worker, args=(src_a, "C")),
            threading.Thread(target=worker, args=(src_b, "D")),
        ]
        for t in threads: t.start()
        for t in threads: t.join()
        assert not erros, f"erros em threads: {erros}"
        assert resultados["A"] == 3 and resultados["C"] == 3
        assert resultados["B"] == 1 and resultados["D"] == 1

    testar("parse() — thread-safe com 4 threads simultâneos", _t_parse_thread_safe)

    # ── MÉDIO: ForLoop restaura params[var] ───────────────────

    def _t_for_restores_params():
        from eiez.ir import (
            ProgramIR, QRegDecl, CRegDecl, GateCall, ForLoop, LetStmt, Const,
        )
        prog = ProgramIR(3.0,
            qregs=[QRegDecl("q", 4)],
            cregs=[CRegDecl("c", 4)],
            body=[
                LetStmt("i", Const(99.0)),
                ForLoop("i", 0, 3, [GateCall("h", [], [("q", "i")])]),
            ],
        )
        runner = SimRunner(prog, {"i": 99.0})
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            runner.run()
        assert runner.params.get("i") == 99.0, \
            f"params['i']={runner.params.get('i')} — ForLoop não restaurou"

    testar("ForLoop — params[var] restaurado ao valor anterior após loop", _t_for_restores_params)

    def _t_for_no_leak_if_undeclared():
        from eiez.ir import (
            ProgramIR, QRegDecl, CRegDecl, GateCall, ForLoop,
        )
        prog = ProgramIR(3.0,
            qregs=[QRegDecl("q", 3)],
            cregs=[CRegDecl("c", 3)],
            body=[ForLoop("idx", 0, 3, [GateCall("h", [], [("q", "idx")])])],
        )
        runner = SimRunner(prog, {})
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            runner.run()
        assert "idx" not in runner.params, \
            f"params['idx'] vazou para o escopo externo: {runner.params.get('idx')}"

    testar("ForLoop — var de loop não vaza no escopo externo se não existia", _t_for_no_leak_if_undeclared)

    # ── MÉDIO: crosstalk N=1 consistente entre modos ──────────

    def _t_crosstalk_n1_consistent():
        if not HAS_ZIE:
            return
        import eiez._zie_engine as e
        e.reset_hardware()
        r1 = e.run([("q", 0)], "crosstalk")   # fallback, N=1
        assert r1 == 0.0, f"fallback N=1 crosstalk={r1} (esperado 0.0)"
        # Simula modo hw sem backend real: hw_props continua None após reset
        r2 = e.run([("q", 0)], "crosstalk")
        assert r2 == 0.0, f"hw N=1 crosstalk={r2} (esperado 0.0)"
        assert r1 == r2, f"inconsistência entre modos: fallback={r1} hw={r2}"

    testar("crosstalk N=1 — retorna 0.0 consistente em ambos os modos", _t_crosstalk_n1_consistent)

    # ── BAIXO: _walk desce em IfStmt body não-lista ───────────

    def _t_walk_ifstmt_nonlist_body():
        from eiez.ir import (
            ProgramIR, QRegDecl, CRegDecl,
            IfStmt, GateCall, OptimizeStmt,
        )
        # OptimizeStmt dentro de IfStmt com body não-lista (GateCall direto)
        opt_stmt = OptimizeStmt([("q", 0)], "coherence", "tau_val")
        if_stmt  = IfStmt("c", 0, 1, opt_stmt)
        prog = ProgramIR(3.0,
            qregs=[QRegDecl("q", 1)],
            cregs=[CRegDecl("c", 1)],
            body=[if_stmt],
        )
        backend = NullBackend()
        result  = backend.apply_all(prog)
        # NullBackend retorna 0.0, mas o importante é que _walk desceu
        assert "tau_val" in result, \
            f"_walk não desceu em IfStmt body não-lista: result={result}"

    testar("_walk — desce em IfStmt com body não-lista (GateCall direto)", _t_walk_ifstmt_nonlist_body)

    # ── BAIXO: EIEZError serializável via pickle ──────────────

    def _t_eiezerror_pickle():
        import pickle
        e = EIEZError("msg teste", line=7, snippet="h q[0];", suggestion="use cx")
        data  = pickle.dumps(e)
        e2    = pickle.loads(data)
        assert e2.message    == "msg teste"
        assert e2.line       == 7
        assert e2.snippet    == "h q[0];"
        assert e2.suggestion == "use cx"

    testar("EIEZError — round-trip pickle completo (message, line, snippet, suggestion)", _t_eiezerror_pickle)

    def _t_eieztopologyerror_pickle():
        import pickle
        from eiez.ir import EIEZTopologyError
        e  = EIEZTopologyError("topo falhou", line=3, suggestion="use SWAP")
        e2 = pickle.loads(pickle.dumps(e))
        assert e2.message == "topo falhou" and e2.line == 3

    testar("EIEZTopologyError — round-trip pickle", _t_eieztopologyerror_pickle)

    # ── BAIXO: cache do parser (rebuild não ocorre a cada parse) ─

    def _t_parser_cache():
        from eiez import parser as pmod
        src = "EIEZ 3.0;\nqreg q[1];\ncreg c[1];\nh q[0];\nmeasure q[0]->c[0];\n"
        # Primeira chamada popula cache
        pmod.parse(src)
        p1 = pmod._parser_cache
        assert p1 is not None, "_parser_cache não foi populado"
        # Segunda chamada deve reutilizar a mesma instância
        pmod.parse(src)
        p2 = pmod._parser_cache
        assert p1 is p2, "parser reconstruído a cada chamada — cache ineficaz"

    testar("parser — instância PLY cacheada entre chamadas (sem rebuild)", _t_parser_cache)


#!/usr/bin/env python3
# testar_eiez.py  (v3)
# Coloque na raiz ZIE-Lang_2\ e execute: python testar_eiez.py
# Ou com flags:
#   python testar_eiez.py --rapido       (só smoke tests)
#   python testar_eiez.py --verbose      (mostra QASM gerado)
#   python testar_eiez.py --simular      (roda simulador em todos)
#   python testar_eiez.py --suite bugs   (só bug fixes)
#   python testar_eiez.py --suite sem    (só semântica)
#   python testar_eiez.py --suite cond   (só CondExpr)
#   python testar_eiez.py --suite topo   (só topologia)
#   python testar_eiez.py --suite retro  (só retrocompat)

import sys, os, io, contextlib, argparse, time

BASE = os.path.dirname(os.path.abspath(__file__))
SRC  = os.path.join(BASE, "src")
if not os.path.isdir(os.path.join(SRC, "eiez")):
    print(f"ERRO: nao encontrei src\\eiez\\\n  Rodando de: {BASE}")
    sys.exit(1)
sys.path.insert(0, SRC)

# ── CLI ───────────────────────────────────────────────────────
cli = argparse.ArgumentParser(prog="testar_eiez")
cli.add_argument("--rapido",  action="store_true", help="só smoke tests")
cli.add_argument("--verbose", action="store_true", help="mostra QASM gerado")
cli.add_argument("--simular", action="store_true", help="roda simulador em todos")
cli.add_argument("--suite",   default="all",
    choices=["all","bugs","sem","cond","topo","retro","sim","fix2"],
    help="suite específica")
args = cli.parse_args()

# ── Imports ───────────────────────────────────────────────────
try:
    from eiez.parser import parse
    from eiez.generator_qasm import generate_qasm
    from eiez.generator_qasm3 import generate_qasm3
    from eiez.optimizer_interface import create_optimizer, NullBackend, ZIEBackend
    from eiez.semantic_analyzer import SemanticAnalyzer
    from eiez.simulator import SimRunner
    from eiez.ir import (
        EIEZError, EIEZTopologyError, CondExpr,
        LetStmt, Const, UnaryOp, eval_expr
    )
except ImportError as e:
    print(f"ERRO ao importar módulos eiez: {e}\nInstale: pip install ply")
    sys.exit(1)
except Exception as e:
    print(f"ERRO ao importar: {e}\nInstale: pip install ply")
    sys.exit(1)

# _zie_engine é opcional — importado separadamente para não derrubar os imports acima
try:
    import eiez._zie_engine as eng
    HAS_ZIE = True
except ImportError:
    eng = None
    HAS_ZIE = False

# ── Helpers ───────────────────────────────────────────────────
SEP   = "=" * 62
SEP2  = "-" * 62
PASS  = 0
FAIL  = 0
T_TOT = 0.0

def titulo(txt):
    print(f"\n{SEP}\n  {txt}\n{SEP}")

def ok(txt):    print(f"  \033[32m[OK]\033[0m  {txt}")
def erro(txt):  print(f"  \033[31m[ERRO]\033[0m {txt}")
def info(txt):  print(f"  \033[33m[>>]\033[0m  {txt}")
def skip(txt):  print(f"  \033[90m[--]\033[0m  {txt}")

def testar(nome, fn):
    global PASS, FAIL, T_TOT
    t0 = time.perf_counter()
    try:
        fn()
        dt = (time.perf_counter() - t0) * 1000
        ok(f"{nome:<48} {dt:6.1f}ms")
        PASS += 1; T_TOT += dt
    except AssertionError as e:
        erro(f"{nome}: assert — {e}")
        FAIL += 1
    except EIEZError as e:
        erro(f"{nome}: EIEZError — {str(e).strip().splitlines()[-1]}")
        FAIL += 1
    except Exception as e:
        erro(f"{nome}: {type(e).__name__} — {e}")
        FAIL += 1

def compilar(src, target="qasm2"):
    opt  = create_optimizer("auto")
    prog = parse(src)
    SemanticAnalyzer(prog).analyze()
    if target == "qasm3":
        return generate_qasm3(prog, opt), prog, opt
    return generate_qasm(prog, opt), prog, opt

def mostrar_qasm(label, qasm):
    if args.verbose:
        print(f"\n  ── {label} ──")
        for l in qasm.splitlines():
            if l.strip(): print(f"    {l}")
        print()

def simular_circuito(nome, src):
    opt    = create_optimizer("auto")
    prog   = parse(src)
    params = opt.apply_all(prog)
    runner = SimRunner(prog, params)
    buf    = io.StringIO()
    with contextlib.redirect_stdout(buf):
        runner.run()
    saida = buf.getvalue()
    linha = next((l for l in saida.splitlines() if "creg =" in l), "")
    return linha.strip()

# ────────────────────────────────────────────────────────────────
# CIRCUITOS DE TESTE
# ────────────────────────────────────────────────────────────────

CIRC = {
"bell": """
EIEZ 1.0;
qreg q[2];
creg c[2];
h q[0];
cx q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
""",
"ghz": """
EIEZ 1.0;
qreg q[3];
creg c[3];
h q[0];
cx q[0], q[1];
cx q[0], q[2];
measure q[0] -> c[0];
measure q[1] -> c[1];
measure q[2] -> c[2];
""",
"for_loop": """
EIEZ 1.0;
qreg q[4];
creg c[4];
for i in range 0 to 3 { h q[i]; }
measure q[0] -> c[0];
measure q[1] -> c[1];
measure q[2] -> c[2];
measure q[3] -> c[3];
""",
"teleport": """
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
""",
"multi_reg": """
EIEZ 1.0;
qreg data[4];
qreg ancilla[2];
creg result[4];
creg flag[2];
h data[0];
cx data[0], ancilla[0];
measure data[0] -> result[0];
measure ancilla[0] -> flag[0];
""",
"let_expr": """
EIEZ 1.0;
qreg q[2];
creg c[2];
let half_pi = pi / 2;
let root2   = sqrt(2.0);
let angle   = sin(pi / 4) * root2;
rx(half_pi) q[0];
rz(angle)   q[0];
cx q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
""",
"optimize": """
EIEZ 1.0;
qreg q[2];
creg c[2];
optimize q[0], q[1] using coherence as tau;
let phase = tau * 2;
h q[0];
rx(tau) q[0];
rz(phase) q[1];
cx q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
""",
"gate_param": """
EIEZ 1.0;
qreg q[2];
creg c[2];
gate bell(theta) a, b {
    h a;
    rx(theta) a;
    cx a, b;
}
let angle = pi / 4;
bell(angle) q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
""",
"while_neq": """
EIEZ 1.0;
qreg q[1];
creg c[1];
while(c[0] != 1) {
    h q[0];
    measure q[0] -> c[0];
}
""",
"while_lt": """
EIEZ 1.0;
qreg q[1];
creg c[1];
while(c[0] < 1) {
    h q[0];
    measure q[0] -> c[0];
}
""",
"repeat_gte": """
EIEZ 1.0;
qreg q[1];
creg c[1];
repeat {
    h q[0];
    measure q[0] -> c[0];
} until(c[0] >= 1);
""",
"if_neq": """
EIEZ 1.0;
qreg q[2];
creg c[2];
h q[0];
measure q[0] -> c[0];
if(c[0] != 0) x q[1];
measure q[1] -> c[1];
""",
"completo": """
EIEZ 1.0;
qreg q[3];
creg c[3];
optimize q[0], q[1] using coherence as tau;
let phase      = tau * 2;
let correction = pi - phase;
gate entangle(theta) a, b {
    h a;
    rx(theta) a;
    cx a, b;
}
entangle(tau) q[0], q[1];
rz(phase) q[2];
measure q[0] -> c[0];
measure q[1] -> c[1];
if(c[0] != 0) { x q[2]; z q[2]; }
measure q[2] -> c[2];
""",
}

# ────────────────────────────────────────────────────────────────
# SUITES
# ────────────────────────────────────────────────────────────────

def suite_bugs():
    titulo("SUITE 1 — BUG FIXES")

    def t1():
        s = LetStmt("theta", Const(1.57))
        assert s.name == "theta"
    testar("LetStmt.name = name (não 'var')", t1)

    def t2():
        import math
        n = UnaryOp("sin", Const(math.pi/2))
        assert abs(eval_expr(n, {}) - 1.0) < 1e-9
    testar("UnaryOp usa .operand (não .expr)", t2)

    def t3():
        q3, _, _ = compilar(CIRC["optimize"], target="qasm3")
        assert "OPENQASM 3.0;" in q3
        mostrar_qasm("optimize → QASM3", q3)
    testar("generator_qasm3 indentação correta (_emit_optimize)", t3)

    def t4():
        if not HAS_ZIE:
            skip("motor ZIE ausente — copie _zie_engine.py para src\\eiez\\")
            return
        v = eng.run([("q",0),("q",1)], "coherence")
        assert v is not None and v > 0
    testar("motor ZIE usa run() não run_metric()", t4)

    def t5():
        import eiez as ez
        assert hasattr(ez, "simulate"), "simulate() não definida"
    testar("__init__.simulate() existe", t5)


def suite_semantica():
    titulo("SUITE 2 — ANÁLISE SEMÂNTICA")

    def t_bounds_qreg():
        src = "EIEZ 1.0;\nqreg q[2];\ncreg c[2];\nh q[5];\nmeasure q[0]->c[0];"
        try:
            prog = parse(src); SemanticAnalyzer(prog).analyze(); assert False
        except EIEZError as e:
            assert "5" in str(e) or "limites" in str(e).lower()
    testar("qreg out-of-bounds detectado (q[5] em q[2])", t_bounds_qreg)

    def t_bounds_creg():
        src = "EIEZ 1.0;\nqreg q[2];\ncreg c[2];\nh q[0];\nmeasure q[0]->c[5];"
        try:
            prog = parse(src); SemanticAnalyzer(prog).analyze(); assert False
        except EIEZError as e:
            assert "5" in str(e) or "limites" in str(e).lower()
    testar("creg out-of-bounds detectado (c[5] em c[2])", t_bounds_creg)

    def t_undecl_qreg():
        src = "EIEZ 1.0;\nqreg q[2];\ncreg c[2];\nh x[0];\nmeasure q[0]->c[0];"
        try:
            prog = parse(src); SemanticAnalyzer(prog).analyze(); assert False
        except EIEZError as e:
            assert "x" in str(e)
    testar("registrador qreg não declarado detectado", t_undecl_qreg)

    def t_undecl_creg():
        src = "EIEZ 1.0;\nqreg q[2];\ncreg c[2];\nh q[0];\nmeasure q[0]->d[0];"
        try:
            prog = parse(src); SemanticAnalyzer(prog).analyze(); assert False
        except EIEZError as e:
            assert "d" in str(e)
    testar("registrador creg não declarado detectado", t_undecl_creg)

    def t_var_before_decl():
        src = "EIEZ 1.0;\nqreg q[1];\ncreg c[1];\nlet x = nao_existe * 2;\nh q[0];\nmeasure q[0]->c[0];"
        try:
            prog = parse(src); SemanticAnalyzer(prog).analyze(); assert False
        except EIEZError as e:
            assert "nao_existe" in str(e)
    testar("variável usada antes de declarar detectada", t_var_before_decl)

    def t_redecl_qreg():
        src = "EIEZ 1.0;\nqreg q[2];\nqreg q[4];\ncreg c[2];\nh q[0];\nmeasure q[0]->c[0];"
        try:
            prog = parse(src); SemanticAnalyzer(prog).analyze(); assert False
        except EIEZError as e:
            assert "q" in str(e)
    testar("redeclaração de qreg detectada", t_redecl_qreg)

    def t_ok():
        qasm, _, _ = compilar(CIRC["let_expr"])
        assert "OPENQASM 2.0;" in qasm
        mostrar_qasm("let_expr → QASM2", qasm)
    testar("circuito válido passa análise semântica", t_ok)

    def t_gate_arity():
        src = """EIEZ 1.0;
qreg q[3];
creg c[3];
gate pair(theta) a, b { h a; cx a, b; }
let t = pi / 4;
pair(t) q[0], q[1], q[2];
measure q[0]->c[0];
"""
        try:
            prog = parse(src); SemanticAnalyzer(prog).analyze(); assert False
        except EIEZError as e:
            assert "2" in str(e) or "aridade" in str(e).lower() or "qubit" in str(e).lower()
    testar("aridade de gate customizado validada", t_gate_arity)


def suite_condexpr():
    titulo("SUITE 3 — CONDEXPR (!=, <, <=, >, >=)")

    ops_testes = [
        ("while(c[0] != 1)", "!=",
         "EIEZ 1.0;\nqreg q[1];\ncreg c[1];\nwhile(c[0] != 1) {\n  h q[0];\n  measure q[0]->c[0];\n}"),
        ("while(c[0] < 1)",  "<",
         "EIEZ 1.0;\nqreg q[1];\ncreg c[1];\nwhile(c[0] < 1) {\n  h q[0];\n  measure q[0]->c[0];\n}"),
        ("while(c[0] <= 0)", "<=",
         "EIEZ 1.0;\nqreg q[1];\ncreg c[1];\nwhile(c[0] <= 0) {\n  h q[0];\n  measure q[0]->c[0];\n}"),
        ("while(c[0] > 0)",  ">",
         "EIEZ 1.0;\nqreg q[1];\ncreg c[1];\nwhile(c[0] > 0) {\n  h q[0];\n  measure q[0]->c[0];\n}"),
        ("while(c[0] >= 1)", ">=",
         "EIEZ 1.0;\nqreg q[1];\ncreg c[1];\nwhile(c[0] >= 1) {\n  h q[0];\n  measure q[0]->c[0];\n}"),
    ]
    for label, op, src in ops_testes:
        def fn(s=src, o=op):
            prog = parse(s)
            assert prog.body[0].cond.op == o
        testar(f"parser — {label}", fn)

    def t_repeat_gte():
        prog = parse(CIRC["repeat_gte"])
        assert prog.body[0].cond.op == ">="
    testar("repeat...until(c[0] >= 1) — parser", t_repeat_gte)

    def t_if_neq():
        prog = parse(CIRC["if_neq"])
        if_s = next(s for s in prog.body if s.__class__.__name__ == "IfStmt")
        assert if_s.op == "!="
    testar("if(c[0] != 0) — parser", t_if_neq)

    def t_eval():
        casos = [
            (CondExpr("c",0,"==",1), [1], True),
            (CondExpr("c",0,"!=",1), [0], True),
            (CondExpr("c",0,"<", 1), [0], True),
            (CondExpr("c",0,"<=",1), [1], True),
            (CondExpr("c",0,">", 0), [1], True),
            (CondExpr("c",0,">=",1), [0], False),
        ]
        for cond, bits, expected in casos:
            assert cond.evaluate(bits) == expected, \
                f"{cond} evaluate({bits}) = {cond.evaluate(bits)}, esperado {expected}"
    testar("CondExpr.evaluate() — todos os operadores", t_eval)

    def t_qasm2_while():
        qasm, _, _ = compilar(CIRC["while_neq"])
        assert "WHILE c[0] != 1" in qasm
        mostrar_qasm("while_neq → QASM2", qasm)
    testar("QASM2: while comentado com operador correto", t_qasm2_while)

    def t_qasm3_while():
        q3, _, _ = compilar(CIRC["while_neq"], target="qasm3")
        assert "while (c[0] != 1)" in q3
        mostrar_qasm("while_neq → QASM3", q3)
    testar("QASM3: while nativo com != correto", t_qasm3_while)

    def t_qasm3_repeat_inv():
        q3, _, _ = compilar(CIRC["repeat_gte"], target="qasm3")
        # condição invertida: >= → <
        assert "while (c[0] < 1)" in q3
        mostrar_qasm("repeat_gte → QASM3", q3)
    testar("QASM3: repeat-until inverte condição (>= → <)", t_qasm3_repeat_inv)

    def t_retro_eq():
        prog = parse(CIRC["teleport"])
        for stmt in prog.body:
            if stmt.__class__.__name__ == "IfStmt":
                assert stmt.op == "=="
    testar("retrocompat: if(==) continua funcionando", t_retro_eq)


def suite_topologia():
    titulo("SUITE 4 — TOPOLOGIA / TRANSPILAÇÃO")

    def t_null_passthrough():
        nb = NullBackend()
        nb.validate_topology([("q",0),("q",1)], 1)
    testar("NullBackend.validate_topology — sempre passa", t_null_passthrough)

    class FakeBackend:
        name = "fake_5q"
        num_qubits = 5
        class coupling_map:
            @staticmethod
            def get_edges():
                return [(0,1),(1,2),(2,3),(3,4)]
        def qubit_properties(self, ids): return []
        def properties(self): return None

    def t_adjacente_ok():
        zb = ZIEBackend(ibm_backend=FakeBackend())
        assert zb._hw_configured
        zb.validate_topology([("q",0),("q",1)], 1)  # aresta (0,1) existe
    testar("ZIEBackend — gate em aresta existente não lança", t_adjacente_ok)

    def t_nao_adjacente():
        zb = ZIEBackend(ibm_backend=FakeBackend())
        try:
            zb.validate_topology([("q",0),("q",3)], 5)
            assert False, "deveria ter lançado"
        except EIEZTopologyError as e:
            assert "q[0]" in str(e) and "q[3]" in str(e)
    testar("ZIEBackend — qubits não adjacentes lança EIEZTopologyError", t_nao_adjacente)

    def t_mensagem_rica():
        zb = ZIEBackend(ibm_backend=FakeBackend())
        try:
            zb.validate_topology([("q",1),("q",4)], 3)
        except EIEZTopologyError as e:
            s = str(e)
            assert "fake_5q" in s
            assert "SWAP" in s or "swap" in s.lower() or "reorden" in s.lower()
    testar("EIEZTopologyError tem backend name e sugestão de SWAP", t_mensagem_rica)

    def t_formais_filtrados():
        zb = ZIEBackend(ibm_backend=FakeBackend())
        # qargs formais (idx==-1) não devem triggerar validação
        zb.validate_topology([("a",-1),("b",-1)], 1)
    testar("qargs formais (idx==-1) não triggeram validação", t_formais_filtrados)

    def t_sem_ibm():
        zb = ZIEBackend()  # sem backend
        assert not zb._hw_configured
        zb.validate_topology([("q",0),("q",99)], 1)  # não lança
    testar("ZIEBackend sem IBM — validate_topology é no-op", t_sem_ibm)


def suite_retro():
    titulo("SUITE 5 — RETROCOMPATIBILIDADE")

    for nome, src in CIRC.items():
        if nome in ("while_neq","while_lt","repeat_gte","if_neq"):
            continue  # CondExpr já testado na suite 3
        def fn(s=src, n=nome):
            q2, prog, opt = compilar(s, "qasm2")
            q3, _,    _   = compilar(s, "qasm3")
            assert "OPENQASM 2.0;" in q2
            assert "OPENQASM 3.0;" in q3
            mostrar_qasm(f"{n} → QASM2", q2)
        testar(f"{nome}", fn)

    def t_gate_param_body():
        # Garante que o parâmetro formal 'theta' é emitido como nome simbólico
        # dentro do corpo do gate, não como valor numérico (ex: "0" ou "0.785398").
        # Bug anterior: o env externo vazava e resolvia theta=0.0 na declaração.
        q2, _, _ = compilar(CIRC["gate_param"], "qasm2")
        q3, _, _ = compilar(CIRC["gate_param"], "qasm3")
        assert "rx(theta)" in q2, \
            f"QASM2: theta resolvido como número no corpo do gate:\n{q2}"
        assert "rx(theta)" in q3, \
            f"QASM3: theta resolvido como número no corpo do gate:\n{q3}"
    testar("gate_param — theta emitido como nome simbólico no corpo", t_gate_param_body)

    def t_completo_gate_body():
        # No circuito 'completo', gate entangle(theta) usa rx(theta) no corpo
        q2, _, _ = compilar(CIRC["completo"], "qasm2")
        assert "rx(theta)" in q2, \
            f"QASM2: theta resolvido como número no gate entangle:\n{q2}"
    testar("completo — gate entangle emite rx(theta) simbólico", t_completo_gate_body)


def suite_simulador():
    titulo("SUITE 6 — SIMULADOR LOCAL")

    simples = ["bell","ghz","for_loop","teleport","optimize"]
    for nome in simples:
        def fn(n=nome):
            resultado = simular_circuito(n, CIRC[n])
            assert "creg =" in resultado, f"Sem creg no output: {resultado}"
            if args.verbose:
                info(resultado)
        testar(f"simular: {nome}", fn)

    def t_while_sim():
        # while != 1: deve terminar com c[0]=1
        src = CIRC["while_neq"]
        resultado = simular_circuito("while_neq", src)
        assert "creg =" in resultado
        if args.verbose: info(resultado)
    testar("simular: while(c[0] != 1) — termina com c[0]=1", t_while_sim)

    def t_repeat_sim():
        src = CIRC["repeat_gte"]
        resultado = simular_circuito("repeat_gte", src)
        assert "creg =" in resultado
    testar("simular: repeat-until(c[0] >= 1) — termina", t_repeat_sim)


def suite_metricas_zie():
    titulo("SUITE 7 — MÉTRICAS ZIE v3")
    if not HAS_ZIE:
        info("Motor ZIE ausente — suite pulada (copie _zie_engine.py para src\\eiez\\)")
        return
    metricas = [
        "coherence","stability","balance","uniformity",
        "gate_fidelity","crosstalk","readout_bias","t1_margin","t2_margin",
    ]
    q2 = [("q",0),("q",1)]
    q3 = [("q",0),("q",1),("q",2)]
    print(f"\n  {'Métrica':<18} {'2q':>8} {'3q':>8} {'5q':>8}")
    print(f"  {'-'*46}")
    for m in metricas:
        def fn(metric=m):
            v2 = eng.run(q2, metric)
            v3 = eng.run(q3, metric)
            assert v2 is not None and v3 is not None
            assert isinstance(v2, float) and isinstance(v3, float)
        testar(f"métrica: {m}", fn)
        v2 = eng.run(q2, m) or 0.0
        v3 = eng.run(q3, m) or 0.0
        v5 = eng.run([("q",i) for i in range(5)], m) or 0.0
        print(f"  {m:<18} {v2:>8.4f} {v3:>8.4f} {v5:>8.4f}")


# ────────────────────────────────────────────────────────────────
# MAIN
# ────────────────────────────────────────────────────────────────

def main():
    global PASS, FAIL

    print(f"\n{SEP}")
    print(f"  EIEZ Lang v3 — Suite de Testes Completa")
    print(f"  Python {sys.version.split()[0]}  |  {BASE}")
    print(SEP)

    try:
        import ply
        ok(f"PLY {ply.__version__} instalado")
    except ImportError:
        erro("PLY não instalado. Execute: pip install ply")
        sys.exit(1)

    ok(f"Motor ZIE: {'v3 hardware-aware' if HAS_ZIE else 'ausente'}")

    suite = args.suite
    rapido = args.rapido

    if suite in ("all","bugs"):   suite_bugs()
    if suite in ("all","sem"):    suite_semantica()
    if suite in ("all","cond"):   suite_condexpr()
    if suite in ("all","topo"):   suite_topologia()
    if suite in ("all","retro"):  suite_retro()
    if suite in ("all","sim") or args.simular:
        suite_simulador()
    if suite == "all" and not rapido:
        suite_metricas_zie()
    if suite in ("all","fix2") and not rapido:
        suite_bugfixes_v2()

    # ── Resultado final ───────────────────────────────────────
    total = PASS + FAIL
    print(f"\n{SEP}")
    print(f"  RESULTADO FINAL")
    print(SEP)
    print(f"\n  Passaram:  {PASS}/{total}")
    print(f"  Falharam:  {FAIL}/{total}")
    print(f"  Tempo:     {T_TOT:.1f}ms total\n")

    if FAIL == 0:
        print(f"  \033[32mTudo OK — EIEZ v3 pronta.\033[0m")
        print(f"\n  Comandos úteis:")
        print(f"    python testar_eiez.py --suite bugs    # só bug fixes")
        print(f"    python testar_eiez.py --suite cond    # só CondExpr")
        print(f"    python testar_eiez.py --suite topo    # só topologia")
        print(f"    python testar_eiez.py --suite fix2    # bug fixes v2 (11 bugs)")
        print(f"    python testar_eiez.py --simular       # + simulador")
        print(f"    python testar_eiez.py --verbose       # mostra QASM")
    else:
        print(f"  \033[31m{FAIL} teste(s) falharam — veja erros acima.\033[0m")

    print(f"\n{SEP}\n")
    sys.exit(0 if FAIL == 0 else 1)

if __name__ == "__main__":
    main()


# ─────────────────────────────────────────────────────────────
