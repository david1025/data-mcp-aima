"""
创建日期：2024年6月15日16点50分
创建人：崔彦达
本模块是目的是计算累计收益率

补充说明
增长率：这里是指从t1到t2，值从v1变为v2，增长率=(v2-v1)/v1=v2/v1-1，
        一般记为某某_growth, 例如daily_growth, 这是每日增长率，也是计算收益率等指标的基础
收益率：这里是指经过年化之后的增长率，一般记为某某_yield或某某_return
        例如，daily_yeild, 这是披露的每日收益率，已经年化之后的结果

模块包含函数解读：
1、 Calculate_Accumulated_Return_Diff(diff: int, daily_growth: pd.Series,
                                      accumulated_net_ratio: pd.Series = None,
                                      daily_growth_compound: bool = True) -> pd.Series
    计算指定间隔时间的累计收益率
    :param diff: int, 计算收益率间隔天数
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param accumulated_net_ratio: Series, 插值后的累计净值除以单位净值，如果有初始净值，那么第一天的就是累计净值除以初始净值
                                参考数据：
                                2021-04-01    1.000000
                                2021-04-02    1.000000
                                2021-04-03    1.000000
                                2021-04-04    1.000000
                                2021-04-05    1.000000
                                                ...
                                2023-07-29    1.069857
                                2023-07-30    1.069943
                                2023-07-31    1.070029
                                2023-08-01    1.070114
                                2023-08-02    1.070200
    :param daily_growth_compound: Boolean, 每日增长率是单利还是复利，默认为True，是复利方式
                                复利方式，是使用cumprod或np.prod
                                单利方式，是使用cumsum或np.sum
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

2、 Calculate_Accumulated_Return_From_Date(group: list, freq: str, daily_growth: pd.Series,
                                           accumulated_net_ratio: pd.Series = None,
                                           daily_growth_compound: bool = True) -> pd.Series
    计算本月、本季度、今年以来的累计收益率
    :param group: list, 对daily_growth的index进行分组的内容
    :param freq: str, 对daily_growth的index进行分组的频率
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param accumulated_net_ratio: Series, 插值后的累计净值除以单位净值，如果有初始净值，那么第一天的就是累计净值除以初始净值
                            参考数据：
                            2021-04-01    1.000000
                            2021-04-02    1.000000
                            2021-04-03    1.000000
                            2021-04-04    1.000000
                            2021-04-05    1.000000
                                            ...
                            2023-07-29    1.069857
                            2023-07-30    1.069943
                            2023-07-31    1.070029
                            2023-08-01    1.070114
                            2023-08-02    1.070200
    :param daily_growth_compound: Boolean, 每日增长率是单利还是复利，默认为True，是复利方式
                                复利方式，是使用cumprod或np.prod
                                单利方式，是使用cumsum或np.sum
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

3、 Calculate_Establishment_Accumulated_Return(daily_growth: pd.Series,
                                               accumulated_net_ratio: pd.Series = None,
                                               daily_growth_compound: bool = True) -> pd.Series
    计算成立以来累计收益率
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param accumulated_net_ratio: Series, 插值后的累计净值除以单位净值，如果有初始净值，那么第一天的就是累计净值除以初始净值
                            参考数据：
                            2021-04-01    1.000000
                            2021-04-02    1.000000
                            2021-04-03    1.000000
                            2021-04-04    1.000000
                            2021-04-05    1.000000
                                            ...
                            2023-07-29    1.069857
                            2023-07-30    1.069943
                            2023-07-31    1.070029
                            2023-08-01    1.070114
                            2023-08-02    1.070200
    :param daily_growth_compound: Boolean, 每日增长率是单利还是复利，默认为True，是复利方式
                                复利方式，是使用cumprod或np.prod
                                单利方式，是使用cumsum或np.sum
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

4、 Calculate_Accumulated_Return(daily_growth: pd.Series, accumulated_net_ratio: pd.Series = None,
                                 daily_growth_compound: bool = True) -> pd.DataFrame
    计算所有的累计收益率
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param accumulated_net_ratio: Series, 插值后的累计净值除以单位净值，如果有初始净值，那么第一天的就是累计净值除以初始净值
                                参考数据：
                                2021-04-01    1.000000
                                2021-04-02    1.000000
                                2021-04-03    1.000000
                                2021-04-04    1.000000
                                2021-04-05    1.000000
                                                ...
                                2023-07-29    1.069857
                                2023-07-30    1.069943
                                2023-07-31    1.070029
                                2023-08-01    1.070114
                                2023-08-02    1.070200
    :param daily_growth_compound: Boolean, 每日增长率是单利还是复利，默认为True，是复利方式
                                复利方式，是使用cumprod或np.prod
                                单利方式，是使用cumsum或np.sum
    :return: DataFrame, index是日期序列，和daily_growth一致
            columns包含了11列结果：
            'seven_day_accumulated_return', 'month_accumulated_return',
            'quarter_accumulated_return', 'half_accumulated_return',
            'one_year_accumulated_return', 'two_year_accumulated_return',
            'three_year_accumulated_return', 'this_month_accumulated_return',
            'this_quarter_accumulated_return', 'this_year_accumulated_return',
            'establishment_accumulated_return'

5、 Main_Mode(product_ids, savefile, savename)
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
# 导入合并后净值模块
import Combined_Net_Value_module
# 导入每日增长率模块
import Interpolate_Net_Value_Daily_Growth_module
# 导入累计净值与单位净值比率模块
import Accumulated_Net_Ratio_module


def Calculate_Accumulated_Return_Diff(diff: int, daily_growth: pd.Series,
                                      accumulated_net_ratio: pd.Series = None,
                                      daily_growth_compound: bool = True,
                                      investment_type: str = None) -> pd.Series:
    """
    计算指定间隔时间的累计收益率
    :param diff: int, 计算收益率间隔天数
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param accumulated_net_ratio: Series, 插值后的累计净值除以单位净值，如果有初始净值，那么第一天的就是累计净值除以初始净值
                                参考数据：
                                2021-04-01    1.000000
                                2021-04-02    1.000000
                                2021-04-03    1.000000
                                2021-04-04    1.000000
                                2021-04-05    1.000000
                                                ...
                                2023-07-29    1.069857
                                2023-07-30    1.069943
                                2023-07-31    1.070029
                                2023-08-01    1.070114
                                2023-08-02    1.070200
    :param daily_growth_compound: Boolean, 每日增长率是单利还是复利，默认为True，是复利方式
                                复利方式，是使用cumprod或np.prod
                                单利方式，是使用cumsum或np.sum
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
        # 如果是复利方式
        if daily_growth_compound:
            new = daily_growth + 1
            if investment_type == '现金管理类':
                mid_result = new.rolling(window=diff, min_periods=diff).apply(
                    lambda x: np.nan if np.any(np.isnan(x)) else np.prod(x), raw=True) - 1
            else:
                mid_result = new.rolling(window=diff, min_periods=diff).apply(
                    np.prod, raw=True) - 1
        else:
            if investment_type == '现金管理类':
                mid_result = daily_growth.rolling(window=diff, min_periods=diff).apply(
                    lambda x: np.nan if np.any(np.isnan(x)) else np.sum(x), raw=True)
            else:
                mid_result = daily_growth.rolling(window=diff, min_periods=diff).apply(
                    np.sum, raw=True)
        # 如果累计净值与单位净值比例序列为空
        if accumulated_net_ratio is None or accumulated_net_ratio.empty:
            # 那么设置为1的值
            use_accumulated_net_ratio = pd.Series(index=mid_result.index, data=1, dtype='float')
        # 如果不为空
        else:
            # 初始化使用的累计净值与单位净值的比例
            use_accumulated_net_ratio = pd.Series(index=mid_result.index, dtype='float')
            # 得到开始日期，也就是净值日期往后移动后的开始日期
            start_date = accumulated_net_ratio.index.min() + datetime.timedelta(days=diff)
            # 得到结束日期，也就是净值日期的最后日期
            end_date = accumulated_net_ratio.index.max() - datetime.timedelta(days=diff)
            # 然后进行赋值，这样就实现了累计净值与单位净值的比例向后移动diff天，
            # 并且accumulated_net_ratio的index与daily_growth的index一致，也和mid_result的index一致
            use_accumulated_net_ratio.loc[start_date:] = accumulated_net_ratio.loc[:end_date].values
        # 将最终结果乘以对应日期的累计净值除以单位净值
        result = mid_result * use_accumulated_net_ratio
    else:
        # 设置为空的结果
        result = pd.Series(dtype='float')
    return result


