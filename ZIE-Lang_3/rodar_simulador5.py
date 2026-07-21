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
# CIRCUITO: Mini-Modelo de Ising Crítico (Interação de Spins via EIE/ZIE)
# ==============================================================================
# Simulamos o alinhamento crítico de spins ferromagnéticos.
# O ângulo de acoplamento tenta equilibrar a informação mútua das fronteiras.
codigo_eiez = """
EIEZ 3.0;
qreg spin[2];
creg memoria[2];

// 1. Flutuação Térmica Inicial (Superposição parcial em ambos os spins)
ry(0.7854) spin[0];
ry(0.7854) spin[1];

// 2. Acoplamento Ferromagnético (Interação J entre vizinhos no ponto crítico)
cx spin[0], spin[1];

// 3. Medição do Estado de Alinhamento da Cadeia
measure spin[0] -> memoria[0];
measure spin[1] -> memoria[1];
"""

print("="*70)
print("  SIMULADOR QUÂNTICO EIEZ v3 — MODELAGEM DE DINÂMICA CRÍTICA")
print("  [Experimento: Cadeia de Ising | Análise Estatística de Regime]")
print("="*70)
print("Rodando 20 iterações (Monte Carlo quântico local)... Por favor, aguarde.\n")

# Executa 20 shots para extrairmos a distribuição de probabilidades real
shots = 20
resultados = simulate(codigo_eiez, backend="null", shots=shots)

# Contadores clássicos para analisar a bimodalidade e transição de regime
alinhados_zero = 0  # Estado |00>
alinhados_um = 0    # Estado |11>
frustrados = 0      # Estados |01> ou |10>

for res in resultados:
    linhas = res["output"].split("\n")
    for linha in linhas:
        if "creg =" in linha or "memoria =" in linha:
            if "00" in linha:
                alinhados_zero += 1
            elif "11" in linha:
                alinhados_um += 1
            else:
                frustrados += 1

print("="*70)
print("   RELATÓRIO ESTATÍSTICO DE TRANSIÇÃO DE REGIME (MÉTRICA ZIE)")
print("="*70)
print(f"Total de Estados Amostrados: {shots}")
print(f" -> Spins Alinhados em Baixa Energia |00⟩ : {alinhados_zero} vezes ({(alinhados_zero/shots)*100:.1f}%)")
print(f" -> Spins Alinhados em Alta Energia  |11⟩ : {alinhados_um} vezes ({(alinhados_um/shots)*100:.1f}%)")
print(f" -> Spins Frustrados / Desalinhados        : {frustrados} vezes ({(frustrados/shots)*100:.1f}%)")
print("-" * 70)

# Análise de comportamento baseado na Patente e no Livro 1
print("\n[ANÁLISE DO MODELO DE DINÂMICA DE SISTEMAS]:")
total_alinhados = alinhados_zero + alinhados_um
if total_alinhados / shots >= 0.8:
    print(" >>> REGIME COERENTE: O acoplamento ZIE evitou a frustração estrutural.")
    print("     Os spins convergiram para um comportamento macroscópico ordenado (Ferromagnetismo).")
else:
    print(" >>> REGIME CRÍTICO/CAÓTICO: Alta taxa de desalinhamento (Flutuação domina a Informação).")
print("="*70)