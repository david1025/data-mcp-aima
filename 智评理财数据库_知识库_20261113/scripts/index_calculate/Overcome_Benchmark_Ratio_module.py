"""
创建日期：2024年9月12日 16点46分
创建人：崔彦达

本模块用于计算产品每日年化单利收益率战胜每日业绩比较基准下限、上限、中枢的比例
模块包含函数解读：
1、Calculate_Overcome_Benchmark_Ratio_Diff(diff: int, daily_growth: pd.Series,
                                            daily_growth_benchmark: pd.DataFrame) -> pd.DataFrame:
    计算指定间隔时间的与业绩比较基准的胜率
    :param diff: int, 计算收益率间隔天数
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
            columns分别是下限和上限的每日增长率，部分情景下两边一致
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
    :return: result, DataFrame, 胜率结果，index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天,
            列一共分别是与业绩比较基准的下限、上限、中枢的胜率

2、 Calculate_Overcome_Benchmark_Ratio_From_Date(
        group: list, freq: str, daily_growth: pd.Series,
        daily_growth_benchmark: pd.DataFrame) -> pd.DataFrame
    计算本月、本季度、今年以来的胜率
    :param group: list, 对daily_growth的index进行分组的内容
    :param freq: str, 对daily_growth的index进行分组的频率
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
            columns分别是下限和上限的每日增长率，部分情景下两边一致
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
    :return: result, DataFrame, 胜率结果，index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天,
            列一共分别是与业绩比较基准的下限、上限、中枢的胜率

3、 Calculate_Establishment_Overcome_Benchmark_Ratio(
        daily_growth:pd.Series, daily_growth_benchmark:pd.DataFrame)->pd.DataFrame
    计算成立以来胜率
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
            columns分别是下限和上限的每日增长率，部分情景下两边一致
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
    :return: result, DataFrame, 胜率结果，index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天,
            列一共分别是与业绩比较基准的下限、上限、中枢的胜率

4、 Calculate_Overcome_Benchmark_Ratio(daily_growth: pd.Series, daily_growth_benchmark: pd.DataFrame) -> pd.DataFrame
    计算年化单利每日收益率与业绩比较基准相比的胜率
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
            columns分别是下限和上限的每日增长率，部分情景下两边一致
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
    :return: DataFrame, index是日期序列，和daily_growth一致
            columns包含了11列结果：
            ['seven_day_overcome_benchmark_lower_ratio', 'seven_day_overcome_benchmark_upper_ratio',
             'seven_day_overcome_benchmark_middle_ratio', 'month_overcome_benchmark_lower_ratio',
             'month_overcome_benchmark_upper_ratio', 'month_overcome_benchmark_middle_ratio',
             'quarter_overcome_benchmark_lower_ratio', 'quarter_overcome_benchmark_upper_ratio',
             'quarter_overcome_benchmark_middle_ratio', 'half_overcome_benchmark_lower_ratio',
             'half_overcome_benchmark_upper_ratio', 'half_overcome_benchmark_middle_ratio',
             'one_year_overcome_benchmark_lower_ratio', 'one_year_overcome_benchmark_upper_ratio',
             'one_year_overcome_benchmark_middle_ratio', 'two_year_overcome_benchmark_lower_ratio',
             'two_year_overcome_benchmark_upper_ratio', 'two_year_overcome_benchmark_middle_ratio',
             'three_year_overcome_benchmark_lower_ratio', 'three_year_overcome_benchmark_upper_ratio',
             'three_year_overcome_benchmark_middle_ratio', 'this_month_overcome_benchmark_lower_ratio',
             'this_month_overcome_benchmark_upper_ratio', 'this_month_overcome_benchmark_middle_ratio',
             'this_quarter_overcome_benchmark_lower_ratio', 'this_quarter_overcome_benchmark_upper_ratio',
             'this_quarter_overcome_benchmark_middle_ratio', 'this_year_overcome_benchmark_lower_ratio',
             'this_year_overcome_benchmark_upper_ratio', 'this_year_overcome_benchmark_middle_ratio',
             'establishment_overcome_benchmark_lower_ratio', 'establishment_overcome_benchmark_upper_ratio',
             'establishment_overcome_benchmark_middle_ratio', ]

5、 Calculate_Open_Period_Overcome_Benchmark_Ratio(db_info: DataBase_Info_module.DataBaseInfo,
                                                   daily_growth: pd.Series,
                                                   daily_growth_benchmark: pd.DataFrame) -> pd.DataFrame
    计算投资周期产品战胜业绩比较基准的胜率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
            columns分别是下限和上限的每日增长率，部分情景下两边一致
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
    :return: pd.DataFrame, 胜率数据，包含以下列：
            'period_start_date', 'period_end_date',
            'period_overcome_benchmark_lower_ratio',
            'period_overcome_benchmark_upper_ratio',
            'period_overcome_benchmark_middle_ratio'

6、 Main_Mode(product_ids, savefile, savename)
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
# 导入插值净值和每日增长率模块
import Interpolate_Net_Value_Daily_Growth_module
# 导入业绩比较基准累计收益率模块
import Accumulated_Return_Benchmark_module
# 导入业绩比较基准每日增长率模块
import Daily_Growth_Benchmark_module


def Calculate_Overcome_Benchmark_Ratio_Diff(diff: int, daily_growth: pd.Series,
                                            daily_growth_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    计算指定间隔时间的与业绩比较基准的胜率
    :param diff: int, 计算收益率间隔天数
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
            columns分别是下限和上限的每日增长率，部分情景下两边一致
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
    :return: result, DataFrame, 胜率结果，index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天,
            列一共分别是与业绩比较基准的下限、上限、中枢的胜率
    """
    # 如果产品或者业绩比较基准的每日增长率不是空的
    if daily_growth is not None and not daily_growth.empty \
            and daily_growth_benchmark is not None and not daily_growth_benchmark.empty:
        # 统一转换为 float 类型，避免 Decimal 类型的 NaN/Infinity 等特殊值导致 decimal.InvalidOperation
        # 只对数值列做转换，保留 benchmark_type 等字符串列
        daily_growth = pd.to_numeric(daily_growth, errors='coerce').astype(float)
        for _col in ['daily_growth_benchmark_lower', 'daily_growth_benchmark_upper']:
            if _col in daily_growth_benchmark.columns:
                daily_growth_benchmark[_col] = pd.to_numeric(
                    daily_growth_benchmark[_col], errors='coerce').astype(float)
        # 获取相减之后的结果
        daily_lower = daily_growth > daily_growth_benchmark['daily_growth_benchmark_lower']
        daily_upper = daily_growth > daily_growth_benchmark['daily_growth_benchmark_upper']
        daily_middle = daily_growth * 2 > (daily_growth_benchmark['daily_growth_benchmark_lower']
                                           + daily_growth_benchmark['daily_growth_benchmark_upper'])
        # 计算大于的数量
        daily_lower_count = daily_lower.rolling(window=f"{diff}D", min_periods=diff).sum()
        daily_upper_count = daily_upper.rolling(window=f"{diff}D", min_periods=diff).sum()
        daily_middle_count = daily_middle.rolling(window=f"{diff}D", min_periods=diff).sum()
        # 然后计算胜率
        daily_lower_ratio = daily_lower_count / diff
        daily_upper_ratio = daily_upper_count / diff
        daily_middle_ratio = daily_middle_count / diff
        # 组装结果
        result = pd.DataFrame({'_lower_ratio': daily_lower_ratio, '_upper_ratio': daily_upper_ratio,
                               '_middle_ratio': daily_middle_ratio}, index=daily_growth.index)
    # 如果原始参数为空
    else:
        # 设置为空的结果
        result = mydb_module.Return_Empty_Result(columns_list=['_lower_ratio', '_upper_ratio', '_middle_ratio'])
    return result


