"""
概念杂交新物种 #5：[跨界压缩裂缝：用生物代谢机制重构「Opus 5.6 ] × [范式颠覆裂缝：基于反公理推演重写「CaRP: Con]
Generated & Verified by Autopoietic Twin (Pulse #12)
Support / License: Configured in landing.html
"""

import random
from statistics import mean, median

CAPACITY = 8
PHASE = 6000
WINDOW = 200
HALF_LIFE = 120
MODES = ('feedback', 'fifo', 'no_decay')


def make_stream(seed):
    rng = random.Random(seed)
    for step in range(2 * PHASE):
        key = rng.randrange(32)
        active = (0, 1, 2) if step < PHASE else (0, 3, 4)
        true_label = int(key in active)
        noise = 0.04 if true_label else 0.10
        observed = true_label ^ int(rng.random() < noise)
        yield key, true_label, observed


def run(stream, mode):
    slots = {}
    net = writes = window_net = window_possible = consecutive = 0
    recovery = PHASE + WINDOW

    def score(key, step):
        value, updated = slots[key]
        if mode == 'feedback':
            value *= 0.5 ** ((step - updated) / HALF_LIFE)
        return value

    for step, (key, true_label, observed) in enumerate(stream):
        prediction = int(key in slots and score(key, step) > 0)
        gain = true_label - int(prediction != true_label)
        net += gain
        if step >= PHASE:
            window_net += gain
            window_possible += true_label
            elapsed = step - PHASE + 1
            if elapsed % WINDOW == 0:
                good = window_possible > 0 and 100 * window_net >= 85 * window_possible
                consecutive = consecutive + 1 if good else 0
                if consecutive == 2 and recovery > PHASE:
                    recovery = elapsed
                window_net = window_possible = 0

        if key in slots:
            if mode != 'fifo':
                slots[key] = (max(-8, min(8, score(key, step) + 2 * observed - 1)), step)
                writes += 1
            continue
        if not observed:
            continue
        if len(slots) == CAPACITY:
            if mode == 'fifo':
                victim = next(iter(slots))
            else:
                victim = min(slots, key=lambda candidate: score(candidate, step))
                if score(victim, step) > 1:
                    continue
            del slots[victim]
        slots[key] = (1, step)
        writes += 1

    return 1000 * net / (len(stream) * CAPACITY), recovery, 1000 * writes / len(stream)


def main():
    results = {mode: [] for mode in MODES}
    for seed in range(24):
        stream = list(make_stream(seed))
        for mode in MODES:
            results[mode].append(run(stream, mode))
    summary = {}
    for mode, rows in results.items():
        density, recovery, writes = zip(*rows)
        summary[mode] = mean(density), median(recovery)
        recovered = sum(value <= PHASE for value in recovery)
        print(f'{mode} | 每千事件每槽净纠错 {mean(density):.2f} | 恢复中位数 {median(recovery):g} 事件 | 恢复 {recovered}/{len(rows)} | 每千事件槽位更新及插入 {mean(writes):.1f}')
    feedback_density, feedback_recovery = summary['feedback']
    fifo_density, _ = summary['fifo']
    _, no_decay_recovery = summary['no_decay']
    density_pass = fifo_density > 0 and feedback_density >= 2 * fifo_density
    recovery_pass = feedback_recovery <= PHASE and feedback_recovery < no_decay_recovery
    ratio = f'{feedback_density / fifo_density:.2f} 倍' if fifo_density > 0 else '基线非正，倍数条件未达标'
    print(f'净纠错密度倍数 {ratio} | 2 倍门槛 {density_pass} | 恢复门槛 {recovery_pass}')
    print(f'未恢复样本按 {PHASE + WINDOW} 事件计入中位数。')
    print('结论：' + ('达到预设门槛' if density_pass and recovery_pass else '未达到预设门槛'))


if __name__ == '__main__':
    main()
