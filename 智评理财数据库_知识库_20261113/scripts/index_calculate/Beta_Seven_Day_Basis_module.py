"""
创建日期：2024年7月1日 14点39分
创建人：崔彦达

本模块是用于计算基于7日年化单利收益率计算的Beta指标
计算公式： Beta = (Covariance(Asset_Excess_Return, Market_Excess_Return) / Variance(Market_Excess_Return))

模块包含函数解读：
1、 def Beta_Calculator(product_value: np.ndarray, market_value: np.ndarray,
                     dates_arr: np.ndarray, window_size: int = 30, min_periods: int = 2,
                     is_rolling: bool = True) -> pd.Series
    使用numpy的方式计算beta值，这是大模型的优化版本，使用numpy的向量计算
    :param product_value: np.ndarray, 产品的超额收益率
    :param market_value: np.ndarray, 市场的超额收益率
    :param dates_arr: np.ndarray，计算波动率的原始数据对应的日期
    :param window_size: int, 在计算移动窗口的时候，判断窗口大小
    :param min_periods: int, 在计算移动窗口的时候，判断最小数据量
    :param is_rolling: bool, 是否用移动窗口计算，True是使用移动窗口，False是逐步扩充的窗口
    :return: pd.Series, 计算beta值的结果

2、 Calculate_Beta_Diff(diff: int, product_value: pd.Series, market_value: pd.Series) -> pd.Series
    计算基于7日年化单利收益率计算的Beta指标
    :param diff: int, 计算收益率间隔天数
    :param product_value: Series, 产品7日年化超额收益率，列名为seven_day_annualized_excess_return
    :param market_value: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :return: result, Series, 从0开始的自增序号对应的beta值

3、 Calculate_Beta_From_Date(group: list, freq: str, product_value: pd.Series, market_value: pd.Series) -> pd.Series
    计算指定日期开始的beta结果
    :param group: list, 对daily_growth的index进行分组的内容
    :param freq: str, 对daily_growth的index进行分组的频率
    :param product_value: Series, 产品7日年化超额收益率，列名为seven_day_annualized_excess_return
    :param market_value: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :return: result, Series, 从0开始的自增序号对应的beta值

4、 Calculate_Establishment_Beta(product_value: pd.Series, market_value: pd.Series) -> pd.Series
    计算成立以来的beta值
    :param product_value: Series, 产品7日年化超额收益率，列名为seven_day_annualized_excess_return
    :param market_value: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :return: result, Series, 从0开始的自增序号对应的beta值

5、 Calculate_Beta_Seven_Day_Basis(seven_day_annualized_excess_return: pd.Series,
                                   seven_day_annualized_simple_excess_return_market: pd.Series) -> pd.DataFrame
    计算基于7日年化单利收益率计算的Beta指标
    :param seven_day_annualized_excess_return: Series, 产品7日年化超额收益率，列名为seven_day_annualized_excess_return
    :param seven_day_annualized_simple_excess_return_market: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :return: DataFrame, 产品的beta值
            columns包含了11列结果：
            ['seven_day_beta', 'month_beta', 'quarter_beta', 'half_beta', 'one_year_beta',
             'two_year_beta',  'three_year_beta', 'this_month_beta', 'this_quarter_beta',
             'this_year_beta', 'establishment_beta']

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
# 导入itertools模块，用于计数
import itertools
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
# 导入数据库信息获取模块
import DataBase_Info_module
# 导入合并后净值模块
import Combined_Net_Value_module
# 导入插值净值和每日增长率模块
import Interpolate_Net_Value_Daily_Growth_module
# 导入累计净值与单位净值比率模块
import Accumulated_Net_Ratio_module
# 导入累计收益率模块
import Accumulated_Return_module
# 导入单利年化收益率模块
import Annualized_Simple_Return_module
# 导入复利年化收益率模块
import Annualized_Compound_Return_module
# 导入收益率均值模块
import Mean_Annualized_Simple_Return_module
# 导入超额收益率模块
import Excess_Return_module


def Beta_Calculator(product_value: np.ndarray, market_value: np.ndarray,
                     dates_arr: np.ndarray, window_size: int = 30, min_periods: int = 2,
                     is_rolling: bool = True) -> pd.Series:
    """
    使用numpy的方式计算beta值，这是大模型的优化版本，使用numpy的向量计算
    :param product_value: np.ndarray, 产品的超额收益率
    :param market_value: np.ndarray, 市场的超额收益率
    :param dates_arr: np.ndarray，计算波动率的原始数据对应的日期
    :param window_size: int, 在计算移动窗口的时候，判断窗口大小
    :param min_periods: int, 在计算移动窗口的时候，判断最小数据量
    :param is_rolling: bool, 是否用移动窗口计算，True是使用移动窗口，False是逐步扩充的窗口
    :return: pd.Series, 计算beta值的结果
    """
    # 获取数据长度
    n = product_value.shape[0]
    # 初始化序列
    covariance = np.full(n, np.nan, dtype=float)
    variance = np.full(n, np.nan, dtype=float)
    beta = np.full(n, np.nan, dtype=float)

    # 计算乘积和平方
    xy = product_value * market_value
    y2 = market_value ** 2

    # 计算累积和，前面补0
    # 这里需要补0的原因，是如果计算第一个窗口，那么会出现减去第一个值的情况，所以需要补0，进行占位
    sum_x = np.insert(np.nancumsum(product_value), 0, 0)
    sum_y = np.insert(np.nancumsum(market_value), 0, 0)
    sum_xy = np.insert(np.nancumsum(xy), 0, 0)
    sum_y2 = np.insert(np.nancumsum(y2), 0, 0)
    # 如果是移动窗口
    if is_rolling:
        if min_periods <= window_size <= n:
            # 计算最后公式里使用的移动窗口结果，因为之前补充了0，所以这里最开始的窗口减去数据即为0，
            # 不用担心窗口数量少一个的问题
            sum_x_win = sum_x[window_size:] - sum_x[:-window_size]
            sum_y_win = sum_y[window_size:] - sum_y[:-window_size]
            sum_xy_win = sum_xy[window_size:] - sum_xy[:-window_size]
            sum_y2_win = sum_y2[window_size:] - sum_y2[:-window_size]
            # 计算协方差和方差，按照公式计算，分母那里需要减一，是因为计算样本协方差和样本方差
            covariance[window_size - 1:] = (sum_xy_win - (sum_x_win * sum_y_win) / window_size) / (window_size - 1)
            variance[window_size - 1:] = (sum_y2_win - (sum_y_win ** 2) / window_size) / (window_size - 1)
            # 计算beta值
            beta[window_size - 1:] = np.divide(covariance[window_size - 1:], variance[window_size - 1:],
                                               out=np.full(n - window_size + 1, np.nan, dtype=float),
                                               where=variance[window_size - 1:] != 0)
        # 如果不满足条件
        else:
            # 返回空值
            return pd.Series(beta, index=dates_arr)
    # 如果是固定扩展窗口
    else:
        # 初始化协方差和方差
        covariance = np.full((n,), np.nan, dtype=float)
        variance = np.full((n,), np.nan, dtype=float)
        # 获取逐步增长的自然数序列，这里用作除数，因为后面需要减一，所以这里的min_period理论上不应该为1或者更小的数值
        dividend = np.arange(max(2, min_periods), n + 1)
        # 计算协方差和方差
        covariance[min_periods - 1:] = (sum_xy[min_periods:] - sum_x[min_periods:] * sum_y[min_periods:] / dividend) \
                                       / (dividend - 1)
        variance[min_periods - 1:] = (sum_y2[min_periods:] - sum_y[min_periods:] ** 2 / dividend) / (dividend - 1)
        # 计算beta值
        beta = np.divide(covariance, variance, out=np.full_like(covariance, np.nan),
                         where=variance != 0)
    # df = pd.concat([pd.Series(covariance, index=dates_arr), pd.Series(variance, index=dates_arr),
    #                 pd.Series(beta, index=dates_arr)], axis=1)
    # df.columns = ['covariance', 'variance', 'beta']
    # df.to_excel('优化方案.xlsx')
    return pd.Series(beta, index=dates_arr)


# @mydb_module.TimeCompute4(text1='计算指定时间区间的beta')
def Calculate_Beta_Diff(diff: int, product_value: pd.Series, market_value: pd.Series) -> pd.Series:
    """
    计算基于7日年化单利收益率计算的Beta指标
    :param diff: int, 计算收益率间隔天数
    :param product_value: Series, 产品7日年化超额收益率，列名为seven_day_annualized_excess_return
    :param market_value: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :return: result, Series, 从0开始的自增序号对应的beta值
    """
    # 如果产品或者市场的7日年化单利超额收益率为空
    if product_value is None or product_value.empty or market_value is None or market_value.empty:
        # 直接返回空值
        return pd.Series(dtype='float')
    # 如果有数据
    else:
        # 得到计算结果
        result = Beta_Calculator(product_value=product_value.values,
                                 market_value=market_value.values,
                                 dates_arr=product_value.index.values,
                                 window_size=diff, min_periods=2, is_rolling=True)
        return result


# @mydb_module.TimeCompute4(text1='计算指定时间开始的beta值')
def Calculate_Beta_From_Date(group: list, freq: str, product_value: pd.Series, market_value: pd.Series) -> pd.Series:
    """
    计算指定日期开始的beta结果
    :param group: list, 对daily_growth的index进行分组的内容
    :param freq: str, 对daily_growth的index进行分组的频率
    :param product_value: Series, 产品7日年化超额收益率，列名为seven_day_annualized_excess_return
    :param market_value: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :return: result, Series, 从0开始的自增序号对应的beta值
    """
    # 如果产品或者市场的7日年化超额收益率为空
    if product_value is None or product_value.empty \
            or market_value is None or market_value.empty:
        # 直接返回空值
        return pd.Series(dtype='float')
    # 如果有数据
    else:
        # 拼接成DataFrame
        data = pd.concat([product_value, market_value], axis=1)
        # 设置列名
        data.columns = ['product_value', 'market_value']
        # 按照日期进行分组
        groups = data.groupby(group, group_keys=False)
        # 初始化结果列表
        result_list = []
        # 循环计算
        for name, group_data in groups:
            # 计算指定日期的beta值
            result_list.append(Beta_Calculator(product_value=group_data['product_value'].values,
                                               market_value=group_data['market_value'].values,
                                               dates_arr=group_data.index.values,
                                               window_size=30, min_periods=2, is_rolling=False))
        # 如果结果列表不为空
        if len(result_list) > 0:
            # 合并结果
            result = pd.concat(result_list, axis=0)
            return result
        # 如果结果列表为空
        else:
            # 直接返回空值
            return pd.Series(dtype='float')


# @mydb_module.TimeCompute4(text1='计算成立以来的beta')
def Calculate_Establishment_Beta(product_value: pd.Series, market_value: pd.Series) -> pd.Series:
    """
    计算成立以来的beta值
    :param product_value: Series, 产品7日年化超额收益率，列名为seven_day_annualized_excess_return
    :param market_value: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :return: result, Series, 从0开始的自增序号对应的beta值
    """
    # 如果产品或者市场的7日年化超额收益率为空
    if product_value is None or product_value.empty \
            or market_value is None or market_value.empty:
        # 直接返回空值
        return pd.Series(dtype='float')
    # 如果有数据
    else:
        # 得到计算结果
        result = Beta_Calculator(product_value=product_value.values,
                                 market_value=market_value.values,
                                 dates_arr=product_value.index.values,
                                 window_size=30, min_periods=2, is_rolling=False)
        return result


def Calculate_Beta_Seven_Day_Basis(seven_day_annualized_excess_return: pd.Series,
                                   seven_day_annualized_simple_excess_return_market: pd.Series) -> pd.DataFrame:
    """
    计算基于7日年化单利收益率计算的Beta指标
    :param seven_day_annualized_excess_return: Series, 产品7日年化超额收益率，列名为seven_day_annualized_excess_return
    :param seven_day_annualized_simple_excess_return_market: Series, 市场7日年化单利超额收益率，列名为seven_day_annualized_simple_return
    :return: DataFrame, 产品的beta值
            columns包含了11列结果：
            ['seven_day_beta', 'month_beta', 'quarter_beta', 'half_beta', 'one_year_beta',
             'two_year_beta',  'three_year_beta', 'this_month_beta', 'this_quarter_beta',
             'this_year_beta', 'establishment_beta']
    """
    # 初始化列名列表
    columns_list = ['seven_day_beta', 'month_beta', 'quarter_beta', 'half_beta', 'one_year_beta',
                    'two_year_beta', 'three_year_beta', 'this_month_beta', 'this_quarter_beta',
                    'this_year_beta', 'establishment_beta']
    # 初始化beta
    beta_seven_day_basis = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果7日年化超额收益率为空
    if seven_day_annualized_excess_return is None or seven_day_annualized_excess_return.empty:
        return beta_seven_day_basis
    # 如果有数据
    else:
        # 如果市场近7日年化单利超额收益率为空
        if seven_day_annualized_simple_excess_return_market is None or seven_day_annualized_simple_excess_return_market.empty:
            # 直接返回空值
            return beta_seven_day_basis
        # 如果有数据
        else:
            # 得到非空的产品数据，避免空值在计算的时候出错
            use_product_value = seven_day_annualized_excess_return.copy().dropna()
            # 如果去掉空值后没有数据（例如该产品在该区间没有净值），直接返回空结果，
            # 避免后面取日期范围时得到NaT，让 pd.date_range 报 Neither start nor end can be NaT
            if use_product_value.empty:
                return beta_seven_day_basis
            # 设置产品/业绩比较基准的日期范围与市场的日期范围的交集
            start_date = max(use_product_value.index.min(),
                             seven_day_annualized_simple_excess_return_market.index.min())
            end_date = min(use_product_value.index.max(),
                           seven_day_annualized_simple_excess_return_market.index.max())
            # 如果两者没有交集，同样直接返回空结果
            if start_date > end_date:
                return beta_seven_day_basis
            date_range = pd.date_range(start=start_date, end=end_date, freq='D')
            # 选取对应日期
            use_product_value = use_product_value.reindex(date_range)
            use_market_value = seven_day_annualized_simple_excess_return_market.reindex(date_range)
            # 调整对应的日期范围，避免先计算的限定日期
            beta_seven_day_basis = beta_seven_day_basis.reindex(date_range)
            """
            第一步，计算指定日期的beta值
            """
            # 初始化对应的列名和数值
            use_name_list = ['seven_day_beta', 'month_beta', 'quarter_beta', 'half_beta', 'one_year_beta',
                             'two_year_beta', 'three_year_beta']
            use_num_list = [7, 30, 90, 180, 365, 730, 1095]
            # 循环计算
            for col_name, num in zip(use_name_list, use_num_list):
                # 计算指定日期的累计收益率
                beta_seven_day_basis[col_name] = Calculate_Beta_Diff(diff=num, product_value=use_product_value,
                                                                     market_value=use_market_value)
            """
            第二步，计算本月、本季度、本年以来的beta值
            """
            # 初始化对应的列名和分组方式
            use_name_list2 = ['this_month_beta', 'this_quarter_beta', 'this_year_beta']
            use_group_list = [[use_product_value.index.year,
                               use_product_value.index.month],
                              [use_product_value.index.year,
                               use_product_value.index.quarter],
                              [use_product_value.index.year]]
            use_freq = ['M', 'Q', 'Y']
            # 循环计算
            for col_name, group, freq in zip(use_name_list2, use_group_list, use_freq):
                # 计算从某个日期开始的累计收益率
                beta_seven_day_basis[col_name] = Calculate_Beta_From_Date(group=group, freq=freq,
                                                                          product_value=use_product_value,
                                                                          market_value=use_market_value)
            """
            第三步，计算成立以来beta值
            """
            beta_seven_day_basis['establishment_beta'] = Calculate_Establishment_Beta(product_value=use_product_value,
                                                                                      market_value=use_market_value)
            # 调整格式
            beta_seven_day_basis = beta_seven_day_basis.astype('float')
            return beta_seven_day_basis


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
        # 第四步，计算累计净值除以单位净值的比例
        use_text = 'accmulated_net_ratio'
        accmulated_net_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Net_Ratio_module.Calculate_Accumulate_Net_Ratio)(
            db_info=db_info, interpolate_net_value=interpolate_net_value)
        # 第五步，计算累计收益率
        use_text = 'accumulated_return'
        accumulated_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Return_module.Calculate_Accumulated_Return)(
            daily_growth=daily_growth, accumulated_net_ratio=accmulated_net_ratio)
        # 第六步，计算年化单利收益率
        use_text = 'annualized_simple_return'
        annualized_simple_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Annualized_Simple_Return_module.Calculate_Annualized_Simple_Return)(
            accumulated_return=accumulated_return)
        # 第七步，计算年化复利收益率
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
        # 第九步，计算7日年化收益率不同统计周期的均值
        use_text = 'annualized_mean_excess_return'
        annualized_mean_excess_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Annualized_Mean_Excess_Return)(
            db_info=db_info, seven_day_annualized_excess_return=seven_day_annualized_excess_return)
        # 第十步，计算7日年化收益率的市场超额收益率
        use_text = 'seven_day_annualized_simple_excess_return_market'
        seven_day_annualized_simple_excess_return_market = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market)(
            db_info=db_info)
        # 第十一步，计算Beat指标
        use_text = 'beta_seven_day_basis'
        beta_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Beta_Seven_Day_Basis)(
            seven_day_annualized_excess_return=seven_day_annualized_excess_return,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'daily_growth': daily_growth,
            'accmulated_net_ratio': accmulated_net_ratio,
            'accumulated_return': accumulated_return,
            'annualized_simple_return': annualized_simple_return,
            'annualized_compound_return': annualized_compound_return,
            'seven_day_annualized_excess_return': seven_day_annualized_excess_return,
            'annualized_mean_excess_return': annualized_mean_excess_return,
            'seven_day_annualized_simple_excess_return_market': seven_day_annualized_simple_excess_return_market,
            'beta_seven_day_basis': beta_seven_day_basis,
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
    file_name = '7日年化单利收益率的Beta指标计算错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '计算结果不为空，但是数据库为空': '0030a5c98fc843839833f59d498aad34',
            '成立以来信息比率为空的一般理财1': '319f225606e8468497a1b85b35638bbe',
            '成立以来信息比率为空的一般理财2': 'd9520e489c8e4f448b53fddc1b386e82',
            # '尝试读取空字符的一般理财1': '02ef02ad4bac4966a3da76e2768ed220',
            # '净值全部为空的一般理财': '002a08376cdc42388163c163e5fbc3ac',
            # '更新较慢并且有异常值': '8c6434ed23fb434ab5d16f81e1d70231',
            # '计算特别慢的一般理财1': 'odd3317e014a4e2690187728ce86e737',
            # 'index没有年份的一般理财': '0c3f825c75e64afea931708f8ca47f87',
            # 'index出现空值的理财1': '94fa72ac3a164fd0a50cadb7eed9ac69',
            # '出现重复index的理财1': '856bd581f97940dc98d5c337048704b4',
            # '出现净值更早的一般理财1': '10f9a34aba76497fa3310d995dca81c7',
            # "'>' not supported between instances of 'Timestamp' and 'float'": '00027ed138394c9dbb219ed977383742',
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
