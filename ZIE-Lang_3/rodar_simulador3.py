import sys
import os

diretorio_atual = os.path.dirname(os.path.abspath(__file__))
if diretorio_atual not in sys.path:
    sys.path.insert(0, diretorio_atual)

import importlib.util

def importar_modulo_local(nome_modulo, nome_arquivo):
    caminho = os.path.join(diretorio_atual, nome_arquivo)
    spec = importlib.util.spec_from_file_location(nome_modulo, caminho)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nome_modulo] = modulo
    spec.loader.exec_module(modulo)
    return modulo

try:
    from eiez import simulate
except ImportError:
    try:
        import __init__ as eiez_core
        simulate = eiez_core.simulate
    except Exception:
        sys.path.append(os.path.join(diretorio_atual, "eiez"))
        sys.path.append(os.path.join(diretorio_atual, "src"))
        from eiez import simulate

# ==============================================================================
# CIRCUITO AVANÇADO: Loop Condicional Dinâmico (Mecânica v3)
# ==============================================================================
codigo_eiez = """
EIEZ 3.0;
qreg q[1];
creg c[1];

h q[0];
measure q[0] -> c[0];

// Se cair 0, o loop entra, aplica X (vira 1) e mede novamente.
// Novidade da v3: expressões condicionais ricas (==, !=, etc.)
while (c[0] == 0) {
    x q[0];
    measure q[0] -> c[0];
}
"""

print("Iniciando a Simulação de Loop Dinâmico (v3) no PC...")

# Vamos rodar 5 vezes para ver o comportamento do fluxo
resultados = simulate(codigo_eiez, backend="null", shots=5)

print("\n--- RESULTADOS DA EXECUÇÃO ---")
for i, res in enumerate(resultados):
    print(f"Execução {i+1}:")
    print(res["output"].strip())
    print("-" * 50)