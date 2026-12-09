"""
创建日期：2024年6月23日 10点32分
创建人：崔彦达

本模块用于计算业绩比较基准的年化复利收益率

模块包含函数解读：
1、 Calculate_Annualized_Compound_Return_Benchmark(db_info: DataBase_Info_module.DataBaseInfo,
                                                   accumulated_return_benchmark: pd.DataFrame,
                                                   daily_growth_benchmark: pd.DataFrame = None) -> pd.DataFrame
    计算业绩比较基准的年化复利收益率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param accumulated_return_benchmark: DataFrame, 业绩比较基准累计收益率，index是与daily_growth一致的结果，
            columns是['seven_day_accumulated_return_benchmark_lower', 'month_accumulated_return_benchmark_lower',
            'quarter_accumulated_return_benchmark_lower', 'half_accumulated_return_benchmark_lower',
            'one_year_accumulated_return_benchmark_lower', 'two_year_accumulated_return_benchmark_lower',
            'three_year_accumulated_return_benchmark_lower', 'this_month_accumulated_return_benchmark_lower',
            'this_quarter_accumulated_return_benchmark_lower', 'this_year_accumulated_return_benchmark_lower',
            'establishment_accumulated_return_benchmark_lower',
            'seven_day_accumulated_return_benchmark_upper', 'month_accumulated_return_benchmark_upper',
            'quarter_accumulated_return_benchmark_upper', 'half_accumulated_return_benchmark_upper',
            'one_year_accumulated_return_benchmark_upper', 'two_year_accumulated_return_benchmark_upper',
            'three_year_accumulated_return_benchmark_upper', 'this_month_accumulated_return_benchmark_upper',
            'this_quarter_accumulated_return_benchmark_upper', 'this_year_accumulated_return_benchmark_upper',
            'establishment_accumulated_return_benchmark_upper']
    :param daily_growth_benchmark: DataFrame, 可选参数，业绩比较基准每日增长率，至少包含'benchmark_type'列。
            当传入该参数时，若一段时间内的业绩比较基准类型全部为利率型（单一利率型、范围利率型），
            则该段时间的年化复利收益率结果将与年化单利收益率结果保持一致；
            若产品投资性质为现金管理类，则无论业绩比较基准类型，年化复利收益率结果均与年化单利收益率结果保持一致。
    :return: DataFrame, 年化复利收益率，index是日期序列，
            columns包含了22列结果：
            ['seven_day_annualized_compound_return_benchmark_lower', 'month_annualized_compound_return_benchmark_lower',
            'quarter_annualized_compound_return_benchmark_lower', 'half_annualized_compound_return_benchmark_lower',
            'one_year_annualized_compound_return_benchmark_lower', 'two_year_annualized_compound_return_benchmark_lower',
            'three_year_annualized_compound_return_benchmark_lower',  'this_month_annualized_compound_return_benchmark_lower',
            'this_quarter_annualized_compound_return_benchmark_lower', 'this_year_annualized_compound_return_benchmark_lower',
            'establishment_annualized_compound_return_benchmark_lower',
            'seven_day_annualized_compound_return_benchmark_upper', 'month_annualized_compound_return_benchmark_upper',
            'quarter_annualized_compound_return_benchmark_upper', 'half_annualized_compound_return_benchmark_upper',
            'one_year_annualized_compound_return_benchmark_upper', 'two_year_annualized_compound_return_benchmark_upper',
            'three_year_annualized_compound_return_benchmark_upper',  'this_month_annualized_compound_return_benchmark_upper',
            'this_quarter_annualized_compound_return_benchmark_upper', 'this_year_annualized_compound_return_benchmark_upper',
            'establishment_annualized_compound_return_benchmark_upper']

2、 Main_Mode(product_ids, savefile, savename)
    主程序函数，用于循环使用
    :param product_ids: dict, key值为检查原因，value值为product_id
    :param savefile: str, 错误信息保存的文件夹
    :param savename: str, 错误信息保存的文件名
    :return: dict->dict, 第一层key值为检查原因，第二层key值为存储的数据名称，第三层key值为存储的数据内容
"""

