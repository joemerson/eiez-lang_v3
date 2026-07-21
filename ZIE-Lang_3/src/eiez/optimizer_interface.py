# src/eiez/optimizer_interface.py  (v3)
# Fix: ZIEBackend.compute usa run(qargs, metric) em vez de run_metric()
# Fix: _safe_compute restaurado
# Fix: qargs formais (idx==-1) filtrados antes de validate_topology

from __future__ import annotations
import abc
from typing import Dict, List, Optional, Set, Tuple
from .ir import ProgramIR, OptimizeStmt, EIEZTopologyError

QArg = Tuple[str, int]


class OptimizerBackend(abc.ABC):

    @abc.abstractmethod
    def compute(self, qargs: List[QArg], metric: str) -> float: ...

    @abc.abstractmethod
    def validate_topology(self, qargs: List[QArg], line: int) -> None: ...

    def apply_all(self, program: ProgramIR) -> Dict[str, float]:
        result: Dict[str, float] = {}
        self._walk(program.body, result)
        return result

    def _walk(self, stmts: list, result: Dict[str, float]) -> None:
        for stmt in stmts:
            cn = stmt.__class__.__name__
            if cn == "OptimizeStmt":
                result[stmt.varname] = self._safe_compute(stmt)
            elif cn in ("GateDecl", "ForLoop", "WhileLoop", "RepeatUntil", "IfStmt"):
                body = getattr(stmt, "body", [])
                # FIX baixo: IfStmt com um único GateCall como body (não-lista)
                # retornava isinstance(body, list) == False, bloqueando a recursão
                # e ignorando silenciosamente OptimizeStmts dentro do if.
                if not isinstance(body, list):
                    body = [body]
                self._walk(body, result)

    def _safe_compute(self, stmt: OptimizeStmt) -> float:
        try:
            return float(self.compute(stmt.qargs, stmt.metric))
        except Exception:
            return 0.0


class NullBackend(OptimizerBackend):

    def compute(self, qargs: List[QArg], metric: str) -> float:
        return 0.0

    def validate_topology(self, qargs: List[QArg], line: int) -> None:
        pass   # sem hardware — assume conectividade total


class ZIEBackend(OptimizerBackend):
    """
    Backend ZIE com suporte a topologia IBM.

    Fix v3:
      - compute() usa self._engine.run(qargs, metric) — método correto
      - qargs formais (idx==-1) filtrados antes de validate_topology
      - _safe_compute herdado de OptimizerBackend
    """

    _METRIC_MAP = {
        "coherence":    "coherence",
        "stability":    "stability",
        "balance":      "balance",
        "uniformity":   "uniformity",
        "gate_fidelity":"gate_fidelity",
        "crosstalk":    "crosstalk",
        "readout_bias": "readout_bias",
        "t1_margin":    "t1_margin",
        "t2_margin":    "t2_margin",
        "eie_ratio":    "coherence",
        "tau_max":      "stability",
    }

    def __init__(self, ibm_backend=None) -> None:
        self._ibm_backend  = ibm_backend
        self._coupling_map: Optional[Set[Tuple[int, int]]] = None
        self._hw_configured = False

        # Carrega motor ZIE
        try:
            from . import _zie_engine as engine
            self._engine = engine
        except ImportError:
            self._engine = None

        # Bootstrap topologia + hardware
        self._bootstrap(ibm_backend)

    def _bootstrap(self, backend) -> None:
        if backend is None:
            return
        try:
            # Extrai coupling_map
            if hasattr(backend, "coupling_map") and backend.coupling_map is not None:
                self._coupling_map = set(backend.coupling_map.get_edges())
                self._hw_configured = True
            elif hasattr(backend, "configuration"):
                cfg = backend.configuration()
                if hasattr(cfg, "coupling_map") and cfg.coupling_map:
                    self._coupling_map = {tuple(e) for e in cfg.coupling_map}
                    self._hw_configured = True

            # Passa hardware ao motor ZIE
            if self._engine and hasattr(self._engine, "configure_hardware"):
                self._engine.configure_hardware(backend)

        except Exception as e:
            import sys
            print(f"[AVISO ZIE] Falha ao ler topologia: {e}", file=sys.stderr)
            self._coupling_map = None

    def compute(self, qargs: List[QArg], metric: str) -> float:
        if self._engine is None:
            return 0.0
        mapped = self._METRIC_MAP.get(metric.lower(), metric.lower())
        try:
            # FIX: era run_metric() — método correto é run(qargs, metric)
            val = self._engine.run(qargs, mapped)
            return float(val) if val is not None else 0.0
        except Exception:
            return 0.0

    def validate_topology(self, qargs: List[QArg], line: int) -> None:
        if not self._hw_configured or self._coupling_map is None:
            return

        # FIX: filtra qargs formais (idx == -1) antes de validar
        real_qargs = [q for q in qargs if isinstance(q, tuple) and q[1] != -1]

        if len(real_qargs) == 2:
            ctrl = real_qargs[0][1]
            tgt  = real_qargs[1][1]
            if (ctrl, tgt) not in self._coupling_map and \
               (tgt, ctrl) not in self._coupling_map:
                name = getattr(self._ibm_backend, "name", "QPU")
                raise EIEZTopologyError(
                    message=(f"Gate de 2 qubits entre q[{ctrl}] e q[{tgt}] "
                             f"não é fisicamente realizável em '{name}'."),
                    line=line,
                    suggestion=(f"Verifique o coupling_map de '{name}'. "
                                f"Considere inserir SWAP gates ou reordenar os qubits."),
                )

    @property
    def is_hardware_aware(self) -> bool:
        return self._hw_configured


def create_optimizer(
    backend: str = "auto",
    ibm_backend=None,
) -> OptimizerBackend:
    if backend == "null":
        return NullBackend()
    if backend == "zie":
        b = ZIEBackend(ibm_backend=ibm_backend)
        if b._engine is None:
            raise RuntimeError("Motor ZIE não encontrado.")
        return b
    # auto
    b = ZIEBackend(ibm_backend=ibm_backend)
    return b if b._engine is not None else NullBackend()
