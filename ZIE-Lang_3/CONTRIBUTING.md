# Guia de Contribuição — EIEZ-Lang

Obrigado pelo interesse em contribuir com o EIEZ-Lang!
Este documento descreve como reportar bugs, propor melhorias e enviar código.

---

## Antes de Contribuir

Leia o `README.md` e o `NOTICE` para entender o escopo do projeto.

**Importante:** contribuições que incluam ou referenciem algoritmos
proprietários EIE/ZIE não serão aceitas neste repositório comunitário.
O escopo é restrito à linguagem, compilador, simulador e infraestrutura
de testes — sem o motor de otimização patenteado.

---

## Reportar Bugs

Ao abrir uma issue, inclua:

1. Versão do Python (`python --version`)
2. Versão do PLY (`python -c "import ply; print(ply.__version__)"`)
3. Sistema operacional
4. O código EIEZ que causa o problema (mínimo reproduzível)
5. A saída de erro completa
6. O comportamento esperado

---

## Propor Melhorias

Antes de implementar, abra uma issue descrevendo:

- O que você quer adicionar ou mudar
- Por que é útil para a comunidade
- Se há impacto em retrocompatibilidade

---

## Fluxo de Desenvolvimento

```bash
# 1. Fork e clone
git clone https://github.com/seu-usuario/eiez-lang.git
cd eiez-lang

# 2. Instalar dependências
pip install ply

# 3. Rodar os testes (deve passar 72/72)
python testar_eiez.py --simular

# 4. Fazer suas alterações

# 5. Confirmar que os testes continuam passando
python testar_eiez.py --simular

# 6. Adicionar testes para a nova funcionalidade
# 7. Abrir pull request
```

---

## Padrões de Código

- Python 3.10+ com anotações de tipo onde relevante
- Docstrings em português (padrão do projeto)
- Comentários explicativos em código não-óbvio
- Nenhum uso de `print()` nos módulos do pacote (use `logging`)
- Novos nodes IR devem seguir o padrão de `IRNode` em `ir.py`
- Novos tokens devem ser adicionados em `lexer.py` e `parser.py`

---

## Adicionando Testes

Novos testes vão em `testar_eiez.py`. Siga o padrão existente:

```python
def suite_minha_funcionalidade():
    titulo("SUITE N — MINHA FUNCIONALIDADE")

    def t_caso_basico():
        src = "EIEZ 3.0;\nqreg q[1];\ncreg c[1];\nh q[0];\nmeasure q[0]->c[0];\n"
        qasm, _, _ = compilar(src)
        assert "h q[0];" in qasm

    testar("descrição do teste", t_caso_basico)
```

Cada teste deve:
- Ter uma função interna com nome começando em `t_`
- Usar `assert` com mensagem descritiva em caso de falha
- Ser independente de outros testes (sem estado compartilhado)
- Cobrir tanto o caminho feliz quanto casos de erro

---

## Licença das Contribuições

Ao enviar uma contribuição, você concorda que ela será licenciada sob
Apache License 2.0, os mesmos termos do projeto.
