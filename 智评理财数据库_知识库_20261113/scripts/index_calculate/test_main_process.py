"""
创建日期：2024年6月11日 15:27
创建人：崔彦达

使用方法：
1、读取全部现在使用的product_id
2、开始计算所有指标计算内容
3、检查是否有异常值
"""
import tqdm
# 导入python自带模块
# 导入输出不同颜色的模块，其中Fore是具体颜色的函数，init是初始化，方便窗口使用
from colorama import Fore, init
# 导入日期库
import datetime
# 导入工具库
import itertools
# 导入多线程库
from concurrent.futures import ThreadPoolExecutor
# 导入多进程库
import multiprocessing as mp
# 导入线程库
# import threading
import numpy as np
import pandas as pd

# 初始化颜色设置
init()
# 设置颜色的简称
CYAN = Fore.CYAN  # 青色，保存或者读取时，文件和路径的显示颜色
GREEN = Fore.GREEN  # 绿色，一般是成功的颜色
YELLOW = Fore.LIGHTYELLOW_EX  # 黄色，一般是需要核对的内容
RED = Fore.LIGHTRED_EX  # 红色，一般是报错的内容
BLACK = Fore.BLACK  # 黑色
BLUE = Fore.LIGHTBLUE_EX  # 蓝色，一般是某个阶段开始或者结束的标志
MEGATA = Fore.LIGHTMAGENTA_EX  # 洋红色
WHITE = Fore.WHITE  # 白色
END = Fore.RESET  # 结束回归正常
# 设置计数器
error_count = itertools.count(1)
warning_count = itertools.count(1)
product_id_count = itertools.count(1)
finish_count = itertools.count(1)
# 设置保存名称
warning_savename = '异常数据表-{}'.format(datetime.datetime.now().strftime('%Y年%m月%d日 %H时%M分%S秒'))

# 导入自行搭建的模块
# 导入指标计算的类模块
import Index_Calculator_module
# 导入数据库读取模块
import mydb_module

import time
# from RedisTools import ReadData
# from FunTools import send_qywx_msg
# from SaveData import *
# from mydb_module_new import CMyDb as CMyDb_new

# database = CMyDb()
# new_db = CMyDb_new()

# 设置输出结果
table_list = []

def FromRedisReadProductId():
    """
    从redis中获取product_id
    :return:
    """
    product_id = ReadData()
    # product_id = '3b83c62f40214ce89ffd9232af94e219,b77a4e68714247b899def45698907a04'
    return product_id


