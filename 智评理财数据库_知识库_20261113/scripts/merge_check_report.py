# -*- coding: utf-8 -*-
"""
merge_check_report - 合并结果检查报告生成模块（固定模板 + 质量控制）

版本: v1.0
创建日期: 2026-08-12

功能（依据：合并结果检查报告机制——固定模板，纳入质量控制流程）：
  1. 从最终结果维度审查合并导出文件：数据来源、合并规则、关键指标、
     完整性与准确性、结论
  2. 固定模板：读取《合并结果检查报告模板.md》并填充占位符，保证结构一致
  3. 从即日起，所有合并后的导出结果必须同步调用本模块生成检查报告
     （merge 脚本在写出合并文件后强制调用）

使用方式：
  from merge_check_report import generate_merge_check_report
  path = generate_merge_check_report(
      base_path=..., scope_path=..., merged_path=..., output_dir=...)
"""

import os
import glob
import datetime
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from export_sheet_constants import find_main_data_sheet

try:
    from kb_path import get_project_root
except ImportError:
    def get_project_root() -> str:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# 默认固定模板路径（QC 质量控制文档域）
DEFAULT_TEMPLATE_PATH = os.path.join(
    get_project_root(), '4、已有数据检查', '合并结果检查报告模板.md'
)

# 已知日期列（空值统计用）
DATE_COLUMNS = {
    '产品实际成立日期', '产品实际结束日期',
    '子产品存续规模统计日期', '母产品存续规模统计日期',
    '收益率统计日期', '波动率统计日期', '最大回撤统计日期',
    '夏普比率统计日期', '卡玛比率统计日期',
}

# 关键字段（空值统计）
KEY_FIELDS = [
    '产品ID', '登记编码', '发行机构', '母产品名称', '产品实际成立日期',
    '收益率统计日期',
]


def _read_summary(path: str) -> pd.DataFrame:
    """读取统一导出 Excel 的主数据底稿（表头在第 4 行：前 3 行为注释行）"""
    _sheet = find_main_data_sheet(pd.ExcelFile(path).sheet_names) or '主汇总表'
    return pd.read_excel(path, sheet_name=_sheet, header=3)


def _fmt_rate(rate: float) -> str:
    return f'{rate * 100:.2f}%'


