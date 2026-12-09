"""
创建日期：2024年7月8日 11点39分
创建人：崔彦达

本模块用于计算开放周期的相关指标，
主要包括：
1、收益率相关：累计收益率，年化单利收益率，年化复利收益率，固定费前累计收益率，固定费前年化单利收益率，固定费前年化复利收益率
2、风险相关：最大回撤，收益率波动率，收益率下行波动率，偏度、峰度
3、风险调整后收益相关：夏普比率，索提诺比率，卡玛比率
4、信息比率相关：beta值，詹森指数，跟踪误差，信息比率

模块包含函数解读：
1、Caluculate_Open_Period_Return(db_info, daily_growth: pd.Series, accumulated_net_ratio: pd.Series,
                                  open_date: pd.DataFrame, daily_sum_fixed_fee: pd.Series)
    计算开放周期的收益率相关指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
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
    :param open_date: pd.DataFrame, 列名为syqjrq和syjzrq，分别表示开始日期和结束日期
    :param daily_sum_fixed_fee: Series, 每日固定费用，列名为sum_fixed_fee
    :return: DataFrame，包含开放周期的收益率相关指标，列名为
            ['period_start_date', 'period_end_date', 'period_accumulated_return',
             'period_annualized_simple_return', 'period_annualized_compound_return']

2、 Calculate_Open_Period_Max_Drawdown(db_info, combined_net_value: pd.DataFrame,
                                       open_date: pd.DataFrame)
    计算开放周期的最大回撤
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param combined_net_value: DataFrame, 包含了单位净值、累计净值、万份收益、七日年化收益率、初始净值以及初始净值判断
                          dwjz    ljjz  wfsy  qrnhsyl  csjz  is_initial
            jz_date
            2021-04-01  1.0000  1.0000   NaN      NaN   1.0         1.0
            2021-04-07  1.0000  1.0000   NaN      NaN   NaN         NaN
            2021-04-14  1.0004  1.0004   NaN      NaN   NaN         NaN
            2021-04-21  1.0010  1.0010   NaN      NaN   NaN         NaN
            2021-04-28  1.0017  1.0017   NaN      NaN   NaN         NaN
    :param open_date: pd.DataFrame, 列名为syqjrq和syjzrq，分别表示开始日期和结束日期
    :return: DataFrame，包含开放周期的最大回撤相关指标，列名为
            ['period_start_date', 'period_end_date', 'period_max_drawdown']

3、 Calculate_Open_Period_Risk(db_info, open_date: pd.DataFrame,
                               seven_day_annualized_simple_return: pd.Series)
    计算开放周期的风险相关指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param open_date: pd.DataFrame, 列名为syqjrq和syjzrq，分别表示开始日期和结束日期
    :param seven_day_annualized_simple_return: Series, 近7日年化单利收益率，index是日期序列，和daily_growth一致
    :return: DataFrame，包含开放周期的风险相关指标，列名为
            ['period_start_date', 'period_end_date', 'period_volatility_seven_day_basis',
             'period_downward_volatility_seven_day_basis', 'period_skewness_seven_day_basis',
             'period_kurtosis_seven_day_basis']

4、 Calculate_Open_Period_Adjust_Return(db_info, open_date: pd.DataFrame,
                                        seven_day_annualized_simple_return: pd.Series,
                                        seven_day_annualized_simple_excess_return: pd.Series,
                                        period_max_drawdown: pd.DataFrame, period_risk: pd.DataFrame)
    计算开放周期的风险调整后收益相关指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param open_date: pd.DataFrame, 列名为syqjrq和syjzrq，分别表示开始日期和结束日期
    :param seven_day_annualized_simple_return: Series, 近7日年化单利收益率，index是日期序列，和daily_growth一致
    :param seven_day_annualized_simple_excess_return: Series, 七日年化收益率计算的超额收益率均值，列名为seven_day_annualized_simple_return
    :param period_max_drawdown: DataFrame，包含开放周期的最大回撤相关指标，列名为
            ['period_start_date', 'period_end_date', 'period_max_drawdown']
    :param period_risk: DataFrame，包含开放周期的风险相关指标，列名为
            ['period_start_date', 'period_end_date', 'period_volatility_seven_day_basis',
             'period_downward_volatility_seven_day_basis', 'period_skewness_seven_day_basis',
             'period_kurtosis_seven_day_basis']
    :return: DataFrame, 包含开放周期的风险调整后收益相关指标，列名为
            ['period_start_date', 'period_end_date', 'period_sharpe_seven_day_basis',
             'period_sortino_seven_day_basis', 'period_calmar_seven_day_basis']

5、 Calculate_Open_Period_Information_Ratio(db_info, open_date: pd.DataFrame,
                                            seven_day_annualized_simple_excess_return: pd.Series,
                                            seven_day_annualized_simple_excess_return_market: pd.Series)
    计算开放周期的信息比率相关指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param open_date: pd.DataFrame, 列名为syqjrq和syjzrq，分别表示开始日期和结束日期
    :param seven_day_annualized_simple_excess_return: Series, 近7日年化单利收益率，index是日期序列，和daily_growth一致
    :param seven_day_annualized_simple_excess_return_market: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :return: DataFrame, 包含开放周期的信息比率相关指标，列名为
            ['period_start_date', 'period_end_date', 'period_beta_seven_day_basis',
             'period_alpha_seven_day_basis', 'period_tracking_error_seven_day_basis',
             'period_information_ratio_seven_day_basis']

6、 Combine_Open_Period_Data(db_info, period_return: pd.DataFrame, period_max_drawdown: pd.DataFrame,
                             period_risk: pd.DataFrame, period_risk_adjust_return: pd.DataFrame,
                             period_information_ratio: pd.DataFrame)
    合并开放周期的相关指标数据
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param period_return: DataFrame，包含开放周期的收益率相关指标，列名为
            ['period_start_date', 'period_end_date', 'period_accumulated_return',
             'period_annualized_simple_return', 'period_annualized_compound_return']
    :param period_max_drawdown: DataFrame，包含开放周期的最大回撤相关指标，列名为
            ['period_start_date', 'period_end_date', 'period_max_drawdown']
    :param period_risk: DataFrame，包含开放周期的风险相关指标，列名为
            ['period_start_date', 'period_end_date', 'period_volatility_seven_day_basis',
             'period_downward_volatility_seven_day_basis', 'period_skewness_seven_day_basis',
             'period_kurtosis_seven_day_basis']
    :param period_risk_adjust_return: DataFrame, 包含开放周期的风险调整后收益相关指标，列名为
            ['period_start_date', 'period_end_date', 'period_sharpe_seven_day_basis',
             'period_sortino_seven_day_basis', 'period_calmar_seven_day_basis']
    :param period_information_ratio: DataFrame, 包含开放周期的信息比率相关指标，列名为
            ['period_start_date', 'period_end_date', 'period_beta_seven_day_basis',
             'period_alpha_seven_day_basis', 'period_tracking_error_seven_day_basis',
             'period_information_ratio_seven_day_basis']
    :return: DataFrame，包含开放周期的相关指标，
            包括：1、收益率相关：累计收益率，年化单利收益率，年化复利收益率，固定费前累计收益率，固定费前年化单利收益率，固定费前年化复利收益率
                  2、风险相关：最大回撤，收益率波动率，收益率下行波动率，偏度、峰度
                  3、风险调整后收益相关：夏普比率，索提诺比率，卡玛比率
                  4、信息比率相关：beta值，詹森指数，跟踪误差，信息比率

7、 Calculate_Open_Period_Index(db_info, combined_net_value: pd.DataFrame,
                                daily_growth: pd.Series, accumulated_net_ratio: pd.Series,
                                annualized_simple_return: pd.DataFrame,
                                seven_day_annualized_simple_excess_return: pd.Series,
                                seven_day_annualized_simple_excess_return_market: pd.Series,
                                daily_sum_fixed_fee: pd.Series)
    计算开放周期的相关指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param combined_net_value: DataFrame, 包含了单位净值、累计净值、万份收益、七日年化收益率、初始净值以及初始净值判断
                          dwjz    ljjz  wfsy  qrnhsyl  csjz  is_initial
            jz_date
            2021-04-01  1.0000  1.0000   NaN      NaN   1.0         1.0
            2021-04-07  1.0000  1.0000   NaN      NaN   NaN         NaN
            2021-04-14  1.0004  1.0004   NaN      NaN   NaN         NaN
            2021-04-21  1.0010  1.0010   NaN      NaN   NaN         NaN
            2021-04-28  1.0017  1.0017   NaN      NaN   NaN         NaN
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
    :param annualized_simple_return: DataFrame, 年化单利收益率
    :param seven_day_annualized_simple_excess_return: Series, 七日年化收益率计算的超额收益率均值，列名为seven_day_annualized_simple_return
    :param seven_day_annualized_simple_excess_return_market: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :param daily_sum_fixed_fee: Series, 每日固定费用，列名为sum_fixed_fee
    :return: DataFrame，包含开放周期的相关指标，
            包括：1、收益率相关：累计收益率，年化单利收益率，年化复利收益率，固定费前累计收益率，固定费前年化单利收益率，固定费前年化复利收益率
                  2、风险相关：最大回撤，收益率波动率，收益率下行波动率，偏度、峰度
                  3、风险调整后收益相关：夏普比率，索提诺比率，卡玛比率
                  4、信息比率相关：beta值，詹森指数，跟踪误差，信息比率

8、 Main_Mode(product_ids, savefile, savename)
    主程序函数，用于循环使用
    :param product_ids: dict, key值为检查原因，value值为product_id
    :param savefile: str, 错误信息保存的文件夹
    :param savename: str, 错误信息保存的文件名
    :return: dict->dict, 第一层key值为检查原因，第二层key值为存储的数据名称，第三层key值为存储的数据内容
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
# 导入合并净值模块
import Combined_Net_Value_module
# 导入插值净值和每日增长率模块
import Interpolate_Net_Value_Daily_Growth_module
# 导入累计净值与单位净值比例的模块
import Accumulated_Net_Ratio_module
# 导入累计收益率模块
import Accumulated_Return_module
# 导入年化单利收益率模块
import Annualized_Simple_Return_module
# 导入年化复利收益率模块
import Annualized_Compound_Return_module
# 导入固定费前累计收益率模块
import Before_Fixed_Fee_Accumulated_Return_module
# 导入夏普比率模块，用于提取波动率的最小值
from Sharpe_Seven_Day_Basis_module import min_volatility
# 导入索提诺比率模块，用于提取下行波动率的最小值
from Sortino_Seven_Day_Basis_module import min_downward_volatility
# 导入卡玛比率模块，用于提取最大回撤的最小值
from Calmar_Seven_Day_Basis_module import min_max_drawdown
# 导入超额收益率模块
import Excess_Return_module


def Calculate_Max_Drawdown_Calculator(cum_nav_arr: np.ndarray, unit_nav_arr: np.ndarray,
                                      dates_arr: np.ndarray) -> float:
    """
    根据数据，计算移动窗口或者固定扩展窗口的最大回撤
    注意，该算法只有用于日期连续的情况，不连续的情况无法使用numpy向量化计算，需要使用pandas的rolling和expanding计算
    :param cum_nav_arr: np.ndarray, 累计净值序列, 格式为float
    :param unit_nav_arr: np.ndarray, 单位净值序列, 格式为float
    :param dates_arr: np.ndarray, 日期序列, 格式为datetime64[ns]
    :return: tuple, 分别是最大回撤，最大回撤开始日期，最大回撤结束日期，最大回撤修复日期
    """
    # 然后将空值都替换为无穷大
    cum_nav_arr[np.isnan(cum_nav_arr)] = np.inf
    unit_nav_arr[np.isnan(unit_nav_arr)] = np.inf
    # 如果期间全部为空值
    if np.all(np.isinf(cum_nav_arr)) or np.all(np.isinf(unit_nav_arr)):
        # 直接反馈结果
        return 0
    # 计算窗口内的最大回撤
    # 这里是将数组倒序，然后找到累计最小值，再倒序回来
    # 首先获取倒序数据
    reverse = cum_nav_arr[::-1]
    # 找到累计最小值，然后在倒序回来，成为后面的最小值序列
    min_future = np.minimum.accumulate(reverse)[::-1]
    # 再把无穷大替换为nan
    min_future[np.isinf(min_future)] = np.nan
    # 计算回撤率
    drawdown = (cum_nav_arr - min_future) / unit_nav_arr
    # 要求最小值大于0，否则无效
    drawdown = np.clip(drawdown, a_min=0, a_max=None)
    # 如果没有数据
    if len(drawdown) == 0:
        # 直接反馈结果
        return 0, pd.NaT, pd.NaT, pd.NaT
    # 如果有数据
    else:
        # 找到最大回撤对应的开始序号
        max_dd_idx = np.nanargmax(drawdown)
        # 得到最后的最大回撤
        max_dd = drawdown[max_dd_idx]
        # 如果最大回撤为0,
        if max_dd == 0:
            return 0, pd.NaT, pd.NaT, pd.NaT
        # 得到最大回撤开始日期
        start_date = dates_arr[max_dd_idx]
        # 得到最大回撤对应的结束序号
        end_idx = np.nanargmin(drawdown[max_dd_idx:]) + max_dd_idx
        # 得到最大回撤结束日期
        end_date = dates_arr[end_idx] if end_idx < len(dates_arr) else pd.NaT
        # 增加一个判断，如果超过了日期序号范围
        if end_idx + 1 >= len(dates_arr):
            # 修复日期为空
            fix_date = pd.NaT
        # 如果没有超过
        else:
            # 设置后续比较的结果，将最低值之后的结果与之前结果对比，找到第一个大于初始值的位置
            # 并且这里不是后续不是极限值
            sub_cum_nav_arr = (cum_nav_arr[end_idx + 1:] >= cum_nav_arr[max_dd_idx]) \
                              & (~np.isinf(cum_nav_arr[end_idx + 1:]))
            # 如果有数据
            if np.any(sub_cum_nav_arr):
                # 找到第一个大于初始值的位置
                fix_idx = np.argmax(sub_cum_nav_arr) + end_idx + 1
                # 得到修复日期
                fix_date = dates_arr[fix_idx]
            # 如果没有数据
            else:
                # 修复日期为空
                fix_date = pd.NaT
        return max_dd, start_date, end_date, fix_date


def Calculate_Open_Period_Return(db_info: DataBase_Info_module.DataBaseInfo, num: int, period_end_date: pd.Timestamp,
                                 open_date: pd.DataFrame, daily_growth: pd.Series, accumulated_net_ratio: pd.Series,
                                 daily_sum_fixed_fee: pd.Series) -> dict[float]:
    """
    计算开放周期的收益率相关指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param num: int, 第几个开放周期，从0开始计数
    :param period_end_date: pd.Timestamp, 开放周期的结束日期
    :param open_date: pd.DataFrame, 列名为period_start_date和period_end_date，分别表示开始日期和结束日期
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
    :param open_date: pd.DataFrame, 列名为period_start_date和period_end_date，分别表示开始日期和结束日期
    :param daily_sum_fixed_fee: Series, 每日固定费用，列名为sum_fixed_fee
    :return: dict，key值为['period_accumulated_return', 'period_annualized_simple_return',
                           'period_annualized_compound_return', 'period_before_fixed_fee_accumulated_return',
                           'period_before_fixed_fee_annualized_simple_return', 'period_before_fixed_fee_annualized_compound_return']
    """
    # 初始化列名列表
    key_list = ['period_accumulated_return', 'period_annualized_simple_return', 'period_annualized_compound_return',
                'period_before_fixed_fee_accumulated_return', 'period_before_fixed_fee_annualized_simple_return',
                'period_before_fixed_fee_annualized_compound_return']
    # 设置空值结果
    result = {key: None for key in key_list}
    # 如果每日增长率为空
    if daily_growth is None or daily_growth.empty:
        return result
    # 如果每日增长率不为空
    else:
        # 判断是否为第一个投资周期
        is_first_period = pd.to_datetime(db_info.sub_product_start_date) \
                          == pd.to_datetime(open_date['period_start_date'].values[num])
        # 如果是第一个投资周期，并且是第一个成立的子产品
        if is_first_period and db_info.is_first_sub_product:
            # 使用的投资周期开始日期就是子产品的成立日期，也就是后面的每日增长率的开始日期
            use_period_start_date = pd.to_datetime(db_info.sub_product_start_date)
            # 设置累计净值与单位净值比例为1
            use_accmulated_net_ratio = 1
        # 如果不是第一个成立子产品的开放周期
        else:
            # 开始日期就是投资周期开始日期加一天，因为投资周期开始日期是净值确认日
            use_period_start_date = pd.to_datetime(open_date['period_start_date'].values[num]) \
                                    + datetime.timedelta(days=1)
            # 选取净值确认日的累计净值与单位净值比例
            use_confirm_date = pd.to_datetime(open_date['period_start_date'].values[num])
            # 新增份额首期等场景下，确认日可能不在净值日期区间内（早于/晚于），
            # 直接按标签取值会抛 KeyError，此处回退为区间端点值，净值为空时回退为1，避免整只产品开放期指标中断
            if accumulated_net_ratio is not None and not accumulated_net_ratio.empty \
                    and use_confirm_date in accumulated_net_ratio.index:
                use_accmulated_net_ratio = accumulated_net_ratio[use_confirm_date]
            elif accumulated_net_ratio is None or accumulated_net_ratio.empty:
                use_accmulated_net_ratio = 1
            elif use_confirm_date < accumulated_net_ratio.index.min():
                use_accmulated_net_ratio = accumulated_net_ratio.loc[accumulated_net_ratio.index.min()]
            else:
                use_accmulated_net_ratio = accumulated_net_ratio.loc[accumulated_net_ratio.index.max()]
        # 获取每日增长率的部分
        use_daily_growth = daily_growth.loc[use_period_start_date:period_end_date].astype('float').copy()
        # 如果数量为空
        if use_daily_growth.empty:
            # 直接反馈为空
            return result
        # 如果数量不为空
        else:
            # 获取相应的天数
            days = use_daily_growth.shape[0]
            """
            计算产品收益率
            """
            # 计算开放周期的累计收益率
            period_accumulated_return = ((1 + use_daily_growth).prod() - 1) * use_accmulated_net_ratio
            # 计算开放周期的年化单利收益率
            period_annualized_simple_return = period_accumulated_return * 365 / days
            # 计算开放周期的年化复利收益率
            period_annualized_compound_return = (1 + period_accumulated_return) ** (365 / days) - 1
            """
            计算固定费前收益率
            """
            # 获取固定费前的数据
            use_daily_sum_fixed_fee = \
                daily_sum_fixed_fee.loc[use_period_start_date:period_end_date].astype('float').copy()
            # 如果固定费率为空
            if use_daily_sum_fixed_fee.empty:
                # 设置固定费前收益率的相关结果为空
                period_before_fixed_fee_accumulated_return = None
                period_before_fixed_fee_annualized_simple_return = None
                period_before_fixed_fee_annualized_compound_return = None
            # 如果固定费率不为空
            else:
                # 得到固定费前累计收益率，固定费前的求和得到需要加回来的费率合计，因为费率都是单利计息的，就直接求和
                period_before_fixed_fee_accumulated_return = period_accumulated_return.astype('float') \
                                                             + use_daily_sum_fixed_fee.sum().astype('float')
                # 得到固定费前年化单利收益率
                period_before_fixed_fee_annualized_simple_return = period_before_fixed_fee_accumulated_return * 365 / days
                # 得到固定费前年化复利收益率
                period_before_fixed_fee_annualized_compound_return = \
                    (1 + period_before_fixed_fee_accumulated_return) ** (365 / days) - 1
            # 设置最后的结果
            result = {'period_accumulated_return': period_accumulated_return,
                      'period_annualized_simple_return': period_annualized_simple_return,
                      'period_annualized_compound_return': period_annualized_compound_return,
                      'period_before_fixed_fee_accumulated_return': period_before_fixed_fee_accumulated_return,
                      'period_before_fixed_fee_annualized_simple_return': period_before_fixed_fee_annualized_simple_return,
                      'period_before_fixed_fee_annualized_compound_return': period_before_fixed_fee_annualized_compound_return}
            return result


def Calculate_Open_Period_Max_Drawdown(db_info: DataBase_Info_module.DataBaseInfo, num: int,
                                       period_end_date: pd.Timestamp, open_date: pd.DataFrame,
                                       interpolate_net_value: pd.DataFrame, combined_net_value: pd.DataFrame) -> float:
    """
    计算开放周期的最大回撤
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param num: int, 第几个开放周期，从0开始计数
    :param period_end_date: pd.Timestamp, 开放周期的结束日期
    :param interpolate_net_value: pd.DataFrame, 插值净值，包含了单位净值和累计净值的插值结果
                        interpolate_net_value  interpolate_accumulated_net_value
            2020-09-09                 1.0000                             1.0000
            2020-09-10                 1.0001                             1.0001
            2020-09-11                 1.0001                             1.0001
            2020-09-12                 1.0002                             1.0002
            2020-09-13                 1.0003                             1.0003
    :param combined_net_value: DataFrame, 包含了单位净值、累计净值、万份收益、七日年化收益率、初始净值以及初始净值判断
                          dwjz    ljjz  wfsy  qrnhsyl  csjz  is_initial
            jz_date
            2021-04-01  1.0000  1.0000   NaN      NaN   1.0         1.0
            2021-04-07  1.0000  1.0000   NaN      NaN   NaN         NaN
            2021-04-14  1.0004  1.0004   NaN      NaN   NaN         NaN
            2021-04-21  1.0010  1.0010   NaN      NaN   NaN         NaN
            2021-04-28  1.0017  1.0017   NaN      NaN   NaN         NaN
    :param open_date: pd.DataFrame, 列名为syqjrq和syjzrq，分别表示开始日期和结束日期
    :return: tuple, 最大回撤，最大回撤开始日期，最大回撤结束日期，最大回撤修复日期
    """
    # 如果是现金管理类产品
    if db_info.investment_type == '现金管理类':
        # 如果插值后的净值为空
        if interpolate_net_value is None or interpolate_net_value.empty:
            # 则直接返回空值
            return None, pd.NaT, pd.NaT, pd.NaT
        # 否则，使用插值后的净值数据
        else:
            # 选取需要的数据
            use_data = interpolate_net_value.copy()
            # 修改列名
            use_data.rename(columns={'interpolate_net_value': 'net_worth',
                                     'interpolate_accumulated_net_value': 'accumulated_net'}, inplace=True)
    # 如果是其他产品
    else:
        # 如果净值数据为空
        if combined_net_value is None or combined_net_value.empty:
            # 则直接返回空值
            return None, pd.NaT, pd.NaT, pd.NaT
        # 否则，使用原始净值数据
        else:
            # 选取需要的数据
            use_data = combined_net_value[['net_worth', 'accumulated_net']].copy()
    # 判断是否为第一个投资周期
    is_first_period = pd.to_datetime(db_info.sub_product_start_date) \
                      == pd.to_datetime(open_date['period_start_date'].values[num])
    # 如果是第一个投资周期，并且是第一个成立的子产品
    if is_first_period and db_info.is_first_sub_product:
        # 使用的投资周期开始日期就是子产品的成立日期减一天，因为首次成立的产品成立日需要往前减一天
        use_period_start_date = pd.to_datetime(db_info.sub_product_start_date) + datetime.timedelta(days=-1)
    # 如果不是第一个成立子产品的开放周期
    else:
        # 开始日期就是投资周期的起始日（即净值确认日）
        use_period_start_date = pd.to_datetime(open_date['period_start_date'].values[num])
    # 判断选取数据的范围
    period_use_data = use_data.loc[use_period_start_date:period_end_date].copy()
    # 如果合并净值为空
    if period_use_data.empty:
        return None, pd.NaT, pd.NaT, pd.NaT
    # 如果合并净值不为空
    else:
        # 计算最大回撤结果
        max_drawdown, start_date, end_date, fix_date = Calculate_Max_Drawdown_Calculator(
            cum_nav_arr=period_use_data['accumulated_net'].values, unit_nav_arr=period_use_data['net_worth'].values,
            dates_arr=period_use_data.index.values)
        return max_drawdown, start_date, end_date, fix_date


def Calculate_Open_Period_Risk(db_info: DataBase_Info_module.DataBaseInfo, num: int, period_end_date: pd.Timestamp,
                               open_date: pd.DataFrame, seven_day_annualized_simple_return: pd.Series,
                               seven_day_annualized_simple_excess_return: pd.Series) -> dict[float]:
    """
    计算开放周期的风险相关指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param num: int, 第几个开放周期，从0开始计数
    :param period_end_date: pd.Timestamp, 开放周期的结束日期
    :param open_date: pd.DataFrame, 列名为syqjrq和syjzrq，分别表示开始日期和结束日期
    :param seven_day_annualized_simple_return: Series, 近7日年化单利收益率，index是日期序列，和daily_growth一致
    :param seven_day_annualized_simple_excess_return: Series, 七日年化收益率计算的超额收益率均值，列名为seven_day_annualized_simple_return
    :return: dict, 投资周期的风险相关指标，key值为
            ['period_volatility_seven_day_basis', 'period_downward_volatility_seven_day_basis',
             'period_skewness_seven_day_basis', 'period_kurtosis_seven_day_basis']
    """
    # 设置列名列表
    columns_list = ['period_volatility_seven_day_basis', 'period_downward_volatility_seven_day_basis',
                    'period_skewness_seven_day_basis', 'period_kurtosis_seven_day_basis']
    # 如果近7日年化单利收益率为空
    if seven_day_annualized_simple_return is None or seven_day_annualized_simple_return.empty:
        return {key: None for key in columns_list}
    # 如果近7日年化单利收益率不为空
    else:
        # 判断是否为第一个投资周期
        is_first_period = pd.to_datetime(db_info.sub_product_start_date) \
                          == pd.to_datetime(open_date['period_start_date'].values[num])
        # 如果是第一个投资周期，并且是第一个成立的子产品
        if is_first_period and db_info.is_first_sub_product:
            # 使用的投资周期开始日期就是子产品的成立日期，也就是后面的每日增长率的开始日期
            # 所以这里需要增加6天，因为收益率是按7日计算的，而这里是净值确认日期，所以需要加上6天
            use_period_start_date = pd.to_datetime(db_info.sub_product_start_date) + datetime.timedelta(days=6)
        # 如果不是
        else:
            # 开始日期就是投资周开始日期加七天，因为投资周期开始日期是净值确认日
            # 所以这里需要增加7天，因为收益率是按7日计算的，而这里是净值确认日期，所以需要加上7天
            use_period_start_date = \
                pd.to_datetime(open_date['period_start_date'].values[num]) + datetime.timedelta(days=7)
        # 找到近7日年化单利收益率在投资周期内的范围
        use_seven_day_annualized_simple_return = \
            seven_day_annualized_simple_return.loc[use_period_start_date:period_end_date].copy()
        # 如果近7日年化单利收益率为空
        if use_seven_day_annualized_simple_return.empty:
            return {key: None for key in columns_list}
        # 如果不为空
        else:
            """
            计算波动率、偏度、峰度
            """
            # 计算开放周期的收益率波动率
            period_volatility_seven_day_basis = float(use_seven_day_annualized_simple_return.std())
            # 计算开放周期的收益率偏度
            period_skewness_seven_day_basis = use_seven_day_annualized_simple_return.skew()
            # 计算开放周期的收益率峰度
            period_kurtosis_seven_day_basis = use_seven_day_annualized_simple_return.kurt()
            """
            计算下行波动率
            """
            # 首先判断是否有超额收益率，然后才能继续
            if not seven_day_annualized_simple_excess_return is None or seven_day_annualized_simple_excess_return.empty:
                # 获取开放周期的近7日年化单利超额收益率
                period_seven_day_annualized_simple_excess_return = \
                    seven_day_annualized_simple_excess_return.loc[use_period_start_date:period_end_date].copy()
                # 如果为空或者只有一个值，则跳过，设置为空值
                if period_seven_day_annualized_simple_excess_return.empty or len(
                        period_seven_day_annualized_simple_excess_return) == 1:
                    # 则设置为None
                    period_downward_volatility_seven_day_basis = None
                # 如果不为空
                else:
                    # 设置上限为0
                    period_seven_day_annualized_simple_excess_return.clip(lower=None, upper=0, inplace=True)
                    # 然后计算投资周期调整后的7日年化单利超额收益率的平方和均值
                    period_seven_day_annualized_simple_excess_return_square_mean = (
                            period_seven_day_annualized_simple_excess_return ** 2).mean()
                    # 计算开放周期的下行波动率，即超额收益率的平方根
                    period_downward_volatility_seven_day_basis = period_seven_day_annualized_simple_excess_return_square_mean ** 0.5
            # 如果没有
            else:
                # 设置结果为空值
                period_downward_volatility_seven_day_basis = None
            # 返回结果
            result = {'period_volatility_seven_day_basis': period_volatility_seven_day_basis,
                      'period_downward_volatility_seven_day_basis': period_downward_volatility_seven_day_basis,
                      'period_skewness_seven_day_basis': period_skewness_seven_day_basis,
                      'period_kurtosis_seven_day_basis': period_kurtosis_seven_day_basis}
            return result


def Calculate_Open_Period_Risk_Adjust_Return(db_info: DataBase_Info_module.DataBaseInfo, num: int,
                                             period_end_date: pd.Timestamp, open_date: pd.DataFrame,
                                             seven_day_annualized_simple_return: pd.Series,
                                             seven_day_annualized_simple_excess_return: pd.Series,
                                             period_max_drawdown: float, period_risk: dict[float]) -> dict[float]:
    """
    计算开放周期的风险调整后收益相关指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param num: int, 第几个开放周期，从0开始计数
    :param period_end_date: pd.Timestamp, 开放周期的结束日期
    :param open_date: pd.DataFrame, 列名为syqjrq和syjzrq，分别表示开始日期和结束日期
    :param seven_day_annualized_simple_return: Series, 近7日年化单利收益率，index是日期序列，和daily_growth一致
    :param seven_day_annualized_simple_excess_return: Series, 七日年化收益率计算的超额收益率均值，列名为seven_day_annualized_simple_return
    :param period_max_drawdown: float, 开放周期的最大回撤
    :param period_risk: dict, 投资周期的风险相关指标，key值为
            ['period_volatility_seven_day_basis', 'period_downward_volatility_seven_day_basis',
             'period_skewness_seven_day_basis', 'period_kurtosis_seven_day_basis']
    :return: dict, key值为['period_sharpe_seven_day_basis', 'period_sortino_seven_day_basis', 'period_calmar_seven_day_basis']
    """
    # 初始化列名列表
    columns_list = ['period_sharpe_seven_day_basis', 'period_sortino_seven_day_basis', 'period_calmar_seven_day_basis']
    # 如果7日年化单利超额收益率为空
    if seven_day_annualized_simple_excess_return is None or seven_day_annualized_simple_excess_return.empty:
        return {key: None for key in columns_list}
    # 如果7日年化单利超额收益率不为空
    else:
        # 判断是否为第一个投资周期
        is_first_period = pd.to_datetime(db_info.sub_product_start_date) \
                          == pd.to_datetime(open_date['period_start_date'].values[num])
        # 如果是第一个投资周期，并且是第一个成立的子产品
        if is_first_period and db_info.is_first_sub_product:
            # 使用的投资周期开始日期就是子产品的成立日期，也就是后面的每日增长率的开始日期
            # 所以这里需要增加6天，因为收益率是按7日计算的，而这里是净值确认日期，所以需要加上6天
            use_period_start_date = pd.to_datetime(db_info.sub_product_start_date) + datetime.timedelta(days=6)
        # 如果不是第一个开放周期，或者第一个成立的子产品
        else:
            # 开始日期就是投资周开始日期加七天，因为投资周期开始日期是净值确认日
            # 所以这里需要增加7天，因为收益率是按7日计算的，而这里是净值确认日期，所以需要加上7天
            use_period_start_date = \
                pd.to_datetime(open_date['period_start_date'].values[num]) + datetime.timedelta(days=7)
        # 找到近7日年化单利收益率在投资周期内的范围
        period_seven_day_annualized_simple_return = \
            seven_day_annualized_simple_return.loc[use_period_start_date:period_end_date].copy()
        # 如果近7日年化单利收益率为空
        if period_seven_day_annualized_simple_return.empty:
            return {key: None for key in columns_list}
        # 如果不为空
        else:
            # 获取开放周期的近7日年化单利超额收益率
            period_seven_day_annualized_simple_excess_return = \
                seven_day_annualized_simple_excess_return.loc[use_period_start_date:period_end_date].copy()
            # 如果结果不为空
            if not period_seven_day_annualized_simple_excess_return.empty:
                """
                计算夏普比率
                """
                # 尝试获取对应周期的风险指标
                try:
                    # 获取波动率数据
                    period_volatility_sven_day_basis = period_risk['period_volatility_seven_day_basis']
                    # 选取较大的波动率
                    use_volatility = max(period_volatility_sven_day_basis, min_volatility)
                    # 得到投资周期夏普比率
                    period_sharpe_seven_day_basis = period_seven_day_annualized_simple_excess_return.mean() / use_volatility
                except Exception as e:
                    # 那么夏普比率就是空
                    period_sharpe_seven_day_basis = None
                """
                计算索提诺比率
                """
                # 尝试获取对应周期的风险指标
                try:
                    # 获取下行波动率数据
                    period_downward_volatility_seven_day_basis = period_risk[
                        'period_downward_volatility_seven_day_basis']
                    # 选取较大的下行波动率
                    use_downward_volatility = max(period_downward_volatility_seven_day_basis, min_downward_volatility)
                    # 得到投资周期夏普比率
                    period_sortino_seven_day_basis = period_seven_day_annualized_simple_excess_return.mean() / use_downward_volatility
                except Exception as e:
                    # 那么夏普比率就是空
                    period_sortino_seven_day_basis = None
            # 如果没有数据
            else:
                # 设置投资周期的夏普比率和索提诺比率为空值
                period_sharpe_seven_day_basis = None
                period_sortino_seven_day_basis = None
            """
            计算卡玛比率
            """
            # 尝试获取对应周期的最大回撤数据
            try:
                # 选取较大的最大回撤
                use_max_drawdown = max(period_max_drawdown, min_max_drawdown)
                # 计算卡玛比率
                period_calmar_seven_day_basis = period_seven_day_annualized_simple_return.mean() / use_max_drawdown
            except Exception as e:
                # 那么卡玛比率就是空
                period_calmar_seven_day_basis = None
            # 返回结果
            result = {'period_sharpe_seven_day_basis': period_sharpe_seven_day_basis,
                      'period_sortino_seven_day_basis': period_sortino_seven_day_basis,
                      'period_calmar_seven_day_basis': period_calmar_seven_day_basis}
            return result


def Calculate_Open_Period_Information_Ratio(db_info: DataBase_Info_module.DataBaseInfo, num: int,
                                            period_end_date: pd.Timestamp, open_date: pd.DataFrame,
                                            seven_day_annualized_simple_excess_return: pd.Series,
                                            seven_day_annualized_simple_excess_return_market: pd.Series) -> dict[float]:
    """
    计算开放周期的信息比率相关指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param num: int, 第几个开放周期，从0开始计数
    :param period_end_date: pd.Timestamp, 开放周期的结束日期
    :param open_date: pd.DataFrame, 列名为syqjrq和syjzrq，分别表示开始日期和结束日期
    :param seven_day_annualized_simple_excess_return: Series, 近7日年化单利收益率，index是日期序列，和daily_growth一致
    :param seven_day_annualized_simple_excess_return_market: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :return: dict, key值为['period_beta_seven_day_basis', 'period_alpha_seven_day_basis',
                           'period_tracking_error_seven_day_basis', 'period_information_ratio_seven_day_basis']
    """
    # 初始化列名列表
    columns_list = ['period_beta_seven_day_basis', 'period_alpha_seven_day_basis',
                    'period_tracking_error_seven_day_basis', 'period_information_ratio_seven_day_basis']
    # 判断7日年化单利收益率、市场7日年化单利超额收益率是否为空
    seven_day_annualized_simple_excess_return_empty = seven_day_annualized_simple_excess_return is None or seven_day_annualized_simple_excess_return.empty
    seven_day_annualized_simple_excess_return_market_empty = seven_day_annualized_simple_excess_return_market is None or seven_day_annualized_simple_excess_return_market.empty
    # 如果7日年化单利收益率、市场7日年化单利超额收益率为空
    if seven_day_annualized_simple_excess_return is None or seven_day_annualized_simple_excess_return.empty \
            or seven_day_annualized_simple_excess_return_market is None or seven_day_annualized_simple_excess_return_market.empty:
        return {key: None for key in columns_list}
    # 如果7日年化单利收益率、市场7日年化单利超额收益率不为空
    else:
        # 判断是否为第一个投资周期
        is_first_period = pd.to_datetime(db_info.sub_product_start_date) \
                          == pd.to_datetime(open_date['period_start_date'].values[num])
        # 如果是第一个投资周期，并且是第一个成立的子产品
        if is_first_period and db_info.is_first_sub_product:
            # 使用的投资周期开始日期就是子产品的成立日期，也就是后面的每日增长率的开始日期
            # 所以这里需要增加6天，因为收益率是按7日计算的，而这里是净值确认日期，所以需要加上6天
            use_period_start_date = pd.to_datetime(db_info.sub_product_start_date) + datetime.timedelta(days=6)
        # 如果不是第一个开放周期，或者第一个成立的子产品
        else:
            # 开始日期就是投资周开始日期加七天，因为投资周期开始日期是净值确认日
            # 所以这里需要增加7天，因为收益率是按7日计算的，而这里是净值确认日期，所以需要加上7天
            use_period_start_date = \
                pd.to_datetime(open_date['period_start_date'].values[num]) + datetime.timedelta(days=7)
        # 找到近7日年化超额单利收益率在投资周期内的范围，产品和市场的都计算
        period_return = seven_day_annualized_simple_excess_return.loc[use_period_start_date:period_end_date].copy()
        period_return_market = seven_day_annualized_simple_excess_return_market.loc[
                               use_period_start_date:period_end_date].copy()
        # 如果近7日年化单利收益率为空
        if period_return.empty or period_return_market.empty:
            return {key: None for key in columns_list}
        # 如果不为空
        else:
            # 计算beta
            period_beta_seven_day_basis = period_return.cov(period_return_market) / period_return_market.var()
            # 计算alpha
            period_alpha_seven_day_basis = period_return.mean() - \
                                           period_beta_seven_day_basis * period_return_market.mean()
            # 计算tracking_error
            period_tracking_error_seven_day_basis = \
                (period_return - period_beta_seven_day_basis * period_return_market).std()
            # 如果跟踪误差为0
            if period_tracking_error_seven_day_basis == 0:
                # 那么信息比率为空值
                period_information_ratio_seven_day_basis = None
            else:
                # 计算信息比率
                period_information_ratio_seven_day_basis = period_alpha_seven_day_basis / period_tracking_error_seven_day_basis
            # 返回结果
            result = {'period_beta_seven_day_basis': period_beta_seven_day_basis,
                      'period_alpha_seven_day_basis': period_alpha_seven_day_basis,
                      'period_tracking_error_seven_day_basis': period_tracking_error_seven_day_basis,
                      'period_information_ratio_seven_day_basis': period_information_ratio_seven_day_basis}
            return result


def Calculate_Open_Period_Index(db_info: DataBase_Info_module.DataBaseInfo, combined_net_value: pd.DataFrame,
                                interpolate_net_value: pd.DataFrame, daily_growth: pd.Series,
                                accumulated_net_ratio: pd.Series, annualized_simple_return: pd.DataFrame,
                                seven_day_annualized_excess_return: pd.Series,
                                seven_day_annualized_simple_excess_return_market: pd.Series,
                                daily_sum_fixed_fee: pd.Series) -> pd.DataFrame:
    """
    计算开放周期的相关指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param combined_net_value: DataFrame, 包含了单位净值、累计净值、万份收益、七日年化收益率、初始净值以及初始净值判断
                          dwjz    ljjz  wfsy  qrnhsyl  csjz  is_initial
            jz_date
            2021-04-01  1.0000  1.0000   NaN      NaN   1.0         1.0
            2021-04-07  1.0000  1.0000   NaN      NaN   NaN         NaN
            2021-04-14  1.0004  1.0004   NaN      NaN   NaN         NaN
            2021-04-21  1.0010  1.0010   NaN      NaN   NaN         NaN
            2021-04-28  1.0017  1.0017   NaN      NaN   NaN         NaN
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param interpolate_net_value: pd.DataFrame, 插值净值，包含了单位净值和累计净值的插值结果
                        interpolate_net_value  interpolate_accumulated_net_value
            2020-09-09                 1.0000                             1.0000
            2020-09-10                 1.0001                             1.0001
            2020-09-11                 1.0001                             1.0001
            2020-09-12                 1.0002                             1.0002
            2020-09-13                 1.0003                             1.0003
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
    :param annualized_simple_return: DataFrame, 年化单利收益率
    :param seven_day_annualized_excess_return: Series, 七日年化收益率计算的超额收益率均值，列名为seven_day_annualized_simple_return
    :param seven_day_annualized_simple_excess_return_market: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :param daily_sum_fixed_fee: Series, 每日固定费用，列名为sum_fixed_fee
    :return: DataFrame，包含开放周期的相关指标，
            包括：1、收益率相关：累计收益率，年化单利收益率，年化复利收益率
                  2、最大回撤相关：最大回撤，最大回撤开始日期， 最大回撤结束日期，最大回撤修复日期，
                  3、风险相关：收益率波动率，收益率下行波动率，偏度、峰度
                  4、风险调整后收益相关：夏普比率，索提诺比率，卡玛比率
                  5、信息比率相关：beta值，詹森指数，跟踪误差，信息比率
    """
    # 初始化列名列表
    columns_list = ['period_start_date', 'period_end_date',
                    'period_accumulated_return', 'period_annualized_simple_return', 'period_annualized_compound_return',
                    'period_before_fixed_fee_accumulated_return',
                    'period_before_fixed_fee_annualized_simple_return',
                    'period_before_fixed_fee_annualized_compound_return',
                    'period_max_drawdown', 'period_max_drawdown_start_date', 'period_max_drawdown_end_date',
                    'period_max_drawdown_fix_date', 'period_volatility_seven_day_basis',
                    'period_downward_volatility_seven_day_basis', 'period_skewness_seven_day_basis',
                    'period_kurtosis_seven_day_basis',
                    'period_sharpe_seven_day_basis', 'period_sortino_seven_day_basis',
                    'period_calmar_seven_day_basis',
                    'period_beta_seven_day_basis', 'period_alpha_seven_day_basis',
                    'period_tracking_error_seven_day_basis', 'period_information_ratio_seven_day_basis']
    # 获取开放周期的数据
    open_date = db_info.Get_Product_Open_Data()
    # 如果开放周期为空，则直接返回空结果
    if open_date is None or open_date.empty:
        return mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 按照开始日期顺序排序
    open_date.sort_values(by='period_start_date', inplace=True)
    # 设置结果列表
    result_list = []
    # 开始循环投资周期
    for i in range(len(open_date)):
        # 得到开始日期和结束日期
        period_start_date = pd.to_datetime(open_date['period_start_date'].values[i])
        period_end_date = pd.to_datetime(open_date['period_end_date'].values[i])
        """
        第一步，看是否可以计算由每日增长率计算的收益率
        """
        # 得到对应的字典结果
        # dict，key值为['period_accumulated_return', 'period_annualized_simple_return',
        #               'period_annualized_compound_return', 'period_before_fixed_fee_accumulated_return',
        #               'period_before_fixed_fee_annualized_simple_return', 'period_before_fixed_fee_annualized_compound_return']
        period_return = Calculate_Open_Period_Return(
            db_info=db_info, num=i, period_end_date=period_end_date, open_date=open_date, daily_growth=daily_growth,
            accumulated_net_ratio=accumulated_net_ratio, daily_sum_fixed_fee=daily_sum_fixed_fee)
        """
        第二步，看是否可以计算由合并净值最大回撤
        """
        # 得到对应的最大回撤结果，结果就是直接的最大回撤数值，最小为0
        period_max_drawdown, period_max_drawdown_start_date, period_max_drawdown_end_date, \
            period_max_drawdown_fix_date = Calculate_Open_Period_Max_Drawdown(
            db_info=db_info, num=i, period_end_date=period_end_date, interpolate_net_value=interpolate_net_value,
            combined_net_value=combined_net_value, open_date=open_date)
        """
        第三步，看是否可以计算由7日年化单利收益率的风险相关指标
        """
        # 如果年化单利收益率为空
        if annualized_simple_return is None or annualized_simple_return.empty:
            # 则直接返回空结果
            period_risk = {key: None for key in columns_list[8:16]}
            period_risk_adjust_return = {key: None for key in columns_list[13:19]}
            period_information_ratio = {key: None for key in columns_list[19:]}
        # 如果不为空
        else:
            # 得到7日年化单利收益率的结果
            seven_day_annualized_simple_return = annualized_simple_return[
                'seven_day_annualized_simple_return'].copy()
            # 如果这个结果为空
            if seven_day_annualized_simple_return is None or seven_day_annualized_simple_return.empty:
                # 则直接返回空结果
                period_risk = {key: None for key in columns_list[8:13]}
                period_risk_adjust_return = {key: None for key in columns_list[13:16]}
                period_information_ratio = {key: None for key in columns_list[16:]}
            # 如果不为空
            else:
                """
                第三步-1，计算7日年化单利收益率的风险相关指标，如收益率波动率、收益率下行波动率、偏度、峰度
                """
                # 得到对应的风险相关指标结果
                # dict, 投资周期的风险相关指标，key值为
                # ['period_volatility_seven_day_basis', 'period_downward_volatility_seven_day_basis',
                #  'period_skewness_seven_day_basis', 'period_kurtosis_seven_day_basis']
                period_risk = Calculate_Open_Period_Risk(
                    db_info=db_info, num=i, period_end_date=period_end_date, open_date=open_date,
                    seven_day_annualized_simple_return=seven_day_annualized_simple_return,
                    seven_day_annualized_simple_excess_return=seven_day_annualized_excess_return)
                """
                第三步-2，计算7日年化单利收益率的风险调整后收益相关指标，如夏普比率、索提诺比率、卡玛比率
                """
                # 得到对应的风险相关指标结果
                # dict, 投资周期的风险调整后收益相关指标，key值为
                # ['period_sharpe_seven_day_basis', 'period_sortino_seven_day_basis', 'period_calmar_seven_day_basis']
                period_risk_adjust_return = Calculate_Open_Period_Risk_Adjust_Return(
                    db_info=db_info, num=i, period_end_date=period_end_date, open_date=open_date,
                    seven_day_annualized_simple_return=seven_day_annualized_simple_return,
                    seven_day_annualized_simple_excess_return=seven_day_annualized_excess_return,
                    period_max_drawdown=period_max_drawdown, period_risk=period_risk)
                """
                第三步-3，计算7日年化单利收益率的信息比率相关指标，如beta、詹森指数、跟踪误差、信息比率
                """
                # 得到对应的信息比率指标结果
                # dict, 投资周期的信息比率相关指标，key值为
                # ['period_beta_seven_day_basis', 'period_alpha_seven_day_basis',
                #  'period_tracking_error_seven_day_basis', 'period_information_ratio_seven_day_basis']
                period_information_ratio = Calculate_Open_Period_Information_Ratio(
                    db_info=db_info, num=i, period_end_date=period_end_date, open_date=open_date,
                    seven_day_annualized_simple_excess_return=seven_day_annualized_excess_return,
                    seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 添加数据
        result_list.append(pd.Series(data={
            'period_start_date': period_start_date,
            'period_end_date': period_end_date,
            'period_accumulated_return': period_return['period_accumulated_return'],
            'period_annualized_simple_return': period_return['period_annualized_simple_return'],
            'period_annualized_compound_return': period_return['period_annualized_compound_return'],
            'period_before_fixed_fee_accumulated_return': period_return[
                'period_before_fixed_fee_accumulated_return'],
            'period_before_fixed_fee_annualized_simple_return': period_return[
                'period_before_fixed_fee_annualized_simple_return'],
            'period_before_fixed_fee_annualized_compound_return': period_return[
                'period_before_fixed_fee_annualized_compound_return'],
            'period_max_drawdown': period_max_drawdown,
            'period_max_drawdown_start_date': period_max_drawdown_start_date,
            'period_max_drawdown_end_date': period_max_drawdown_end_date,
            'period_max_drawdown_fix_date': period_max_drawdown_fix_date,
            'period_volatility_seven_day_basis': period_risk['period_volatility_seven_day_basis'],
            'period_downward_volatility_seven_day_basis': period_risk['period_downward_volatility_seven_day_basis'],
            'period_skewness_seven_day_basis': period_risk['period_skewness_seven_day_basis'],
            'period_kurtosis_seven_day_basis': period_risk['period_kurtosis_seven_day_basis'],
            'period_sharpe_seven_day_basis': period_risk_adjust_return['period_sharpe_seven_day_basis'],
            'period_sortino_seven_day_basis': period_risk_adjust_return['period_sortino_seven_day_basis'],
            'period_calmar_seven_day_basis': period_risk_adjust_return['period_calmar_seven_day_basis'],
            'period_beta_seven_day_basis': period_information_ratio['period_beta_seven_day_basis'],
            'period_alpha_seven_day_basis': period_information_ratio['period_alpha_seven_day_basis'],
            'period_tracking_error_seven_day_basis': period_information_ratio[
                'period_tracking_error_seven_day_basis'],
            'period_information_ratio_seven_day_basis': period_information_ratio[
                'period_information_ratio_seven_day_basis']}))
    # 如果结果列表不为空
    if len(result_list) > 0:
        # 则将结果列表转为DataFrame
        result = pd.concat(result_list, axis=1)
        # 将所有的日期控制调整为nan
        result.replace(pd.NaT, np.nan, inplace=True)
        # 去掉空值
        # result.dropna(how='all', inplace=True)
        result = result.T
        # 将指标列统一转为数值型：
        # 当产品只有一个开放期、且该期指标全为空时（例如子份额没有净值数据），
        # pandas 会把整行推断成日期型，导致下游 astype('float') 报
        # TypeError: Cannot cast DatetimeArray to dtype float64，进而让开放期指标表缺列
        use_date_columns = ['period_start_date', 'period_end_date',
                            'period_max_drawdown_start_date', 'period_max_drawdown_end_date',
                            'period_max_drawdown_fix_date']
        for use_column in result.columns:
            # 日期列不做处理
            if use_column in use_date_columns:
                continue
            # 被推断成日期型的指标列一定是空值，直接置为数值型的空值
            if pd.api.types.is_datetime64_any_dtype(result[use_column]):
                result[use_column] = pd.Series(np.nan, index=result.index, dtype='float')
            else:
                result[use_column] = pd.to_numeric(result[use_column], errors='coerce')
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
        # 第二步，获取合并后的净值数据
        use_text = 'combined_net_value'
        combined_net_value = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Combined_Net_Value_module.Get_Combined_Value)(db_info=db_info)
        # 第三步，获取插值净值和每日增长率
        use_text = 'interpolate_net_value\ndaily_growth'
        interpolate_net_value, daily_growth = mydb_module.Try_Except2(use_dict=use_dict,
            text=use_text)(Interpolate_Net_Value_Daily_Growth_module.Calculate_Interpolate_Net_Value_Daily_Growth)(
            db_info=db_info, combined_net_value=combined_net_value)
        # 第四步，计算累计净值除以单位净值的比例
        use_text = 'accmulated_net_ratio'
        accumulated_net_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Net_Ratio_module.Calculate_Accumulate_Net_Ratio)(
            db_info=db_info, interpolate_net_value=interpolate_net_value)
        # 第五步，计算累计收益率
        use_text = 'accumulated_return'
        accumulated_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Return_module.Calculate_Accumulated_Return)(
            daily_growth=daily_growth, accumulated_net_ratio=accumulated_net_ratio)
        # 第六步，计算年化单利收益率
        use_text = 'annualized_simple_return'
        annualized_simple_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Annualized_Simple_Return_module.Calculate_Annualized_Simple_Return)(
            accumulated_return=accumulated_return)
        # 第七步，计算年化单利收益率
        use_text = 'annualized_compound_return'
        annualized_compound_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Annualized_Compound_Return_module.Calculate_Annualized_Compound_Return)(
            accumulated_return=accumulated_return)
        # 第八步，计算7日年化收益率的超额收益率
        use_text = 'seven_day_annualized_excess_return'
        seven_day_annualized_excess_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Excess_Return_Seven_Day_basis)(
            db_info=db_info, annualized_simple_return=annualized_simple_return,
            annualized_compound_return=annualized_compound_return)
        # 第九步，计算7日年化收益率的市场超额收益率
        use_text = 'seven_day_annualized_simple_excess_return_market'
        seven_day_annualized_simple_excess_return_market = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market)(
            db_info=db_info)
        # 第十步，计算每日固定费率
        use_text = 'daily_sum_fixed_fee'
        daily_sum_fixed_fee = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Before_Fixed_Fee_Accumulated_Return_module.Calculate_Daily_Sum_Fixed_Fee)(
            db_info=db_info, accumulated_return=accumulated_return)
        # 第十一步，计算开放周期的指标
        use_text = 'open_period_index'
        # open_period_index = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
        open_period_index=Calculate_Open_Period_Index(
            db_info=db_info, combined_net_value=combined_net_value,
            daily_growth=daily_growth, interpolate_net_value=interpolate_net_value,
            accumulated_net_ratio=accumulated_net_ratio, daily_sum_fixed_fee=daily_sum_fixed_fee,
            annualized_simple_return=annualized_simple_return,
            seven_day_annualized_excess_return=seven_day_annualized_excess_return,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'interpolate_net_value': interpolate_net_value,
            'daily_growth': daily_growth,
            'accumulated_net_ratio': accumulated_net_ratio,
            'accumulated_return': accumulated_return,
            'annualized_simple_return': annualized_simple_return,
            'seven_day_annualized_excess_return': seven_day_annualized_excess_return,
            'seven_day_annualized_simple_excess_return_market': seven_day_annualized_simple_excess_return_market,
            'daily_sum_fixed_fee': daily_sum_fixed_fee,
            'open_period_index': open_period_index,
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
    file_name = '开放周期指标计算错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '日期报错': 'a0215a7e9a874f8c98d2336d9796e7d3',
            '计算结果和数据库不一致': '0008703337a048ebb99ed28c46fee002',
            # '日期报错的产品': 'c49b18a4e78045a290cceb8b5638b250',
            # '分红型开放式产品': '2232ff31f557435d97885065801de7bc',
            # "You are trying to merge on object and datetime64[ns] columns for key \'period_start_date\'. If you wish to proceed you should use pd.concat":'eec403bbb1704ae1a181051337a5bbcc',
            # "You are trying to merge on object and datetime64[ns] columns for key \'period_start_date\'. If you wish to proceed you should use pd.concat2": 'd536e87fd1c44f578acde756d1037c0f',
            # "日期不在index里": '1e87363d132049a5b9e4307427238111',
            # "open_period_index,You are trying to merge on object and datetime64[ns] columns for key 'period_start_date'.":
            #     '68563e266b474908886fa9581ce5f765',
            # "open_period_index,You are trying to merge on object and datetime64[ns] columns for key 'period_start_date'.2":
            #     '008feebe15cd4ac0959cdedf9430e2ce',
            # "open_period_index,You are trying to merge on object and datetime64[ns] columns for key 'period_start_date'.3":
            #     '00a4dfcf1b7748e78a7f75c2d133fa08',
            # '开放式产品一般理财1': 'c23fd525229042969f92bf85dac1ce80',
            # '尝试读取空字符的一般理财1': '02ef02ad4bac4966a3da76e2768ed220',
            # '净值全部为空的一般理财': '002a08376cdc42388163c163e5fbc3ac',
            # '更新较慢并且有异常值': '8c6434ed23fb434ab5d16f81e1d70231',
            # '计算特别慢的一般理财1': 'odd3317e014a4e2690187728ce86e737',
            # 'index没有年份的一般理财': '0c3f825c75e64afea931708f8ca47f87',
            # 'index出现空值的理财1': '94fa72ac3a164fd0a50cadb7eed9ac69',
            # 'merge报错一般理财1': '000f554d47b14fe18ff68c17e69d9136',
            # '固定收益类一般理财1': '0030a5c98fc843839833f59d498aad34',
            # '现金管理类一般理财2': '37a93efb7de247039d99ac553fd056c4',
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
