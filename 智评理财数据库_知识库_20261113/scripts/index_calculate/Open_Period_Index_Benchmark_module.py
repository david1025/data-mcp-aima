"""
创建日期：2024年7月9日 14点52分
创建人：崔彦达

本模块用于计算业绩比较基准的开放周期指标，包括：
1、收益率相关：累计收益率，年化单利收益率，年化复利收益率
2、风险相关：最大回撤，收益率波动率，收益率下行波动率，偏度、峰度
3、风险调整后收益相关：夏普比率，索提诺比率，卡玛比率
4、信息比率相关：beta值，詹森指数，跟踪误差，信息比率

模块包含函数解读：


"""

# 导入python自带模块
# 导入输出不同颜色的模块，其中Fore是具体颜色的函数，init是初始化，方便窗口使用
from colorama import Fore, init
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

# 导入自定义模块
# 导入数据库计算模块
import mydb_module
# 导入数据库基本信息模块
import DataBase_Info_module
# 导入业绩比较基准每日增长率模块
import Daily_Growth_Benchmark_module
# 导入业绩比较基准的插值净值模块
import Interpolate_Net_Value_Benchmark_module
# 导入业绩比较基准累计收益率模块
import Accumulated_Return_Benchmark_module
# 导入业绩比较基准年化单利收益率模块
import Annualized_Simple_Return_Benchmark_module
# 导入超额收益率模块
import Excess_Return_module
# 导入业绩比较基准超额收益率模块
import Excess_Return_Benchmark_module
# 导入夏普比率模块，用于提取波动率的最小值
from Sharpe_Seven_Day_Basis_module import min_volatility
# 导入索提诺比率模块，用于提取下行波动率的最小值
from Sortino_Seven_Day_Basis_module import min_downward_volatility
# 导入卡玛比率模块，用于提取最大回撤的最小值
from Calmar_Seven_Day_Basis_module import min_max_drawdown


def Calculate_Open_Period_Return_Benchmark(db_info: DataBase_Info_module.DataBaseInfo, num: int,
                                           period_start_date: pd.Timestamp, period_end_date: pd.Timestamp,
                                           use_benchmark_type: pd.DataFrame, daily_growth_benchmark: pd.DataFrame,
                                           accumulated_return_benchmark: pd.DataFrame) -> dict[float]:
    """
    计算业绩比较基准的开放周期收益率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param num: int, 第几个开放周期，从0开始计数
    :param period_start_date: pd.Timestamp, 开放周期的开始日期
    :param period_end_date: pd.Timestamp, 开放周期的结束日期
    :param use_benchmark_type: pd.DataFrame, 列名为['benchmark_type', 'zp_sale_code', 'daily_growth_benchmark_lower', 'daily_growth_benchmark_upper']
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
    :param accumulated_return_benchmark: DataFrame, 业绩比较基准累计收益率，index是与daily_growth一致的结果
    :return: dict, 业绩比较基准的投资周期收益率，key值为：
            ['period_accumulated_return_benchmark_lower', 'period_annualized_simple_return_benchmark_lower',
             'period_annualized_compound_return_benchmark_lower', 'period_accumulated_return_benchmark_upper',
             'period_annualized_simple_return_benchmark_upper', 'period_annualized_compound_return_benchmark_upper',
             'period_accumulated_return_benchmark_middle', 'period_annualized_simple_return_benchmark_middle',
             'period_annualized_compound_return_benchmark_middle', ]
    """
    # 初始化列名列表
    columns_list = ['period_accumulated_return_benchmark_lower',
                    'period_annualized_simple_return_benchmark_lower',
                    'period_annualized_compound_return_benchmark_lower',
                    'period_accumulated_return_benchmark_upper',
                    'period_annualized_simple_return_benchmark_upper',
                    'period_annualized_compound_return_benchmark_upper',
                    'period_accumulated_return_benchmark_middle',
                    'period_annualized_simple_return_benchmark_middle',
                    'period_annualized_compound_return_benchmark_middle', ]
    # 判断业绩比较基准的累计收益率是否为空
    if accumulated_return_benchmark is None or accumulated_return_benchmark.empty:
        return {key: None for key in columns_list}
    # 如果是第一个开放周期，并且是第一个成立的子产品
    if num == 0 and db_info.is_first_sub_product:
        # 使用的投资周期开始日期就是子产品的成立日期，也就是后面的每日增长率的开始日期
        use_period_start_date = pd.to_datetime(db_info.sub_product_start_date)
    # 如果不是第一个成立子产品的开放周期
    else:
        # 开始日期就是投资周开始日期加一天，因为投资周期开始日期是净值确认日
        use_period_start_date = period_start_date + datetime.timedelta(days=1)
    # 获取对应天数，这里需要加一，是因为开始日期不是净值确认日，而是投资周开始日期加一天
    days = (period_end_date - use_period_start_date).days + 1
    # 得到对应部分的每日增长率
    period_daily_growth_benchmark = daily_growth_benchmark.loc[use_period_start_date:period_end_date].copy()
    # 如果结果为空
    if period_daily_growth_benchmark.empty:
        # 那么直接返回空结果
        return {key: None for key in columns_list}
    # 得到本投资周期业绩比较基准类型
    benchmark_type = use_benchmark_type['benchmark_type']
    # 根据业绩比较基准类型进行分类
    if benchmark_type in ('单一数值型', '范围型'):
        # 得到对应的业绩比较基准下限和上限的每日增长率
        period_daily_growth_benchmark_lower = use_benchmark_type['daily_growth_benchmark_lower']
        period_daily_growth_benchmark_upper = use_benchmark_type['daily_growth_benchmark_upper']
        # 如果业绩比较基准下限或者上限为空
        if pd.isnull(period_daily_growth_benchmark_lower) or pd.isnull(period_daily_growth_benchmark_upper):
            return {key: None for key in columns_list}
        # 如果不为空
        period_accumulated_return_benchmark_lower = float(period_daily_growth_benchmark_lower) * days
        period_accumulated_return_benchmark_upper = float(period_daily_growth_benchmark_upper) * days
        # 计算业绩比较基准累计收益率的中枢
        period_accumulated_return_benchmark_middle = (period_accumulated_return_benchmark_lower
                                                      + period_accumulated_return_benchmark_upper) / 2
    # 如果业绩比较基准类型为空
    elif pd.isnull(benchmark_type) or benchmark_type in ('未披露', '不设置', '条件型'):
        # 那么直接返回最后结果
        return {key: None for key in columns_list}
    # 如果是利率型业绩比较基准
    elif benchmark_type in ('单一利率型', '范围利率型'):
        # 然后，计算累计收益率
        period_accumulated_return_benchmark_lower = period_daily_growth_benchmark[
            'daily_growth_benchmark_lower'].sum()
        period_accumulated_return_benchmark_upper = period_daily_growth_benchmark[
            'daily_growth_benchmark_upper'].sum()
        period_accumulated_return_benchmark_middle = (period_accumulated_return_benchmark_lower
                                                      + period_accumulated_return_benchmark_upper) / 2
    # 如果是指数型业绩比较基准
    elif benchmark_type in ('单一债券指数型', '范围债券指数型',
                            '单一股票指数型', '范围股票指数型'):
        # 如果是第一个开放周期，并且是第一个成立的子产品
        if num == 0 and db_info.is_first_sub_product:
            # 那么投资周期开始的成立以来累计收益率为0
            period_establishment_benchmark_lower_start = 0
            period_establishment_benchmark_upper_start = 0
        # 如果不是第一个成立子产品的开放周期
        else:
            # 如果不行的话，获取开始日期的成立以来累计收益率
            # 注意：基准的累计收益率日期区间可能不包含开放期起始日（首个开放周期的起始日通常等于子份额成立日，
            # 而基准数据从成立日的后一天才开始），直接按标签取值会抛 KeyError，
            # 这里回退为区间端点值，避免整只产品的开放期指标中断
            if accumulated_return_benchmark is None or accumulated_return_benchmark.empty:
                # 基准累计收益率为空，直接返回空结果
                return {key: None for key in columns_list}
            if period_start_date in accumulated_return_benchmark.index:
                # 日期在区间内，直接使用
                use_benchmark_start_date = period_start_date
            elif period_start_date < accumulated_return_benchmark.index.min():
                # 日期早于区间起点，使用区间起点
                use_benchmark_start_date = accumulated_return_benchmark.index.min()
            else:
                # 日期晚于区间终点，使用区间终点
                use_benchmark_start_date = accumulated_return_benchmark.index.max()
            period_establishment_benchmark_lower_start = \
                accumulated_return_benchmark.loc[
                    use_benchmark_start_date, 'establishment_accumulated_return_benchmark_lower']
            period_establishment_benchmark_upper_start = \
                accumulated_return_benchmark.loc[
                    use_benchmark_start_date, 'establishment_accumulated_return_benchmark_upper']
        try:
            # 获取结束日期的成立以来累计收益率
            period_establishment_benchmark_lower_end = \
                accumulated_return_benchmark.loc[period_end_date, 'establishment_accumulated_return_benchmark_lower'].copy()
            period_establishment_benchmark_upper_end = \
                accumulated_return_benchmark.loc[period_end_date, 'establishment_accumulated_return_benchmark_upper'].copy()
        except:
            # 如果有问题就是累计收益率还计算不到当前的period_end_date
            return {key: None for key in columns_list}
        # 如果开始日期和结束日期有一个为空
        if pd.isnull(period_establishment_benchmark_lower_start) or pd.isnull(period_establishment_benchmark_lower_end):
            # 设置结果为空
            period_accumulated_return_benchmark_lower = np.nan
        else:
            # 计算开放周期的累计收益率
            period_accumulated_return_benchmark_lower = (1 + period_establishment_benchmark_lower_end) \
                                                        / (1 + period_establishment_benchmark_lower_start) - 1
        # 如果开始日期和结束日期有一个为空
        if pd.isnull(period_establishment_benchmark_upper_start) or pd.isnull(period_establishment_benchmark_upper_end):
            # 设置结果为空
            period_accumulated_return_benchmark_upper = np.nan
        else:
            # 计算开放周期的累计收益率
            period_accumulated_return_benchmark_upper = (1 + period_establishment_benchmark_upper_end) \
                                                        / (1 + period_establishment_benchmark_upper_start) - 1
        # 得到业绩比较基准中枢
        period_accumulated_return_benchmark_middle = (period_accumulated_return_benchmark_lower
                                                      + period_accumulated_return_benchmark_upper) / 2
    else:
        # 进行报错
        raise ValueError('错误内容：业绩比较基准类型错误，出现了未知类型！具体为{}\n'
                         '报错位置：请检查Open_Period_Index_Benchmark_module.py中Calculate_Open_Period_Return_Benchmark函数！\n'
                         '问题产品：{}'.format(benchmark_type, db_info.product_id))
    # 计算开放周期的年化单利收益率
    period_annualized_simple_return_benchmark_lower = float(period_accumulated_return_benchmark_lower * 365 / days)
    period_annualized_simple_return_benchmark_upper = float(period_accumulated_return_benchmark_upper * 365 / days)
    period_annualized_simple_return_benchmark_middle = float(period_accumulated_return_benchmark_middle * 365 / days)
    # 计算开放周期的年化复利收益率
    period_annualized_compound_return_benchmark_lower = \
        (1 + float(period_accumulated_return_benchmark_lower)) ** (365 / days) - 1
    period_annualized_compound_return_benchmark_upper = \
        (1 + float(period_accumulated_return_benchmark_upper)) ** (365 / days) - 1
    period_annualized_compound_return_benchmark_middle = \
        (1 + float(period_accumulated_return_benchmark_middle)) ** (365 / days) - 1
    # 添加结果到列表
    result = {'period_accumulated_return_benchmark_lower': period_accumulated_return_benchmark_lower,
              'period_annualized_simple_return_benchmark_lower': period_annualized_simple_return_benchmark_lower,
              'period_annualized_compound_return_benchmark_lower': period_annualized_compound_return_benchmark_lower,
              'period_accumulated_return_benchmark_upper': period_accumulated_return_benchmark_upper,
              'period_annualized_simple_return_benchmark_upper': period_annualized_simple_return_benchmark_upper,
              'period_annualized_compound_return_benchmark_upper': period_annualized_compound_return_benchmark_upper,
              'period_accumulated_return_benchmark_middle': period_accumulated_return_benchmark_middle,
              'period_annualized_simple_return_benchmark_middle': period_annualized_simple_return_benchmark_middle,
              'period_annualized_compound_return_benchmark_middle': period_annualized_compound_return_benchmark_middle}
    return result