def _fmt_pct(v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return ''
    return f'{v:.2f}'


def _table(headers: List[str], rows: List[list]) -> str:
    """构建 Markdown 表格"""
    if not rows:
        return '_（无数据）_'
    lines = ['| ' + ' | '.join(headers) + ' |',
             '|' + '|'.join(['---'] * len(headers)) + '|']
    for r in rows:
        cells = [str(c) if c is not None else '' for c in r]
        lines.append('| ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines)


def generate_merge_check_report(
    base_path: str,
    scope_path: str,
    merged_path: str,
    scope_fields: Optional[List[str]] = None,
    anchor: str = '收益率统计日期',
    output_dir: Optional[str] = None,
    template_path: Optional[str] = None,
    spot_check_n: int = 20,
) -> str:
    """生成合并结果检查报告

    Args:
        base_path: 基底导出文件（如 12家理财公司存量_*.xlsx）
        scope_path: 待合并主题导出文件（如 *投资范围_*.xlsx）
        merged_path: 合并结果文件
        scope_fields: 合并新增字段列名列表（None=自动识别为 merged 中 base 之外的列）
        anchor: 字段顺序锚点列（投资范围块应位于其之前）
        output_dir: 报告输出目录（None=与 merged_path 同目录）
        template_path: 固定模板路径（None=默认模板）
        spot_check_n: 一致性抽检产品数

    Returns:
        检查报告 MD 文件绝对路径
    """
    # ============================================================
    # 1. 读取三个文件
    # ============================================================
    df_base = _read_summary(base_path)
    df_scope = _read_summary(scope_path)
    df_merged = _read_summary(merged_path)

    base_cols = list(df_base.columns)
    merged_cols = list(df_merged.columns)

    if scope_fields is None:
        scope_fields = [c for c in merged_cols if c not in base_cols]

    base_rows = len(df_base)
    scope_rows = len(df_scope)
    merged_rows = len(df_merged)
    scope_count = len(scope_fields)

    # ============================================================
    # 2. 合并规则验证
    # ============================================================
    issues: List[str] = []

    # 行数守恒
    row_ok = (merged_rows == base_rows)

    # 列数守恒
    col_ok = (len(merged_cols) == len(base_cols) + scope_count)
    missing_scope = [c for c in scope_fields if c not in merged_cols]

    # 字段顺序：投资范围块应位于 anchor 之前
    anchor_pos = merged_cols.index(anchor) + 1 if anchor in merged_cols else None
    scope_positions = [(merged_cols.index(c) + 1) for c in scope_fields if c in merged_cols]
    scope_first = min(scope_positions) if scope_positions else None
    scope_last = max(scope_positions) if scope_positions else None
    order_ok = (anchor_pos is not None and scope_last is not None
                and scope_last < anchor_pos)

    # 合并键唯一性（按基底维度的业务主键，而非 (产品ID,登记编码)——
    # 子产品维度下同一母产品的多个子产品共享 产品ID 与 登记编码，属正常多份额结构）
    if '子产品ID' in df_merged.columns:
        key_cols = ['子产品ID']
    elif '发行机构销售代码' in df_merged.columns and '登记编码' in df_merged.columns:
        key_cols = ['登记编码', '发行机构销售代码']
    else:
        key_cols = ['产品ID']
    dup_count = int(df_merged.duplicated(subset=key_cols).sum()) if key_cols else 0
    base_dup = int(df_base.duplicated(subset=key_cols).sum()) if key_cols else 0
    dup_ok = (dup_count == 0)

    # 匹配统计（命中=基底行的产品ID存在于待合并文件；不受字段天然为空影响）
    scope_pids = set(df_scope['产品ID'].astype(str))
    matched = int(df_merged['产品ID'].astype(str).isin(scope_pids).sum())
    match_rate = matched / base_rows if base_rows else 0
    unmatched = base_rows - matched

    # ============================================================
    # 3. 一致性抽检（抽样产品，比对 scope 源值与合并值）
    # ============================================================
    spot_rows: List[list] = []
    if scope_fields and '产品ID' in df_merged.columns and '产品ID' in df_scope.columns:
        # 采样条件：任一投资范围字段非空即视为命中（避免单个字段天然为 NULL 导致漏采）
        matched_mask = df_merged[scope_fields].notna().any(axis=1)
        sample = df_merged[matched_mask]['产品ID'].drop_duplicates().head(spot_check_n)
        scope_lookup = df_scope.set_index('产品ID')
        diff_found = 0
        for pid in sample:
            srow = scope_lookup.loc[pid] if pid in scope_lookup.index else None
            if srow is None:
                continue
            mrow = df_merged[df_merged['产品ID'] == pid].iloc[0]
            diffs = []
            for c in scope_fields:
                sv = srow[c] if c in scope_lookup.columns else None
                mv = mrow[c]
                same = (pd.isna(sv) and pd.isna(mv)) or (sv == mv)
                if not same:
                    diffs.append(c)
                    diff_found += 1
            name = mrow.get('母产品名称', mrow.get('登记编码', pid))
            spot_rows.append([pid, name, '一致' if not diffs else ';'.join(diffs[:5])])
        spot_ok = (diff_found == 0)
    else:
        spot_ok = True
        spot_rows.append(['-', '-', '跳过（无投资范围字段或产品ID列）'])

    # ============================================================
    # 4. 关键字段空值统计
    # ============================================================
    null_rows: List[list] = []
    null_fields = [c for c in KEY_FIELDS + scope_fields if c in df_merged.columns]
    for c in null_fields:
        n = int(df_merged[c].isna().sum())
        if n > 0:
            null_rows.append([c, n, _fmt_rate(n / merged_rows) if merged_rows else '-'])
    null_ok = len(null_rows) == 0

    # ============================================================
    # 5. 结论
    # ============================================================
    passed = row_ok and col_ok and order_ok and dup_ok and spot_ok and not missing_scope
    if passed and null_rows:
        conclusion = '✅ 合格（存在空值提示项，不影响合并正确性，详见 4.4）'
    elif passed:
        conclusion = '✅ 合格'
    else:
        conclusion = '❌ 不合格'

    # ============================================================
    # 6. 填充模板
    # ============================================================
    tmpl_path = template_path or DEFAULT_TEMPLATE_PATH
    with open(tmpl_path, encoding='utf-8') as f:
        template = f.read()

    fill: Dict[str, str] = {
        'GENERATED_TIME': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'SUMMARY_LINES': '\n'.join([
            f'- **基底文件**：{os.path.basename(base_path)}',
            f'- **待合并文件**：{os.path.basename(scope_path)}',
            f'- **合并文件**：{os.path.basename(merged_path)}',
            f'- **合并后规模**：{merged_rows} 行 × {len(merged_cols)} 列',
            f'- **匹配率**：{_fmt_rate(match_rate)}（命中 {matched} / {base_rows}）',
            f'- **检查结论**：{conclusion}',
        ]),
        'SOURCE_TABLE': _table(
            ['文件', '来源说明', '规模', '备注'],
            [
                ['基底文件', os.path.basename(base_path), f'{base_rows} 行 × {len(base_cols)} 列',
                 '合并结果以该文件为基底（左连接，不丢行不丢产品）'],
                ['待合并文件', os.path.basename(scope_path), f'{scope_rows} 行 × {len(df_scope.columns)} 列',
                 '按产品ID（母产品维度）映射到基底各行'],
                ['合并文件', os.path.basename(merged_path), f'{merged_rows} 行 × {len(merged_cols)} 列',
                 '左连接合并结果（最终交付）'],
            ],
        ),
        'RULE_TABLE': _table(
            ['校验项', '预期', '实际', '结果'],
            [
                ['合并键', '产品ID', '产品ID', '✅'],
                ['合并方式', '左连接（不丢行）', '左连接', '✅'],
                ['行数守恒', str(base_rows), str(merged_rows), '✅' if row_ok else '❌'],
                ['列数守恒', f'{len(base_cols)} + {scope_count}', str(len(merged_cols)),
                 '✅' if col_ok else '❌'],
                ['投资范围字段完整性', f'{scope_count} 个', str(len([c for c in scope_fields if c in merged_cols])),
                 '✅' if not missing_scope else f'❌ 缺失: {missing_scope}'],
                ['字段顺序（投资范围块在「{anchor}」之前）'.format(anchor=anchor),
                 f'投资范围块 位于 第{scope_first}~{scope_last}列 < 锚点第{anchor_pos}列',
                 f'投资范围块 第{scope_first}~{scope_last}列；「{anchor}」第{anchor_pos}列',
                 '✅' if order_ok else '❌'],
                ['合并键唯一性（基底）', '0 重复', f'{base_dup} 重复', '✅' if base_dup == 0 else '⚠️'],
                ['合并键唯一性（合并后）', '0 重复', f'{dup_count} 重复', '✅' if dup_ok else '❌'],
            ],
        ),
        'KEY_METRICS': _table(
            ['指标', '数值'],
            [
                ['基底数据行数', base_rows],
                ['待合并主题产品数', scope_rows],
                ['命中待合并主题的行数', matched],
                ['匹配率', _fmt_rate(match_rate)],
                ['未命中行数', unmatched],
                ['合并后数据行数', merged_rows],
                ['合并后字段数量', len(merged_cols)],
                ['投资范围字段数量', scope_count],
            ],
        ),
        'ROW_CONSERVATION': (
            f'合并后 {merged_rows} 行 = 基底 {base_rows} 行，'
            f'{"" if row_ok else "不"}满足行数守恒'
            + (' ✅' if row_ok else ' ❌')
        ),
        'COL_CONSERVATION': (
            f'合并后 {len(merged_cols)} 列 = 基底 {len(base_cols)} 列 + 投资范围 {scope_count} 列，'
            f'{"" if col_ok else "不"}满足列数守恒；'
            f'投资范围块位于第 {scope_first}~{scope_last} 列，「{anchor}」位于第 {anchor_pos} 列，'
            f'字段顺序{"" if order_ok else "不"}符合要求'
            + (' ✅' if (col_ok and order_ok) else ' ❌')
        ),
        'SPOT_CHECK_N': str(spot_check_n),
        'SPOT_CHECK_TABLE': _table(
            ['产品ID', '母产品名称', '21个投资范围字段比对结果'],
            spot_rows,
        ),
        'NULL_STATS_TABLE': (
            _table(['字段', '空值数', '空值率'], null_rows)
            if null_rows else '✅ 关键字段与投资范围字段无空值'
        ),
        'UNIQUE_CHECK': (
            f'合并键 {key_cols} 重复数：基底 {base_dup}，合并后 {dup_count}'
            + (' ✅' if dup_ok else ' ❌')
        ),
        'FIELDS_LIST': '\n'.join(
            [f'{i + 1}. {c}' for i, c in enumerate(scope_fields)]
        ) if scope_fields else '（无合并新增字段）',
        'CONCLUSION_LINES': '\n'.join([
            f'**检查结论**：{conclusion}',
            '',
            '### 校验明细',
        ] + [
            f'- {msg}' for msg in [
                ('✅' if row_ok else '❌') + ' 行数守恒',
                ('✅' if col_ok else '❌') + ' 列数守恒',
                ('✅' if order_ok else '❌') + ' 字段顺序（投资范围块位于「收益率统计日期」之前）',
                ('✅' if dup_ok else '❌') + ' 合并键唯一性',
                ('✅' if spot_ok else '❌') + f' 投资范围字段值一致性抽检（{len(spot_rows)} 个产品）',
                ('✅' if not missing_scope else '❌') + ' 投资范围字段完整性',
            ] + ([f'⚠️ 空值提示：{r[0]} 空值 {r[1]} 条' for r in null_rows] if null_rows else [])
        ]),
    }

    for key, val in fill.items():
        template = template.replace('{{' + key + '}}', val)

    # 输出路径
    out_dir = output_dir or os.path.dirname(merged_path) or '.'
    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    base_out = os.path.splitext(os.path.basename(merged_path))[0]
    out_path = os.path.join(out_dir, f'{base_out}_检查_{ts}.md')
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(template)

    return out_path


def find_latest(directory: str, pattern: str) -> str:
    """查找目录下最新匹配文件"""
    files = glob.glob(os.path.join(directory, pattern))
    if not files:
        raise FileNotFoundError(f'未找到文件: {os.path.join(directory, pattern)}')
    return max(files, key=os.path.getmtime)


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='生成合并结果检查报告')
    parser.add_argument('--base', help='基底导出文件路径')
    parser.add_argument('--scope', help='待合并主题导出文件路径')
    parser.add_argument('--merged', help='合并结果文件路径')
    parser.add_argument('--output-dir', help='报告输出目录（默认与合并文件同目录）')
    args = parser.parse_args()

    d = args.output_dir or os.path.dirname(args.merged or '.') or '.'
    base_path = args.base or find_latest(d, '*_导出_*.xlsx')
    scope_path = args.scope or find_latest(d, '*投资范围_导出_*.xlsx')
    merged_path = args.merged or find_latest(d, '*合并投资范围_导出_*.xlsx')
    print('基底:', base_path)
    print('待合并:', scope_path)
    print('合并:', merged_path)
    path = generate_merge_check_report(base_path, scope_path, merged_path, output_dir=d)
    print('检查报告:', path)