def Calculate_Accumulated_Return_From_Date(group: list, freq: str, daily_growth: pd.Series,
                                           accumulated_net_ratio: pd.Series = None,
                                           daily_growth_compound: bool = True,
                                           investment_type: str = None) -> pd.Series:
    """
    计算本月、本季度、今年以来的累计收益率
    :param group: list, 对daily_growth的index进行分组的内容
    :param freq: str, 对daily_growth的index进行分组的频率
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param accumulated_net_ratio: Series, 插值后的累计净值除以单位净值，如果有初始净值，那么第一天的就是累计净值除以初始净值
                            参考数据：
                            2021-04-01    1.000000
                            2021-04-02    1.000000
                            2021-04-03    1.000000
                            2021-04-04    1.000000
                            2021-04-05    1.000000
                                            ...
                            2023-07-29    1.069857
                            2023-07-30    1.069943
                            2023-07-31    1.070029
                            2023-08-01    1.070114
                            2023-08-02    1.070200
    :param daily_growth_compound: Boolean, 每日增长率是单利还是复利，默认为True，是复利方式
                                复利方式，是使用cumprod或np.prod
                                单利方式，是使用cumsum或np.sum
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
        groups = daily_growth.groupby(group, group_keys=False)
        skipna = investment_type != '现金管理类'
        if daily_growth_compound:
            mid_result = groups.apply(lambda x: (x.astype('float') + 1).cumprod(skipna=skipna) - 1)
        else:
            mid_result = groups.apply(lambda x: x.astype('float').cumsum(skipna=skipna))
        # 如果累计净值与单位净值比例序列为空
        if accumulated_net_ratio is None or accumulated_net_ratio.empty:
            # 那么设置为1的值
            use_accumulated_net_ratio = pd.Series(index=mid_result.index, data=1, dtype='float')
        # 如果不为空
        else:
            # 初始化使用的累计净值与单位净值的比例
            use_accumulated_net_ratio = pd.Series(index=mid_result.index, dtype='float')
            # 得到开始日期，也就是净值日期往后移动后的开始日期
            start_date = accumulated_net_ratio.index.min() + datetime.timedelta(days=1)
            # 得到结束日期，也就是净值日期的最后日期
            end_date = accumulated_net_ratio.index.max() - datetime.timedelta(days=1)
            # 然后进行赋值，这样就实现了累计净值与单位净值的比例向后移动diff天，
            # 并且accumulated_net_ratio的index与daily_growth的index一致，也和mid_result的index一致
            use_accumulated_net_ratio.loc[start_date:] = accumulated_net_ratio.loc[:end_date].values
        # 设置开始日期
        start_date = use_accumulated_net_ratio.index.min()
        # 然后获取所有日期的对应频率的开始日期
        # 这里有一个问题，就是成立日所在的月份、季度、年份，开始日期不再是成立日期，而是对应的期初日期，需要调整
        index_freq_start_date = mid_result.index.to_period(freq).start_time
        # 得到真实使用的列表，这样最小的是成立日期
        # 注意，这里的use_date_list长度和mid_result的长度是一样的
        use_date_list = [x if x >= start_date else start_date for x in index_freq_start_date]
        # 然后得到对应的累计净值与单位净值比例
        mid_accumulated_net_ratio = use_accumulated_net_ratio.loc[use_date_list]
        # 得到最终结果，将两边结果相乘，并且使用累计收益率的日期作为index
        result = pd.Series(index=mid_result.index, dtype='float',
                           data=mid_result.values * mid_accumulated_net_ratio.values)
    # 如果每日收益率为空
    else:
        # 设置为空数据
        result = pd.Series(dtype='float')
    return result


def Calculate_Establishment_Accumulated_Return(daily_growth: pd.Series,
                                               accumulated_net_ratio: pd.Series = None,
                                               daily_growth_compound: bool = True,
                                               investment_type: str = None) -> pd.Series:
    """
    计算成立以来累计收益率
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param accumulated_net_ratio: Series, 插值后的累计净值除以单位净值，如果有初始净值，那么第一天的就是累计净值除以初始净值
                            参考数据：
                            2021-04-01    1.000000
                            2021-04-02    1.000000
                            2021-04-03    1.000000
                            2021-04-04    1.000000
                            2021-04-05    1.000000
                                            ...
                            2023-07-29    1.069857
                            2023-07-30    1.069943
                            2023-07-31    1.070029
                            2023-08-01    1.070114
                            2023-08-02    1.070200
    :param daily_growth_compound: Boolean, 每日增长率是单利还是复利，默认为True，是复利方式
                                复利方式，是使用cumprod或np.prod
                                单利方式，是使用cumsum或np.sum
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
        skipna = investment_type != '现金管理类'
        if daily_growth_compound:
            mid_result = (daily_growth.astype('float') + 1).cumprod(skipna=skipna) - 1
        else:
            mid_result = daily_growth.astype('float').cumsum(skipna=skipna)
        # 如果累计净值与单位净值比例序列为空
        if accumulated_net_ratio is None or accumulated_net_ratio.empty:
            # 那么设置为1的值
            use_accumulated_net_ratio = pd.Series(index=mid_result.index, data=1, dtype='float')
        # 如果不为空
        else:
            # 使用原始结果
            use_accumulated_net_ratio = accumulated_net_ratio.copy()
            # 进行排序
            use_accumulated_net_ratio.sort_index(inplace=True)
        # 然后使用成立日当天的累计净值与单位净值的比例
        result = mid_result * use_accumulated_net_ratio.loc[use_accumulated_net_ratio.index.min()]
    # 如果没有每日增长率
    else:
        # 计算成立以来年化收益率，设置为空
        result = pd.Series(dtype='float')
    return result