def Calculate_Open_Period_Max_Drawdown_Benchmark(db_info: DataBase_Info_module.DataBaseInfo, num: int,
                                                 period_end_date: pd.Timestamp, open_date: pd.DataFrame,
                                                 use_benchmark_type: pd.DataFrame,
                                                 interpolate_net_value_benchmark: pd.DataFrame) -> dict[float]:
    """
    计算业绩比较基准的开放周期最大回撤
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param num: int, 第几个开放周期，从0开始计数
    :param period_end_date: pd.Timestamp, 开放周期的结束日期
    :param open_date: pd.DataFrame, 列名为period_start_date和period_end_date，分别表示开始日期和结束日期
    :param use_benchmark_type: pd.DataFrame, 列名为['benchmark_type', 'zp_sale_code', 'daily_growth_benchmark_lower', 'daily_growth_benchmark_upper']
    :param interpolate_net_value_benchmark: DataFrame, 业绩比较基准每日净值插值结果
        参考数据：
                    interpolate_net_value_benchmark_lower  interpolate_net_value_benchmark_upper
        2021-03-31                               1.000000                               1.000000
        2021-04-01                               1.000082                               1.000082
        2021-04-02                               1.000164                               1.000164
        2021-04-03                               1.000247                               1.000247
        2021-04-04                               1.000329                               1.000329
    :return: dict, 投资周期的最大回撤，
             key值是['period_max_drawdown_benchmark_lower', 'period_max_drawdown_benchmark_upper',
                     'period_max_drawdown_benchmark_middle']
    """
    # 初始化列名列表
    columns_list = ['period_max_drawdown_benchmark_lower', 'period_max_drawdown_benchmark_upper',
                    'period_max_drawdown_benchmark_middle']
    # 得到本投资周期业绩比较基准类型
    benchmark_type = use_benchmark_type['benchmark_type']
    # 判断业绩比较基准的累计收益率是否为空
    if interpolate_net_value_benchmark is None or interpolate_net_value_benchmark.empty:
        return {key: None for key in columns_list}
    # 如果是第一个开放周期，并且是第一个成立的子产品
    if num == 0 and db_info.is_first_sub_product:
        # 使用的投资周期开始日期就是子产品的成立日期减一天，因为净值确认日是子产品成立日前一天
        use_period_start_date = pd.to_datetime(db_info.sub_product_start_date) + datetime.timedelta(days=-1)
    # 如果不是第一个成立子产品的开放周期
    else:
        # 开始日期就是投资周开始日期，因为投资周期开始日期是净值确认日
        use_period_start_date = pd.to_datetime(open_date['period_start_date'].values[num])
    # 选取投资周期的插值净值
    use_interpolate_net_value_benchmark = interpolate_net_value_benchmark.loc[
                                          use_period_start_date:period_end_date].copy()
    # 根据业绩比较基准类型进行区分
    # 如果是数值型和利率型
    if benchmark_type in ('单一数值型', '范围型',
                          '单一利率型', '范围利率型'):
        # 直接设置为0
        period_max_drawdown_benchmark_lower = 0
        period_max_drawdown_benchmark_upper = 0
        period_max_drawdown_benchmark_middle = 0
    # 如果是指数型
    elif benchmark_type in ('单一债券指数型', '范围债券指数型',
                            '单一股票指数型', '范围股票指数型'):
        # 得到具体的指数走势
        index_lower = use_interpolate_net_value_benchmark['interpolate_net_value_benchmark_lower'].astype('float')
        index_upper = use_interpolate_net_value_benchmark['interpolate_net_value_benchmark_upper'].astype('float')
        index_middle = (index_lower + index_upper) / 2
        # 计算业绩比较基准在开放周期的最大回撤
        period_max_drawdown_benchmark_lower = (
                (index_lower.cummax() - index_lower) / index_lower.cummax()).max()
        period_max_drawdown_benchmark_upper = (
                (index_upper.cummax() - index_upper) / index_upper.cummax()).max()
        period_max_drawdown_benchmark_middle = (
                (index_middle.cummax() - index_middle) / index_middle.cummax()).max()
    # 如果是其他类型
    elif benchmark_type in (None, '未披露', '不设置', '条件型'):
        # 直接设置为空值
        period_max_drawdown_benchmark_lower = None
        period_max_drawdown_benchmark_upper = None
        period_max_drawdown_benchmark_middle = None
    # 如果是其他
    else:
        raise ValueError('错误内容：业绩比较基准类型错误，出现了未知类型！具体为{}\n'
                         '报错位置：请检查Open_Period_Index_Benchmark_module.py中Calculate_Open_Period_Max_Drawdown_Benchmark函数！\n'
                         '问题产品：{}'.format(benchmark_type, db_info.product_id))
    # 添加结果到列表
    max_drawdown_benchmark = {'period_max_drawdown_benchmark_lower': period_max_drawdown_benchmark_lower,
                              'period_max_drawdown_benchmark_upper': period_max_drawdown_benchmark_upper,
                              'period_max_drawdown_benchmark_middle': period_max_drawdown_benchmark_middle}
    return max_drawdown_benchmark