def SaveData(tags: str, datas, product_id):
    """
    模块标签
    :param tags: 模块标签
    :param datas: 计算数据
    :param product_id: 产品id
    :param db: 数据库对象
    :return:
    """
    # print("product_id",product_id)
    if datas.empty:
        print(tags, "计算数据为空")
        # 增加历史有效数据置为无效数据的逻辑
        # UpdateValidData(product_id,new_db)
        return
    # datas = datas.replace({np.nan: None})
    # 获取之前的列表列名
    columns_list_old = datas.columns.to_list()
    ndatas = pd.DataFrame()
    try:
        if tags == "daily_growth_table":
            SaveDailyGrowthData(tags, datas, product_id, new_db)
        elif tags == "interpolate_value_table":
            SaveInterpolateValueData(tags, datas, product_id, new_db)
        elif tags == "accumulated_return_table":
            SaveAccumulatedReturnData(tags, datas, product_id, new_db)
        elif tags == "annualized_simple_return_table":
            columns = {
                'this_quarter_annualized_simple_return_benchmark_lower_deviation': 'this_quarter_annualized_simple_return_benchmark_lower_dev',
                'this_quarter_annualized_simple_return_benchmark_upper_deviation': 'this_quarter_annualized_simple_return_benchmark_upper_dev',
                'establishment_annualized_simple_return_benchmark_lower_deviation': 'establishment_annualized_simple_return_benchmark_lower_dev',
                'establishment_annualized_simple_return_benchmark_upper_deviation': 'establishment_annualized_simple_return_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveAnnualizedSimpleReturnData(tags, ndatas, product_id, new_db)
        elif tags == "annualized_compound_return_table":
            columns = {
                'seven_day_annualized_compound_return_benchmark_lower_deviation': 'seven_day_annualized_compound_return_benchmark_lower_dev',
                'seven_day_annualized_compound_return_benchmark_upper_deviation': 'seven_day_annualized_compound_return_benchmark_upper_dev',
                'three_year_annualized_compound_return_benchmark_lower_deviation': 'three_year_annualized_compound_return_benchmark_lower_dev',
                'three_year_annualized_compound_return_benchmark_upper_deviation': 'three_year_annualized_compound_return_benchmark_upper_dev',
                'this_quarter_annualized_compound_return_benchmark_lower_deviation': 'this_quarter_annualized_compound_return_benchmark_lower_dev',
                'this_quarter_annualized_compound_return_benchmark_upper_deviation': 'this_quarter_annualized_compound_return_benchmark_upper_dev',
                'this_year_annualized_compound_return_benchmark_lower_deviation': 'this_year_annualized_compound_return_benchmark_lower_dev',
                'this_year_annualized_compound_return_benchmark_upper_deviation': 'this_year_annualized_compound_return_benchmark_upper_dev',
                'establishment_annualized_compound_return_below_benchmark_lower': 'establishment_annualized_compound_return_below_benchmark_low',
                'establishment_annualized_compound_return_benchmark_lower_deviation': 'establishment_annualized_compound_return_benchmark_lower_dev',
                'establishment_annualized_compound_return_benchmark_upper_deviation': 'establishment_annualized_compound_return_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveAnnualizedCompoundReturnData(tags, ndatas, product_id, new_db)
        elif tags == "annualized_daily_return_table":
            columns = {'annualized_simple_daily_return': 'ann_simple_daily_return',
                       'annualized_simple_daily_return_benchmark_lower': 'ann_simple_daily_return_benchmark_lower',
                       'annualized_simple_daily_return_benchmark_upper': 'ann_simple_daily_return_benchmark_upper',
                       'annualized_simple_daily_return_benchmark_middle': 'ann_simple_daily_return_benchmark_middle',
                       'annualized_simple_daily_return_below_benchmark_lower': 'ann_simple_daily_return_below_benchmark_lower',
                       'annualized_simple_daily_return_below_benchmark_upper': 'ann_simple_daily_return_below_benchmark_upper',
                       'annualized_simple_daily_return_below_benchmark_middle': 'ann_simple_daily_return_below_benchmark_middle',
                       'annualized_simple_daily_return_benchmark_lower_deviation': 'ann_simple_daily_return_benchmark_lower_dev',
                       'annualized_simple_daily_return_benchmark_upper_deviation': 'ann_simple_daily_return_benchmark_upper_dev',
                       'annualized_simple_daily_return_benchmark_middle_deviation': 'ann_simple_daily_return_benchmark_middle_dev',
                       'annualized_compound_daily_return': 'ann_compound_daily_return',
                       'annualized_compound_daily_return_benchmark_lower': 'ann_compound_daily_return_benchmark_lower',
                       'annualized_compound_daily_return_benchmark_upper': 'ann_compound_daily_return_benchmark_upper',
                       'annualized_compound_daily_return_benchmark_middle': 'ann_compound_daily_return_benchmark_middle',
                       'annualized_compound_daily_return_below_benchmark_lower': 'ann_compound_daily_return_below_benchmark_lower',
                       'annualized_compound_daily_return_below_benchmark_upper': 'ann_compound_daily_return_below_benchmark_upper',
                       'annualized_compound_daily_return_below_benchmark_middle': 'ann_compound_daily_return_below_benchmark_middle',
                       'annualized_compound_daily_return_benchmark_lower_deviation': 'ann_compound_daily_return_benchmark_lower_dev',
                       'annualized_compound_daily_return_benchmark_upper_deviation': 'ann_compound_daily_return_benchmark_upper_dev',
                       'annualized_compound_daily_return_benchmark_middle_deviation': 'ann_compound_daily_return_benchmark_middle_dev'}
            ndatas = datas.rename(columns=columns)
            SaveAnnualizedDailyReturnData(tags, ndatas, product_id, new_db)
        elif tags == "max_drawdown_table":
            SaveMaxDrawdownData(tags, datas, product_id, new_db)
        elif tags == "volatility_seven_day_basis_table":
            SaveVolatilitySevenDayBasisData(tags, datas, product_id, new_db)
        elif tags == "downward_volatility_seven_day_basis_table":
            SaveDownwardVolatilitySevenDayBasisData(tags, datas, product_id, new_db)
        elif tags == "skewness_seven_day_basis_table1":
            SaveSkewnessSevenDayBasis1Data(tags, datas, product_id, new_db)
        elif tags == "skewness_seven_day_basis_table2":
            SaveSkewnessSevenDayBasis2Data(tags, datas, product_id, new_db)
        elif tags == "skewness_seven_day_basis_table3":
            SaveSkewnessSevenDayBasis3Data(tags, datas, product_id, new_db)
        elif tags == "kurtosis_seven_day_basis_table1":
            SaveKurtosisSevenDayBasis1Data(tags, datas, product_id, new_db)
        elif tags == "kurtosis_seven_day_basis_table2":
            SaveKurtosisSevenDayBasis2Data(tags, datas, product_id, new_db)
        elif tags == "kurtosis_seven_day_basis_table3":
            SaveKurtosisSevenDayBasis3Data(tags, datas, product_id, new_db)
        elif tags == "sharpe_seven_day_basis_table":
            SaveSharpeSevenDayBasisData(tags, datas, product_id, new_db)
        elif tags == "sortino_seven_day_basis_table":
            SaveSortinoSevenDayBasisData(tags, datas, product_id, new_db)
        elif tags == "calmar_seven_day_basis_table1":
            SaveCalmarSevenDayBasis1Data(tags, datas, product_id, new_db)
        elif tags == "calmar_seven_day_basis_table2":
            SaveCalmarSevenDayBasis2Data(tags, datas, product_id, new_db)
        elif tags == "calmar_seven_day_basis_table3":
            SaveCalmarSevenDayBasis3Data(tags, datas, product_id, new_db)
        elif tags == "before_fixed_fee_accumulated_return_table":
            columns = {'seven_day_before_fixed_fee_accumulated_return': 'seven_day_bffacc_return',
                       'seven_day_before_fixed_fee_accumulated_return_below_benchmark_lower': 'seven_day_bffacc_return_below_benchmark_lower',
                       'seven_day_before_fixed_fee_accumulated_return_benchmark_lower_deviation': 'seven_day_bffacc_return_benchmark_lower_deviation',
                       'seven_day_before_fixed_fee_accumulated_return_benchmark_upper_deviation': 'seven_day_bffacc_return_benchmark_upper_deviation',
                       'month_before_fixed_fee_accumulated_return': 'month_bffacc_return',
                       'month_before_fixed_fee_accumulated_return_below_benchmark_lower': 'month_bffacc_return_below_benchmark_lower',
                       'month_before_fixed_fee_accumulated_return_benchmark_lower_deviation': 'month_bffacc_return_benchmark_lower_deviation',
                       'month_before_fixed_fee_accumulated_return_benchmark_upper_deviation': 'month_bffacc_return_benchmark_upper_deviation',
                       'quarter_before_fixed_fee_accumulated_return': 'quarter_bffacc_return',
                       'quarter_before_fixed_fee_accumulated_return_below_benchmark_lower': 'quarter_bffacc_return_below_benchmark_lower',
                       'quarter_before_fixed_fee_accumulated_return_benchmark_lower_deviation': 'quarter_bffacc_return_benchmark_lower_deviation',
                       'quarter_before_fixed_fee_accumulated_return_benchmark_upper_deviation': 'quarter_bffacc_return_benchmark_upper_deviation',
                       'half_before_fixed_fee_accumulated_return': 'half_bffacc_return',
                       'half_before_fixed_fee_accumulated_return_below_benchmark_lower': 'half_bffacc_return_below_benchmark_lower',
                       'half_before_fixed_fee_accumulated_return_benchmark_lower_deviation': 'half_bffacc_return_benchmark_lower_deviation',
                       'half_before_fixed_fee_accumulated_return_benchmark_upper_deviation': 'half_bffacc_return_benchmark_upper_deviation',
                       'one_year_before_fixed_fee_accumulated_return': 'one_year_bffacc_return',
                       'one_year_before_fixed_fee_accumulated_return_below_benchmark_lower': 'one_year_bffacc_return_below_benchmark_lower',
                       'one_year_before_fixed_fee_accumulated_return_benchmark_lower_deviation': 'one_year_bffacc_return_benchmark_lower_deviation',
                       'one_year_before_fixed_fee_accumulated_return_benchmark_upper_deviation': 'one_year_bffacc_return_benchmark_upper_deviation',
                       'two_year_before_fixed_fee_accumulated_return': 'two_year_bffacc_return',
                       'two_year_before_fixed_fee_accumulated_return_below_benchmark_lower': 'two_year_bffacc_return_below_benchmark_lower',
                       'two_year_before_fixed_fee_accumulated_return_benchmark_lower_deviation': 'two_year_bffacc_return_benchmark_lower_deviation',
                       'two_year_before_fixed_fee_accumulated_return_benchmark_upper_deviation': 'two_year_bffacc_return_benchmark_upper_deviation',
                       'three_year_before_fixed_fee_accumulated_return': 'three_year_bffacc_return',
                       'three_year_before_fixed_fee_accumulated_return_below_benchmark_lower': 'three_year_bffacc_return_below_benchmark_lower',
                       'three_year_before_fixed_fee_accumulated_return_benchmark_lower_deviation': 'three_year_bffacc_return_benchmark_lower_deviation',
                       'three_year_before_fixed_fee_accumulated_return_benchmark_upper_deviation': 'three_year_bffacc_return_benchmark_upper_deviation',
                       'this_quarter_before_fixed_fee_accumulated_return': 'this_quarter_bffacc_return',
                       'this_quarter_before_fixed_fee_accumulated_return_below_benchmark_lower': 'this_quarter_bffacc_return_below_benchmark_lower',
                       'this_quarter_before_fixed_fee_accumulated_return_benchmark_lower_deviation': 'this_quarter_bffacc_return_benchmark_lower_deviation',
                       'this_quarter_before_fixed_fee_accumulated_return_benchmark_upper_deviation': 'this_quarter_bffacc_return_benchmark_upper_deviation',
                       'this_year_before_fixed_fee_accumulated_return': 'this_year_bffacc_return',
                       'this_year_before_fixed_fee_accumulated_return_below_benchmark_lower': 'this_year_bffacc_return_below_benchmark_lower',
                       'this_year_before_fixed_fee_accumulated_return_benchmark_lower_deviation': 'this_year_bffacc_return_benchmark_lower_deviation',
                       'this_year_before_fixed_fee_accumulated_return_benchmark_upper_deviation': 'this_year_bffacc_return_benchmark_upper_deviation',
                       'establishment_before_fixed_fee_accumulated_return': 'establishment_bffacc_return',
                       'establishment_before_fixed_fee_accumulated_return_below_benchmark_lower': 'establishment_bffacc_return_below_benchmark_lower',
                       'establishment_before_fixed_fee_accumulated_return_benchmark_lower_deviation': 'establishment_bffacc_return_benchmark_lower_deviation',
                       'establishment_before_fixed_fee_accumulated_return_benchmark_upper_deviation': 'establishment_bffacc_return_benchmark_upper_deviation'}
            ndatas = datas.rename(columns=columns)
            SaveBeforeFixedFeeAccumulatedReturnData(tags, ndatas, product_id, new_db)
        elif tags == "before_fixed_fee_annualized_simple_return_table":
            columns = {'seven_day_before_fixed_fee_annualized_simple_return': 'seven_day_bffann_simple_return',
                       'seven_day_before_fixed_fee_annualized_simple_return_below_benchmark_lower': 'seven_day_bffann_simple_return_below_benchmark_lower',
                       'seven_day_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation': 'seven_day_bffann_simple_return_benchmark_lower_deviation',
                       'seven_day_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation': 'seven_day_bffann_simple_return_benchmark_upper_deviation',
                       'month_before_fixed_fee_annualized_simple_return': 'month_bffann_simple_return',
                       'month_before_fixed_fee_annualized_simple_return_below_benchmark_lower': 'month_bffann_simple_return_below_benchmark_lower',
                       'month_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation': 'month_bffann_simple_return_benchmark_lower_deviation',
                       'month_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation': 'month_bffann_simple_return_benchmark_upper_deviation',
                       'quarter_before_fixed_fee_annualized_simple_return': 'quarter_bffann_simple_return',
                       'quarter_before_fixed_fee_annualized_simple_return_below_benchmark_lower': 'quarter_bffann_simple_return_below_benchmark_lower',
                       'quarter_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation': 'quarter_bffann_simple_return_benchmark_lower_deviation',
                       'quarter_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation': 'quarter_bffann_simple_return_benchmark_upper_deviation',
                       'half_before_fixed_fee_annualized_simple_return': 'half_bffann_simple_return',
                       'half_before_fixed_fee_annualized_simple_return_below_benchmark_lower': 'half_bffann_simple_return_below_benchmark_lower',
                       'half_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation': 'half_bffann_simple_return_benchmark_lower_deviation',
                       'half_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation': 'half_bffann_simple_return_benchmark_upper_deviation',
                       'one_year_before_fixed_fee_annualized_simple_return': 'one_year_bffann_simple_return',
                       'one_year_before_fixed_fee_annualized_simple_return_below_benchmark_lower': 'one_year_bffann_simple_return_below_benchmark_lower',
                       'one_year_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation': 'one_year_bffann_simple_return_benchmark_lower_deviation',
                       'one_year_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation': 'one_year_bffann_simple_return_benchmark_upper_deviation',
                       'two_year_before_fixed_fee_annualized_simple_return': 'two_year_bffann_simple_return',
                       'two_year_before_fixed_fee_annualized_simple_return_below_benchmark_lower': 'two_year_bffann_simple_return_below_benchmark_lower',
                       'two_year_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation': 'two_year_bffann_simple_return_benchmark_lower_deviation',
                       'two_year_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation': 'two_year_bffann_simple_return_benchmark_upper_deviation',
                       'three_year_before_fixed_fee_annualized_simple_return': 'three_year_bffann_simple_return',
                       'three_year_before_fixed_fee_annualized_simple_return_below_benchmark_lower': 'three_year_bffann_simple_return_below_benchmark_lower',
                       'three_year_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation': 'three_year_bffann_simple_return_benchmark_lower_dev',
                       'three_year_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation': 'three_year_bffann_simple_return_benchmark_upper_dev',
                       'this_quarter_before_fixed_fee_annualized_simple_return': 'this_quarter_bffann_simple_return',
                       'this_quarter_before_fixed_fee_annualized_simple_return_below_benchmark_lower': 'this_quarter_bffann_simple_return_below_benchmark_lower',
                       'this_quarter_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation': 'this_quarter_bffann_simple_return_benchmark_lower_dev',
                       'this_quarter_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation': 'this_quarter_bffann_simple_return_benchmark_upper_dev',
                       'this_year_before_fixed_fee_annualized_simple_return': 'this_year_bffann_simple_return',
                       'this_year_before_fixed_fee_annualized_simple_return_below_benchmark_lower': 'this_year_bffann_simple_return_below_benchmark_lower',
                       'this_year_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation': 'this_year_bffann_simple_return_benchmark_lower_deviation',
                       'this_year_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation': 'this_year_bffann_simple_return_benchmark_upper_deviation',
                       'establishment_before_fixed_fee_annualized_simple_return': 'establishment_bffann_simple_return',
                       'establishment_before_fixed_fee_annualized_simple_return_below_benchmark_lower': 'establishment_bffann_simple_return_below_benchmark_lower',
                       'establishment_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation': 'establishment_bffann_simple_return_benchmark_lower_dev',
                       'establishment_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation': 'establishment_bffann_simple_return_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveBeforeFixedFeeAnnualizedSimpleReturnData(tags, ndatas, product_id, new_db)
        elif tags == "before_fixed_fee_annualized_compound_return_table":
            columns = {
                'seven_day_before_fixed_fee_annualized_compound_return_below_benchmark_lower': 'seven_day_bffann_compound_return_below_benchmark_lower',
                'seven_day_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation': 'seven_day_bffann_compound_return_benchmark_lower_dev',
                'seven_day_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation': 'seven_day_bffann_compound_return_benchmark_upper_dev',
                'month_before_fixed_fee_annualized_compound_return': 'month_bffann_compound_return',
                'month_before_fixed_fee_annualized_compound_return_below_benchmark_lower': 'month_bffann_compound_return_below_benchmark_lower',
                'month_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation': 'month_bffann_compound_return_benchmark_lower_dev',
                'month_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation': 'month_bffann_compound_return_benchmark_upper_dev',
                'quarter_before_fixed_fee_annualized_compound_return': 'quarter_bffann_compound_return',
                'quarter_before_fixed_fee_annualized_compound_return_below_benchmark_lower': 'quarter_bffann_compound_return_below_benchmark_lower',
                'quarter_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation': 'quarter_bffann_compound_return_benchmark_lower_dev',
                'quarter_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation': 'quarter_bffann_compound_return_benchmark_upper_dev',
                'half_before_fixed_fee_annualized_compound_return': 'half_bffann_compound_return',
                'half_before_fixed_fee_annualized_compound_return_below_benchmark_lower': 'half_bffann_compound_return_below_benchmark_lower',
                'half_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation': 'half_bffann_compound_return_benchmark_lower_deviation',
                'half_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation': 'half_bffann_compound_return_benchmark_upper_deviation',
                'one_year_before_fixed_fee_annualized_compound_return': 'one_year_bffann_compound_return',
                'one_year_before_fixed_fee_annualized_compound_return_below_benchmark_lower': 'one_year_bffann_compound_return_below_benchmark_lower',
                'one_year_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation': 'one_year_bffann_compound_return_benchmark_lower_dev',
                'one_year_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation': 'one_year_bffann_compound_return_benchmark_upper_dev',
                'two_year_before_fixed_fee_annualized_compound_return': 'two_year_bffann_compound_return',
                'two_year_before_fixed_fee_annualized_compound_return_below_benchmark_lower': 'two_year_bffann_compound_return_below_benchmark_lower',
                'two_year_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation': 'two_year_bffann_compound_return_benchmark_lower_dev',
                'two_year_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation': 'two_year_bffann_compound_return_benchmark_upper_dev',
                'three_year_before_fixed_fee_annualized_compound_return': 'three_year_bffann_compound_return',
                'three_year_before_fixed_fee_annualized_compound_return_below_benchmark_lower': 'three_year_bffann_compound_return_below_benchmark_lower',
                'three_year_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation': 'three_year_bffann_compound_return_benchmark_lower_dev',
                'three_year_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation': 'three_year_bffann_compound_return_benchmark_upper_dev',
                'this_quarter_before_fixed_fee_annualized_compound_return': 'this_quarter_bffann_compound_return',
                'this_quarter_before_fixed_fee_annualized_compound_return_below_benchmark_lower': 'this_quarter_bffann_compound_return_below_benchmark_lower',
                'this_quarter_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation': 'this_quarter_bffann_compound_return_benchmark_lower_dev',
                'this_quarter_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation': 'this_quarter_bffann_compound_return_benchmark_upper_dev',
                'this_year_before_fixed_fee_annualized_compound_return': 'this_year_bffann_compound_return',
                'this_year_before_fixed_fee_annualized_compound_return_below_benchmark_lower': 'this_year_bffann_compound_return_below_benchmark_lower',
                'this_year_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation': 'this_year_bffann_compound_return_benchmark_lower_dev',
                'this_year_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation': 'this_year_bffann_compound_return_benchmark_upper_dev',
                'establishment_before_fixed_fee_annualized_compound_return': 'establishment_bffann_compound_return',
                'establishment_before_fixed_fee_annualized_compound_return_below_benchmark_lower': 'establishment_bffann_compound_return_below_benchmark_lower',
                'establishment_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation': 'establishment_bffann_compound_return_benchmark_lower_dev',
                'establishment_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation': 'establishment_bffann_compound_return_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveBeforeFixedFeeAnnualizedCompoundReturnData(tags, ndatas, product_id, new_db)
        elif tags == "excess_return_seven_day_basis_table":
            columns = {'seven_day_annualized_simple_risk_free_return': 'seven_day_ann_simple_risk_free_return',
                       'seven_day_annualized_simple_return': 'seven_day_ann_simple_return',
                       'seven_day_annualized_simple_excess_return': 'seven_day_ann_simple_excess_return',
                       'seven_day_annualized_simple_return_benchmark_lower': 'seven_day_ann_simple_return_benchmark_lower',
                       'seven_day_annualized_simple_return_benchmark_upper': 'seven_day_ann_simple_return_benchmark_upper',
                       'seven_day_annualized_simple_excess_return_benchmark_lower': 'seven_day_ann_simple_excess_return_benchmark_lower',
                       'seven_day_annualized_simple_excess_return_benchmark_upper': 'seven_day_ann_simple_excess_return_benchmark_upper',
                       'seven_day_annualized_simple_return_market': 'seven_day_ann_simple_return_market',
                       'seven_day_annualized_simple_excess_return_market': 'seven_day_ann_simple_excess_return_market'}
            ndatas = datas.rename(columns=columns)
            SaveExcessReturnSevenDayBasisData(tags, ndatas, product_id, new_db)
        elif tags == "beta_seven_day_basis_table1":
            columns = {'seven_day_beta_benchmark_lower_deviation': 'seven_day_beta_benchmark_lower_dev',
                       'seven_day_beta_benchmark_upper_deviation': 'seven_day_beta_benchmark_upper_dev',
                       'month_beta_benchmark_lower_deviation': 'month_beta_benchmark_lower_dev',
                       'month_beta_benchmark_upper_deviation': 'month_beta_benchmark_upper_dev',
                       'quarter_beta_benchmark_lower_deviation': 'quarter_beta_benchmark_lower_dev',
                       'quarter_beta_benchmark_upper_deviation': 'quarter_beta_benchmark_upper_dev',
                       'half_beta_benchmark_lower_deviation': 'half_beta_benchmark_lower_dev',
                       'half_beta_benchmark_upper_deviation': 'half_beta_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveBetaSevenDayBasis1Data(tags, ndatas, product_id, new_db)
        elif tags == "beta_seven_day_basis_table2":
            columns = {'one_year_beta_benchmark_lower_deviation': 'one_year_beta_benchmark_lower_dev',
                       'one_year_beta_benchmark_upper_deviation': 'one_year_beta_benchmark_upper_dev',
                       'two_year_beta_benchmark_lower_deviation': 'two_year_beta_benchmark_lower_dev',
                       'two_year_beta_benchmark_upper_deviation': 'two_year_beta_benchmark_upper_dev',
                       'three_year_beta_benchmark_lower_deviation': 'three_year_beta_benchmark_lower_dev',
                       'three_year_beta_benchmark_upper_deviation': 'three_year_beta_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveBetaSevenDayBasis2Data(tags, ndatas, product_id, new_db)
        elif tags == "beta_seven_day_basis_table3":
            columns = {'this_month_beta_benchmark_lower_deviation': 'this_month_beta_benchmark_lower_dev',
                       'this_month_beta_benchmark_upper_deviation': 'this_month_beta_benchmark_upper_dev',
                       'this_quarter_beta_benchmark_lower_deviation': 'this_quarter_beta_benchmark_lower_dev',
                       'this_quarter_beta_benchmark_upper_deviation': 'this_quarter_beta_benchmark_upper_dev',
                       'this_year_beta_benchmark_lower_deviation': 'this_year_beta_benchmark_lower_dev',
                       'this_year_beta_benchmark_upper_deviation': 'this_year_beta_benchmark_upper_dev',
                       'establishment_beta_benchmark_lower_deviation': 'establishment_beta_benchmark_lower_dev',
                       'establishment_beta_benchmark_upper_deviation': 'establishment_beta_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveBetaSevenDayBasis3Data(tags, ndatas, product_id, new_db)
        elif tags == "jensen_seven_day_basis_table1":
            columns = {'seven_day_alpha_benchmark_lower_deviation': 'seven_day_alpha_benchmark_lower_dev',
                       'seven_day_alpha_benchmark_upper_deviation': 'seven_day_alpha_benchmark_upper_dev',
                       'month_alpha_benchmark_lower_deviation': 'month_alpha_benchmark_lower_dev',
                       'month_alpha_benchmark_upper_deviation': 'month_alpha_benchmark_upper_dev',
                       'quarter_alpha_benchmark_lower_deviation': 'quarter_alpha_benchmark_lower_dev',
                       'quarter_alpha_benchmark_upper_deviation': 'quarter_alpha_benchmark_upper_dev',
                       'half_alpha_benchmark_lower_deviation': 'half_alpha_benchmark_lower_dev',
                       'half_alpha_benchmark_upper_deviation': 'half_alpha_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveJensenSevenDayBasis1Data(tags, ndatas, product_id, new_db)
        elif tags == "jensen_seven_day_basis_table2":
            columns = {'one_year_alpha_benchmark_lower_deviation': 'one_year_alpha_benchmark_lower_dev',
                       'one_year_alpha_benchmark_upper_deviation': 'one_year_alpha_benchmark_upper_dev',
                       'two_year_alpha_benchmark_lower_deviation': 'two_year_alpha_benchmark_lower_dev',
                       'two_year_alpha_benchmark_upper_deviation': 'two_year_alpha_benchmark_upper_dev',
                       'three_year_alpha_benchmark_lower_deviation': 'three_year_alpha_benchmark_lower_dev',
                       'three_year_alpha_benchmark_upper_deviation': 'three_year_alpha_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveJensenSevenDayBasis2Data(tags, ndatas, product_id, new_db)
        elif tags == "jensen_seven_day_basis_table3":
            columns = {'this_month_alpha_benchmark_lower_deviation': 'this_month_alpha_benchmark_lower_dev',
                       'this_month_alpha_benchmark_upper_deviation': 'this_month_alpha_benchmark_upper_dev',
                       'this_quarter_alpha_benchmark_lower_deviation': 'this_quarter_alpha_benchmark_lower_dev',
                       'this_quarter_alpha_benchmark_upper_deviation': 'this_quarter_alpha_benchmark_upper_dev',
                       'this_year_alpha_benchmark_lower_deviation': 'this_year_alpha_benchmark_lower_dev',
                       'this_year_alpha_benchmark_upper_deviation': 'this_year_alpha_benchmark_upper_dev',
                       'establishment_alpha_benchmark_lower_deviation': 'establishment_alpha_benchmark_lower_dev',
                       'establishment_alpha_benchmark_upper_deviation': 'establishment_alpha_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveJensenSevenDayBasis3Data(tags, ndatas, product_id, new_db)
        elif tags == "tracking_error_seven_day_basis_table1":
            columns = {
                'seven_day_tracking_error_benchmark_lower_deviation': 'seven_day_tracking_error_benchmark_lower_dev',
                'seven_day_tracking_error_benchmark_upper_deviation': 'seven_day_tracking_error_benchmark_upper_dev',
                'month_tracking_error_benchmark_lower_deviation': 'month_tracking_error_benchmark_lower_dev',
                'month_tracking_error_benchmark_upper_deviation': 'month_tracking_error_benchmark_upper_dev',
                'quarter_tracking_error_benchmark_lower_deviation': 'quarter_tracking_error_benchmark_lower_dev',
                'quarter_tracking_error_benchmark_upper_deviation': 'quarter_tracking_error_benchmark_upper_dev',
                'half_tracking_error_benchmark_lower_deviation': 'half_tracking_error_benchmark_lower_dev',
                'half_tracking_error_benchmark_upper_deviation': 'half_tracking_error_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveTrackingErrorSevenDayBasis1Data(tags, ndatas, product_id, new_db)
        elif tags == "tracking_error_seven_day_basis_table2":
            columns = {
                'one_year_tracking_error_benchmark_lower_deviation': 'one_year_tracking_error_benchmark_lower_dev',
                'one_year_tracking_error_benchmark_upper_deviation': 'one_year_tracking_error_benchmark_upper_dev',
                'two_year_tracking_error_benchmark_lower_deviation': 'two_year_tracking_error_benchmark_lower_dev',
                'two_year_tracking_error_benchmark_upper_deviation': 'two_year_tracking_error_benchmark_upper_dev',
                'three_year_tracking_error_benchmark_lower_deviation': 'three_year_tracking_error_benchmark_lower_dev',
                'three_year_tracking_error_benchmark_upper_deviation': 'three_year_tracking_error_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveTrackingErrorSevenDayBasis2Data(tags, ndatas, product_id, new_db)
        elif tags == "tracking_error_seven_day_basis_table3":
            columns = {
                'this_month_tracking_error_benchmark_lower_deviation': 'this_month_tracking_error_benchmark_lower_dev',
                'this_month_tracking_error_benchmark_upper_deviation': 'this_month_tracking_error_benchmark_upper_dev',
                'this_quarter_tracking_error_benchmark_lower_deviation': 'this_quarter_tracking_error_benchmark_lower_dev',
                'this_quarter_tracking_error_benchmark_upper_deviation': 'this_quarter_tracking_error_benchmark_upper_dev',
                'this_year_tracking_error_benchmark_lower_deviation': 'this_year_tracking_error_benchmark_lower_dev',
                'this_year_tracking_error_benchmark_upper_deviation': 'this_year_tracking_error_benchmark_upper_dev',
                'establishment_tracking_error_benchmark_lower_deviation': 'establishment_tracking_error_benchmark_lower_dev',
                'establishment_tracking_error_benchmark_upper_deviation': 'establishment_tracking_error_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveTrackingErrorSevenDayBasis3Data(tags, ndatas, product_id, new_db)
        elif tags == "information_ratio_seven_day_basis_table1":
            columns = {'seven_day_information_ratio': 'seven_day_info_ratio',
                       'seven_day_information_ratio_benchmark_lower': 'seven_day_info_ratio_benchmark_lower',
                       'seven_day_information_ratio_benchmark_upper': 'seven_day_info_ratio_benchmark_upper',
                       'seven_day_information_ratio_below_benchmark_lower': 'seven_day_info_ratio_below_benchmark_lower',
                       'seven_day_information_ratio_benchmark_lower_deviation': 'seven_day_info_ratio_benchmark_lower_dev',
                       'seven_day_information_ratio_benchmark_upper_deviation': 'seven_day_info_ratio_benchmark_upper_dev',
                       'month_information_ratio': 'month_info_ratio',
                       'month_information_ratio_benchmark_lower': 'month_info_ratio_benchmark_lower',
                       'month_information_ratio_benchmark_upper': 'month_info_ratio_benchmark_upper',
                       'month_information_ratio_below_benchmark_lower': 'month_info_ratio_below_benchmark_lower',
                       'month_information_ratio_benchmark_lower_deviation': 'month_info_ratio_benchmark_lower_dev',
                       'month_information_ratio_benchmark_upper_deviation': 'month_info_ratio_benchmark_upper_dev',
                       'quarter_information_ratio': 'quarter_info_ratio',
                       'quarter_information_ratio_benchmark_lower': 'quarter_info_ratio_benchmark_lower',
                       'quarter_information_ratio_benchmark_upper': 'quarter_info_ratio_benchmark_upper',
                       'quarter_information_ratio_below_benchmark_lower': 'quarter_info_ratio_below_benchmark_lower',
                       'quarter_information_ratio_benchmark_lower_deviation': 'quarter_info_ratio_benchmark_lower_dev',
                       'quarter_information_ratio_benchmark_upper_deviation': 'quarter_info_ratio_benchmark_upper_dev',
                       'half_information_ratio': 'half_info_ratio',
                       'half_information_ratio_benchmark_lower': 'half_info_ratio_benchmark_lower',
                       'half_information_ratio_benchmark_upper': 'half_info_ratio_benchmark_upper',
                       'half_information_ratio_below_benchmark_lower': 'half_info_ratio_below_benchmark_lower',
                       'half_information_ratio_benchmark_lower_deviation': 'half_info_ratio_benchmark_lower_dev',
                       'half_information_ratio_benchmark_upper_deviation': 'half_info_ratio_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveInformationRatioSevenDayBasis1Data(tags, ndatas, product_id, new_db)
        elif tags == "information_ratio_seven_day_basis_table2":
            columns = {'one_year_information_ratio': 'one_year_info_ratio',
                       'one_year_information_ratio_benchmark_lower': 'one_year_info_ratio_benchmark_lower',
                       'one_year_information_ratio_benchmark_upper': 'one_year_info_ratio_benchmark_upper',
                       'one_year_information_ratio_below_benchmark_lower': 'one_year_info_ratio_below_benchmark_lower',
                       'one_year_information_ratio_benchmark_lower_deviation': 'one_year_info_ratio_benchmark_lower_dev',
                       'one_year_information_ratio_benchmark_upper_deviation': 'one_year_info_ratio_benchmark_upper_dev',
                       'two_year_information_ratio': 'two_year_info_ratio',
                       'two_year_information_ratio_benchmark_lower': 'two_year_info_ratio_benchmark_lower',
                       'two_year_information_ratio_benchmark_upper': 'two_year_info_ratio_benchmark_upper',
                       'two_year_information_ratio_below_benchmark_lower': 'two_year_info_ratio_below_benchmark_lower',
                       'two_year_information_ratio_benchmark_lower_deviation': 'two_year_info_ratio_benchmark_lower_dev',
                       'two_year_information_ratio_benchmark_upper_deviation': 'two_year_info_ratio_benchmark_upper_dev',
                       'three_year_information_ratio': 'three_year_info_ratio',
                       'three_year_information_ratio_benchmark_lower': 'three_year_info_ratio_benchmark_lower',
                       'three_year_information_ratio_benchmark_upper': 'three_year_info_ratio_benchmark_upper',
                       'three_year_information_ratio_below_benchmark_lower': 'three_year_info_ratio_below_benchmark_lower',
                       'three_year_information_ratio_benchmark_lower_deviation': 'three_year_info_ratio_benchmark_lower_dev',
                       'three_year_information_ratio_benchmark_upper_deviation': 'three_year_info_ratio_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveInformationRatioSevenDayBasis2Data(tags, ndatas, product_id, new_db)
        elif tags == "information_ratio_seven_day_basis_table3":
            columns = {'this_month_information_ratio': 'this_month_info_ratio',
                       'this_month_information_ratio_benchmark_lower': 'this_month_info_ratio_benchmark_lower',
                       'this_month_information_ratio_benchmark_upper': 'this_month_info_ratio_benchmark_upper',
                       'this_month_information_ratio_below_benchmark_lower': 'this_month_info_ratio_below_benchmark_lower',
                       'this_month_information_ratio_benchmark_lower_deviation': 'this_month_info_ratio_benchmark_lower_dev',
                       'this_month_information_ratio_benchmark_upper_deviation': 'this_month_info_ratio_benchmark_upper_dev',
                       'this_quarter_information_ratio': 'this_quarter_info_ratio',
                       'this_quarter_information_ratio_benchmark_lower': 'this_quarter_info_ratio_benchmark_lower',
                       'this_quarter_information_ratio_benchmark_upper': 'this_quarter_info_ratio_benchmark_upper',
                       'this_quarter_information_ratio_below_benchmark_lower': 'this_quarter_info_ratio_below_benchmark_lower',
                       'this_quarter_information_ratio_benchmark_lower_deviation': 'this_quarter_info_ratio_benchmark_lower_dev',
                       'this_quarter_information_ratio_benchmark_upper_deviation': 'this_quarter_info_ratio_benchmark_upper_dev',
                       'this_year_information_ratio': 'this_year_info_ratio',
                       'this_year_information_ratio_benchmark_lower': 'this_year_info_ratio_benchmark_lower',
                       'this_year_information_ratio_benchmark_upper': 'this_year_info_ratio_benchmark_upper',
                       'this_year_information_ratio_below_benchmark_lower': 'this_year_info_ratio_below_benchmark_lower',
                       'this_year_information_ratio_benchmark_lower_deviation': 'this_year_info_ratio_benchmark_lower_dev',
                       'this_year_information_ratio_benchmark_upper_deviation': 'this_year_info_ratio_benchmark_upper_dev',
                       'establishment_information_ratio': 'establishment_info_ratio',
                       'establishment_information_ratio_benchmark_lower': 'establishment_info_ratio_benchmark_lower',
                       'establishment_information_ratio_benchmark_upper': 'establishment_info_ratio_benchmark_upper',
                       'establishment_information_ratio_below_benchmark_lower': 'establishment_info_ratio_below_benchmark_lower',
                       'establishment_information_ratio_benchmark_lower_deviation': 'establishment_info_ratio_benchmark_lower_dev',
                       'establishment_information_ratio_benchmark_upper_deviation': 'establishment_info_ratio_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveInformationRatioSevenDayBasis3Data(tags, ndatas, product_id, new_db)
        elif tags == "seven_day_supplement_table":
            columns = {'seven_day_volatility_benchmark_lower_deviation': 'seven_day_volatility_benchmark_lower_dev',
                       'seven_day_volatility_benchmark_upper_deviation': 'seven_day_volatility_benchmark_upper_dev',
                       'seven_day_downward_volatility': 'seven_day_down_vol',
                       'seven_day_downward_volatility_benchmark_lower': 'seven_day_down_vol_benchmark_lower',
                       'seven_day_downward_volatility_benchmark_upper': 'seven_day_down_vol_benchmark_upper',
                       'seven_day_downward_volatility_below_benchmark_lower': 'seven_day_down_vol_below_benchmark_lower',
                       'seven_day_downward_volatility_benchmark_lower_deviation': 'seven_day_down_vol_benchmark_lower_dev',
                       'seven_day_downward_volatility_benchmark_upper_deviation': 'seven_day_down_vol_benchmark_upper_dev',
                       'seven_day_sharpe_benchmark_lower_deviation': 'seven_day_sharpe_benchmark_lower_dev',
                       'seven_day_sharpe_benchmark_upper_deviation': 'seven_day_sharpe_benchmark_upper_dev',
                       'seven_day_sortino_benchmark_lower_deviation': 'seven_day_sortino_benchmark_lower_dev',
                       'seven_day_sortino_benchmark_upper_deviation': 'seven_day_sortino_benchmark_upper_dev',
                       'seven_day_calmar_benchmark_lower_deviation': 'seven_day_calmar_benchmark_lower_dev',
                       'seven_day_calmar_benchmark_upper_deviation': 'seven_day_calmar_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveSevenDaySupplementData(tags, ndatas, product_id, new_db)
        elif tags == "this_month_supplement_return_table":
            columns = {
                'this_month_accumulated_return_benchmark_lower_deviation': 'this_month_accumulated_return_benchmark_lower_dev',
                'this_month_accumulated_return_benchmark_upper_deviation': 'this_month_accumulated_return_benchmark_upper_dev',
                'this_month_annualized_simple_return': 'this_month_ann_simple_return',
                'this_month_annualized_simple_return_benchmark_lower': 'this_month_ann_simple_return_benchmark_lower',
                'this_month_annualized_simple_return_benchmark_upper': 'this_month_ann_simple_return_benchmark_upper',
                'this_month_annualized_simple_return_below_benchmark_lower': 'this_month_ann_simple_return_below_benchmark_lower',
                'this_month_annualized_simple_return_benchmark_lower_deviation': 'this_month_ann_simple_return_benchmark_lower_dev',
                'this_month_annualized_simple_return_benchmark_upper_deviation': 'this_month_ann_simple_return_benchmark_upper_dev',
                'this_month_annualized_compound_return': 'this_month_ann_compound_return',
                'this_month_annualized_compound_return_benchmark_lower': 'this_month_ann_compound_return_benchmark_lower',
                'this_month_annualized_compound_return_benchmark_upper': 'this_month_ann_compound_return_benchmark_upper',
                'this_month_annualized_compound_return_below_benchmark_lower': 'this_month_ann_compound_return_below_benchmark_lower',
                'this_month_annualized_compound_return_benchmark_lower_deviation': 'this_month_ann_compound_return_benchmark_lower_dev',
                'this_month_annualized_compound_return_benchmark_upper_deviation': 'this_month_ann_compound_return_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveThisMonthSupplementReturnData(tags, ndatas, product_id, new_db)
        elif tags == "this_month_supplement_before_fixed_fee_return_table":
            columns = {'this_month_before_fixed_fee_accumulated_return': 'this_month_bffacc_return',
                       'this_month_accumulated_return_benchmark_lower_deviation': 'this_month_accumulated_return_benchmark_lower_dev',
                       'this_month_accumulated_return_benchmark_upper_deviation': 'this_month_accumulated_return_benchmark_upper_dev',
                       'this_month_before_fixed_fee_annualized_simple_return': 'this_month_bffann_simple_return',
                       'this_month_annualized_simple_return_benchmark_lower': 'this_month_ann_simple_return_benchmark_lower',
                       'this_month_annualized_simple_return_benchmark_upper': 'this_month_ann_simple_return_benchmark_upper',
                       'this_month_annualized_simple_return_below_benchmark_lower': 'this_month_ann_simple_return_below_benchmark_lower',
                       'this_month_annualized_simple_return_benchmark_lower_deviation': 'this_month_ann_simple_return_benchmark_lower_dev',
                       'this_month_annualized_simple_return_benchmark_upper_deviation': 'this_month_ann_simple_return_benchmark_upper_dev',
                       'this_month_before_fixed_fee_annualized_compound_return': 'this_month_bffann_compound_return',
                       'this_month_annualized_compound_return_benchmark_lower': 'this_month_ann_compound_return_benchmark_lower',
                       'this_month_annualized_compound_return_benchmark_upper': 'this_month_ann_compound_return_benchmark_upper',
                       'this_month_annualized_compound_return_below_benchmark_lower': 'this_month_ann_compound_return_below_benchmark_lower',
                       'this_month_annualized_compound_return_benchmark_lower_deviation': 'this_month_ann_compound_return_benchmark_lower_dev',
                       'this_month_annualized_compound_return_benchmark_upper_deviation': 'this_month_ann_compound_return_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveThisMonthSupplementBeforeFixedFeeReturnData(tags, ndatas, product_id, new_db)
        elif tags == "this_month_supplement_risk_table":
            columns = {
                'this_month_max_drawdown_benchmark_lower_deviation': 'this_month_max_drawdown_benchmark_lower_dev',
                'this_month_max_drawdown_benchmark_upper_deviation': 'this_month_max_drawdown_benchmark_upper_dev',
                'this_month_volatility_benchmark_lower_deviation': 'this_month_volatility_benchmark_lower_dev',
                'this_month_volatility_benchmark_upper_deviation': 'this_month_volatility_benchmark_upper_dev',
                'this_month_downward_volatility': 'this_month_down_vol',
                'this_month_downward_volatility_benchmark_lower': 'this_month_down_vol_benchmark_lower',
                'this_month_downward_volatility_benchmark_upper': 'this_month_down_vol_benchmark_upper',
                'this_month_downward_volatility_below_benchmark_lower': 'this_month_down_vol_below_benchmark_lower',
                'this_month_downward_volatility_benchmark_lower_deviation': 'this_month_down_vol_benchmark_lower_dev',
                'this_month_downward_volatility_benchmark_upper_deviation': 'this_month_down_vol_benchmark_upper_dev',
                'this_month_skewness_benchmark_lower_deviation': 'this_month_skewness_benchmark_lower_dev',
                'this_month_skewness_benchmark_upper_deviation': 'this_month_skewness_benchmark_upper_dev',
                'this_month_kurtosis_benchmark_lower_deviation': 'this_month_kurtosis_benchmark_lower_dev',
                'this_month_kurtosis_benchmark_upper_deviation': 'this_month_kurtosis_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveThisMonthSupplementRiskData(tags, ndatas, product_id, new_db)
        elif tags == "this_month_supplement_risk_adjust_return_table":
            columns = {'this_month_sharpe_benchmark_lower_deviation': 'this_month_sharpe_benchmark_lower_dev',
                       'this_month_sharpe_benchmark_upper_deviation': 'this_month_sharpe_benchmark_upper_dev',
                       'this_month_sortino_benchmark_lower_deviation': 'this_month_sortino_benchmark_lower_dev',
                       'this_month_sortino_benchmark_upper_deviation': 'this_month_sortino_benchmark_upper_dev',
                       'this_month_calmar_benchmark_lower_deviation': 'this_month_calmar_benchmark_lower_dev',
                       'this_month_calmar_benchmark_upper_deviation': 'this_month_calmar_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveThisMonthSupplementRiskAdjustReturnData(tags, ndatas, product_id, new_db)
        elif tags == "xinyin_customise_index_table":
            SaveXinyinCustomiseIndexData(tags, datas, product_id, new_db)
        elif tags == "open_period_return_table":
            columns = {
                'period_accumulated_return_benchmark_lower_deviation': 'period_accumulated_return_benchmark_lower_dev',
                'period_accumulated_return_benchmark_upper_deviation': 'period_accumulated_return_benchmark_upper_dev',
                'period_accumulated_return_benchmark_middle_deviation': 'period_accumulated_return_benchmark_middle_dev',
                'period_annualized_simple_return': 'period_ann_simple_return',
                'period_annualized_simple_return_benchmark_lower': 'period_ann_simple_return_benchmark_lower',
                'period_annualized_simple_return_benchmark_upper': 'period_ann_simple_return_benchmark_upper',
                'period_annualized_simple_return_benchmark_middle': 'period_ann_simple_return_benchmark_middle',
                'period_annualized_simple_return_below_benchmark_lower': 'period_ann_simple_return_below_benchmark_lower',
                'period_annualized_simple_return_below_benchmark_upper': 'period_ann_simple_return_below_benchmark_upper',
                'period_annualized_simple_return_below_benchmark_middle': 'period_ann_simple_return_below_benchmark_middle',
                'period_annualized_simple_return_benchmark_lower_deviation': 'period_ann_simple_return_benchmark_lower_dev',
                'period_annualized_simple_return_benchmark_upper_deviation': 'period_ann_simple_return_benchmark_upper_dev',
                'period_annualized_simple_return_benchmark_middle_deviation': 'period_ann_simple_return_benchmark_middle_dev',
                'period_annualized_compound_return': 'period_ann_compound_return',
                'period_annualized_compound_return_benchmark_lower': 'period_ann_compound_return_benchmark_lower',
                'period_annualized_compound_return_benchmark_upper': 'period_ann_compound_return_benchmark_upper',
                'period_annualized_compound_return_benchmark_middle': 'period_ann_compound_return_benchmark_middle',
                'period_annualized_compound_return_below_benchmark_lower': 'period_ann_compound_return_below_benchmark_lower',
                'period_annualized_compound_return_below_benchmark_upper': 'period_ann_compound_return_below_benchmark_upper',
                'period_annualized_compound_return_below_benchmark_middle': 'period_ann_compound_return_below_benchmark_middle',
                'period_annualized_compound_return_benchmark_lower_deviation': 'period_ann_compound_return_benchmark_lower_dev',
                'period_annualized_compound_return_benchmark_upper_deviation': 'period_ann_compound_return_benchmark_upper_dev',
                'period_annualized_compound_return_benchmark_middle_deviation': 'period_ann_compound_return_benchmark_middle_dev'}
            ndatas = datas.rename(columns=columns)
            SaveOpenPeriodReturnData(tags, ndatas, product_id, new_db)
        elif tags == "open_period_before_fixed_fee_return_table":
            columns = {'period_before_fixed_fee_accumulated_return': 'period_bffacc_return',
                       'period_before_fixed_fee_accumulated_return_below_benchmark_lower': 'period_bffacc_return_below_benchmark_lower',
                       'period_before_fixed_fee_accumulated_return_below_benchmark_upper': 'period_bffacc_return_below_benchmark_upper',
                       'period_before_fixed_fee_accumulated_return_below_benchmark_middle': 'period_bffacc_return_below_benchmark_middle',
                       'period_before_fixed_fee_accumulated_return_benchmark_lower_deviation': 'period_bffacc_return_benchmark_lower_dev',
                       'period_before_fixed_fee_accumulated_return_benchmark_upper_deviation': 'period_bffacc_return_benchmark_upper_dev',
                       'period_before_fixed_fee_accumulated_return_benchmark_middle_deviation': 'period_bffacc_return_benchmark_middle_dev',
                       'period_before_fixed_fee_annualized_simple_return': 'period_bffann_simple_return',
                       'period_annualized_simple_return_benchmark_lower': 'period_ann_simple_return_benchmark_lower',
                       'period_annualized_simple_return_benchmark_upper': 'period_ann_simple_return_benchmark_upper',
                       'period_annualized_simple_return_benchmark_middle': 'period_ann_simple_return_benchmark_middle',
                       'period_before_fixed_fee_annualized_simple_return_below_benchmark_lower': 'period_bffann_simple_return_below_benchmark_lower',
                       'period_before_fixed_fee_annualized_simple_return_below_benchmark_upper': 'period_bffann_simple_return_below_benchmark_upper',
                       'period_before_fixed_fee_annualized_simple_return_below_benchmark_middle': 'period_bffann_simple_return_below_benchmark_middle',
                       'period_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation': 'period_bffann_simple_return_benchmark_lower_dev',
                       'period_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation': 'period_bffann_simple_return_benchmark_upper_dev',
                       'period_before_fixed_fee_annualized_simple_return_benchmark_middle_deviation': 'period_bffann_simple_return_benchmark_middle_dev',
                       'period_before_fixed_fee_annualized_compound_return': 'period_bffann_compound_return',
                       'period_annualized_compound_return_benchmark_lower': 'period_ann_compound_return_benchmark_lower',
                       'period_annualized_compound_return_benchmark_upper': 'period_ann_compound_return_benchmark_upper',
                       'period_annualized_compound_return_benchmark_middle': 'period_ann_compound_return_benchmark_middle',
                       'period_before_fixed_fee_annualized_compound_return_below_benchmark_lower': 'period_bffann_compound_return_below_benchmark_lower',
                       'period_before_fixed_fee_annualized_compound_return_below_benchmark_upper': 'period_bffann_compound_return_below_benchmark_upper',
                       'period_before_fixed_fee_annualized_compound_return_below_benchmark_middle': 'period_bffann_compound_return_below_benchmark_middle',
                       'period_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation': 'period_bffann_compound_return_benchmark_lower_dev',
                       'period_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation': 'period_bffann_compound_return_benchmark_upper_dev',
                       'period_before_fixed_fee_annualized_compound_return_benchmark_middle_deviation': 'period_bffann_compound_return_benchmark_middle_dev'}
            ndatas = datas.rename(columns=columns)
            SaveOpenPeriodBeforeFixedFeeReturnData(tags, ndatas, product_id, new_db)
        elif tags == "open_period_risk_table":
            columns = {'period_max_drawdown_benchmark_lower_deviation': 'period_max_drawdown_benchmark_lower_dev',
                       'period_max_drawdown_benchmark_upper_deviation': 'period_max_drawdown_benchmark_upper_dev',
                       'period_max_drawdown_benchmark_middle_deviation': 'period_max_drawdown_benchmark_middle_dev',
                       'period_volatility_benchmark_lower_deviation_seven_day_basis': 'period_volatility_benchmark_lower_dev_seven_day_basis',
                       'period_volatility_benchmark_upper_deviation_seven_day_basis': 'period_volatility_benchmark_upper_dev_seven_day_basis',
                       'period_volatility_benchmark_middle_deviation_seven_day_basis': 'period_volatility_benchmark_middle_dev_seven_day_basis',
                       'period_downward_volatility_seven_day_basis': 'period_down_vol_seven_day_basis',
                       'period_downward_volatility_benchmark_lower_seven_day_basis': 'period_down_vol_benchmark_lower_seven_day_basis',
                       'period_downward_volatility_benchmark_upper_seven_day_basis': 'period_down_vol_benchmark_upper_seven_day_basis',
                       'period_downward_volatility_benchmark_middle_seven_day_basis': 'period_down_vol_benchmark_middle_seven_day_basis',
                       'period_downward_volatility_below_benchmark_lower_seven_day_basis': 'period_down_vol_below_benchmark_lower_seven_day_basis',
                       'period_downward_volatility_below_benchmark_upper_seven_day_basis': 'period_down_vol_below_benchmark_upper_seven_day_basis',
                       'period_downward_volatility_below_benchmark_middle_seven_day_basis': 'period_down_vol_below_benchmark_middle_seven_day_basis',
                       'period_downward_volatility_benchmark_lower_deviation_seven_day_basis': 'period_down_vol_benchmark_lower_dev_seven_day_basis',
                       'period_downward_volatility_benchmark_upper_deviation_seven_day_basis': 'period_down_vol_benchmark_upper_dev_seven_day_basis',
                       'period_downward_volatility_benchmark_middle_deviation_seven_day_basis': 'period_down_vol_benchmark_middle_dev_seven_day_basis',
                       'period_skewness_benchmark_lower_deviation_seven_day_basis': 'period_skewness_benchmark_lower_dev_seven_day_basis',
                       'period_skewness_benchmark_upper_deviation_seven_day_basis': 'period_skewness_benchmark_upper_dev_seven_day_basis',
                       'period_skewness_benchmark_middle_deviation_seven_day_basis': 'period_skewness_benchmark_middle_dev_seven_day_basis',
                       'period_kurtosis_benchmark_lower_deviation_seven_day_basis': 'period_kurtosis_benchmark_lower_dev_seven_day_basis',
                       'period_kurtosis_benchmark_upper_deviation_seven_day_basis': 'period_kurtosis_benchmark_upper_dev_seven_day_basis',
                       'period_kurtosis_benchmark_middle_deviation_seven_day_basis': 'period_kurtosis_benchmark_middle_dev_seven_day_basis'}
            ndatas = datas.rename(columns=columns)
            SaveOpenPeriodRiskData(tags, ndatas, product_id, new_db)
        elif tags == "open_period_risk_adjust_return_table":
            columns = {
                'period_sharpe_seven_day_basis_benchmark_lower_deviation': 'period_sharpe_seven_day_basis_benchmark_lower_dev',
                'period_sharpe_seven_day_basis_benchmark_upper_deviation': 'period_sharpe_seven_day_basis_benchmark_upper_dev',
                'period_sortino_seven_day_basis_benchmark_lower_deviation': 'period_sortino_seven_day_basis_benchmark_lower_dev',
                'period_sortino_seven_day_basis_benchmark_upper_deviation': 'period_sortino_seven_day_basis_benchmark_upper_dev',
                'period_calmar_seven_day_basis_benchmark_lower_deviation': 'period_calmar_seven_day_basis_benchmark_lower_dev',
                'period_calmar_seven_day_basis_benchmark_upper_deviation': 'period_calmar_seven_day_basis_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveOpenPeriodRiskAdjustReturnData(tags, ndatas, product_id, new_db)
        elif tags == "open_period_information_ratio_table":
            columns = {
                'period_beta_seven_day_basis_benchmark_lower_deviation': 'period_beta_seven_day_basis_benchmark_lower_dev',
                'period_beta_seven_day_basis_benchmark_upper_deviation': 'period_beta_seven_day_basis_benchmark_upper_dev',
                'period_alpha_seven_day_basis_benchmark_lower_deviation': 'period_alpha_seven_day_basis_benchmark_lower_dev',
                'period_alpha_seven_day_basis_benchmark_upper_deviation': 'period_alpha_seven_day_basis_benchmark_upper_dev',
                'period_tracking_error_seven_day_basis_benchmark_lower_deviation': 'period_tracking_error_seven_day_basis_benchmark_lower_dev',
                'period_tracking_error_seven_day_basis_benchmark_upper_deviation': 'period_tracking_error_seven_day_basis_benchmark_upper_dev',
                'period_information_ratio_seven_day_basis': 'period_info_ratio_seven_day_basis',
                'period_information_ratio_benchmark_lower_seven_day_basis': 'period_info_ratio_benchmark_lower_seven_day_basis',
                'period_information_ratio_benchmark_upper_seven_day_basis': 'period_info_ratio_benchmark_upper_seven_day_basis',
                'period_information_ratio_seven_day_basis_below_benchmark_lower': 'period_info_ratio_seven_day_basis_below_benchmark_lower',
                'period_information_ratio_seven_day_basis_benchmark_lower_deviation': 'period_info_ratio_seven_day_basis_benchmark_lower_dev',
                'period_information_ratio_seven_day_basis_benchmark_upper_deviation': 'period_info_ratio_seven_day_basis_benchmark_upper_dev'}
            ndatas = datas.rename(columns=columns)
            SaveOpenPeriodInformationRatioData(tags, ndatas, product_id, new_db)
        elif tags == "open_period_index_table":
            SaveOpenPeriodIndexData(tags, datas, product_id, new_db)
        elif tags == "open_period_index2_table":
            SaveOpenPeriodIndex2Data(tags, datas, product_id, new_db)
        elif tags == "accumulated_return_table2":
            columns = {
                'seven_day_accumulated_return_benchmark_middle_deviation': 'seven_day_accumulated_return_benchmark_middle_dev',
                'month_accumulated_return_benchmark_middle_deviation': 'month_accumulated_return_benchmark_middle_dev',
                'quarter_accumulated_return_benchmark_middle_deviation': 'quarter_accumulated_return_benchmark_middle_dev',
                'half_accumulated_return_benchmark_middle_deviation': 'half_accumulated_return_benchmark_middle_dev',
                'one_year_accumulated_return_benchmark_middle_deviation': 'one_year_accumulated_return_benchmark_middle_dev',
                'two_year_accumulated_return_benchmark_middle_deviation': 'two_year_accumulated_return_benchmark_middle_dev',
                'three_year_accumulated_return_benchmark_middle_deviation': 'three_year_accumulated_return_benchmark_middle_dev',
                'this_month_accumulated_return_benchmark_middle_deviation': 'this_month_accumulated_return_benchmark_middle_dev',
                'this_quarter_accumulated_return_benchmark_middle_deviation': 'this_quarter_accumulated_return_benchmark_middle_dev',
                'this_year_accumulated_return_benchmark_middle_deviation': 'this_year_accumulated_return_benchmark_middle_dev',
                'establishment_accumulated_return_benchmark_middle_deviation': 'establishment_accumulated_return_benchmark_middle_dev'}
            ndatas = datas.rename(columns=columns)
            SaveAccumulatedReturn2Data(tags, ndatas, product_id, new_db)
        elif tags == "annualized_simple_return_table2":
            columns = {
                'seven_day_annualized_simple_return_benchmark_middle': 'seven_day_ann_simple_return_benchmark_middle',
                'seven_day_annualized_simple_return_below_benchmark_upper': 'seven_day_ann_simple_return_below_benchmark_upper',
                'seven_day_annualized_simple_return_below_benchmark_middle': 'seven_day_ann_simple_return_below_benchmark_middle',
                'seven_day_annualized_simple_return_benchmark_middle_deviation': 'seven_day_ann_simple_return_benchmark_middle_dev',
                'month_annualized_simple_return_benchmark_middle': 'month_ann_simple_return_benchmark_middle',
                'month_annualized_simple_return_below_benchmark_upper': 'month_ann_simple_return_below_benchmark_upper',
                'month_annualized_simple_return_below_benchmark_middle': 'month_ann_simple_return_below_benchmark_middle',
                'month_annualized_simple_return_benchmark_middle_deviation': 'month_ann_simple_return_benchmark_middle_dev',
                'quarter_annualized_simple_return_benchmark_middle': 'quarter_ann_simple_return_benchmark_middle',
                'quarter_annualized_simple_return_below_benchmark_upper': 'quarter_ann_simple_return_below_benchmark_upper',
                'quarter_annualized_simple_return_below_benchmark_middle': 'quarter_ann_simple_return_below_benchmark_middle',
                'quarter_annualized_simple_return_benchmark_middle_deviation': 'quarter_ann_simple_return_benchmark_middle_dev',
                'half_annualized_simple_return_benchmark_middle': 'half_ann_simple_return_benchmark_middle',
                'half_annualized_simple_return_below_benchmark_upper': 'half_ann_simple_return_below_benchmark_upper',
                'half_annualized_simple_return_below_benchmark_middle': 'half_ann_simple_return_below_benchmark_middle',
                'half_annualized_simple_return_benchmark_middle_deviation': 'half_ann_simple_return_benchmark_middle_dev',
                'one_year_annualized_simple_return_benchmark_middle': 'one_year_ann_simple_return_benchmark_middle',
                'one_year_annualized_simple_return_below_benchmark_upper': 'one_year_ann_simple_return_below_benchmark_upper',
                'one_year_annualized_simple_return_below_benchmark_middle': 'one_year_ann_simple_return_below_benchmark_middle',
                'one_year_annualized_simple_return_benchmark_middle_deviation': 'one_year_ann_simple_return_benchmark_middle_dev',
                'two_year_annualized_simple_return_benchmark_middle': 'two_year_ann_simple_return_benchmark_middle',
                'two_year_annualized_simple_return_below_benchmark_upper': 'two_year_ann_simple_return_below_benchmark_upper',
                'two_year_annualized_simple_return_below_benchmark_middle': 'two_year_ann_simple_return_below_benchmark_middle',
                'two_year_annualized_simple_return_benchmark_middle_deviation': 'two_year_ann_simple_return_benchmark_middle_dev',
                'three_year_annualized_simple_return_benchmark_middle': 'three_year_ann_simple_return_benchmark_middle',
                'three_year_annualized_simple_return_below_benchmark_upper': 'three_year_ann_simple_return_below_benchmark_upper',
                'three_year_annualized_simple_return_below_benchmark_middle': 'three_year_ann_simple_return_below_benchmark_middle',
                'three_year_annualized_simple_return_benchmark_middle_deviation': 'three_year_ann_simple_return_benchmark_middle_dev',
                'this_month_annualized_simple_return_benchmark_middle': 'this_month_ann_simple_return_benchmark_middle',
                'this_month_annualized_simple_return_below_benchmark_upper': 'this_month_ann_simple_return_below_benchmark_upper',
                'this_month_annualized_simple_return_below_benchmark_middle': 'this_month_ann_simple_return_below_benchmark_middle',
                'this_month_annualized_simple_return_benchmark_middle_deviation': 'this_month_ann_simple_return_benchmark_middle_dev',
                'this_quarter_annualized_simple_return_benchmark_middle': 'this_quarter_ann_simple_return_benchmark_middle',
                'this_quarter_annualized_simple_return_below_benchmark_upper': 'this_quarter_ann_simple_return_below_benchmark_upper',
                'this_quarter_annualized_simple_return_below_benchmark_middle': 'this_quarter_ann_simple_return_below_benchmark_middle',
                'this_quarter_annualized_simple_return_benchmark_middle_deviation': 'this_quarter_ann_simple_return_benchmark_middle_dev',
                'this_year_annualized_simple_return_benchmark_middle': 'this_year_ann_simple_return_benchmark_middle',
                'this_year_annualized_simple_return_below_benchmark_upper': 'this_year_ann_simple_return_below_benchmark_upper',
                'this_year_annualized_simple_return_below_benchmark_middle': 'this_year_ann_simple_return_below_benchmark_middle',
                'this_year_annualized_simple_return_benchmark_middle_deviation': 'this_year_ann_simple_return_benchmark_middle_dev',
                'establishment_annualized_simple_return_benchmark_middle': 'establishment_ann_simple_return_benchmark_middle',
                'establishment_annualized_simple_return_below_benchmark_upper': 'establishment_ann_simple_return_below_benchmark_upper',
                'establishment_annualized_simple_return_below_benchmark_middle': 'establishment_ann_simple_return_below_benchmark_middle',
                'establishment_annualized_simple_return_benchmark_middle_deviation': 'establishment_ann_simple_return_benchmark_middle_dev'}
            ndatas = datas.rename(columns=columns)
            SaveAnnualizedSimpleReturn2Data(tags, ndatas, product_id, new_db)
        elif tags == "annualized_compound_return_table2":
            columns = {
                'seven_day_annualized_compound_return_benchmark_middle': 'seven_day_ann_compound_return_benchmark_middle',
                'seven_day_annualized_compound_return_below_benchmark_upper': 'seven_day_ann_compound_return_below_benchmark_upper',
                'seven_day_annualized_compound_return_below_benchmark_middle': 'seven_day_ann_compound_return_below_benchmark_middle',
                'seven_day_annualized_compound_return_benchmark_middle_deviation': 'seven_day_ann_compound_return_benchmark_middle_dev',
                'month_annualized_compound_return_benchmark_middle': 'month_ann_compound_return_benchmark_middle',
                'month_annualized_compound_return_below_benchmark_upper': 'month_ann_compound_return_below_benchmark_upper',
                'month_annualized_compound_return_below_benchmark_middle': 'month_ann_compound_return_below_benchmark_middle',
                'month_annualized_compound_return_benchmark_middle_deviation': 'month_ann_compound_return_benchmark_middle_dev',
                'quarter_annualized_compound_return_benchmark_middle': 'quarter_ann_compound_return_benchmark_middle',
                'quarter_annualized_compound_return_below_benchmark_upper': 'quarter_ann_compound_return_below_benchmark_upper',
                'quarter_annualized_compound_return_below_benchmark_middle': 'quarter_ann_compound_return_below_benchmark_middle',
                'quarter_annualized_compound_return_benchmark_middle_deviation': 'quarter_ann_compound_return_benchmark_middle_dev',
                'half_annualized_compound_return_benchmark_middle': 'half_ann_compound_return_benchmark_middle',
                'half_annualized_compound_return_below_benchmark_upper': 'half_ann_compound_return_below_benchmark_upper',
                'half_annualized_compound_return_below_benchmark_middle': 'half_ann_compound_return_below_benchmark_middle',
                'half_annualized_compound_return_benchmark_middle_deviation': 'half_ann_compound_return_benchmark_middle_dev',
                'one_year_annualized_compound_return_benchmark_middle': 'one_year_ann_compound_return_benchmark_middle',
                'one_year_annualized_compound_return_below_benchmark_upper': 'one_year_ann_compound_return_below_benchmark_upper',
                'one_year_annualized_compound_return_below_benchmark_middle': 'one_year_ann_compound_return_below_benchmark_middle',
                'one_year_annualized_compound_return_benchmark_middle_deviation': 'one_year_ann_compound_return_benchmark_middle_dev',
                'two_year_annualized_compound_return_benchmark_middle': 'two_year_ann_compound_return_benchmark_middle',
                'two_year_annualized_compound_return_below_benchmark_upper': 'two_year_ann_compound_return_below_benchmark_upper',
                'two_year_annualized_compound_return_below_benchmark_middle': 'two_year_ann_compound_return_below_benchmark_middle',
                'two_year_annualized_compound_return_benchmark_middle_deviation': 'two_year_ann_compound_return_benchmark_middle_dev',
                'three_year_annualized_compound_return_benchmark_middle': 'three_year_ann_compound_return_benchmark_middle',
                'three_year_annualized_compound_return_below_benchmark_upper': 'three_year_ann_compound_return_below_benchmark_upper',
                'three_year_annualized_compound_return_below_benchmark_middle': 'three_year_ann_compound_return_below_benchmark_middle',
                'three_year_annualized_compound_return_benchmark_middle_deviation': 'three_year_ann_compound_return_benchmark_middle_dev',
                'this_month_annualized_compound_return_benchmark_middle': 'this_month_ann_compound_return_benchmark_middle',
                'this_month_annualized_compound_return_below_benchmark_upper': 'this_month_ann_compound_return_below_benchmark_upper',
                'this_month_annualized_compound_return_below_benchmark_middle': 'this_month_ann_compound_return_below_benchmark_middle',
                'this_month_annualized_compound_return_benchmark_middle_deviation': 'this_month_ann_compound_return_benchmark_middle_dev',
                'this_quarter_annualized_compound_return_benchmark_middle': 'this_quarter_ann_compound_return_benchmark_middle',
                'this_quarter_annualized_compound_return_below_benchmark_upper': 'this_quarter_ann_compound_return_below_benchmark_upper',
                'this_quarter_annualized_compound_return_below_benchmark_middle': 'this_quarter_ann_compound_return_below_benchmark_middle',
                'this_quarter_annualized_compound_return_benchmark_middle_deviation': 'this_quarter_ann_compound_return_benchmark_middle_dev',
                'this_year_annualized_compound_return_benchmark_middle': 'this_year_ann_compound_return_benchmark_middle',
                'this_year_annualized_compound_return_below_benchmark_upper': 'this_year_ann_compound_return_below_benchmark_upper',
                'this_year_annualized_compound_return_below_benchmark_middle': 'this_year_ann_compound_return_below_benchmark_middle',
                'this_year_annualized_compound_return_benchmark_middle_deviation': 'this_year_ann_compound_return_benchmark_middle_dev',
                'establishment_annualized_compound_return_benchmark_middle': 'establishment_ann_compound_return_benchmark_middle',
                'establishment_annualized_compound_return_below_benchmark_upper': 'establishment_ann_compound_return_below_benchmark_upper',
                'establishment_annualized_compound_return_below_benchmark_middle': 'establishment_ann_compound_return_below_benchmark_middle',
                'establishment_annualized_compound_return_benchmark_middle_deviation': 'establishment_ann_compound_return_benchmark_middle_dev'}
            ndatas = datas.rename(columns=columns)
            SaveAnnualizedCompoundReturn2Data(tags, ndatas, product_id, new_db)
        elif tags == "before_fixed_fee_accumulated_return_table2":
            columns = {
                'seven_day_before_fixed_fee_accumulated_return_below_benchmark_upper': 'seven_day_bffacc_return_below_benchmark_upper',
                'seven_day_before_fixed_fee_accumulated_return_below_benchmark_middle': 'seven_day_bffacc_return_below_benchmark_middle',
                'seven_day_before_fixed_fee_accumulated_return_benchmark_middle_deviation': 'seven_day_bffacc_return_benchmark_middle_dev',
                'month_before_fixed_fee_accumulated_return_below_benchmark_upper': 'month_bffacc_return_below_benchmark_upper',
                'month_before_fixed_fee_accumulated_return_below_benchmark_middle': 'month_bffacc_return_below_benchmark_middle',
                'month_before_fixed_fee_accumulated_return_benchmark_middle_deviation': 'month_bffacc_return_benchmark_middle_dev',
                'quarter_before_fixed_fee_accumulated_return_below_benchmark_upper': 'quarter_bffacc_return_below_benchmark_upper',
                'quarter_before_fixed_fee_accumulated_return_below_benchmark_middle': 'quarter_bffacc_return_below_benchmark_middle',
                'quarter_before_fixed_fee_accumulated_return_benchmark_middle_deviation': 'quarter_bffacc_return_benchmark_middle_dev',
                'half_before_fixed_fee_accumulated_return_below_benchmark_upper': 'half_bffacc_return_below_benchmark_upper',
                'half_before_fixed_fee_accumulated_return_below_benchmark_middle': 'half_bffacc_return_below_benchmark_middle',
                'half_before_fixed_fee_accumulated_return_benchmark_middle_deviation': 'half_bffacc_return_benchmark_middle_dev',
                'one_year_before_fixed_fee_accumulated_return_below_benchmark_upper': 'one_year_bffacc_return_below_benchmark_upper',
                'one_year_before_fixed_fee_accumulated_return_below_benchmark_middle': 'one_year_bffacc_return_below_benchmark_middle',
                'one_year_before_fixed_fee_accumulated_return_benchmark_middle_deviation': 'one_year_bffacc_return_benchmark_middle_dev',
                'two_year_before_fixed_fee_accumulated_return_below_benchmark_upper': 'two_year_bffacc_return_below_benchmark_upper',
                'two_year_before_fixed_fee_accumulated_return_below_benchmark_middle': 'two_year_bffacc_return_below_benchmark_middle',
                'two_year_before_fixed_fee_accumulated_return_benchmark_middle_deviation': 'two_year_bffacc_return_benchmark_middle_dev',
                'three_year_before_fixed_fee_accumulated_return_below_benchmark_upper': 'three_year_bffacc_return_below_benchmark_upper',
                'three_year_before_fixed_fee_accumulated_return_below_benchmark_middle': 'three_year_bffacc_return_below_benchmark_middle',
                'three_year_before_fixed_fee_accumulated_return_benchmark_middle_deviation': 'three_year_bffacc_return_benchmark_middle_dev',
                'this_month_before_fixed_fee_accumulated_return_below_benchmark_upper': 'this_month_bffacc_return_below_benchmark_upper',
                'this_month_before_fixed_fee_accumulated_return_below_benchmark_middle': 'this_month_bffacc_return_below_benchmark_middle',
                'this_month_before_fixed_fee_accumulated_return_benchmark_middle_deviation': 'this_month_bffacc_return_benchmark_middle_dev',
                'this_quarter_before_fixed_fee_accumulated_return_below_benchmark_upper': 'this_quarter_bffacc_return_below_benchmark_upper',
                'this_quarter_before_fixed_fee_accumulated_return_below_benchmark_middle': 'this_quarter_bffacc_return_below_benchmark_middle',
                'this_quarter_before_fixed_fee_accumulated_return_benchmark_middle_deviation': 'this_quarter_bffacc_return_benchmark_middle_dev',
                'this_year_before_fixed_fee_accumulated_return_below_benchmark_upper': 'this_year_bffacc_return_below_benchmark_upper',
                'this_year_before_fixed_fee_accumulated_return_below_benchmark_middle': 'this_year_bffacc_return_below_benchmark_middle',
                'this_year_before_fixed_fee_accumulated_return_benchmark_middle_deviation': 'this_year_bffacc_return_benchmark_middle_dev',
                'establishment_before_fixed_fee_accumulated_return_below_benchmark_upper': 'establishment_bffacc_return_below_benchmark_upper',
                'establishment_before_fixed_fee_accumulated_return_below_benchmark_middle': 'establishment_bffacc_return_below_benchmark_middle',
                'establishment_before_fixed_fee_accumulated_return_benchmark_middle_deviation': 'establishment_bffacc_return_benchmark_middle_dev'}
            ndatas = datas.rename(columns=columns)
            SaveBeforeFixedFeeAccumulatedReturn2Data(tags, ndatas, product_id, new_db)
        elif tags == "before_fixed_fee_annualized_simple_return_table2":
            columns = {
                'seven_day_annualized_simple_return_benchmark_middle': 'seven_day_ann_simple_return_benchmark_middle',
                'seven_day_before_fixed_fee_annualized_simple_return_below_benchmark_upper': 'seven_day_bffann_simple_return_below_benchmark_upper',
                'seven_day_before_fixed_fee_annualized_simple_return_below_benchmark_middle': 'seven_day_bffann_simple_return_below_benchmark_middle',
                'seven_day_before_fixed_fee_annualized_simple_return_benchmark_middle_deviation': 'seven_day_bffann_simple_return_benchmark_middle_dev',
                'month_annualized_simple_return_benchmark_middle': 'month_ann_simple_return_benchmark_middle',
                'month_before_fixed_fee_annualized_simple_return_below_benchmark_upper': 'month_bffann_simple_return_below_benchmark_upper',
                'month_before_fixed_fee_annualized_simple_return_below_benchmark_middle': 'month_bffann_simple_return_below_benchmark_middle',
                'month_before_fixed_fee_annualized_simple_return_benchmark_middle_deviation': 'month_bffann_simple_return_benchmark_middle_dev',
                'quarter_annualized_simple_return_benchmark_middle': 'quarter_ann_simple_return_benchmark_middle',
                'quarter_before_fixed_fee_annualized_simple_return_below_benchmark_upper': 'quarter_bffann_simple_return_below_benchmark_upper',
                'quarter_before_fixed_fee_annualized_simple_return_below_benchmark_middle': 'quarter_bffann_simple_return_below_benchmark_middle',
                'quarter_before_fixed_fee_annualized_simple_return_benchmark_middle_deviation': 'quarter_bffann_simple_return_benchmark_middle_dev',
                'half_annualized_simple_return_benchmark_middle': 'half_ann_simple_return_benchmark_middle',
                'half_before_fixed_fee_annualized_simple_return_below_benchmark_upper': 'half_bffann_simple_return_below_benchmark_upper',
                'half_before_fixed_fee_annualized_simple_return_below_benchmark_middle': 'half_bffann_simple_return_below_benchmark_middle',
                'half_before_fixed_fee_annualized_simple_return_benchmark_middle_deviation': 'half_bffann_simple_return_benchmark_middle_dev',
                'one_year_annualized_simple_return_benchmark_middle': 'one_year_ann_simple_return_benchmark_middle',
                'one_year_before_fixed_fee_annualized_simple_return_below_benchmark_upper': 'one_year_bffann_simple_return_below_benchmark_upper',
                'one_year_before_fixed_fee_annualized_simple_return_below_benchmark_middle': 'one_year_bffann_simple_return_below_benchmark_middle',
                'one_year_before_fixed_fee_annualized_simple_return_benchmark_middle_deviation': 'one_year_bffann_simple_return_benchmark_middle_dev',
                'two_year_annualized_simple_return_benchmark_middle': 'two_year_ann_simple_return_benchmark_middle',
                'two_year_before_fixed_fee_annualized_simple_return_below_benchmark_upper': 'two_year_bffann_simple_return_below_benchmark_upper',
                'two_year_before_fixed_fee_annualized_simple_return_below_benchmark_middle': 'two_year_bffann_simple_return_below_benchmark_middle',
                'two_year_before_fixed_fee_annualized_simple_return_benchmark_middle_deviation': 'two_year_bffann_simple_return_benchmark_middle_dev',
                'three_year_annualized_simple_return_benchmark_middle': 'three_year_ann_simple_return_benchmark_middle',
                'three_year_before_fixed_fee_annualized_simple_return_below_benchmark_upper': 'three_year_bffann_simple_return_below_benchmark_upper',
                'three_year_before_fixed_fee_annualized_simple_return_below_benchmark_middle': 'three_year_bffann_simple_return_below_benchmark_middle',
                'three_year_before_fixed_fee_annualized_simple_return_benchmark_middle_deviation': 'three_year_bffann_simple_return_benchmark_middle_dev',
                'this_month_annualized_simple_return_benchmark_middle': 'this_month_ann_simple_return_benchmark_middle',
                'this_month_before_fixed_fee_annualized_simple_return_below_benchmark_upper': 'this_month_bffann_simple_return_below_benchmark_upper',
                'this_month_before_fixed_fee_annualized_simple_return_below_benchmark_middle': 'this_month_bffann_simple_return_below_benchmark_middle',
                'this_month_before_fixed_fee_annualized_simple_return_benchmark_middle_deviation': 'this_month_bffann_simple_return_benchmark_middle_dev',
                'this_quarter_annualized_simple_return_benchmark_middle': 'this_quarter_ann_simple_return_benchmark_middle',
                'this_quarter_before_fixed_fee_annualized_simple_return_below_benchmark_upper': 'this_quarter_bffann_simple_return_below_benchmark_upper',
                'this_quarter_before_fixed_fee_annualized_simple_return_below_benchmark_middle': 'this_quarter_bffann_simple_return_below_benchmark_middle',
                'this_quarter_before_fixed_fee_annualized_simple_return_benchmark_middle_deviation': 'this_quarter_bffann_simple_return_benchmark_middle_dev',
                'this_year_annualized_simple_return_benchmark_middle': 'this_year_ann_simple_return_benchmark_middle',
                'this_year_before_fixed_fee_annualized_simple_return_below_benchmark_upper': 'this_year_bffann_simple_return_below_benchmark_upper',
                'this_year_before_fixed_fee_annualized_simple_return_below_benchmark_middle': 'this_year_bffann_simple_return_below_benchmark_middle',
                'this_year_before_fixed_fee_annualized_simple_return_benchmark_middle_deviation': 'this_year_bffann_simple_return_benchmark_middle_dev',
                'establishment_annualized_simple_return_benchmark_middle': 'establishment_ann_simple_return_benchmark_middle',
                'establishment_before_fixed_fee_annualized_simple_return_below_benchmark_upper': 'establishment_bffann_simple_return_below_benchmark_upper',
                'establishment_before_fixed_fee_annualized_simple_return_below_benchmark_middle': 'establishment_bffann_simple_return_below_benchmark_middle',
                'establishment_before_fixed_fee_annualized_simple_return_benchmark_middle_deviation': 'establishment_bffann_simple_return_benchmark_middle_dev'}
            ndatas = datas.rename(columns=columns)
            SaveBeforeFixedFeeAnnualizedSimpleReturn2Data(tags, ndatas, product_id, new_db)
        elif tags == "before_fixed_fee_annualized_compound_return_table2":
            columns = {
                'seven_day_annualized_compound_return_benchmark_middle': 'seven_day_ann_compound_return_benchmark_middle',
                'seven_day_before_fixed_fee_annualized_compound_return_below_benchmark_upper': 'seven_day_bffann_compound_return_below_benchmark_upper',
                'seven_day_before_fixed_fee_annualized_compound_return_below_benchmark_middle': 'seven_day_bffann_compound_return_below_benchmark_middle',
                'seven_day_before_fixed_fee_annualized_compound_return_benchmark_middle_deviation': 'seven_day_bffann_compound_return_benchmark_middle_dev',
                'month_annualized_compound_return_benchmark_middle': 'month_ann_compound_return_benchmark_middle',
                'month_before_fixed_fee_annualized_compound_return_below_benchmark_upper': 'month_bffann_compound_return_below_benchmark_upper',
                'month_before_fixed_fee_annualized_compound_return_below_benchmark_middle': 'month_bffann_compound_return_below_benchmark_middle',
                'month_before_fixed_fee_annualized_compound_return_benchmark_middle_deviation': 'month_bffann_compound_return_benchmark_middle_dev',
                'quarter_annualized_compound_return_benchmark_middle': 'quarter_ann_compound_return_benchmark_middle',
                'quarter_before_fixed_fee_annualized_compound_return_below_benchmark_upper': 'quarter_bffann_compound_return_below_benchmark_upper',
                'quarter_before_fixed_fee_annualized_compound_return_below_benchmark_middle': 'quarter_bffann_compound_return_below_benchmark_middle',
                'quarter_before_fixed_fee_annualized_compound_return_benchmark_middle_deviation': 'quarter_bffann_compound_return_benchmark_middle_dev',
                'half_annualized_compound_return_benchmark_middle': 'half_ann_compound_return_benchmark_middle',
                'half_before_fixed_fee_annualized_compound_return_below_benchmark_upper': 'half_bffann_compound_return_below_benchmark_upper',
                'half_before_fixed_fee_annualized_compound_return_below_benchmark_middle': 'half_bffann_compound_return_below_benchmark_middle',
                'half_before_fixed_fee_annualized_compound_return_benchmark_middle_deviation': 'half_bffann_compound_return_benchmark_middle_dev',
                'one_year_annualized_compound_return_benchmark_middle': 'one_year_ann_compound_return_benchmark_middle',
                'one_year_before_fixed_fee_annualized_compound_return_below_benchmark_upper': 'one_year_bffann_compound_return_below_benchmark_upper',
                'one_year_before_fixed_fee_annualized_compound_return_below_benchmark_middle': 'one_year_bffann_compound_return_below_benchmark_middle',
                'one_year_before_fixed_fee_annualized_compound_return_benchmark_middle_deviation': 'one_year_bffann_compound_return_benchmark_middle_dev',
                'two_year_annualized_compound_return_benchmark_middle': 'two_year_ann_compound_return_benchmark_middle',
                'two_year_before_fixed_fee_annualized_compound_return_below_benchmark_upper': 'two_year_bffann_compound_return_below_benchmark_upper',
                'two_year_before_fixed_fee_annualized_compound_return_below_benchmark_middle': 'two_year_bffann_compound_return_below_benchmark_middle',
                'two_year_before_fixed_fee_annualized_compound_return_benchmark_middle_deviation': 'two_year_bffann_compound_return_benchmark_middle_dev',
                'three_year_annualized_compound_return_benchmark_middle': 'three_year_ann_compound_return_benchmark_middle',
                'three_year_before_fixed_fee_annualized_compound_return_below_benchmark_upper': 'three_year_bffann_compound_return_below_benchmark_upper',
                'three_year_before_fixed_fee_annualized_compound_return_below_benchmark_middle': 'three_year_bffann_compound_return_below_benchmark_middle',
                'three_year_before_fixed_fee_annualized_compound_return_benchmark_middle_deviation': 'three_year_bffann_compound_return_benchmark_middle_dev',
                'this_month_annualized_compound_return_benchmark_middle': 'this_month_ann_compound_return_benchmark_middle',
                'this_month_before_fixed_fee_annualized_compound_return_below_benchmark_upper': 'this_month_bffann_compound_return_below_benchmark_upper',
                'this_month_before_fixed_fee_annualized_compound_return_below_benchmark_middle': 'this_month_bffann_compound_return_below_benchmark_middle',
                'this_month_before_fixed_fee_annualized_compound_return_benchmark_middle_deviation': 'this_month_bffann_compound_return_benchmark_middle_dev',
                'this_quarter_annualized_compound_return_benchmark_middle': 'this_quarter_ann_compound_return_benchmark_middle',
                'this_quarter_before_fixed_fee_annualized_compound_return_below_benchmark_upper': 'this_quarter_bffann_compound_return_below_benchmark_upper',
                'this_quarter_before_fixed_fee_annualized_compound_return_below_benchmark_middle': 'this_quarter_bffann_compound_return_below_benchmark_middle',
                'this_quarter_before_fixed_fee_annualized_compound_return_benchmark_middle_deviation': 'this_quarter_bffann_compound_return_benchmark_middle_dev',
                'this_year_annualized_compound_return_benchmark_middle': 'this_year_ann_compound_return_benchmark_middle',
                'this_year_before_fixed_fee_annualized_compound_return_below_benchmark_upper': 'this_year_bffann_compound_return_below_benchmark_upper',
                'this_year_before_fixed_fee_annualized_compound_return_below_benchmark_middle': 'this_year_bffann_compound_return_below_benchmark_middle',
                'this_year_before_fixed_fee_annualized_compound_return_benchmark_middle_deviation': 'this_year_bffann_compound_return_benchmark_middle_dev',
                'establishment_annualized_compound_return_benchmark_middle': 'establishment_ann_compound_return_benchmark_middle',
                'establishment_before_fixed_fee_annualized_compound_return_below_benchmark_upper': 'establishment_bffann_compound_return_below_benchmark_upper',
                'establishment_before_fixed_fee_annualized_compound_return_below_benchmark_middle': 'establishment_bffann_compound_return_below_benchmark_middle',
                'establishment_before_fixed_fee_annualized_compound_return_benchmark_middle_deviation': 'establishment_bffann_compound_return_benchmark_middle_dev'}
            ndatas = datas.rename(columns=columns)
            SaveBeforeFixedFeeAnnualizedCompoundReturn2Data(tags, ndatas, product_id, new_db)
        elif tags == "positive_return_table":
            SavePositiveReturnData(tags, datas, product_id, new_db)
        elif tags == "positive_return_benchmark_table":
            SavePositiveReturnBenchmarkData(tags, datas, product_id, new_db)
        elif tags == "positive_open_period_return_table":
            SavePositiveOpenPeriodReturnData(tags, datas, product_id, new_db)
        elif tags == "max_drawdown_table2":
            columns = {
                'seven_day_max_drawdown_benchmark_middle_deviation': 'seven_day_max_drawdown_benchmark_middle_dev',
                'month_max_drawdown_benchmark_middle_deviation': 'month_max_drawdown_benchmark_middle_dev',
                'quarter_max_drawdown_benchmark_middle_deviation': 'quarter_max_drawdown_benchmark_middle_dev',
                'half_max_drawdown_benchmark_middle_deviation': 'half_max_drawdown_benchmark_middle_dev',
                'one_year_max_drawdown_benchmark_middle_deviation': 'one_year_max_drawdown_benchmark_middle_dev',
                'two_year_max_drawdown_benchmark_middle_deviation': 'two_year_max_drawdown_benchmark_middle_dev',
                'three_year_max_drawdown_benchmark_middle_deviation': 'three_year_max_drawdown_benchmark_middle_dev',
                'this_month_max_drawdown_benchmark_middle_deviation': 'this_month_max_drawdown_benchmark_middle_dev',
                'this_quarter_max_drawdown_benchmark_middle_deviation': 'this_quarter_max_drawdown_benchmark_middle_dev',
                'this_year_max_drawdown_benchmark_middle_deviation': 'this_year_max_drawdown_benchmark_middle_dev',
                'establishment_max_drawdown_benchmark_middle_deviation': 'establishment_max_drawdown_benchmark_middle_dev'}
            ndatas = datas.rename(columns=columns)
            SaveMaxDrawdown2Data(tags, ndatas, product_id, new_db)
        elif tags == "volatility_seven_day_basis_table2":
            columns = {'seven_day_volatility_benchmark_middle_deviation': 'seven_day_volatility_benchmark_middle_dev',
                       'month_volatility_benchmark_middle_deviation': 'month_volatility_benchmark_middle_dev',
                       'quarter_volatility_benchmark_middle_deviation': 'quarter_volatility_benchmark_middle_dev',
                       'half_volatility_benchmark_middle_deviation': 'half_volatility_benchmark_middle_dev',
                       'one_year_volatility_benchmark_middle_deviation': 'one_year_volatility_benchmark_middle_dev',
                       'two_year_volatility_benchmark_middle_deviation': 'two_year_volatility_benchmark_middle_dev',
                       'three_year_volatility_benchmark_middle_deviation': 'three_year_volatility_benchmark_middle_dev',
                       'this_month_volatility_benchmark_middle_deviation': 'this_month_volatility_benchmark_middle_dev',
                       'this_quarter_volatility_benchmark_middle_deviation': 'this_quarter_volatility_benchmark_middle_dev',
                       'this_year_volatility_benchmark_middle_deviation': 'this_year_volatility_benchmark_middle_dev',
                       'establishment_volatility_benchmark_middle_deviation': 'establishment_volatility_benchmark_middle_dev'}
            ndatas = datas.rename(columns=columns)
            SaveVolatilitySevenDayBasis2Data(tags, ndatas, product_id, new_db)
        elif tags == "downward_volatility_seven_day_basis_table2":
            columns = {'seven_day_downward_volatility_benchmark_middle': 'seven_day_down_vol_benchmark_middle',
                       'seven_day_downward_volatility_below_benchmark_upper': 'seven_day_down_vol_below_benchmark_upper',
                       'seven_day_downward_volatility_below_benchmark_middle': 'seven_day_down_vol_below_benchmark_middle',
                       'seven_day_downward_volatility_benchmark_middle_deviation': 'seven_day_down_vol_benchmark_middle_dev',
                       'month_downward_volatility_benchmark_middle': 'month_down_vol_benchmark_middle',
                       'month_downward_volatility_below_benchmark_upper': 'month_down_vol_below_benchmark_upper',
                       'month_downward_volatility_below_benchmark_middle': 'month_down_vol_below_benchmark_middle',
                       'month_downward_volatility_benchmark_middle_deviation': 'month_down_vol_benchmark_middle_dev',
                       'quarter_downward_volatility_benchmark_middle': 'quarter_down_vol_benchmark_middle',
                       'quarter_downward_volatility_below_benchmark_upper': 'quarter_down_vol_below_benchmark_upper',
                       'quarter_downward_volatility_below_benchmark_middle': 'quarter_down_vol_below_benchmark_middle',
                       'quarter_downward_volatility_benchmark_middle_deviation': 'quarter_down_vol_benchmark_middle_dev',
                       'half_downward_volatility_benchmark_middle': 'half_down_vol_benchmark_middle',
                       'half_downward_volatility_below_benchmark_upper': 'half_down_vol_below_benchmark_upper',
                       'half_downward_volatility_below_benchmark_middle': 'half_down_vol_below_benchmark_middle',
                       'half_downward_volatility_benchmark_middle_deviation': 'half_down_vol_benchmark_middle_dev',
                       'one_year_downward_volatility_benchmark_middle': 'one_year_down_vol_benchmark_middle',
                       'one_year_downward_volatility_below_benchmark_upper': 'one_year_down_vol_below_benchmark_upper',
                       'one_year_downward_volatility_below_benchmark_middle': 'one_year_down_vol_below_benchmark_middle',
                       'one_year_downward_volatility_benchmark_middle_deviation': 'one_year_down_vol_benchmark_middle_dev',
                       'two_year_downward_volatility_benchmark_middle': 'two_year_down_vol_benchmark_middle',
                       'two_year_downward_volatility_below_benchmark_upper': 'two_year_down_vol_below_benchmark_upper',
                       'two_year_downward_volatility_below_benchmark_middle': 'two_year_down_vol_below_benchmark_middle',
                       'two_year_downward_volatility_benchmark_middle_deviation': 'two_year_down_vol_benchmark_middle_dev',
                       'three_year_downward_volatility_benchmark_middle': 'three_year_down_vol_benchmark_middle',
                       'three_year_downward_volatility_below_benchmark_upper': 'three_year_down_vol_below_benchmark_upper',
                       'three_year_downward_volatility_below_benchmark_middle': 'three_year_down_vol_below_benchmark_middle',
                       'three_year_downward_volatility_benchmark_middle_deviation': 'three_year_down_vol_benchmark_middle_dev',
                       'this_month_downward_volatility_benchmark_middle': 'this_month_down_vol_benchmark_middle',
                       'this_month_downward_volatility_below_benchmark_upper': 'this_month_down_vol_below_benchmark_upper',
                       'this_month_downward_volatility_below_benchmark_middle': 'this_month_down_vol_below_benchmark_middle',
                       'this_month_downward_volatility_benchmark_middle_deviation': 'this_month_down_vol_benchmark_middle_dev',
                       'this_quarter_downward_volatility_benchmark_middle': 'this_quarter_down_vol_benchmark_middle',
                       'this_quarter_downward_volatility_below_benchmark_upper': 'this_quarter_down_vol_below_benchmark_upper',
                       'this_quarter_downward_volatility_below_benchmark_middle': 'this_quarter_down_vol_below_benchmark_middle',
                       'this_quarter_downward_volatility_benchmark_middle_deviation': 'this_quarter_down_vol_benchmark_middle_dev',
                       'this_year_downward_volatility_benchmark_middle': 'this_year_down_vol_benchmark_middle',
                       'this_year_downward_volatility_below_benchmark_upper': 'this_year_down_vol_below_benchmark_upper',
                       'this_year_downward_volatility_below_benchmark_middle': 'this_year_down_vol_below_benchmark_middle',
                       'this_year_downward_volatility_benchmark_middle_deviation': 'this_year_down_vol_benchmark_middle_dev',
                       'establishment_downward_volatility_benchmark_middle': 'establishment_down_vol_benchmark_middle',
                       'establishment_downward_volatility_below_benchmark_upper': 'establishment_down_vol_below_benchmark_upper',
                       'establishment_downward_volatility_below_benchmark_middle': 'establishment_down_vol_below_benchmark_middle',
                       'establishment_downward_volatility_benchmark_middle_deviation': 'establishment_down_vol_benchmark_middle_dev'}
            ndatas = datas.rename(columns=columns)
            SaveDownwardVolatilitySevenDayBasis2Data(tags, ndatas, product_id, new_db)
        elif tags == "before_fixed_fee_annualized_daily_return_table":
            columns = {'before_fixed_fee_annualized_simple_daily_return': 'bffann_simple_daily_return',
                       'annualized_simple_daily_return_benchmark_lower': 'ann_simple_daily_return_benchmark_lower',
                       'annualized_simple_daily_return_benchmark_upper': 'ann_simple_daily_return_benchmark_upper',
                       'annualized_simple_daily_return_benchmark_middle': 'ann_simple_daily_return_benchmark_middle',
                       'annualized_simple_daily_return_below_benchmark_lower': 'ann_simple_daily_return_below_benchmark_lower',
                       'annualized_simple_daily_return_below_benchmark_upper': 'ann_simple_daily_return_below_benchmark_upper',
                       'annualized_simple_daily_return_below_benchmark_middle': 'ann_simple_daily_return_below_benchmark_middle',
                       'annualized_simple_daily_return_benchmark_lower_deviation': 'ann_simple_daily_return_benchmark_lower_dev',
                       'annualized_simple_daily_return_benchmark_upper_deviation': 'ann_simple_daily_return_benchmark_upper_dev',
                       'annualized_simple_daily_return_benchmark_middle_deviation': 'ann_simple_daily_return_benchmark_middle_dev',
                       'before_fixed_fee_annualized_compound_daily_return': 'bffann_compound_daily_return',
                       'annualized_compound_daily_return_benchmark_lower': 'ann_compound_daily_return_benchmark_lower',
                       'annualized_compound_daily_return_benchmark_upper': 'ann_compound_daily_return_benchmark_upper',
                       'annualized_compound_daily_return_benchmark_middle': 'ann_compound_daily_return_benchmark_middle',
                       'annualized_compound_daily_return_below_benchmark_lower': 'ann_compound_daily_return_below_benchmark_lower',
                       'annualized_compound_daily_return_below_benchmark_upper': 'ann_compound_daily_return_below_benchmark_upper',
                       'annualized_compound_daily_return_below_benchmark_middle': 'ann_compound_daily_return_below_benchmark_middle',
                       'annualized_compound_daily_return_benchmark_lower_deviation': 'ann_compound_daily_return_benchmark_lower_dev',
                       'annualized_compound_daily_return_benchmark_upper_deviation': 'ann_compound_daily_return_benchmark_upper_dev',
                       'annualized_compound_daily_return_benchmark_middle_deviation': 'ann_compound_daily_return_benchmark_middle_dev'}
            ndatas = datas.rename(columns=columns)
            SaveBeforeFixedFeeAnnualizedDailyReturnData(tags, ndatas, product_id, new_db)
        elif tags == "overcome_benchmark_ratio_table1":
            SaveOvercomeBenchmarkRatio1Data(tags, datas, product_id, new_db)
        elif tags == "overcome_benchmark_ratio_table2":
            SaveOvercomeBenchmarkRatio2Data(tags, datas, product_id, new_db)
        elif tags == "overcome_benchmark_ratio_table3":
            SaveOvercomeBenchmarkRatio3Data(tags, datas, product_id, new_db)
        elif tags == "open_period_overcome_benchmark_ratio_table":
            SaveOpenPeriodOvercomeBenchmarkRatioData(tags, datas, product_id, new_db)
        elif tags == "net_value_under_one_ratio_table1":
            columns = {'seven_day_net_value_under_one_ratio': 'seven_day_net_worth_break_rate',
                       'seven_day_accumulated_net_value_under_one_ratio': 'seven_day_accumulated_net_break_rate',
                       'month_net_value_under_one_ratio': 'month_net_worth_break_rate',
                       'month_accumulated_net_value_under_one_ratio': 'month_accumulated_net_break_rate',
                       'quarter_net_value_under_one_ratio': 'quarter_net_worth_break_rate',
                       'quarter_accumulated_net_value_under_one_ratio': 'quarter_accumulated_net_break_rate',
                       'half_net_value_under_one_ratio': 'half_net_worth_break_rate',
                       'half_accumulated_net_value_under_one_ratio': 'half_accumulated_net_break_rate'}
            ndatas = datas.rename(columns=columns)
            SaveNetValueUnderOneRatio1Data(tags, ndatas, product_id, new_db)
        elif tags == "net_value_under_one_ratio_table2":
            columns = {'one_year_net_value_under_one_ratio': 'one_year_net_worth_break_rate',
                       'one_year_accumulated_net_value_under_one_ratio': 'one_year_accumulated_net_break_rate',
                       'two_year_net_value_under_one_ratio': 'two_year_net_worth_break_rate',
                       'two_year_accumulated_net_value_under_one_ratio': 'two_year_accumulated_net_break_rate',
                       'three_year_net_value_under_one_ratio': 'three_year_net_worth_break_rate',
                       'three_year_accumulated_net_value_under_one_ratio': 'three_year_accumulated_net_break_rate'}
            ndatas = datas.rename(columns=columns)
            SaveNetValueUnderOneRatio2Data(tags, ndatas, product_id, new_db)
        elif tags == "net_value_under_one_ratio_table3":
            columns = {'this_month_net_value_under_one_ratio': 'this_month_net_worth_break_rate',
                       'this_month_accumulated_net_value_under_one_ratio': 'this_month_accumulated_net_break_rate',
                       'this_quarter_net_value_under_one_ratio': 'this_quarter_net_worth_break_rate',
                       'this_quarter_accumulated_net_value_under_one_ratio': 'this_quarter_accumulated_net_break_rate',
                       'this_year_net_value_under_one_ratio': 'this_year_net_worth_break_rate',
                       'this_year_accumulated_net_value_under_one_ratio': 'this_year_accumulated_net_break_rate',
                       'establishment_net_value_under_one_ratio': 'establishment_net_worth_break_rate',
                       'establishment_accumulated_net_value_under_one_ratio': 'establishment_accumulated_net_break_rate'}
            ndatas = datas.rename(columns=columns)
            SaveNetValueUnderOneRatio3Data(tags, ndatas, product_id, new_db)
        elif tags == "open_period_net_value_under_one_ratio_table":
            columns = {'period_net_value_under_one_ratio': 'period_net_worth_break_rate',
                       'period_accumulated_net_value_under_one_ratio': 'period_accumulated_net_break_rate'}
            ndatas = datas.rename(columns=columns)
            SaveOpenPeriodNetValueUnderOneRatioData(tags, ndatas, product_id, new_db)
        else:
            print("没有找到对应的tags:", tags)
    # 这种情况下是没有入库函数进行的报错
    except Exception as e:
        pass
    # 如果替换列名
    if ndatas.empty:
        # 设置新的列名列表
        columns_list_new = columns_list_old
    # 如果替换了列名
    else:
        # 如果已经有ndata_s
        columns_list_new = ndatas.columns.tolist()
    # 设置对应的DataFrame
    df = pd.DataFrame(data={'代码列名': columns_list_old, '数据库列名': columns_list_new})
    # 添加列
    df.insert(0, '表名', tags)
    # 添加到总体的列表里
    table_list.append(df)


def Consumer():
    """
    消费者
    :return:
    """
    while True:
        try:
            # product_id = FromRedisReadProductId()
            # 设置测试的product_id
            product_ids = {
                # '本季以来收益率异常': 'e9fb3794cd41431bb6c13f4a2e9c925d',
                # '计算结果不为0，但是数据库为0': '0030a5c98fc843839833f59d498aad34',
                # "'NoneType' object has no attribute 'Get_Original_Net_Value'": '00743cd9a8ea4a41af88afba2047b31f',
                # "Neither `start` nor `end` can be NaT": 'ed167081645d4217b94909950903c709',
                # "object of type 'NoneType' has no len()1": '0d3d0e1d57074e31b0d687ca1d738994',
                # "object of type 'NoneType' has no len()2": '34ac71ac79454da590f20532a3252962',
                # "object of type 'NoneType' has no len()3": '32cd1dc48ba24f1d8d30f3114abb4faf',
                # "object of type 'NoneType' has no len()4": '7841a5efe6bf46a4b9b67e1ae64fcf9b',
                # "object of type 'NoneType' has no len()5": '0153e04611834ba58f661ce766d1c3e9',
                # "object of type 'NoneType' has no len()6": '58c19921b49141429cd3e67d6d8cd116',
                # "object of type 'NoneType' has no len()7": 'a3851ff35c98477d825ee7fef82a3339',
                # '数值型和范围型': '02a18ad4873144eabd0a6ed848ee76f5',
                # '开放式单一利率型': '00372b3c24b14c0ebad33b0b1083b2cf',
                '开放式债券指数型': '000e0987072d40dc886556784254f9b3',
                # '开放式股票指数型': '000a9e4bf7b849caa3324e3037ccfa49',
            }
            for name, product_id in product_ids.items():
                start_time = time.time()
                # use_dict = {'product_id': product_id}
                # product_ids = product_id.split(',')
                Business(product_id)
                end_time = time.time()
                print("product_id:", product_id, "计算时间：", end_time - start_time)
            # 如果列表不为空
            if table_list:
                # 合并成结果
                result = pd.concat(table_list)
                # 输出到Excel表
                result.to_excel('数据映射表.xlsx')
        except Exception as e:
            print("Consumer:", e)


def Business(product_id):
    """
    对单一产品的计算结果
    :param product_id: str, 产品product_id
    :return: dict, 保存结果的内容
    """
    product_ids = product_id
    # 设置通用的字典
    use_dict = {'product_id': product_id}
    # 第一步，创建指标计算类
    use_text = 'index_calculator'
    index_calculator = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        Index_Calculator_module.IndexCalculator)(product_id=product_id)
    # 第二步，创建每日增长率表
    use_text = 'daily_growth_table'
    daily_growth_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Daily_Growth_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("daily_growth_table", daily_growth_table, product_ids)
    # ------------------------------------------------------------

    # 第三步，创建累计收益率表
    use_text = 'accumulated_return_table'
    accumulated_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Accumulated_Return_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("accumulated_return_table", accumulated_return_table, product_ids)
    # ------------------------------------------------------------

    # 第四步，创建插值净值表
    use_text = 'interpolate_net_value_table'
    interpolate_net_value_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Interpolate_Net_Value_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("interpolate_value_table", interpolate_net_value_table, product_ids)
    # ------------------------------------------------------------

    # 第五步，计算年化单利收益率表
    use_text = 'annualized_simple_return_table'
    annualized_simple_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Annualized_Simple_Return_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("annualized_simple_return_table", annualized_simple_return_table, product_ids)
    # ------------------------------------------------------------

    # 第六步，计算年化复利收益率表
    use_text = 'annualized_compound_return_table'
    annualized_compound_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Annualized_Compound_Return_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("annualized_compound_return_table", annualized_compound_return_table, product_ids)
    # ------------------------------------------------------------

    # 第七步，计算每日年化收益率
    use_text = 'annualized_daily_return_table'
    annualized_daily_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Annualized_Daily_Return_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("annualized_daily_return_table", annualized_daily_return_table, product_ids)
    # ------------------------------------------------------------

    """
    新增表
    """
    # 第八步，计算最大回撤时间表
    use_text = 'max_drawdown_time_table'
    max_drawdown_time_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Max_Drawdown_Time_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("max_drawdown_time_table", max_drawdown_time_table, product_ids)
    # ------------------------------------------------------------

    # 第九步，计算最大回撤表
    use_text = 'max_drawdown_table'
    max_drawdown_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Max_Drawdown_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("max_drawdown_table", max_drawdown_table, product_ids)
    # ------------------------------------------------------------

    # 第十步，计算波动率表
    use_text = 'volatility_seven_day_basis_table'
    volatility_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Volatility_Seven_Day_Basis_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("volatility_seven_day_basis_table", volatility_seven_day_basis_table, product_ids)
    # ------------------------------------------------------------

    # 第十一步，计算下行波动率表
    use_text = 'downward_volatility_seven_day_basis_table'
    downward_volatility_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Downward_Volatility_Seven_Day_Basis_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("downward_volatility_seven_day_basis_table", downward_volatility_seven_day_basis_table, product_ids)
    # ------------------------------------------------------------

    # 第十二步，计算偏度表
    use_text = 'skewness_seven_day_basis_table1-3'
    skewness_seven_day_basis_table1, skewness_seven_day_basis_table2, skewness_seven_day_basis_table3 = mydb_module.Try_Except2(
        use_dict=use_dict, text=use_text, num=3)(index_calculator.Create_Skewness_Seven_Day_Basis_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("skewness_seven_day_basis_table1", skewness_seven_day_basis_table1, product_ids)
    SaveData("skewness_seven_day_basis_table2", skewness_seven_day_basis_table2, product_ids)
    SaveData("skewness_seven_day_basis_table3", skewness_seven_day_basis_table3, product_ids)
    # ------------------------------------------------------------

    # 第十三步，计算峰度表
    use_text = 'kurtosis_seven_day_basis_table1-3'
    kurtosis_seven_day_basis_table1, kurtosis_seven_day_basis_table2, kurtosis_seven_day_basis_table3 = mydb_module.Try_Except2(
        use_dict=use_dict, text=use_text, num=3)(index_calculator.Create_Kurtosis_Seven_Day_Basis_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("kurtosis_seven_day_basis_table1", kurtosis_seven_day_basis_table1, product_ids)
    SaveData("kurtosis_seven_day_basis_table2", kurtosis_seven_day_basis_table2, product_ids)
    SaveData("kurtosis_seven_day_basis_table3", kurtosis_seven_day_basis_table3, product_ids)
    # ------------------------------------------------------------

    # 第十四步，计算7日年化收益率不同统计周期的均值
    use_text = 'sharpe_seven_day_basis_table'
    sharpe_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Sharpe_Seven_Day_Basis_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("sharpe_seven_day_basis_table", sharpe_seven_day_basis_table, product_ids)
    # ------------------------------------------------------------

    # 第十五步，计算索提诺比率
    use_text = 'sortino_seven_day_basis_table'
    sortino_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Sortino_Seven_Day_Basis_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("sortino_seven_day_basis_table", sortino_seven_day_basis_table, product_ids)
    # ------------------------------------------------------------

    # 第十六步，计算卡码比率表
    use_text = 'calmar_seven_day_basis_table1-3'
    calmar_seven_day_basis_table1, calmar_seven_day_basis_table2, calmar_seven_day_basis_table3 = \
        mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(
            index_calculator.Create_Calmar_Seven_Day_Basis_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("calmar_seven_day_basis_table1", calmar_seven_day_basis_table1, product_ids)
    SaveData("calmar_seven_day_basis_table2", calmar_seven_day_basis_table2, product_ids)
    SaveData("calmar_seven_day_basis_table3", calmar_seven_day_basis_table3, product_ids)
    # ------------------------------------------------------------

    # 第十七步，计算固定费前累计收益率表
    use_text = 'before_fixed_fee_accumulated_return_table'
    before_fixed_fee_accumulated_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Before_Fixed_Fee_Accumulated_Return_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("before_fixed_fee_accumulated_return_table", before_fixed_fee_accumulated_return_table, product_ids)
    # ------------------------------------------------------------

    # 第十八步，计算固定费前年化单利收益率表
    use_text = 'before_fixed_fee_annualized_simple_return_table'
    before_fixed_fee_annualized_simple_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Before_Fixed_Fee_Annualized_Simple_Return_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("before_fixed_fee_annualized_simple_return_table", before_fixed_fee_annualized_simple_return_table,
             product_ids)
    # ------------------------------------------------------------

    # 第十九步，计算固定费前年化复利收益率表
    use_text = 'before_fixed_fee_annualized_compound_return'
    before_fixed_fee_annualized_compound_return_table = mydb_module.Try_Except2(
        use_dict=use_dict, text=use_text)(
        index_calculator.Create_Before_Fixed_Fee_Annualized_Compound_Return_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("before_fixed_fee_annualized_compound_return_table", before_fixed_fee_annualized_compound_return_table,
             product_ids)
    # ------------------------------------------------------------

    # 第二十步，计算7日年化收益率的超额收益率表
    use_text = 'excess_return_seven_day_basis_table'
    excess_return_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Excess_Return_Seven_Day_Basis_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("excess_return_seven_day_basis_table", excess_return_seven_day_basis_table, product_ids)
    # ------------------------------------------------------------

    # 第二十一步，计算beta值表
    use_text = 'beta_seven_day_basis_table1-3'
    beta_seven_day_basis_table1, beta_seven_day_basis_table2, beta_seven_day_basis_table3 = mydb_module.Try_Except2(
        use_dict=use_dict, text=use_text, num=3)(
        index_calculator.Create_Beta_Seven_Day_Basis_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("beta_seven_day_basis_table1", beta_seven_day_basis_table1, product_ids)
    SaveData("beta_seven_day_basis_table2", beta_seven_day_basis_table2, product_ids)
    SaveData("beta_seven_day_basis_table3", beta_seven_day_basis_table3, product_ids)
    # ------------------------------------------------------------

    # 第二十二步，计算Jensen Alpha表
    use_text = 'jensen_seven_day_basis_table1-3'
    jensen_seven_day_basis_table1, jensen_seven_day_basis_table2, jensen_seven_day_basis_table3 = mydb_module.Try_Except2(
        use_dict=use_dict, text=use_text, num=3)(
        index_calculator.Create_Jensen_Seven_Day_Basis_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("jensen_seven_day_basis_table1", jensen_seven_day_basis_table1, product_ids)
    SaveData("jensen_seven_day_basis_table2", jensen_seven_day_basis_table2, product_ids)
    SaveData("jensen_seven_day_basis_table3", jensen_seven_day_basis_table3, product_ids)
    # ------------------------------------------------------------

    # 第二十三步，计算跟踪误差表
    use_text = 'tracking_error_seven_day_basis_table1-3'
    tracking_error_seven_day_basis_table1, tracking_error_seven_day_basis_table2, tracking_error_seven_day_basis_table3 = mydb_module.Try_Except2(
        use_dict=use_dict, text=use_text, num=3)(
        index_calculator.Create_Tracking_Error_Seven_Day_Basis_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("tracking_error_seven_day_basis_table1", tracking_error_seven_day_basis_table1, product_ids)
    SaveData("tracking_error_seven_day_basis_table2", tracking_error_seven_day_basis_table2, product_ids)
    SaveData("tracking_error_seven_day_basis_table3", tracking_error_seven_day_basis_table3, product_ids)
    # ------------------------------------------------------------

    # 第二十四步，计算信息比率表
    use_text = 'information_ratio_seven_day_basis_table1-3'
    information_ratio_seven_day_basis_table1, information_ratio_seven_day_basis_table2, information_ratio_seven_day_basis_table3 = mydb_module.Try_Except2(
        use_dict=use_dict, text=use_text, num=3)(
        index_calculator.Create_Information_Ratio_Seven_Day_Basis_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("information_ratio_seven_day_basis_table1", information_ratio_seven_day_basis_table1, product_ids)
    SaveData("information_ratio_seven_day_basis_table2", information_ratio_seven_day_basis_table2, product_ids)
    SaveData("information_ratio_seven_day_basis_table3", information_ratio_seven_day_basis_table3, product_ids)
    # ------------------------------------------------------------

    # 第二十五步，计算近7日指标的补充表
    use_text = 'seven_day_supplement_table'
    seven_day_supplement_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Seven_Day_Supplement_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("seven_day_supplement_table", seven_day_supplement_table, product_ids)
    # ------------------------------------------------------------

    # 第二十六步，计算本月以来的指标补充表
    use_text = 'this_month_supplement_table1-4'
    (this_month_supplement_return_table, this_month_supplement_before_fixed_fee_return_table,
     this_month_supplement_risk_table, this_month_supplement_risk_adjust_return_table) = \
        mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=4)(
            index_calculator.Create_This_Month_Supplement_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("this_month_supplement_return_table", this_month_supplement_return_table, product_ids)
    SaveData("this_month_supplement_before_fixed_fee_return_table", this_month_supplement_before_fixed_fee_return_table,
             product_ids)
    SaveData("this_month_supplement_risk_table", this_month_supplement_risk_table, product_ids)
    SaveData("this_month_supplement_risk_adjust_return_table", this_month_supplement_risk_adjust_return_table,
             product_ids)
    # ------------------------------------------------------------

    # 第二十七步，计算兴银定制的9个月以来的指标
    use_text = 'xinyin_customise_index_table'
    xinyin_customise_index_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Xingyin_Customise_Index_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("xinyin_customise_index_table", xinyin_customise_index_table, product_ids)
    # ------------------------------------------------------------

    """
    新增表
    """
    # 第二十八步，计算投资周期最大回撤表
    use_text = 'open_period_max_drawdown_table'
    open_period_max_drawdown_table = \
        mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Open_Period_Max_Drawdown_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("open_period_max_drawdown_table", open_period_max_drawdown_table, product_ids)
    # ------------------------------------------------------------

    # 第二十九步，计算投资周期指标表
    use_text = 'open_period_index_table1-5'
    (open_period_return_table, open_period_before_fixed_fee_return_table,
     open_period_risk_table, open_period_risk_adjust_return_table,
     open_period_information_ratio_table) = \
        mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=5)(
            index_calculator.Create_Open_Period_Index_Table)()
    openPeriodIndex1_1 = pd.DataFrame()
    openPeriodIndex1_2 = pd.DataFrame()
    openPeriodIndex1_3 = pd.DataFrame()
    openPeriodIndex1_4 = pd.DataFrame()
    openPeriodIndex2_1 = pd.DataFrame()
    openPeriodIndex2_2 = pd.DataFrame()
    if not open_period_return_table.empty:
        openPeriodIndex1_1 = open_period_return_table[['product_id'
            , 'calculate_date'
            , 'valid'
            , 'create_time'
            , 'update_time'
            , 'period_start_date'
            , 'period_end_date'
            , 'period_accumulated_return'
            , 'period_accumulated_return_benchmark_lower'
            , 'period_accumulated_return_benchmark_upper'
            , 'period_accumulated_return_below_benchmark_lower'
            , 'period_accumulated_return_benchmark_lower_deviation'
            , 'period_accumulated_return_benchmark_upper_deviation'
            , 'period_annualized_simple_return'
            , 'period_annualized_simple_return_benchmark_lower'
            , 'period_annualized_simple_return_benchmark_upper'
            , 'period_annualized_simple_return_below_benchmark_lower'
            , 'period_annualized_simple_return_benchmark_lower_deviation'
            , 'period_annualized_simple_return_benchmark_upper_deviation'
            , 'period_annualized_compound_return'
            , 'period_annualized_compound_return_benchmark_lower'
            , 'period_annualized_compound_return_benchmark_upper'
            , 'period_annualized_compound_return_below_benchmark_lower'
            , 'period_annualized_compound_return_benchmark_lower_deviation'
            , 'period_annualized_compound_return_benchmark_upper_deviation']]
    if not open_period_risk_table.empty:
        openPeriodIndex1_2 = open_period_risk_table[['period_max_drawdown'
            , 'period_max_drawdown_benchmark_lower'
            , 'period_max_drawdown_benchmark_upper'
            , 'period_max_drawdown_below_benchmark_lower'
            , 'period_max_drawdown_benchmark_lower_deviation'
            , 'period_max_drawdown_benchmark_upper_deviation'
            , 'period_volatility_seven_day_basis'
            , 'period_volatility_benchmark_lower_seven_day_basis'
            , 'period_volatility_benchmark_upper_seven_day_basis'
            , 'period_volatility_below_benchmark_lower_seven_day_basis'
            , 'period_volatility_benchmark_lower_deviation_seven_day_basis'
            , 'period_volatility_benchmark_upper_deviation_seven_day_basis'
            , 'period_downward_volatility_seven_day_basis'
            , 'period_downward_volatility_benchmark_lower_seven_day_basis'
            , 'period_downward_volatility_benchmark_upper_seven_day_basis'
            , 'period_downward_volatility_below_benchmark_lower_seven_day_basis'
            , 'period_downward_volatility_benchmark_lower_deviation_seven_day_basis'
            , 'period_downward_volatility_benchmark_upper_deviation_seven_day_basis']]
        columns = {
            'period_volatility_benchmark_lower_seven_day_basis': 'period_volatility_seven_day_basis_benchmark_lower',
            'period_volatility_benchmark_upper_seven_day_basis': 'period_volatility_seven_day_basis_benchmark_upper',
            'period_volatility_below_benchmark_lower_seven_day_basis': 'period_volatility_seven_day_basis_below_benchmark_lower',
            'period_volatility_benchmark_lower_deviation_seven_day_basis': 'period_volatility_seven_day_basis_benchmark_lower_deviation',
            'period_volatility_benchmark_upper_deviation_seven_day_basis': 'period_volatility_seven_day_basis_benchmark_upper_deviation',
            'period_downward_volatility_benchmark_lower_seven_day_basis': 'period_downward_volatility_seven_day_basis_benchmark_lower',
            'period_downward_volatility_benchmark_upper_seven_day_basis': 'period_downward_volatility_seven_day_basis_benchmark_upper',
            'period_downward_volatility_below_benchmark_lower_seven_day_basis': 'period_downward_volatility_7day_basis_below_benchmark_low',
            'period_downward_volatility_benchmark_lower_deviation_seven_day_basis': 'period_downward_volatility_7day_basis_benchmark_lower_dev',
            'period_downward_volatility_benchmark_upper_deviation_seven_day_basis': 'period_downward_volatility_7day_basis_benchmark_upper_dev'
        }
        openPeriodIndex1_2 = openPeriodIndex1_2.rename(columns=columns)

        openPeriodIndex2_1 = open_period_risk_table[['product_id'
            , 'calculate_date'
            , 'valid'
            , 'create_time'
            , 'update_time'
            , 'period_start_date'
            , 'period_end_date'
            , 'period_skewness_seven_day_basis'
            , 'period_skewness_benchmark_lower_seven_day_basis'
            , 'period_skewness_benchmark_upper_seven_day_basis'
            , 'period_skewness_below_benchmark_lower_seven_day_basis'
            , 'period_skewness_benchmark_lower_deviation_seven_day_basis'
            , 'period_skewness_benchmark_upper_deviation_seven_day_basis'
            , 'period_kurtosis_seven_day_basis'
            , 'period_kurtosis_benchmark_lower_seven_day_basis'
            , 'period_kurtosis_benchmark_upper_seven_day_basis'
            , 'period_kurtosis_below_benchmark_lower_seven_day_basis'
            , 'period_kurtosis_benchmark_lower_deviation_seven_day_basis'
            , 'period_kurtosis_benchmark_upper_deviation_seven_day_basis']]
        columns = {
            'period_skewness_seven_day_basis': 'period_skewness',
            'period_skewness_benchmark_lower_seven_day_basis': 'period_skewness_benchmark_lower',
            'period_skewness_benchmark_upper_seven_day_basis': 'period_skewness_benchmark_upper',
            'period_skewness_below_benchmark_lower_seven_day_basis': 'period_skewness_below_benchmark_lower',
            'period_skewness_benchmark_lower_deviation_seven_day_basis': 'period_skewness_benchmark_lower_deviation',
            'period_skewness_benchmark_upper_deviation_seven_day_basis': 'period_skewness_benchmark_upper_deviation',
            'period_kurtosis_seven_day_basis': 'period_kurtosis',
            'period_kurtosis_benchmark_lower_seven_day_basis': 'period_kurtosis_benchmark_lower',
            'period_kurtosis_benchmark_upper_seven_day_basis': 'period_kurtosis_benchmark_upper',
            'period_kurtosis_below_benchmark_lower_seven_day_basis': 'period_kurtosis_below_benchmark_lower',
            'period_kurtosis_benchmark_lower_deviation_seven_day_basis': 'period_kurtosis_benchmark_lower_deviation',
            'period_kurtosis_benchmark_upper_deviation_seven_day_basis': 'period_kurtosis_benchmark_upper_deviation'
        }
        openPeriodIndex2_1 = openPeriodIndex2_1.rename(columns=columns)

    if not open_period_risk_adjust_return_table.empty:
        openPeriodIndex1_3 = open_period_risk_adjust_return_table[['period_sharpe_seven_day_basis'
            , 'period_sharpe_benchmark_lower_seven_day_basis'
            , 'period_sharpe_benchmark_upper_seven_day_basis'
            , 'period_sharpe_seven_day_basis_below_benchmark_lower'
            , 'period_sharpe_seven_day_basis_benchmark_lower_deviation'
            , 'period_sharpe_seven_day_basis_benchmark_upper_deviation'
            , 'period_sortino_seven_day_basis'
            , 'period_sortino_benchmark_lower_seven_day_basis'
            , 'period_sortino_benchmark_upper_seven_day_basis'
            , 'period_sortino_seven_day_basis_below_benchmark_lower'
            , 'period_sortino_seven_day_basis_benchmark_lower_deviation'
            , 'period_sortino_seven_day_basis_benchmark_upper_deviation']]
        columns = {
            'period_sharpe_benchmark_lower_seven_day_basis': 'period_sharpe_seven_day_basis_benchmark_lower',
            'period_sharpe_benchmark_upper_seven_day_basis': 'period_sharpe_seven_day_basis_benchmark_upper',
            'period_sortino_benchmark_lower_seven_day_basis': 'period_sortino_seven_day_basis_benchmark_lower',
            'period_sortino_benchmark_upper_seven_day_basis': 'period_sortino_seven_day_basis_benchmark_upper'
        }
        openPeriodIndex1_3 = openPeriodIndex1_3.rename(columns=columns)

        openPeriodIndex2_2 = open_period_risk_adjust_return_table[['period_calmar_seven_day_basis'
            , 'period_calmar_benchmark_lower_seven_day_basis'
            , 'period_calmar_benchmark_upper_seven_day_basis'
            , 'period_calmar_seven_day_basis_below_benchmark_lower'
            , 'period_calmar_seven_day_basis_benchmark_lower_deviation'
            , 'period_calmar_seven_day_basis_benchmark_upper_deviation']]
        columns = {
            'period_calmar_seven_day_basis': 'period_calmar',
            'period_calmar_benchmark_lower_seven_day_basis': 'period_calmar_benchmark_lower',
            'period_calmar_benchmark_upper_seven_day_basis': 'period_calmar_benchmark_upper',
            'period_calmar_seven_day_basis_below_benchmark_lower': 'period_calmar_below_benchmark_lower',
            'period_calmar_seven_day_basis_benchmark_lower_deviation': 'period_calmar_benchmark_lower_deviation',
            'period_calmar_seven_day_basis_benchmark_upper_deviation': 'period_calmar_benchmark_upper_deviation'
        }
        openPeriodIndex2_2 = openPeriodIndex2_2.rename(columns=columns)

    if not open_period_before_fixed_fee_return_table.empty:
        openPeriodIndex1_4 = open_period_before_fixed_fee_return_table[['period_before_fixed_fee_accumulated_return'
            , 'period_before_fixed_fee_accumulated_return_below_benchmark_lower'
            , 'period_before_fixed_fee_accumulated_return_benchmark_lower_deviation'
            , 'period_annualized_compound_return_benchmark_upper'
            , 'period_before_fixed_fee_accumulated_return_benchmark_upper_deviation'
            , 'period_before_fixed_fee_annualized_simple_return'
            , 'period_before_fixed_fee_annualized_simple_return_below_benchmark_lower'
            , 'period_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation'
            , 'period_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation'
            , 'period_before_fixed_fee_annualized_compound_return'
            , 'period_before_fixed_fee_annualized_compound_return_below_benchmark_lower'
            , 'period_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation']]
        columns = {
            'period_before_fixed_fee_accumulated_return': 'period_bffacc_return',
            'period_before_fixed_fee_accumulated_return_below_benchmark_lower': 'period_bffacc_return_below_benchmark_lower',
            'period_before_fixed_fee_accumulated_return_benchmark_lower_deviation': 'period_bffacc_return_benchmark_lower_deviation',
            'period_annualized_compound_return_benchmark_upper': 'period_bffann_compound_return_benchmark_upper_deviation',
            'period_before_fixed_fee_accumulated_return_benchmark_upper_deviation': 'period_bffacc_return_benchmark_upper_deviation',
            'period_before_fixed_fee_annualized_simple_return': 'period_bffann_simple_return',
            'period_before_fixed_fee_annualized_simple_return_below_benchmark_lower': 'period_bffann_simple_return_below_benchmark_lower',
            'period_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation': 'period_bffann_simple_return_benchmark_lower_deviation',
            'period_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation': 'period_bffann_simple_return_benchmark_upper_deviation',
            'period_before_fixed_fee_annualized_compound_return': 'period_bffann_compound_return',
            'period_before_fixed_fee_annualized_compound_return_below_benchmark_lower': 'period_bffann_compound_return_below_benchmark_lower',
            'period_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation': 'period_bffann_compound_return_benchmark_lower_deviation'
        }
        openPeriodIndex1_4 = openPeriodIndex1_4.rename(columns=columns)
    open_period_index_table = pd.concat(
        [openPeriodIndex1_1, openPeriodIndex1_2, openPeriodIndex1_3, openPeriodIndex1_4], axis=1)
    open_period_index2_table = pd.concat([openPeriodIndex2_1, openPeriodIndex2_2], axis=1)

    # 保存数据-----------------------------------------------------
    SaveData("open_period_return_table", open_period_return_table, product_ids)
    SaveData("open_period_before_fixed_fee_return_table", open_period_before_fixed_fee_return_table, product_ids)
    SaveData("open_period_risk_table", open_period_risk_table, product_ids)
    SaveData("open_period_risk_adjust_return_table", open_period_risk_adjust_return_table, product_ids)
    SaveData("open_period_information_ratio_table", open_period_information_ratio_table, product_ids)
    SaveData("open_period_index_table", open_period_index_table, product_ids)
    SaveData("open_period_index2_table", open_period_index2_table, product_ids)
    # ------------------------------------------------------------

    # 第三十步，计算累计收益率表2，作为累计收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    use_text = 'accumulated_return_table2'
    accumulated_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Accumulated_Return_Table2)()
    # 保存数据-----------------------------------------------------
    SaveData("accumulated_return_table2", accumulated_return_table2, product_ids)
    # ------------------------------------------------------------

    # 第三十一步，计算年化单利收益率表2，作为年化单利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    use_text = 'annualized_simple_return_table2'
    annualized_simple_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Annualized_Simple_Return_Table2)()
    # 保存数据-----------------------------------------------------
    SaveData("annualized_simple_return_table2", annualized_simple_return_table2, product_ids)
    # ------------------------------------------------------------

    # 第三十二步，计算年化复利收益率表2，作为年化复利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    use_text = 'annualized_compound_return_table2'
    annualized_compound_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Annualized_Compound_Return_Table2)()
    # 保存数据-----------------------------------------------------
    SaveData("annualized_compound_return_table2", annualized_compound_return_table2, product_ids)
    # ------------------------------------------------------------

    # 第三十三步，计算固定费前累计收益率表2，作为固定费前累计收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    use_text = 'before_fixed_fee_accumulated_return_table2'
    before_fixed_fee_accumulated_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Before_Fixed_Fee_Accumulated_Return_Table2)()
    # 保存数据-----------------------------------------------------
    SaveData("before_fixed_fee_accumulated_return_table2", before_fixed_fee_accumulated_return_table2, product_ids)
    # ------------------------------------------------------------

    # 第三十四步，计算固定费前年化单利收益率表2，作为固定费前年化单利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    use_text = 'before_fixed_fee_annualized_simple_return_table2'
    before_fixed_fee_annualized_simple_return_table2 = mydb_module.Try_Except2(
        use_dict=use_dict, text=use_text)(
        index_calculator.Create_Before_Fixed_Fee_Annualized_Simple_Return_Table2)()
    # 保存数据-----------------------------------------------------
    SaveData("before_fixed_fee_annualized_simple_return_table2", before_fixed_fee_annualized_simple_return_table2,
             product_ids)
    # ------------------------------------------------------------

    # 第三十五步，计算固定费前年化复利收益率表2，作为固定费前年化复利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    use_text = 'before_fixed_fee_annualized_compound_return_table2'
    before_fixed_fee_annualized_compound_return_table2 = mydb_module.Try_Except2(
        use_dict=use_dict, text=use_text)(
        index_calculator.Create_Before_Fixed_Fee_Annualized_Compound_Return_Table2)()
    # 保存数据-----------------------------------------------------
    SaveData("before_fixed_fee_annualized_compound_return_table2", before_fixed_fee_annualized_compound_return_table2,
             product_ids)
    # ------------------------------------------------------------

    # 第三十六步，计算最大回撤表2，作为最大回撤表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    use_text = 'max_drawdown_table2'
    max_drawdown_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Max_Drawdown_Table2)()
    # 保存数据-----------------------------------------------------
    SaveData("max_drawdown_table2", max_drawdown_table2, product_ids)
    # ------------------------------------------------------------

    # 第三十七步，计算波动率2，作为波动率的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    use_text = 'volatility_seven_day_basis_table2'
    volatility_seven_day_basis_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Volatility_Seven_Day_Basis_Table2)()
    # 保存数据-----------------------------------------------------
    SaveData("volatility_seven_day_basis_table2", volatility_seven_day_basis_table2, product_ids)
    # ------------------------------------------------------------

    # 第三十八步，计算下行波动率2，作为下行波动率的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    use_text = 'downward_volatility_seven_day_basis_table2'
    downward_volatility_seven_day_basis_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Downward_Volatility_Seven_Day_Basis_Table2)()
    # 保存数据-----------------------------------------------------
    SaveData("downward_volatility_seven_day_basis_table2", downward_volatility_seven_day_basis_table2, product_ids)
    # ------------------------------------------------------------

    # 第三十九步，计算固定费前的每日年化收益率表
    use_text = 'before_fixed_fee_annualized_daily_return_table'
    before_fixed_fee_annualized_daily_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Before_Fixed_Fee_Annualized_Daily_Return_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("before_fixed_fee_annualized_daily_return_table", before_fixed_fee_annualized_daily_return_table,
             product_ids)
    # ------------------------------------------------------------

    # 第四十步，计算产品战胜业绩比较基准的胜率表
    use_text = 'overcome_benchmark_ratio_table1-3'
    overcome_benchmark_ratio_table1, overcome_benchmark_ratio_table2, overcome_benchmark_ratio_table3 = \
        mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(
            index_calculator.Create_Overcome_Benchmark_Ratio_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("overcome_benchmark_ratio_table1", overcome_benchmark_ratio_table1, product_ids)
    SaveData("overcome_benchmark_ratio_table2", overcome_benchmark_ratio_table2, product_ids)
    SaveData("overcome_benchmark_ratio_table3", overcome_benchmark_ratio_table3, product_ids)
    # ------------------------------------------------------------

    # 第四十一步，计算投资周期的产品战胜业绩比较基准的胜率表
    use_text = 'open_period_overcome_benchmark_ratio_table'
    open_period_overcome_benchmark_ratio_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Open_Period_Overcome_Benchmark_Ratio_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("open_period_overcome_benchmark_ratio_table", open_period_overcome_benchmark_ratio_table, product_ids)
    # ------------------------------------------------------------

    # 第四十二步，计算产品的破净率表
    use_text = 'net_value_under_one_ratio_table1-3'
    net_value_under_one_ratio_table1, net_value_under_one_ratio_table2, net_value_under_one_ratio_table3 = \
        mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(
            index_calculator.Create_Net_Value_Under_One_Ratio_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("net_value_under_one_ratio_table1", net_value_under_one_ratio_table1, product_ids)
    SaveData("net_value_under_one_ratio_table2", net_value_under_one_ratio_table2, product_ids)
    SaveData("net_value_under_one_ratio_table3", net_value_under_one_ratio_table3, product_ids)
    # ------------------------------------------------------------

    # 第四十三步，计算投资周期的产品破净率表
    use_text = 'open_period_net_value_under_one_ratio_table'
    open_period_net_value_under_one_ratio_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        index_calculator.Create_Open_Period_Net_Value_Under_One_Ratio_Table)()
    # 保存数据-----------------------------------------------------
    SaveData("open_period_net_value_under_one_ratio_table", open_period_net_value_under_one_ratio_table, product_ids)
    # ------------------------------------------------------------

    return


# 如果是主程序运行
if __name__ == '__main__':
    # main()
    Consumer()
