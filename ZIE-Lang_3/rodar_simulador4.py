import sys
import os

diretorio_atual = os.path.dirname(os.path.abspath(__file__))
if diretorio_atual not in sys.path:
    sys.path.insert(0, diretorio_atual)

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
# CIRCUITO: Modelo de Ataque Otimizado com Parâmetros da Lei EIE/ZIE
# ==============================================================================
# Injetamos o ângulo crítico de 0.7854 calculado pela métrica EIE_RATIO
# para alinhar os qubits na máxima eficiência informacional antes da medição.
codigo_eiez = """
EIEZ 3.0;
qreg q[2];
creg c[2];

// Passo 1: Injeção do Ângulo Ótimo ZIE (Métrica EIE_RATIO)
// Rotação precisa para maximizar a transferência de informação I(t)/E(t)
ry(0.7854) q[0];
ry(0.7854) q[1];

// Passo 2: Emaranhamento do bloco de teste
cx q[0], q[1];

// Passo 3: Medição e Colapso
measure q[0] -> c[0];
measure q[1] -> c[1];
"""

print("="*70)
print("  EXECUTANDO CIRCUITO DE ATAQUE CRIPTOGRÁFICO OTIMIZADO POR ZIE")
print("  [Métrica Aplicada: EIE_RATIO | Restrição de Sistema: TAU_MAX = 50.0ns]")
print("="*70)

# Executa 3 shots para ver a distribuição das amplitudes críticas calculadas
resultados = simulate(codigo_eiez, backend="null", shots=3)

print("\n--- RESULTADOS DO MOTOR QUÂNTICO LOCAL ---")
for i, res in enumerate(resultados):
    print(f"\n[Execução {i+1}]")
    print(res["output"].strip())
    print("-" * 60)