"""
创建日期：2024年6月17日 15点47分
创建人：崔彦达

本模块用于计算业绩比较基准的累计收益率
1、 Calculate_Daily_Growth_Accumulated_Return_Benchmark(db_info: DataBase_Info_module.DataBaseInfo) \
        -> (pd.DataFrame, pd.DataFrame)
    计算业绩比较基准的累计收益率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :return: DataFrame, 业绩比较基准累计收益率，index是与daily_growth一致的结果，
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
# 导入pandas的加速包
# import numba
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
# 导入累计收益率模块
import Accumulated_Return_module


def compute_prefix(k, b):
    """计算仿射变换的前缀参数 (k_total, b_total)"""
    # 得到总长度
    n = len(k)
    # 创建结果数组
    prefix_k = np.empty(n, dtype=np.float64)
    prefix_b = np.empty(n, dtype=np.float64)
    # 前缀参数初始化
    prefix_k[0] = k[0]
    prefix_b[0] = b[0]
    # 循环计算前缀参数
    for i in range(1, n):
        # 仿射变换参数计算
        prefix_k[i] = k[i] * prefix_k[i - 1]
        prefix_b[i] = k[i] * prefix_b[i - 1] + b[i]
    return prefix_k, prefix_b


def Calculate_Accumulated_Return_Benchmark_Diff(diff: int, daily_growth: pd.DataFrame) -> pd.Series:
    """
    计算指定间隔时间的累计收益率
    :param diff: int, 计算收益率间隔天数
    :param daily_growth: DataFrame, 每日增长率，一列是daily_growth, 一列是compound，
                        compound为True的时候，需要乘以1+daily_growth
                        compound为Falsede的时候，需要加上daily_growth
    :return: result, Series, 从0开始的自增序号对应的收益率结果
            参考数据：
            2021-04-01         NaN
            2021-04-02         NaN
            2021-04-03         NaN
            2021-04-04         NaN
            2021-04-05         NaN
                            ...
            2023-07-29    0.029259
            2023-07-30    0.029257
            2023-07-31    0.029255
            2023-08-01    0.029252
            2023-08-02    0.029250
            Freq: D, Name: seven_day_accumulated_return, Length: 854, dtype: float64
    """
    # 如果每日增长率不是空的
    if daily_growth is not None and not daily_growth.empty:
        # 得到Series的值，一列为每日增长率，一列为是否复权
        growth = daily_growth['daily_growth'].values.astype(float)
        compound = daily_growth['compound'].values.astype(bool)
        # 得到总长度
        n = len(growth)
        # 如果总长度，小于窗口大小
        if n < diff:
            return pd.Series(index=daily_growth.index, dtype=float)

        # 构造仿射变换参数 (k, b)
        # compound=True  : 乘法变换  a -> a * (1+growth)
        # compound=False : 加法变换  a -> a + growth
        k = np.where(compound, 1.0 + growth, 1.0)
        b = np.where(compound, 0.0, growth)
        # 计算前缀参数
        prefix_k, prefix_b = compute_prefix(k, b)
        # 准备结果数组
        result_np = np.full(n, np.nan)
        # 有效窗口的结束索引
        e_indices = np.arange(diff - 1, n)
        s_indices = e_indices - diff + 1
        # 区分起始索引是否为 0（第一个窗口）
        mask_s0 = (s_indices == 0)
        mask_s_gt0 = ~mask_s0
        # 区间变换参数初始化
        k_interval = np.empty(len(e_indices), dtype=float)
        b_interval = np.empty(len(e_indices), dtype=float)
        # 处理起始索引 > 0 的情况
        if np.any(mask_s_gt0):
            # 获取实际开始的位置
            e_gt0 = e_indices[mask_s_gt0]
            # 得到前缀索引
            s_minus1 = s_indices[mask_s_gt0] - 1  # 前缀索引 s-1
            # 计算对应区间的结果
            k_interval[mask_s_gt0] = prefix_k[e_gt0] / prefix_k[s_minus1]
            b_interval[mask_s_gt0] = (prefix_b[e_gt0] -
                                      k_interval[mask_s_gt0] * prefix_b[s_minus1])
        # 处理起始索引 = 0 的情况（直接用前缀参数）
        if np.any(mask_s0):
            e0 = e_indices[mask_s0]
            # 计算对应区间的结果
            k_interval[mask_s0] = prefix_k[e0]
            b_interval[mask_s0] = prefix_b[e0]

        # 计算最终累计值（初始值 = 1），再减去 1 得到收益率
        values = k_interval + b_interval
        result_np[e_indices] = values - 1.0
        # 设置结果
        result = pd.Series(result_np, index=daily_growth.index)
    else:
        # 设置为空的结果
        result = pd.Series(dtype='float')
    return result


def Calculate_Accumulated_Return_Benchmark_From_Date(group: list, freq: str, daily_growth: pd.DataFrame) -> pd.Series:
    """
    计算本月、本季度、今年以来的累计收益率
    :param group: list, 对daily_growth的index进行分组的内容
    :param freq: str, 对daily_growth的index进行分组的频率
    :param daily_growth: DataFrame, 每日增长率，一列是daily_growth, 一列是compound，
                        compound为True的时候，需要乘以1+daily_growth
                        compound为Falsede的时候，需要加上daily_growth
    :return: result, Series, 从0开始的自增序号对应的收益率结果
            参考数据：
            2021-04-01    0.000000
            2021-04-02    0.000000
            2021-04-03    0.000000
            2021-04-04    0.000000
            2021-04-05    0.000000
                            ...
            2023-07-29    0.002302
            2023-07-30    0.002382
            2023-07-31    0.002463
            2023-08-01    0.002543
            2023-08-02    0.002623
            Freq: D, Name: this_quarter_accumulated_return, Length: 854, dtype: float64
    """
    # 如果每日增长率不是空的
    if daily_growth is not None and not daily_growth.empty:
        # 将数据进行排序
        use_data = daily_growth.sort_index().copy()
        # 按照日期进行分组
        groups = use_data.groupby(group, group_keys=False)
        # 设置对应列表
        group_list = []
        # 开始循环处理
        for group_name, group_data in groups:
            # 得到对应的值
            growth = group_data['daily_growth'].values.astype(float)
            compound = group_data['compound'].values.astype(bool)
            # 得到对应的长度
            n = len(growth)
            # 前缀参数初始化
            prefix_k = np.empty(n, dtype=float)
            prefix_b = np.empty(n, dtype=float)
            # 第一行特殊处理：始终视为加法（无论 compound）
            prefix_k[0] = 1.0
            prefix_b[0] = growth[0]
            # 递推计算后续行的前缀参数
            for i in range(1, n):
                # 如果是复利
                if compound[i]:
                    k = 1.0 + growth[i]  # 乘法
                    b = 0.0
                # 如果是单利
                else:
                    k = 1.0  # 加法
                    b = growth[i]
                # 递归得到之前的内容
                prefix_k[i] = k * prefix_k[i - 1]
                prefix_b[i] = k * prefix_b[i - 1] + b
            # 累计收益率 = 最终值 - 1
            group_result = prefix_k + prefix_b - 1.0
            # 转化成Series
            group_series = pd.Series(group_result, index=group_data.index)
            # 添加到结果列表中
            group_list.append(group_series)
        # 如果列表不为空
        if len(group_list) > 0:
            # 创建结果
            mid_result = pd.concat(group_list, axis=0)
            # 得到结果
            result = pd.Series(mid_result, index=use_data.index, dtype='float')
        # 如果列表为空
        else:
            # 设置为空数据
            result = pd.Series(dtype='float')
    # 如果每日收益率为空
    else:
        # 设置为空数据
        result = pd.Series(dtype='float')
    return result


def Calculate_Establishment_Accumulated_Return_Benchmark(daily_growth: pd.DataFrame) -> pd.Series:
    """
    计算成立以来累计收益率
    :param daily_growth: DataFrame, 每日增长率，一列是daily_growth, 一列是compound，
                        compound为True的时候，需要乘以1+daily_growth
                        compound为Falsede的时候，需要加上daily_growth
    :return: result, Series, 从0开始的自增序号对应的收益率结果
            参考数据：
            2021-04-01    0.000000
            2021-04-02    0.000000
            2021-04-03    0.000000
            2021-04-04    0.000000
            2021-04-05    0.000000
                            ...
            2023-07-29    0.069857
            2023-07-30    0.069943
            2023-07-31    0.070029
            2023-08-01    0.070114
            2023-08-02    0.070200
            Freq: D, Name: establishment_accumulated_return, Length: 854, dtype: float64
    """
    # 如果每日增长率不是空的
    if daily_growth is not None and not daily_growth.empty:
        # 设置排序后的结果
        use_data = daily_growth.sort_index().copy()
        # 得到使用的每日增长率和是否复利
        growth = use_data['daily_growth'].values.astype(float)
        compound = use_data['compound'].values.astype(bool)
        # 得到总长度
        n = len(growth)
        # 前缀参数初始化
        prefix_k = np.empty(n, dtype=float)
        prefix_b = np.empty(n, dtype=float)
        # 第一行特殊处理：始终视为加法（无论 compound）
        prefix_k[0] = 1.0
        prefix_b[0] = growth[0]
        # 递推计算后续行的前缀参数
        for i in range(1, n):
            # 如果是复利
            if compound[i]:
                k = 1.0 + growth[i]  # 乘法
                b = 0.0
            # 如果是单利
            else:
                k = 1.0  # 加法
                b = growth[i]
            # 递归计算结果
            prefix_k[i] = k * prefix_k[i - 1]
            prefix_b[i] = k * prefix_b[i - 1] + b
        # 累计收益率 = 最终值 - 1
        mid_result = prefix_k + prefix_b - 1.0
        # 设置index
        result = pd.Series(mid_result, index=use_data.index)
    # 如果没有每日增长率
    else:
        # 计算成立以来年化收益率，设置为空
        result = pd.Series(dtype='float')
    return result


def Accumulated_Return_Benchmark_Single(data: pd.DataFrame):
    """
    计算单边的业绩比较基准累计收益率
    :param data: DataFrame, 列名分别是daily_growth和compound
    :return: result, DataFrame, 列名为'seven_day_accumulated_return_benchmark', 'month_accumulated_return_benchmark',
                    'quarter_accumulated_return_benchmark', 'half_accumulated_return_benchmark',
                    'one_year_accumulated_return_benchmark', 'two_year_accumulated_return_benchmark',
                    'three_year_accumulated_return_benchmark', 'this_month_accumulated_return_benchmark',
                    'this_quarter_accumulated_return_benchmark', 'this_year_accumulated_return_benchmark',
                    'establishment_accumulated_return_benchmark'
    """
    # 设置列名列表
    columns_list = ['seven_day_accumulated_return_benchmark', 'month_accumulated_return_benchmark',
                    'quarter_accumulated_return_benchmark', 'half_accumulated_return_benchmark',
                    'one_year_accumulated_return_benchmark', 'two_year_accumulated_return_benchmark',
                    'three_year_accumulated_return_benchmark', 'this_month_accumulated_return_benchmark',
                    'this_quarter_accumulated_return_benchmark', 'this_year_accumulated_return_benchmark',
                    'establishment_accumulated_return_benchmark']
    # 初始化结果
    accumulated_return_benchmark = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 判断输入内容
    if data is None or data.empty:
        return accumulated_return_benchmark
    # 如果列名不在范围内
    if 'daily_growth' not in data.columns or 'compound' not in data.columns:
        # 需要的列名不在里面
        print('计算单边业绩比较基准的时候，列名有误，缺少daily_growth或者compound')
        return accumulated_return_benchmark
    # 去掉空值
    use_data = data.dropna(subset=['daily_growth', 'compound'], how='any')
    # 如果这时候数据为空
    if use_data['daily_growth'].empty or use_data['compound'].empty:
        print('计算单边业绩比较基准的时候，去掉任意一个空值后，整体数据为空')
        return accumulated_return_benchmark

    # 补充日期列，目的是避免先计算的7日年化收益率，造成后面的日期减少
    # 业绩比较基准可能比产品晚生效，head会有空值；计算时去掉空值，但结果仍对齐到产品完整日期范围，
    # 缺失区间以NaN（空值）呈现，保证结果index从产品成立日起延续
    accumulated_return_benchmark = accumulated_return_benchmark.reindex(data.index)
    """
    第一步，计算指定日期的累计收益率
    """
    # 初始化对应的列名和数值
    use_name_list = ['seven_day_accumulated_return_benchmark', 'month_accumulated_return_benchmark',
                     'quarter_accumulated_return_benchmark', 'half_accumulated_return_benchmark',
                     'one_year_accumulated_return_benchmark', 'two_year_accumulated_return_benchmark',
                     'three_year_accumulated_return_benchmark']
    use_num_list = [7, 30, 90, 180, 365, 730, 1095]
    # 循环计算
    for col_name, num in zip(use_name_list, use_num_list):
        # 计算指定日期的累计收益率
        accumulated_return_benchmark[col_name] = Calculate_Accumulated_Return_Benchmark_Diff(
            diff=num, daily_growth=use_data)
    """
    第二步，计算本月、本季度、本年以来的累计收益率
    """
    # 初始化对应的列名和分组方式
    use_name_list2 = ['this_month_accumulated_return_benchmark', 'this_quarter_accumulated_return_benchmark',
                      'this_year_accumulated_return_benchmark']
    # 业绩比较基准每日增长率可能与产品日期不完全一致，head会有空值，
    # 需要以 dropna 后的 use_data 为准来构造分组，保证与 groupby 的轴长度一致
    use_group_list = [[use_data.index.year, use_data.index.month],
                      [use_data.index.year, use_data.index.quarter],
                      [use_data.index.year]]
    use_freq = ['M', 'Q', 'Y']
    # 循环计算
    for col_name, group, freq in zip(use_name_list2, use_group_list, use_freq):
        # 计算从某个日期开始的累计收益率
        accumulated_return_benchmark[col_name] = Calculate_Accumulated_Return_Benchmark_From_Date(
            group=group, freq=freq, daily_growth=use_data)
    """
    第三步，计算成立以来累计收益率
    """
    accumulated_return_benchmark['establishment_accumulated_return_benchmark'] = \
        Calculate_Establishment_Accumulated_Return_Benchmark(daily_growth=use_data)
    # 调整格式
    accumulated_return_benchmark = accumulated_return_benchmark.astype('float')
    return accumulated_return_benchmark


def Calculate_Accumulated_Return_Benchmark(daily_growth_benchmark: pd.DataFrame, show: bool = False) -> pd.DataFrame:
    """
    计算业绩比较基准的累计收益率
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
            columns分别是下限和上限的每日增长率，部分情景下两边一致，增加一列业绩比较基准类型
            参考数据：
                             daily_growth_benchmark_lower       daily_growth_benchmark_upper
            2023-07-26  -0.000009659059546132106777924860  -0.000009659059546132106777924860
            2023-07-27    0.00020148567947168797795244700    0.00020148567947168797795244700
            2023-07-28    0.00014106656233639635881914440    0.00014106656233639635881914440
            2023-07-29                               0.00                               0.00
            2023-07-30                               0.00                               0.00
            2023-07-31   0.000068892223925518845305087350   0.000068892223925518845305087350
            2023-08-01   0.000076618143213944899113960940   0.000076618143213944899113960940
            2023-08-02    0.00013614466250301077554775240    0.00013614466250301077554775240
            2023-08-03    0.00016736120800351223043780660    0.00016736120800351223043780660
            2023-08-04    0.00015830345800260185190013030    0.00015830345800260185190013030
    :param show: bool, 是否展示
    :return: accumulated_return_benchmark
            accumulated_return_benchmark, DataFrame, 业绩比较基准累计收益率，index是与daily_growth一致的结果，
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
    """
    # 设置列名列表
    columns_list = ['seven_day_accumulated_return_benchmark', 'month_accumulated_return_benchmark',
                    'quarter_accumulated_return_benchmark', 'half_accumulated_return_benchmark',
                    'one_year_accumulated_return_benchmark', 'two_year_accumulated_return_benchmark',
                    'three_year_accumulated_return_benchmark', 'this_month_accumulated_return_benchmark',
                    'this_quarter_accumulated_return_benchmark', 'this_year_accumulated_return_benchmark',
                    'establishment_accumulated_return_benchmark']
    columns_list1 = [x + '_lower' for x in columns_list]
    columns_list2 = [x + '_upper' for x in columns_list]
    # 初始化结果
    accumulated_return_benchmark = mydb_module.Return_Empty_Result(columns_list=columns_list1 + columns_list2)
    # 如果每日增长率为空
    if daily_growth_benchmark is None or daily_growth_benchmark.empty:
        return accumulated_return_benchmark
    # 将数据进行复制
    use_data = daily_growth_benchmark.copy()
    """
    因为插值数据会往前算一天，作为第0天的初始净值。这时候业绩比较基准类型不存在
    所以，我们需要对这个第0天的业绩比较基准类型设置为第二行数据
    如果第二行数据也为空，说明业绩比较基准日期设置有问题，需要报错
    """
    # 如果第0行数据为空
    if pd.isnull(use_data['benchmark_type'].values[0]):
        # 将第1行数据复制到第0行
        use_data['benchmark_type'].values[0] = use_data['benchmark_type'].values[1]
    # 然后内部向后填充，将benchmark_type填充到所有日期
    use_data.ffill(inplace=True)
    """
    因为数值型和利率型的处理方法是一样的，指数型的处理方法是不一样的
    所以为了方便额外增加一列映射，减少计算量
    """
    # 初始化映射字典，True为复利模式，False为单利模式
    benchmark_type_dict = {
        '单一数值型': False, '范围型': False,
        '单一利率型': False, '范围利率型': False,
        '条件型': False,
        '单一债券指数型': True, '范围债券指数型': True,
        '单一股票指数型': True, '范围股票指数型': True,
        '未披露': False, '不设置': False,
    }
    # 创建新的一列，判断是否使用复利模式
    use_data['compound'] = use_data['benchmark_type'].map(benchmark_type_dict)
    # 然后分别得到下限和上限的数据
    use_data_lower = use_data[['daily_growth_benchmark_lower', 'compound']].copy()
    use_data_upper = use_data[['daily_growth_benchmark_upper', 'compound']].copy()
    # 调整列名
    use_data_lower.columns = ['daily_growth', 'compound']
    use_data_upper.columns = ['daily_growth', 'compound']
    # 然后得到业绩比较基准累计收益率的结果
    accumulated_return_benchmark_lower = Accumulated_Return_Benchmark_Single(data=use_data_lower)
    accumulated_return_benchmark_upper = Accumulated_Return_Benchmark_Single(data=use_data_upper)
    # 调整列名
    accumulated_return_benchmark_lower.columns = [x + '_lower' for x in accumulated_return_benchmark_lower.columns]
    accumulated_return_benchmark_upper.columns = [x + '_upper' for x in accumulated_return_benchmark_upper.columns]
    # 拼接结果
    accumulated_return_benchmark = pd.concat([accumulated_return_benchmark_lower, accumulated_return_benchmark_upper],
                                             axis=1)
    return accumulated_return_benchmark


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
        db_info = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(DataBase_Info_module.DataBaseInfo)(
            product_id=product_id)
        # 第二步，计算业绩比较基准的每日增长率
        use_text = 'daily_growth_benchmark'
        daily_growth_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Daily_Growth_Benchmark_module.Calculate_Daily_Growth_Benchmark)(db_info=db_info)
        # 第三步，计算业绩比较基准的累计收益率
        use_text = 'accumuluated_return_benchmmark'
        accumulated_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Accumulated_Return_Benchmark)(daily_growth_benchmark=daily_growth_benchmark, show=True)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'daily_growth_benchmark': daily_growth_benchmark,
            'accumulated_return_benchmark': accumulated_return_benchmark,
        }
        # 设置结束时间
        endtime = datetime.datetime.now()
        # 设置操作时间的中文格式
        endtime_date = endtime.strftime('%Y年%m月%d日')
        endtime_time = endtime.strftime('%H时%M分%S秒')
        print('完成日期：' + CYAN + '{}'.format(endtime_date) + END)
        print('完成时间：' + CYAN + '{}'.format(endtime_time) + END)
        print('消耗时间：' + CYAN
              + '{}分{:.2f}秒'.format(int((endtime - starttime).total_seconds() / 60),
                                      (endtime - starttime).total_seconds() % 60) + END)
        print('-' * 40)
    return result


# 如果是主程序运行
if __name__ == '__main__':
    print()
    # 设置是否读取csv
    read_csv = False
    # 设置文件名称
    file_name = '业绩比较基准累计收益率错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '业绩比较基准不更新':'54ce508d44f7458cb4de8866b3179c4d',
            '业绩比较基准调整1': '28f4a7e956da41dcb26664a24d3bd088',
            '业绩比较基准调整2': 'd90829eef92a4c78ac42ba248594bab5',
            # "利率型业绩比较基准的指数类型错误，应为利率型指数，但是使用数值型计算方式1": '5143ba0fbaf442b5977cf12937fa2787',
            # "利率型业绩比较基准的指数类型错误，应为利率型指数，但是使用数值型计算方式2": 'c37915db26a94bd7b76a64582e3a0efc',
            # "利率型业绩比较基准的指数类型错误，应为利率型指数，但是使用数值型计算方式3": '5862771a6e544a5087d1641d361e6b5b',
            # 'attempt to get argmax of an empty sequence1':'fbf0cd9bc0444640820db93532f2ea8d',
            # 'attempt to get argmax of an empty sequence2':'86ce3ec9e56449439c0aeb93f707e0f2 ',
            # 'attempt to get argmax of an empty sequence3':'9aca79af07f7495eb7c3be9e0f4e9564',
            # 'attempt to get argmax of an empty sequence4':'32a57ed5bc794d599886563d8158dbd0',
            # "日期不在index里1": '1e87363d132049a5b9e4307427238111',
            # "日期不在index里2": '54d6f720f15d4919b40fc8191b49b3f6',
            # "日期不在index里3": '897203fbcde6459f83ed72ffe63556c2',
            # "很多日期没在index里面":'01881df74f924713afa0fee63261a16d',
            # 'index没有year属性': 'd2f544fe9bfa49779ab624ab71f1e9ec',
            # "'NoneType' object has no attribute 'copy'": 'a987e678092a4bbc94c36c68640ba133',
            # "unsupported operand type(s) for +: 'float' and 'decimal.Decimal'": '5fd748ac2f6a4fbd8def917848d6a74a',
            # "存在比成立日期更早的业绩比较基准日期！1": 'feadfb8e36124f848cb224756c698c0a',
            '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            '利率型业绩比较基准2': '4fb2adbba89341108338ad1ecb92d4cb',
            '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            '条件型业绩比较基准1': 'jg234e789debcc48cab2d50f2419016c12',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