def Calculate_Open_Period_Risk_Benchmark(
        db_info: DataBase_Info_module.DataBaseInfo, num: int, period_end_date: pd.Timestamp, open_date: pd.DataFrame,
        use_benchmark_type: pd.DataFrame,
        seven_day_annualized_simple_return_benchmark: pd.DataFrame,
        seven_day_annualized_simple_excess_return_benchmark: pd.DataFrame) -> dict[float]:
    """
    计算业绩比较基准的开放周期风险指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param num: int, 第几个开放周期，从0开始计数
    :param period_end_date: pd.Timestamp, 开放周期的结束日期
    :param open_date: pd.DataFrame, 列名为period_start_date和period_end_date，分别表示开始日期和结束日期
    :param use_benchmark_type: pd.DataFrame, 列名为['benchmark_type', 'zp_sale_code', 'daily_growth_benchmark_lower', 'daily_growth_benchmark_upper']
    :param seven_day_annualized_simple_return_benchmark: DataFrame, 业绩比较基准的7日年化单利收益率，列名为：
            ['seven_day_annualized_simple_return_benchmark_lower', 'seven_day_annualized_simple_return_benchmark_upper']
    :param seven_day_annualized_simple_excess_return_benchmark: DataFrame, 业绩比较基准上下限的7日年化单利超额收益率，index是日期序列，columns包含了2列结果：
        ['seven_day_annualized_simple_excess_return_benchmark_lower',
         'seven_day_annualized_simple_excess_return_benchmark_upper']
    :return: dict, 投资周期的风险指标，key值是：
            ['period_volatility_benchmark_lower_seven_day_basis',
             'period_volatility_benchmark_upper_seven_day_basis',
             'period_volatility_benchmark_middle_seven_day_basis',
             'period_downward_volatility_benchmark_lower_seven_day_basis',
             'period_downward_volatility_benchmark_upper_seven_day_basis',
             'period_downward_volatility_benchmark_middle_seven_day_basis',
             'period_skewness_benchmark_lower_seven_day_basis', 'period_skewness_benchmark_upper_seven_day_basis',
             'period_skewness_benchmark_middle_seven_day_basis', 'period_kurtosis_benchmark_lower_seven_day_basis',
             'period_kurtosis_benchmark_upper_seven_day_basis', 'period_kurtosis_benchmark_middle_seven_day_basis']
    """
    # 初始化列名列表
    columns_list = ['period_volatility_benchmark_lower_seven_day_basis',
                    'period_volatility_benchmark_upper_seven_day_basis',
                    'period_volatility_benchmark_middle_seven_day_basis',
                    'period_downward_volatility_benchmark_lower_seven_day_basis',
                    'period_downward_volatility_benchmark_upper_seven_day_basis',
                    'period_downward_volatility_benchmark_middle_seven_day_basis',
                    'period_skewness_benchmark_lower_seven_day_basis',
                    'period_skewness_benchmark_upper_seven_day_basis',
                    'period_skewness_benchmark_middle_seven_day_basis',
                    'period_kurtosis_benchmark_lower_seven_day_basis',
                    'period_kurtosis_benchmark_upper_seven_day_basis',
                    'period_kurtosis_benchmark_middle_seven_day_basis']
    # 得到本投资周期业绩比较基准类型
    benchmark_type = use_benchmark_type['benchmark_type']
    # 判断近7日年化单利收益率是否为空
    if seven_day_annualized_simple_return_benchmark is None or seven_day_annualized_simple_return_benchmark.empty:
        return {key: None for key in columns_list}
    # 如果是第一个开放周期，并且是第一个成立的子产品
    if num == 0 and db_info.is_first_sub_product:
        # 使用的投资周期开始日期就是子产品的成立日期，也就是后面的每日增长率的开始日期
        use_period_start_date = pd.to_datetime(db_info.sub_product_start_date) + datetime.timedelta(days=6)
    # 如果不是第一个成立子产品的开放周期
    else:
        # 开始日期就是投资周开始日期加一天，因为投资周期开始日期是净值确认日
        use_period_start_date = pd.to_datetime(open_date['period_start_date'].values[num]) \
                                + datetime.timedelta(days=7)
    # 如果是数值型和利率型
    if benchmark_type in ('单一数值型', '范围型', '单一利率型', '范围利率型'):
        # 直接设置为0
        period_volatility_benchmark_lower = 0
        period_volatility_benchmark_upper = 0
        period_volatility_benchmark_middle = 0
        period_downward_volatility_benchmark_lower = 0
        period_downward_volatility_benchmark_upper = 0
        period_downward_volatility_benchmark_middle = 0
        period_skewness_benchmark_lower = 0
        period_skewness_benchmark_upper = 0
        period_skewness_benchmark_middle = 0
        period_kurtosis_benchmark_lower = 0
        period_kurtosis_benchmark_upper = 0
        period_kurtosis_benchmark_middle = 0
    # 如果是指数型
    elif benchmark_type in ('单一债券指数型', '范围债券指数型',
                            '单一股票指数型', '范围股票指数型'):
        # 获取开放周期的近7日年化单利收益率在投资周期中间的部分
        index_lower = seven_day_annualized_simple_return_benchmark.loc[use_period_start_date:period_end_date,
                      'seven_day_annualized_simple_return_benchmark_lower'].copy()
        index_upper = seven_day_annualized_simple_return_benchmark.loc[use_period_start_date:period_end_date,
                      'seven_day_annualized_simple_return_benchmark_upper'].copy()
        index_middle = (index_lower + index_upper) / 2
        """
        计算波动率、偏度、峰度
        """
        # 计算业绩比较基准在开放周期的风险指标
        period_volatility_benchmark_lower = index_lower.std()
        period_volatility_benchmark_upper = index_upper.std()
        period_volatility_benchmark_middle = index_middle.std()
        period_skewness_benchmark_lower = index_lower.skew()
        period_skewness_benchmark_upper = index_upper.skew()
        period_skewness_benchmark_middle = index_middle.skew()
        period_kurtosis_benchmark_lower = index_lower.kurtosis()
        period_kurtosis_benchmark_upper = index_upper.kurtosis()
        period_kurtosis_benchmark_middle = index_middle.kurtosis()
        """
        计算下行波动率
        """
        # 首先判断是否有超额收益率
        if seven_day_annualized_simple_excess_return_benchmark is None or seven_day_annualized_simple_excess_return_benchmark.empty:
            # 那么设置为空值
            period_downward_volatility_benchmark_lower = None
            period_downward_volatility_benchmark_upper = None
            period_downward_volatility_benchmark_middle = None
        # 如果有超额收益率
        else:
            # 首先获取超额收益率
            period_excess_return_benchmark_lower = seven_day_annualized_simple_excess_return_benchmark.loc[
                                                   use_period_start_date:period_end_date,
                                                   'seven_day_annualized_simple_excess_return_benchmark_lower'].copy()
            period_excess_return_benchmark_upper = seven_day_annualized_simple_excess_return_benchmark.loc[
                                                   use_period_start_date:period_end_date,
                                                   'seven_day_annualized_simple_excess_return_benchmark_upper'].copy()
            period_excess_return_benchmark_middle = \
                (period_excess_return_benchmark_lower + period_excess_return_benchmark_upper) / 2
            # 如果为空或者只有一个值，则跳过，设置为空值
            if period_excess_return_benchmark_lower.empty or len(period_excess_return_benchmark_lower) == 1:
                # 那么设置为空值
                period_downward_volatility_benchmark_lower = None
                period_downward_volatility_benchmark_upper = None
                period_downward_volatility_benchmark_middle = None
            # 如果不为空
            else:
                # 设置上限为0
                period_excess_return_benchmark_lower.clip(lower=None, upper=0, inplace=True)
                period_excess_return_benchmark_upper.clip(lower=None, upper=0, inplace=True)
                period_excess_return_benchmark_middle.clip(lower=None, upper=0, inplace=True)
                # 计算这时候的平方和
                downward_lower = (period_excess_return_benchmark_lower ** 2).mean()
                downward_upper = (period_excess_return_benchmark_upper ** 2).mean()
                downward_middle = (period_excess_return_benchmark_middle ** 2).mean()
                # 最后计算下行波动率
                period_downward_volatility_benchmark_lower = np.sqrt(downward_lower)
                period_downward_volatility_benchmark_upper = np.sqrt(downward_upper)
                period_downward_volatility_benchmark_middle = np.sqrt(downward_middle)
    # 如果是其他类型
    elif benchmark_type in (None, '未披露', '不设置', '条件型'):
        # 直接设置为空值
        period_volatility_benchmark_lower = None
        period_volatility_benchmark_upper = None
        period_volatility_benchmark_middle = None
        period_downward_volatility_benchmark_lower = None
        period_downward_volatility_benchmark_upper = None
        period_downward_volatility_benchmark_middle = None
        period_skewness_benchmark_lower = None
        period_skewness_benchmark_upper = None
        period_skewness_benchmark_middle = None
        period_kurtosis_benchmark_lower = None
        period_kurtosis_benchmark_upper = None
        period_kurtosis_benchmark_middle = None
    # 如果是其他
    else:
        raise ValueError('错误内容：业绩比较基准类型错误，出现了未知类型！具体为{}\n'
                         '报错位置：请检查Open_Period_Index_Benchmark_module.py中Calculate_Open_Period_Risk_Benchmark函数！\n'
                         '问题产品：{}'.format(benchmark_type, db_info.product_id))
    # 添加结果到列表
    risk_benchmark = {'period_volatility_benchmark_lower_seven_day_basis': period_volatility_benchmark_lower,
                      'period_volatility_benchmark_upper_seven_day_basis': period_volatility_benchmark_upper,
                      'period_volatility_benchmark_middle_seven_day_basis': period_volatility_benchmark_middle,
                      'period_downward_volatility_benchmark_lower_seven_day_basis': period_downward_volatility_benchmark_lower,
                      'period_downward_volatility_benchmark_upper_seven_day_basis': period_downward_volatility_benchmark_upper,
                      'period_downward_volatility_benchmark_middle_seven_day_basis': period_downward_volatility_benchmark_middle,
                      'period_skewness_benchmark_lower_seven_day_basis': period_skewness_benchmark_lower,
                      'period_skewness_benchmark_upper_seven_day_basis': period_skewness_benchmark_upper,
                      'period_skewness_benchmark_middle_seven_day_basis': period_skewness_benchmark_middle,
                      'period_kurtosis_benchmark_lower_seven_day_basis': period_kurtosis_benchmark_lower,
                      'period_kurtosis_benchmark_upper_seven_day_basis': period_kurtosis_benchmark_upper,
                      'period_kurtosis_benchmark_middle_seven_day_basis': period_kurtosis_benchmark_middle}
    return risk_benchmark


