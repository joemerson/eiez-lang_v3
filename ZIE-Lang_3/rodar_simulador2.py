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
# NOVO CIRCUITO: Superposição Independente (Duas moedas no ar ao mesmo tempo)
# ==============================================================================
codigo_eiez = """
EIEZ 3.0;
qreg q[2];
creg c[2];

h q[0];  // Coloca o qubit 0 no ar
h q[1];  // Coloca o qubit 1 no ar (sem ligação com o 0)

measure q[0] -> c[0];
measure q[1] -> c[1];
"""

print("Iniciando a Simulação de Superposição Pura no PC...")

# Vamos rodar 8 vezes (shots=8) para ver a distribuição dos sorteios
resultados = simulate(codigo_eiez, backend="null", shots=8)

print("\n--- RESULTADOS DA EXECUÇÃO ---")
for i, res in enumerate(resultados):
    # Extrai apenas a linha do creg final para ficar mais fácil de ler no terminal
    linhas = res["output"].split("\n")
    resultado_binario = [l for l in linhas if "creg =" in l]
    out = resultado_binario[0].strip() if resultado_binario else "Erro"
    print(f"Execução {i+1}: {out}")
print("========================================================")