# 导入python自带模块
# 导入输出不同颜色的模块，其中Fore是具体颜色的函数，init是初始化，方便窗口使用
from colorama import Fore, init
# 导入日期库
import datetime
import pandas as pd
import numpy as np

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

# 导入自行搭建的模块
# 导入数据库计算模块
import mydb_module
# 导入数据库信息模块
import DataBase_Info_module
# 导入业绩比较基准每日增长率模块
import Daily_Growth_Benchmark_module
# 导入业绩比较基准累计收益率模块
import Accumulated_Return_Benchmark_module
# 导入年化复利收益率模块
import Annualized_Compound_Return_module
# 导入业绩比较基准年化单利收益率模块（用于利率型时复利与单利结果保持一致）
import Annualized_Simple_Return_Benchmark_module


# 利率型业绩比较基准类型
INTEREST_TYPE_LIST = ['单一利率型', '范围利率型']
# 现金管理类投资性质：年化复利收益率与年化单利收益率保持一致
CASH_MANAGEMENT_INVESTMENT_TYPE = '现金管理类'


def _Replace_Compound_With_Simple(daily_growth_benchmark: pd.DataFrame,
                                  accumulated_return_benchmark: pd.DataFrame,
                                  annualized_compound_return_benchmark: pd.DataFrame,
                                  db_info: DataBase_Info_module.DataBaseInfo) -> pd.DataFrame:
    """
    将年化复利收益率结果替换为年化单利收益率结果，使两者保持一致，分两种情形：
    1、一段时间内的业绩比较基准类型全部为利率型（单一利率型、范围利率型）时，该段时间替换；
    2、产品投资性质为现金管理类时，无论业绩比较基准类型，全部日期替换。
    :param daily_growth_benchmark: DataFrame, 业绩比较基准每日增长率，包含'benchmark_type'列
    :param accumulated_return_benchmark: DataFrame, 业绩比较基准累计收益率
    :param annualized_compound_return_benchmark: DataFrame, 年化复利收益率（计算结果）
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :return: DataFrame, 替换后的年化复利收益率
    """
    # 如果结果为空，则直接返回
    if annualized_compound_return_benchmark is None or annualized_compound_return_benchmark.empty:
        return annualized_compound_return_benchmark
    # 获取业绩比较基准类型
    benchmark_type_series = daily_growth_benchmark['benchmark_type']
    # 利率型判断序列，True表示当天为利率型
    is_interest_type = benchmark_type_series.isin(INTEREST_TYPE_LIST)
    # 现金管理类判断：无论业绩比较基准类型，年化复利收益率均与年化单利收益率保持一致
    is_cash_management = getattr(db_info, 'investment_type', None) == CASH_MANAGEMENT_INVESTMENT_TYPE
    # 既没有出现过利率型业绩比较基准、又不是现金管理类，则不需要替换，直接跳过单利的计算
    if not is_interest_type.any() and not is_cash_management:
        return annualized_compound_return_benchmark
    # 计算年化单利收益率作为参考
    annualized_simple_return_benchmark = \
        Annualized_Simple_Return_Benchmark_module.Calculate_Annualized_Simple_Return_Benchmark(
            db_info=db_info, accumulated_return_benchmark=accumulated_return_benchmark)
    # 如果年化单利收益率计算失败，则不进行替换
    if annualized_simple_return_benchmark is None or annualized_simple_return_benchmark.empty:
        return annualized_compound_return_benchmark
    # 期间配置：固定间隔的period使用diff，从期初开始的period使用freq
    period_config = {
        'seven_day': {'type': 'diff', 'diff': 7},
        'month': {'type': 'diff', 'diff': 30},
        'quarter': {'type': 'diff', 'diff': 90},
        'half': {'type': 'diff', 'diff': 180},
        'one_year': {'type': 'diff', 'diff': 365},
        'two_year': {'type': 'diff', 'diff': 730},
        'three_year': {'type': 'diff', 'diff': 1095},
        'this_month': {'type': 'period_start', 'freq': 'M'},
        'this_quarter': {'type': 'period_start', 'freq': 'Q'},
        'this_year': {'type': 'period_start', 'freq': 'Y'},
        'establishment': {'type': 'establishment'},
    }
    # 对每个period计算"该period内是否全部需要按单利口径替换"
    for period, config in period_config.items():
        # 计算每个日期对应的"该period内是否全部为利率型"
        if is_cash_management:
            # 现金管理类：所有日期都替换，使年化复利收益率与年化单利收益率完全一致
            is_all_interest = pd.Series(True, index=benchmark_type_series.index, dtype=bool)
        elif config['type'] == 'diff':
            # 固定间隔period: 滚动窗口，长度为diff，窗口内全部为利率型才为True
            is_all_interest = is_interest_type.rolling(
                window=config['diff'], min_periods=config['diff']).min() == 1
        elif config['type'] == 'period_start':
            # 期初起始period: 在每个freq分组内做扩展最小值（即累积AND）
            grouped = is_interest_type.groupby(is_interest_type.index.to_period(config['freq']))
            is_all_interest = grouped.expanding().min().reset_index(level=0, drop=True) == 1
        elif config['type'] == 'establishment':
            # 成立以来period: 从产品开始日期起的扩展最小值
            is_all_interest = is_interest_type.expanding().min() == 1
        else:
            continue
        # 获取该period内需要替换的日期
        dates_all_interest = is_all_interest[is_all_interest].index
        if len(dates_all_interest) == 0:
            continue
        # 对应的列名
        col_lower = period + '_annualized_compound_return_benchmark_lower'
        col_upper = period + '_annualized_compound_return_benchmark_upper'
        simple_col_lower = period + '_annualized_simple_return_benchmark_lower'
        simple_col_upper = period + '_annualized_simple_return_benchmark_upper'
        # 下限替换
        if simple_col_lower in annualized_simple_return_benchmark.columns \
                and col_lower in annualized_compound_return_benchmark.columns:
            annualized_compound_return_benchmark.loc[dates_all_interest, col_lower] = \
                annualized_simple_return_benchmark.loc[dates_all_interest, simple_col_lower]
        # 上限替换
        if simple_col_upper in annualized_simple_return_benchmark.columns \
                and col_upper in annualized_compound_return_benchmark.columns:
            annualized_compound_return_benchmark.loc[dates_all_interest, col_upper] = \
                annualized_simple_return_benchmark.loc[dates_all_interest, simple_col_upper]
    return annualized_compound_return_benchmark