def Calculate_Open_Period_Risk_Adjust_Return_Benchmark(
        db_info: DataBase_Info_module.DataBaseInfo, num: int, period_end_date: pd.Timestamp, open_date: pd.DataFrame,
        seven_day_annualized_simple_return_benchmark: pd.DataFrame,
        seven_day_annualized_simple_excess_return_benchmark: pd.DataFrame, period_max_drawdown_benchmark: pd.DataFrame,
        period_risk_benchmark: pd.DataFrame) -> dict[float]:
    """
    计算业绩比较基准的开放周期风险调整后收益指标
    计算业绩比较基准的开放周期风险指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param num: int, 第几个开放周期，从0开始计数
    :param period_end_date: pd.Timestamp, 开放周期的结束日期
    :param open_date: pd.DataFrame, 列名为period_start_date和period_end_date，分别表示开始日期和结束日期
    :param seven_day_annualized_simple_return_benchmark: DataFrame, 业绩比较基准的7日年化单利收益率，列名为：
            ['seven_day_annualized_simple_return_benchmark_lower', 'seven_day_annualized_simple_return_benchmark_upper']
    :param seven_day_annualized_simple_excess_return_benchmark: DataFrame, 业绩比较基准上下限的7日年化单利超额收益率，index是日期序列，columns包含了2列结果：
            ['seven_day_annualized_simple_excess_return_benchmark_lower',
             'seven_day_annualized_simple_excess_return_benchmark_upper']
    :param period_max_drawdown_benchmark: dict, 投资周期的最大回撤，
             key值是['period_max_drawdown_benchmark_lower', 'period_max_drawdown_benchmark_upper',
                     'period_max_drawdown_benchmark_middle']
    :param period_risk_benchmark: Ddict, 投资周期的风险指标，key值是：
            ['period_volatility_benchmark_lower_seven_day_basis',
             'period_volatility_benchmark_upper_seven_day_basis',
             'period_volatility_benchmark_middle_seven_day_basis',
             'period_downward_volatility_benchmark_lower_seven_day_basis',
             'period_downward_volatility_benchmark_upper_seven_day_basis',
             'period_downward_volatility_benchmark_middle_seven_day_basis',
             'period_skewness_benchmark_lower_seven_day_basis', 'period_skewness_benchmark_upper_seven_day_basis',
             'period_skewness_benchmark_middle_seven_day_basis', 'period_kurtosis_benchmark_lower_seven_day_basis',
             'period_kurtosis_benchmark_upper_seven_day_basis', 'period_kurtosis_benchmark_middle_seven_day_basis']
    :return: dict, 投资周期业绩比较基准的风险调整后收益指标，key值为：
                ['period_sharpe_benchmark_lower_seven_day_basis', 'period_sharpe_benchmark_upper_seven_day_basis',
                 'period_sortino_benchmark_lower_seven_day_basis', 'period_sortino_benchmark_upper_seven_day_basis',
                 'period_calmar_benchmark_lower_seven_day_basis', 'period_calmar_benchmark_upper_seven_day_basis']
    """
    # 初始化列名列表
    columns_list = ['period_sharpe_benchmark_lower_seven_day_basis',
                    'period_sortino_benchmark_lower_seven_day_basis',
                    'period_calmar_benchmark_lower_seven_day_basis',
                    'period_sharpe_benchmark_upper_seven_day_basis',
                    'period_sortino_benchmark_upper_seven_day_basis',
                    'period_calmar_benchmark_upper_seven_day_basis']
    # 判断业绩比较基准近7日年化单利超额收益率是否为空
    if seven_day_annualized_simple_excess_return_benchmark is None or seven_day_annualized_simple_excess_return_benchmark.empty:
        return {key: None for key in columns_list}

    # 如果是第一个开放周期，并且是第一个成立的子产品
    if num == 0 and db_info.is_first_sub_product:
        # 使用的投资周期开始日期就是子产品的成立日期，也就是后面的每日增长率的开始日期
        use_period_start_date = pd.to_datetime(db_info.sub_product_start_date) + datetime.timedelta(days=6)
    # 如果不是第一个成立子产品的开放周期
    else:
        # 开始日期就是投资周开始日期加一天，因为投资周期开始日期是净值确认日
        use_period_start_date = pd.to_datetime(open_date['period_start_date'].values[num]) \
                                + datetime.timedelta(days=7)
    # 获取对应收益率的内容
    period_return_benchmark_lower = seven_day_annualized_simple_return_benchmark.loc[
                                    use_period_start_date:period_end_date,
                                    'seven_day_annualized_simple_return_benchmark_lower'].copy()
    period_return_benchmark_upper = seven_day_annualized_simple_return_benchmark.loc[
                                    use_period_start_date:period_end_date,
                                    'seven_day_annualized_simple_return_benchmark_upper'].copy()
    period_excess_return_benchmark_lower = seven_day_annualized_simple_excess_return_benchmark.loc[
                                           use_period_start_date:period_end_date,
                                           'seven_day_annualized_simple_excess_return_benchmark_lower'].copy()
    period_excess_return_benchmark_upper = seven_day_annualized_simple_excess_return_benchmark.loc[
                                           use_period_start_date:period_end_date,
                                           'seven_day_annualized_simple_excess_return_benchmark_lower'].copy()
    """
    计算夏普比率
    """
    try:
        # 获取波动率
        use_period_volatility_benchmark_lower = \
            max(period_risk_benchmark['period_volatility_benchmark_lower_seven_day_basis'], min_volatility)
        use_period_volatility_benchmark_upper = \
            max(period_risk_benchmark['period_volatility_benchmark_upper_seven_day_basis'], min_volatility)
        # 如果分子为空
        if period_excess_return_benchmark_lower is None or period_excess_return_benchmark_lower.empty:
            # 设置为空
            period_sharpe_benchmark_lower_seven_day_basis = None
        else:
            # 计算夏普比率
            period_sharpe_benchmark_lower_seven_day_basis = period_excess_return_benchmark_lower.mean() / use_period_volatility_benchmark_lower
        # 如果分子为空
        if period_excess_return_benchmark_upper is None or period_excess_return_benchmark_upper.empty:
            # 设置为空
            period_sharpe_benchmark_upper_seven_day_basis = None
        else:
            # 计算夏普比率
            period_sharpe_benchmark_upper_seven_day_basis = period_excess_return_benchmark_upper.mean() / use_period_volatility_benchmark_upper
    except Exception as e:
        # 计算夏普比率
        period_sharpe_benchmark_lower_seven_day_basis = None
        period_sharpe_benchmark_upper_seven_day_basis = None
    """
    计算索提诺比率
    """
    try:
        # 获取下行波动率
        period_downward_volatility_benchmark_lower = \
            max(period_risk_benchmark['period_downward_volatility_benchmark_lower_seven_day_basis'],
                min_downward_volatility)
        period_downward_volatility_benchmark_upper = \
            max(period_risk_benchmark['period_downward_volatility_benchmark_upper_seven_day_basis'],
                min_downward_volatility)
        # 如果分子为空
        if period_downward_volatility_benchmark_lower is None or period_downward_volatility_benchmark_lower.empty:
            # 设置为空
            period_sortino_benchmark_lower_seven_day_basis = None
        else:
            # 计算索提诺比率
            period_sortino_benchmark_lower_seven_day_basis = period_excess_return_benchmark_lower.mean() / period_downward_volatility_benchmark_lower
        # 如果分子为空
        if period_downward_volatility_benchmark_upper is None or period_downward_volatility_benchmark_upper.emtpy:
            # 设置为空
            period_sortino_benchmark_upper_seven_day_basis = None
        else:
            # 计算索提诺比率
            period_sortino_benchmark_upper_seven_day_basis = period_excess_return_benchmark_upper.mean() / period_downward_volatility_benchmark_upper
    except Exception as e:
        # 计算索提诺比率
        period_sortino_benchmark_lower_seven_day_basis = None
        period_sortino_benchmark_upper_seven_day_basis = None
    """
    计算卡玛比率
    """
    try:
        # 获取最大回撤
        period_max_drawdown_benchmark_lower = \
            max(period_max_drawdown_benchmark['period_max_drawdown_benchmark_lower'], min_max_drawdown)
        period_max_drawdown_benchmark_upper = \
            max(period_max_drawdown_benchmark['period_max_drawdown_benchmark_upper'], min_max_drawdown)
        # 如果分子为空
        if period_max_drawdown_benchmark_lower is None or period_max_drawdown_benchmark_lower.empty:
            # 设置为空
            period_calmar_benchmark_lower_seven_day_basis = None
        else:
            # 计算卡玛比率
            period_calmar_benchmark_lower_seven_day_basis = period_return_benchmark_lower.mean() / period_max_drawdown_benchmark_lower
        # 如果分子为空
        if period_max_drawdown_benchmark_upper is None or period_max_drawdown_benchmark_upper.empty:
            # 设置为空
            period_calmar_benchmark_upper_seven_day_basis = None
        else:
            # 计算卡玛比率
            period_calmar_benchmark_upper_seven_day_basis = period_return_benchmark_upper.mean() / period_max_drawdown_benchmark_upper
    except Exception as e:
        # 计算卡玛比率
        period_calmar_benchmark_lower_seven_day_basis = None
        period_calmar_benchmark_upper_seven_day_basis = None
    # 填充结果
    risk_adjust_return_benchmark = {
        'period_sharpe_benchmark_lower_seven_day_basis': period_sharpe_benchmark_lower_seven_day_basis,
        'period_sharpe_benchmark_upper_seven_day_basis': period_sharpe_benchmark_upper_seven_day_basis,
        'period_sortino_benchmark_lower_seven_day_basis': period_sortino_benchmark_lower_seven_day_basis,
        'period_sortino_benchmark_upper_seven_day_basis': period_sortino_benchmark_upper_seven_day_basis,
        'period_calmar_benchmark_lower_seven_day_basis': period_calmar_benchmark_lower_seven_day_basis,
        'period_calmar_benchmark_upper_seven_day_basis': period_calmar_benchmark_upper_seven_day_basis,
    }
    return risk_adjust_return_benchmark


