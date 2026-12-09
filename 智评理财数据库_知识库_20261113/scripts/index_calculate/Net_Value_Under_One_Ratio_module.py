"""
创建日期：2024年10月9日 16点30分
创建人：崔彦达

本模块用于计算产品的破净率，分别从单位净值和累计净值两个角度计算
模块包含函数解读：
1、Calculate_Overcome_Benchmark_Ratio_Diff(diff: int, daily_growth: pd.Series, daily_growth_benchmark: pd.DataFrame) -> pd.DataFrame:
    计算指定间隔时间的与业绩比较基准的胜率
    :param diff: int, 计算收益率间隔天数
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天，columns分别是下限和上限的每日增长率，部分情景下两边一致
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
    :return: result, DataFrame, 胜率结果，index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天，列一共分别是与业绩比较基准的下限、上限、中枢的胜率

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
# 导入合并净值模块
import Combined_Net_Value_module


def Calculate_Net_Value_Under_One_Ratio_Diff(diff: int, net_value: pd.DataFrame) -> pd.DataFrame:
    """
    计算指定间隔时间的破净率
    :param diff: int, 计算收益率间隔天数
    :param net_value: DataFrame, 记录单位净值、累计净值，日期按天记录，中间会有缺失值
                            参考数据：
                                          net_worth    accumulated_net
                            jz_date
                            2021-04-01  1.0000  1.0000
                            2021-04-07  1.0000  1.0000
                            2021-04-14  1.0004  1.0004
                            2021-04-21  1.0010  1.0010
                            2021-04-28  1.0017  1.0017
    :return: result, DataFrame, 破净率，index是日期序列，columns是破净净值数量占据披露净值的数量，同时计算单位净值和累计净值
    """
    # 如果净值数据不为空
    if net_value is not None and not net_value.empty:
        """
        获取处理后的判断结果
        """
        # 找到单位净值和累计净值不为空的判断结果
        net_value_not_null = ~net_value['net_worth'].isna()
        accumulated_net_value_not_null = ~net_value['accumulated_net'].isna()
        # 找到不为空的净值中低于1的结果
        net_value_under_one = (net_value['net_worth'] < 1) & net_value_not_null
        accumulated_net_value_under_one = (net_value['accumulated_net'] < 1) & accumulated_net_value_not_null
        """
        计算数量
        """
        # 计算破净数量
        net_value_under_one_count = net_value_under_one.rolling(window=f"{diff}D", min_periods=diff).sum()
        accumulated_net_value_under_one_count = accumulated_net_value_under_one.rolling(window=f"{diff}D",
                                                                                        min_periods=diff).sum()
        # 计算披露数量
        net_value_count = net_value_not_null.rolling(window=f"{diff}D", min_periods=diff).sum()
        accumulated_net_value_count = accumulated_net_value_not_null.rolling(window=f"{diff}D", min_periods=diff).sum()
        """
        计算破净率
        """
        # 计算破净率
        net_value_under_one_ratio = net_value_under_one_count / net_value_count
        accumulated_net_value_under_one_ratio = accumulated_net_value_under_one_count / accumulated_net_value_count
        # 设置结果
        result = pd.DataFrame({'_net_value_under_one_ratio': net_value_under_one_ratio,
                               '_accumulated_net_value_under_one_ratio': accumulated_net_value_under_one_ratio},
                              index=net_value.index)
    # 如果原始参数为空
    else:
        # 设置为空的结果
        result = mydb_module.Return_Empty_Result(
            columns_list=['_net_value_under_one_ratio', '_accumulated_net_value_under_one_ratio'])
    return result


def Calculate_Net_Value_Under_One_Ratio_From_Date(group: list, freq: str, net_value: pd.DataFrame) -> pd.DataFrame:
    """
    计算本月、本季度、今年以来的破净率
    :param group: list, 对daily_growth的index进行分组的内容
    :param freq: str, 对daily_growth的index进行分组的频率
    :param net_value: DataFrame, 记录单位净值、累计净值，日期按天记录，中间会有缺失值
                            参考数据：
                                          net_worth    accumulated_net
                            jz_date
                            2021-04-01  1.0000  1.0000
                            2021-04-07  1.0000  1.0000
                            2021-04-14  1.0004  1.0004
                            2021-04-21  1.0010  1.0010
                            2021-04-28  1.0017  1.0017
    :return: result, DataFrame, 破净率，index是日期序列，columns是破净净值数量占据披露净值的数量，同时计算单位净值和累计净值
    """
    # 如果净值数据不是空的
    if net_value is not None and not net_value.empty:
        """
        获取处理后的判断结果
        """
        # 找到单位净值和累计净值不为空的判断结果
        net_value_not_null = ~net_value['net_worth'].isna()
        accumulated_net_value_not_null = ~net_value['accumulated_net'].isna()
        # 找到不为空的净值中低于1的结果
        net_value_under_one = (net_value['net_worth'] < 1) & net_value_not_null
        accumulated_net_value_under_one = (net_value['accumulated_net'] < 1) & accumulated_net_value_not_null
        """
        计算数量
        """
        # 计算破净数量
        net_value_under_one_count = net_value_under_one.groupby(group, group_keys=False).cumsum()
        accumulated_net_value_under_one_count = accumulated_net_value_under_one.groupby(group,
                                                                                        group_keys=False).cumsum()
        # 计算披露数量
        net_value_count = net_value_not_null.groupby(group, group_keys=False).cumsum()
        accumulated_net_value_count = accumulated_net_value_not_null.groupby(group, group_keys=False).cumsum()
        """
        计算破净率
        """
        # 计算破净率
        net_value_under_one_ratio = net_value_under_one_count / net_value_count
        accumulated_net_value_under_one_ratio = accumulated_net_value_under_one_count / accumulated_net_value_count
        # 设置结果
        result = pd.DataFrame({'_net_value_under_one_ratio': net_value_under_one_ratio,
                               '_accumulated_net_value_under_one_ratio': accumulated_net_value_under_one_ratio},
                              index=net_value.index)
    # 如果原始参数为空
    else:
        # 设置为空的结果
        result = mydb_module.Return_Empty_Result(
            columns_list=['_net_value_under_one_ratio', '_accumulated_net_value_under_one_ratio'])
    return result


def Calculate_Establishment_Net_Value_Under_One_Ratio(net_value: pd.DataFrame) -> pd.DataFrame:
    """
    计算成立以来破净率
    :param net_value: DataFrame, 记录单位净值、累计净值，日期按天记录，中间会有缺失值
                            参考数据：
                                          net_worth    accumulated_net
                            jz_date
                            2021-04-01  1.0000  1.0000
                            2021-04-07  1.0000  1.0000
                            2021-04-14  1.0004  1.0004
                            2021-04-21  1.0010  1.0010
                            2021-04-28  1.0017  1.0017
    :return: result, DataFrame, 破净率，index是日期序列，columns是破净净值数量占据披露净值的数量，同时计算单位净值和累计净值
    """
    # 如果净值数据不为空
    if net_value is not None and not net_value.empty:
        """
        获取处理后的判断结果
        """
        # 找到单位净值和累计净值不为空的判断结果
        net_value_not_null = ~net_value['net_worth'].isna()
        accumulated_net_value_not_null = ~net_value['accumulated_net'].isna()
        # 找到不为空的净值中低于1的结果
        net_value_under_one = (net_value['net_worth'] < 1) & net_value_not_null
        accumulated_net_value_under_one = (net_value['accumulated_net'] < 1) & accumulated_net_value_not_null
        """
        计算数量
        """
        # 计算破净数量
        net_value_under_one_count = net_value_under_one.cumsum()
        accumulated_net_value_under_one_count = accumulated_net_value_under_one.cumsum()
        # 计算披露数量
        net_value_count = net_value_not_null.cumsum()
        accumulated_net_value_count = accumulated_net_value_not_null.cumsum()
        """
        计算破净率
        """
        # 计算破净率
        net_value_under_one_ratio = net_value_under_one_count / net_value_count
        accumulated_net_value_under_one_ratio = accumulated_net_value_under_one_count / accumulated_net_value_count
        # 设置结果
        result = pd.DataFrame({'_net_value_under_one_ratio': net_value_under_one_ratio,
                               '_accumulated_net_value_under_one_ratio': accumulated_net_value_under_one_ratio},
                              index=net_value.index)
    # 如果原始参数为空
    else:
        # 设置为空的结果
        result = mydb_module.Return_Empty_Result(
            columns_list=['_net_value_under_one_ratio', '_accumulated_net_value_under_one_ratio'])
    return result


def Calculate_Net_Value_Under_One_Ratio(combined_net_value: pd.DataFrame) -> pd.DataFrame:
    """
    计算破净率，这里的破净率是指，统计周期内披露的净值小于1的数量，除以统计周期内披露的净值数量
    :param combined_net_value: DataFrame, 包含了单位净值、累计净值、分红金额、万份收益、七日年化收益率
                            net_worth  accumulated_net  ...  revenue_per_10k_share  yield_7d
            net_worth_date                              ...
            2020-09-09         1.0000           1.0000  ...                    NaN       NaN
            2020-09-10         1.0001           1.0001  ...                    NaN       NaN
            2020-09-11         1.0001           1.0001  ...                    NaN       NaN
            2020-09-12         1.0002           1.0002  ...                    NaN       NaN
            2020-09-13         1.0003           1.0003  ...                    NaN       NaN
    :return: DataFrame, index是日期序列，和daily_growth一致
            columns包含了11列结果：
            ['seven_day_net_value_under_one_ratio', 'seven_day_accumulated_net_value_under_one_ratio',
                   'month_net_value_under_one_ratio', 'month_accumulated_net_value_under_one_ratio',
                   'quarter_net_value_under_one_ratio', 'quarter_accumulated_net_value_under_one_ratio',
                   'half_net_value_under_one_ratio', 'half_accumulated_net_value_under_one_ratio',
                   'one_year_net_value_under_one_ratio', 'one_year_accumulated_net_value_under_one_ratio',
                   'two_year_net_value_under_one_ratio', 'two_year_accumulated_net_value_under_one_ratio',
                   'three_year_net_value_under_one_ratio', 'three_year_accumulated_net_value_under_one_ratio',
                   'this_month_net_value_under_one_ratio', 'this_month_accumulated_net_value_under_one_ratio',
                   'this_quarter_net_value_under_one_ratio', 'this_quarter_accumulated_net_value_under_one_ratio',
                   'this_year_net_value_under_one_ratio', 'this_year_accumulated_net_value_under_one_ratio',
                   'establishment_net_value_under_one_ratio', 'establishment_accumulated_net_value_under_one_ratio',]
    """
    # 初始化列名列表
    columns_list = ['seven_day_net_value_under_one_ratio', 'seven_day_accumulated_net_value_under_one_ratio',
                    'month_net_value_under_one_ratio', 'month_accumulated_net_value_under_one_ratio',
                    'quarter_net_value_under_one_ratio', 'quarter_accumulated_net_value_under_one_ratio',
                    'half_net_value_under_one_ratio', 'half_accumulated_net_value_under_one_ratio',
                    'one_year_net_value_under_one_ratio', 'one_year_accumulated_net_value_under_one_ratio',
                    'two_year_net_value_under_one_ratio', 'two_year_accumulated_net_value_under_one_ratio',
                    'three_year_net_value_under_one_ratio', 'three_year_accumulated_net_value_under_one_ratio',
                    'this_month_net_value_under_one_ratio', 'this_month_accumulated_net_value_under_one_ratio',
                    'this_quarter_net_value_under_one_ratio', 'this_quarter_accumulated_net_value_under_one_ratio',
                    'this_year_net_value_under_one_ratio', 'this_year_accumulated_net_value_under_one_ratio',
                    'establishment_net_value_under_one_ratio', 'establishment_accumulated_net_value_under_one_ratio', ]
    # 初始化结果
    net_value_under_one_ratio = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果净值数据为空
    if combined_net_value is None or combined_net_value.empty:
        # 返回空值
        return net_value_under_one_ratio
    # 只获取净值数据
    net_value = combined_net_value[['net_worth', 'accumulated_net']].copy()
    # 设置日期范围
    date_range = pd.date_range(start=net_value.index.min(), end=net_value.index.max(), freq='D')
    # 调整索引
    net_value = net_value.reindex(date_range)
    # 如果每日增长率为空
    if net_value is None or net_value.empty:
        # 返回空值
        return net_value_under_one_ratio
    """
    第一步，计算指定日期的破净率
    """
    # 初始化对应的列名和数值
    use_name_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year', 'three_year']
    use_num_list = [7, 30, 90, 180, 365, 730, 1095]
    # 循环计算
    for col_name, num in zip(use_name_list, use_num_list):
        # 计算指定日期的破净率
        net_value_under_one_ratio[[col_name + '_net_value_under_one_ratio',
                                   col_name + '_accumulated_net_value_under_one_ratio']] = \
            Calculate_Net_Value_Under_One_Ratio_Diff(diff=num, net_value=net_value)

    """
    第二步，计算本月、本季度、本年以来的破净率
    """
    # 初始化对应的列名和分组方式
    use_name_list2 = ['this_month', 'this_quarter', 'this_year']
    use_group_list = [[net_value.index.year, net_value.index.month],
                      [net_value.index.year, net_value.index.quarter],
                      [net_value.index.year]]
    use_freq = ['M', 'Q', 'Y']
    # 循环计算
    for col_name, group, freq in zip(use_name_list2, use_group_list, use_freq):
        # 计算从某个日期开始的累计收益率
        net_value_under_one_ratio[[col_name + '_net_value_under_one_ratio',
                                   col_name + '_accumulated_net_value_under_one_ratio']] = \
            Calculate_Net_Value_Under_One_Ratio_From_Date(group=group, freq=freq, net_value=net_value)

    """
    第三步，计算成立以来破净率
    """
    net_value_under_one_ratio[['establishment_net_value_under_one_ratio',
                               'establishment_accumulated_net_value_under_one_ratio']] = \
        Calculate_Establishment_Net_Value_Under_One_Ratio(net_value=net_value)
    # 调整格式
    net_value_under_one_ratio = net_value_under_one_ratio.astype('float')
    return net_value_under_one_ratio


def Calculate_Open_Period_Net_Value_Under_One_Ratio(db_info: DataBase_Info_module.DataBaseInfo,
                                                    combined_net_value: pd.DataFrame) -> pd.DataFrame:
    """
    计算投资周期产品的破净率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param combined_net_value: DataFrame, 包含了单位净值、累计净值、分红金额、万份收益、七日年化收益率
                            net_worth  accumulated_net  ...  revenue_per_10k_share  yield_7d
            net_worth_date                              ...
            2020-09-09         1.0000           1.0000  ...                    NaN       NaN
            2020-09-10         1.0001           1.0001  ...                    NaN       NaN
            2020-09-11         1.0001           1.0001  ...                    NaN       NaN
            2020-09-12         1.0002           1.0002  ...                    NaN       NaN
            2020-09-13         1.0003           1.0003  ...                    NaN       NaN
    :return: DataFrame, 投资周期净值破净率，一共是4列
                'period_start_date', 'period_end_date',
                'period_net_value_under_one_ratio',
                'period_accumulated_net_value_under_one_ratio'
    """
    # 初始化列名列表
    columns_list = ['period_start_date', 'period_end_date',
                    'period_net_value_under_one_ratio',
                    'period_accumulated_net_value_under_one_ratio']
    # 初始化结果
    period_net_value_under_one_ratio = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果净值数据为空
    if combined_net_value is None or combined_net_value.empty:
        # 返回空值
        return period_net_value_under_one_ratio
    # 获取开放周期的数据
    open_date = db_info.Get_Product_Open_Data()
    # 只获取净值数据
    net_value = combined_net_value[['net_worth', 'accumulated_net']].copy()
    # 设置日期范围
    date_range = pd.date_range(start=net_value.index.min(), end=net_value.index.max(), freq='D')
    # 调整索引
    net_value = net_value.reindex(date_range)
    # 判断数据是否为空
    open_date_empty = open_date is None or open_date.empty
    net_value_empty = net_value is None or net_value.empty
    # 如果开放周期为空或者净值数据为空
    if open_date_empty or net_value_empty:
        # 返回空值
        return period_net_value_under_one_ratio
    # 设置净值日期的最小值和最大值
    min_index = net_value.index.min()
    max_index = net_value.index.max()
    """
    获取处理后的判断结果
    """
    # 找到单位净值和累计净值不为空的判断结果
    net_value_not_null = ~net_value['net_worth'].isna()
    accumulated_net_value_not_null = ~net_value['accumulated_net'].isna()
    # 找到不为空的净值中低于1的结果
    net_value_under_one = (net_value['net_worth'] < 1) & net_value_not_null
    accumulated_net_value_under_one = (net_value['accumulated_net'] < 1) & accumulated_net_value_not_null
    # 初始化结果列表
    period_net_value_under_one_ratio_list = []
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
        # 获取开放周期的开始和结束日期
        period_start_date = pd.to_datetime(open_date['period_start_date'].values[num])
        period_end_date = pd.to_datetime(open_date['period_end_date'].values[num])
        # 判断开放周期是否符合要求
        if min_index <= use_period_start_date <= max_index and \
                min_index <= period_end_date <= max_index:
            """
            计算数量
            """
            # 计算破净数量
            net_value_under_one_count = net_value_under_one[use_period_start_date:period_end_date].sum()
            accumulated_net_value_under_one_count = accumulated_net_value_under_one[
                                                    use_period_start_date:period_end_date].sum()
            # 计算披露数量
            net_value_count = net_value_not_null[use_period_start_date:period_end_date].sum()
            accumulated_net_value_count = accumulated_net_value_not_null[use_period_start_date:period_end_date].sum()
            """
            计算破净率
            """
            # 计算破净率
            net_value_under_one_ratio = net_value_under_one_count / net_value_count
            accumulated_net_value_under_one_ratio = accumulated_net_value_under_one_count / accumulated_net_value_count
            # 添加结果到列表
            period_net_value_under_one_ratio_list.append(pd.Series(
                data={'period_start_date': period_start_date,
                      'period_end_date': period_end_date,
                      'period_net_value_under_one_ratio': net_value_under_one_ratio,
                      'period_accumulated_net_value_under_one_ratio': accumulated_net_value_under_one_ratio, }))
    # 检查最后结果列表是否为空
    if len(period_net_value_under_one_ratio_list) != 0:
        # 得到拼接后的结果
        period_net_value_under_one_ratio = pd.concat(period_net_value_under_one_ratio_list, axis=1).T
    return period_net_value_under_one_ratio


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
            Combined_Net_Value_module.Get_Combined_Value)(db_info=db_info)
        # 第二步，计算破净率
        use_text = 'net_value_under_one_ratio'
        net_value_under_one_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Net_Value_Under_One_Ratio)(combined_net_value=combined_net_value)
        # 第三步，计算投资周期破净率
        use_text = 'open_period_net_value_under_one_ratio'
        open_period_net_value_under_one_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Open_Period_Net_Value_Under_One_Ratio)(
            db_info=db_info, combined_net_value=combined_net_value)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'net_value_under_one_ratio': net_value_under_one_ratio,
            'open_period_net_value_under_one_ratio': open_period_net_value_under_one_ratio,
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
    # 创建数据库对象
    # db = mydb_module.CMyDb()
    # 设置是否读取csv
    read_csv = False
    # 设置文件名称
    file_name = '破净率错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            'cannot unpack non-iterable NoneType object': '6200844674584e0ba7a9b97ebd984110',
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
            '活期类固定收益类1': '62233d77240d4d72a535837be0e162bd',
            '未设置业绩比及基准1': '12cf63d127284915ad2b4b7b42024c85',
            '固定收益类一般理财1': '0030a5c98fc843839833f59d498aad34',
            '现金管理类一般理财1': '4fb2adbba89341108338ad1ecb92d4cb',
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
