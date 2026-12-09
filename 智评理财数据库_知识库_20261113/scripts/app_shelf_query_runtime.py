#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""APP 货架专题的运行时薄层辅助函数。"""

from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any, Callable, Dict, List, Tuple


def build_app_shelf_audit_config(
    target_date: str,
    org_ids: Any,
    shelf_labels: Any,
    scope_reason: str,
    spider_mode: str | None,
) -> Dict[str, Any]:
    return {
        "product_dimension": "sub",
        "target_date": target_date,
        "org_ids": org_ids,
        "shelf_labels": shelf_labels,
        "export_scope": scope_reason,
        "spider_order_mode": spider_mode,
        "data_source": "APP数据库",
    }


def resolve_app_shelf_output_dir(export_cfg: Dict[str, Any]) -> Tuple[str, str, str]:
    output_dir = export_cfg.get("output_dir", "./exports/app_shelf")
    os.makedirs(output_dir, exist_ok=True)
    prefix = export_cfg.get("filename_prefix", "APP货架数据")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return output_dir, prefix, timestamp


def export_app_shelf_frames(
    result: Dict[str, Any],
    output_dir: str,
    prefix: str,
    timestamp: str,
    target_date: str,
    logger: Any,
    export_unified_excel: Callable[..., None],
) -> List[str]:
    export_paths: List[str] = []
    for name, df in result.items():
        if df is None or df.empty:
            continue
        if "valid" in df.columns:
            df = df.drop(columns=["valid"])
            result[name] = df
        xlsx_path = os.path.join(output_dir, f"{prefix}_{name}_{timestamp}.xlsx")
        export_unified_excel(
            df_summary=df,
            es_results={},
            df_basic_raw=df,
            output_path=xlsx_path,
            logger=logger,
            overview_config={
                "product_dimension": "sub",
                "target_date": target_date,
                "date_method": "exact_date",
                "survival_type": "point",
                "org_scope": "",
            },
            auto_check=True,
        )
        export_paths.append(xlsx_path)
        logger.info(f"[{name}] 已导出: {xlsx_path}")
    return export_paths


def load_app_shelf_config(config_path: str) -> Dict[str, Any]:
    with open(config_path, "r", encoding="utf-8") as file:
        return json.load(file)
