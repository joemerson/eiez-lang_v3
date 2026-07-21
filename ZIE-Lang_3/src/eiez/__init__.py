# src/eiez/__init__.py  (v3)
# Fix: simulate() implementada
# Fix: importa EIEZError para exposição pública

from .parser import parse
from .generator_qasm import generate_qasm
from .generator_qasm3 import generate_qasm3
from .optimizer_interface import create_optimizer
from .semantic_analyzer import SemanticAnalyzer
from .ir import EIEZError, EIEZTopologyError

__version__ = "2.0.0"
__license__ = "Patente BR 10 2025 024459 4 | Motor EIE/ZIE"


def compile_source(
    source: str,
    backend: str = "auto",
    target: str = "qasm2",
    ibm_backend=None,
) -> str:
    """Compila EIEZ → QASM 2.0 ou 3.0 com validação semântica e topológica."""
    program  = parse(source)
    analyzer = SemanticAnalyzer(program)
    analyzer.analyze()
    optimizer = create_optimizer(backend, ibm_backend=ibm_backend)
    _assert_hardware_constraints(program.body, optimizer)
    if target == "qasm3":
        return generate_qasm3(program, optimizer)
    return generate_qasm(program, optimizer)


def simulate(
    source: str,
    backend: str = "auto",
    shots: int = 1,
    ibm_backend=None,
) -> list:
    """
    Compila e simula localmente.

    Retorna lista de dicts por shot:
        output  — string com o log de execução
        creg    — lista de bits clássicos ao final do shot
        probs   — dict {estado: probabilidade} do statevector final

    FIX: anteriormente retornava apenas {"output": ...}, tornando shots>1
    completamente inútil — creg e probs nunca eram acessíveis pelo chamador.
    """
    from .simulator import SimRunner
    import io, contextlib

    program   = parse(source)
    analyzer  = SemanticAnalyzer(program)
    analyzer.analyze()
    optimizer = create_optimizer(backend, ibm_backend=ibm_backend)
    params    = optimizer.apply_all(program)

    resultados = []
    for _ in range(shots):
        runner = SimRunner(program, params)
        buf    = io.StringIO()
        with contextlib.redirect_stdout(buf):
            runner.run()
        resultados.append({
            "output": buf.getvalue(),
            "creg":   list(runner.creg),
            "probs":  runner.sim.probabilities(),
        })
    return resultados


def _assert_hardware_constraints(stmts: list, optimizer) -> None:
    """Valida restrições físicas de gates multi-qubit recursivamente."""
    for stmt in stmts:
        cn = stmt.__class__.__name__
        if cn == "GateCall" and len(stmt.qargs) >= 2:
            optimizer.validate_topology(stmt.qargs, stmt.line)
        elif cn in ("ForLoop", "WhileLoop", "RepeatUntil", "IfStmt", "GateDecl"):
            body = getattr(stmt, "body", [])
            if isinstance(body, list):
                _assert_hardware_constraints(body, optimizer)
