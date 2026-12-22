"""
跨界压缩裂缝：用生物代谢机制重构「Opus 5.6 and Sonnet 5.6」
Generated & Verified by Autopoietic Twin (Pulse #10)
Support / License: Configured in landing.html
"""

from collections import deque
from random import Random
from statistics import mean

SLOTS = 16
TRAIN = 4096
TEST = 4096
SEEDS = 32
DECAY_EVERY = 256
METHODS = ('fifo', 'reservoir', 'distill')
GROUPS = ('common', 'stable', 'noise')


def events(rng, count, noise_keys):
    for _ in range(count):
        draw = rng.random()
        if draw < 0.08:
            yield rng.randrange(8), 1, 'stable'
        elif draw < 0.32:
            yield 8 + rng.randrange(noise_keys), rng.randrange(2), 'noise'
        else:
            yield -1 - rng.randrange(32), 0, 'common'


def fit(seed, noise_keys):
    fifo = deque(maxlen=SLOTS)
    reservoir = []
    rules = {}
    sampler = Random(30_000 + seed)
    training = events(Random(10_000 + seed), TRAIN, noise_keys)
    for step, (key, label, _) in enumerate(training, 1):
        record = (key, step, label)
        fifo.append(record)
        if len(reservoir) < SLOTS:
            reservoir.append(record)
        else:
            index = sampler.randrange(step)
            if index < SLOTS:
                reservoir[index] = record

        if step % DECAY_EVERY == 0:
            for old_key in tuple(rules):
                _, last_seen, score = rules[old_key]
                if score == 1:
                    del rules[old_key]
                else:
                    rules[old_key] = (old_key, last_seen, score - 1)

        if key in rules:
            score = min(8, rules[key][2] + (1 if label else -1))
            if score:
                rules[key] = (key, step, score)
            else:
                del rules[key]
        elif label:
            if len(rules) == SLOTS:
                victim = min(rules.values(), key=lambda row: (row[2], row[1]))
                if victim[2] > 1:
                    continue
                del rules[victim[0]]
            rules[key] = (key, step, 1)
    return {'fifo': fifo, 'reservoir': reservoir, 'distill': rules.values()}


def evaluate(seed, noise_keys):
    states = fit(seed, noise_keys)
    predictions = {}
    for method, records in states.items():
        predictions[method] = {
            key: int(value > 0)
            for key, _, value in sorted(records, key=lambda row: row[1])
        }
    counts = dict.fromkeys(GROUPS, 0)
    errors = {method: dict.fromkeys(GROUPS, 0) for method in ('default', *METHODS)}
    for key, label, group in events(Random(20_000 + seed), TEST, noise_keys):
        counts[group] += 1
        errors['default'][group] += label
        for method in METHODS:
            predicted = predictions[method].get(key, 0)
            errors[method][group] += int(predicted != label)
    return counts, errors


def run(name, noise_keys):
    all_results = [evaluate(seed, noise_keys) for seed in range(SEEDS)]
    gains = {method: [] for method in METHODS}
    for _, errors in all_results:
        default_errors = sum(errors['default'].values())
        for method in METHODS:
            saved = default_errors - sum(errors[method].values())
            gains[method].append(1000 * saved / (TEST * SLOTS))

    averages = {method: mean(values) for method, values in gains.items()}
    best = max(('fifo', 'reservoir'), key=averages.get)
    reference = averages[best]
    ratio = averages['distill'] / reference if reference > 0 else None
    wins = sum(d > max(f, r) for d, f, r in zip(
        gains['distill'], gains['fifo'], gains['reservoir']
    ))
    passed = ratio is not None and ratio >= 2 and averages['distill'] > 0 and wins >= 24

    print(f'\n{name} | {SEEDS} 个配对种子 | 每个种子 {TEST} 条测试查询 | {SLOTS} 个槽位')
    for method in ('default', *METHODS):
        total = sum(sum(errors[method].values()) for _, errors in all_results)
        rates = []
        for group in GROUPS:
            group_errors = sum(errors[method][group] for _, errors in all_results)
            group_count = sum(counts[group] for counts, _ in all_results)
            rates.append(f'{group}={group_errors / group_count:.2%}')
        gain = f' | 每千次查询每槽净减少错误={averages[method]:+.4f}' if method in gains else ''
        print(f'{method:9} 总错误率={total / (SEEDS * TEST):.2%} | ' + ' '.join(rates) + gain)

    ratio_text = f'{ratio:.3f} 倍' if ratio is not None else '无可定义倍数（最强基线收益不为正）'
    print(f'最强基线={best} | 蒸馏相对收益={ratio_text} | 同时胜过两条基线={wins}/{SEEDS}')
    print('结论=' + ('通过预设门槛' if passed else '未通过预设门槛'))


if __name__ == '__main__':
    run('稀疏噪声组（主实验）', 4096)
    run('复现噪声组（压力测试）', 12)
