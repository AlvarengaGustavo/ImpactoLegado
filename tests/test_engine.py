import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from impactolegacy import ROOT, analyse, comments, graph_for, impact_paths, modules_in, train_model, training_rows
from evaluate_model import evaluate

MODEL = train_model()


class EngineTests(unittest.TestCase):
    def test_three_scenarios_are_distinct_and_paths_are_real(self):
        results=[analyse(ROOT/'example', m, 'test', MODEL, kind) for m,kind in [
            ('legacy_checkout.pricing','regra'),('legacy_checkout.inventory','defeito'),
            ('legacy_checkout.integration','integracao')]]
        self.assertEqual(len({tuple(e['module'] for e in r['affected_modules']) for r in results}), 3)
        self.assertEqual(results[0]['affected_modules'][1]['relation'],'direto')
        self.assertTrue(any(x['relation']=='indireto' for x in results[0]['affected_modules']))
        self.assertTrue(all((ROOT/'example'/e['file']).read_text().splitlines()[e['line']-1].lstrip().startswith('#') for r in results for e in r['possible_debt']))
        self.assertNotIn('legacy_checkout.inventory',[x['module'] for x in results[0]['affected_modules']])
        self.assertTrue(any('contratos externos' in x['action'] for x in results[2]['recommendations']))
        json.dumps(results,ensure_ascii=False)

    def test_reverse_bfs_handles_cycle_and_multiple_paths(self):
        graph={'target':set(),'a':{'target'},'b':{'target'},'c':{'a','b'},'cycle':{'c'},'alone':set()}
        graph['a'].add('cycle')
        paths,_=impact_paths('target',graph)
        self.assertEqual(paths['c'],['c','a','target'])
        self.assertEqual(paths['cycle'],['cycle','c','a','target'])
        self.assertNotIn('alone',paths)

    def test_diamond_test_reaches_both_branches_not_only_shortest_chain(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/'tests').mkdir()
            (root/'target.py').write_text('VALUE = 1\n')
            (root/'left.py').write_text('import target\n')
            (root/'right.py').write_text('import target\n')
            (root/'orphan.py').write_text('import target\n')
            (root/'tests/test_diamond.py').write_text('import left\nimport right\n')
            result = analyse(root, 'target', 'Mudança', MODEL)
            by_module = {p['module']:p for p in result['priorities']}
            for branch in ('left','right'):
                self.assertFalse(any('nenhum teste' in f['reason'] for f in by_module[branch]['factors']))
            self.assertTrue(any('nenhum teste' in f['reason'] for f in by_module['orphan']['factors']))
            self.assertTrue(any('orphan:' in rec['source'] for rec in result['recommendations']))

    def test_relative_absolute_alias_imports_and_external(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'pkg').mkdir()
            (root/'pkg/__init__.py').write_text('')
            (root/'pkg/base.py').write_text('VALUE=1')
            (root/'pkg/one.py').write_text('from .base import VALUE as v\n')
            (root/'pkg/two.py').write_text('import pkg.base as b\nimport requests\n')
            (root/'pkg/three.py').write_text('from pkg import base as b\n')
            paths=modules_in(root)
            graph,warnings=graph_for(paths)
            self.assertFalse(warnings)
            for name in ('one','two','three'):
                self.assertIn('pkg.base',graph['pkg.'+name])
            self.assertEqual(len(graph['pkg.two']),1)

    def test_partial_analysis_and_missing_inputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            with self.assertRaises(ValueError): modules_in(root)
            (root/'good.py').write_text('# Ordinary comment\n')
            (root/'bad.py').write_text('def broken(\n')
            result=analyse(root,'good','test',MODEL)
            self.assertTrue(result['partial'])
            self.assertTrue(result['warnings'])
            with self.assertRaisesRegex(ValueError,'Módulo desconhecido'):
                analyse(root,'missing','test',MODEL)
        with self.assertRaisesRegex(ValueError,'Diretório inexistente'):
            modules_in(Path(temp)/'none')

    def test_comment_location_and_ignore_short_comments(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'test.py'
            path.write_text('text="# not a comment"\n# short\n# This is an actual comment\n')
            self.assertEqual(list(comments(path)),[(3,'This is an actual comment')])

    def test_training_validation_and_evaluation_reproducibility(self):
        train=training_rows(ROOT/'training_comments.json')
        test=training_rows(ROOT/'evaluation_comments.json')
        self.assertEqual((len(train),len(test)),(126,40))
        self.assertFalse({r['text'].casefold() for r in train}&{r['text'].casefold() for r in test})
        self.assertEqual(evaluate(),evaluate())
        self.assertEqual(sum(evaluate()['model']['confusion_matrix'][0])+sum(evaluate()['model']['confusion_matrix'][1]),40)
        self.assertTrue(0<=MODEL.predict_proba(['This rule is obsolete'])[0][1]<=1)
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'data.json'
            for value in ([],[{'text':'sample','label':2}],[{'text':'sample','label':0}]):
                p.write_text(json.dumps(value))
                with self.assertRaises(ValueError): training_rows(p)

    def test_priorities_and_type_recommendations_are_dynamic(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'base.py').write_text('# New business rule is stored here.\n')
            (root/'consumer.py').write_text('import base\n')
            (root/'other.py').write_text('import base\n')
            model=Mock()
            model.predict_proba.return_value=[[0.9,0.1]]
            result=analyse(root,'base','x',model,'refatoracao')
            priority=next(p for p in result['priorities'] if p['module']=='base')
            self.assertEqual(priority['score'],6)
            self.assertEqual(priority['level'],'alta')
            self.assertEqual(sum(f['points'] for f in priority['factors']),6)
            self.assertTrue(any('comportamento observável' in r['action'] for r in result['recommendations']))
            self.assertTrue(any('Não concluir ausência de dívida' in r['action'] for r in result['recommendations']))


if __name__=='__main__': unittest.main()
