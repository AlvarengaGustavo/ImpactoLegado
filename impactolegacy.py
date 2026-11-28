#!/usr/bin/env python3
"""Análise estática de importações, triagem SATD e apoio à investigação."""
from __future__ import annotations

import argparse
import ast
import json
import tokenize
from collections import deque
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parent
IGNORE = {'.git', '.venv', 'venv', '__pycache__', '.pytest_cache'}
CHANGE_TYPES = {
    'regra': 'Validar contratos funcionais e criar testes de regressão dos casos de negócio relevantes.',
    'defeito': 'Reproduzir o defeito e testar o comportamento corrigido e os casos vizinhos.',
    'refatoracao': 'Preservar comportamento observável; executar testes e verificar contratos públicos.',
    'integracao': 'Investigar contratos externos, tratamento de erros e compatibilidade com consumidores.',
    'modernizacao': 'Investigar requisitos históricos e planejar a substituição em etapas verificáveis.',
}


def training_rows(path: Path, require_both=True):
    rows = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(rows, list) or not rows:
        raise ValueError(f'Dataset vazio ou inválido: {path}')
    if any(not isinstance(r, dict) or not isinstance(r.get('text'), str) or not r['text'].strip()
           or type(r.get('label')) is not int or r['label'] not in (0, 1) for r in rows):
        raise ValueError(f'Dataset com texto ou rótulo inválido: {path}')
    if require_both and {r['label'] for r in rows} != {0, 1}:
        raise ValueError('O treinamento exige as duas classes')
    if len({r['text'].casefold().strip() for r in rows}) != len(rows):
        raise ValueError('Dataset contém textos duplicados')
    return rows


def train_model(path: Path = ROOT / 'training_comments.json'):
    rows = training_rows(path)
    model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), strip_accents='unicode'),
                          LogisticRegression(max_iter=1000, random_state=0))
    model.fit([r['text'] for r in rows], [r['label'] for r in rows])
    return model


def modules_in(root: Path):
    if not root.is_dir():
        raise ValueError(f'Diretório inexistente: {root}')
    paths = {}
    for path in sorted(root.rglob('*.py')):
        if any(part in IGNORE for part in path.relative_to(root).parts):
            continue
        rel = path.relative_to(root).with_suffix('')
        name = '.'.join(rel.parts)
        if name.endswith('.__init__'):
            name = name[:-9]
        paths[name] = path
    if not paths:
        raise ValueError('Nenhum arquivo Python encontrado')
    return paths


