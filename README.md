# ImpactoLegado

Prova de conceito para apoiar a análise de impacto de mudanças em código Python legado. Dado um módulo a alterar, a ferramenta identifica consumidores por importação, testes estruturalmente relacionados e comentários que podem indicar dívida técnica. O sistema de exemplo é fictício; a análise estática não executa o código examinado.

[Abrir a demonstração no Streamlit](https://impactolegado.streamlit.app/)

## Funcionamento

- O núcleo lê importações e comentários com `ast` e `tokenize`, constrói um grafo dirigido e percorre seus consumidores diretos e indiretos. Uma importação indica possível impacto estrutural, não cobertura de comportamento.
- Um classificador local do scikit-learn transforma comentários em inglês com **TF-IDF** (unigramas e bigramas) e usa **regressão logística** para sinalizar candidatos a dívida técnica autoadmitida. O modelo é treinado a partir de `training_comments.json` durante a execução e não depende de API externa de IA. O limiar de classificação é 0,5.
- Categorias, prioridades e recomendações são heurísticas separadas do classificador. A prioridade soma 3 pontos para o alvo, 2 para consumidor direto ou 1 para indireto, 2 por comentário sinalizado, 2 quando nenhum teste alcança o módulo pelo grafo de importações e 1 quando há dois ou mais consumidores diretos de produção. Escores de 0–2, 3–5 e 6 ou mais indicam prioridade baixa, moderada e alta para investigação. Os pesos não foram validados empiricamente.
- A interface Streamlit apresenta métricas, grafo, comentários, recomendações e exportação JSON. A CLI permite analisar outros diretórios Python locais; a interface usa apenas o exemplo incluído. O texto em `--change` identifica a mudança no resultado e não é interpretado semanticamente; `--change-type` seleciona recomendações por tipo.

## Avaliação exploratória

Há 126 comentários sintéticos em inglês para treinamento (63 positivos) e 40 exemplos sintéticos separados para avaliação (20 positivos). `evaluate_model.py` verifica duplicatas textuais entre os conjuntos e reproduz `evaluation_results.json`. O limiar e o conjunto de avaliação não foram usados para ajustar o modelo.

| Método | Acurácia | Precisão | Recall | F1 | Matriz `[[VN, FP], [FN, VP]]` |
|---|---:|---:|---:|---:|---|
| TF-IDF + regressão logística | 0,800 | 0,800 | 0,800 | 0,800 | `[[16, 4], [4, 16]]` |
| Palavras-chave | 0,375 | 0,000 | 0,000 | 0,000 | `[[15, 5], [20, 0]]` |

A comparação por palavras-chave usa TODO, FIXME, workaround, technical debt, hardcoded e hack. Nenhum positivo do conjunto de avaliação contém esses marcadores; há negativos que os contêm. Essa escolha torna a comparação especialmente difícil para a referência por palavras-chave. Alguns rótulos positivos descrevem fragilidades ou defeitos sem admitir dívida explicitamente: são julgamentos ilustrativos, não confirmação de SATD. Os oito erros do classificador e respectivos escores estão em `evaluation_results.json`. A amostra pequena e sintética não demonstra eficácia em sistemas reais nem calibração do escore. Falsos negativos podem ocultar candidatos, e falsos positivos exigem revisão desnecessária.

## Instalação e execução

Python 3.12. As dependências diretas estão fixadas em `requirements.txt` (scikit-learn 1.8.0, Streamlit 1.67.0 e graphviz 0.21). Versões verificadas em Linux com Python 3.12.14.

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Abra o endereço local mostrado pelo Streamlit, escolha um módulo e clique em **Analisar**. Não são necessárias credenciais, banco de dados ou serviços externos de IA. A visualização usa Graphviz pela biblioteca Python e pelo componente Streamlit.

Exemplos na CLI, a partir da raiz do repositório:

```bash
python impactolegacy.py --target legacy_checkout.pricing --change "Alterar desconto" --change-type regra
python impactolegacy.py --target legacy_checkout.inventory --change "Corrigir estoque" --change-type defeito
python impactolegacy.py --target legacy_checkout.integration --change "Atualizar integração" --change-type integracao --json
python impactolegacy.py --root /caminho/do/projeto --target pacote.modulo --change-type refatoracao
```

No exemplo incluído, desconto afeta 2 consumidores diretos e 6 indiretos, com 3 testes relacionados e 3 comentários sinalizados; estoque afeta 1 consumidor direto, com 1 teste e nenhum comentário sinalizado; integração afeta 1 consumidor direto, com 1 teste e 1 comentário sinalizado. Esses números dependem dos arquivos e dados incluídos.

Para reproduzir a avaliação e executar os testes:

```bash
python evaluate_model.py
python -m unittest discover -s tests -v
PYTHONPATH=example python -m unittest discover -s example/tests -v
```

No PowerShell, use `$env:PYTHONPATH='example'; python -m unittest discover -s example/tests -v` para os testes do sistema fictício. A avaliação regrava `evaluation_results.json` com os resultados calculados.

## Limitações e referências

A análise cobre importações estáticas entre módulos Python. Não acompanha importações dinâmicas, chamadas entre funções, contratos de serviços, histórico Git ou execução real. Testes relacionados por importação não comprovam cobertura; comentários podem estar desatualizados, e a ausência de comentário sinalizado não prova ausência de dívida. Categorias e prioridades exigem validação humana antes de qualquer decisão de modernização.

Ferramentas relacionadas: [Arcan](https://docs.arcan.tech/), [ATDx](https://github.com/S2-group/ATDx), [DebtViz](https://github.com/yikun-li/visdom-satd-management-system) e [SATDBailiff](https://github.com/smilevo/SATDBailiff). O recorte desta prova de conceito combina grafo de importações, classificação de comentários e fila explicável de investigação; não reivindica ineditismo científico.

## Autoria

Gustavo Alvarenga Ribeiro Carvalho  
PUC Minas — Engenharia de Software  
Disciplina: Tópicos em Engenharia de Software