def Calculate_Accumulated_Return(daily_growth: pd.Series, accumulated_net_ratio: pd.Series = None,
                                 daily_growth_compound: bool = True,
                                 investment_type: str = None) -> pd.DataFrame:
    """
    计算所有的累计收益率
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param accumulated_net_ratio: Series, 插值后的累计净值除以单位净值，如果有初始净值，那么第一天的就是累计净值除以初始净值
                                参考数据：
                                2021-04-01    1.000000
                                2021-04-02    1.000000
                                2021-04-03    1.000000
                                2021-04-04    1.000000
                                2021-04-05    1.000000
                                                ...
                                2023-07-29    1.069857
                                2023-07-30    1.069943
                                2023-07-31    1.070029
                                2023-08-01    1.070114
                                2023-08-02    1.070200
    :param daily_growth_compound: Boolean, 每日增长率是单利还是复利，默认为True，是复利方式
                                复利方式，是使用cumprod或np.prod
                                单利方式，是使用cumsum或np.sum
    :return: DataFrame, index是日期序列，和daily_growth一致
            columns包含了11列结果：
            ['seven_day_accumulated_return', 'month_accumulated_return',
             'quarter_accumulated_return', 'half_accumulated_return',
             'one_year_accumulated_return', 'two_year_accumulated_return',
             'three_year_accumulated_return', 'this_month_accumulated_return',
             'this_quarter_accumulated_return', 'this_year_accumulated_return',
             'establishment_accumulated_return']
    """
    # 初始化列名列表
    columns_list = ['seven_day_accumulated_return', 'month_accumulated_return',
                    'quarter_accumulated_return', 'half_accumulated_return',
                    'one_year_accumulated_return', 'two_year_accumulated_return',
                    'three_year_accumulated_return', 'this_month_accumulated_return',
                    'this_quarter_accumulated_return', 'this_year_accumulated_return',
                    'establishment_accumulated_return']
    # 初始化结果
    accumulated_return = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果每日增长率为空
    if daily_growth is None or daily_growth.empty:
        # 返回空值
        return accumulated_return
    # 补充日期列，目的是避免先计算的7日年化收益率，造成后面的日期减少
    accumulated_return = accumulated_return.reindex(daily_growth.index)
    """
    第一步，计算指定日期的累计收益率
    """
    # 初始化对应的列名和数值
    use_name_list = ['seven_day_accumulated_return', 'month_accumulated_return',
                     'quarter_accumulated_return', 'half_accumulated_return',
                     'one_year_accumulated_return', 'two_year_accumulated_return',
                     'three_year_accumulated_return']
    use_num_list = [7, 30, 90, 180, 365, 730, 1095]
    # 循环计算
    for col_name, num in zip(use_name_list, use_num_list):
        # 计算指定日期的累计收益率
        accumulated_return[col_name] = Calculate_Accumulated_Return_Diff(diff=num, daily_growth=daily_growth,
                                                                         accumulated_net_ratio=accumulated_net_ratio,
                                                                         daily_growth_compound=daily_growth_compound,
                                                                         investment_type=investment_type)
    """
    第二步，计算本月、本季度、本年以来的累计收益率
    """
    # 初始化对应的列名和分组方式
    use_name_list2 = ['this_month_accumulated_return', 'this_quarter_accumulated_return',
                      'this_year_accumulated_return']
    use_group_list = [[daily_growth.index.year, daily_growth.index.month],
                      [daily_growth.index.year, daily_growth.index.quarter],
                      [daily_growth.index.year]]
    use_freq = ['M', 'Q', 'Y']
    # 循环计算
    for col_name, group, freq in zip(use_name_list2, use_group_list, use_freq):
        # 计算从某个日期开始的累计收益率
        accumulated_return[col_name] = Calculate_Accumulated_Return_From_Date(group=group, freq=freq,
                                                                              daily_growth=daily_growth,
                                                                              accumulated_net_ratio=accumulated_net_ratio,
                                                                              daily_growth_compound=daily_growth_compound,
                                                                              investment_type=investment_type)
    """
    第三步，计算成立以来累计收益率
    """
    accumulated_return['establishment_accumulated_return'] = Calculate_Establishment_Accumulated_Return(
        daily_growth=daily_growth, accumulated_net_ratio=accumulated_net_ratio,
        daily_growth_compound=daily_growth_compound, investment_type=investment_type)
    # 调整格式
    accumulated_return = accumulated_return.astype('float')
    return accumulated_return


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
        # 第二步，获取合并后的净值数据
        use_text = 'combined_net_value'
        combined_net_value = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Combined_Net_Value_module.Get_Combined_Value)(
            db_info=db_info)
        # 第三步，获取产品插值净值和每日增长率
        use_text = 'interpolate_net_value\ndaily_growth'
        interpolate_net_value, daily_growth = mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=2)(
            Interpolate_Net_Value_Daily_Growth_module.Calculate_Interpolate_Net_Value_Daily_Growth)(
            db_info=db_info, combined_net_value=combined_net_value)
        # 第四步，计算累计净值除以单位净值的比例
        use_text = 'accmulated_net_ratio'
        accmulated_net_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Net_Ratio_module.Calculate_Accumulate_Net_Ratio)(
            db_info=db_info, interpolate_net_value=interpolate_net_value)
        # 第五步，计算累计收益率
        use_text = 'accumulated_return'
        accumulated_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Accumulated_Return)(
            daily_growth=daily_growth, accumulated_net_ratio=accmulated_net_ratio)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'daily_growth': daily_growth,
            'accmulated_net_ratio': accmulated_net_ratio,
            'accumulated_return': accumulated_return,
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
    file_name = '累计收益率错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '数据更新有问题': '164a1413a83043b39915edb532fb809f',
            '和3.0核验数据': '37a93efb7de247039d99ac553fd056c4',
            # '没有收益率但是有其他指标的一般理财1': '10415c0efacd4e329c69262976c37aeb',
            # 'attempt to get argmax of an empty sequence1': 'fbf0cd9bc0444640820db93532f2ea8d',
            # 'attempt to get argmax of an empty sequence2': '86ce3ec9e56449439c0aeb93f707e0f2 ',
            # 'attempt to get argmax of an empty sequence3': '9aca79af07f7495eb7c3be9e0f4e9564',
            # 'attempt to get argmax of an empty sequence4': '32a57ed5bc794d599886563d8158dbd0',
            # "Length of values (764) does not match length of index (827)":'abcea51201404e6db5f35f357f64975f',
            # '合并后的固定费率开始日期应大于等于累计收益率开始日期！2': 'bde41a83e02f4077942e6f489484628a',
            # 'index没有year属性': 'd2f544fe9bfa49779ab624ab71f1e9ec',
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
            '现金管理类一般理财1': '4fb2adbba89341108338ad1ecb92d4cb',
            '新增份额的一般理财1': 'adf6603378ea40b3853a99cf54ea8da5',
            '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            '净值更新的结构理财1': 'jgfbdfd18eaeb04ab59efbb148c63110c6',
            '开放式净值结构理财1': 'jgafaec1a53040454bbfd59ea097631340',
            '封闭式净值结构理财1': 'jg42ec84beecfb4c6ca818b9f11a385d91',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
