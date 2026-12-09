"""本地演示和测试用的理财样本。生产数据在客户 MySQL 中，不使用这里的表结构去改客户库。"""

from sqlalchemy import text
from sqlalchemy.engine import Engine

STATEMENTS = [
    """
    CREATE TABLE lh_dc_wealth_product (
        product_id VARCHAR(32) PRIMARY KEY,
        product_code VARCHAR(64) NOT NULL,
        first_raising_start_date VARCHAR(10),
        actual_end_date VARCHAR(10),
        actual_raising_statement VARCHAR(8),
        valid INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE lh_dc_wealth_sub_product (
        sub_id VARCHAR(32) PRIMARY KEY,
        product_id VARCHAR(32) NOT NULL,
        sale_code VARCHAR(64),
        main_flag INTEGER NOT NULL,
        sub_product_name VARCHAR(120),
        valid INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE product_net_worth_history_2025 (
        id INTEGER PRIMARY KEY,
        sub_id VARCHAR(32) NOT NULL,
        net_worth_date VARCHAR(10) NOT NULL,
        is_initial INTEGER NOT NULL,
        net_worth VARCHAR(40) NOT NULL,
        accumulated_net VARCHAR(40) NOT NULL,
        valid INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE product_net_worth_history_2026 (
        id INTEGER PRIMARY KEY,
        sub_id VARCHAR(32) NOT NULL,
        net_worth_date VARCHAR(10) NOT NULL,
        is_initial INTEGER NOT NULL,
        net_worth VARCHAR(40) NOT NULL,
        accumulated_net VARCHAR(40) NOT NULL,
        valid INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE annualized_simple_return_2026 (
        id INTEGER PRIMARY KEY,
        sub_id VARCHAR(32) NOT NULL,
        calculate_date VARCHAR(10) NOT NULL,
        month_annualized_simple_return VARCHAR(40),
        benchmark_lower VARCHAR(40),
        valid INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE secret_unlicensed (
        id INTEGER PRIMARY KEY,
        note VARCHAR(40)
    )
    """,
]

PRODUCTS = [
    ("P1", "C12345", "2024-01-01", None, None, 1),
    ("P2", "C2", "2024-01-01", None, None, 1),
    ("P3", "C3", "2024-01-01", None, None, 1),
    ("P4", "C4", "2024-01-01", None, None, 1),
    ("P5", "C5", "2024-01-01", None, None, 1),
    ("P6", "C6", "2024-01-01", None, None, 1),
    ("PDEAD", "CDEAD", "2024-01-01", None, None, 0),
]

SHARES = [
    ("S1", "P1", "SALE1", 1, "稳健主份额", 1),
    ("S2", "P2", "SALE2", 1, "双主份额甲", 1),
    ("S3", "P2", "SALE3", 1, "双主份额乙", 1),
    ("S4", "P3", "SALE4", 1, "含辅份额的主份额", 1),
    ("S5", "P3", "SALE4", 0, "辅份额", 1),
    ("S6", "P4", "SALE6", 1, "收益为空", 1),
    ("S7", "P5", "SALE7", 1, "没有收益记录", 1),
    ("S8", "P6", "SALE8", 1, "同日冲突", 1),
    ("SDEAD", "PDEAD", "SALE0", 1, "无效产品", 1),
]

NAV = [
    ("product_net_worth_history_2025", "S1", "2025-12-29", 1, "1.00", "1.00"),
    ("product_net_worth_history_2026", "S1", "2026-01-02", 0, "1.02", "1.10"),
    ("product_net_worth_history_2026", "S1", "2026-01-05", 0, "1.01", "1.05"),
    ("product_net_worth_history_2026", "S1", "2026-11-28", 0, "1.023", "1.105"),
    ("product_net_worth_history_2026", "S2", "2026-11-28", 0, "1.20", "1.20"),
    ("product_net_worth_history_2026", "S3", "2026-11-28", 0, "1.30", "1.30"),
    ("product_net_worth_history_2026", "S4", "2026-11-28", 0, "1.20", "1.20"),
    ("product_net_worth_history_2026", "S5", "2026-11-28", 0, "9.99", "9.99"),
    ("product_net_worth_history_2026", "S6", "2026-11-28", 0, "1.00", "1.00"),
    ("product_net_worth_history_2026", "S7", "2026-11-28", 0, "1.00", "1.00"),
    ("product_net_worth_history_2026", "S8", "2026-06-01", 0, "1.00", "1.00"),
    ("product_net_worth_history_2026", "S8", "2026-06-01", 0, "1.00", "1.20"),
]

RETURNS = [
    ("S1", "2026-11-28", "3.25", "2.50"),
    ("S6", "2026-11-28", None, None),
]


def load_sample(engine: Engine) -> None:
    with engine.begin() as connection:
        for statement in STATEMENTS:
            connection.execute(text(statement))
        connection.execute(
            text("INSERT INTO lh_dc_wealth_product (product_id, product_code, first_raising_start_date, actual_end_date, actual_raising_statement, valid) VALUES (:product_id, :product_code, :start, :end, :statement, :valid)"),
            [
                {"product_id": item[0], "product_code": item[1], "start": item[2], "end": item[3], "statement": item[4], "valid": item[5]}
                for item in PRODUCTS
            ],
        )
        connection.execute(
            text("INSERT INTO lh_dc_wealth_sub_product (sub_id, product_id, sale_code, main_flag, sub_product_name, valid) VALUES (:sub_id, :product_id, :sale_code, :main_flag, :name, :valid)"),
            [
                {"sub_id": item[0], "product_id": item[1], "sale_code": item[2], "main_flag": item[3], "name": item[4], "valid": item[5]}
                for item in SHARES
            ],
        )
        for index, item in enumerate(NAV, start=1):
            connection.execute(
                text(f"INSERT INTO {item[0]} (id, sub_id, net_worth_date, is_initial, net_worth, accumulated_net, valid) VALUES (:id, :sub_id, :day, :initial, :unit, :acc, 1)"),
                {"id": index, "sub_id": item[1], "day": item[2], "initial": item[3], "unit": item[4], "acc": item[5]},
            )
        for index, item in enumerate(RETURNS, start=1):
            connection.execute(
                text("INSERT INTO annualized_simple_return_2026 (id, sub_id, calculate_date, month_annualized_simple_return, benchmark_lower, valid) VALUES (:id, :sub_id, :day, :value, :benchmark, 1)"),
                {"id": index, "sub_id": item[0], "day": item[1], "value": item[2], "benchmark": item[3]},
            )
        connection.execute(text("INSERT INTO secret_unlicensed (id, note) VALUES (1, '不应进入目录')"))
