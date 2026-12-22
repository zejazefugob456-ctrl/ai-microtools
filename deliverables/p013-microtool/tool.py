"""
对格 — 把扫描表格导入前的合计差额和必填空值做成一张可直达 PDF 原件的复核清单。
Generated & Verified by Autopoietic Twin (Pulse #13)
Homepage: https://zejazefugob456-ctrl.github.io/ai-microtools/deliverables/p013-microtool/landing.html
"""

import argparse
import csv
import html
import io
import json
import re
import sys
from decimal import Decimal, localcontext
from pathlib import Path


AMOUNT = re.compile(r'[+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?')


def assignment(text):
    left, sep, right = text.partition('=')
    if not sep or not left.strip() or not right.strip():
        raise argparse.ArgumentTypeError('请使用 左侧=右侧')
    return left.strip(), right.strip()


def amount(text):
    value = text.strip()
    if len(value) > 80 or not AMOUNT.fullmatch(value):
        return None
    return Decimal(value.replace(',', ''))


def review(stream, pdf_uri, required, sums, marker, page_column, delimiter=','):
    reader = csv.reader(stream, delimiter=delimiter, strict=True)
    headers = [name.strip() for name in next(reader, [])]
    if not headers or '' in headers or len(set(headers)) != len(headers):
        raise ValueError('CSV 表头必须存在、非空且唯一')
    indexes = {name: index for index, name in enumerate(headers)}
    needed = set(required)
    for detail, total in sums:
        needed.update((detail, total))
    if marker:
        needed.add(marker[0])
    if page_column:
        needed.add(page_column)
    missing = needed - indexes.keys()
    if missing:
        raise ValueError('CSV 缺少列：' + '、'.join(sorted(missing)))

    findings = []
    pending = []
    record_count = 0
    checked_groups = 0

    def cell(record, name):
        line, row = record
        page = row[indexes[page_column]].strip() if page_column else ''
        page = int(page) if re.fullmatch(r'[0-9]{1,9}', page) else 0
        return {'line': line, 'column': indexes[name] + 1, 'header': name,
                'value': row[indexes[name]], 'page': page or None,
                'pdf_url': pdf_uri + (f'#page={page}' if page else '')}

    def add(rule, message, cells):
        findings.append({'rule': rule, 'message': message, 'cells': cells})

    while True:
        line = reader.line_num + 1
        row = next(reader, None)
        if row is None:
            break
        if not row:
            continue
        if len(row) != len(headers):
            raise ValueError(f'CSV 第 {line} 行起的记录有 {len(row)} 列，应有 {len(headers)} 列')
        record_count += 1
        record = line, row
        is_total = bool(sums and marker and row[indexes[marker[0]]].strip() == marker[1])
        if not is_total:
            for name in required:
                if not row[indexes[name]].strip():
                    add('required', f'{name}为必填项', [cell(record, name)])
            if sums:
                pending.append(record)
            continue

        for detail, total in sums:
            total_cell = cell(record, total)
            if not pending:
                add('sum_unchecked', '合计行之前没有待结算明细', [total_cell])
                continue
            details = [cell(item, detail) for item in pending]
            candidates = [total_cell, *details]
            values = [amount(item['value']) for item in candidates]
            bad = [item for item, value in zip(candidates, values) if value is None]
            if bad:
                add('sum_unchecked', '这些金额为空或格式无法解析，本组合计未核算', bad)
                continue
            with localcontext() as context:
                context.prec = 160 + len(str(len(values)))
                expected = sum(values[1:], Decimal(0))
                delta = values[0] - expected
            checked_groups += 1
            if delta:
                add('sum_mismatch', f'合计 {values[0]:f}，明细和 {expected:f}，差额 {delta:+f}', candidates)
        pending.clear()

    if sums and pending:
        anchor = marker[0]
        add('sum_unchecked', f'末尾 {len(pending)} 条明细没有对应合计行',
            [cell(pending[0], anchor)] if len(pending) == 1 else
            [cell(pending[0], anchor), cell(pending[-1], anchor)])
    coordinates = {(item['line'], item['column']) for finding in findings for item in finding['cells']}
    return {'pdf_url': pdf_uri, 'records': record_count, 'cells': record_count * len(headers),
            'checked_groups': checked_groups, 'candidate_cells': len(coordinates), 'findings': findings}


def render(report):
    esc = html.escape
    sections = []
    for finding in report['findings']:
        rows = []
        for item in finding['cells']:
            label = f"打开原件第 {item['page']} 页" if item['page'] else '打开 PDF 原件'
            rows.append(f"<tr><td>{item['line']}</td><td>{item['column']} · {esc(item['header'])}</td>"
                        f"<td><code>{esc(item['value'])}</code></td>"
                        f"<td><a href=\"{esc(item['pdf_url'])}\" target=\"_blank\" rel=\"noopener\">{label}</a></td></tr>")
        sections.append(f"<section><h2>{esc(finding['message'])}</h2><table>"
                        '<thead><tr><th>CSV 起始行</th><th>列</th><th>导出值</th><th>原件</th></tr></thead>'
                        f"<tbody>{''.join(rows)}</tbody></table></section>")
    body = ''.join(sections) or '<p>当前规则未发现待核项。</p>'
    return ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>对格 · 导入复核</title>'
            '<style>body{font:16px system-ui;margin:2rem auto;padding:0 1rem;max-width:65rem;color:#172331}'
            'section{margin:2rem 0;overflow:auto}h2{font-size:1.1rem}table{border-collapse:collapse;width:100%}'
            'td,th{text-align:left;padding:.55rem;border-bottom:1px solid #dce2e8}'
            'code{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>导入复核</h1>'
            f"<p>{report['records']} 条 CSV 记录 · 已核算 {report['checked_groups']} 项合计 · "
            f"{len(report['findings'])} 条待核事项 · {report['candidate_cells']} 个候选格</p>"
            f"<p><a href=\"{esc(report['pdf_url'])}\" target=\"_blank\" rel=\"noopener\">打开整份 PDF</a>"
            '。候选页来自 CSV 页码列，实际跳页取决于 PDF 查看器。</p>' + body + '</html>')


