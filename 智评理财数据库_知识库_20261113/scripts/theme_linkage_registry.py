#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
theme_linkage_registry - 业务主题联动注册表（v2.1.5 新增）

版本: v1.4.4
创建日期: 2026-07-25
最后更新: 2026-11-13（补登「胜率计算确认项」主题的确认函数映射与 R112/R113/R114 三条检查规则；
此前 2026-11-09 主题新增时仅登记 R110/R111，且确认函数映射缺失，导致契约测试红）

本模块是用户确认模块和检查报告模块与业务主题的**联动注册表**，
用于：
  1. 明确每个业务主题关联的所有用户确认函数
  2. 明确每个业务主题关联的所有检查规则
  3. 明确每个用户确认函数适用于哪些主题
  4. 明确每个检查规则适用于哪些主题
  5. 提供联动覆盖度查询和验证接口

联动关系设计原则：
  - 一个确认函数可以属于多个主题（如 confirm_sort_order）
  - 一个检查规则可以属于多个主题（如 R006 属于通用和基础信息）
  - 通用规则/函数不属于任何特定主题但可被任意主题调用
"""

from typing import Dict, List, Set, Optional


# ============================================================
# 主题 -> 用户确认函数 映射（v2.1.5 全量版）
# ============================================================

THEME_TO_CONFIRM_FUNCS: Dict[str, List[str]] = {
    '通用确认项': [
        'confirm_before_export',
        '_confirm_product_dimension',
        '_confirm_data_fields',
        '_final_confirm',
        'confirm_export_name_and_paths',
        'confirm_export_name_and_paths_maturity',
        'confirm_sort_order',  # 通用排序确认
    ],
    '基础信息确认项': [
        '_confirm_survival_type',
        '_confirm_survival_concept',
        '_confirm_org_scope',
    ],
    '指标日期确认项': [
        '_confirm_target_date',
        '_confirm_lookback_range',
        'confirm_date_method_for_range',
        'confirm_scale_lookback_range',  # 共享
        'confirm_packing_price_export',  # 可选派生字段：是否导出打包价（规范 40.9）
    ],
    '底层资产确认项': [
        'confirm_asset_scope',
        'confirm_asset_export_type',
        'confirm_asset_invest_type',
        'confirm_asset_both_types',
        'resolve_asset_tables',
        'get_asset_default_config',
        'validate_asset_date_not_future',
    ],
    '到期产品确认项': [
        'confirm_maturity_condition',
        'confirm_maturity_yield_method',
        'confirm_export_name_and_paths_maturity',
        'confirm_sort_order_maturity',
        'get_maturity_default_config',
    ],
    '到期表现确认项': [
        'confirm_maturity_meaning',
        'confirm_payment_yield_types',
        'confirm_benchmark_dimensions',
        'confirm_uniqueness_keys',
        'validate_yield_benchmark_match',
        'get_maturity_performance_default_config',
    ],
    '发行信息确认项': [
        'confirm_issue_type',
        'confirm_issue_standard',
        'get_issue_default_config',
    ],
    '成立信息确认项': [
        'confirm_establish_type',
        'confirm_establish_standard',
        'get_establish_default_config',
    ],
    '成立情况确认项': [
        'confirm_establish_situation_type',
        'confirm_establish_situation_standard',
        'validate_raising_statement_not_5',
        'convert_raising_amount_to_wan',
        'get_establish_situation_default_config',
    ],
    '固定费率信息确认项': [
        'confirm_fee_type',
        'confirm_fee_time_range',
        'confirm_fee_product_dimension',
        'confirm_fee_adjustment_display',
        'confirm_fee_data_table',
        'confirm_packing_price_export',  # 可选派生字段：是否导出打包价（规范 40.9）
        'calc_adjustment_value',
        'get_fixed_fee_default_config',
    ],
    '浮动费率信息确认项': [
        'confirm_floating_fee_type',
        'confirm_floating_fee_time_range',
        'confirm_floating_fee_product_dimension',
        'confirm_floating_fee_adjustment_display',
        'confirm_floating_fee_optional_fields',  # 可选字段：费率上限/收取后收益率下限/备注（默认不导出）
        'confirm_floating_fee_benchmark_sync',   # 是否同步导出产品级业绩比较基准（默认不导出）
        'calc_adjustment_value',
        'get_floating_fee_default_config',
    ],
    '存续规模确认项': [
        'confirm_balance_dimension',
        'confirm_balance_caliber',
        'confirm_balance_stats_mode',
        'confirm_balance_trace_range',
        'get_balance_table_and_source_filter',
        'get_balance_source_dict',
        'convert_balance_to_wan',
        'get_balance_default_config',
    ],
    '货架数据确认项': [
        'confirm_shelf_scope',
        'confirm_org_shelf_path',
        'confirm_shelf_label_range',
        'confirm_shelf_spider_order',
        'confirm_shelf_sort_order',
        'get_shelf_default_config',
    ],
    '现金管理确认项': [
        'confirm_yield_7d_source',
        'confirm_yield_algorithm',
        'get_cash_mgmt_default_config',
    ],
    '规模确认项': [
        'confirm_scale_dimension_and_caliber',
        'confirm_scale_lookback_range',
        'get_cash_mgmt_default_config',  # 共享
    ],
    '代销机构确认项': [
        'confirm_distributor_display',
        'confirm_on_shelf_source',   # K2 在架证据来源（代销表/货架表/其他，强制确认）
    ],
    '在架口径确认项': [
        # K2（2026-09-10）：统一"在架"证据来源判定，杜绝静默假定用代销表 or 货架表。
        # 与 purchase_utils.require_on_shelf_source 的 source='user' 门禁配套。
        'confirm_on_shelf_source',
    ],
    '费率数据确认项': [
        'confirm_fee_fields',
    ],
    '收益率算法确认项': [
        'confirm_yield_algorithm',
        'confirm_maturity_yield_method',  # 共享
    ],
    '有效性字段确认项': [
        'confirm_valid_field',
    ],
    '格式与字段顺序确认项': [
        'confirm_date_format',
        'confirm_field_order',
    ],
    '历史样例确认项': [
        'confirm_history_sample',
    ],
    '检查结果确认项': [
        'confirm_check_result_dir',
        'confirm_medium_anomaly_acceptable',
        'confirm_re_export_on_error',
    ],
    '需求澄清确认项': [
        'confirm_requirement_clarification',
    ],
    '申赎情况确认项': [
        'confirm_purchase_scenario',
        'confirm_purchase_dimension',
        'confirm_purchase_fields',
        'confirm_customer_type_linked',
        'confirm_sales_object_mother_caliber',  # 规范 40.5：母产品维度销售对象口径
        'confirm_purchase_unit_format',
    ],
    '净值计算指标确认项': [
        'confirm_nci_yield_caliber',
        'confirm_nci_metric_scope',
        'confirm_nci_stats_mode',
        'confirm_nci_trace_range',
        'confirm_nci_intersect_mode',
        'confirm_nci_benchmark',
        'confirm_product_level_benchmark_export',  # v1.4 新增：产品级业绩比较基准导出确认
    ],
    '投资范围确认项': [
        'confirm_investment_scope_fields',
        'confirm_investment_scope_product_dimension',
        'get_investment_scope_default_config',
    ],
    '多统计日期确认项': [
        'confirm_theme_field_order',  # 字段顺序方案确认（单Sheet横向模式必填）
    ],
    '净值数据确认项': [
        'confirm_uniqueness_keys',            # §15.1 唯一性产品维度联动
        'confirm_uniqueness_field_combo',     # §15.2 唯一性复合维度联动（含日期类型）
    ],
    '样本口径确认项': [
        'confirm_nav_freshness',              # K6 净值新鲜度口径（任务级，默认不启用）
    ],
    '每日评价结果专项': [
        # 每日评价结果确认项（评分结果范围/评分组合/业务小类/业务大类）由
        # export_daily_evaluation.py CLI 参数（--score-pair/--sub-category）驱动，
        # 无独立 confirm_* 函数；"评价规则和字段映射"类需求澄清走通用
        # confirm_requirement_clarification；对应检查规则见 THEME_TO_CHECK_RULES。
        'confirm_requirement_clarification',
    ],
    '非标资产确认项': [
        # 非标资产主题确认项（非标资产导出类型/产品维度/统计日期/变动起止日期）由
        # batch/adapters/non_standard_asset.py 经 _read_confirmed 读取确认记录驱动；
        # "固收/非标口径消歧""非标资产增减口径确认"走通用 confirm_requirement_clarification；
        # 对应检查规则（R_NON_001~008）见 THEME_TO_CHECK_RULES。
        'confirm_requirement_clarification',
    ],
    '逐日序列确认项': [
        # 逐日序列（逐日宽表）展示主题确认项（2026-09-17 新增，任务分类「逐日序列展示」）：
        #   日期范围与粒度 / 空值填充规则 / 成立日截断基准 / 历史前值回溯范围，
        # 与 scripts/daily_series_export_utils.py（GRANULARITIES / FILL_MODES /
        # CUTOFF_BY_DIMENSION / TRACE_MODES）同源。
        'confirm_daily_series_granularity',
        'confirm_daily_series_fill_mode',
        'confirm_daily_series_cutoff_basis',
        'confirm_daily_series_trace_scope',
    ],
    '指定产品导出确认项': [
        # 指定产品导出主题确认项（2026-09-24 新增，任务分类「指定产品导出」）：
        #   输出产品维度（无默认，强制） / 产品清单文件确认，
        # 与 scripts/specified_product_utils.py 同源。
        'confirm_specified_product_dimension',
    ],
    '产品机构确认项': [
        # 产品机构主题确认项（2026-11-02 新增，任务分类「产品机构」）：
        #   机构关系口径（发行/代销/托管/组合） /
        #   发行主体口径（银行历史 vs 理财子公司） /
        #   多机构展示方式（合并单元格 / 按代销机构逐行展开），
        #   与 scripts/product_org_scope_utils.py / product_org_utils.py 同源。
        'confirm_product_org_relation',
        'confirm_product_org_issuer_scope',
        'confirm_product_org_display',
    ],
    '胜率计算确认项': [
        # 胜率计算主题确认项（2026-11-09 新增，任务分类「胜率计算」）：
        #   口径 / 比较对象 / 比较方式 / 统计周期 / 持有天数 / 基准缺失处理 /
        #   自定义阈值 / 导出布局，由 confirmation_checklist._ITEMS 直接驱动
        #   （8 项，其中 4 项为条件项），无独立 confirm_* 函数；
        #   需求澄清类走通用 confirm_requirement_clarification，
        #   与 每日评价结果专项 / 非标资产确认项 同构。
        'confirm_requirement_clarification',
    ],
}


# ============================================================
# 主题 -> 检查规则 映射（v2.1.5 全量版，含共享规则）
# ============================================================

THEME_TO_CHECK_RULES: Dict[str, List[str]] = {
    '通用确认项': [
        'R001',   # 最短持有期限正整数（通用）
        'R003',   # 布尔值格式
        'R004',   # 日期格式
        'R005',   # 字典字段中文化
        'R006',   # 默认字段完整性
        'R007',   # 主键非空
        'R008',   # 字段名中文化
        'R012',   # 唯一性检查
        'R016',   # 维度合规性
        'R019',   # 数值类型
        'R020',   # 统计日期字段展示
        'R022',   # 导出前排序验证
        'R024',   # 开放类型联动验证
        'R028',   # 兑付到期日一致性
        'R029',   # 发行日期合理性
        'R036',   # 必填字段完整性
    ],
    '基础信息确认项': [
        'R005',   # 字典中文化（机构）
        'R006',   # 默认字段完整性
        'R008',   # 字段名中文化
        'R012',   # 唯一性
        'R013',   # 发行机构合规性
        'R015',   # 存续状态合规性
        'R036',   # 必填字段
        'R078',   # 初始份额必须为主份额校验（v2026-09-04）
        'R079',   # 母产品维度代表性子产品初始份额检查（规范 47，2026-09-09 新增）
        'R092',   # 新增份额成立日期一致性检查（子<母 属底层数据错误；日期缺失属底层数据问题，2026-09-14 新增）
        'R093',   # 最短持有期限为1天须为活期类检查（=1 但开放类型非活期型 → 需核对底层数据，2026-09-15 新增）
        'R094',   # 新增份额与初始份额互斥检查（不得同时为「是」，2026-09-15 新增）
        'R088',   # 净值日期与到期日一致性检查（K8/规范 40.7，2026-09-10 新增）
    ],
    '指标日期确认项': [
        'R004',   # 日期格式
        'R006',   # 默认字段完整性
        'R010',   # ES单位归一化
        'R011',   # 收益率合理范围
        'R012',   # 唯一性（统计日期）
        'R015',   # 存续状态
        'R017',   # 统计日期合规性
        'R019',   # 数值类型
        'R020',   # 统计日期展示
        'R030',   # 货架统计日期合理性（共享）
        'R076',   # 业绩比较基准类型与上下限空值约束检查（业绩比较基准主题）
        'R077',   # 业绩比较基准生效日期合理性检查（业绩比较基准主题）
        'R085',   # 业绩比较基准每产品唯一生效检查（K4，每产品一条生效基准口径）
        'R089',   # 业绩比较基准中枢兜底检查（K9′，规范 40.8）
        'R090',   # 打包价计算一致性检查（打包价 = 基准 + 固定管理费 + 托管费 + 销售费，规范 40.9）
    ],
    '底层资产确认项': [
        'R021',   # 资产分类字段顺序
        'R040',   # 底层资产日期未来值
        'R041',   # 资产分类空值
        'R042',   # 底层资产成本市值
        'R043',   # 底层资产占比
        'R091',   # 底层资产分类金额与占比零值一致性（2026-09-14 新增）
    ],
    '到期产品确认项': [
        'R028',   # 兑付到期日与产品到期日一致性
    ],
    '到期表现确认项': [
        'R028',   # 兑付到期日与产品到期日一致性（共享）
        'R044',   # 兑付收益率字段完整性
        'R045',   # 投资周期日期合理性
        'R046',   # 业绩比较基准偏离度计算正确性
        'R047',   # 唯一性复合键检查
    ],
    '发行信息确认项': [
        'R005',   # 字典中文化
        'R006',   # 默认字段完整性
        'R008',   # 字段名中文化
        'R012',   # 唯一性
        'R013',   # 发行机构合规性
        'R023',   # 投资性质联动验证（部分相关）
        'R025',   # 募集失败与净值数据冲突
        'R026',   # 登记编码与募集方式冲突
        'R027',   # 募集方式空值
        'R029',   # 发行日期合理性
    ],
    '成立信息确认项': [
        'R006',   # 默认字段完整性
        'R015',   # 存续状态
        'R029',   # 发行日期合理性
    ],
    '成立情况确认项': [
        'R029',   # 发行日期合理性（共享）
        'R048',   # 实际募集情况说明 ≠ 5
        'R049',   # 成立日期合理性
        'R050',   # 募集规模合理性
        'R051',   # 募集规模单位转换正确性
    ],
    '固定费率信息确认项': [
        'R009',   # 费率字段过滤检查（共享）
        'R011',   # 收益率合理范围（共享）
        'R052',   # 费率合理性
        'R053',   # 费率列名单位后缀验证
        'R054',   # 母产品维度匹配规则
        'R055',   # 固定累进费率范围合理性
        'R056',   # 调整幅度展示正确性
        'R075',   # 费率调整日期与产品到期日期一致性检查（v2.1.28 新增）
    ],
    '浮动费率信息确认项': [
        'R008',   # 字段名中文化（共享）
        'R012',   # 唯一性（共享）
        'R102',   # 浮动费率比例合理范围（比例（%）∈ [0,100]）
        'R103',   # 浮动费率上限合理性（费率上限（%）≥ 0；与比例（%）无任何关系、不做比较）
        'R104',   # 浮动费用日期与产品到期日期一致性检查
        'R105',   # 浮动费率类型值域（实际执行费率（费率调整，同义））
        'R106',   # 浮动费率序号组内连续性（从 1 起连续）
    ],
    '存续规模确认项': [
        'R022',   # 数值格式化（共享）
        'R057',   # asset_amount_source 字段完整性
        'R058',   # 存续规模单位转换正确性
        'R059',   # 存续规模合理性
        'R060',   # 维度×口径组合正确性
        'R061',   # 测算结果提示 Excel 顶部
    ],
    '货架数据确认项': [
        'R030',   # 货架统计日期合理性
        'R031',   # 货架顺序正整数
        'R032',   # 货架标签有效性
        'R100',   # 货架层级非空与父级完整性（2026-09-22 新增）
    ],
    '现金管理确认项': [
        'R038',   # 近7日年化数据源一致性
        'R099',   # 现金管理类产品必须为公募产品（2026-09-21 新增，专用化拆出）
    ],
    '规模确认项': [
        'R039',   # 规模数据合理性
    ],
    '代销机构确认项': [
        'R033',   # 代销机构格式验证
    ],
    '在架口径确认项': [
        'R033',   # 代销机构格式验证（共享，代销表维度）
        'R083',   # 在架代销起止日期空值处理检查（NULL=长期有效，须带 IS NULL 保护，规范 40.3）
        'R084',   # 在架证据来源统一门禁一致性检查（K3 统一在架判定，规范 40.4）
    ],
    '费率数据确认项': [
        'R009',   # 费率字段过滤检查
    ],
    '收益率算法确认项': [
        'R002',   # 评分字段值域（共享）
        'R011',   # 收益率合理范围
        'R018',   # 收益率计算充足率检查（公募产品，动态适配导出字段）
        'R037',   # 收益率数值范围细分
    ],
    '有效性字段确认项': [
        'R034',   # 有效数据完整性
    ],
    '格式与字段顺序确认项': [
        'R003',   # 布尔值格式
        'R004',   # 日期格式
        'R008',   # 字段名中文化
        'R021',   # 资产分类字段顺序
        'R033',   # 代销机构格式
    ],
    '历史样例确认项': [
        'R035',   # 历史样例存在性
    ],
    '检查结果确认项': [
        'R002',   # 评分字段值域
        'R009',   # 费率字段过滤
        'R011',   # 收益率合理范围
        'R012',   # 唯一性
        'R013',   # 发行机构合规性
        'R014',   # 投资性质合规性
        'R015',   # 存续状态合规性
        'R016',   # 维度合规性
        'R017',   # 统计日期合规性
        'R019',   # 数值类型
        'R020',   # 统计日期展示
        'R026',   # 登记编码与募集方式冲突
    ],
    '需求澄清确认项': [
        'R036',   # 必填字段完整性
    ],
    '申赎情况确认项': [
        'R062',   # 销售对象联动导出检查
        'R063',   # 申赎字段单位标识检查
        'R064',   # sub_id 全量读取验证
        'R065',   # 场景字段匹配性检查
        'R086',   # 母产品维度销售对象口径一致性检查（规范 40.5）
    ],
    '净值计算指标确认项': [
        'R069',   # 业绩比较基准联动导出检查
        'R070',   # 指标单位转换正确性
        'R071',   # 收益率单位标识
        'R072',   # 投资周期类指标 period 字段完整性
        'R073',   # 业绩比较基准偏离度计算
        'R074',   # 统计日期字段完整性
        'R101',   # 最大回撤时间字段配对完整性检查（回撤>0 ⇒ 开始/结束日期、持续时间（天）非空，2026-09-23 新增）
    ],
    '多统计日期确认项': [
        'R004',   # 日期格式（多统计日期区间）
        'R011',   # 收益率合理范围（多统计日期）
    ],
    '净值数据确认项': [
        'R_UNQ_NET_DIMENSION',   # §15.1 净值维度唯一性（子/母产品维度）
        'R_UNQ_NET_COMPOSITE',   # §15.2 净值复合维度唯一性（产品维度+净值日期）
    ],
    '样本口径确认项': [
        'R087',   # 净值新鲜度一致性检查（任务级口径，默认不启用）
    ],
    '每日评价结果专项': [
        'R002',   # 评分字段值域（ES 评分字段）
        'R010',   # ES单位归一化
        'R_DE_COLUMN_ORDER',     # 击败比率列序检查（"XX评分"列后紧跟"（%）"列）
        'R_DE_BEAT_RATE_TYPE',   # 击败比率列数值类型检查（允许空值）
        'R_DE_BEAT_RATE_RANGE',  # 击败比率（%）值域检查（0-100 含边界）
    ],
    '投资范围确认项': [
        'R003',   # 布尔值格式（是否类 -> 是/否）
        'R004',   # 日期格式（生效日期）
        'R008',   # 字段名中文化（字段名 -> 中文列名）
        'R012',   # 唯一性（登记编码）
        'R019',   # 数值类型（比例类字段）
        'R022',   # 导出前排序验证
        'R036',   # 必填字段完整性
    ],
    '非标资产确认项': [
        'R021',   # 资产分类字段顺序（共享）
        'R043',   # 底层资产占比（共享）
        'R_NON_001',   # 非标变更类型非空检查
        'R_NON_002',   # 非标变更类型值域检查（1增加/2减少/3存续）
        'R_NON_003',   # 非标资产序号正整数检查
        'R_NON_004',   # 非标资产收益率范围检查（>=0）
        'R_NON_005',   # 非标组合占比范围检查（0-100）
        'R_NON_006',   # 非标资产投资状态判定一致性检查
        'R_NON_007',   # 非标存续规模值范围检查
        'R_NON_008',   # 非标规模值非数字类型校验
    ],
    '逐日序列确认项': [
        'R096',   # 数据日期早于产品实际成立日期检查（净值/费率/规模日期不得早于对应成立日期）
        'R097',   # 逐日宽表首日空值与序列连续性核查（首个非空日不得早于成立日期；自首个非空日起不得断档）
        'R098',   # 逐日宽表存续右边界（到期日后仍有值）核查（与 R096 对称，用户 2026-09-17 口径②）
    ],
    '指定产品导出确认项': [
        'R107',   # 指定产品匹配结果提醒（匹配失败/匹配重复/匹配募集失败 统一清单）
    ],
    '产品机构确认项': [
        'R005',   # 字典字段中文化（发行机构类型）
        'R008',   # 字段名中文化
        'R012',   # 唯一性（登记编码[+发行机构销售代码]）
        'R033',   # 代销机构格式验证（共享）
        'R108',   # 产品机构多机构合并字段对齐
        'R109',   # 产品机构机构ID与名称成对完整性
    ],
    '胜率计算确认项': [
        'R005',   # 字典字段中文化（投资性质）
        'R008',   # 字段名中文化
        'R012',   # 唯一性（登记编码[+发行机构销售代码]）
        'R110',   # 胜率值域与分母完备性
        'R111',   # 胜率分子分母一致性
        'R112',   # 胜率观测完备性（填充率）
        'R113',   # 同口径跨对象一致性
        'R114',   # 胜率列结构完整性
    ],
}


# ============================================================
# 纵向维度专项（与业务主题并列的可复用纵向逻辑）
# v2.1.6 新增：调整前后变更专项
# ============================================================

# 调整前后变更专项（纵向维度）
# 适用范围：所有需要展示调整前后变更的业务主题
# 包括但不限于：费率调整、业绩比较基准调整、投资范围调整、认购起点调整等

ADJUSTMENT_SPECIAL_FUNCS = [
    'calc_adjustment_value',                # 通用化调整幅度计算（核心函数）
    'confirm_fee_adjustment_display',       # 展示方式确认（合并/分两行）
]

ADJUSTMENT_SPECIAL_RULES = [
    'R056',   # 调整幅度展示正确性
]


# 调整前后变更专项与业务主题的横向映射（v2.1.6）
ADJUSTMENT_THEME_MAPPING: Dict[str, List[str]] = {
    '固定费率信息确认项': [
        'R056',   # 调整幅度展示正确性
    ],
    '存续规模确认项': [
        # 业绩比较基准调整场景（未来）
    ],
    '成立信息确认项': [
        # 成立日期调整场景（未来）
    ],
    '发行信息确认项': [
        # 募集参数调整场景（未来）
    ],
}


# 特殊专项：调整前后变更
# 提供查询接口：哪些主题会触发调整前后变更专项
SPECIAL_DIMENSIONS = {
    '调整前后变更': {
        'description': '调整前后变更专项（纵向维度 v2.1.6）',
        'core_funcs': ADJUSTMENT_SPECIAL_FUNCS,
        'core_rules': ADJUSTMENT_SPECIAL_RULES,
        'applicable_themes': [
            '固定费率信息确认项',  # 已实现
            '存续规模确认项',      # 已规划
            '成立信息确认项',      # 已规划
            '发行信息确认项',      # 已规划
        ],
        'applicable_adjustment_types': [
            '费率调整',
            '业绩比较基准调整',
            '投资范围调整',
            '认购起点调整',
            '收益率调整',
            '募集参数调整',
        ],
    },
}


# ============================================================
# 通用规则（不属于特定主题但可被任意主题调用）
# ============================================================

UNIVERSAL_RULES: Set[str] = {
    'R001',   # 最短持有期限（天）正整数
    'R002',   # 评分字段值域检查
    'R003',   # 布尔值格式
    'R004',   # 日期格式
    'R005',   # 字典字段中文化
    'R006',   # 默认字段完整性
    'R007',   # 主键非空
    'R008',   # 字段名中文化
    'R010',   # ES单位归一化
    'R019',   # 数值类型
    'R022',   # 导出前排序验证
    'R036',   # 必填字段完整性
    'R_UNQ_NET_DIMENSION',  # 净值维度唯一性
    'R_UNQ_NET_COMPOSITE',  # 净值复合维度
    'R080',   # 导出源表有效数据限制检查（valid=1 源侧检查，规范 8）
    'R081',   # 导出内容用户确认来源检查（确认项须为用户主动确认）
    'R082',   # 统计日期与统计指标字段序检查（统计日期须在统计指标之前）
    'R083',   # 在架代销起止日期空值处理检查（NULL=长期有效，须带 IS NULL 保护，规范 40.3）
    'R084',   # 在架证据来源统一门禁一致性检查（K3 统一在架判定，规范 40.4）
    'R095',   # 导出源表表白名单合规检查（只用《MySQL_表清单》白名单内的表，规范 48）
    'R096',   # 数据日期早于产品实际成立日期检查（净值/费率/规模日期不得早于对应成立日期）
    'R097',   # 逐日宽表首日空值与序列连续性核查（首个非空日不得早于成立日期；自首个非空日起不得断档）
    'R098',   # 逐日宽表存续右边界（到期日后仍有值）核查（与 R096 对称，用户 2026-09-17 口径②）
    'R099',   # 现金管理类产品必须为公募产品（2026-09-21 新增；唯一豁免落 R099_豁免名单.xlsx）
}


# ============================================================
# 通用函数（不属于特定主题但可被任意主题调用）
# ============================================================

UNIVERSAL_FUNCS: Set[str] = {
    'confirm_sort_order',
    'check_theme_coverage',
    'get_default_config',         # v2.1.6 通用配置生成器
    'log_confirm_audit',          # v2.1.6 审计日志
    'build_export_paths',         # v2.1.6 路径构建
    'copy_existing_data_to_output_dir',  # v2.1.6 复制
    'confirm_date_method_for_range',     # v2.1.6 时间段日期方式
}


# ============================================================
# 查询函数
# ============================================================

def get_funcs_by_theme(theme: str) -> List[str]:
    """获取指定主题的所有用户确认函数"""
    return THEME_TO_CONFIRM_FUNCS.get(theme, [])


def get_rules_by_theme(theme: str) -> List[str]:
    """获取指定主题的所有检查规则（含通用规则）"""
    rules = set(THEME_TO_CHECK_RULES.get(theme, []))
    rules.update(UNIVERSAL_RULES)
    return sorted(rules)


def get_themes_by_func(func_name: str) -> List[str]:
    """获取指定用户确认函数适用的所有主题"""
    themes = []
    for theme, funcs in THEME_TO_CONFIRM_FUNCS.items():
        if func_name in funcs:
            themes.append(theme)
    return themes


def get_themes_by_rule(rule_id: str) -> List[str]:
    """获取指定检查规则适用的所有主题"""
    if rule_id in UNIVERSAL_RULES:
        return ['__universal__']
    themes = []
    for theme, rules in THEME_TO_CHECK_RULES.items():
        if rule_id in rules:
            themes.append(theme)
    return themes


def list_all_funcs() -> List[str]:
    """列出所有在注册表中的用户确认函数"""
    funcs = set()
    for fs in THEME_TO_CONFIRM_FUNCS.values():
        funcs.update(fs)
    return sorted(funcs)


def list_all_rules() -> List[str]:
    """列出所有在注册表中的检查规则（含通用规则）"""
    rules = set()
    for rs in THEME_TO_CHECK_RULES.values():
        rules.update(rs)
    rules.update(UNIVERSAL_RULES)
    return sorted(rules)


# ============================================================
# 纵向维度专项查询接口（v2.1.6 新增）
# ============================================================

def get_special_dimension(dimension_name: str) -> Optional[Dict]:
    """获取纵向维度专项信息

    Args:
        dimension_name: 专项名称（如 '调整前后变更'）

    Returns:
        专项信息字典（含 core_funcs, core_rules, applicable_themes 等）
    """
    return SPECIAL_DIMENSIONS.get(dimension_name)


def list_special_dimensions() -> List[str]:
    """列出所有纵向维度专项"""
    return list(SPECIAL_DIMENSIONS.keys())


def get_special_dimension_funcs(dimension_name: str) -> List[str]:
    """获取纵向维度专项的核心函数列表"""
    spec = get_special_dimension(dimension_name)
    return spec.get('core_funcs', []) if spec else []


def get_special_dimension_rules(dimension_name: str) -> List[str]:
    """获取纵向维度专项的核心规则列表"""
    spec = get_special_dimension(dimension_name)
    return spec.get('core_rules', []) if spec else []


def get_special_dimension_themes(dimension_name: str) -> List[str]:
    """获取纵向维度专项适用的所有业务主题"""
    spec = get_special_dimension(dimension_name)
    return spec.get('applicable_themes', []) if spec else []


def get_themes_by_special_func(func_name: str) -> List[str]:
    """获取指定专项函数适用的所有业务主题

    与 get_themes_by_func 不同：
    - get_themes_by_func：在 THEME_TO_CONFIRM_FUNCS 中查找
    - get_themes_by_special_func：在 SPECIAL_DIMENSIONS 中查找
    """
    themes = []
    for dim_name, dim_info in SPECIAL_DIMENSIONS.items():
        if func_name in dim_info.get('core_funcs', []):
            themes.extend(dim_info.get('applicable_themes', []))
    return list(set(themes))


def get_themes_by_special_rule(rule_id: str) -> List[str]:
    """获取指定专项规则适用的所有业务主题"""
    themes = []
    for dim_name, dim_info in SPECIAL_DIMENSIONS.items():
        if rule_id in dim_info.get('core_rules', []):
            themes.extend(dim_info.get('applicable_themes', []))
    return list(set(themes))


def get_theme_coverage(theme: str) -> dict:
    """获取指定主题的完整覆盖信息"""
    return {
        'theme': theme,
        'confirm_funcs': get_funcs_by_theme(theme),
        'check_rules': get_rules_by_theme(theme),
    }


def get_unmapped_funcs(all_funcs: List[str]) -> List[str]:
    """获取所有未映射到任何主题的函数"""
    mapped = set()
    for fs in THEME_TO_CONFIRM_FUNCS.values():
        mapped.update(fs)
    mapped.update(UNIVERSAL_FUNCS)
    return [f for f in all_funcs if f not in mapped]


def get_unmapped_rules(all_rules: List[str]) -> List[str]:
    """获取所有未映射到任何主题的规则"""
    mapped = set()
    for rs in THEME_TO_CHECK_RULES.values():
        mapped.update(rs)
    mapped.update(UNIVERSAL_RULES)
    return [r for r in all_rules if r not in mapped]


def get_linkage_summary() -> Dict:
    """获取完整联动汇总（v2.1.6 增强版）"""
    summary = {
        'total_themes': len(THEME_TO_CONFIRM_FUNCS),
        'total_funcs': len(list_all_funcs()),
        'total_rules': len(list_all_rules()),
        'total_universal_rules': len(UNIVERSAL_RULES),
        'total_special_dimensions': len(SPECIAL_DIMENSIONS),
        'special_dimensions': {},
    }

    for dim_name in SPECIAL_DIMENSIONS:
        dim_info = get_special_dimension(dim_name)
        summary['special_dimensions'][dim_name] = {
            'core_funcs': len(dim_info.get('core_funcs', [])),
            'core_rules': len(dim_info.get('core_rules', [])),
            'applicable_themes': len(dim_info.get('applicable_themes', [])),
            'applicable_adjustment_types': len(dim_info.get('applicable_adjustment_types', [])),
        }

    return summary


__version__ = '1.4.3'
