"""Interface local; analisa somente o exemplo acadêmico incluído."""
import json
from pathlib import Path
import streamlit as st
from impactolegacy import ROOT, CHANGE_TYPES, analyse, is_test, modules_in, train_model
from evaluate_model import evaluate

st.set_page_config(page_title='ImpactoLegado', page_icon='◈', layout='wide')
st.markdown('''<style>
.block-container{max-width:1150px;padding-top:2rem}
h1,h2,h3{letter-spacing:-.025em} .stCaption{color:#516070}
</style>''', unsafe_allow_html=True)
st.title('ImpactoLegado')
st.caption('Análise de impacto de mudanças e triagem de dívida técnica em sistemas legados · PoC acadêmica')
root = ROOT/'example'

@st.cache_resource
def classifier(dataset: str, mtime: float):
    return train_model(Path(dataset))

@st.cache_data
def evaluation(dataset_mtime: float, eval_mtime: float):
    return evaluate()

analysis_tab, model_tab = st.tabs(['Análise de mudança', 'Avaliação da IA'])
with analysis_tab:
    st.subheader('Configuração')
    st.caption('Projeto: sistema fictício de fechamento de pedidos e faturamento. Nenhum código é executado na análise.')
    modules = [name for name in modules_in(root) if not is_test(name)]
    target = st.selectbox('Módulo-alvo', modules, index=modules.index('legacy_checkout.pricing'))
    change_type = st.selectbox('Tipo de mudança', list(CHANGE_TYPES), format_func=lambda x: x.replace('_',' ').capitalize())
    change = st.text_input('Mudança pretendida (descrição para o relatório)', 'Alterar o cálculo de desconto')
    current_input = (target, change_type, change)
    clicked = st.button('Analisar', type='primary')
    if clicked:
        st.session_state.pop('result', None)
        st.session_state.pop('result_input', None)
        try:
            st.session_state.result = analyse(root, target, change, classifier(str(ROOT/'training_comments.json'), (ROOT/'training_comments.json').stat().st_mtime), change_type)
            st.session_state.result_input = current_input
        except (ValueError, OSError) as exc:
            st.error(f'Não foi possível analisar: {exc}')
    result = st.session_state.get('result') if st.session_state.get('result_input') == current_input else None
    if not clicked and st.session_state.get('result') and result is None:
        st.info('Entrada alterada. Clique em Analisar para atualizar o resultado.')
    if result:
        if result['partial']:
            st.warning('Análise parcial: ' + '; '.join(result['warnings']))
        st.subheader('Resumo da análise')
        direct = sum(x['relation']=='direto' for x in result['affected_modules'])
        indirect = sum(x['relation']=='indireto' for x in result['affected_modules'])
        metrics = [direct+indirect,direct,indirect,len(result['related_tests']),len(result['possible_debt']),sum(p['level']=='alta' for p in result['priorities'])]
        labels = ['Consumidores','Diretos','Indiretos','Testes relacionados','Candidatos a dívida','Prioridade alta']
        for col,label,value in zip(st.columns(6),labels,metrics):
            col.metric(label,value)
        st.caption('Importação indica potencial de impacto estrutural; não mede cobertura, risco ou gravidade.')
        st.subheader('Grafo de importações')
        st.caption('Uma seta A → B significa que A importa B. Apenas arestas encontradas no código são exibidas.')
        nodes = result['affected_modules']+result['related_tests']
        def q(text):
            return json.dumps(text, ensure_ascii=False)
        dot = ['digraph Impacto { rankdir=LR; graph [bgcolor="transparent"]; node [shape=box, style="rounded,filled", fontname="Arial", color="#bcc7cf", fillcolor="#eef2f4"]; edge [color="#728191"];']
        for node in nodes:
            name=node['module']
            color='#d9e8fa' if node['relation']=='alvo' else ('#d8eee1' if node['is_test'] else '#eef2f4')
            debt = any(e['module']==name for e in result['possible_debt'])
            high = any(p['module']==name and p['level']=='alta' for p in result['priorities'])
            border='#bf6756' if high else '#99a9b5'
            label = name + ('\n◆ possível dívida' if debt else '')
            dot.append(f'{q(name)} [label={q(label)}, fillcolor={q(color)}, color={q(border)}, penwidth={3 if high else 1}];')
        for edge in result['edges']:
            dot.append(f'{q(edge["from"])} -> {q(edge["to"])};')
        dot.append('}')
        st.graphviz_chart('\n'.join(dot), width="stretch")
        st.caption('Azul: alvo · verde: teste · marcador ◆: possível dívida · borda vermelha espessa: prioridade heurística alta.')
        st.subheader('Cadeias de dependência')
        st.dataframe([{'Módulo':m['module'], 'Relação':m['relation'], 'Distância':m['distance'], 'Cadeia até o alvo':' → '.join(m['import_chain'])} for m in nodes], hide_index=True, width="stretch")
        st.subheader('Evidências de dívida autoadmitida')
        if result['possible_debt']:
            st.dataframe([{'Local':f'{e["file"]}:{e["line"]}', 'Comentário':e['comment'], 'Categoria (heurística)':e['category'], 'Escore da IA':e['model_score']} for e in result['possible_debt']], hide_index=True, width="stretch")
            for e in result['possible_debt']:
                with st.expander(f'Conferir {e["file"]}:{e["line"]}'):
                    source=(root/e['file']).read_text(encoding='utf-8').splitlines()
                    st.code('\n'.join(f'{i+1}: {source[i]}' for i in range(max(0,e['line']-3), min(len(source),e['line']+2))), language='python')
        else:
            st.info('Nenhum comentário classificado como candidato. Isso não demonstra ausência de dívida.')
        st.subheader('Prioridade de investigação')
        st.caption('Pontuação heurística para ordenar a revisão; não é medida científica de risco.')
        for p in result['priorities']:
            with st.expander(f'{p["module"]} · {p["level"]} ({p["score"]} pontos)'):
                for factor in p['factors']:
                    st.write(f'+{factor["points"]}: {factor["reason"]}')
        st.subheader('Testes relacionados')
        for t in result['related_tests']:
            st.write(f'`{t["file"]}` — {" → ".join(t["import_chain"])}')
        if not result['related_tests']:
            st.info('Nenhum teste alcançável por importações; investigue a cobertura real.')
        st.caption('A presença ou ausência de uma importação não estabelece cobertura de comportamento.')
        st.subheader('Plano de validação sugerido')
        for rec in result['recommendations']:
            st.write(f'**{rec["source"]}:** {rec["action"]}')
        st.download_button('Baixar análise em JSON', json.dumps(result,ensure_ascii=False,indent=2),file_name='analise-impactolegado.json',mime='application/json')

