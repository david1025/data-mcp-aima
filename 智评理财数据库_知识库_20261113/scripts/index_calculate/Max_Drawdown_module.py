"""
创建日期：2025年3月24日14点12分
创建人：崔彦达
本模块是目的是计算最大回撤，修改公式为：

最大回撤 = MAX(0, （累计净值i - 累计净值j ) / 单位净值i ) 其中i < j
这里用的是合并后的净值，没有进行插值处理。

模块包含函数解读：
1、 Calculate_Max_Drawdown_Calculator(cum_nav_arr: np.ndarray, unit_nav_arr: np.ndarray, dates_arr: np.ndarray,
                                      window_size: int = 30, is_rolling: bool = True,
                                      calculate_date: bool = True) -> pd.DataFrame
    根据数据，计算移动窗口或者固定扩展窗口的最大回撤
    注意，该算法只有用于日期连续的情况，不连续的情况无法使用numpy向量化计算，需要使用pandas的rolling和expanding计算
    :param cum_nav_arr: np.ndarray, 累计净值序列, 格式为float
    :param unit_nav_arr: np.ndarray, 单位净值序列, 格式为float
    :param dates_arr: np.ndarray, 日期序列, 格式为datetime64[ns]
    :param window_size: int, 窗口大小，默认为30天，如果是固定扩展窗口，则没有任何意义
    :param is_rolling: bool, 是否使用滚动窗口，默认为True, 即使用滚动窗口, 否则使用固定扩展窗口
    :param calculate_date: bool, 是否计算最大回撤日期，默认计算
    :return: DataFrame, 如果是计算最大回撤日期，则列名有最大回撤，最大回撤开始日期，最大回撤结束日期；
                        如果是不计算最大回撤日期，则列名只有最大回撤

2、 Calculate_Max_Drawdown_Diff(diff: int, data: pd.DataFrame, calculate_date: bool = False) -> pd.DataFrame
    计算指定间隔时间的最大回撤
    :param diff: int, 计算收益率间隔天数
    :param data: DataFrame, 包含了单位净值和累计净值的结果
                            net_worth  accumulated_net
        net_worth_date
        2021-03-31         1.0000           1.0000
        2021-04-01         1.0000           1.0000
        2021-04-07         1.0000           1.0000
        2021-04-14         1.0004           1.0004
        2021-04-21         1.0010           1.0010
    :param calculate_date: bool, 是否计算最大回撤日期，默认不计算
    :return: result, DataFrame
            如果calculate_date为True，则返回结果为：
                             0   1   2
                2021-03-31 NaN NaT NaT
                2021-04-01 NaN NaT NaT
                2021-04-02 NaN NaT NaT
                2021-04-03 NaN NaT NaT
                2021-04-04 NaN NaT NaT
            如果calculate_date为False，则返回结果为：
                2021-03-31  0.0
                2021-04-01  0.0
                2021-04-02  0.0
                2021-04-03  0.0
                2021-04-04  0.0

3、 Calculate_Max_Drawdown_From_Date(group: list, freq: str, index_name: list, data: pd.DataFrame,
                                     calculate_date: bool = False) -> pd.DataFrame
    计算本月、本季度、今年以来的最大回撤
    :param group: list, 对daily_growth的index进行分组的内容
    :param freq: str, 对daily_growth的index进行分组的频率
    :param index_name: list, 对daily_growth的index进行分组的索引名称
    :param data: DataFrame, 包含了单位净值和累计净值的结果
                            net_worth  accumulated_net
        net_worth_date
        2021-03-31         1.0000           1.0000
        2021-04-01         1.0000           1.0000
        2021-04-07         1.0000           1.0000
        2021-04-14         1.0004           1.0004
        2021-04-21         1.0010           1.0010
    :param calculate_date: bool, 是否计算最大回撤日期，默认不计算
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
            Freq: D, Name: this_quarter_max_drawdown, Length: 854, dtype: float64

4、 Calculate_Establishment_Max_Drawdown(data: pd.DataFrame, calculate_date: bool = False) -> pd.DataFrame
    计算成立以来最大回撤
    :param data: DataFrame, 包含了单位净值和累计净值的结果
                            net_worth  accumulated_net
        net_worth_date
        2021-03-31         1.0000           1.0000
        2021-04-01         1.0000           1.0000
        2021-04-07         1.0000           1.0000
        2021-04-14         1.0004           1.0004
        2021-04-21         1.0010           1.0010
    :param calculate_date: bool, 是否计算最大回撤日期，默认不计算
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
            Freq: D, Name: establishment_max_drawdown, Length: 854, dtype: float64

5、 Calculate_Single_Max_Drawdown(data: pd.DataFrame, calculate_date: bool = False) -> pd.DataFrame
    计算单只产品的最大回撤和最大回撤日期
    :param data: DataFrame, 包含了单位净值和累计净值的结果
                            net_worth  accumulated_net
        net_worth_date
        2021-03-31         1.0000           1.0000
        2021-04-01         1.0000           1.0000
        2021-04-07         1.0000           1.0000
        2021-04-14         1.0004           1.0004
        2021-04-21         1.0010           1.0010
    :param calculate_date: bool, 是否计算最大回撤日期，默认不计算
    :return: 如果calculate_date为False，则返回DataFrame，包含单只产品的最大回撤，否则返回包含最大回撤和最大回撤日期的DataFrame
            只有最大回撤的结果，DataFrame, 一共11列，列名为：
            ['seven_day_max_drawdown', 'month_max_drawdown',
             'quarter_max_drawdown', 'half_max_drawdown',
             'one_year_max_drawdown', 'two_year_max_drawdown',
             'three_year_max_drawdown', 'this_month_max_drawdown',
             'this_quarter_max_drawdown', 'this_year_max_drawdown',
             'establishment_max_drawdown']
            同时有最大回撤和最大化回撤日期的DataFrame, 一共33列，列名为：
            ['seven_day_max_drawdown', 'seven_day_max_drawdown_start_date', 'seven_day_max_drawdown_end_date',
             'month_max_drawdown', 'month_max_drawdown_start_date', 'month_max_drawdown_end_date',
             'quarter_max_drawdown', 'quarter_max_drawdown_start_date', 'quarter_max_drawdown_end_date',
             'half_max_drawdown', 'half_max_drawdown_start_date', 'half_max_drawdown_end_date',
             'one_year_max_drawdown', 'one_year_max_drawdown_start_date', 'one_year_max_drawdown_end_date',
             'two_year_max_drawdown', 'two_year_max_drawdown_start_date', 'two_year_max_drawdown_end_date',
             'three_year_max_drawdown', 'three_year_max_drawdown_start_date',
             'three_year_max_drawdown_end_date', 'this_month_max_drawdown',
             'this_month_max_drawdown_start_date', 'this_month_max_drawdown_end_date',
             'this_quarter_max_drawdown', 'this_quarter_max_drawdown_start_date',
             'this_quarter_max_drawdown_end_date', 'this_year_max_drawdown',
             'this_year_max_drawdown_start_date', 'this_year_max_drawdown_end_date',
             'establishment_max_drawdown', 'establishment_max_drawdown_start_date',
             'establishment_max_drawdown_end_date']

6、 Calculate_Max_Drawdown(db_info: DataBase_Info_module.DataBaseInfo, combined_net_value: pd.DataFrame,
                           interpolate_net_value: pd.DataFrame) -> pd.DataFrame
    计算所有的最大回撤
    :param db_info: DataBaseInfo, 数据库信息获取类
    :param combined_net_value: DataFrame, 包含了单位净值、累计净值、分红金额、万份收益、七日年化收益率
                            net_worth  accumulated_net  ...  revenue_per_10k_share  yield_7d
            net_worth_date                              ...
            2020-09-09         1.0000           1.0000  ...                    NaN       NaN
            2020-09-10         1.0001           1.0001  ...                    NaN       NaN
            2020-09-11         1.0001           1.0001  ...                    NaN       NaN
            2020-09-12         1.0002           1.0002  ...                    NaN       NaN
            2020-09-13         1.0003           1.0003  ...                    NaN       NaN
    :param interpolate_net_value: pd.DataFrame, 插值净值，包含了单位净值和累计净值的插值结果
                        interpolate_net_value  interpolate_accumulated_net_value
            2020-09-09                 1.0000                             1.0000
            2020-09-10                 1.0001                             1.0001
            2020-09-11                 1.0001                             1.0001
            2020-09-12                 1.0002                             1.0002
            2020-09-13                 1.0003                             1.0003
    :return: 最大回撤，包含了最大回撤和最大回撤时间，
            最大回撤：DataFrame, index是日期序列，和daily_growth一致
            columns包含了33列结果：
            ['seven_day_max_drawdown', 'seven_day_max_drawdown_start_date', 'seven_day_max_drawdown_end_date',
             'month_max_drawdown', 'month_max_drawdown_start_date', 'month_max_drawdown_end_date',
             'quarter_max_drawdown', 'quarter_max_drawdown_start_date', 'quarter_max_drawdown_end_date',
             'half_max_drawdown', 'half_max_drawdown_start_date', 'half_max_drawdown_end_date',
             'one_year_max_drawdown', 'one_year_max_drawdown_start_date', 'one_year_max_drawdown_end_date',
             'two_year_max_drawdown', 'two_year_max_drawdown_start_date', 'two_year_max_drawdown_end_date',
             'three_year_max_drawdown', 'three_year_max_drawdown_start_date',
             'three_year_max_drawdown_end_date', 'this_month_max_drawdown',
             'this_month_max_drawdown_start_date', 'this_month_max_drawdown_end_date',
             'this_quarter_max_drawdown', 'this_quarter_max_drawdown_start_date',
             'this_quarter_max_drawdown_end_date', 'this_year_max_drawdown',
             'this_year_max_drawdown_start_date', 'this_year_max_drawdown_end_date',
             'establishment_max_drawdown', 'establishment_max_drawdown_start_date',
             'establishment_max_drawdown_end_date']

7、 Main_Mode(product_ids, savefile, savename)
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
# 导入月末日期、季末日期和年末日期
from pandas.tseries.offsets import MonthEnd, QuarterEnd, YearEnd
# 导入numba加速模块
import numba as nb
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
# 导入合并后净值模块
import Combined_Net_Value_module
# 导入每日增长率模块
import Interpolate_Net_Value_Daily_Growth_module


def Calculate_Max_Drawdown_Calculator(cum_nav_arr: np.ndarray, unit_nav_arr: np.ndarray, dates_arr: np.ndarray,
                                      window_size: int = 30, is_rolling: bool = True,
                                      calculate_date: bool = True) -> pd.DataFrame:
    """
    根据数据，计算移动窗口或者固定扩展窗口的最大回撤
    注意，该算法只有用于日期连续的情况，不连续的情况无法使用numpy向量化计算，需要使用pandas的rolling和expanding计算
    :param cum_nav_arr: np.ndarray, 累计净值序列, 格式为float
    :param unit_nav_arr: np.ndarray, 单位净值序列, 格式为float
    :param dates_arr: np.ndarray, 日期序列, 格式为datetime64[ns]
    :param window_size: int, 窗口大小，默认为30天，如果是固定扩展窗口，则没有任何意义
    :param is_rolling: bool, 是否使用滚动窗口，默认为True, 即使用滚动窗口, 否则使用固定扩展窗口
    :param calculate_date: bool, 是否计算最大回撤日期，默认计算
    :return: DataFrame, 如果是计算最大回撤日期，则列名有最大回撤，最大回撤开始日期，最大回撤结束日期、最大回撤修复日期；
                        如果是不计算最大回撤日期，则列名只有最大回撤
    """
    # 找到整体数据长度
    n = cum_nav_arr.shape[0]
    # 初始化结果序列
    # 最大回撤都设置为0，日期都设置为NaT
    max_drawdown_series = np.full(n, 0.0, dtype=float)
    start_date_series = np.full(n, np.nan, dtype='datetime64[ns]')
    end_date_series = np.full(n, np.nan, dtype='datetime64[ns]')
    fix_date_series = np.full(n, np.nan, dtype='datetime64[ns]')
    # 然后将空值都替换为无穷大
    # 如果有空值的内容
    if np.isnan(cum_nav_arr).any():
        # 设置为无穷大
        cum_nav_arr[np.isnan(cum_nav_arr)] = np.inf
    # 如果有空值的内容
    if np.isnan(unit_nav_arr).any():
        unit_nav_arr[np.isnan(unit_nav_arr)] = np.inf
    # 如果是移动窗口
    if is_rolling:
        # 计算窗口的起始位置，从0开始，到n-1-window_size结束
        start = 0
        end = n + 1 - window_size
    # 如果是固定扩展窗口
    else:
        # 计算窗口的起始位置，从1开始，到n+1结束，这里的1，是因为要求至少有两天才能计算，而最后的n+1则是为了循环到最后一天n
        start = 1
        end = n + 1
    # 开始逐个窗口循环计算
    for i in range(start, end):
        # 找到对应数据
        if is_rolling:
            # 找到固定窗口的累计净值和单位净值
            cum_nav_window = cum_nav_arr[i:i + window_size]
            unit_nav_window = unit_nav_arr[i:i + window_size]
            # 将结果对齐到统计的最后一天，因为i+window_size-1是有数值对应的最后一天
            result_idx = i + window_size - 1
        else:
            cum_nav_window = cum_nav_arr[0:i]
            unit_nav_window = unit_nav_arr[0:i]
            # 将结果对齐到统计的最后一天
            result_idx = i - 1
        # 如果期间全部为空值，或者只有一个数据
        if np.all(np.isinf(cum_nav_window)) or np.all(np.isinf(unit_nav_window)):
            # 直接赋值为空值
            max_drawdown_series[result_idx] = np.nan
            continue
        # 计算窗口内的最大回撤
        # 这里是将数组倒序，然后找到累计最小值，再倒序回来
        # 首先获取倒序数据
        reverse = cum_nav_window[::-1]
        # 找到累计最小值，然后在倒序回来，成为后面的最小值序列
        min_future = np.minimum.accumulate(reverse)[::-1]
        # 再把无穷大替换为nan
        min_future[np.isinf(min_future)] = np.nan
        # 计算回撤率
        drawdown = (cum_nav_window - min_future) / unit_nav_window
        # 要求最小值大于0，否则无效
        drawdown = np.clip(drawdown, a_min=0, a_max=None)
        # 如果没有数据或者最小值为0
        if len(drawdown) == 0 or np.nanmax(drawdown) <= 0:
            # 这里不用计算窗口内的最大回撤，直接跳过
            continue
        # 如果有数据
        else:
            # 找到最大回撤对应的序号，使用反转的最大回撤序列，
            # 这样就可以找到发生最大回撤的时候，最大的序号位置，记得需要转化为原数组的位置
            max_dd_idx = len(drawdown) - 1 - np.nanargmax(drawdown[::-1])
            # 得到最后的最大回撤
            max_dd = drawdown[max_dd_idx]
        # 保存最大回撤结果
        max_drawdown_series[result_idx] = max_dd
        # 如果需要计算日期
        if calculate_date:
            # 找到对应数据
            if is_rolling:
                # 找到使用的日期范围
                dates_window = dates_arr[i:i + window_size]
            else:
                # 找到使用的日期范围
                dates_window = dates_arr[0:i]
            # 得到最大回撤的开始日期
            start_date_series[result_idx] = dates_window[max_dd_idx]
            # 通过找到后面的最小值位置，再加上最大值位置获取结果
            end_idx = np.nanargmin(cum_nav_window[max_dd_idx:]) + max_dd_idx
            # 得到最大回撤的结束日期
            end_date_series[result_idx] = dates_window[end_idx] if end_idx <= len(
                dates_window) else pd.NaT
            # 增加一个判断，如果超过了日期序号范围
            if end_idx + 1 >= len(dates_window):
                continue
            # 设置后续比较的结果，将最低值之后的结果与之前结果对比，找到第一个大于初始值的位置
            # 并且这里不是后续不是极限值
            sub_cum_nav_window = (cum_nav_window[end_idx + 1:] >= cum_nav_window[max_dd_idx]) \
                                 & (~np.isinf(cum_nav_window[end_idx + 1:]))
            # 如果有结果
            if np.any(sub_cum_nav_window):
                # 找到最低值后大于初始值的结果，这里能找到第一个为真的位置
                back_idx = np.nanargmax(sub_cum_nav_window) + end_idx + 1
                # 得到对应日期
                fix_date_series[result_idx] = dates_window[back_idx]
            else:
                # 否则，说明没有结果，直接返回
                continue
    # 如果需要计算日期
    if calculate_date:
        # 转换结果为DataFrame
        result = pd.DataFrame({
            '最大回撤': max_drawdown_series,
            '开始日期': start_date_series,
            '结束日期': end_date_series,
            '修复日期': fix_date_series,
        }, index=dates_arr)
    # 如果不需要计算日期
    else:
        # 转换结果为DataFrame
        result = pd.DataFrame({
            '最大回撤': max_drawdown_series
        }, index=dates_arr)
    return result


# @mydb_module.TimeCompute4(text1='计算指定时间区间的最大回撤')
def Calculate_Max_Drawdown_Diff(diff: int, data: pd.DataFrame, calculate_date: bool = False) -> pd.DataFrame:
    """
    计算指定间隔时间的最大回撤
    :param diff: int, 计算收益率间隔天数
    :param data: DataFrame, 包含了单位净值和累计净值的结果
                            net_worth  accumulated_net
        net_worth_date
        2021-03-31         1.0000           1.0000
        2021-04-01         1.0000           1.0000
        2021-04-07         1.0000           1.0000
        2021-04-14         1.0004           1.0004
        2021-04-21         1.0010           1.0010
    :param calculate_date: bool, 是否计算最大回撤日期，默认不计算
    :return: result, DataFrame
            如果calculate_date为True，则返回结果为：
                             0   1   2
                2021-03-31 NaN NaT NaT
                2021-04-01 NaN NaT NaT
                2021-04-02 NaN NaT NaT
                2021-04-03 NaN NaT NaT
                2021-04-04 NaN NaT NaT
            如果calculate_date为False，则返回结果为：
                2021-03-31  0.0
                2021-04-01  0.0
                2021-04-02  0.0
                2021-04-03  0.0
                2021-04-04  0.0
    """
    # 如果数据不为空
    if data is not None and not data.empty:
        # 得到结果，注意这里diff+1是因为要包含当前日期
        result = Calculate_Max_Drawdown_Calculator(cum_nav_arr=data['accumulated_net'].values,
                                                   unit_nav_arr=data['net_worth'].values,
                                                   dates_arr=data.index,
                                                   window_size=diff + 1,
                                                   is_rolling=True, calculate_date=calculate_date)
        # 初始化前面的内容为空
        result.loc[result.index[:diff], '最大回撤'] = np.nan
        return result
    # 如果数据为空

    else:
        return None


# @mydb_module.TimeCompute4(text1='计算指定时间开始的最大回撤')
def Calculate_Max_Drawdown_From_Date(group: list, freq: str, index_name: list, data: pd.DataFrame,
                                     calculate_date: bool = False) -> pd.DataFrame:
    """
    计算本月、本季度、今年以来的最大回撤
    :param group: list, 对daily_growth的index进行分组的内容
    :param freq: str, 对daily_growth的index进行分组的频率
    :param index_name: list, 对daily_growth的index进行分组的索引名称
    :param data: DataFrame, 包含了单位净值和累计净值的结果
                            net_worth  accumulated_net
        net_worth_date
        2021-03-31         1.0000           1.0000
        2021-04-01         1.0000           1.0000
        2021-04-07         1.0000           1.0000
        2021-04-14         1.0004           1.0004
        2021-04-21         1.0010           1.0010
    :param calculate_date: bool, 是否计算最大回撤日期，默认不计算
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
            Freq: D, Name: this_quarter_max_drawdown, Length: 854, dtype: float64
    """
    # 初始化使用的日期字典
    use_dict = {'M': MonthEnd(-1), 'Q': QuarterEnd(-1), 'Y': YearEnd(-1)}
    # 如果净值数据不是空的
    if data is not None and not data.empty:
        # 按照日期进行分组
        groups = data.groupby(group, group_keys=False)
        # 用于保存最大回撤率计算结果的列表
        result_list = []
        # 按年进行循环计算
        for group_name, group_data in groups:
            # 如果分组数据不为空
            if not group_data.empty and not group_data.isnull().all().all():
                # 获取上个周期期末的日期
                start_date = group_data.index.min() + use_dict[freq]
                # 如果上个周期的期末日期不在index里面
                if start_date not in group_data.index and start_date in data.index:
                    # 添加结果到数据里面
                    group_data.loc[start_date, :] = data.loc[start_date, :]
                    # 按照日期index升序排列
                    group_data.sort_index(ascending=True, inplace=True)
                # 得到最大回撤结果
                group_result = Calculate_Max_Drawdown_Calculator(cum_nav_arr=group_data['accumulated_net'].values,
                                                                 unit_nav_arr=group_data['net_worth'].values,
                                                                 dates_arr=group_data.index,
                                                                 is_rolling=False, calculate_date=calculate_date)
                # 剔除上年度末日期的计算结果
                group_result.drop(start_date, axis=0, inplace=True, errors='ignore')
                # 结果添加到列表中
                result_list.append(group_result)
        # 如果有数据
        if len(result_list) > 0:
            # 所有计算结果合并成一个dataframe
            result = pd.concat(result_list, axis=0)
            return result
        # 如果没有数据
        else:
            return None
    # 如果净值数据为空
    else:
        return None


# @mydb_module.TimeCompute4(text1='计算成立以来的最大回撤')
def Calculate_Establishment_Max_Drawdown(data: pd.DataFrame, calculate_date: bool = False) -> pd.DataFrame:
    """
    计算成立以来最大回撤
    :param data: DataFrame, 包含了单位净值和累计净值的结果
                            net_worth  accumulated_net
        net_worth_date
        2021-03-31         1.0000           1.0000
        2021-04-01         1.0000           1.0000
        2021-04-07         1.0000           1.0000
        2021-04-14         1.0004           1.0004
        2021-04-21         1.0010           1.0010
    :param calculate_date: bool, 是否计算最大回撤日期，默认不计算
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
            Freq: D, Name: establishment_max_drawdown, Length: 854, dtype: float64
    """
    # 如果净值数据不是空的
    if data is not None and not data.empty:
        # 得到结果
        result = Calculate_Max_Drawdown_Calculator(cum_nav_arr=data['accumulated_net'].values,
                                                   unit_nav_arr=data['net_worth'].values,
                                                   dates_arr=data.index,
                                                   is_rolling=False, calculate_date=calculate_date)
        return result


def Calculate_Single_Max_Drawdown(data: pd.DataFrame, calculate_date: bool = False) -> pd.DataFrame:
    """
    计算单只产品的最大回撤和最大回撤日期
    :param data: DataFrame, 包含了单位净值和累计净值的结果
                            net_worth  accumulated_net
        net_worth_date
        2021-03-31         1.0000           1.0000
        2021-04-01         1.0000           1.0000
        2021-04-07         1.0000           1.0000
        2021-04-14         1.0004           1.0004
        2021-04-21         1.0010           1.0010
    :param calculate_date: bool, 是否计算最大回撤日期，默认不计算
    :return: 如果calculate_date为False，则返回DataFrame，包含单只产品的最大回撤，否则返回包含最大回撤和最大回撤日期的DataFrame
            只有最大回撤的结果，DataFrame, 一共11列，列名为：
            ['seven_day_max_drawdown', 'month_max_drawdown',
             'quarter_max_drawdown', 'half_max_drawdown',
             'one_year_max_drawdown', 'two_year_max_drawdown',
             'three_year_max_drawdown', 'this_month_max_drawdown',
             'this_quarter_max_drawdown', 'this_year_max_drawdown',
             'establishment_max_drawdown']
            同时有最大回撤和最大化回撤日期的DataFrame, 一共44列，列名为：
            ['seven_day_max_drawdown', 'seven_day_max_drawdown_start_date', 'seven_day_max_drawdown_end_date',
             'seven_day_max_drawdown_fix_date',
             'month_max_drawdown', 'month_max_drawdown_start_date', 'month_max_drawdown_end_date',
             'month_max_drawdown_fix_date'
             'quarter_max_drawdown', 'quarter_max_drawdown_start_date', 'quarter_max_drawdown_end_date',
             'quarter_max_drawdown_fix_date',
             'half_max_drawdown', 'half_max_drawdown_start_date', 'half_max_drawdown_end_date',
             'half_max_drawdown_fix_date',
             'one_year_max_drawdown', 'one_year_max_drawdown_start_date', 'one_year_max_drawdown_end_date',
             'one_year_max_drawdown_fix_date',
             'two_year_max_drawdown', 'two_year_max_drawdown_start_date', 'two_year_max_drawdown_end_date',
             'two_year_max_drawdown_fix_date',
             'three_year_max_drawdown', 'three_year_max_drawdown_start_date',
             'three_year_max_drawdown_end_date', 'three_year_max_drawdown_fix_date',
             'this_month_max_drawdown', 'this_month_max_drawdown_start_date',
             'this_month_max_drawdown_end_date', 'this_month_max_drawdown_fix_date',
             'this_quarter_max_drawdown', 'this_quarter_max_drawdown_start_date',
             'this_quarter_max_drawdown_end_date', 'this_quarter_max_drawdown_fix_date',
             'this_year_max_drawdown', 'this_year_max_drawdown_start_date', 'this_year_max_drawdown_end_date',
             'this_year_max_drawdown_fix_date',
             'establishment_max_drawdown', 'establishment_max_drawdown_start_date',
             'establishment_max_drawdown_end_date', 'establishment_max_drawdown_fix_date']
    """
    # 初始化列名列表
    columns_list1 = ['seven_day_max_drawdown', 'month_max_drawdown',
                     'quarter_max_drawdown', 'half_max_drawdown',
                     'one_year_max_drawdown', 'two_year_max_drawdown',
                     'three_year_max_drawdown', 'this_month_max_drawdown',
                     'this_quarter_max_drawdown', 'this_year_max_drawdown',
                     'establishment_max_drawdown']
    columns_list2 = ['seven_day_max_drawdown', 'seven_day_max_drawdown_start_date', 'seven_day_max_drawdown_end_date',
                     'seven_day_max_drawdown_fix_date',
                     'month_max_drawdown', 'month_max_drawdown_start_date', 'month_max_drawdown_end_date',
                     'month_max_drawdown_fix_date',
                     'quarter_max_drawdown', 'quarter_max_drawdown_start_date', 'quarter_max_drawdown_end_date',
                     'quarter_max_drawdown_fix_date',
                     'half_max_drawdown', 'half_max_drawdown_start_date', 'half_max_drawdown_end_date',
                     'half_max_drawdown_fix_date',
                     'one_year_max_drawdown', 'one_year_max_drawdown_start_date', 'one_year_max_drawdown_end_date',
                     'one_year_max_drawdown_fix_date',
                     'two_year_max_drawdown', 'two_year_max_drawdown_start_date', 'two_year_max_drawdown_end_date',
                     'two_year_max_drawdown_fix_date',
                     'three_year_max_drawdown', 'three_year_max_drawdown_start_date',
                     'three_year_max_drawdown_end_date', 'three_year_max_drawdown_fix_date',
                     'this_month_max_drawdown', 'this_month_max_drawdown_start_date',
                     'this_month_max_drawdown_end_date', 'this_month_max_drawdown_fix_date',
                     'this_quarter_max_drawdown', 'this_quarter_max_drawdown_start_date',
                     'this_quarter_max_drawdown_end_date', 'this_quarter_max_drawdown_fix_date',
                     'this_year_max_drawdown', 'this_year_max_drawdown_start_date', 'this_year_max_drawdown_end_date',
                     'this_year_max_drawdown_fix_date',
                     'establishment_max_drawdown', 'establishment_max_drawdown_start_date',
                     'establishment_max_drawdown_end_date', 'establishment_max_drawdown_fix_date']
    # 如果计算最大回撤日期
    if calculate_date:
        # 初始化结果
        max_drawdown = mydb_module.Return_Empty_Result(columns_list=columns_list2)
    # 如果不计算最大回撤日期
    else:
        # 初始化结果
        max_drawdown = mydb_module.Return_Empty_Result(columns_list=columns_list1)
    # 如果净值数据不是空的
    if data is not None and not data.empty:
        # 找到日期范围
        date_range = pd.date_range(start=data.index.min(), end=data.index.max(), freq='D')
        # 调整原始数据的日期进行计算
        use_data = data.reindex(index=date_range)
        """
        第一步，计算指定日期的最大回撤
        """
        # 调整index
        max_drawdown = max_drawdown.reindex(index=use_data.index)
        # 初始化对应的列名和数值
        use_name_list = ['seven_day_max_drawdown', 'month_max_drawdown', 'quarter_max_drawdown',
                         'half_max_drawdown', 'one_year_max_drawdown', 'two_year_max_drawdown',
                         'three_year_max_drawdown']
        use_num_list = [7, 30, 90, 180, 365, 730, 1095]
        # 如果计算最大回撤日期
        if calculate_date:
            # 循环计算
            for col_name, num in zip(use_name_list, use_num_list):
                # 计算指定日期的最大回撤
                max_drawdown[[col_name, col_name + '_start_date', col_name + '_end_date', col_name + '_fix_date']] = \
                    Calculate_Max_Drawdown_Diff(diff=num, data=use_data, calculate_date=calculate_date)
        # 如果不计算最大回撤日期
        else:
            # 循环计算
            for col_name, num in zip(use_name_list, use_num_list):
                # 计算指定日期的最大回撤
                max_drawdown[[col_name]] = Calculate_Max_Drawdown_Diff(diff=num, data=use_data,
                                                                       calculate_date=calculate_date)
        """
        第二步，计算本月、本季度、本年以来的最大回撤
        """
        # 初始化对应的列名和分组方式
        use_name_list2 = ['this_month_max_drawdown', 'this_quarter_max_drawdown',
                          'this_year_max_drawdown']
        use_group_list = [[use_data.index.year, use_data.index.month],
                          [use_data.index.year, use_data.index.quarter],
                          [use_data.index.year]]
        use_freq = ['M', 'Q', 'Y']
        use_index_name = [['year', 'month', 'date'],
                          ['year', 'quarter', 'date'],
                          ['year', 'date']]
        # 如果计算最大回撤日期
        if calculate_date:
            # 循环计算
            for col_name, group, freq, index_name in zip(use_name_list2, use_group_list, use_freq, use_index_name):
                # 计算指定日期的最大回撤
                max_drawdown[[col_name, col_name + '_start_date', col_name + '_end_date', col_name + '_fix_date']] = \
                    Calculate_Max_Drawdown_From_Date(group=group, freq=freq, index_name=index_name,
                                                     data=use_data, calculate_date=calculate_date)
        # 如果不计算最大回撤日期
        else:
            # 循环计算
            for col_name, group, freq, index_name in zip(use_name_list2, use_group_list, use_freq, use_index_name):
                # 计算指定日期的最大回撤
                max_drawdown[[col_name]] = \
                    Calculate_Max_Drawdown_From_Date(group=group, freq=freq, index_name=index_name, data=use_data,
                                                     calculate_date=calculate_date)
        """
        第三步，计算成立以来最大回撤
        """
        # 如果计算最大回撤日期
        if calculate_date:
            # 计算成立以来的最大回撤
            max_drawdown[['establishment_max_drawdown', 'establishment_max_drawdown_start_date',
                          'establishment_max_drawdown_end_date', 'establishment_max_drawdown_fix_date']] = \
                Calculate_Establishment_Max_Drawdown(data=use_data, calculate_date=calculate_date)
        # 如果不计算最大回撤日期
        else:
            # 计算成立以来的
            max_drawdown[['establishment_max_drawdown']] = Calculate_Establishment_Max_Drawdown(
                data=use_data, calculate_date=calculate_date)
    return max_drawdown


def Calculate_Max_Drawdown(db_info: DataBase_Info_module.DataBaseInfo, combined_net_value: pd.DataFrame,
                           interpolate_net_value: pd.DataFrame) -> pd.DataFrame:
    """
    计算所有的最大回撤
    :param db_info: DataBaseInfo, 数据库信息获取类
    :param combined_net_value: DataFrame, 包含了单位净值、累计净值、分红金额、万份收益、七日年化收益率
                            net_worth  accumulated_net  ...  revenue_per_10k_share  yield_7d
            net_worth_date                              ...
            2020-09-09         1.0000           1.0000  ...                    NaN       NaN
            2020-09-10         1.0001           1.0001  ...                    NaN       NaN
            2020-09-11         1.0001           1.0001  ...                    NaN       NaN
            2020-09-12         1.0002           1.0002  ...                    NaN       NaN
            2020-09-13         1.0003           1.0003  ...                    NaN       NaN
    :param interpolate_net_value: pd.DataFrame, 插值净值，包含了单位净值和累计净值的插值结果
                        interpolate_net_value  interpolate_accumulated_net_value
            2020-09-09                 1.0000                             1.0000
            2020-09-10                 1.0001                             1.0001
            2020-09-11                 1.0001                             1.0001
            2020-09-12                 1.0002                             1.0002
            2020-09-13                 1.0003                             1.0003
    :return: 最大回撤，包含了最大回撤和最大回撤时间，
            最大回撤：DataFrame, index是日期序列，和daily_growth一致
            columns包含了33列结果：
            ['seven_day_max_drawdown', 'seven_day_max_drawdown_start_date', 'seven_day_max_drawdown_end_date',
             'seven_day_max_drawdown_fix_date',
             'month_max_drawdown', 'month_max_drawdown_start_date', 'month_max_drawdown_end_date',
             'month_max_drawdown_fix_date'
             'quarter_max_drawdown', 'quarter_max_drawdown_start_date', 'quarter_max_drawdown_end_date',
             'quarter_max_drawdown_fix_date',
             'half_max_drawdown', 'half_max_drawdown_start_date', 'half_max_drawdown_end_date',
             'half_max_drawdown_fix_date',
             'one_year_max_drawdown', 'one_year_max_drawdown_start_date', 'one_year_max_drawdown_end_date',
             'one_year_max_drawdown_fix_date',
             'two_year_max_drawdown', 'two_year_max_drawdown_start_date', 'two_year_max_drawdown_end_date',
             'two_year_max_drawdown_fix_date',
             'three_year_max_drawdown', 'three_year_max_drawdown_start_date',
             'three_year_max_drawdown_end_date', 'three_year_max_drawdown_fix_date',
             'this_month_max_drawdown', 'this_month_max_drawdown_start_date',
             'this_month_max_drawdown_end_date', 'this_month_max_drawdown_fix_date',
             'this_quarter_max_drawdown', 'this_quarter_max_drawdown_start_date',
             'this_quarter_max_drawdown_end_date', 'this_quarter_max_drawdown_fix_date',
             'this_year_max_drawdown', 'this_year_max_drawdown_start_date', 'this_year_max_drawdown_end_date',
             'this_year_max_drawdown_fix_date',
             'establishment_max_drawdown', 'establishment_max_drawdown_start_date',
             'establishment_max_drawdown_end_date', 'establishment_max_drawdown_fix_date']
    """
    # 初始化列名列表
    columns_list = ['seven_day_max_drawdown', 'seven_day_max_drawdown_start_date', 'seven_day_max_drawdown_end_date',
                    'seven_day_max_drawdown_fix_date',
                    # 'seven_day_max_drawdown_duration', 'seven_day_max_drowdown_decline_days',
                    # 'seven_day_max_drawdown_fix_days',
                    'month_max_drawdown', 'month_max_drawdown_start_date', 'month_max_drawdown_end_date',
                    'month_max_drawdown_fix_date',
                    # 'month_max_drawdown_duration', 'month_max_drowdown_decline_days',
                    # 'month_max_drawdown_fix_days',
                    'quarter_max_drawdown', 'quarter_max_drawdown_start_date', 'quarter_max_drawdown_end_date',
                    'quarter_max_drawdown_fix_date',
                    # 'quarter_max_drawdown_duration', 'quarter_max_drowdown_decline_days',
                    # 'quarter_max_drawdown_fix_days',
                    'half_max_drawdown', 'half_max_drawdown_start_date', 'half_max_drawdown_end_date',
                    'half_max_drawdown_fix_date',
                    # 'half_max_drawdown_duration', 'half_max_drowdown_decline_days',
                    # 'half_max_drawdown_fix_days',
                    'one_year_max_drawdown', 'one_year_max_drawdown_start_date', 'one_year_max_drawdown_end_date',
                    'one_year_max_drawdown_fix_date',
                    # 'one_year_max_drawdown_duration', 'one_year_max_drowdown_decline_days',
                    # 'one_year_max_drawdown_fix_days',
                    'two_year_max_drawdown', 'two_year_max_drawdown_start_date', 'two_year_max_drawdown_end_date',
                    'two_year_max_drawdown_fix_date',
                    # 'two_year_max_drawdown_duration', 'two_year_max_drowdown_decline_days',
                    # 'two_year_max_drawdown_fix_days',
                    'three_year_max_drawdown', 'three_year_max_drawdown_start_date',
                    'three_year_max_drawdown_end_date', 'three_year_max_drawdown_fix_date',
                    # 'three_year_max_drawdown_duration', 'three_year_max_drowdown_decline_days',
                    # 'three_year_max_drawdown_fix_days',
                    'this_month_max_drawdown', 'this_month_max_drawdown_start_date',
                    'this_month_max_drawdown_end_date', 'this_month_max_drawdown_fix_date',
                    # 'this_month_max_drawdown_duration', 'this_month_max_drowdown_decline_days',
                    # 'this_month_max_drawdown_fix_days',
                    'this_quarter_max_drawdown', 'this_quarter_max_drawdown_start_date',
                    'this_quarter_max_drawdown_end_date', 'this_quarter_max_drawdown_fix_date',
                    # 'this_quarter_max_drawdown_duration', 'this_quarter_max_drowdown_decline_days',
                    # 'this_quarter_max_drawdown_fix_days',
                    'this_year_max_drawdown', 'this_year_max_drawdown_start_date', 'this_year_max_drawdown_end_date',
                    'this_year_max_drawdown_fix_date',
                    # 'this_year_max_drawdown_duration', 'this_year_max_drowdown_decline_days',
                    # 'this_year_max_drawdown_fix_days',
                    'establishment_max_drawdown', 'establishment_max_drawdown_start_date',
                    'establishment_max_drawdown_end_date', 'establishment_max_drawdown_fix_date'
                    # 'establishment_max_drawdown_duration', 'establishment_max_drowdown_decline_days',
                    # 'establishment_max_drawdown_fix_days',
                    ]
    # 初始化结果
    max_drawdown = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果是现金管理类
    if db_info.investment_type == '现金管理类':
        # 如果插值后的净值为空
        if interpolate_net_value is None or interpolate_net_value.empty:
            # 则直接返回空值
            return max_drawdown
        # 否则，使用插值后的净值数据
        else:
            # 选取需要的数据
            use_data = interpolate_net_value.copy()
            # 修改列名
            use_data.rename(columns={'interpolate_net_value': 'net_worth',
                                     'interpolate_accumulated_net_value': 'accumulated_net'}, inplace=True)
    # 如果不是现金管理类
    else:
        # 如果净值数据为空
        if combined_net_value is None or combined_net_value.empty:
            # 则直接返回空值
            return max_drawdown
        # 否则，使用原始净值数据
        else:
            # 选取需要的数据
            use_data = combined_net_value[['net_worth', 'accumulated_net']].copy()
    # 得到结果
    max_drawdown = Calculate_Single_Max_Drawdown(data=use_data, calculate_date=True)
    # 如果是现金管理类产品，将最大回撤设为0，相关日期设为空
    if db_info.investment_type == '现金管理类':
        for col in max_drawdown.columns:
            if col.endswith('_max_drawdown'):
                max_drawdown[col] = max_drawdown[col].where(max_drawdown[col].isna(), 0)
            elif any(col.endswith(suffix) for suffix in ['_start_date', '_end_date', '_fix_date']):
                max_drawdown[col] = max_drawdown[col].where(max_drawdown[col].isna(), pd.NaT)
    """
    加上日期限制，剔除掉最初份额成立日期前一天的结果
    """
    # 选取指定的日期范围
    max_drawdown = max_drawdown.loc[db_info.sub_product_start_date:use_data.index.max()].copy()
    return max_drawdown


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
    # 设置开始时间
    starttime0 = datetime.datetime.now()
    # 设置操作时间的中文格式
    starttime0_date = starttime0.strftime('%Y年%m月%d日')
    starttime0_time = starttime0.strftime('%H时%M分%S秒')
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
        # 第二步，获取合并后的净值数据
        use_text = 'combined_net_value'
        combined_net_value = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Combined_Net_Value_module.Get_Combined_Value)(
            db_info=db_info)
        # 第三步，获取插值净值和每日收益率
        use_text = 'interpolate_net_value\ndaily_growth'
        interpolate_net_value, daily_growth = mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=2)(
            Interpolate_Net_Value_Daily_Growth_module.Calculate_Interpolate_Net_Value_Daily_Growth)(
            db_info=db_info, combined_net_value=combined_net_value)
        # 第三步，计算最大回撤
        use_text = 'max_drawdown'
        max_drawdown = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Max_Drawdown)(
            db_info=db_info, combined_net_value=combined_net_value, interpolate_net_value=interpolate_net_value)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'daily_growth': daily_growth,
            'interpolate_net_value': interpolate_net_value,
            'max_drawdown': max_drawdown,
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
    # 设置结束时间
    endtime0 = datetime.datetime.now()
    # 设置操作时间的中文格式
    endtime0_date = endtime0.strftime('%Y年%m月%d日')
    endtime0_time = endtime0.strftime('%H时%M分%S秒')
    print('#' * 40)
    print('本次运行总结：')
    print('操作日期：' + CYAN + '{}'.format(starttime0_date) + END)
    print('操作时间：' + CYAN + '{}'.format(starttime0_time) + END)
    print('操作数量：' + CYAN + '{}'.format(len(product_ids)) + END)
    print('完成日期：' + CYAN + '{}'.format(endtime0_date) + END)
    print('完成时间：' + CYAN + '{}'.format(endtime0_time) + END)
    print('消耗时间：' + CYAN
          + '{}分{:.2f}秒'.format(int((endtime0 - starttime0).total_seconds() / 60),
                                  (endtime0 - starttime0).total_seconds() % 60) + END)
    print('#' * 40)
    return result


# 如果是主程序运行
if __name__ == '__main__':
    print()
    # 设置是否读取csv
    read_csv = False
    # 设置文件名称
    file_name = '最大回撤错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '最大回撤不对-20260309': '89e68284ab334def95284d9130073992'
            # '最大回撤开始日期确认': 'b8eb26ce0d18402c9c9d904151af4f8c',
            # '指标计算最大回撤没有更新到最新1': 'f730d4f37e4548709ceac4866ac2ed7b',
            # '指标计算最大回撤没有更新到最新2': '9ed5666f743a4f6f8fecdf16b0bc73ad',
            # '指标计算最大回撤没有更新到最新3': '0fc31bb8f543450e9c9c7ba11a8904b6',
            # '指标计算最大回撤没有更新到最新4': 'bd3fa176563c4147a8436146cce3c494',
            # '指标计算最大回撤没有更新到最新5': '7f2b9228c3c04a15901b4a270b3359dd',
            # '指标计算最大回撤没有更新到最新6': '25296b24c71b4c85a0f0074fd2b6c610',
            # '指标计算最大回撤没有更新到最新7': 'c890ce4b8ab84aab95c8b20a493f4f08',
            # '指标计算最大回撤没有更新到最新8': 'b465811db87740868f49e24d5eac5e6f',
            # '现金管理类一般理财2': 'eec4c345ae284d34b0deee0b1f2fe9b9',
            # "unsupported operand type(s) for -: 'numpy.ndarray' and 'Timedelta'": 'c257b2993a024c75a1e8ad60809f56d0',
            # '7日年化收益率不准-杭州银行': 'c257b2993a024c75a1e8ad60809f56d0',
            # '日期报错的一般理财5': 'dd6c3293203842979fe69db59860cc63',
            # "'<' not supported between instances of 'float' and 'NaTType'1": '2a9f3a88a4934b2fa4f3af44a0bf572c',
            # "'<' not supported between instances of 'float' and 'NaTType'2": '33177d7079434c28aab0936d39232716',
            # "'<' not supported between instances of 'float' and 'NaTType'3": '3675903b72fb4ec48630bb637e6838eb',
            # "'<' not supported between instances of 'float' and 'NaTType'4": '367bd6ecb4e4496b846d1cdc72fae7fa',
            # "'<' not supported between instances of 'float' and 'NaTType'5": '654194f2484c4cca87dc62660542b354',
            # "'<' not supported between instances of 'float' and 'NaTType'6": '65c31ed873bb44beb5c31cc1e4592cf4',
            # "'<' not supported between instances of 'float' and 'NaTType'7": '7e5771ef015447c09dbdfd38d72b361e',
            # "'<' not supported between instances of 'float' and 'NaTType'8": 'a39afbb6a87242f9be9a8e0d245988ff',
            # "'<' not supported between instances of 'float' and 'NaTType'9": 'c88a97cc3099435a811b9892f2957d56',
            # "'<' not supported between instances of 'float' and 'NaTType'10": 'd9c664743c2b4dd78debae4270006e17',
            # "'<' not supported between instances of 'float' and 'NaTType'11": 'e6e6b7e917bd4c44a9f87c3f46b2be8c',
            # "'<' not supported between instances of 'float' and 'NaTType'12": 'ee3003ff47d140cfb554cf8d1c85e76f',
            # "'<' not supported between instances of 'float' and 'NaTType'13": '00bc18ec99734016b4cc47cc7ec1d56f',
            # "'<' not supported between instances of 'float' and 'NaTType'14": '048132ff3fda4705ab3f17b83ea94e84',
            # "'<' not supported between instances of 'float' and 'NaTType'15": 'fa1ddcace859431489e1be849462ef3b',
            # "'NoneType' object is not subscriptableb": '99633be4c4443afaf3f14d92f30d06f',
            # '找不到列名的现金管理类理财1': '003a3824f6dc493bbc6c68db10cfa1f8',
            # '披露方式改变的现金管理类理财1': '311b97972d3646f78407277619f0c023',
            # '类型计算有误的一般理财1': '0096d51dcf0a46acb568ec3beb114524',
            # '报错为日期的一般理财3': '00a40cf15a6d4b32a57e99a0254f0763',
            # '日期报错的一般理财3': '004a9e64dc9c4fdb9a5fcb1f9fee2deb',
            # '日期报错的一般理财2': '001766c3236140279cd8f5277ab87d3c',
            # 'initial报错的一般理财1': '0258c224a3144ac084f45d8139b6143f',
            # 'initial报错的一般理财2': '0bd26f73427243399b7688587f68b3f8',
            # '尝试读取空字符的一般理财1': '02ef02ad4bac4966a3da76e2768ed220',
            # '净值全部为空的一般理财': '002a08376cdc42388163c163e5fbc3ac',
            # '更新较慢并且有异常值': '8c6434ed23fb434ab5d16f81e1d70231',
            # '计算特别慢的一般理财1': 'odd3317e014a4e2690187728ce86e737',
            # 'index没有年份的一般理财': '0c3f825c75e64afea931708f8ca47f87',
            # 'index出现空值的理财1': '94fa72ac3a164fd0a50cadb7eed9ac69',
            # '出现重复index的理财1': '856bd581f97940dc98d5c337048704b4',
            # '出现净值更早的一般理财1': '10f9a34aba76497fa3310d995dca81c7',
            # '固定收益类一般理财1': '0030a5c98fc843839833f59d498aad34',
            # '现金管理类一般理财1': '0030a5c98fc843839833f59d498aad34',
            # '现金管理类一般理财2': '37a93efb7de247039d99ac553fd056c4',
            # '新增份额的一般理财1': 'adf6603378ea40b3853a99cf54ea8da5',
            # '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            # '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            # '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            # '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            # '净值更新的结构理财1': 'jgfbdfd18eaeb04ab59efbb148c63110c6',
            # '开放式净值结构理财1': 'jgafaec1a53040454bbfd59ea097631340',
            # '封闭式净值结构理财1': 'jg42ec84beecfb4c6ca818b9f11a385d91',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
