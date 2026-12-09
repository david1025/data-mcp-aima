# -*- coding: utf-8 -*-
"""
净值指标补充计算 - 业务主题功能模块

业务触发条件：
  系统已生成导出结果A，但检测到其中部分数据库计算数据存在错误，
  需要调用 scripts/index_calculate/Index_Calculator_module.py 进行线下重新计算时触发。

核心流程：
  1. 接收用户输入的子产品ID（product_id / sub_id）作为计算参数；
  2. 调用 Index_Calculator_module 按 product_id 执行指标计算，生成结果B；
  3. 将结果B字段按实际业务含义映射并复制到结果A中，替换原有错误结果；
  4. 处理结果B输出列名与数据字典的细微差异（deviation/dev、单位×100、0/1-是/否等）；
  5. 实现结果A与结果B的字段匹配，并同步导出匹配结果Excel供人工核对；
  6. 用户确认后执行数据替换，生成最终修正结果 + 审计日志（前后值对比）。

模块结构：
  - field_mapping.py    字段映射（结果B -> 结果A，含细微差异处理）
  - calculator_runner.py 线下计算执行（调用 Index_Calculator_module）
  - match_engine.py     结果A / 结果B 匹配 + 匹配结果Excel导出
  - replace_engine.py   数据替换 + 审计日志
  - main.py             命令行主入口（完整流程编排）
  - bulk_engine_data.py 批量取数加速层（L1 预筛 + L2 批量取数/内存注入，可完全回滚）
                        —— 面向「从库取 sub_id → 本地引擎现算指标」链路的提速，
                        见 docs《2、业务数据导出/净值指标补充计算/净值指标计算提速方案.md》
"""

try:
    from .main import run_supplementary_calculation, parse_product_ids, detect_needed_tables  # noqa: F401
except ImportError:  # 兼容直接以脚本方式运行
    from main import run_supplementary_calculation, parse_product_ids, detect_needed_tables  # noqa: F401

__version__ = '1.0.0'
__all__ = ['run_supplementary_calculation', 'parse_product_ids', 'detect_needed_tables']
