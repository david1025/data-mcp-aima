#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
report_generator - 单产品评价报告 - CLI 主入口（本地端到端）
version: v1.0

用法:
  python scripts/report_generator.py --query "<发行机构销售代码/子产品名称/产品名称/登记编码>"
  python scripts/report_generator.py --query "<产品>" --no-pdf
  python scripts/report_generator.py --query "<产品>" --out 7、评价报告导出

流程: 产品解析 → 基础信息 → ES 评价 → 份额净值/测算规模 → 组装 8 章 → 校验 → 渲染 HTML(+PDF)
产出: <产品>/<产品>_评价报告.html / .pdf / .json / 设计对接说明.md
"""

__version__ = '1.0.0'

import os
import sys
import argparse
import datetime
import importlib.util

# 统一路径引导
try:
    import kb_path  # noqa: F401
except ImportError:
    _KB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kb_path.py')
    if os.path.exists(_KB):
        import importlib.util
        _spec = importlib.util.spec_from_file_location('kb_path', _KB)
        if _spec and _spec.loader:
            _mod = importlib.util.module_from_spec(_spec)
            sys.modules.setdefault('kb_path', _mod)
            _spec.loader.exec_module(_mod)

from report_product_resolver import resolve_product
from report_es_fetcher import fetch_es_evaluation
from report_nav_fetcher import fetch_share_nav_history, fetch_latest_scale
from report_content_builder import build_report_content
from report_json_schema import validate_report_content
from report_html_renderer import render_to_file, generate_design_spec, dump_content_json


def _default_out_dir():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '7、评价报告导出')


def _today():
    return datetime.date.today().strftime('%Y-%m-%d')


def _sanitize(name):
    if not name:
        return '未命名产品'
    return str(name).replace('\\', '_').replace('/', '_').replace(':', '_').replace('*', '_')\
        .replace('?', '_').replace('"', '_').replace('<', '_').replace('>', '_').replace('|', '_')


def _connect_mysql(logger=None):
    import mydb_module as mm
    db = mm.CMyDb(dbname='lh_dc_wealth_investment')
    db.connect_db()
    return db


def _fetch_base_info(db, sub_id, org_id, logger=None):
    from query_engine import mysql_query_basic_info
    from daily_evaluation_fields import MYSQL_BASIC_FIELDS
    fields = [c for c in MYSQL_BASIC_FIELDS if c not in ('产品ID', '子产品ID')]
    df = mysql_query_basic_info(
        db, [org_id], _today(),
        fields_cn=fields,
        survival_type='no_filter',
        product_dimension='sub',
        target_sub_ids=[sub_id],
        enable_dedupe=False,
        logger=logger,
    )
    if df is None or df.empty:
        raise RuntimeError(f'未取到基础信息（sub_id={sub_id}，org_id={org_id}）')
    row = df.iloc[0]
    return row.to_dict()


def _convert_pdf(html_path, pdf_path, logger=None):
    """HTML → PDF（保图表）。优先无头浏览器，其次 md2html_pdf，失败返回 False。"""
    # 方式1：playwright
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto('file:///' + os.path.abspath(html_path).replace('\\', '/'))
            page.pdf(path=pdf_path, format='A4', print_background=True)
            browser.close()
        return True
    except Exception as e:
        if logger:
            logger.warn(f'[评价报告] playwright PDF 失败: {e}')

    # 方式2：仓库 md2html_pdf（尽力）
    try:
        mcp_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'MCP介绍')
        _md2html_pdf_file = os.path.join(mcp_dir, 'md2html_pdf.py')
        _md2html_pdf_spec = importlib.util.spec_from_file_location('md2html_pdf', _md2html_pdf_file)
        if _md2html_pdf_spec is None or _md2html_pdf_spec.loader is None:
            raise ImportError(f'无法加载 md2html_pdf: {_md2html_pdf_file}')
        md2html_pdf = importlib.util.module_from_spec(_md2html_pdf_spec)
        sys.modules.setdefault('md2html_pdf', md2html_pdf)
        _md2html_pdf_spec.loader.exec_module(md2html_pdf)
        # md2html_pdf 具体入口未知，这里尽力调用其默认转换
        result = md2html_pdf.md_to_pdf(html_path, pdf_path)
        if result is not False:
            return True
    except Exception as e:
        if logger:
            logger.warn(f'[评价报告] md2html_pdf 失败: {e}')
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(description='智评·单产品深度评价报告（本地端到端）')
    parser.add_argument('--query', required=True, help='发行机构销售代码/子产品名称/产品名称/登记编码')
    parser.add_argument('--out', default=None, help='输出目录（默认 7、评价报告导出）')
    parser.add_argument('--no-pdf', action='store_true', help='跳过 PDF 输出')
    parser.add_argument('--log-level', default='INFO')
    args = parser.parse_args(argv)

    out_dir = args.out or _default_out_dir()
    os.makedirs(out_dir, exist_ok=True)

    print(f'[评价报告] 开始处理: {args.query}')

    db = _connect_mysql()
    try:
        # 1. 产品解析
        product = resolve_product(db, args.query)
        sub_id = product['sub_id']
        product_id = product['product_id']
        org_id = product['org_id']
        product_code = product['product_code']
        print(f"[评价报告] 已解析份额: sub_id={sub_id}, 登记编码={product_code}, "
              f"销售代码={product['inst_sales_code']}")
        print(f"[评价报告] 匹配说明: {product.get('match_note')}")

        # 2. 基础信息（中文列）
        base_info = _fetch_base_info(db, sub_id, org_id)
        establish_date = base_info.get('产品实际成立日期')
        if establish_date is not None:
            establish_date = str(establish_date)[:10]

        # 3. ES 评价（按 sub_id + product_id 回退）
        es_record = fetch_es_evaluation(sub_id, product_id)

        # 4. 份额净值 + 测算规模
        nav = fetch_share_nav_history(db, sub_id, date_start=establish_date)
        scale = fetch_latest_scale(db, sub_id)

        # 5. 组装内容
        content = build_report_content(product, base_info, es_record, nav, scale)

        # 6. 校验（有错则告警但不阻断）
        errors = validate_report_content(content)
        for e in errors:
            print(f'[校验] {e}')

        # 7. 落盘
        prod_dir_name = f'{_sanitize(content["meta"]["product_name"])}_{_sanitize(product_code)}'
        prod_out = os.path.join(out_dir, prod_dir_name)
        os.makedirs(prod_out, exist_ok=True)

        base_name = f'{_sanitize(content["meta"]["product_name"])}_{product_code}'
        html_path = os.path.join(prod_out, f'{base_name}_评价报告.html')
        json_path = os.path.join(prod_out, f'{base_name}_评价内容.json')
        spec_path = os.path.join(prod_out, '设计对接说明.md')

        render_to_file(content, html_path)
        dump_content_json(content, json_path)
        with open(spec_path, 'w', encoding='utf-8') as f:
            f.write(generate_design_spec(content))

        pdf_path = None
        if not args.no_pdf:
            pdf_path = os.path.join(prod_out, f'{base_name}_评价报告.pdf')
            ok = _convert_pdf(html_path, pdf_path)
            if not ok:
                print('[评价报告] PDF 转换不可用，仅交付 HTML（可稍后补 PDF）')
                pdf_path = None

        print('\n[评价报告] 产出：')
        print(f'  HTML: {html_path}')
        if pdf_path:
            print(f'  PDF:  {pdf_path}')
        print(f'  JSON: {json_path}')
        print(f'  设计: {spec_path}')
        return 0
    finally:
        try:
            db.condb.close()
            db.condb = None
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