def self_test():
    sample = ('单号,金额,合计,页码,科目\nA101,120.00,,2,交通\nA102,89.00,,2,餐费\n'
              '合计,,200.00,2,\n,45.00,,3,交通\n合计,,45.00,3,\n')
    pdf_uri = 'file:///expense-demo.pdf'
    report = review(io.StringIO(sample), pdf_uri, ['单号'], [('金额', '合计')], ('单号', '合计'), '页码')
    known = {(3, 2), (5, 1)}
    candidates = {(item['line'], item['column']) for finding in report['findings'] for item in finding['cells']}
    if candidates != {(2, 2), (3, 2), (4, 3), (5, 1)} or report['checked_groups'] != 2:
        raise AssertionError('报销导出样例的待核清单与预期不符')
    page = render(report)
    if '差额 -9.00' not in page or 'expense-demo.pdf#page=2' not in page or 'expense-demo.pdf#page=3' not in page:
        raise AssertionError('HTML 缺少预期差额或候选页链接')
    invalid = review(io.StringIO('单号,金额\nA1,坏值\n合计,100\nA2,20\n'),
                     pdf_uri, [], [('金额', '金额')], ('单号', '合计'), None)
    if [item['rule'] for item in invalid['findings']] != ['sum_unchecked', 'sum_unchecked']:
        raise AssertionError('不可解析金额或缺失合计行未被报告')
    covered = len(known & candidates)
    reduction = 1 - len(candidates) / report['cells']
    print(f'自测通过｜报销导出样例 {report["cells"]} 格 → {len(candidates)} 个候选格'
          f'｜候选范围缩小 {reduction:.0%}｜样例标注覆盖 {covered}/{len(known)}'
          f'｜核算 {report["checked_groups"]} 项合计')
    print('另验证了无法解析的金额、缺失合计行及原件页码链接。')
    return 0


def main():
    parser = argparse.ArgumentParser(description='将扫描表格的 CSV 导出转换为本地待核清单。')
    parser.add_argument('pdf', type=Path, help='原件 PDF')
    parser.add_argument('csv_file', help='导出 CSV，使用 - 读取标准输入')
    parser.add_argument('--required', action='append', default=[], metavar='列名', help='明细必填列，可重复')
    parser.add_argument('--sum', dest='sums', type=assignment, action='append', default=[], metavar='明细列=合计列')
    parser.add_argument('--total-marker', type=assignment, metavar='列名=合计行标记')
    parser.add_argument('--page-column', help='存放 PDF 页码的列，从 1 开始')
    parser.add_argument('--delimiter', choices=[',', ';', 'tab'], default=',')
    parser.add_argument('--encoding', default='utf-8-sig', help='CSV 文件编码，例如 gb18030')
    parser.add_argument('--format', choices=['html', 'json'], default='html')
    parser.add_argument('-o', '--output', help='输出文件，使用 - 写入标准输出')
    if len(sys.argv) == 1:
        return self_test()
    args = parser.parse_args()
    if not args.required and not args.sums:
        parser.error('至少指定一项 --required 或 --sum')
    if bool(args.sums) != bool(args.total_marker):
        parser.error('--sum 与 --total-marker 必须一起使用')
    delimiter = '\t' if args.delimiter == 'tab' else args.delimiter
    output = args.output or ('review.html' if args.format == 'html' else '-')
    try:
        pdf = args.pdf.resolve(strict=True)
        with pdf.open('rb') as source:
            if b'%PDF-' not in source.read(1024):
                raise ValueError('原件缺少 PDF 文件头')
        if args.csv_file == '-':
            sys.stdin.reconfigure(encoding=args.encoding, newline='')
            report = review(sys.stdin, pdf.as_uri(), dict.fromkeys(args.required), dict.fromkeys(args.sums),
                            args.total_marker, args.page_column, delimiter)
        else:
            with open(args.csv_file, encoding=args.encoding, newline='') as source:
                report = review(source, pdf.as_uri(), dict.fromkeys(args.required), dict.fromkeys(args.sums),
                                args.total_marker, args.page_column, delimiter)
        content = render(report) if args.format == 'html' else json.dumps(report, ensure_ascii=False, indent=2)
        if output == '-':
            sys.stdout.reconfigure(encoding='utf-8')
            print(content)
        else:
            destination = Path(output)
            with destination.open('x', encoding='utf-8', newline='\n') as target:
                target.write(content + '\n')
            print(f'已生成 {destination.resolve()} · {len(report["findings"])} 条待核事项')
    except FileExistsError as error:
        parser.exit(2, f'输出文件已存在，请用 -o 指定新文件名：{error.filename}\n')
    except (OSError, ValueError, LookupError, csv.Error) as error:
        parser.exit(2, f'处理失败：{error}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())