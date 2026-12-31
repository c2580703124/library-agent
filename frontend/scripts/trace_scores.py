"""Add verifiable explanations to the 12 first-page examples per scenario.

Run from the project root: python frontend/scripts/trace_scores.py [ratings.csv]
Uses only train rows and existing scores. Never exports reader IDs or API keys.
"""
import csv
import json
import sys
from collections import defaultdict
from math import sqrt
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from data_pipeline.recommender import BookSearchEngine
from data_pipeline.recall import ITEM_LIMIT, USER_LIMIT
from data_pipeline.detail_tags import TAG_CANDIDATE_LIMIT

OUTPUT = ROOT / "frontend/src/data/algorithmExamples.json"


def trace(data, engine, ratings):
    index, tags = engine._candidates, engine._detail_tags
    stats = json.loads((ROOT / 'data/spark_analytics.json').read_text(encoding='utf8'))
    readers, points = defaultdict(set), defaultdict(int)
    with ratings.open(encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            i = int(r['work_id'])
            if r['split'] == 'train' and i in engine._books:
                readers[i].add(r['user_id'])
                points[i] += int(r['star'])
    n = sum(map(len, readers.values()))
    assert n == stats['train_ratings'] == data['stats']['train_ratings']
    # This counterfactual changes only the semantic score, not candidate selection.
    vectors = np.load(ROOT / 'data/book_vectors.npy', allow_pickle=False)
    ids = json.loads((ROOT / 'data/book_id_map.json').read_text(encoding='utf8'))
    assert vectors.shape == (len(ids),1024) and set(ids) == set(engine._books)
    loc = {book:i for i,book in enumerate(ids)}
    mean, m = sum(points.values()) / n, stats['bayesian_min_votes_m']
    data['training'] = dict(mean=mean, m=m, reg=index._fold_reg, alpha=index._fold_alpha,
                            rank=index._fold_factors.shape[1], alsLimit=USER_LIMIT,
                            neighborLimit=ITEM_LIMIT, extraLimit=TAG_CANDIDATE_LIMIT)
    for key, book in data['books'].items():
        i = int(key)
        quality = engine._books[i]['weighted_score']
        assert abs(quality - (points[i] + m*mean)/(len(readers[i])+m)) < .000051
        book.update(points=points[i], n=len(readers[i]), weighted=quality)
    for case in data['cases']:
        shelf, queries = case['shelf'], case['queries']
        centroid = vectors[[loc[s] for s in shelf]].mean(axis=0)
        centroid /= np.linalg.norm(centroid)
        blocked = set(shelf)
        votes, pools = engine._shelf_interests(shelf)
        if len(pools) > 1:
            keys = {engine._edition_keys[i] for i in shelf}
            blocked.update(i for i, k in engine._edition_keys.items() if k in keys)
        neighbors = {s: index.for_user(None,[s])[1] for s in shelf}
        implicit = index.fold_in(shelf, blocked)
        trained = [index.books[s] for s in shelf if index._fold_trained[index.books[s]]]
        y = index._fold_factors
        z = y[trained]
        user = np.linalg.solve(index._fold_gram + index._fold_alpha*(z.T@z)
                               + index._fold_reg*len(z)*index._fold_identity,
                               (1+index._fold_alpha)*z.sum(axis=0))
        peak = float(user @ y[index.books[next(iter(implicit))]])
        focus, ids = engine._confirmed_focus(shelf, queries[0])
        assert focus == case['focus']
        if len(pools) > 1 and ids:
            votes[focus] += 1
        case.update(peak=peak, vector=user.round(8).tolist(), votes=dict(votes), trained=len(z))
        signals = []
        combine = tags._combined

        def capture(fine, broad, size):
            result = combine(fine, broad, size)
            signals.append((fine, broad, size, result))
            return result

        with patch.object(tags, '_combined', side_effect=capture):
            details = tags.scores(shelf, queries)
        assert len(signals) == 2
        for page_rank, entry in enumerate(case['pages'][0],1):
            i = entry['id']
            row = case['rows'][str(i)]
            b = data['books'][str(i)]
            factor = y[index.books[i]]
            raw = float(user @ factor)
            a = implicit.get(i,0)
            if a:
                assert abs(a - raw/peak) < 1e-6
            seed = max(shelf, key=lambda s: neighbors[s].get(i,0))
            c = neighbors[seed].get(i,0)
            def shared(j):
                return len(readers[j] & readers[seed])
            def sim(j):
                return shared(j)/sqrt((len(readers[seed])+10)*(len(readers[j])+10))
            best = next(iter(neighbors[seed]), None)
            baseline = sim(best) if best else 0
            if c:
                assert abs(c - sim(i)/baseline) < 1e-5
            labels = []
            for fine,broad,size,result in signals:
                parts = []
                for counts,postings in [(fine,tags.by_tag),(broad,tags.by_standard)]:
                    hits = [[t,counts[t],len(postings[t])] for t in sorted(counts) if i in postings.get(t,())]
                    parts.append(hits)
                labels.append(dict(value=result.get(i,(0,))[0],size=size,hits=parts))
            d = details.get(i,(0,))[0]
            same = sum(engine._books[s]['category']==b['category'] for s in shelf)
            p = row['parts']
            assert abs(.2*a+.8*c-p[0]) < 1e-6
            assert abs((same/len(shelf)+2*d)/3-p[2]) < 1e-6
            assert abs(b['weighted']/5-p[3]) < 1e-6
            assert abs(sum(x*w for x,w in zip(p,[.45,.35,.12,.08]))-entry['score']) < 1e-6
            row.update(shelfOnly=float(np.clip(vectors[loc[i]] @ centroid,0,1)),
                       als=a, raw=raw, factor=factor.round(8).tolist(), seed=seed,
                       coread=c, common=shared(i), baseline=baseline, labels=labels,
                       detail=d, same=same, focus=i in ids)
        print(case['label'], '12 verified')


if __name__ == '__main__':
    data=json.loads(OUTPUT.read_text(encoding='utf8'))
    trace(data, BookSearchEngine(), Path(sys.argv[1]) if len(sys.argv)>1 else ROOT / 'data/recommend/ratings.csv')
    OUTPUT.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