def Calculate_Annualized_Compound_Return_Benchmark(db_info: DataBase_Info_module.DataBaseInfo,
                                                   accumulated_return_benchmark: pd.DataFrame,
                                                   daily_growth_benchmark: pd.DataFrame = None) -> pd.DataFrame:
    """
    计算业绩比较基准的年化复利收益率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param accumulated_return_benchmark: DataFrame, 业绩比较基准累计收益率，index是与daily_growth一致的结果，
            columns是['seven_day_accumulated_return_benchmark_lower', 'month_accumulated_return_benchmark_lower',
            'quarter_accumulated_return_benchmark_lower', 'half_accumulated_return_benchmark_lower',
            'one_year_accumulated_return_benchmark_lower', 'two_year_accumulated_return_benchmark_lower',
            'three_year_accumulated_return_benchmark_lower', 'this_month_accumulated_return_benchmark_lower',
            'this_quarter_accumulated_return_benchmark_lower', 'this_year_accumulated_return_benchmark_lower',
            'establishment_accumulated_return_benchmark_lower',
            'seven_day_accumulated_return_benchmark_upper', 'month_accumulated_return_benchmark_upper',
            'quarter_accumulated_return_benchmark_upper', 'half_accumulated_return_benchmark_upper',
            'one_year_accumulated_return_benchmark_upper', 'two_year_accumulated_return_benchmark_upper',
            'three_year_accumulated_return_benchmark_upper', 'this_month_accumulated_return_benchmark_upper',
            'this_quarter_accumulated_return_benchmark_upper', 'this_year_accumulated_return_benchmark_upper',
            'establishment_accumulated_return_benchmark_upper']
    :param daily_growth_benchmark: DataFrame, 可选参数，业绩比较基准每日增长率，index与accumulated_return_benchmark一致，
            columns至少包含'benchmark_type'列。如果传入了该参数，当一段时间内的业绩比较基准类型
            全部为利率型（单一利率型、范围利率型）时，该段时间的年化复利收益率结果将与年化单利收益率结果保持一致；
            当产品投资性质为现金管理类时，无论业绩比较基准类型，年化复利收益率结果均与年化单利收益率结果保持一致。
            默认None，不进行该特殊处理。
    :return: DataFrame, 年化复利收益率，index是日期序列，
            columns包含了22列结果：
            ['seven_day_annualized_compound_return_benchmark_lower', 'month_annualized_compound_return_benchmark_lower',
            'quarter_annualized_compound_return_benchmark_lower', 'half_annualized_compound_return_benchmark_lower',
            'one_year_annualized_compound_return_benchmark_lower', 'two_year_annualized_compound_return_benchmark_lower',
            'three_year_annualized_compound_return_benchmark_lower',  'this_month_annualized_compound_return_benchmark_lower',
            'this_quarter_annualized_compound_return_benchmark_lower', 'this_year_annualized_compound_return_benchmark_lower',
            'establishment_annualized_compound_return_benchmark_lower',
            'seven_day_annualized_compound_return_benchmark_upper', 'month_annualized_compound_return_benchmark_upper',
            'quarter_annualized_compound_return_benchmark_upper', 'half_annualized_compound_return_benchmark_upper',
            'one_year_annualized_compound_return_benchmark_upper', 'two_year_annualized_compound_return_benchmark_upper',
            'three_year_annualized_compound_return_benchmark_upper',  'this_month_annualized_compound_return_benchmark_upper',
            'this_quarter_annualized_compound_return_benchmark_upper', 'this_year_annualized_compound_return_benchmark_upper',
            'establishment_annualized_compound_return_benchmark_upper']
    """
    # 初始化需要用到的列名
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year', 'three_year', 'this_month',
                   'this_quarter', 'this_year', 'establishment']
    # 得到对应的结果列
    columns_list = [x + '_annualized_compound_return_benchmark_lower' for x in period_list] + \
                   [x + '_annualized_compound_return_benchmark_upper' for x in period_list]
    # 初始化结果
    annualized_compound_return_benchmark = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果累计收益率为空
    if accumulated_return_benchmark is None or accumulated_return_benchmark.empty:
        return annualized_compound_return_benchmark
    # 如果不为空
    else:
        """
        第一步，计算业绩比较基准下限结果
        """
        # 获取业绩比较基准累计收益率和年化复利收益率的下限列名
        accumulated_return_benchmark_lower_columns = [x + '_accumulated_return_benchmark_lower' for x in period_list]
        annualized_compound_return_benchmark_lower_columns = [x + '_annualized_compound_return_benchmark_lower' for x in period_list]
        # 选取对应的数据
        accumulated_return_benchmark_lower = accumulated_return_benchmark[
            accumulated_return_benchmark_lower_columns].copy()
        # 修改列名
        accumulated_return_benchmark_lower.columns = [x + '_accumulated_return' for x in period_list]
        # 计算年化复利收益率的下限
        annualized_compound_return_benchmark_lower = Annualized_Compound_Return_module.Calculate_Annualized_Compound_Return(            accumulated_return=accumulated_return_benchmark_lower)
        # 如果计算结果不为空
        if annualized_compound_return_benchmark_lower is not None and not annualized_compound_return_benchmark_lower.empty:
            # 修改列名
            annualized_compound_return_benchmark_lower.columns = annualized_compound_return_benchmark_lower_columns
            # 然后将结果合并到最后年化复利收益率中
            annualized_compound_return_benchmark[annualized_compound_return_benchmark_lower_columns] = \
                annualized_compound_return_benchmark_lower.copy()
        """
        计算业绩比较基准上限结果
        """
        # 获取业绩比较基准年化复利收益率上限列名
        annualized_compound_return_benchmark_upper_columns = [x + '_annualized_compound_return_benchmark_upper' for x in
                                                              period_list]
        # 如果业绩比较基准累计收益率下限和上限一样
        if accumulated_return_benchmark['establishment_accumulated_return_benchmark_lower'].equals(
                accumulated_return_benchmark['establishment_accumulated_return_benchmark_upper']):
            # 直接复制业绩比较基准年化单利收益率的下限结果
            annualized_compound_return_benchmark[annualized_compound_return_benchmark_upper_columns] = \
                annualized_compound_return_benchmark_lower.values
        # 如果下限和上限不一样
        else:
            # 选取对应的数据
            accumulated_return_benchmark_upper = accumulated_return_benchmark[
                [x + '_accumulated_return_benchmark_upper' for x in period_list]].copy()
            # 修改列名
            accumulated_return_benchmark_upper.columns = [x + '_accumulated_return' for x in period_list]
            # 计算年化单利收益率的上限
            annualized_compound_return_benchmark_upper = Annualized_Compound_Return_module.Calculate_Annualized_Compound_Return(
                accumulated_return=accumulated_return_benchmark_upper)
            # 如果计算结果不为空
            if annualized_compound_return_benchmark_upper is not None and not annualized_compound_return_benchmark_upper.empty:
                # 修改列名
                annualized_compound_return_benchmark_upper.columns = annualized_compound_return_benchmark_upper_columns
                # 然后将结果合并到最后年化单利收益率中
                annualized_compound_return_benchmark[annualized_compound_return_benchmark_upper_columns] = \
                    annualized_compound_return_benchmark_upper.copy()
        """
        第三步，将年化复利收益率按需替换为年化单利收益率，使两者保持一致：
              1、一段时间内的业绩比较基准类型全部为利率型（单一利率型、范围利率型）时，该段时间替换；
              2、产品投资性质为现金管理类时，无论业绩比较基准类型，全部日期替换
        """
        # 如果传入了每日增长率数据，则进行利率型/现金管理类的特殊处理
        if daily_growth_benchmark is not None and not daily_growth_benchmark.empty:
            annualized_compound_return_benchmark = _Replace_Compound_With_Simple(
                daily_growth_benchmark=daily_growth_benchmark,
                accumulated_return_benchmark=accumulated_return_benchmark,
                annualized_compound_return_benchmark=annualized_compound_return_benchmark,
                db_info=db_info)
        # 返回结果
        return annualized_compound_return_benchmark


