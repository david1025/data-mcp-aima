"""
创建日期：2024年6月25日 17点34分
创建人：崔彦达

本模块用于计算基于七日年化收益率计算的各种指标，包括偏度、峰度、均值、波动率、下行波动率等。

模块包含函数解读：
1、 downward_calculation(x: pd.Series) -> float
    根据减去无风险收益率后的近7日年化收益率计算下行波动率
    :param x: pd.Series, 近7日年化单利超额收益率，即近7日年化收益率减去无风险收益率
    :return: float, 下行波动率

2、 Calculate_Index_Diff(db_info, diff: int, index_name: str, seven_day_annualized_return: pd.Series)->pd.Series
    计算指定区间的指标结果，按照近7日年化收益率的口径计算
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param diff: int, 计算波动率间隔天数
    :param index_name: str, 计算的指标名称，应当在本函数的字典name_dict的key值范围内
    :param seven_day_annualized_return: Series, 近7日年化收益率，index是日期序列，和daily_growth一致
    :return: Series, 从0开始的自增序号对应的指标结果
            参考数据：
            2021-05-01         NaN
            2021-05-02         NaN
            2021-05-03         NaN
            2021-05-04         NaN
            2021-05-05         NaN
                            ...
            2023-10-27    0.000378
            2023-10-28    0.000565
            2023-10-29    0.000565
            2023-10-30    0.000599
            2023-10-31    0.000603
            Freq: D, Name: seven_day_skewness, Length: 914, dtype: float64

2、 Calculate_Index_From_Date(db_info, group: list, freq: str, index_name: str,
                              seven_day_annualized_return: pd.Series)
    计算本月、本季度、今年以来的年化单利收益率
    :param db_info: DataBase_Info_module    .DataBaseInfo, 数据库信息类
    :param group: list, 对seven_day_annualized_return的index进行分组的内容
    :param freq: str, 对seven_day_annualized_return的index进行分组的频率
    :param index_name: str, 计算的指标名称，应当在本函数的字典name_dict的key值范围内
    :param seven_day_annualized_return: Series, 近7日年化收益率，index是日期序列，和daily_growth一致
    :return: result, Series, 计算本月、本季度、今年以来的指标结果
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
            Freq: D, Name: this_quarter_annualized_simple_return, Length: 854, dtype: float64

3、 Calculate_Establishment_Index(db_info, index_name: str, seven_day_annualized_return: pd.Series)
    计算成立以来的指标结果，按照近7日年化收益率的口径计算
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param index_name: str, 计算的指标名称，应当在本函数的字典key值范围内
    :param seven_day_annualized_return: Series, 近7日年化收益率，index是日期序列，和daily_growth一致
    :return: Series, 计算成立以来的结果
            参考数据：
            2021-05-01         NaN
            2021-05-02         NaN
            2021-05-03         NaN
            2021-05-04         NaN
            2021-05-05         NaN
                            ...
            2023-10-27    0.000378
            2023-10-28    0.000565
            2023-10-29    0.000565
            2023-10-30    0.000599
            2023-10-31    0.000603
            Freq: D, Name: seven_day_skewness, Length: 914, dtype: float64

4、 Calculate_Index_DataFrame(db_info, annualized_simple_return: pd.DataFrame, index_name: str)
    计算所有以近7日年化收益率为基础计算的指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param annualized_simple_return: DataFrame, 年化单利收益率，index是日期序列，
                                    columns包含了10列结果：
                                    ['seven_day_annualized_return', 'month_annualized_simple_return',
                                    'quarter_annualized_simple_return', 'half_annualized_simple_return',
                                    'one_year_annualized_simple_return', 'two_year_annualized_simple_return',
                                    'three_year_annualized_simple_return',  'this_month_annualized_simple_return',
                                    'this_quarter_annualized_simple_return', 'this_year_annualized_simple_return',
                                    'establishment_annualized_simple_return']
    :param index_name: str, 计算的指标名称，应当在本函数的字典key值范围内
    :return: DataFrame, index是日期序列，和daily_growth一致
            columns包含了11列结果，这里的{}是index_name在上面name_dict中的值：
            ['seven_day_{}', 'month_{}', 'quarter_{}', 'half_{}',
             'one_year_{}', 'two_year_{}', 'three_year_{}',
             'this_month_{}', 'this_quarter_{}', 'this_year_{}', 'establishment_{}']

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
import pandas as pd
import numpy as np
from scipy import stats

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
# 导入合并后净值模块
import Combined_Net_Value_module
# 导入每日增长率模块
import Interpolate_Net_Value_Daily_Growth_module
# 导入累计净值与单位净值模块
import Accumulated_Net_Ratio_module
# 导入累计收益率模块
import Accumulated_Return_module
# 导入年化收益率模块
import Annualized_Simple_Return_module
# 导入超额收益率模块
import Excess_Return_module

# 设置名称字典
name_dict = {
    'skew': 'skewness',
    'kurt': 'kurtosis',
    'mean': 'mean_annualized_return',
    'vol': 'volatility',
    'dvol': 'downward_volatility'
}
# 设置滚动/扩展计算用的底层函数（带空值检查，用于现金管理类）
def _rolling_skew(x):
    if np.any(np.isnan(x)):
        return np.nan
    return stats.skew(x, bias=False)


def _rolling_kurt(x):
    if np.any(np.isnan(x)):
        return np.nan
    return stats.kurtosis(x, bias=False)


def _rolling_mean(x):
    if np.any(np.isnan(x)):
        return np.nan
    return np.mean(x)


def _rolling_std(x):
    if np.any(np.isnan(x)):
        return np.nan
    return np.std(x, ddof=1)


def _rolling_dvol(x):
    if np.any(np.isnan(x)):
        return np.nan
    return downward_calculation(x)


# 设置滚动/扩展计算用的底层函数（快速版本，不检查空值）
def _fast_skew(x):
    return stats.skew(x, bias=False)


def _fast_kurt(x):
    return stats.kurtosis(x, bias=False)


def _fast_mean(x):
    return np.mean(x)


def _fast_std(x):
    return np.std(x, ddof=1)


def _fast_dvol(x):
    return downward_calculation(x)


# 设置函数字典（带空值检查的版本）
func_dict = {
    'skew': _rolling_skew,
    'kurt': _rolling_kurt,
    'mean': _rolling_mean,
    'vol': _rolling_std,
    'dvol': _rolling_dvol,
}
# 设置函数字典（快速版本，不做空值检查）
func_dict_fast = {
    'skew': _fast_skew,
    'kurt': _fast_kurt,
    'mean': _fast_mean,
    'vol': _fast_std,
    'dvol': _fast_dvol,
}
# 设置最少日期数量
func_minimun_dict = {
    'skew': 3,
    'kurt': 4,
    'mean': 1,
    'vol': 2,
    'dvol': 2
}


def _get_func_dict(investment_type):
    if investment_type == '现金管理类':
        return func_dict
    return func_dict_fast


def downward_calculation(x: pd.Series) -> float:
    """
    根据减去无风险收益率后的近7日年化收益率计算下行波动率
    :param x: pd.Series, 近7日年化单利超额收益率，即近7日年化收益率减去无风险收益率
    :return: float, 下行波动率
    """
    # 得到一共有多少个数据
    n = len(x)
    # 如果数量大于0
    if n > 0:
        # 计算平方和
        return (x ** 2).mean()
    else:
        # 数量为0，返回nan
        return np.nan


def Calculate_Index_Diff(db_info, diff: int, index_name: str, seven_day_annualized_return: pd.Series) -> pd.Series:
    """
    计算指定区间的指标结果，按照近7日年化收益率的口径计算
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param diff: int, 计算波动率间隔天数
    :param index_name: str, 计算的指标名称，应当在本函数的字典name_dict的key值范围内
    :param seven_day_annualized_return: Series, 近7日年化收益率，index是日期序列，和daily_growth一致
    :return: Series, 从0开始的自增序号对应的指标结果
            参考数据：
            2021-05-01         NaN
            2021-05-02         NaN
            2021-05-03         NaN
            2021-05-04         NaN
            2021-05-05         NaN
                            ...
            2023-10-27    0.000378
            2023-10-28    0.000565
            2023-10-29    0.000565
            2023-10-30    0.000599
            2023-10-31    0.000603
            Freq: D, Name: seven_day_skewness, Length: 914, dtype: float64
    """
    # 如果近7日年化收益率不为空
    if seven_day_annualized_return is not None and not seven_day_annualized_return.empty:
        use_func_dict = _get_func_dict(db_info.investment_type)
        try:
            result = seven_day_annualized_return.rolling(window=diff).apply(
                use_func_dict[index_name], raw=True)
        except Exception as e:
            raise ValueError('错误内容：统计的指标计算有误，统计指标为{}，有误的时间间隔为{}天\n'
                             '报错位置：请检查Index_Calculate_module.py中Calculate_Index_Diff函数！\n'
                             '问题产品：{}，业绩比较基准类型：{}'.format(
                                 index_name, diff, db_info.product_id, db_info.benchmark_type))
        # 这部分内容设置为空值
        # 原本应该是前diff-1的数字都是空值，但是这里的loc函数最后一个参数是右闭区间，所以需要再减一，也就是减2
        result.loc[:result.index.min() + datetime.timedelta(days=(diff - 2))] = np.nan
    # 如果是空的
    else:
        # 结果为空数据
        result = pd.Series(dtype='float')
    return result


def Calculate_Index_From_Date(db_info, group: list, freq: str, index_name: str,
                              seven_day_annualized_return: pd.Series):
    """
    计算本月、本季度、今年以来的年化单利收益率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param group: list, 对seven_day_annualized_return的index进行分组的内容
    :param freq: str, 对seven_day_annualized_return的index进行分组的频率
    :param index_name: str, 计算的指标名称，应当在本函数的字典name_dict的key值范围内
    :param seven_day_annualized_return: Series, 近7日年化收益率，index是日期序列，和daily_growth一致
    :return: result, Series, 计算本月、本季度、今年以来的指标结果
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
            Freq: D, Name: this_quarter_annualized_simple_return, Length: 854, dtype: float64
    """
    # 设置对应字典
    use_dict = {'M': ['Year', 'Month', 'Date'],
                'Q': ['Year', 'Quarter', 'Date'],
                'Y': ['Year', 'Date']}
    # 如果累计收益率不是空的
    if seven_day_annualized_return is not None and not seven_day_annualized_return.empty:
        # 先去掉NaN，避免前期NaN污染整个累积计算
        use_data = seven_day_annualized_return.dropna()
        use_func_dict = _get_func_dict(db_info.investment_type)
        try:
            if use_data.empty:
                result = pd.Series(index=seven_day_annualized_return.index, dtype='float')
            else:
                # 根据去掉NaN后的数据的index重新构建分组
                if freq == 'M':
                    use_group = [use_data.index.year, use_data.index.month]
                elif freq == 'Q':
                    use_group = [use_data.index.year, use_data.index.quarter]
                else:
                    use_group = [use_data.index.year]
                groups = use_data.groupby(use_group, group_keys=False)
                result = groups.expanding(min_periods=func_minimun_dict[index_name]).apply(
                    use_func_dict[index_name], raw=True)
                # 然后去掉index
                result.reset_index(inplace=True, drop=True)
                # 使用去掉NaN后的数据的日期index
                result.index = use_data.index
                # reindex回原始索引，缺失的日期补NaN
                result = result.reindex(seven_day_annualized_return.index)
        except Exception as e:
            raise ValueError('错误内容：统计的指标计算有误，统计指标为{}，有误的指定开始频率为{}\n'
                             '报错位置：请检查Index_Calculate_module.py中Calculate_Index_From_Date函数！\n'
                             '问题产品：{}，业绩比较基准类型：{}'.format(
                                 index_name, freq, db_info.product_id, db_info.benchmark_type))
    else:
        # 设置为空数据
        result = pd.Series(dtype='float')
    return result


def Calculate_Establishment_Index(db_info, index_name: str, seven_day_annualized_return: pd.Series):
    """
    计算成立以来的指标结果，按照近7日年化收益率的口径计算
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param index_name: str, 计算的指标名称，应当在本函数的字典key值范围内
    :param seven_day_annualized_return: Series, 近7日年化收益率，index是日期序列，和daily_growth一致
    :return: Series, 计算成立以来的结果
            参考数据：
            2021-05-01         NaN
            2021-05-02         NaN
            2021-05-03         NaN
            2021-05-04         NaN
            2021-05-05         NaN
                            ...
            2023-10-27    0.000378
            2023-10-28    0.000565
            2023-10-29    0.000565
            2023-10-30    0.000599
            2023-10-31    0.000603
            Freq: D, Name: seven_day_skewness, Length: 914, dtype: float64
    """
    # 如果近7日年化收益率不为空
    if seven_day_annualized_return is not None and not seven_day_annualized_return.empty:
        # 先去掉NaN再expanding，避免前期NaN污染整个累积计算
        use_data = seven_day_annualized_return.dropna()
        use_func_dict = _get_func_dict(db_info.investment_type)
        try:
            if use_data.empty:
                result = pd.Series(index=seven_day_annualized_return.index, dtype='float')
            else:
                result = use_data.expanding(
                    min_periods=func_minimun_dict[index_name]).apply(
                    use_func_dict[index_name], raw=True)
                # reindex回原始索引，缺失的日期补NaN
                result = result.reindex(seven_day_annualized_return.index)
        except Exception as e:
            raise ValueError('错误内容：统计的指标计算有误，统计指标为{}，错误的是成立以来的指标\n'
                             '报错位置：请检查Index_Calculate_module.py中Calculate_Establishment_Index函数！\n'
                             '问题产品：{}，业绩比较基准类型：{}'.format(
                                 index_name, db_info.product_id, db_info.benchmark_type))
    # 如果没有相关历史数据
    else:
        # 设置为空数据
        result = pd.Series(dtype='float')
    return result


def Calculate_Single_Index_DataFrame(db_info, seven_day_annualized_return: pd.Series, index_name: str):
    """
    计算指标的数据，使用7日年化收益率作为基础
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param seven_day_annualized_return: Series, 近7日年化收益率
    :param index_name: str, 计算的指标名称，应当在本函数的字典name_dict的key值范围内
    :return: DataFrame, 计算的指标结果
    """
    # 如果index_name没在指定范围内
    if index_name not in name_dict.keys():
        raise NameError('错误内容：统计的指标不在字典内，统计指标为{}\n'
                        '报错位置：请检查Index_Calculate_module.py中Calculate_Single_Index_DataFrame函数！\n'
                        '问题产品：{}'.format(index_name, db_info.benchmark_type, db_info.product_id))
    # 初始化列名列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_month', 'this_quarter', 'this_year', 'establishment']
    # 然后创建对应列名列表
    columns_list = [x + '_{}'.format(name_dict[index_name]) for x in period_list]
    # 初始化结果
    result = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果每日增长率为空
    if seven_day_annualized_return is None or seven_day_annualized_return.empty:
        # 返回空值
        return result
    """
    第一步，计算指定日期的指标结果
    """
    # 初始化对应的列名和数值，选取前7个值的结果
    use_name_list = columns_list[:7]
    use_num_list = [7, 30, 90, 180, 365, 730, 1095]
    # 循环计算
    for col_name, num in zip(use_name_list, use_num_list):
        # 计算指定日期的累计收益率
        result[col_name] = Calculate_Index_Diff(db_info=db_info, diff=num, index_name=index_name,
                                                seven_day_annualized_return=seven_day_annualized_return)
    """
    第二步，计算本月、本季度、本年以来的指标结果
    """
    # 初始化对应的列名和分组方式
    use_name_list2 = columns_list[7:10]
    use_group_list = [
        [seven_day_annualized_return.index.year, seven_day_annualized_return.index.month],
        [seven_day_annualized_return.index.year, seven_day_annualized_return.index.quarter],
        [seven_day_annualized_return.index.year]]
    use_freq = ['M', 'Q', 'Y']
    # 循环计算
    for col_name, group, freq in zip(use_name_list2, use_group_list, use_freq):
        # 计算从某个日期开始的累计收益率
        result[col_name] = Calculate_Index_From_Date(db_info=db_info, group=group, freq=freq, index_name=index_name,
                                                     seven_day_annualized_return=seven_day_annualized_return)
    """
    第三步，计算成立以来指标结果
    """
    result['establishment_{}'.format(name_dict[index_name])] = Calculate_Establishment_Index(
        db_info=db_info, index_name=index_name,
        seven_day_annualized_return=seven_day_annualized_return)
    # 调整格式
    result = result.astype('float')
    return result


def Calculate_Index_DataFrame(db_info, annualized_simple_return: pd.DataFrame, index_name: str):
    """
    计算所有以近7日年化收益率为基础计算的指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param annualized_simple_return: DataFrame, 年化单利收益率，index是日期序列，
                                    columns包含了10列结果：
                                    ['seven_day_annualized_return', 'month_annualized_simple_return',
                                    'quarter_annualized_simple_return', 'half_annualized_simple_return',
                                    'one_year_annualized_simple_return', 'two_year_annualized_simple_return',
                                    'three_year_annualized_simple_return',  'this_month_annualized_simple_return',
                                    'this_quarter_annualized_simple_return', 'this_year_annualized_simple_return',
                                    'establishment_annualized_simple_return']
    :param index_name: str, 计算的指标名称，应当在本函数的字典key值范围内
    :return: DataFrame, index是日期序列，和daily_growth一致
            columns包含了11列结果，这里的{}是index_name在上面name_dict中的值：
            ['seven_day_{}', 'month_{}', 'quarter_{}', 'half_{}',
             'one_year_{}', 'two_year_{}', 'three_year_{}',
             'this_month_{}', 'this_quarter_{}', 'this_year_{}', 'establishment_{}']
    """
    # 如果index_name没在指定范围内
    if index_name not in name_dict.keys():
        raise NameError('错误内容：统计的指标不在字典内，统计指标为{}\n'
                        '报错位置：请检查Index_Calculate_module.py中Calculate_Index_DataFrame函数！\n'
                        '问题产品：{}'.format(index_name, db_info.benchmark_type, db_info.product_id))
    # 初始化列名列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_month', 'this_quarter', 'this_year', 'establishment']
    # 然后创建对应列名列表
    columns_list = [x + '_{}'.format(name_dict[index_name]) for x in period_list]
    # 初始化结果
    result = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果每日增长率为空
    if annualized_simple_return is None or annualized_simple_return.empty:
        # 返回空值
        return result
    # 如果年化单利收益率里面没有近7日年化收益率列
    if 'seven_day_annualized_return' not in annualized_simple_return.columns:
        raise NameError('错误内容：年化单利收益率里面没有近7日年化收益率列，统计指标为{}\n'
                        '报错位置：请检查Index_Calculate_module.py中Calculate_Index_DataFrame函数！\n'
                        '问题产品：{}'.format(index_name, db_info.benchmark_type, db_info.product_id))
    # 选取使用的结果
    use_seven_day_annualized_return = annualized_simple_return['seven_day_annualized_return'].copy()
    # 得到结果
    result = Calculate_Single_Index_DataFrame(db_info=db_info,
                                              seven_day_annualized_return=use_seven_day_annualized_return,
                                              index_name=index_name)
    return result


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
        # 第三步，获取每日增长率
        use_text = 'daily_growth'
        daily_growth = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Daily_Growth_module.Calculate_Daily_Growth)(
            db_info=db_info, combined_net_value=combined_net_value)
        # 第四步，计算累计净值除以单位净值的比例
        use_text = 'accmulated_net_ratio'
        accmulated_net_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Net_Ratio_module.Calculate_Accumulate_Net_Ratio)(
            db_info=db_info,
            combined_net_value=combined_net_value,
            daily_growth=daily_growth)
        # 第五步，计算累计收益率
        use_text = 'accumulated_return'
        accumulated_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Accumulated_Return)(
            daily_growth=daily_growth, accumulated_net_ratio=accmulated_net_ratio)
        # 第六步，计算年化单利收益率
        use_text = 'annualized_simple_return'
        annualized_simple_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Annualized_Simple_Return_module.Calculate_Annualized_Simple_Return)(
            accumulated_return=accumulated_return)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'daily_growth': daily_growth,
            'accmulated_net_ratio': accmulated_net_ratio,
            'accumulated_return': accumulated_return,
            'annualized_simple_return': annualized_simple_return,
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
    file_name = '特定指标计算错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            # '尝试读取空字符的一般理财1': '02ef02ad4bac4966a3da76e2768ed220',
            # '净值全部为空的一般理财': '002a08376cdc42388163c163e5fbc3ac',
            # '更新较慢并且有异常值': '8c6434ed23fb434ab5d16f81e1d70231',
            # '计算特别慢的一般理财1': 'odd3317e014a4e2690187728ce86e737',
            # 'index没有年份的一般理财': '0c3f825c75e64afea931708f8ca47f87',
            # 'index出现空值的理财1': '94fa72ac3a164fd0a50cadb7eed9ac69',
            # '出现重复index的理财1': '856bd581f97940dc98d5c337048704b4',
            # '出现净值更早的一般理财1': '10f9a34aba76497fa3310d995dca81c7',
            '现金管理类一般理财1': '0030a5c98fc843839833f59d498aad34',
            '现金管理类一般理财2': '37a93efb7de247039d99ac553fd056c4',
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