def imports_for(module: str, tree: ast.AST, known: set[str], is_package=False):
    """Retorna apenas arestas sustentadas por uma importação explícita."""
    found = set()
    package = module if is_package else module.rpartition('.')[0]
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [item.name for item in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = package.split('.') if package else []
                if node.level > len(parts):
                    continue
                prefix = parts[:len(parts) - node.level + 1]
                base = '.'.join(prefix + ([node.module] if node.module else []))
            else:
                base = node.module or ''
            names = [base] + ([f'{base}.{item.name}' for item in node.names] if base else [])
        for name in names:
            if name in known and name != module:
                found.add(name)
            # import pkg.submodule: Python também inicializa pkg, mas para a PoC
            # registramos somente o módulo explicitamente nomeado mais específico.
            elif isinstance(node, ast.Import):
                prefix = name
                while '.' in prefix:
                    prefix = prefix.rpartition('.')[0]
                    if prefix in known and prefix != module:
                        found.add(prefix)
                        break
    return found


def comments(path: Path):
    with path.open('rb') as stream:
        for token in tokenize.tokenize(stream.readline):
            if token.type == tokenize.COMMENT and not token.string.startswith('#!'):
                body = token.string.lstrip('# ').strip()
                if len(body) >= 12:
                    yield token.start[0], body


def graph_for(paths):
    graph, warnings = {}, []
    for module, path in paths.items():
        try:
            with tokenize.open(path) as stream:
                tree = ast.parse(stream.read(), filename=str(path))
            graph[module] = imports_for(module, tree, set(paths), path.name == '__init__.py')
        except (SyntaxError, UnicodeError, OSError, LookupError, tokenize.TokenError) as exc:
            warnings.append(f'{path.name}: não analisado ({type(exc).__name__}: {exc})')
    for module in graph:
        graph[module] &= graph.keys()
    return graph, warnings


def impact_paths(target, graph):
    reverse = {module: set() for module in graph}
    for module, deps in graph.items():
        for dep in deps:
            reverse[dep].add(module)
    chains = {target: [target]}
    queue = deque([target])
    while queue:
        current = queue.popleft()
        for consumer in sorted(reverse[current]):
            if consumer not in chains:
                chains[consumer] = [consumer] + chains[current]
                queue.append(consumer)
    return chains, reverse


def is_test(module):
    return module.split('.')[0] == 'tests' or module.split('.')[-1].startswith('test_')


def category(body):
    text = body.casefold()
    for words, label, action in [
        (('test', 'coverage'), 'testes', 'Investigar casos de caracterização e regressão.'),
        (('document', 'unknown', 'undocumented', 'knowledge'), 'conhecimento/documentação', 'Conferir regras com o domínio e registrar comportamento.'),
        (('gateway', 'api', 'schema', 'integration'), 'integração', 'Conferir contratos e compatibilidade.'),
        (('coupling', 'coupled', 'cycle'), 'arquitetura', 'Examinar acoplamento e mudanças incrementais.'),
        (('workaround', 'hardcoded', 'duplicate', 'hack', 'temporary'), 'implementação', 'Conferir se a solução provisória ainda é necessária.'),
    ]:
        if any(word in text for word in words):
            return label, action
    return 'indeterminada', 'Verificar se a observação ainda representa custo de manutenção.'


def _portable(path, root):
    return path.relative_to(root).as_posix()


def analyse(root: Path, target: str, change: str, model, change_type='regra'):
    root = root.resolve()
    if change_type not in CHANGE_TYPES:
        raise ValueError(f'Tipo de mudança inválido: {change_type}')
    paths = modules_in(root)
    if target not in paths:
        raise ValueError(f'Módulo desconhecido: {target}; opções: {", ".join(sorted(paths))}')
    graph, warnings = graph_for(paths)
    if target not in graph:
        raise ValueError(f'Módulo-alvo não pôde ser analisado: {target}; {"; ".join(warnings)}')
    chains, reverse = impact_paths(target, graph)
    modules, tests, evidence = [], [], []
    for module, chain in sorted(chains.items(), key=lambda pair: (len(pair[1]), pair[0])):
        relation = 'alvo' if module == target else ('direto' if len(chain) == 2 else 'indireto')
        entry = {'module': module, 'file': _portable(paths[module], root), 'relation': relation,
                 'distance': len(chain)-1, 'import_chain': chain, 'is_test': is_test(module)}
        (tests if is_test(module) else modules).append(entry)
        if is_test(module):
            continue
        try:
            for line, body in comments(paths[module]):
                score = float(model.predict_proba([body])[0][1])
                if score >= 0.5:
                    label, action = category(body)
                    evidence.append({'module': module, 'file': entry['file'], 'line': line,
                                     'comment': body, 'model_score': round(score, 3),
                                     'category': label, 'category_method': 'heurística',
                                     'relation': relation, 'investigate': action,
                                     'human_review': True})
        except (UnicodeError, OSError, LookupError, tokenize.TokenError, SyntaxError) as exc:
            warnings.append(f'{entry["file"]}: comentários não analisados ({type(exc).__name__})')
    priorities = []
    # Cada teste percorre todas as suas dependências, não apenas a cadeia
    # mais curta escolhida para apresentar o caminho até o alvo.
    test_reach = set()
    for test_module in graph:
        if is_test(test_module):
            pending = [test_module]
            visited = set()
            while pending:
                current = pending.pop()
                if current in visited:
                    continue
                visited.add(current)
                pending.extend(graph[current] - visited)
            test_reach.update(visited)
    without_related_tests = []
    for item in modules:
        module = item['module']
        factors = []
        def add(points, reason):
            factors.append({'points': points, 'reason': reason})
        add({'alvo': 3, 'direto': 2, 'indireto': 1}[item['relation']], f'relação: {item["relation"]}')
        if any(e['module'] == module for e in evidence):
            add(2, 'possível dívida em comentário')
        if module not in test_reach:
            add(2, 'nenhum teste estruturalmente relacionado identificado')
            without_related_tests.append(module)
        if len(reverse[module] - {m for m in graph if is_test(m)}) >= 2:
            add(1, 'dois ou mais consumidores diretos de produção')
        score = sum(f['points'] for f in factors)
        priorities.append({'module': module, 'file': item['file'], 'score': score,
                           'level': 'alta' if score >= 6 else ('moderada' if score >= 3 else 'baixa'),
                           'factors': factors})
    priorities.sort(key=lambda p: (-p['score'], p['module']))
    recommendations = [{'source': f'tipo de mudança: {change_type}', 'action': CHANGE_TYPES[change_type]}]
    if any(m['relation'] == 'indireto' for m in modules):
        recommendations.append({'source': 'cadeias transitivas', 'action': 'Conferir contratos dos consumidores indiretos identificados.'})
    if not tests:
        recommendations.append({'source': 'nenhum teste alcançável por importação', 'action': 'Investigar cobertura real e criar testes de caracterização relevantes.'})
    elif without_related_tests:
        for module in without_related_tests:
            recommendations.append({'source': f'{module}: nenhum teste estruturalmente relacionado identificado',
                                    'action': 'Investigar a cobertura real deste módulo e considerar testes de caracterização para a mudança.'})
    for label in sorted({e['category'] for e in evidence}):
        ev = next(e for e in evidence if e['category'] == label)
        recommendations.append({'source': f'{ev["file"]}:{ev["line"]} ({label}, hipótese)', 'action': ev['investigate']})
    if not evidence:
        recommendations.append({'source': 'nenhum comentário classificado como dívida', 'action': 'Não concluir ausência de dívida; examinar histórico, testes e arquitetura.'})
    edges = [{'from': module, 'to': dep} for module, deps in sorted(graph.items()) if module in chains
             for dep in sorted(deps) if dep in chains]
    return {'context': 'Sistema fictício de pedidos e faturamento' if root == (ROOT/'example').resolve()
            else 'Projeto Python fornecido pelo usuário (natureza não verificada)',
            'change': change, 'change_type': change_type, 'target': target,
            'affected_modules': modules, 'related_tests': tests, 'possible_debt': evidence,
            'priorities': priorities, 'recommendations': recommendations, 'edges': edges,
            'unreached_modules': sorted(set(graph)-set(chains)), 'warnings': warnings,
            'partial': bool(warnings),
            'limitations': ['Importações não equivalem a chamadas ou cobertura de testes.',
                            'O modelo treinado com comentários sintéticos em inglês não valida gravidade nem ausência de dívida.',
                            'Classificações, categorias e prioridades exigem revisão humana.']}


def render(result):
    print(f'ImpactoLegado | {result["context"]}')
    print(f'Mudança: {result["change"]} ({result["change_type"]}) | alvo: {result["target"]}')
    for item in result['affected_modules']:
        print(f'{item["relation"]:9} {item["file"]}: {" → ".join(item["import_chain"])}')
    print('Testes relacionados (importações; não é cobertura):')
    for item in result['related_tests']:
        print(f'  {item["file"]}: {" → ".join(item["import_chain"])}')
    if not result['related_tests']:
        print('  Nenhum identificado')
    print('Candidatos a dívida (revisão humana necessária):')
    for item in result['possible_debt']:
        print(f'  {item["file"]}:{item["line"]} [{item["category"]}, escore {item["model_score"]:.3f}] {item["comment"]}')
    if not result['possible_debt']:
        print('  Nenhum; isso não demonstra ausência de dívida')
    print('Prioridades heurísticas de investigação:')
    for item in result['priorities']:
        factors = '; '.join(f'+{f["points"]} {f["reason"]}' for f in item['factors'])
        print(f'  {item["module"]}: {item["level"]} ({item["score"]}) — {factors}')
    print('Plano de validação sugerido:')
    for item in result['recommendations']:
        print(f'  [{item["source"]}] {item["action"]}')
    for warning in result['warnings']:
        print(f'ATENÇÃO: análise parcial: {warning}')


def main():
    parser = argparse.ArgumentParser(description='Impacto de importações e triagem de dívida autoadmitida')
    parser.add_argument('--root', type=Path, default=ROOT/'example')
    parser.add_argument('--target', default='legacy_checkout.pricing')
    parser.add_argument('--change', default='Alterar o cálculo de desconto')
    parser.add_argument('--change-type', choices=CHANGE_TYPES, default='regra')
    parser.add_argument('--training', type=Path, default=ROOT/'training_comments.json')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    try:
        output = analyse(args.root, args.target, args.change, train_model(args.training), args.change_type)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        render(output)


if __name__ == '__main__':
    main()