def Calculate_Open_Period_Information_Ratio_Benchmark(
        db_info: DataBase_Info_module.DataBaseInfo, num: int, period_end_date: pd.Timestamp, open_date: pd.DataFrame,
        seven_day_annualized_simple_excess_return_benchmark: pd.DataFrame,
        seven_day_annualized_simple_excess_return_market: pd.DataFrame) -> dict[float]:
    """
    计算业绩比基准开放周期的信息比率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param num: int, 第几个开放周期，从0开始计数
    :param period_end_date: pd.Timestamp, 开放周期的结束日期
    :param open_date: pd.DataFrame, 列名为period_start_date和period_end_date，分别表示开始日期和结束日期
    :param seven_day_annualized_simple_excess_return_benchmark: DataFrame, 业绩比较基准上下限的7日年化单利超额收益率，index是日期序列，columns包含了2列结果：
            ['seven_day_annualized_simple_excess_return_benchmark_lower',
             'seven_day_annualized_simple_excess_return_benchmark_upper']
    :param seven_day_annualized_simple_excess_return_market: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :return: dict[float], 开放周期的信息比率，key值为：
                ['period_beta_benchmark_lower_seven_day_basis', 'period_beta_benchmark_upper_seven_day_basis',
                 'period_alpha_benchmark_lower_seven_day_basis', 'period_alpha_benchmark_upper_seven_day_basis',
                 'period_tracking_error_benchmark_lower_seven_day_basis', 'period_tracking_error_benchmark_upper_seven_day_basis',
                 'period_information_ratio_benchmark_lower_seven_day_basis', 'period_information_ratio_benchmark_upper_seven_day_basis',]
    """
    # 初始化列名列表
    columns_list = ['period_beta_benchmark_lower_seven_day_basis', 'period_beta_benchmark_upper_seven_day_basis',
                    'period_alpha_benchmark_lower_seven_day_basis', 'period_alpha_benchmark_upper_seven_day_basis',
                    'period_tracking_error_benchmark_lower_seven_day_basis',
                    'period_tracking_error_benchmark_upper_seven_day_basis',
                    'period_information_ratio_benchmark_lower_seven_day_basis',
                    'period_information_ratio_benchmark_upper_seven_day_basis', ]
    # 判断业绩比较基准近7日年化单利超额收益率是否为空
    if seven_day_annualized_simple_excess_return_benchmark is None or seven_day_annualized_simple_excess_return_benchmark.empty \
            or seven_day_annualized_simple_excess_return_market is None or seven_day_annualized_simple_excess_return_market.empty:
        return {key: None for key in columns_list}
    # 如果是第一个开放周期，并且是第一个成立的子产品
    if num == 0 and db_info.is_first_sub_product:
        # 使用的投资周期开始日期就是子产品的成立日期，也就是后面的每日增长率的开始日期
        use_period_start_date = pd.to_datetime(db_info.sub_product_start_date) + datetime.timedelta(days=6)
    # 如果不是第一个成立子产品的开放周期
    else:
        # 开始日期就是投资周开始日期加一天，因为投资周期开始日期是净值确认日
        use_period_start_date = pd.to_datetime(open_date['period_start_date'].values[num]) + datetime.timedelta(days=7)

    # 获取对应日期的7日年化单利收益率
    period_return_benchmark_lower = \
        seven_day_annualized_simple_excess_return_benchmark.loc[use_period_start_date:period_end_date,
        'seven_day_annualized_simple_excess_return_benchmark_lower'].astype('float').copy()
    period_return_benchmark_upper = \
        seven_day_annualized_simple_excess_return_benchmark.loc[use_period_start_date:period_end_date,
        'seven_day_annualized_simple_excess_return_benchmark_upper'].astype('float').copy()
    # 获取对应日期市场的7日年化单利超额收益率
    period_excess_return_market = \
        seven_day_annualized_simple_excess_return_market.loc[use_period_start_date:period_end_date].astype(
            'float').copy()
    # 如果市场的波动率为0
    if period_excess_return_market.var() == 0:
        # 那么结果均为空值
        period_beta_benchmark_lower = None
        period_beta_benchmark_upper = None
        period_alpha_benchmark_lower = None
        period_alpha_benchmark_upper = None
        period_tracking_error_benchmark_lower = None
        period_tracking_error_benchmark_upper = None
        period_information_ratio_benchmark_lower = None
        period_information_ratio_benchmark_upper = None
    # 如果市场的波动率不为0
    else:
        # 计算beta值
        period_beta_benchmark_lower = period_return_benchmark_lower.cov(period_excess_return_market) \
                                      / period_excess_return_market.var()
        period_beta_benchmark_upper = period_return_benchmark_upper.cov(period_excess_return_market) \
                                      / period_excess_return_market.var()
        # 计算alpha值
        period_alpha_benchmark_lower = period_return_benchmark_lower.mean() \
                                       - period_beta_benchmark_lower * period_excess_return_market.mean()
        period_alpha_benchmark_upper = period_return_benchmark_upper.mean() \
                                       - period_beta_benchmark_upper * period_excess_return_market.mean()
        # 计算跟踪误差值
        period_tracking_error_benchmark_lower = \
            (period_alpha_benchmark_lower - period_beta_benchmark_lower * period_excess_return_market).std()
        period_tracking_error_benchmark_upper = \
            (period_alpha_benchmark_upper - period_beta_benchmark_upper * period_excess_return_market).std()
        # 如果跟踪误差下限为0
        if period_tracking_error_benchmark_lower == 0:
            # 那么信息比率为空
            period_information_ratio_benchmark_lower = None
        else:
            # 计算信息比率
            period_information_ratio_benchmark_lower = period_alpha_benchmark_lower / period_tracking_error_benchmark_lower
        # 如果跟踪误差上限为0
        if period_tracking_error_benchmark_upper == 0:
            # 那么信息比率为空
            period_information_ratio_benchmark_upper = None
        else:
            # 计算信息比率
            period_information_ratio_benchmark_upper = period_alpha_benchmark_upper / period_tracking_error_benchmark_upper
    # 设置结果
    information_ratio_benchmark = {
        'period_beta_benchmark_lower_seven_day_basis': period_beta_benchmark_lower,
        'period_beta_benchmark_upper_seven_day_basis': period_beta_benchmark_upper,
        'period_alpha_benchmark_lower_seven_day_basis': period_alpha_benchmark_lower,
        'period_alpha_benchmark_upper_seven_day_basis': period_alpha_benchmark_upper,
        'period_tracking_error_benchmark_lower_seven_day_basis': period_tracking_error_benchmark_lower,
        'period_tracking_error_benchmark_upper_seven_day_basis': period_tracking_error_benchmark_upper,
        'period_information_ratio_benchmark_lower_seven_day_basis': period_information_ratio_benchmark_lower,
        'period_information_ratio_benchmark_upper_seven_day_basis': period_information_ratio_benchmark_upper,
    }
    return information_ratio_benchmark


