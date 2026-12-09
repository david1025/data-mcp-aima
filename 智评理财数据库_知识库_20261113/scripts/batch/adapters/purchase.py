# -*- coding: utf-8 -*-
"""
purchase - _exec_purchase 业务适配器（v2.4 架构迁移）

业务适配器独立存放于 scripts/batch/adapters/（规范：任务代码分离策略）。
本模块仅包含「申赎情况」主题相关的任务执行逻辑；
与业务主题无关的通用功能（参数解析/输出路径/文件名/门禁等）统一引用 task_router 实现。

迁移说明：本文件由 task_router.py 抽取生成（2026-08-03，v2.4 架构重构），
函数体与迁移前完全一致，仅改变了物理存放位置。
"""

from typing import Dict
import os  # v1.1 修复：模块内使用 os.path 但此前未导入（申赎导出到 os.path.join 处 NameError）
import datetime  # v1.1 修复：模块内使用 datetime.now() 但此前未导入
from datetime import datetime  # v1.1 修复：模块内 datetime.now() 直接调用类方法（类名为 datetime）

from task_router import (
    TaskResult, parse_org_scope, parse_date_info, resolve_org_ids, resolve_output_dir, make_timestamp, build_export_filename, scan_excel_stats, _resolve_export_name,
)
from export_sheet_constants import MAIN_DATA_SHEET_NAME
from purchase_utils import (
    format_sales_area as _format_sales_area,
    load_area_name_map as _load_area_name_map,
)