with model_tab:
    st.subheader('Como a IA participa')
    st.write('TF-IDF representa comentários em inglês; regressão logística classifica candidatos a dívida autoadmitida. O grafo e a prioridade são determinísticos. A categoria é uma heurística, e cada evidência exige validação humana.')
    report=evaluation((ROOT/'training_comments.json').stat().st_mtime,(ROOT/'evaluation_comments.json').stat().st_mtime)
    d=report['datasets']
    st.caption(f'Dados sintéticos: {d["training"]} comentários de treinamento e {d["evaluation"]} de avaliação. Amostra exploratória, sem validação em repositórios reais.')
    methods = [('IA', report['model']), ('Palavras-chave', report['baseline'])]
    st.dataframe([{'Método': name, **{key: values[key] for key in ('accuracy', 'precision', 'recall', 'f1')}}
                  for name, values in methods], hide_index=True, width='stretch')
    st.subheader('Matrizes de confusão')
    st.caption('As linhas indicam a classe esperada (0 e 1). As colunas indicam a classe prevista (0 e 1).')
    for name, values in methods:
        st.markdown(f"**{name}** · `{values['confusion_matrix']}`")
    st.write('Erros do classificador:')
    st.dataframe(report['misclassified'],hide_index=True,width="stretch")
    st.caption('Escores não são gravidade, probabilidade calibrada de falha ou estimativa financeira. Falsos negativos omitem candidatos; falsos positivos aumentam o trabalho de revisão.')
