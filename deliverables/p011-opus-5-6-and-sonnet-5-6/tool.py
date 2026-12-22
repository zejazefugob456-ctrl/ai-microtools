"""
跨界压缩裂缝：用生物代谢机制重构「Opus 5.6 and Sonnet 5.6」
Generated & Verified by Autopoietic Twin (Pulse #11)
Support / License: Configured in landing.html
"""

from collections import Counter, defaultdict, deque
from random import Random
from statistics import mean

SLOTS = 8
WINDOW = 600
PERIOD = 100
HALF_LIFE = 150
STEPS = 6000
SEEDS = 40
METHODS = ('recent', 'count', 'decay', 'full_history')


def events(seed, drift):
    rng = Random(seed)
    for t in range(STEPS):
        active = range(8, 16) if drift and (t // 1000) % 2 else range(8)
        draw = rng.random()
        if draw < 0.55:
            key = rng.randrange(16)
            probability = 0.87 if key in active else 0.08
        elif draw < 0.85:
            key = rng.randrange(16, 80)
            probability = 0.08
        else:
            key = 80 + t
            probability = 0.55
        yield t, key, int(rng.random() < probability)


def select(scores, support):
    eligible = [key for key, score in scores.items()
                if score > 0 and support[key] >= 2]
    return set(sorted(eligible, key=lambda key: (-scores[key], key))[:SLOTS])


def consolidate(history, now):
    recent = dict.fromkeys(key for _, key, label in reversed(history) if label)
    support = Counter()
    counts = Counter()
    weighted = defaultdict(float)
    for t, key, label in history:
        sign = 2 * label - 1
        support[key] += label
        counts[key] += sign
        weighted[key] += sign * 2 ** (-(now - t) / HALF_LIFE)
    return set(list(recent)[:SLOTS]), select(counts, support), select(weighted, support)


def run(seed, drift):
    history = deque(maxlen=WINDOW)
    full_scores = Counter()
    full_support = Counter()
    rules = [set() for _ in METHODS]
    errors = Counter()
    default_errors = 0
    for t, key, label in events(seed, drift):
        if t and t % PERIOD == 0:
            rules[:3] = consolidate(history, t)
            rules[3] = {key for key, score in full_scores.items()
                        if score > 0 and full_support[key] >= 2}
        if t >= WINDOW:
            default_errors += label
            for method, remembered in zip(METHODS, rules):
                errors[method] += int((key in remembered) != bool(label))
        history.append((t, key, label))
        full_scores[key] += 2 * label - 1
        full_support[key] += label
    return default_errors, errors, len(full_scores)


def interval(values):
    rng = Random(7301)
    samples = sorted(mean(rng.choices(values, k=len(values))) for _ in range(4000))
    return samples[100], samples[3899]


def evaluate(drift):
    rows = [run(seed, drift) for seed in range(SEEDS)]
    scored = STEPS - WINDOW
    print(f'场景={"漂移" if drift else "无漂移"}，种子数={SEEDS}，每种子计分事件={scored}')
    print(f'默认决策错误率={mean(base for base, _, _ in rows) / scored:.2%}')
    print(f'三种预算策略各有 {SLOTS} 个长期规则槽，共用 {WINDOW} 条事件的滚动蒸馏窗口，每 {PERIOD} 步更新一次')
    print(f'完整历史基线在结束时平均保留 {mean(size for _, _, size in rows):.1f} 个键的累计统计')
    gains = {}
    for method in METHODS:
        net = [base - errors[method] for base, errors, _ in rows]
        error_rate = mean(errors[method] for _, errors, _ in rows) / scored
        density = ''
        if method != 'full_history':
            gains[method] = [value / SLOTS for value in net]
            density = f'，每槽净避免错误={mean(gains[method]):+.2f}'
        print(f'{method}: 错误率={error_rate:.2%}，净避免错误={mean(net):+.2f}{density}')
    decay = mean(gains['decay'])
    recent = mean(gains['recent'])
    differences = [a - b for a, b in zip(gains['decay'], gains['count'])]
    low, high = interval(differences)
    print(f'衰减相对累计复证的每槽净收益差={mean(differences):+.2f}，配对 bootstrap 95% 区间=[{low:+.2f}, {high:+.2f}]')
    if drift:
        if recent <= 0:
            print('主结论：最近惊奇基线净收益非正，两倍判据不可判定。')
        else:
            passed = decay > 0 and decay >= 2 * recent and low > 0
            verdict = '达到预设判据' if passed else '未达到预设判据'
            print(f'主结论：{verdict}，相对最近惊奇的收益倍数={decay / recent:.2f}')


if __name__ == '__main__':
    evaluate(drift=True)
    evaluate(drift=False)