def Main_Mode(product_ids, savefile, savename):
    """
    主程序函数，用于循环使用
    :param product_ids: dict, key值为检查原因，value值为product_id
    :param savefile: str, 错误信息保存的文件夹
    :param savename: str, 错误信息保存的文件名
    :return: dict->dict, 第一层key值为检查原因，第二层key值为存储的数据名称，第三层key值为存储的数据内容
    """
    # 初始化结果
    result = {}
    # 初始化报错列表
    # 错误信息列表, [{'product_id': product_id, '报错位置': 'net_value', '报错内容': str(e)}]
    error_list = []
    # 初始化使用文字
    use_text = ''
    # 开始循环检查
    for name, product_id in product_ids.items():
        print('-' * 40)
        # 记录开始时间
        starttime = datetime.datetime.now()
        # 设置操作时间的中文格式
        starttime_date = starttime.strftime('%Y年%m月%d日')
        starttime_time = starttime.strftime('%H时%M分%S秒')
        print('操作日期：' + CYAN + '{}'.format(starttime_date) + END)
        print('操作时间：' + CYAN + '{}'.format(starttime_time) + END)
        print('当前操作名称：' + YELLOW + '{}'.format(name) + END)
        print('当前操作ID：' + YELLOW + '{}'.format(product_id) + END)
        # 设置通用的字典
        use_dict = {'product_id': product_id,
                    'savefile': savefile,
                    'savename': savename}
        # 第一步，创建数据库信息获取类
        use_text = 'db_info'
        db_info = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(DataBase_Info_module.DataBaseInfo)(product_id=product_id)
        # 第二步，计算业绩比较基准的每日增长率
        use_text = 'daily_growth_benchmark'
        daily_growth_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Daily_Growth_Benchmark_module.Calculate_Daily_Growth_Benchmark)(db_info=db_info)
        # 第三步，计算业绩比较基准的累计收益率
        use_text = 'accumuluated_return_benchmmark'
        accumulated_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Return_Benchmark_module.Calculate_Accumulated_Return_Benchmark)(daily_growth_benchmark=daily_growth_benchmark, show=True)
        # 第三步，计算业绩比较基准的年化复利收益率
        use_text = 'annualized_compound_return_benchmark'
        annualized_compound_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(Calculate_Annualized_Compound_Return_Benchmark)(
            db_info=db_info, accumulated_return_benchmark=accumulated_return_benchmark,
            daily_growth_benchmark=daily_growth_benchmark)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'daily_growth_benchmark': daily_growth_benchmark,
            'accumulated_return_benchmark': accumulated_return_benchmark,
            'annualized_compound_return_benchmark': annualized_compound_return_benchmark,
        }
        # 设置结束时间
        endtime = datetime.datetime.now()
        # 设置操作时间的中文格式
        endtime_date = endtime.strftime('%Y年%m月%d日')
        endtime_time = endtime.strftime('%H时%M分%S秒')
        print('完成日期：' + CYAN + '{}'.format(endtime_date) + END)
        print('完成时间：' + CYAN + '{}'.format(endtime_time) + END)
        print('消耗时间：' + CYAN + '{}分{:.2f}秒'.format(int((endtime - starttime).total_seconds() / 60), (endtime - starttime).total_seconds() % 60) + END)
        print('-' * 40)
    return result


