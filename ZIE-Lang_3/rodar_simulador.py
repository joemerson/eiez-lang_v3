import sys
import os

# Adiciona a pasta atual ao caminho de busca do Python
diretorio_atual = os.path.dirname(os.path.abspath(__file__))
if diretorio_atual not in sys.path:
    sys.path.insert(0, diretorio_atual)

# Tenta detetar onde estão os ficheiros do autor e importa a função simulate
try:
    # Se os ficheiros estiverem numa subpasta chamada 'eiez'
    from eiez import simulate
except ImportError:
    try:
        # Se os ficheiros estiverem na pasta raiz mapeados pelo __init__.py
        import __init__ as eiez_core
        simulate = eiez_core.simulate
    except Exception:
        # Caso o Python precise de um empurrão para ver a pasta local
        sys.path.append(os.path.join(diretorio_atual, "eiez"))
        sys.path.append(os.path.join(diretorio_atual, "src"))
        from eiez import simulate

# 1. Código do circuito na linguagem EIEZ (Versão 3)
# Cria 2 qubits, aplica Hadamard no primeiro e emaranha com o segundo (Estado de Bell)
codigo_eiez = """
EIEZ 3.0;
qreg q[2];
creg c[2];

h q[0];
cx q[0], q[1];

measure q[0] -> c[0];
measure q[1] -> c[1];
"""

print("Iniciando a Simulação Quântica Local no PC...")

try:
    # 2. Executa a simulação rodando 5 vezes (shots=5)
    # Usamos o backend 'null' para ignorar restrições físicas de chips da IBM neste teste
    resultados = simulate(codigo_eiez, backend="null", shots=5)

    # 3. Exibe o resultado calculado pelo simulador do autor
    print("\n--- RESULTADOS DA EXECUÇÃO ---")
    for i, res in enumerate(resultados):
        print(f"Execução {i+1}:")
        print(res["output"].strip())
        print("-" * 30)

except Exception as e:
    print(f"\n[ERRO NA SIMULAÇÃO]: {e}")
    print("\nVerifique se os ficheiros (parser.py, simulator.py) estão dentro de uma pasta chamada 'eiez'.")