def Calculate_Open_Period_Index_benchmark(db_info: DataBase_Info_module.DataBaseInfo,
                                          daily_growth_benchmark: pd.DataFrame,
                                          interpolate_net_value_benchmark: pd.DataFrame,
                                          accumulated_return_benchmark: pd.DataFrame,
                                          annualized_simple_return_benchmark: pd.DataFrame,
                                          seven_day_annualized_simple_excess_return_benchmark: pd.DataFrame,
                                          seven_day_annualized_simple_excess_return_market: pd.DataFrame) -> pd.DataFrame:
    """
    计算业绩比较基准的开放周期指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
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
    :param interpolate_net_value_benchmark: DataFrame, 业绩比较基准每日净值插值结果
            参考数据：
                        interpolate_net_value_benchmark_lower  interpolate_net_value_benchmark_upper
            2021-03-31                               1.000000                               1.000000
            2021-04-01                               1.000082                               1.000082
            2021-04-02                               1.000164                               1.000164
            2021-04-03                               1.000247                               1.000247
            2021-04-04                               1.000329                               1.000329
    :param accumulated_return_benchmark: DataFrame, 业绩比较基准累计收益率，index是与daily_growth一致的结果，
            columns包含了22列结果：
            ['seven_day_accumulated_return_benchmark_lower', 'month_accumulated_return_benchmark_lower',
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
    :param annualized_simple_return_benchmark: DataFrame, 业绩比较基准的年化单利收益率，index是日期序列，
            columns包含了22列结果：
            ['seven_day_annualized_simple_return_benchmark_lower', 'month_annualized_simple_return_benchmark_lower',
            'quarter_annualized_simple_return_benchmark_lower', 'half_annualized_simple_return_benchmark_lower',
            'one_year_annualized_simple_return_benchmark_lower', 'two_year_annualized_simple_return_benchmark_lower',
            'three_year_annualized_simple_return_benchmark_lower',  'this_month_annualized_simple_return_benchmark_lower',
            'this_quarter_annualized_simple_return_benchmark_lower', 'this_year_annualized_simple_return_benchmark_lower',
            'establishment_annualized_simple_return_benchmark_lower',
            'seven_day_annualized_simple_return_benchmark_upper', 'month_annualized_simple_return_benchmark_upper',
            'quarter_annualized_simple_return_benchmark_upper', 'half_annualized_simple_return_benchmark_upper',
            'one_year_annualized_simple_return_benchmark_upper', 'two_year_annualized_simple_return_benchmark_upper',
            'three_year_annualized_simple_return_benchmark_upper',  'this_month_annualized_simple_return_benchmark_upper',
            'this_quarter_annualized_simple_return_benchmark_upper', 'this_year_annualized_simple_return_benchmark_upper',
            'establishment_annualized_simple_return_benchmark_upper']
    :param seven_day_annualized_simple_excess_return_benchmark: DataFrame, 业绩比较基准上下限的7日年化单利超额收益率，index是日期序列，columns包含了2列结果：
            ['seven_day_annualized_simple_excess_return_benchmark_lower',
             'seven_day_annualized_simple_excess_return_benchmark_upper']
    :param seven_day_annualized_simple_excess_return_market: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :return: DataFrame, 业绩比较基准的开放周期指标，index是日期序列，columns包含了11列结果：
            1、收益率相关：累计收益率，年化单利收益率，年化复利收益率,  这里面是有业绩比较基准中枢
            2、风险相关：最大回撤，收益率波动率，收益率下行波动率，偏度、峰度， 这里面是有业绩比较基准中枢
            3、风险调整后收益相关：夏普比率，索提诺比率，卡玛比率
            4、信息比率相关：beta值，詹森指数，跟踪误差，信息比率
    """
    # 初始化列名列表
    columns_list = ['period_start_date', 'period_end_date',
                    'period_accumulated_return_benchmark_lower',
                    'period_accumulated_return_benchmark_upper',
                    'period_accumulated_return_benchmark_middle',
                    'period_annualized_simple_return_benchmark_lower',
                    'period_annualized_simple_return_benchmark_upper',
                    'period_annualized_simple_return_benchmark_middle',
                    'period_annualized_compound_return_benchmark_lower',
                    'period_annualized_compound_return_benchmark_upper',
                    'period_annualized_compound_return_benchmark_middle',
                    'period_max_drawdown_benchmark_lower',
                    'period_max_drawdown_benchmark_upper',
                    'period_max_drawdown_benchmark_middle',
                    'period_volatility_benchmark_lower_seven_day_basis',
                    'period_volatility_benchmark_upper_seven_day_basis',
                    'period_volatility_benchmark_middle_seven_day_basis',
                    'period_downward_volatility_benchmark_lower_seven_day_basis',
                    'period_downward_volatility_benchmark_upper_seven_day_basis',
                    'period_downward_volatility_benchmark_middle_seven_day_basis',
                    'period_skewness_benchmark_lower_seven_day_basis',
                    'period_skewness_benchmark_upper_seven_day_basis',
                    'period_skewness_benchmark_middle_seven_day_basis',
                    'period_kurtosis_benchmark_lower_seven_day_basis',
                    'period_kurtosis_benchmark_upper_seven_day_basis',
                    'period_kurtosis_benchmark_middle_seven_day_basis',
                    'period_sharpe_benchmark_lower_seven_day_basis',
                    'period_sharpe_benchmark_upper_seven_day_basis',
                    'period_sortino_benchmark_lower_seven_day_basis',
                    'period_sortino_benchmark_upper_seven_day_basis',
                    'period_calmar_benchmark_lower_seven_day_basis',
                    'period_calmar_benchmark_upper_seven_day_basis',
                    'period_beta_benchmark_lower_seven_day_basis',
                    'period_beta_benchmark_upper_seven_day_basis',
                    'period_alpha_benchmark_lower_seven_day_basis',
                    'period_alpha_benchmark_upper_seven_day_basis',
                    'period_tracking_error_benchmark_lower_seven_day_basis',
                    'period_tracking_error_benchmark_upper_seven_day_basis',
                    'period_information_ratio_benchmark_lower_seven_day_basis',
                    'period_information_ratio_benchmark_upper_seven_day_basis', ]
    # 获取开放周期的数据
    open_date = db_info.Get_Product_Open_Data()
    # 如果开放周期为空，则直接返回空结果
    if open_date is None or open_date.empty:
        return mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 设置结果列表
    result_list = []
    # 得到业绩比较基准每日增长率
    benchmark_daily_growth_database = db_info.Get_Benchmark_Daily_Growth_DataBase()
    # 如果得到的每日增长率为空
    if benchmark_daily_growth_database is None or benchmark_daily_growth_database.empty:
        # 那么直接设置为空
        return mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 开始循环投资周期
    for i in range(len(open_date)):
        # 得到开始日期和结束日期
        period_start_date = pd.to_datetime(open_date['period_start_date'].values[i])
        period_end_date = pd.to_datetime(open_date['period_end_date'].values[i])
        """
        这里最重要的一步，就是找到这个投资周期对应的业绩比较基准类型
        1、找到这个投资周期内定第一个工作日
        2、根据这个日期往前寻找，找到对应的业绩比较基准类型，
        3、再根据这个业绩比较基准类型进行不同的计算
        """
        # 得到工作日安排
        workday_tardeday = db_info.Get_Workday_TradeDay()
        # 获取工作日日期，
        # DataFrame, index是具体日期，列名有is_workday, is_trade_day
        workday = workday_tardeday.copy().sort_index()
        # 获取净值确认日之后的交易日结果
        after_workday = workday[(workday.index >= period_start_date) & (workday.is_workday == 1)].copy()
        # 那么选取净值确认日之后的第一个工作日
        confirm_date = pd.to_datetime(after_workday.index[0])
        # 那么获取对应的第一个工作日之前的业绩比较基准每日增长率数据
        # 对应列名为['benchmark_type', 'zp_sale_code', 'daily_growth_benchmark_lower', 'daily_growth_benchmark_upper']
        benchmark_before_confirm_date = benchmark_daily_growth_database[
            benchmark_daily_growth_database.index <= confirm_date].copy()
        # 获取对应日期之前的最后一条数据
        # 对应列名为['benchmark_type', 'zp_sale_code', 'daily_growth_benchmark_lower', 'daily_growth_benchmark_upper']
        # 该投资周期净值确认日前若没有业绩比较基准数据（业绩比较基准晚于产品成立），
        # 则该周期的业绩比较基准相关指标全部记为空值
        if benchmark_before_confirm_date.empty:
            period_has_no_benchmark = True
            use_benchmark_type = pd.Series({'benchmark_type': None, 'zp_sale_code': None,
                                            'daily_growth_benchmark_lower': None,
                                            'daily_growth_benchmark_upper': None})
        else:
            period_has_no_benchmark = False
            use_benchmark_type = benchmark_before_confirm_date.iloc[-1]
        is_conditional_benchmark = use_benchmark_type['benchmark_type'] == '条件型'
        """
        第一步，看是否可以计算由业绩比较基准成立以来累计收益率计算的收益率
        """
        # 得到对应的字典结果
        # dict, key值是
        # ['period_accumulated_return_benchmark_lower', 'period_annualized_simple_return_benchmark_lower',
        #  'period_annualized_compound_return_benchmark_lower', 'period_accumulated_return_benchmark_upper',
        #  'period_annualized_simple_return_benchmark_upper', 'period_annualized_compound_return_benchmark_upper',
        #  'period_accumulated_return_benchmark_middle', 'period_annualized_simple_return_benchmark_middle',
        #  'period_annualized_compound_return_benchmark_middle', ]
        # 得到对应的业绩比较基准开放周期的收益率结果
        period_return_benchmark = Calculate_Open_Period_Return_Benchmark(
            db_info=db_info, num=i, period_start_date=period_start_date, period_end_date=period_end_date,
            use_benchmark_type=use_benchmark_type, daily_growth_benchmark=daily_growth_benchmark,
            accumulated_return_benchmark=accumulated_return_benchmark)
        """
        第二步，看是否可以计算业绩比较基准的最大回撤
        """
        # 得到对应的最大回撤结果，dict, key值是
        # ['period_max_drawdown_benchmark_lower', 'period_max_drawdown_benchmark_upper']
        period_max_drawdown_benchmark = Calculate_Open_Period_Max_Drawdown_Benchmark(
            db_info=db_info, num=i, period_end_date=period_end_date, open_date=open_date,
            use_benchmark_type=use_benchmark_type,
            interpolate_net_value_benchmark=interpolate_net_value_benchmark)
        """
        第三步，看是否可以计算由业绩比较基准7日年化单利收益率的风险相关指标
        """
        # 如果年化单利收益率为空，或者该投资周期没有业绩比较基准数据
        if period_has_no_benchmark or is_conditional_benchmark \
                or annualized_simple_return_benchmark is None or annualized_simple_return_benchmark.empty:
            # 则直接返回空结果
            period_risk_benchmark = {key: None for key in columns_list[14:-14]}
            period_risk_adjust_return_benchmark = {key: None for key in columns_list[-14:-8]}
            period_information_ratio_benchmark = {key: None for key in columns_list[-8:]}
        # 如果不为空
        else:
            # 得到对应业绩比较基准7日年化单利收益率的结果
            seven_day_annualized_simple_return_benchmark = annualized_simple_return_benchmark[
                ['seven_day_annualized_simple_return_benchmark_lower',
                 'seven_day_annualized_simple_return_benchmark_upper']].copy()
            # 如果这个结果为空
            if seven_day_annualized_simple_return_benchmark is None or seven_day_annualized_simple_return_benchmark.empty:
                # 则直接返回空结果
                period_risk_benchmark = {key: None for key in columns_list[14:-14]}
                period_risk_adjust_return_benchmark = {key: None for key in columns_list[-14:-8]}
                period_information_ratio_benchmark = {key: None for key in columns_list[-8:]}
            # 如果不为空
            else:
                """
                第三步-1，计算业绩比较基准7日年化单利收益率的风险相关指标，如收益率波动率、收益率下行波动率、偏度、峰度
                """
                # 得到对应的风险相关指标结果，dict，key值是
                # ['period_volatility_benchmark_lower_seven_day_basis',
                #  'period_volatility_benchmark_upper_seven_day_basis',
                #  'period_volatility_benchmark_middle_seven_day_basis',
                #  'period_downward_volatility_benchmark_lower_seven_day_basis',
                #  'period_downward_volatility_benchmark_upper_seven_day_basis',
                #  'period_downward_volatility_benchmark_middle_seven_day_basis',
                #  'period_skewness_benchmark_lower_seven_day_basis', 'period_skewness_benchmark_upper_seven_day_basis',
                #  'period_skewness_benchmark_middle_seven_day_basis', 'period_kurtosis_benchmark_lower_seven_day_basis',
                #  'period_kurtosis_benchmark_upper_seven_day_basis', 'period_kurtosis_benchmark_middle_seven_day_basis']
                period_risk_benchmark = Calculate_Open_Period_Risk_Benchmark(
                    db_info=db_info, num=i, period_end_date=period_end_date, open_date=open_date,
                    use_benchmark_type=use_benchmark_type,
                    seven_day_annualized_simple_return_benchmark=seven_day_annualized_simple_return_benchmark,
                    seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark)
                """
                第三步-2，计算业绩比较基准7日年化单利收益率的风险调整后收益相关指标，如夏普比率、索提诺比率、卡玛比率
                """
                # 得到对应的风险调整后收益相关指标结果, dict, key值是
                # ['period_sharpe_benchmark_lower_seven_day_basis', 'period_sharpe_benchmark_upper_seven_day_basis',
                #  'period_sortino_benchmark_lower_seven_day_basis', 'period_sortino_benchmark_upper_seven_day_basis',
                #  'period_calmar_benchmark_lower_seven_day_basis', 'period_calmar_benchmark_upper_seven_day_basis']
                period_risk_adjust_return_benchmark = Calculate_Open_Period_Risk_Adjust_Return_Benchmark(
                    db_info=db_info, num=i, period_end_date=period_end_date, open_date=open_date,
                    seven_day_annualized_simple_return_benchmark=seven_day_annualized_simple_return_benchmark,
                    seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark,
                    period_max_drawdown_benchmark=period_max_drawdown_benchmark,
                    period_risk_benchmark=period_risk_benchmark)
                """
                第三步-3，计算业绩比较基准7日年化单利收益率的信息比率相关指标，如beta、詹森指数、跟踪误差、信息比率
                """
                # 得到对应的信息比率指标结果，dict, key值是
                # ['period_beta_benchmark_lower_seven_day_basis', 'period_beta_benchmark_upper_seven_day_basis',
                #  'period_alpha_benchmark_lower_seven_day_basis', 'period_alpha_benchmark_upper_seven_day_basis',
                #  'period_tracking_error_benchmark_lower_seven_day_basis', 'period_tracking_error_benchmark_upper_seven_day_basis',
                #  'period_information_ratio_benchmark_lower_seven_day_basis', 'period_information_ratio_benchmark_upper_seven_day_basis',]
                period_information_ratio_benchmark = Calculate_Open_Period_Information_Ratio_Benchmark(
                    db_info=db_info, num=i, period_end_date=period_end_date, open_date=open_date,
                    seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark,
                    seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        """
        第四步，合并数据
        """
        # 添加到列表中
        result_list.append(pd.Series(data={
            'period_start_date': period_start_date, 'period_end_date': period_end_date,
            'period_accumulated_return_benchmark_lower': period_return_benchmark[
                'period_accumulated_return_benchmark_lower'],
            'period_accumulated_return_benchmark_upper': period_return_benchmark[
                'period_accumulated_return_benchmark_upper'],
            'period_accumulated_return_benchmark_middle': period_return_benchmark[
                'period_accumulated_return_benchmark_middle'],
            'period_annualized_simple_return_benchmark_lower': period_return_benchmark[
                'period_annualized_simple_return_benchmark_lower'],
            'period_annualized_simple_return_benchmark_upper': period_return_benchmark[
                'period_annualized_simple_return_benchmark_upper'],
            'period_annualized_simple_return_benchmark_middle': period_return_benchmark[
                'period_annualized_simple_return_benchmark_lower'],
            'period_annualized_compound_return_benchmark_lower': period_return_benchmark[
                'period_annualized_compound_return_benchmark_lower'],
            'period_annualized_compound_return_benchmark_upper': period_return_benchmark[
                'period_annualized_compound_return_benchmark_upper'],
            'period_annualized_compound_return_benchmark_middle': period_return_benchmark[
                'period_annualized_compound_return_benchmark_middle'],
            'period_max_drawdown_benchmark_lower': period_max_drawdown_benchmark['period_max_drawdown_benchmark_lower'],
            'period_max_drawdown_benchmark_upper': period_max_drawdown_benchmark['period_max_drawdown_benchmark_upper'],
            'period_max_drawdown_benchmark_middle': period_max_drawdown_benchmark[
                'period_max_drawdown_benchmark_middle'],
            'period_volatility_benchmark_lower_seven_day_basis': period_risk_benchmark[
                'period_volatility_benchmark_lower_seven_day_basis'],
            'period_volatility_benchmark_upper_seven_day_basis': period_risk_benchmark[
                'period_volatility_benchmark_upper_seven_day_basis'],
            'period_volatility_benchmark_middle_seven_day_basis': period_risk_benchmark[
                'period_volatility_benchmark_middle_seven_day_basis'],
            'period_downward_volatility_benchmark_lower_seven_day_basis': period_risk_benchmark[
                'period_downward_volatility_benchmark_lower_seven_day_basis'],
            'period_downward_volatility_benchmark_upper_seven_day_basis': period_risk_benchmark[
                'period_downward_volatility_benchmark_upper_seven_day_basis'],
            'period_downward_volatility_benchmark_middle_seven_day_basis': period_risk_benchmark[
                'period_downward_volatility_benchmark_middle_seven_day_basis'],
            'period_skewness_benchmark_lower_seven_day_basis': period_risk_benchmark[
                'period_skewness_benchmark_lower_seven_day_basis'],
            'period_skewness_benchmark_upper_seven_day_basis': period_risk_benchmark[
                'period_volatility_benchmark_middle_seven_day_basis'],
            'period_skewness_benchmark_middle_seven_day_basis': period_risk_benchmark[
                'period_skewness_benchmark_middle_seven_day_basis'],
            'period_kurtosis_benchmark_lower_seven_day_basis': period_risk_benchmark[
                'period_kurtosis_benchmark_lower_seven_day_basis'],
            'period_kurtosis_benchmark_upper_seven_day_basis': period_risk_benchmark[
                'period_kurtosis_benchmark_upper_seven_day_basis'],
            'period_kurtosis_benchmark_middle_seven_day_basis': period_risk_benchmark[
                'period_kurtosis_benchmark_middle_seven_day_basis'],
            'period_sharpe_benchmark_lower_seven_day_basis': period_risk_adjust_return_benchmark[
                'period_sharpe_benchmark_lower_seven_day_basis'],
            'period_sharpe_benchmark_upper_seven_day_basis': period_risk_adjust_return_benchmark[
                'period_sharpe_benchmark_upper_seven_day_basis'],
            'period_sortino_benchmark_lower_seven_day_basis': period_risk_adjust_return_benchmark[
                'period_sortino_benchmark_lower_seven_day_basis'],
            'period_sortino_benchmark_upper_seven_day_basis': period_risk_adjust_return_benchmark[
                'period_sortino_benchmark_upper_seven_day_basis'],
            'period_calmar_benchmark_lower_seven_day_basis': period_risk_adjust_return_benchmark[
                'period_calmar_benchmark_lower_seven_day_basis'],
            'period_calmar_benchmark_upper_seven_day_basis': period_risk_adjust_return_benchmark[
                'period_calmar_benchmark_upper_seven_day_basis'],
            'period_beta_benchmark_lower_seven_day_basis': period_information_ratio_benchmark[
                'period_beta_benchmark_lower_seven_day_basis'],
            'period_beta_benchmark_upper_seven_day_basis': period_information_ratio_benchmark[
                'period_beta_benchmark_upper_seven_day_basis'],
            'period_alpha_benchmark_lower_seven_day_basis': period_information_ratio_benchmark[
                'period_alpha_benchmark_lower_seven_day_basis'],
            'period_alpha_benchmark_upper_seven_day_basis': period_information_ratio_benchmark[
                'period_alpha_benchmark_upper_seven_day_basis'],
            'period_tracking_error_benchmark_lower_seven_day_basis': period_information_ratio_benchmark[
                'period_tracking_error_benchmark_lower_seven_day_basis'],
            'period_tracking_error_benchmark_upper_seven_day_basis': period_information_ratio_benchmark[
                'period_tracking_error_benchmark_upper_seven_day_basis'],
            'period_information_ratio_benchmark_lower_seven_day_basis': period_information_ratio_benchmark[
                'period_information_ratio_benchmark_lower_seven_day_basis'],
            'period_information_ratio_benchmark_upper_seven_day_basis': period_information_ratio_benchmark[
                'period_information_ratio_benchmark_upper_seven_day_basis'],
        }))
    # 如果结果列表不为空
    if len(result_list) > 0:
        # 则将结果列表转为DataFrame
        result = pd.concat(result_list, axis=1)
        # 将所有的日期控制调整为nan
        result.replace(pd.NaT, np.nan, inplace=True)
        # 去掉空值
        result.dropna(how='all', inplace=True)
        # 返回转置结果
        result = result.T
        # 将指标列统一转换为数值，缺失值（NaN/NaT/None）统一转为NaN，避免下游astype('float')报错
        metric_columns = [c for c in result.columns if c not in ('period_start_date', 'period_end_date')]
        for c in metric_columns:
            result[c] = pd.to_numeric(result[c], errors='coerce')
        return result
    # 如果结果列表为空
    else:
        # 则直接返回空结果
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
        # 第二步，计算业绩比较基准的每日增长率
        use_text = 'daily_growth_benchmark'
        daily_growth_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Daily_Growth_Benchmark_module.Calculate_Daily_Growth_Benchmark)(db_info=db_info)
        # 第三步，计算业绩比较基准的累计收益率
        use_text = 'accumulated_return_benchmark'
        accumulated_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Return_Benchmark_module.Calculate_Accumulated_Return_Benchmark)(
            daily_growth_benchmark=daily_growth_benchmark)
        # 第四步，获取业绩比较基准每日净值插值结果
        use_text = 'interpolate_value_benchmark'
        interpolate_net_value_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Interpolate_Net_Value_Benchmark_module.Calculate_Interpolate_Net_Value_Benchmark)(
            accumulated_return_benchmark=accumulated_return_benchmark)
        # 第五步，计算业绩比较基准的年化收益率
        use_text = 'annualized_simple_return_benchmark'
        annualized_simple_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Annualized_Simple_Return_Benchmark_module.Calculate_Annualized_Simple_Return_Benchmark)(
            db_info=db_info, accumulated_return_benchmark=accumulated_return_benchmark)
        # 第六步，计算业绩比较基准的7日年化收益率的超额收益率
        use_text = 'seven_day_annualized_simple_excess_return_benchmark'
        seven_day_annualized_simple_excess_return_benchmark = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
                Excess_Return_Benchmark_module.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Benchmark)(
                db_info=db_info, annualized_simple_return_benchmark=annualized_simple_return_benchmark)
        # 第七步，计算7日年化收益率的市场超额收益率
        use_text = 'seven_day_annualized_simple_excess_return_market'
        seven_day_annualized_simple_excess_return_market = mydb_module.Try_Except2(use_dict=use_dict,
                                                                                   text=use_text)(
            Excess_Return_module.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market)(
            db_info=db_info)
        # 第八步，计算开放周期的指标
        use_text = 'open_period_index_benchmark'
        open_period_index_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Open_Period_Index_benchmark)(
            db_info=db_info,
            daily_growth_benchmark=daily_growth_benchmark,
            interpolate_net_value_benchmark=interpolate_net_value_benchmark,
            accumulated_return_benchmark=accumulated_return_benchmark,
            annualized_simple_return_benchmark=annualized_simple_return_benchmark,
            seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # open_period_index_benchmark = \
        #     Calculate_Open_Period_Index_benchmark(
        #         db_info=db_info,
        #         daily_growth_benchmark=daily_growth_benchmark,
        #         interpolate_net_value_benchmark=interpolate_net_value_benchmark,
        #         accumulated_return_benchmark=accumulated_return_benchmark,
        #         annualized_simple_return_benchmark=annualized_simple_return_benchmark,
        #         seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark,
        #         seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'daily_growth_benchmark': daily_growth_benchmark,
            'interpolate_net_value_benchmark': interpolate_net_value_benchmark,
            'accumulated_return_benchmark': accumulated_return_benchmark,
            'annualized_simple_return_benchmark': annualized_simple_return_benchmark,
            'seven_day_annualized_simple_excess_return_benchmark': seven_day_annualized_simple_excess_return_benchmark,
            'seven_day_annualized_simple_excess_return_market': seven_day_annualized_simple_excess_return_market,
            'open_period_index_benchmark': open_period_index_benchmark,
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
    file_name = '业绩比较基准开放周期指标计算错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '业绩比较基准调整1': '28f4a7e956da41dcb26664a24d3bd088',
            '业绩比较基准调整2': 'd90829eef92a4c78ac42ba248594bab5'
            # '业绩比较基准测算有误': 'c31bd66fc91b4640a520348e05b06946',
            # '计算有误的一般理财': '6b1bbdba423d49f0afc354c41e1e2467',
            # "You are trying to merge on object and datetime64[ns] columns for key \'period_start_date\'. If you wish to proceed you should use pd.concat": 'd536e87fd1c44f578acde756d1037c0f',
            # "You are trying to merge on object and datetime64[ns] columns for key \'period_start_date\'. If you wish to proceed you should use pd.concat2": '364b81ea81ab468f9b5ff37314017960',
            # "You are trying to merge on object and datetime64[ns] columns for key \'period_start_date\'. If you wish to proceed you should use pd.concat3": 'c26c7891fc934347abb08232c40367cf',
            # "You are trying to merge on object and datetime64[ns] columns for key \'period_start_date\'. If you wish to proceed you should use pd.concat4": 'fca3ff6547654efcb2d7c97390e5abd0',
            # "You are trying to merge on object and datetime64[ns] columns for key \'period_start_date\'. If you wish to proceed you should use pd.concat5": '314a2f2211784e62bdba227ba88950d5',
            # "You are trying to merge on object and datetime64[ns] columns for key 'period_start_date'":
            #     '01a360ade947420eaed8f12aaf236e25',
            # '开放式产品一般理财1': 'c23fd525229042969f92bf85dac1ce80',
            # '尝试读取空字符的一般理财1': '02ef02ad4bac4966a3da76e2768ed220',
            # '净值全部为空的一般理财': '002a08376cdc42388163c163e5fbc3ac',
            # '更新较慢并且有异常值': '8c6434ed23fb434ab5d16f81e1d70231',
            # '计算特别慢的一般理财1': 'odd3317e014a4e2690187728ce86e737',
            # 'index没有年份的一般理财': '0c3f825c75e64afea931708f8ca47f87',
            # 'index出现空值的理财1': '94fa72ac3a164fd0a50cadb7eed9ac69',
            # '出现重复index的理财1': '856bd581f97940dc98d5c337048704b4',
            # '出现净值更早的一般理财1': '10f9a34aba76497fa3310d995dca81c7',
            # '数值型和范围型': '02a18ad4873144eabd0a6ed848ee76f5',
            # '开放式单一利率型': '00372b3c24b14c0ebad33b0b1083b2cf',
            # '开放式债券指数型': '000e0987072d40dc886556784254f9b3',
            # '开放式股票指数型': '000a9e4bf7b849caa3324e3037ccfa49',

        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
