"""Rounds 2 to 4: paired statistics, as fixed in PROTOCOL.md. usage: stats.py pairs-round2.json"""
import itertools
import json
import random
import sys

DRAWS, SEED = 10_000, 1
MEASURES = {'look': +1, 'share': +1, 'others': -1, 'net': -1, 'priced': -1, 'minutes': -1}  # +1: more is better; only those in the file are used


def sign_flip(d):
    """Exact two-sided p: how often is the mean this far from 0 when each sign is a coin toss?"""
    seen, count = abs(sum(d)), 0
    for signs in itertools.product((1, -1), repeat=len(d)):
        count += abs(sum(s * x for s, x in zip(signs, d))) >= seen - 1e-9
    return count / 2 ** len(d)


def interval(d):
    r = random.Random(SEED)
    means = sorted(sum(r.choices(d, k=len(d))) / len(d) for _ in range(DRAWS))
    return means[int(DRAWS * 0.025)], means[int(DRAWS * 0.975) - 1]


def holm(ps):
    order, out, top = sorted(ps, key=ps.get), {}, 0
    for i, k in enumerate(order):
        top = max(top, min(1, ps[k] * (len(ps) - i)))
        out[k] = top
    return out


def main():
    pairs = json.load(open(sys.argv[1], encoding='utf8'))
    there = {k: b for k, b in MEASURES.items() if all(k in p['with'] for p in pairs.values())}
    d = {k: [p['with'][k] - p['alone'][k] for p in pairs.values()] for k in there}
    ps = {k: sign_flip(v) for k, v in d.items()}
    fair = holm(ps)
    for k, better in there.items():
        mean = lambda side: sum(p[side][k] for p in pairs.values()) / len(pairs)
        low, high = interval(d[k])
        wins, losses = sum(x * better > 0 for x in d[k]), sum(x * better < 0 for x in d[k])
        verdict = 'no difference shown' if ps[k] >= 0.05 else 'PaperMorph better' if sum(d[k]) * better > 0 else 'Claude alone better'
        print(f'{k}: with {mean("with"):.1f} | alone {mean("alone"):.1f} | mean difference {sum(d[k]) / len(d[k]):+.2f} (95 % {low:+.2f} to {high:+.2f}) | {wins} wins, {len(d[k]) - wins - losses} ties, {losses} losses | p {ps[k]:.4f}, Holm {fair[k]:.4f} | {verdict}')


if __name__ == '__main__':
    main()