def _exec_purchase(task: Dict, logger=None) -> TaskResult:
    """申赎情况适配器（任务 24/42/43）

    v2.1.32 重大重构：严格遵循《申赎情况导出底层逻辑.md》

    设计依据：
      - §1.1 三张表：lh_dc_wealth_affiliate_agencies / lh_dc_wealth_purchase / lh_dc_wealth_redemption
      - §2 三大场景：代销机构 / 购买相关 / 赎回相关
      - §3.1 核心原则：申赎三张表**不筛选 is_initial 和 main_flag**
      - §3.4 数据合并：用"、"（中文顿号）连接
      - §5 单位处理：金额字段"（元）"、份额字段"（份）"、频率单位转中文
      - §6 销售对象联动：customer_type + customer_remark 必须同时导出
      - §7 字段筛选：仅导出用户明确要求的字段
      - §8.1 6步多重确认：场景类型/产品维度/字段范围/销售对象联动/单位标识/数据导出
      - §10.1 R062：销售对象联动检查
    """
    import mydb_module as mm
    from confirmation_status import get_records
    db = mm.CMyDb(dbname='lh_dc_wealth_investment')
    db.connect_db()
    try:
        content = task.get('任务内容', '')
        org_name, org_type = parse_org_scope(content)
        date_info = parse_date_info(content)

        # ============================================================
        # §8.1 6 步多重确认流程：读取用户确认值
        # ============================================================
        confirmed_records = get_records()
        def _get_confirmed_value(item_name: str, default: str = '') -> str:
            """从 confirmation_status 读取用户确认的值"""
            rec = confirmed_records.get(item_name)
            if rec and rec.value:
                return rec.value
            return default

        # Step A: 申赎场景类型（代销/购买/赎回/自定义）
        scenario_value = _get_confirmed_value('申赎场景类型', '④自定义（用户自行输入）')
        if '申赎场景类型' not in confirmed_records:
            # 自动推断：包含代销/购买/赎回 关键词
            if all(kw in content for kw in ['代销', '认购', '申购', '赎回', '销售对象']):
                scenario_value = '④自定义（用户自行输入）'
            elif '代销' in content and '认购' not in content and '申购' not in content and '赎回' not in content:
                scenario_value = '①代销机构'
            elif ('认购' in content or '申购' in content or '购买' in content) and '代销' not in content and '赎回' not in content:
                scenario_value = '②购买相关'
            elif '赎回' in content and '代销' not in content and '认购' not in content:
                scenario_value = '③赎回相关'

        # 解析场景：是否需要 3 个表
        need_distributor = '代销' in scenario_value or '代销' in content or scenario_value.startswith('④')
        need_purchase = ('认购' in scenario_value or '申购' in scenario_value or '购买' in scenario_value or
                         '认购' in content or '申购' in content or '销售对象' in content or
                         scenario_value.startswith('②') or scenario_value.startswith('④'))
        need_redemption = '赎回' in scenario_value or '赎回' in content or scenario_value.startswith('③') or scenario_value.startswith('④')

        if logger:
            logger.info(f'[申赎情况] 场景类型: {scenario_value}')
            logger.info(f'  代销={need_distributor}, 购买={need_purchase}, 赎回={need_redemption}')

        # Step B: 申赎情况产品维度（母/子产品）
        product_dimension = _get_confirmed_value('申赎情况产品维度', '②子产品维度')
        if '母产品' in product_dimension:
            dimension = 'product'
        else:
            dimension = 'sub'
        if logger:
            logger.info(f'[申赎情况] 产品维度: {product_dimension}（{dimension}）')

        # Step C: 申赎字段范围
        field_range_value = _get_confirmed_value('申赎字段范围', '基础信息 21 字段 + 用户要求 5 字段')
        include_basic = '基础信息' in field_range_value or '21 字段' in field_range_value

        # Step D: 销售对象联动（§6：customer_type + customer_remark）
        customer_linkage = _get_confirmed_value('销售对象联动导出', '①导出销售对象（同时导出 customer_type 和 customer_remark）')
        need_customer_remark = '①' in customer_linkage

        # Step E: 申赎字段单位标识
        unit_label = _get_confirmed_value('申赎字段单位标识', '①默认：金额字段"（元）"，份额字段"（份）"')

        # 通用必填项
        target_date = date_info.get('date') or datetime.now().strftime('%Y-%m-%d')

        # ============================================================
        # 第 1 步：解析机构范围
        # ============================================================
        org_ids = resolve_org_ids(org_name, org_type, db=db)
        # 指定产品范围（可选）：任务级 sub_id 白名单优先于机构圈定
        from specified_product_utils import resolve_specified_scope
        _specified = resolve_specified_scope(task, db, dimension='sub')
        if _specified is not None:
            org_ids = _specified.org_ids or org_ids
        if not org_ids:
            raise ValueError(f'未找到匹配机构: {org_name or org_type}')
        sub_id_whitelist = _specified.sub_ids if _specified is not None else None

        if logger:
            logger.info(f'[申赎情况] 机构: {org_name or org_type}, 日期: {target_date}')

        # 申赎模块按产品维度查询，批量场景需先查机构下所有存续产品
        # §3.1 核心原则：申赎三张表**不筛选 is_initial 和 main_flag**
        #   旧实现错误地加了 main_flag=1 / is_initial=1 条件——违反底层逻辑
        # v2.1.32 重构：使用直接 SQL 查 sub_id 列表（不筛选 is_initial/main_flag）
        import pandas as pd
        sub_id_sql = f'''SELECT s.sub_id, s.product_id, s.product_code, s.sale_code,
                                s.is_initial, s.main_flag,
                                s.sub_product_name, s.min_holding_period
                         FROM lh_dc_wealth_sub_product s
                         WHERE s.valid = 1
                           AND (s.is_test_sub_product IS NULL OR s.is_test_sub_product = 0)
                           AND s.org_id IN ({",".join([str(o) for o in org_ids])})
                           AND s.actual_start_date <= %s
                           AND (s.actual_end_date IS NULL OR s.actual_end_date > %s)
                           AND (s.actual_raising_statement IS NULL OR s.actual_raising_statement != 5)'''
        cur = db.condb.cursor()
        cur.execute(sub_id_sql, (target_date, target_date))
        sub_product_rows = cur.fetchall()
        # v1.5.0：指定产品 sub_id 白名单（范围下沉，与存续条件独立 AND）
        if sub_id_whitelist:
            _allow = {str(s) for s in sub_id_whitelist}
            sub_product_rows = [r for r in sub_product_rows if str(r[0]) in _allow]
        if logger:
            logger.info(f'[申赎情况] §3.1 不筛选 is_initial/main_flag，存续子产品: {len(sub_product_rows)}')

        if not sub_product_rows:
            return TaskResult()

        # 提取 sub_id 列表
        all_sub_ids = [r[0] for r in sub_product_rows if r[0]]
        if not all_sub_ids:
            return TaskResult()

        # ============================================================
        # 第 2 步：基础信息字段（按 DEFAULT_BASIC_FIELDS_ORDER）
        #   母产品（机构/分类/币种等）+ 子产品（is_initial/main_flag）
        # ============================================================
        product_ids = list(set([r[1] for r in sub_product_rows if r[1]]))
        if product_ids:
            product_ids_str = ','.join(['%s'] * len(product_ids))
            # v2.1.34 修复：补全 product_id, product_name, raising_type, open_type, raising_currency, is_multi_share, actual_raising_statement
            #                 + actual_start_date（产品实际成立日期）、actual_end_date（产品实际结束日期）
            #   旧实现：只查 7 字段，遗漏了"产品实际成立日期"和"产品实际结束日期"两个关键字段
            #   新实现：扩展到 9 字段，确保基础信息完整（规范 12 基础信息 21 字段要求）
            cur.execute(f'SELECT product_id, product_name, raising_type, open_type, raising_currency, is_multi_share, actual_raising_statement, actual_start_date, actual_end_date FROM lh_dc_wealth_product WHERE product_id IN ({product_ids_str}) AND valid=1', tuple(product_ids))
            prod_map = {r[0]: r for r in cur.fetchall()}
            cur.execute(f'SELECT product_id, investment_type, lh_secondary_classification1 FROM lh_cal_wealth_classification WHERE product_id IN ({product_ids_str}) AND valid=1', tuple(product_ids))
            class_map = {r[0]: r for r in cur.fetchall()}
        else:
            prod_map, class_map = {}, {}

        org_ids_str = ','.join(['%s'] * len(org_ids))
        cur.execute(f'SELECT id, org_name, org_abbreviation, bank_classification FROM lh_dc_wealth_org WHERE id IN ({org_ids_str}) AND valid=1', tuple(org_ids))
        org_map = {r[0]: r for r in cur.fetchall()}

        # 字典翻译（一次查字典表，构造本地 dict_map）
        cur.execute("SELECT dict_type, dict_value, dict_label FROM lh_dc_wealth_constant_dict WHERE valid=1 AND dict_type IN ('raising_type','open_type','currency','actual_raising_statement','bank_classification','investment_type','customer_type')")
        DICT_MAP = {}
        for dt, dict_value, dict_label in cur.fetchall():
            DICT_MAP.setdefault(dt, {})[str(dict_value)] = dict_label

        # v2.1.33 修复：币种字典表 dict_type 正确名为 'currency'（非 'raising_currency'）；
        #   v2.1.34：兜底值按 lh_dc_wealth_constant_dict(dict_type='currency') 对齐
        LOCAL_DICT_FALLBACK = {
            'currency': {
                '1': '人民币', '2': '美元', '3': '欧元', '4': '港币',
                '5': '日元', '6': '澳元', '7': '英镑', '8': '澳门元',
                '9': '卢布', '10': '加拿大元', '11': '克朗', '12': '法郎',
                '13': '新加坡元', '14': '新西兰元',
            },
        }
        for dt, mp in LOCAL_DICT_FALLBACK.items():
            if dt not in DICT_MAP or not DICT_MAP[dt]:
                DICT_MAP[dt] = dict(mp)

        def _translate(dict_type, val):
            """字典翻译（数字 → 中文）"""
            if val is None or val == '':
                return val
            return DICT_MAP.get(dict_type, {}).get(str(val), str(val))

        # ============================================================
        # 第 3 步：批量查询 3 张申赎表
        # ============================================================
        BATCH = 2000

        # 3.1 代销机构（§9.2.3）
        dist_org_map = {}
        dist_org_id_map = {}
        if need_distributor:
            for i in range(0, len(all_sub_ids), BATCH):
                batch = all_sub_ids[i:i+BATCH]
                placeholders = ','.join(['%s'] * len(batch))
                dist_sql = f"SELECT a.sub_id, a.org_id, o.org_abbreviation FROM lh_dc_wealth_affiliate_agencies a LEFT JOIN lh_dc_wealth_org o ON a.org_id=o.id WHERE a.sub_id IN ({placeholders}) AND a.valid=1 ORDER BY a.sub_id, a.org_id"
                cur.execute(dist_sql, tuple(batch))
                for sid, org_id, org in cur.fetchall():
                    if org:
                        if sid not in dist_org_map:
                            dist_org_map[sid] = []
                        if org not in dist_org_map[sid]:
                            dist_org_map[sid].append(org)
                        if sid not in dist_org_id_map:
                            dist_org_id_map[sid] = {}
                        dist_org_id_map[sid].setdefault(org, org_id)

        # 3.2 购买相关（§9.2.4）
        pur_raw_map = {}
        if need_purchase:
            for i in range(0, len(all_sub_ids), BATCH):
                batch = all_sub_ids[i:i+BATCH]
                placeholders = ','.join(['%s'] * len(batch))
                pur_sql = f"SELECT sub_id, init_subscription_start_amount, init_subscription_inc_amount, subscription_start_amount, subscription_inc_amount, sales_area, customer_type, customer_remark, subscription_frequency, subscription_term FROM lh_dc_wealth_purchase WHERE sub_id IN ({placeholders}) AND valid=1"
                cur.execute(pur_sql, tuple(batch))
                for row in cur.fetchall():
                    sid = row[0]
                    if sid not in pur_raw_map:
                        pur_raw_map[sid] = []
                    pur_raw_map[sid].append({
                        'init_subscription_start_amount': row[1],
                        'init_subscription_inc_amount': row[2],
                        'subscription_start_amount': row[3],
                        'subscription_inc_amount': row[4],
                        'sales_area': row[5],
                        'customer_type': row[6],
                        'customer_remark': row[7],
                        'subscription_frequency': row[8],
                        'subscription_term': row[9],
                    })

        # 3.3 赎回相关（§9.2.5）
        red_raw_map = {}
        if need_redemption:
            for i in range(0, len(all_sub_ids), BATCH):
                batch = all_sub_ids[i:i+BATCH]
                placeholders = ','.join(['%s'] * len(batch))
                red_sql = f"SELECT sub_id, max_redemption_share, redemption_incremental_shares, min_redemption_share, redemption_frequency_unit, redemption_frequency_value, redemption_period_units, redemption_period, is_principal_redeemed_one_time FROM lh_dc_wealth_redemption WHERE sub_id IN ({placeholders}) AND valid=1"
                cur.execute(red_sql, tuple(batch))
                for row in cur.fetchall():
                    sid = row[0]
                    if sid not in red_raw_map:
                        red_raw_map[sid] = []
                    red_raw_map[sid].append({
                        'max_redemption_share': row[1],
                        'redemption_incremental_shares': row[2],
                        'min_redemption_share': row[3],
                        'redemption_frequency_unit': row[4],
                        'redemption_frequency_value': row[5],
                        'redemption_period_units': row[6],
                        'redemption_period': row[7],
                        'is_principal_redeemed_one_time': row[8],
                    })

        if logger:
            logger.info(f'[申赎情况] 批量查询完成：代销 {len(dist_org_map)}, 购买 {len(pur_raw_map)}, 赎回 {len(red_raw_map)}')

        # ============================================================
        # ============================================================
        # 第 4 步：合并（§3.4 用"、"连接 + v2.1.33 main_flag 倒序）
        # ============================================================
        # v2.1.33 重要修复：申赎三张表**不按 sub_id 去重**（§3.1 核心原则）
        #   多个 sub_id（同 product_code + sale_code，对应 main_flag=0/1 多份额）的销售字段需拼接
        #   旧实现：每个 sub_id 独立一行 → 同一 (product_code, sale_code) 出现 2+ 行 → 唯一性检查失败
        #   新实现：先按 main_flag 倒序（main_flag=1 在前），保留第一条作为基础信息，
        #          销售字段（代销/购买/赎回）从所有 sub_id 收集后再去重拼接
        def _merge_values(values):
            """§3.4 合并：用"、"（中文顿号）连接——拼接所有原始值后再去重"""
            seen = []
            for v in values:
                if v is not None and str(v).strip() and str(v) not in seen:
                    seen.append(str(v))
            return '、'.join(seen) if seen else ''

        # 4.1 收集所有 (product_code, sale_code) 分组
        from collections import defaultdict
        groups = defaultdict(list)
        for r in sub_product_rows:
            sub_id, product_id, product_code, sale_code, is_initial, main_flag, sub_product_name, min_holding_period = r
            if not sub_id:
                continue
            key = (product_code, sale_code)
            groups[key].append(r)

        if logger:
            logger.info(f'[申赎情况] §3.4 分组：{len(groups)} 个 (product_code, sale_code) 组合（含 {len(sub_product_rows)} 个 sub_id）')

        # §5.4 销售区域中文化（唯一共享实现：purchase_utils.format_sales_area）
        area_map = _load_area_name_map(db, logger)

        def _convert_sales_area(raw_value):
            """§5.4 销售区域编码转中文（唯一共享实现，2026-09-10 统一口径）"""
            return _format_sales_area(raw_value, area_map)

        merged_records = []
        for (product_code, sale_code), rows in groups.items():
            # 4.2 排序：按 main_flag 倒序（main_flag=1 在前 → "是"优先）
            #         is_initial 也倒序（is_initial=1 在前 → "是"优先）
            rows_sorted = sorted(rows, key=lambda r: (r[5] or 0, r[4] or 0), reverse=True)
            # 取第一条作为基础信息（main_flag=1 + is_initial=1 优先）
            base_r = rows_sorted[0]
            sub_id_main, product_id, _, _, is_initial, main_flag, sub_product_name, min_holding_period = base_r

            prod = prod_map.get(product_id, ())
            cls = class_map.get(product_id, ())
            org_id = org_ids[0] if org_ids else None
            org = org_map.get(org_id, ())

            # v2.1.35 修复：规范34 日期字段保持 date 对象
            import datetime as _dt
            _actual_start = prod[7] if len(prod) > 7 and prod[7] else None
            _actual_end = prod[8] if len(prod) > 8 and prod[8] else None
            if _actual_start and isinstance(_actual_start, _dt.datetime):
                _actual_start = _actual_start.date()
            if _actual_end and isinstance(_actual_end, _dt.datetime):
                _actual_end = _actual_end.date()

            rec = {
                '产品ID': product_id or '',
                '子产品ID': sub_id_main,  # 主份额的 sub_id（main_flag=1）
                '登记编码': product_code or '',
                '发行机构销售代码': sale_code or '',
                '母产品名称': prod[1] if len(prod) > 1 else '',
                '子产品名称': sub_product_name or (prod[1] if len(prod) > 1 else ''),
                '发行机构类型': _translate('bank_classification', org[3] if len(org) > 3 else None),
                '发行机构': org[1] if len(org) > 1 else (org[2] if len(org) > 2 else ''),
                '募集方式': _translate('raising_type', prod[2] if len(prod) > 2 else None),
                # v2.1.35 修复：规范34 日期保持 date 对象
                '产品实际成立日期': _actual_start if _actual_start else None,
                '产品实际结束日期': _actual_end if _actual_end else None,
                '实际募集情况说明': _translate('actual_raising_statement', prod[6] if len(prod) > 6 else None),
                '风险等级': '',
                '投资性质': _translate('investment_type', cls[1] if len(cls) > 1 else None),
                '投资性质二级': cls[2] if len(cls) > 2 else '',
                '开放类型': _translate('open_type', prod[3] if len(prod) > 3 else None),
                '募集币种': _translate('currency', prod[4] if len(prod) > 4 else None),
                # v2.1.35 修复：从 lh_dc_wealth_sub_product.min_holding_period 取值
                '最短持有期限（天）': int(min_holding_period) if min_holding_period is not None else '',
                '是否初始份额': '是' if is_initial == 1 else '否',
                '是否多份额': '是' if (len(prod) > 5 and prod[5] == 1) else '否',
                '子产品主标识': '是' if main_flag == 1 else '否',
            }

            # 4.3 销售字段：从所有 sub_id 收集原始值再拼接
            #   关键：不要预先去重，先把同 (product_code, sale_code) 下所有 sub_id 的值都收集起来
            #   这样多份额的代销机构/认购起点/申购起点等都能被保留
            all_sub_ids_in_group = [r[0] for r in rows]

            # 代销机构（合并所有 sub_id 的代销机构）
            if need_distributor:
                all_orgs = []
                for sid in all_sub_ids_in_group:
                    all_orgs.extend(dist_org_map.get(sid, []))
                rec['代销机构'] = _merge_values(all_orgs)

            # 购买字段（合并所有 sub_id 的购买信息）
            if need_purchase:
                all_init_sub = []
                all_sub_start = []
                all_cust_types = []
                all_cust_remarks = []
                for sid in all_sub_ids_in_group:
                    for pr in pur_raw_map.get(sid, []):
                        if pr['init_subscription_start_amount'] is not None:
                            all_init_sub.append(pr['init_subscription_start_amount'])
                        if pr['subscription_start_amount'] is not None:
                            all_sub_start.append(pr['subscription_start_amount'])
                        if pr['customer_type'] is not None:
                            all_cust_types.append(pr['customer_type'])
                        if pr['customer_remark']:
                            all_cust_remarks.append(pr['customer_remark'])
                rec['认购起点（元）'] = _merge_values([str(v) for v in all_init_sub])
                rec['申购起点（元）'] = _merge_values([str(v) for v in all_sub_start])
                # v2.1.35 新增：§5.4 销售区域编码转中文（用 lh_wealth_area 表）
                all_area_codes = set()
                for sid in all_sub_ids_in_group:
                    for pr in pur_raw_map.get(sid, []):
                        sa = pr.get('sales_area')
                        if sa:
                            for code in str(sa).split(','):
                                code = code.strip()
                                if code:
                                    all_area_codes.add(code)
                if all_area_codes:
                    combined_area = ','.join(sorted(all_area_codes))
                    rec['销售区域'] = _convert_sales_area(combined_area)
                else:
                    rec['销售区域'] = ''
                # §6 销售对象联动：customer_type 翻译 + customer_remark 拼接
                #   销售对象：取所有非空 customer_type 的翻译去重
                cust_translated = []
                for ct in all_cust_types:
                    t = _translate('customer_type', ct)
                    if t and t not in cust_translated:
                        cust_translated.append(t)
                rec['销售对象'] = _merge_values(cust_translated)
                if need_customer_remark:
                    rec['销售对象备注'] = _merge_values(all_cust_remarks)

            # 赎回字段（合并所有 sub_id 的赎回信息）
            if need_redemption:
                all_min_red = []
                for sid in all_sub_ids_in_group:
                    for rr in red_raw_map.get(sid, []):
                        if rr['min_redemption_share'] is not None:
                            all_min_red.append(rr['min_redemption_share'])
                rec['最低赎回份额（份）'] = _merge_values([str(v) for v in all_min_red])

            merged_records.append(rec)

        # ============================================================
        # 4.3.1 母产品维度：代销机构按 product_code 汇总全部有效份额（规范 40）
        #   子产品维度：代销机构 = 该 (product_code, sale_code) 下所有 sub_id 去重合并；
        #   母产品维度：必须汇总该登记编码下全部 valid=1 份额（含副份额）的代销机构，
        #              去重后按机构ID升序、顿号连接为单值——只取代表份额会漏掉
        #              仅在副份额上架的销售渠道。
        # ============================================================
        if dimension == 'product' and need_distributor and merged_records:
            try:
                from purchase_utils import merge_distributor_by_dimension
                _dist_records = []
                for _r in sub_product_rows:
                    _sid, _pc, _sc = _r[0], _r[2], _r[3]
                    for _org in dist_org_map.get(_sid, []):
                        _dist_records.append({
                            'sub_id': _sid,
                            'product_code': _pc,
                            'sale_code': _sc,
                            'org_id': dist_org_id_map.get(_sid, {}).get(_org),
                            'org_abbreviation': _org,
                        })
                _mother_dist = merge_distributor_by_dimension(_dist_records, 'product')
                for _rec in merged_records:
                    _pk = _rec.get('登记编码')
                    if _pk in _mother_dist:
                        _rec['代销机构'] = _mother_dist[_pk]
                if logger:
                    logger.info(f'[申赎情况] 母产品维度代销机构按 product_code 汇总：'
                                f'{len(_mother_dist)} 个母产品')
            except Exception as e:
                if logger:
                    logger.warn(f'  [申赎情况] 母产品维度代销机构汇总跳过: {e}')

        # ============================================================
        # 4.4 母产品维度：销售对象按用户确认口径聚合（规范 40.5）
        #   子产品维度：销售对象 = 该子产品下所有 sub_id 去重合并（上面按组已实现）；
        #   母产品维度：销售对象 = 用户确认口径（①初始份额 / ②全部子产品全 sub_id 合并），
        #              此处对同一登记编码的行回填为母产品口径值（仅改该列，不改变行粒度）。
        # ============================================================
        if dimension == 'product' and need_purchase and merged_records:
            try:
                from purchase_utils import (
                    merge_sales_object_by_dimension,
                    parse_sales_object_mother_caliber,
                    SALES_OBJECT_MOTHER_MERGE_ALL,
                )
                _caliber = SALES_OBJECT_MOTHER_MERGE_ALL
                _raw_caliber = _get_confirmed_value('母产品维度销售对象口径', '')
                if _raw_caliber:
                    try:
                        _caliber = parse_sales_object_mother_caliber(_raw_caliber)
                    except ValueError:
                        _caliber = SALES_OBJECT_MOTHER_MERGE_ALL
                _merge_records = []
                for _r in sub_product_rows:
                    _sid, _pc, _sc, _isinit, _mainf = _r[0], _r[2], _r[3], _r[4], _r[5]
                    for _pr in pur_raw_map.get(_sid, []):
                        _ct = _pr.get('customer_type')
                        _merge_records.append({
                            'sub_id': _sid,
                            'product_code': _pc,
                            'sale_code': _sc,
                            'is_initial': _isinit,
                            'main_flag': _mainf,
                            'value': _translate('customer_type', _ct) if _ct is not None else None,
                        })
                _mother_sales = merge_sales_object_by_dimension(
                    _merge_records, 'product', mother_caliber=_caliber)
                for _rec in merged_records:
                    _pk = _rec.get('登记编码')
                    if _pk in _mother_sales:
                        _rec['销售对象'] = _mother_sales[_pk]
                if logger:
                    logger.info(f'[申赎情况] 母产品维度销售对象口径={_caliber}，'
                                f'回填 {len(_mother_sales)} 个母产品')
            except Exception as e:
                if logger:
                    logger.warn(f'  [申赎情况] 母产品维度销售对象聚合跳过: {e}')

        if not merged_records:
            return TaskResult()

        # ============================================================
        # 第 5 步：排序 + 写 Excel
        # ============================================================
        df = pd.DataFrame(merged_records)
        # 排序：登记编码+销售代码升序（基础排序 Group A 默认）
        df = df.sort_values(by=['登记编码', '发行机构销售代码'], kind='mergesort').reset_index(drop=True)

        output_dir = resolve_output_dir(task.get('导出文件路径', ''), task)
        timestamp = make_timestamp()
        export_filename = build_export_filename(task, timestamp)
        export_path = os.path.join(output_dir, export_filename)

        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        wb = Workbook()
        ws = wb.active
        ws.title = MAIN_DATA_SHEET_NAME
        ws['A1'] = f'生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'
        # v2.1.35 新增：识别日期列（规范34）
        date_col_indices = set()
        for j, col in enumerate(df.columns, start=1):
            cell = ws.cell(row=3, column=j, value=col)
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='4472C4')
            if '日期' in col:
                date_col_indices.add(j)
        for i, row in enumerate(df.itertuples(index=False), start=4):
            for j, val in enumerate(row, start=1):
                cell = ws.cell(row=i, column=j, value=val)
                # v2.1.35 规范34：日期列设置 YYYY-MM-DD 格式
                if j in date_col_indices and val is not None and not (isinstance(val, str) and not val):
                    cell.number_format = 'YYYY-MM-DD'
        # v2.1.33 修复：设置 workbook.properties.title 元数据，让检查器自动识别 header_row
        #   旧版本：检查器读"申赎情况" sheet 用 header=0 → 把"生成时间"行当表头 → Unnamed 列
        #   新版本：导出端写 metadata，检查端读 metadata → 自动用 header=3（跳过"生成时间"+空行）
        wb.properties.title = 'header_row=3;protocol_version=v2.1.33;generated_at=' + datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        # 法律声明（规范 R）：所有导出文件第一个 sheet 为法律声明页
        from disclaimer_sheet import add_disclaimer_sheet
        add_disclaimer_sheet(wb)
        wb.save(export_path)

        if logger:
            logger.info(f'[申赎情况] 导出 Excel: {export_path}，{len(df)} 行 × {len(df.columns)} 列')

        # ============================================================
        # 第 6 步：生成检查报告
        # ============================================================
        row_count, sheet_count = scan_excel_stats(export_path)
        check_file = None
        if os.path.exists(export_path):
            try:
                from data_check_analyzer import run_data_check
                export_name = _resolve_export_name(task)
                check_report = run_data_check(
                    data_file_path=export_path,
                    sheet_name=MAIN_DATA_SHEET_NAME,
                    mode='auto',
                    output_dir=output_dir,
                    report_filename_base=f'{export_name}_检查',
                    appendix_filename_base=f'{export_name}_检查附表',
                    timestamp=timestamp,
                )
                check_file = check_report.report_path if check_report else None
            except Exception as e:
                if logger:
                    logger.warn(f'  [申赎情况] 检查报告生成失败: {e}')

        # ============================================================
        # 第 7 步：生成导出概览（规范 33）
        # v2.1.34 修复：申赎情况 _exec_purchase 原本**没有生成概览**——
        #   导致输出目录缺少 _概览.md 文件
        #   修复：调用 generate_and_save_overview() 自动生成（与到期表现/规模数据等适配器一致）
        # ============================================================
        overview_md = None
        if os.path.exists(export_path):
            try:
                from openpyxl import load_workbook
                from export_overview import generate_and_save_overview
                from confirmation_status import get_records
                df_for_overview = pd.read_excel(export_path, sheet_name=MAIN_DATA_SHEET_NAME, header=2)
                _recs = get_records()
                _config = {
                    'product_dimension': dimension,
                    'target_date': target_date,
                    'survival_type': 'point',
                    'date_method': 'exact_date',
                    'survival_date_range': [target_date, target_date],
                    'org_scope': org_name or org_type or '所有发行机构',
                    'issuer_types': [org_type] if org_type else None,
                    'issuers': [org_name] if org_name else None,
                    'lookback_start_date': '2019-01-01',
                }
                _confirmation_log = []
                for _k, _r in _recs.items():
                    _confirmation_log.append({
                        'name': _k,
                        'value': str(_r.value) if _r.value else '',
                        'source': _r.source or 'user',
                    })
                wb = load_workbook(export_path)
                overview, _md_path = generate_and_save_overview(
                    config=_config,
                    df_summary=df_for_overview,
                    output_path=export_path,
                    wb=wb,
                    user_requirement={
                        '项目名称': task.get('任务主题', ''),
                        '任务分类': task.get('任务分类', '申赎情况'),
                        '任务内容': task.get('任务内容', ''),
                        '提交时间': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        '提交方式': '批量任务表',
                    },
                    confirmation_log=_confirmation_log,
                    task=task,
                )
                # 法律声明（规范 R）：概览会插到第 0 位，需将声明页重新置顶
                from disclaimer_sheet import add_disclaimer_sheet
                add_disclaimer_sheet(wb)
                wb.save(export_path)
                if _md_path and os.path.exists(_md_path):
                    overview_md = _md_path
                    if logger:
                        logger.info(f'  [申赎情况] 概览生成: {_md_path}')
            except Exception as e:
                if logger:
                    logger.warn(f'  [申赎情况] 概览生成失败: {e}')

        return TaskResult(
            export_file=export_path,
            check_file=check_file,
            product_count=len(df),
            row_count=row_count,
            sheet_count=sheet_count,
            overview_md=overview_md,
        )
    finally:
        try:
            db.condb.close()
        except Exception:
            pass
