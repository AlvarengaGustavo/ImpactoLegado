"""Avaliação exploratória, separada do treinamento e reproduzível."""
import json
import re
from pathlib import Path
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from impactolegacy import ROOT, train_model, training_rows

TERMS = re.compile(r'\b(?:TODO|FIXME|workaround|technical debt|hardcoded|hack)\b', re.I)


def metrics(actual, predicted):
    precision, recall, f1, _ = precision_recall_fscore_support(actual, predicted, average='binary', zero_division=0)
    tn, fp, fn, tp = (int(n) for n in confusion_matrix(actual, predicted, labels=[0, 1]).ravel())
    return {'accuracy': round(float(accuracy_score(actual, predicted)), 3),
            'precision': round(float(precision), 3), 'recall': round(float(recall), 3),
            'f1': round(float(f1), 3), 'confusion_matrix': [[tn, fp], [fn, tp]],
            'true_negative': tn, 'false_positive': fp, 'false_negative': fn, 'true_positive': tp}


def evaluate(training=ROOT/'training_comments.json', evaluation=ROOT/'evaluation_comments.json'):
    train, test = training_rows(training), training_rows(evaluation)
    overlap = {r['text'].strip().casefold() for r in train} & {r['text'].strip().casefold() for r in test}
    if overlap:
        raise ValueError(f'Vazamento por texto duplicado: {sorted(overlap)}')
    model = train_model(training)
    actual = [r['label'] for r in test]
    scores = [float(s) for s in model.predict_proba([r['text'] for r in test])[:, 1]]
    model_pred = [int(s >= 0.5) for s in scores]
    baseline_pred = [int(bool(TERMS.search(r['text']))) for r in test]
    errors = [{'text': r['text'], 'expected': r['label'], 'predicted': pred, 'model_score': round(score, 3)}
              for r, pred, score in zip(test, model_pred, scores) if r['label'] != pred]
    return {'datasets': {'training': len(train), 'evaluation': len(test),
                         'training_positive': sum(r['label'] for r in train),
                         'evaluation_positive': sum(actual), 'synthetic': True,
                         'language': 'inglês'},
            'model': metrics(actual, model_pred), 'baseline': metrics(actual, baseline_pred),
            'misclassified': errors,
            'notes': 'Amostra sintética pequena; métricas exploratórias, sem validação em sistemas reais.'}


if __name__ == '__main__':
    result = evaluate()
    out = ROOT/'evaluation_results.json'
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f'Resultados salvos em {out.name}')