def Calculate_Overcome_Benchmark_Ratio_From_Date(
        group: list, freq: str, daily_growth: pd.Series,
        daily_growth_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    计算本月、本季度、今年以来的胜率
    :param group: list, 对daily_growth的index进行分组的内容
    :param freq: str, 对daily_growth的index进行分组的频率
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
            columns分别是下限和上限的每日增长率，部分情景下两边一致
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
    :return: result, DataFrame, 胜率结果，index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天,
            列一共分别是与业绩比较基准的下限、上限、中枢的胜率
    """
    # 如果产品或者业绩比较基准的每日增长率不是空的
    if daily_growth is not None and not daily_growth.empty \
            and daily_growth_benchmark is not None and not daily_growth_benchmark.empty:
        # 统一转换为 float 类型，避免 Decimal 类型的 NaN/Infinity 等特殊值导致 decimal.InvalidOperation
        # 只对数值列做转换，保留 benchmark_type 等字符串列
        daily_growth = pd.to_numeric(daily_growth, errors='coerce').astype(float)
        for _col in ['daily_growth_benchmark_lower', 'daily_growth_benchmark_upper']:
            if _col in daily_growth_benchmark.columns:
                daily_growth_benchmark[_col] = pd.to_numeric(
                    daily_growth_benchmark[_col], errors='coerce').astype(float)
        # 获取相减之后的结果
        daily_lower = daily_growth > daily_growth_benchmark['daily_growth_benchmark_lower']
        daily_upper = daily_growth > daily_growth_benchmark['daily_growth_benchmark_upper']
        daily_middle = daily_growth * 2 > (daily_growth_benchmark['daily_growth_benchmark_lower']
                                           + daily_growth_benchmark['daily_growth_benchmark_upper'])
        # 按照日期进行分组
        groups_lower = daily_lower.groupby(group, group_keys=False).cumsum()
        groups_upper = daily_upper.groupby(group, group_keys=False).cumsum()
        groups_middle = daily_middle.groupby(group, group_keys=False).cumsum()
        # 设置开始日期
        start_date = daily_growth.index.min()
        # 然后获取所有日期的对应频率的开始日期
        # 这里有一个问题，就是成立日所在的月份、季度、年份，开始日期不再是成立日期，而是对应的期初日期，需要调整
        index_freq_start_date = daily_growth.index.to_period(freq).start_time
        # 得到真实使用的列表，这样最小的是成立日期
        # 转化成Series
        start_date_series = pd.Series([x if x >= start_date else start_date for x in index_freq_start_date])
        # 得到每日累计收益率对应的天数
        time_diff = (pd.Series(daily_growth.index) - start_date_series).dt.days + 1
        # 修改index
        time_diff.index = daily_growth.index
        # 计算胜率
        daily_lower_ratio = groups_lower / time_diff
        daily_upper_ratio = groups_upper / time_diff
        daily_middle_ratio = groups_middle / time_diff
        # 组装结果
        result = pd.DataFrame({'_lower_ratio': daily_lower_ratio, '_upper_ratio': daily_upper_ratio,
                               '_middle_ratio': daily_middle_ratio}, index=daily_growth.index)
    # 如果原始参数为空
    else:
        # 设置为空的结果
        result = mydb_module.Return_Empty_Result(columns_list=['_lower_ratio', '_upper_ratio', '_middle_ratio'])
    return result


def Calculate_Establishment_Overcome_Benchmark_Ratio(
        daily_growth: pd.Series, daily_growth_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    计算成立以来胜率
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
            columns分别是下限和上限的每日增长率，部分情景下两边一致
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
    :return: result, DataFrame, 胜率结果，index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天,
            列一共分别是与业绩比较基准的下限、上限、中枢的胜率
    """
    # 如果产品或者业绩比较基准的每日增长率不是空的
    if daily_growth is not None and not daily_growth.empty \
            and daily_growth_benchmark is not None and not daily_growth_benchmark.empty:
        # 统一转换为 float 类型，避免 Decimal 类型的 NaN/Infinity 等特殊值导致 decimal.InvalidOperation
        # 只对数值列做转换，保留 benchmark_type 等字符串列
        daily_growth = pd.to_numeric(daily_growth, errors='coerce').astype(float)
        for _col in ['daily_growth_benchmark_lower', 'daily_growth_benchmark_upper']:
            if _col in daily_growth_benchmark.columns:
                daily_growth_benchmark[_col] = pd.to_numeric(
                    daily_growth_benchmark[_col], errors='coerce').astype(float)
        # 获取相减之后的结果
        daily_lower = daily_growth > daily_growth_benchmark['daily_growth_benchmark_lower']
        daily_upper = daily_growth > daily_growth_benchmark['daily_growth_benchmark_upper']
        daily_middle = daily_growth * 2 > (daily_growth_benchmark['daily_growth_benchmark_lower']
                                           + daily_growth_benchmark['daily_growth_benchmark_upper'])
        # 计算成立以来战胜的数量
        daily_lower_count = daily_lower.cumsum()
        daily_upper_count = daily_upper.cumsum()
        daily_middle_count = daily_middle.cumsum()
        # 计算得到时间间隔
        time_diff = (daily_growth.index - daily_growth.index.min()).days + 1
        # 计算胜率
        daily_lower_ratio = daily_lower_count / time_diff
        daily_upper_ratio = daily_upper_count / time_diff
        daily_middle_ratio = daily_middle_count / time_diff
        # 组装结果
        result = pd.DataFrame({'_lower_ratio': daily_lower_ratio, '_upper_ratio': daily_upper_ratio,
                               '_middle_ratio': daily_middle_ratio}, index=daily_growth.index)
    # 如果原始参数为空
    else:
        # 设置为空的结果
        result = mydb_module.Return_Empty_Result(columns_list=['_lower_ratio', '_upper_ratio', '_middle_ratio'])
    return result


def Calculate_Overcome_Benchmark_Ratio(db_info: DataBase_Info_module.DataBaseInfo,
                                       daily_growth: pd.Series, daily_growth_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    计算年化单利每日收益率与业绩比较基准相比的胜率
    :param db_info: DataBaseInfo, 数据库信息
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
            columns分别是下限和上限的每日增长率，部分情景下两边一致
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
    :return: DataFrame, index是日期序列，和daily_growth一致
            columns包含了33列结果：
            ['seven_day_overcome_benchmark_lower_ratio', 'seven_day_overcome_benchmark_upper_ratio',
             'seven_day_overcome_benchmark_middle_ratio', 'month_overcome_benchmark_lower_ratio',
             'month_overcome_benchmark_upper_ratio', 'month_overcome_benchmark_middle_ratio',
             'quarter_overcome_benchmark_lower_ratio', 'quarter_overcome_benchmark_upper_ratio',
             'quarter_overcome_benchmark_middle_ratio', 'half_overcome_benchmark_lower_ratio',
             'half_overcome_benchmark_upper_ratio', 'half_overcome_benchmark_middle_ratio',
             'one_year_overcome_benchmark_lower_ratio', 'one_year_overcome_benchmark_upper_ratio',
             'one_year_overcome_benchmark_middle_ratio', 'two_year_overcome_benchmark_lower_ratio',
             'two_year_overcome_benchmark_upper_ratio', 'two_year_overcome_benchmark_middle_ratio',
             'three_year_overcome_benchmark_lower_ratio', 'three_year_overcome_benchmark_upper_ratio',
             'three_year_overcome_benchmark_middle_ratio', 'this_month_overcome_benchmark_lower_ratio',
             'this_month_overcome_benchmark_upper_ratio', 'this_month_overcome_benchmark_middle_ratio',
             'this_quarter_overcome_benchmark_lower_ratio', 'this_quarter_overcome_benchmark_upper_ratio',
             'this_quarter_overcome_benchmark_middle_ratio', 'this_year_overcome_benchmark_lower_ratio',
             'this_year_overcome_benchmark_upper_ratio', 'this_year_overcome_benchmark_middle_ratio',
             'establishment_overcome_benchmark_lower_ratio', 'establishment_overcome_benchmark_upper_ratio',
             'establishment_overcome_benchmark_middle_ratio', ]
    """
    # 初始化列名列表
    columns_list = ['seven_day_overcome_benchmark_lower_ratio', 'seven_day_overcome_benchmark_upper_ratio',
                    'seven_day_overcome_benchmark_middle_ratio', 'month_overcome_benchmark_lower_ratio',
                    'month_overcome_benchmark_upper_ratio', 'month_overcome_benchmark_middle_ratio',
                    'quarter_overcome_benchmark_lower_ratio', 'quarter_overcome_benchmark_upper_ratio',
                    'quarter_overcome_benchmark_middle_ratio', 'half_overcome_benchmark_lower_ratio',
                    'half_overcome_benchmark_upper_ratio', 'half_overcome_benchmark_middle_ratio',
                    'one_year_overcome_benchmark_lower_ratio', 'one_year_overcome_benchmark_upper_ratio',
                    'one_year_overcome_benchmark_middle_ratio', 'two_year_overcome_benchmark_lower_ratio',
                    'two_year_overcome_benchmark_upper_ratio', 'two_year_overcome_benchmark_middle_ratio',
                    'three_year_overcome_benchmark_lower_ratio', 'three_year_overcome_benchmark_upper_ratio',
                    'three_year_overcome_benchmark_middle_ratio', 'this_month_overcome_benchmark_lower_ratio',
                    'this_month_overcome_benchmark_upper_ratio', 'this_month_overcome_benchmark_middle_ratio',
                    'this_quarter_overcome_benchmark_lower_ratio', 'this_quarter_overcome_benchmark_upper_ratio',
                    'this_quarter_overcome_benchmark_middle_ratio', 'this_year_overcome_benchmark_lower_ratio',
                    'this_year_overcome_benchmark_upper_ratio', 'this_year_overcome_benchmark_middle_ratio',
                    'establishment_overcome_benchmark_lower_ratio', 'establishment_overcome_benchmark_upper_ratio',
                    'establishment_overcome_benchmark_middle_ratio', ]
    # 初始化结果
    overcome_benchmark_ratio = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 获取对应的业绩比较基准类型
    benchmark_type = db_info.benchmark_type
    # 如果每日增长率为空
    if daily_growth is None or daily_growth.empty:
        # 返回空值
        return overcome_benchmark_ratio
    # 如果业绩比较基准的每日增长率为空
    if daily_growth_benchmark is None or daily_growth_benchmark.empty:
        # 返回空值
        return overcome_benchmark_ratio
    # 初始化结果
    overcome_benchmark_ratio = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 获取索引的最小值和最大值，确保两边一致
    min_index = max(daily_growth.index.min(), daily_growth_benchmark.index.min())
    max_index = min(daily_growth.index.max(), daily_growth_benchmark.index.max())
    # 调整索引
    new_daily_growth = daily_growth.loc[min_index:max_index]
    new_daily_growth_benchmark = daily_growth_benchmark.loc[min_index:max_index]
    """
    第一步，计算指定日期的胜率
    """
    # 初始化对应的列名和数值
    use_name_list = ['seven_day_overcome_benchmark', 'month_overcome_benchmark',
                     'quarter_overcome_benchmark', 'half_overcome_benchmark',
                     'one_year_overcome_benchmark', 'two_year_overcome_benchmark',
                     'three_year_overcome_benchmark']
    use_num_list = [7, 30, 90, 180, 365, 730, 1095]
    # 循环计算
    for col_name, num in zip(use_name_list, use_num_list):
        # 计算指定日期的胜率
        overcome_benchmark_ratio[[col_name + '_lower_ratio',
                                  col_name + '_upper_ratio',
                                  col_name + '_middle_ratio']] = Calculate_Overcome_Benchmark_Ratio_Diff(
            diff=num, daily_growth=new_daily_growth, daily_growth_benchmark=new_daily_growth_benchmark)

    """
    第二步，计算本月、本季度、本年以来的胜率
    """
    # 初始化对应的列名和分组方式
    use_name_list2 = ['this_month_overcome_benchmark', 'this_quarter_overcome_benchmark',
                      'this_year_overcome_benchmark']
    use_group_list = [[new_daily_growth.index.year, new_daily_growth.index.month],
                      [new_daily_growth.index.year, new_daily_growth.index.quarter],
                      [new_daily_growth.index.year]]
    use_freq = ['M', 'Q', 'Y']
    # 循环计算
    for col_name, group, freq in zip(use_name_list2, use_group_list, use_freq):
        # 计算从某个日期开始的胜率
        overcome_benchmark_ratio[[col_name + '_lower_ratio',
                                  col_name + '_upper_ratio',
                                  col_name + '_middle_ratio']] = Calculate_Overcome_Benchmark_Ratio_From_Date(
            group=group, freq=freq, daily_growth=new_daily_growth,
            daily_growth_benchmark=new_daily_growth_benchmark)
    """
    第三步，计算成立以来胜率
    """
    # 计算成立以来的胜率
    overcome_benchmark_ratio[['establishment_overcome_benchmark_lower_ratio',
                              'establishment_overcome_benchmark_upper_ratio',
                              'establishment_overcome_benchmark_middle_ratio']] = \
        Calculate_Establishment_Overcome_Benchmark_Ratio(
            daily_growth=new_daily_growth, daily_growth_benchmark=new_daily_growth_benchmark)
    # 调整格式
    overcome_benchmark_ratio = overcome_benchmark_ratio.astype('float')
    return overcome_benchmark_ratio


def Calculate_Open_Period_Overcome_Benchmark_Ratio(db_info: DataBase_Info_module.DataBaseInfo,
                                                   daily_growth: pd.Series,
                                                   daily_growth_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    计算投资周期产品战胜业绩比较基准的胜率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
            columns分别是下限和上限的每日增长率，部分情景下两边一致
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
    :return: pd.DataFrame, 胜率数据，包含以下列：
            'period_start_date', 'period_end_date',
            'period_overcome_benchmark_lower_ratio',
            'period_overcome_benchmark_upper_ratio',
            'period_overcome_benchmark_middle_ratio'
    """
    # 初始化列名列表
    columns_list = ['period_start_date', 'period_end_date',
                    'period_overcome_benchmark_lower_ratio',
                    'period_overcome_benchmark_upper_ratio',
                    'period_overcome_benchmark_middle_ratio']
    # 获取开放周期的数据
    open_date = db_info.Get_Product_Open_Data()
    # 判断数据是否为空
    open_date_empty = open_date is None or open_date.empty
    daily_growth_empty = daily_growth is None or daily_growth.empty
    # 如果开放周期为空或每日增长率为空或业绩比较基准为空，则直接返回空结果
    if open_date_empty or daily_growth_empty:
        return mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 判断数据是否为空
    daily_growth_benchmark_empty = daily_growth_benchmark is None or daily_growth_benchmark.empty
    # 如果开放周期为空或每日增长率为空或业绩比较基准为空，则直接返回空结果
    if daily_growth_benchmark_empty:
        return mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 获取索引的最小值和最大值，确保两边一致
    min_index = max(daily_growth.index.min(), daily_growth_benchmark.index.min())
    max_index = min(daily_growth.index.max(), daily_growth_benchmark.index.max())
    # 调整索引
    new_daily_growth = daily_growth.loc[min_index:max_index]
    new_daily_growth_benchmark = daily_growth_benchmark.loc[min_index:max_index]
    # 初始化结果列表
    period_overcome_benchmark_ratio_list = []
    # 获取比较后的结果，是否大于业绩比较基准的下限、上限和中枢
    daily_lower = new_daily_growth > new_daily_growth_benchmark['daily_growth_benchmark_lower']
    daily_upper = new_daily_growth > new_daily_growth_benchmark['daily_growth_benchmark_upper']
    daily_middle = new_daily_growth * 2 > (new_daily_growth_benchmark['daily_growth_benchmark_lower']
                                           + new_daily_growth_benchmark['daily_growth_benchmark_upper'])
    # 开始对每个开放周期进行循环
    for num in range(len(open_date)):
        # 如果是第一个开放周期，并且是第一个成立的子产品
        if num == 0 and db_info.is_first_sub_product:
            # 使用的投资周期开始日期就是子产品的成立日期，也就是后面的每日增长率的开始日期
            use_period_start_date = pd.to_datetime(db_info.sub_product_start_date)
        # 如果不是第一个成立子产品的开放周期
        else:
            # 开始日期就是投资周开始日期加一天，因为投资周期开始日期是净值确认日
            use_period_start_date = pd.to_datetime(open_date['period_start_date'].values[num]) \
                                    + datetime.timedelta(days=1)
        # 获取保存的日期
        period_start_date = pd.to_datetime(open_date['period_start_date'].values[num])
        period_end_date = pd.to_datetime(open_date['period_end_date'].values[num])
        # 获取对应天数
        days = (period_end_date - use_period_start_date).days + 1
        # 判断开放周期是否符合要求
        if min_index <= use_period_start_date <= max_index and \
                min_index <= period_end_date <= max_index:
            # 获取开放周期的比较结果
            use_daily_lower = daily_lower[use_period_start_date:period_end_date]
            use_daily_upper = daily_upper[use_period_start_date:period_end_date]
            use_daily_middle = daily_middle[use_period_start_date:period_end_date]
            # 计算成立以来战胜的数量
            daily_lower_count = use_daily_lower.sum()
            daily_upper_count = use_daily_upper.sum()
            daily_middle_count = use_daily_middle.sum()
            """
            计算胜率
            """
            # 计算胜率
            period_overcome_benchmark_lower_ratio = daily_lower_count / days
            period_overcome_benchmark_upper_ratio = daily_upper_count / days
            period_overcome_benchmark_middle_ratio = daily_middle_count / days
            # 添加结果到列表
            period_overcome_benchmark_ratio_list.append(pd.Series(
                data={'period_start_date': period_start_date,
                      'period_end_date': period_end_date,
                      'period_overcome_benchmark_lower_ratio': period_overcome_benchmark_lower_ratio,
                      'period_overcome_benchmark_upper_ratio': period_overcome_benchmark_upper_ratio,
                      'period_overcome_benchmark_middle_ratio': period_overcome_benchmark_middle_ratio}))
    # 检查最后结果列表是否为空
    if len(period_overcome_benchmark_ratio_list) != 0:
        # 得到拼接后的结果
        period_overcome_benchmark_ratio = pd.concat(period_overcome_benchmark_ratio_list, axis=1).T
        return period_overcome_benchmark_ratio
    # 如果为空
    else:
        return mydb_module.Return_Empty_Result(columns_list=columns_list)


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
        # 第三步，获取每日增长率
        use_text = 'interpolate_net_value\ndaily_growth'
        interpolate_net_value, daily_growth = mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=2)(
            Interpolate_Net_Value_Daily_Growth_module.Calculate_Interpolate_Net_Value_Daily_Growth)(
            db_info=db_info, combined_net_value=combined_net_value)
        # 第四步，计算业绩比较基准的每日增长率
        use_text = 'daily_growth_benchmark'
        daily_growth_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Daily_Growth_Benchmark_module.Calculate_Daily_Growth_Benchmark)(db_info=db_info)
        # 第五步，计算业绩比较基准的累计收益率
        use_text = 'accumulated_return_benchmark'
        accumulated_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Return_Benchmark_module.Calculate_Accumulated_Return_Benchmark)(
            daily_growth_benchmark=daily_growth_benchmark)
        # 第六步，计算年化单利收益率与业绩比较基准战胜比率
        use_text = 'overcome_benchamrk_ratio'
        overcome_benchamrk_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Overcome_Benchmark_Ratio)(
            db_info=db_info, daily_growth=daily_growth, daily_growth_benchmark=daily_growth_benchmark)
        # 第七步，计算年化单利收益率与业绩比较基准在开放周期内的胜率
        use_text = 'period_overcome_benchamrk_ratio'
        period_overcome_benchamrk_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Open_Period_Overcome_Benchmark_Ratio)(
            db_info=db_info, daily_growth=daily_growth,
            daily_growth_benchmark=daily_growth_benchmark)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'daily_growth': daily_growth,
            'daily_growth_benchmark': daily_growth_benchmark,
            'accumulated_return_benchmark': accumulated_return_benchmark,
            'overcome_benchamrk_ratio': overcome_benchamrk_ratio,
            'period_overcome_benchamrk_ratio': period_overcome_benchamrk_ratio,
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
    file_name = '胜率错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            # 'Can only compare identically-labeled Series objects': '004a9e64dc9c4fdb9a5fcb1f9fee2deb',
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
            '数值型和范围型': '02a18ad4873144eabd0a6ed848ee76f5',
            '开放式单一利率型': '00372b3c24b14c0ebad33b0b1083b2cf',
            '开放式债券指数型': '000e0987072d40dc886556784254f9b3',
            '开放式股票指数型': '000a9e4bf7b849caa3324e3037ccfa49',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