# 如果是主程序运行
if __name__ == '__main__':
    print()
    # 设置是否读取csv
    read_csv = False
    # 设置文件名称
    file_name = '业绩比较基准年化复利收益率错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            # "'NoneType' object has no attribute 'copy'": 'a987e678092a4bbc94c36c68640ba133',
            # '现金管理类一般理财1': '0030a5c98fc843839833f59d498aad34',
            '利率型业绩比较基准': '4c0fac1410ca430f85a35def404c0b23',
            # "unsupported operand type(s) for +: 'float' and 'decimal.Decimal'": '5fd748ac2f6a4fbd8def917848d6a74a',
            # "存在比成立日期更早的业绩比较基准日期！1": 'feadfb8e36124f848cb224756c698c0a',
            # '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            # '利率型业绩比较基准2': '4fb2adbba89341108338ad1ecb92d4cb',
            # '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            # '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            # '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            # '净值更新的结构理财1': 'jgfbdfd18eaeb04ab59efbb148c63110c6',
            # '开放式净值结构理财1': 'jg28410ea88e3f459fa0321422ce6aa9ee',
            # '开放式净值结构理财2': 'jgafaec1a53040454bbfd59ea097631340',
            # '封闭式净值结构理财1': 'jg42ec84beecfb4c6ca818b9f11a385d91',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
