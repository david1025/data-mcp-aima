"""
创建时间：2024年6月13日 22点35分
创建人：崔彦达

本模块用于创建数据库数据

"""

"""
导入系统模块
"""
# 导入时间库
import datetime
# 导入输出不同颜色的模块，其中Fore是具体颜色的函数，init是初始化，方便窗口使用
from colorama import Fore, init
# 导入工具模块
import itertools
import pandas as pd
import numpy as np

"""
设置系统全局变量
"""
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

"""
导入自定义模块
"""
# 导入基础模块
import mydb_module
# 导入数据库类模块
import DataBase_Info_module
# 导入合并净值模块
import Combined_Net_Value_module
# 导入每日增长率模块
import Interpolate_Net_Value_Daily_Growth_module
# 导入业绩比较基准的每日增长率模块
import Daily_Growth_Benchmark_module
# 导入业绩比较基准的累计收益率模块
import Accumulated_Return_Benchmark_module
# 导入累计净值与单位净值的插值模块
import Accumulated_Net_Ratio_module
# 导入累计收益率模块
import Accumulated_Return_module
# 导入业绩比较基准的累计收益率模块
import Accumulated_Return_Benchmark_module
# 导入业绩比较基准的净值插值模块
import Interpolate_Net_Value_Benchmark_module
# 导入年化单利收益率模块
import Annualized_Simple_Return_module
# 导入业绩比较基准的年化单利收益率
import Annualized_Simple_Return_Benchmark_module
# 导入年化复利收益率模块
import Annualized_Compound_Return_module
# 导入年化复利收益率的基准模块
import Annualized_Compound_Return_Benchmark_module
# 导入最大回撤模块
import Max_Drawdown_module
# 导入业绩比较基准的最大回撤模块
import Max_Drawdown_Benchmark_module
# 导入7日年化收益率计算波动率模块
import Volatility_Seven_Day_Basis_module
# 导入7日年化收益率计算业绩比较基准波动率模块
import Volatility_Benchmark_Seven_Day_Basis_module
# 导入超额收益率的模块
import Excess_Return_module
# 导入7日年化收益率计算下行波动率模块
import Downward_Volatility_Seven_Day_Basis_module
# 导入业绩比较基准的超额收益率的模块
import Excess_Return_Benchmark_module
# 导入7日年化收益率计算业绩比较基准下行波动率模块
import Downward_Volatility_Benchmark_Seven_Day_Basis_module
# 导入7日年化收益率计算偏度模块
import Skewness_Seven_Day_Basis_module
# 导入7日年化收益率计算业绩比较基准偏度模块
import Skewness_Benchmark_Seven_Day_Basis_module
# 导入7日年化收益率计算峰度模块
import Kurtosis_Seven_Day_Basis_module
# 导入7日年化收益率计算业绩比较基准峰度模块
import Kurtosis_Benchmark_Seven_Day_Basis_module
# 导入7日年化收益率计算夏普比率模块
import Sharpe_Seven_Day_Basis_module
# 导入7日年化收益率计算业绩比较基准夏普比率模块
import Sharpe_Benchmark_Seven_Day_Basis_module
# 导入7日年化收益率计算索提诺比率模块
import Sortino_Seven_Day_Basis_module
# 导入7日年化收益率计算业绩比较基准索提诺比率模块
import Sortino_Benchmark_Seven_Day_Basis_module
# 导入7日年化收益率计算卡玛比率模块
import Calmar_Seven_Day_Basis_module
# 导入7日年化收益率计算业绩比较基准卡玛比率模块
import Calmar_Benchmark_Seven_Day_Basis_module
# 导入固定费前累计收益率模块
import Before_Fixed_Fee_Accumulated_Return_module
# 导入固定费前年化单利收益率模块
import Before_Fixed_Fee_Annualized_Simple_Return_module
# 导入固定费前年化复利收益率模块
import Before_Fixed_Fee_Annualized_Compound_Return_module
# 导入beta模块
import Beta_Seven_Day_Basis_module
# 导入业绩比较基准beta模块
import Beta_Benchmark_Seven_Day_Basis_module
# 导入jensen模块
import Jensen_Seven_Day_Basis_module
# 导入业绩比较基准jensen模块
import Jensen_Benchmark_Seven_Day_Basis_module
# 导入跟踪误差模块
import Tracking_Error_Seven_Day_Basis_module
# 导入业绩比较基准跟踪误差模块
import Tracking_Error_Benchmark_Seven_Day_Basis_module
# 导入信息比率模块
import Information_Ratio_Seven_Day_Basis_module
# 导入业绩比较基准信息比率模块
import Information_Ratio_Benchmark_Seven_Day_Basis_module
# 导入兴银理财定制指标表
import Xingyin_Customise_module
# 导入投资周期模块
import Open_Period_Index_module
# 导入投资周期的业绩比较基准模块
import Open_Period_Index_Benchmark_module
# 导入业绩比较基准中枢模块
import Benchmark_Middle_module
# 导入破净模块
import Net_Value_Under_One_Ratio_module
# 导入胜率模块
import Overcome_Benchmark_Ratio_module

# 设置计数器
warning_count = itertools.count(1)
# 设置保存名称
warning_savename = '异常数据表-{}'.format(datetime.datetime.now().strftime('%Y%m%d%H%M%S'))

"""
这里将开放周期指标和业绩比较基准的开放周期指标的列名列表定义为常量，方便后续调用
"""
# 设置列名列表字典
columns_dict = {
    'return': ['period_accumulated_return',
               'period_annualized_simple_return',
               'period_annualized_compound_return'],
    'before_fixed_fee_return': ['period_before_fixed_fee_accumulated_return',
                                'period_before_fixed_fee_annualized_simple_return',
                                'period_before_fixed_fee_annualized_compound_return'],
    'risk': ['period_max_drawdown',
             'period_volatility_seven_day_basis',
             'period_downward_volatility_seven_day_basis',
             'period_skewness_seven_day_basis',
             'period_kurtosis_seven_day_basis'],
    'risk_adjust_return': ['period_sharpe_seven_day_basis',
                           'period_sortino_seven_day_basis',
                           'period_calmar_seven_day_basis'],
    'information_ratio': ['period_beta_seven_day_basis',
                          'period_alpha_seven_day_basis',
                          'period_tracking_error_seven_day_basis',
                          'period_information_ratio_seven_day_basis']
}
# 得到业绩比较基准的列名列表
benchmark_columns_dict = {
    'return': ['period_accumulated_return_benchmark_lower',
               'period_annualized_simple_return_benchmark_lower',
               'period_annualized_compound_return_benchmark_lower',
               'period_accumulated_return_benchmark_upper',
               'period_annualized_simple_return_benchmark_upper',
               'period_annualized_compound_return_benchmark_upper',
               'period_accumulated_return_benchmark_middle',
               'period_annualized_simple_return_benchmark_middle',
               'period_annualized_compound_return_benchmark_middle'],
    'before_fixed_fee_return': ['period_accumulated_return_benchmark_lower',
                                'period_annualized_simple_return_benchmark_lower',
                                'period_annualized_compound_return_benchmark_lower',
                                'period_accumulated_return_benchmark_upper',
                                'period_annualized_simple_return_benchmark_upper',
                                'period_annualized_compound_return_benchmark_upper',
                                'period_accumulated_return_benchmark_middle',
                                'period_annualized_simple_return_benchmark_middle',
                                'period_annualized_compound_return_benchmark_middle'],
    'risk': ['period_max_drawdown_benchmark_lower',
             'period_volatility_benchmark_lower_seven_day_basis',
             'period_downward_volatility_benchmark_lower_seven_day_basis',
             'period_skewness_benchmark_lower_seven_day_basis',
             'period_kurtosis_benchmark_lower_seven_day_basis',
             'period_max_drawdown_benchmark_upper',
             'period_volatility_benchmark_upper_seven_day_basis',
             'period_downward_volatility_benchmark_upper_seven_day_basis',
             'period_skewness_benchmark_upper_seven_day_basis',
             'period_kurtosis_benchmark_upper_seven_day_basis',
             'period_max_drawdown_benchmark_middle',
             'period_volatility_benchmark_middle_seven_day_basis',
             'period_downward_volatility_benchmark_middle_seven_day_basis',
             'period_skewness_benchmark_middle_seven_day_basis',
             'period_kurtosis_benchmark_middle_seven_day_basis', ],
    'risk_adjust_return': ['period_sharpe_benchmark_lower_seven_day_basis',
                           'period_sortino_benchmark_lower_seven_day_basis',
                           'period_calmar_benchmark_lower_seven_day_basis',
                           'period_sharpe_benchmark_upper_seven_day_basis',
                           'period_sortino_benchmark_upper_seven_day_basis',
                           'period_calmar_benchmark_upper_seven_day_basis'],
    'information_ratio': ['period_beta_benchmark_lower_seven_day_basis',
                          'period_alpha_benchmark_lower_seven_day_basis',
                          'period_tracking_error_benchmark_lower_seven_day_basis',
                          'period_information_ratio_benchmark_lower_seven_day_basis',
                          'period_beta_benchmark_upper_seven_day_basis',
                          'period_alpha_benchmark_upper_seven_day_basis',
                          'period_tracking_error_benchmark_upper_seven_day_basis',
                          'period_information_ratio_benchmark_upper_seven_day_basis'],
}


def _ensure_no_void_dtype(dataset: pd.DataFrame) -> pd.DataFrame:
    """
    防护旧版本 numpy 的 void() 报错
    :param dataset: pd.DataFrame, 待处理的数据
    :return: pd.DataFrame, 处理后的数据
    说明：numpy 旧版本中，空结果或全空列的 DataFrame 会得到 void 类型块，
    在 take/reindex/iloc 等操作时 numpy 会调用 dtype.type()，对 void 类型会抛出
    "void() takes at least 1 positional argument (0 given)"。
    此函数将 void 类型列统一转为 object，避免该报错。
    """
    for col in dataset.columns:
        dtype = dataset[col].dtype
        if dtype.kind == 'V' or 'void' in str(dtype).lower():
            dataset[col] = dataset[col].astype(object)
    return dataset


def Add_Common_Columns(product_id: str, use_data: pd.DataFrame) -> pd.DataFrame:
    """
    添加常用列
    :param product_id: str, 产品ID
    :param use_data: DataFrame, 数据核心内容
    :return: DataFrame, 已添加['product_id', 'calculate_date', 'valid', 'create_time', 'update_time']的结果
    """
    # 防护旧版本 numpy 的 void() 报错
    if use_data is not None:
        _ensure_no_void_dtype(use_data)
    # 如果使用的数据不为空
    if use_data is not None and not use_data.empty:
        # 先初始化结果
        result = use_data.copy()
        # 插入product_id
        result.insert(loc=0, column='product_id', value=product_id)
        # 插入计算日期
        result.insert(loc=1, column='calculate_date', value=result.index)
        # 删去index的日期
        result.reset_index(inplace=True, drop=True)
        # 赋值基础信息
        result['valid'] = 1
        result['update_time'] = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
        result['create_time'] = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
    # 如果数据为空
    else:
        # 获得之前的空列名列表
        columns = use_data.columns.tolist()
        # 设置新的列名列表
        new_columns = ['product_id', 'calculate_date'] + columns + ['valid', 'create_time', 'update_time']
        # 初始化结果
        result = pd.DataFrame(columns=new_columns)
    return result


def Create_Product_Empty_Result(db_info, benchmark_data, columns_list, number=100):
    """
    当产品数据为空，但业绩比较基准数据不为空时，生成结果表。
    结果形式：产品指标列全部为空，业绩比较基准列从benchmark_data填充，派生列全部为空，
              并补充公共列['product_id', 'calculate_date', 'valid', 'create_time', 'update_time']。
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param benchmark_data: DataFrame或Series, 业绩比较基准数据
    :param columns_list: list, 结果列名列表
    :param number: float, 数据乘以的倍数，默认为100
    :return: DataFrame, 结果表，index是日期
    """
    # 如果业绩比较基准数据为空，返回空结果
    if benchmark_data is None or benchmark_data.empty:
        return _ensure_no_void_dtype(mydb_module.Return_Empty_Result(columns_list=columns_list))
    # 防护旧版本 numpy 的 void() 报错
    _ensure_no_void_dtype(benchmark_data)
    # 以业绩比较基准自身的索引为准（避免扩展到产品到期日至2099等无数据区间），
    # 再裁剪到产品成立日:到期日区间，与年化单利收益率表的兜底逻辑保持一致
    try:
        index = benchmark_data.index
        start = pd.to_datetime(db_info.product_start_date)
        end = pd.to_datetime(db_info.sub_product_end_date)
        if (not pd.isnull(start)) and (not pd.isnull(end)):
            index = index[(index >= start) & (index <= end)]
    except Exception:
        index = benchmark_data.index
    # 如果裁剪后没有数据，返回空结果
    if len(index) == 0:
        return mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 初始化结果
    result = pd.DataFrame(index=index, columns=columns_list)
    # 防护旧版本 numpy 的 void() 报错
    _ensure_no_void_dtype(result)
    # 填充业绩比较基准列
    if hasattr(benchmark_data, 'columns'):
        for col in benchmark_data.columns:
            if col in columns_list:
                result[col] = benchmark_data.reindex(index)[col].values
                if number != 1:
                    result[col] = pd.to_numeric(result[col], errors='coerce') * number
    else:
        # 处理Series的情况
        if benchmark_data.name in columns_list:
            result[benchmark_data.name] = benchmark_data.reindex(index).values
            if number != 1:
                result[benchmark_data.name] = pd.to_numeric(result[benchmark_data.name], errors='coerce') * number
    # 填充公共列
    result['product_id'] = db_info.product_id
    result['calculate_date'] = result.index
    result['valid'] = 1
    result['update_time'] = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
    result['create_time'] = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
    # 与 Add_Common_Columns 保持一致：重置日期索引，仅保留 calculate_date 列
    result.reset_index(drop=True, inplace=True)
    return result


def Create_Daily_Growth_Table(db_info: DataBase_Info_module.DataBaseInfo,
                              daily_growth: pd.Series, daily_growth_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建每日增长率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param daily_growth: Series, 每日增长率，name是daily_growth
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param daily_growth_benchmark: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
            columns分别是下限和上限的每日增长率，部分情景下两边一致，这里增加一列，benchmark_type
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
    :return: DataFrame, 每日增长率表，index是日期，
            columns包含['product_id', 'calculate_date', 'daily_growth',
                        'daily_growth_benchmark_lower', 'daily_growth_benchmark_upper',
                        'valid', 'create_time', 'update_time']
    """
    # 初始化列名列表
    columns_list = ['product_id', 'calculate_date', 'daily_growth',
                    'daily_growth_benchmark_lower', 'daily_growth_benchmark_upper',
                    'valid', 'create_time', 'update_time']
    # 获取判断数据是否为空
    daily_growth_empty = daily_growth is None or daily_growth.empty
    benchmark_daily_growth_empty = daily_growth_benchmark is None or daily_growth_benchmark.empty
    # 判断数据是否为空
    if daily_growth_empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=daily_growth_benchmark,
                                           columns_list=columns_list, number=100)
    # 乘以100
    use_daily_growth = daily_growth.copy() * 100
    # 然后取10位小数
    use_daily_growth = use_daily_growth.astype('float').round(10)
    # 如果不为空
    if not benchmark_daily_growth_empty:
        # 那就乘以100
        use_daily_growth_benchmark = daily_growth_benchmark[['daily_growth_benchmark_lower',
                                                             'daily_growth_benchmark_upper']] * 100
        # 然后取10位小数
        use_daily_growth_benchmark = use_daily_growth_benchmark.astype('float').round(10)
    # 如果是空值
    else:
        # 这种情况下初始化业绩比较基准的每日增长率
        use_daily_growth_benchmark = mydb_module.Return_Empty_Result(columns_list=['daily_growth_benchmark_lower',
                                                                                   'daily_growth_benchmark_upper'])
    # 直接拼接
    result = pd.merge(use_daily_growth, use_daily_growth_benchmark, how='left',
                      left_index=True, right_index=True)
    # 调整结果，添加通用列名
    result = Add_Common_Columns(product_id=db_info.product_id, use_data=result)
    return result


def Create_Interpolate_Net_Value_Table(db_info: DataBase_Info_module.DataBaseInfo, interpolate_net_value: pd.DataFrame,
                                       interpolate_net_value_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建插值净值表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param interpolate_net_value: DataFrame, 包含了单位净值和累计净值的插值结果
                参考数据：
                            interpolate_net_value  interpolate_accumulated_net_value
                2020-06-30               1.000087                           1.000087
                2020-07-01               1.000149                           1.000149
                2020-07-02               1.000238                           1.000238
                2020-07-03               1.000329                           1.000329
                2020-07-04               1.000419                           1.000419
    :param interpolate_net_value_benchmark: DataFrame, 业绩比较基准每日净值插值结果
            参考数据：
                            interpolate_net_value_benchmark_lower      interpolate_ne_value_benchmark_upper
            2021-04-01                               1.000082                               1.000082
            2021-04-02                               1.000164                               1.000164
            2021-04-03                               1.000247                               1.000247
            2021-04-04                               1.000329                               1.000329
            2021-04-05                               1.000411                               1.000411
    :return: DataFrame, 插值净值表，index是日期，
            columns包含['product_id', 'calculate_date', 'interpolate_net_value',
                        'interpolate_accumulated_net_value', 'disclosed_net_value',
                        'disclosed_accumulated_net_value',
                        'interpolate_net_value_benchmark_lower',
                        'interpolate_net_value_benchmark_upper', 'valid', 'create_time', 'update_time']
    """
    # 初始化列名列表
    columns_list = ['product_id', 'calculate_date', 'interpolate_net_value',
                    'interpolate_accumulated_net_value', 'disclosed_net_value',
                    'disclosed_accumulated_net_value',
                    'interpolate_net_value_benchmark_lower', 'interpolate_net_value_benchmark_upper',
                    'valid', 'create_time', 'update_time']
    # 判断数据是否为空
    if interpolate_net_value is None or interpolate_net_value.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=interpolate_net_value_benchmark,
                                           columns_list=columns_list, number=1)
    # 如果数据不为空
    else:
        # 只保留大于等于子产品成立日期的结果
        use_interpolate_net_value = interpolate_net_value.loc[
            interpolate_net_value.index >= pd.to_datetime(db_info.sub_product_start_date)]
        # 如果过滤后数据为空
        if use_interpolate_net_value.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 选取10位小数
        use_interpolate_net_value = use_interpolate_net_value.astype('float').round(10)
        # 如果有业绩比较基准数据
        if interpolate_net_value_benchmark is not None and not interpolate_net_value_benchmark.empty:
            # 选取10位小数
            use_interpolate_net_value_benchmark = interpolate_net_value_benchmark.astype('float').round(10)
        # 如果没有业绩比较基准数据
        else:
            # 则初始化空值
            use_interpolate_net_value_benchmark = mydb_module.Return_Empty_Result(
                columns_list=['interpolate_net_value_benchmark_lower',
                              'interpolate_net_value_benchmark_upper'])
        # 拼接结果
        result = pd.merge(use_interpolate_net_value, use_interpolate_net_value_benchmark, how='left',
                          left_index=True, right_index=True)
        # 调整结果，添加通用列名
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=result)
        return result


def Return_Empty_Result_List(index: str, period_list: list):
    """
    初始化空值数据
    :param index: str, 指标内容
    :param period_list: list, 周期列表
    :return: list, 增加了相应结果的列名列表
    """
    # 初始化收益率后缀
    suffix_list = ['', '_benchmark_lower', '_benchmark_upper', '_below_benchmark_lower',
                   '_benchmark_lower_deviation', '_benchmark_upper_deviation']
    # 得到收益率后缀
    return_suffix_list = [index + y for y in suffix_list]
    # 得到具体内容的列名列表
    use_columns = [x + y for x in period_list for y in return_suffix_list]
    # 初始化常规的列名列表
    normal_list = ['product_id', 'calculate_date', 'valid', 'create_time', 'update_time']
    # 得到最终的列名列表
    columns_list = normal_list[:2] + use_columns + normal_list[2:]
    return columns_list


def Create_Table1(product_data: pd.DataFrame, benchmark_data: pd.DataFrame, number: float = 1.0):
    """
    创建指标表，注意这里不考虑产品信息为空值的情况
    :param product_data: DataFrame, 产品数据
    :param benchmark_data: DataFrame, 业绩比较基准数据
    :param number: float, 数据乘以的倍数
    :return: DataFrame, 指标表，每个产品的列，都有6个对应内容，分别为：
            ['产品信息', '业绩比较基准下限', '业绩比较基准下限', '是否低于业绩比较基准下限',
            '业绩比较基准下限偏差', '业绩比较基准上限偏差']
    """
    # 得到产品数据列名列表
    product_columns_list = product_data.columns.tolist()
    # 初始化使用的结果列表
    result_list = []
    # 循环遍历产品数据
    for index in product_columns_list:
        # 得到对应产品数据，乘以相应倍数
        product_data_series = product_data[index] * number
        # 选取10位小数
        product_data_series = product_data_series.astype('float').round(10)
        # 如果使用的指标里有before_fixed_fee，进行替换
        index2 = index.replace('_before_fixed_fee', '')
        # 如果有业绩比较基准数据，乘以相应倍数
        if benchmark_data is not None and not benchmark_data.empty:
            # 得到对应业绩比较基准数据
            benchmark_data_series = benchmark_data[[index2 + '_benchmark_lower',
                                                    index2 + '_benchmark_upper']] * number
            # 选取10位小数
            benchmark_data_series = benchmark_data_series.astype('float').round(10)
            # 直接拼接结果
            mid_result = pd.merge(product_data_series, benchmark_data_series, how='left',
                                  left_index=True, right_index=True)
            """
            计算是否低于业绩比较基准下限
            """
            # 判断产品数据和业绩比较基准下限是否为空
            product_empty = mid_result[index].isna()
            benchmark_lower_empty = mid_result[index2 + '_benchmark_lower'].isna()
            # 然后得到判断结果，低于业绩比较基准下限
            mid_result[index + '_below_benchmark_lower'] = (mid_result[index] < mid_result[index2 + '_benchmark_lower']).astype('float')
            # 接着有一项为空的值转为空值
            mid_result.loc[product_empty | benchmark_lower_empty, index + '_below_benchmark_lower'] = np.nan
            # 接着再赋值0和1
            mid_result.loc[mid_result[index + '_below_benchmark_lower'] == 1, index + '_below_benchmark_lower'] = 1
            mid_result.loc[mid_result[index + '_below_benchmark_lower'] == 0, index + '_below_benchmark_lower'] = 0
            """
            计算超出业绩比较基准下限和上限的部分
            """
            # 然后计算超出下限和超出上限的部分
            mid_result[index + '_benchmark_lower_deviation'] = \
                mid_result[index] - mid_result[index2 + '_benchmark_lower']
            mid_result[index + '_benchmark_upper_deviation'] = \
                mid_result[index] - mid_result[index2 + '_benchmark_upper']
        # 如果没有业绩比较基准数据
        else:
            # 设置原始数据
            mid_result = pd.DataFrame(product_data_series, columns=[index])
            # 直接将业绩比较结果赋值为空
            mid_result[index2 + '_benchmark_lower'] = np.nan
            mid_result[index2 + '_benchmark_upper'] = np.nan
            # 直接将新计算的结果赋值为空
            mid_result[index + '_below_benchmark_lower'] = np.nan
            mid_result[index + '_benchmark_lower_deviation'] = np.nan
            mid_result[index + '_benchmark_upper_deviation'] = np.nan
        # 将结果添加到列表里
        result_list.append(mid_result)
    # 拼接结果，横向拼接
    result = pd.concat(result_list, axis=1)
    # 防护旧版本 numpy 的 void() 报错
    return _ensure_no_void_dtype(result)


def Create_Table2(product_data: pd.DataFrame, benchmark_data: pd.DataFrame, number: float = 1.0):
    """
    创建指标表，注意这里不考虑产品信息为空值的情况，这里和Create_Table的区别是增加了业绩比较基准中枢的情况
    :param product_data: DataFrame, 产品数据
    :param benchmark_data: DataFrame, 业绩比较基准数据
    :param number: float, 数据乘以的倍数
    :return: DataFrame, 指标表，每个产品的列，都有6个对应内容，分别为：
            ['产品信息', '业绩比较基准下限', '业绩比较基准上限', '业绩比较基准中枢',
             '是否低于业绩比较基准下限','是否低于业绩比较基准上限','是否低于业绩比较基准中枢',
             '业绩比较基准下限偏差', '业绩比较基准上限偏差', '业绩比较基准中枢偏差']
    """
    # 得到产品数据列名列表
    product_columns_list = product_data.columns.tolist()
    # 初始化使用的结果列表
    result_list = []
    # 循环遍历产品数据
    for index in product_columns_list:
        # 得到对应产品数据，乘以相应倍数
        product_data_series = product_data[index] * number
        # 选取10位小数
        product_data_series = product_data_series.astype('float').round(10)
        # 如果有业绩比较基准数据，乘以相应倍数
        if benchmark_data is not None and not benchmark_data.empty:
            # 得到对应业绩比较基准数据
            benchmark_data_series = benchmark_data[[index + '_benchmark_lower',
                                                    index + '_benchmark_upper',
                                                    index + '_benchmark_middle']] * number
            # 选取10位小数
            benchmark_data_series = benchmark_data_series.astype('float').round(10)
            # 直接拼接结果
            mid_result = pd.merge(product_data_series, benchmark_data_series, how='left',
                                  left_index=True, right_index=True)
            """
            计算是否低于业绩比较基准下限、上限、中枢
            """
            # 判断产品数据和业绩比较基准下限、上限、中枢是否为空
            product_empty = mid_result[index].isna()
            benchmark_lower_empty = mid_result[index + '_benchmark_lower'].isna()
            benchmark_upper_empty = mid_result[index + '_benchmark_upper'].isna()
            benchmark_middle_empty = mid_result[index + '_benchmark_middle'].isna()
            # 然后得到判断结果，低于业绩比较基准下限、上限、中枢
            mid_result[index + '_below_benchmark_lower'] = (mid_result[index] < mid_result[index + '_benchmark_lower']).astype('float')
            mid_result[index + '_below_benchmark_upper'] = (mid_result[index] < mid_result[index + '_benchmark_upper']).astype('float')
            mid_result[index + '_below_benchmark_middle'] = (mid_result[index] < mid_result[index + '_benchmark_middle']).astype('float')
            # 接着有一项为空的值转为空值
            mid_result.loc[product_empty | benchmark_lower_empty, index + '_below_benchmark_lower'] = np.nan
            mid_result.loc[product_empty | benchmark_upper_empty, index + '_below_benchmark_upper'] = np.nan
            mid_result.loc[product_empty | benchmark_middle_empty, index + '_below_benchmark_middle'] = np.nan
            # 接着再赋值0和1
            mid_result.loc[mid_result[index + '_below_benchmark_lower'] == 1, index + '_below_benchmark_lower'] = 1
            mid_result.loc[mid_result[index + '_below_benchmark_lower'] == 0, index + '_below_benchmark_lower'] = 0
            mid_result.loc[mid_result[index + '_below_benchmark_upper'] == 1, index + '_below_benchmark_upper'] = 1
            mid_result.loc[mid_result[index + '_below_benchmark_upper'] == 0, index + '_below_benchmark_upper'] = 0
            mid_result.loc[mid_result[index + '_below_benchmark_middle'] == 1, index + '_below_benchmark_middle'] = 1
            mid_result.loc[mid_result[index + '_below_benchmark_middle'] == 0,
                           index + '_below_benchmark_middle'] = 0
            """
            计算超出业绩比较基准下限、上限、中枢的部分
            """
            # 然后计算超出下限、上限、中枢的部分
            mid_result[index + '_benchmark_lower_deviation'] = \
                mid_result[index] - mid_result[index + '_benchmark_lower']
            mid_result[index + '_benchmark_upper_deviation'] = \
                mid_result[index] - mid_result[index + '_benchmark_upper']
            mid_result[index + '_benchmark_middle_deviation'] = \
                mid_result[index] - mid_result[index + '_benchmark_middle']
        # 如果没有业绩比较基准数据
        else:
            # 设置原始数据
            mid_result = pd.DataFrame(product_data_series, columns=[index])
            # 直接将业绩比较结果赋值为空
            mid_result[index + '_benchmark_lower'] = np.nan
            mid_result[index + '_benchmark_upper'] = np.nan
            mid_result[index + '_benchmark_middle'] = np.nan
            # 直接将新计算的结果赋值为空
            mid_result[index + '_below_benchmark_lower'] = np.nan
            mid_result[index + '_below_benchmark_upper'] = np.nan
            mid_result[index + '_below_benchmark_middle'] = np.nan
            mid_result[index + '_benchmark_lower_deviation'] = np.nan
            mid_result[index + '_benchmark_upper_deviation'] = np.nan
            mid_result[index + '_benchmark_middle_deviation'] = np.nan
        # 将结果添加到列表里
        result_list.append(mid_result)
    # 拼接结果，横向拼接
    result = pd.concat(result_list, axis=1)
    # 防护旧版本 numpy 的 void() 报错
    return _ensure_no_void_dtype(result)


def Create_Table3(product_data: pd.DataFrame, benchmark_data: pd.DataFrame, number: float = 1.0):
    """
    创建指标表，注意这里不考虑产品信息为空值的情况，这里和Create_Table2的区别是补充了Create_Table里面没有的指标
                例如：业绩比较基准中枢情况、是否低于业绩比较基准上限、是否低于业绩比较基准中枢、业绩比较基准中枢偏差
    :param product_data: DataFrame, 产品数据
    :param benchmark_data: DataFrame, 业绩比较基准数据
    :param number: float, 数据乘以的倍数
    :return: DataFrame, 指标表，每个产品的列，都有6个对应内容，分别为：
            ['业绩比较基准中枢', '是否低于业绩比较基准上限',
             '是否低于业绩比较基准中枢', '业绩比较基准中枢偏差']
    """
    # 得到产品数据列名列表
    product_columns_list = product_data.columns.tolist()
    # 初始化使用的结果列表
    result_list = []
    # 循环遍历产品数据
    for index in product_columns_list:
        # 得到对应产品数据，乘以相应倍数
        product_data_series = product_data[index] * number
        # 选取10位小数
        product_data_series = product_data_series.astype('float').round(10)
        # 如果使用的指标里有before_fixed_fee，进行替换
        index2 = index.replace('_before_fixed_fee', '')
        # 如果有业绩比较基准数据，乘以相应倍数
        if benchmark_data is not None and not benchmark_data.empty:
            # 得到对应业绩比较基准数据
            benchmark_data_series = benchmark_data[[index2 + '_benchmark_lower',
                                                    index2 + '_benchmark_upper',
                                                    index2 + '_benchmark_middle']] * number
            # 选取10位小数
            benchmark_data_series = benchmark_data_series.astype('float').round(10)
            # 直接拼接结果
            mid_result = pd.merge(product_data_series, benchmark_data_series, how='left',
                                  left_index=True, right_index=True)
            """
            计算是否低于业绩比较基准下限、上限、中枢
            """
            # 判断产品数据和业绩比较基准下限是否为空
            product_empty = mid_result[index].isna()
            benchmark_upper_empty = mid_result[index2 + '_benchmark_upper'].isna()
            benchmark_middle_empty = mid_result[index2 + '_benchmark_middle'].isna()
            # 然后得到判断结果，低于业绩比较基准上限和中枢
            mid_result[index + '_below_benchmark_upper'] = (mid_result[index] < mid_result[index2 + '_benchmark_upper']).astype('float')
            mid_result[index + '_below_benchmark_middle'] = (mid_result[index] < mid_result[index2 + '_benchmark_middle']).astype('float')
            # 接着有一项为空的值转为空值
            mid_result.loc[product_empty | benchmark_upper_empty, index + '_below_benchmark_upper'] = np.nan
            mid_result.loc[product_empty | benchmark_middle_empty, index + '_below_benchmark_middle'] = np.nan
            # 接着再赋值0和1
            mid_result.loc[mid_result[index + '_below_benchmark_upper'] == 1, index + '_below_benchmark_upper'] = 1
            mid_result.loc[mid_result[index + '_below_benchmark_upper'] == 0, index + '_below_benchmark_upper'] = 0
            mid_result.loc[mid_result[index + '_below_benchmark_middle'] == 1, index + '_below_benchmark_middle'] = 1
            mid_result.loc[mid_result[index + '_below_benchmark_middle'] == 0,
                           index + '_below_benchmark_middle'] = 0
            """
            计算超出业绩比较基准下限、上限、中枢的部分
            """
            # 然后计算超出中枢的部分
            mid_result[index + '_benchmark_middle_deviation'] = \
                mid_result[index] - mid_result[index2 + '_benchmark_middle']
            # 然后去掉多余的列，例如产品的数据和业绩比较基准下限、上限、中枢的部分
            mid_result.drop([index, index2 + '_benchmark_lower', index2 + '_benchmark_upper'], axis=1, inplace=True)
        # 如果没有业绩比较基准数据
        else:
            # 设置原始数据
            mid_result = pd.DataFrame(columns=[index2 + '_benchmark_middle',
                                               index + '_below_benchmark_upper',
                                               index + '_below_benchmark_middle',
                                               index + '_benchmark_middle_deviation'])
        # 将结果添加到列表里
        result_list.append(mid_result)
    # 拼接结果，横向拼接
    result = pd.concat(result_list, axis=1)
    # 防护旧版本 numpy 的 void() 报错
    return _ensure_no_void_dtype(result)


def Use_Collumn_Result(data: pd.DataFrame, name: list):
    """
    判断是否为空数据，如果为空，则返回对应的空结果，
    :param data: DataFrame, 原始数据
    :param name: list->str, 使用的列名列表
    :return: DataFrame, 如果原先为空值，则返回空结果，否则从原有数据中取出相应列
    """
    # 判断是否为空数据
    if data is None or data.empty:
        # 返回空结果
        return mydb_module.Return_Empty_Result(columns_list=name)
    # 如果数据不为空
    else:
        # 判断具体列名是否在数据中
        if all(x in data.columns for x in name):
            # 如果都在，则直接返回相应列
            return data[name].astype('float').copy()
        # 如果有不在的数据，则返回空结果
        else:
            # 返回空结果
            return mydb_module.Return_Empty_Result(columns_list=name)


def Create_Accumulated_Return_Table(db_info: DataBase_Info_module.DataBaseInfo, accumulated_return: pd.DataFrame,
                                    accumulated_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建累计收益率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param accumulated_return: DataFrame, index是日期序列，和daily_growth一致
                            columns包含了11列结果：
                            ['seven_day_accumulated_return', 'month_accumulated_return',
                             'quarter_accumulated_return', 'half_accumulated_return',
                             'one_year_accumulated_return', 'two_year_accumulated_return',
                             'three_year_accumulated_return', 'this_month_accumulated_return',
                             'this_quarter_accumulated_return', 'this_year_accumulated_return',
                             'establishment_accumulated_return']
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
    :return: DataFrame, 累计收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['accumulated_return',
                    'accumulated_return_benchmark_lower',
                    'accumulated_return_benchmark_upper',
                    'accumulated_return_below_benchmark_lower',
                    'accumulated_return_benchmark_lower_deviation',
                    'accumulated_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list = Return_Empty_Result_List(index='_accumulated_return', period_list=period_list)
    # 如果累计收益率为空
    if accumulated_return is None or accumulated_return.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=accumulated_return_benchmark,
                                           columns_list=columns_list, number=100)
    # 如果累计收益率不为空
    else:
        # 删除本月以来的累计收益率
        use_accumulated_return = accumulated_return.drop(['this_month_accumulated_return'], axis=1)
        # 如果业绩比较基准累计收益率为空
        if accumulated_return_benchmark is None or accumulated_return_benchmark.empty:
            # 设置业绩比较基准列名列表
            use_accumulated_return_benchmark_columns = \
                [x + '_accumulated_return_benchmark_lower' for x in period_list] + [
                    x + '_accumulated_return_benchmark_upper' for x in period_list]
            # 设置空的业绩比较基准数据
            use_accumulated_return_benchmark = pd.DataFrame(columns=use_accumulated_return_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_accumulated_return_benchmark = accumulated_return_benchmark.copy()
            # 删除结果
            use_accumulated_return_benchmark = use_accumulated_return_benchmark.drop(
                ['this_month_accumulated_return_benchmark_lower',
                 'this_month_accumulated_return_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_accumulated_return,
                                   benchmark_data=use_accumulated_return_benchmark, number=100)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Annualized_Simple_Return_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                          annualized_simple_return: pd.DataFrame,
                                          annualized_simple_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建年化单利收益率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param annualized_simple_return: DataFrame, 年化单利收益率，index是日期序列，
            columns包含了11列结果：
            ['seven_day_annualized_simple_return', 'month_annualized_simple_return',
            'quarter_annualized_simple_return', 'half_annualized_simple_return',
            'one_year_annualized_simple_return', 'two_year_annualized_simple_return',
            'three_year_annualized_simple_return',  'this_month_annualized_simple_return',
            'this_quarter_annualized_simple_return', 'this_year_annualized_simple_return',
            'establishment_annualized_simple_return']
    :param annualized_simple_return_benchmark: DataFrame, 年化单利收益率，index是日期序列，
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
    :return: DataFrame, 年化单利收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_simple_return',
                    'annualized_simple_return_benchmark_lower',
                    'annualized_simple_return_benchmark_upper',
                    'annualized_simple_return_below_benchmark_lower',
                    'annualized_simple_return_benchmark_lower_deviation',
                    'annualized_simple_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list = Return_Empty_Result_List(index='_annualized_simple_return', period_list=period_list)
    # 如果年化单利收益率为空
    if annualized_simple_return is None or annualized_simple_return.empty:
        """
        对这部分进行改造，要求即便没有产品净值的相关结果，也需要计算业绩比较基准的结果
        """
        # 如果业绩比较基准的年化单利收益率也为空，则直接返回空结果
        if annualized_simple_return_benchmark is None or annualized_simple_return_benchmark.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 需要以产品成立日、到期日来裁剪业绩比较基准的日期区间，
        # 如果产品登记编码维度的开始日期为空，说明底层数据缺失，需要明确报错，便于数据组补数
        if pd.isnull(db_info.product_start_date):
            raise ValueError('错误内容：产品登记编码维度的开始日期为空，属于底层数据缺失！\n'
                             '缺少数据字段：lh_dc_wealth_product_schedule.actual_start_date'
                             '（产品登记编码维度的开始日期，product_start_date）\n'
                             '报错位置：请检查Create_Table_module.py中Create_Annualized_Simple_Return_Table函数！\n'
                             '问题产品：{}'.format(db_info.product_id))
        # 产品侧无数据、仅业绩比较基准有数据时，统一走 Create_Product_Empty_Result
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=annualized_simple_return_benchmark,
                                           columns_list=columns_list, number=100)
    # 如果年化单利收益率不为空
    else:
        # 删除本月以来的年化单利收益率
        use_annualized_simple_return = annualized_simple_return.drop(['this_month_annualized_simple_return'], axis=1)
        # 如果业绩比较基准年化单利收益率为空
        if annualized_simple_return_benchmark is None or annualized_simple_return_benchmark.empty:
            # 设置业绩比较基准列名列表
            use_annualized_simple_return_benchmark_columns = (
                    [x + '_annualized_simple_return_benchmark_lower' for x in period_list]
                    + [x + '_annualized_simple_return_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_annualized_simple_return_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_annualized_simple_return_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_annualized_simple_return_benchmark = annualized_simple_return_benchmark.copy()
            # 删除结果
            use_annualized_simple_return_benchmark = use_annualized_simple_return_benchmark.drop(
                ['this_month_annualized_simple_return_benchmark_lower',
                 'this_month_annualized_simple_return_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_annualized_simple_return,
                                   benchmark_data=use_annualized_simple_return_benchmark, number=100)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Annualized_Compound_Return_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                            annualized_compound_return: pd.DataFrame,
                                            annualized_compound_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建年化复利收益率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param annualized_compound_return: DataFrame, 年化复利收益率，index是日期序列，
            columns包含了11列结果：
            ['seven_day_annualized_compound_return', 'month_annualized_compound_return',
            'quarter_annualized_compound_return', 'half_annualized_compound_return',
            'one_year_annualized_compound_return', 'two_year_annualized_compound_return',
            'three_year_annualized_compound_return',  'this_month_annualized_compound_return',
            'this_quarter_annualized_compound_return', 'this_year_annualized_compound_return',
            'establishment_annualized_compound_return']
    :param annualized_compound_return_benchmark: DataFrame, 年化复利收益率，index是日期序列，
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
    :return: DataFrame, 年化复利收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_compound_return',
                    'annualized_compound_return_benchmark_lower',
                    'annualized_compound_return_benchmark_upper',
                    'annualized_compound_return_below_benchmark_lower',
                    'annualized_compound_return_benchmark_lower_deviation',
                    'annualized_compound_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list = Return_Empty_Result_List(index='_annualized_compound_return', period_list=period_list)
    # 如果年化复利收益率为空
    if annualized_compound_return is None or annualized_compound_return.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=annualized_compound_return_benchmark,
                                           columns_list=columns_list, number=100)
    # 如果年化复利收益率不为空
    else:
        # 删除多余的年化复利收益率
        use_annualized_compound_return = annualized_compound_return.drop(['this_month_annualized_compound_return'],
                                                                         axis=1)
        # 如果业绩比较基准年化复利收益率为空
        if annualized_compound_return_benchmark is None or annualized_compound_return_benchmark.empty:
            # 设置业绩比较基准列名列表
            use_annualized_compound_return_benchmark_columns = (
                    [x + '_annualized_compound_return_benchmark_lower' for x in period_list]
                    + [x + '_annualized_compound_return_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_annualized_compound_return_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_annualized_compound_return_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_annualized_compound_return_benchmark = annualized_compound_return_benchmark.copy()
            # 删除多余列
            use_annualized_compound_return_benchmark = use_annualized_compound_return_benchmark.drop(
                ['this_month_annualized_compound_return_benchmark_lower',
                 'this_month_annualized_compound_return_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_annualized_compound_return,
                                   benchmark_data=use_annualized_compound_return_benchmark, number=100)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Annualized_Daily_Return_Table(db_info, daily_growth: pd.Series, daily_growth_benchmark: pd.DataFrame):
    """
    创建每日年化收益率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param daily_growth: Series, 每日增长率，name是daily_growth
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
    :return: DataFrame, 每日年化收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_simple_daily_return',
                    'annualized_simple_daily_return_benchmark_lower',
                    'annualized_simple_daily_return_benchmark_upper',
                    'annualized_simple_daily_return_benchmark_middle',
                    'annualized_simple_daily_return_below_benchmark_lower',
                    'annualized_simple_daily_return_below_benchmark_upper',
                    'annualized_simple_daily_return_below_benchmark_middle',
                    'annualized_simple_daily_return_benchmark_lower_deviation',
                    'annualized_simple_daily_return_benchmark_upper_deviation',
                    'annualized_simple_daily_return_benchmark_middle_deviation',
                    'annualized_compound_daily_return',
                    'annualized_compound_daily_return_benchmark_lower',
                    'annualized_compound_daily_return_benchmark_upper',
                    'annualized_compound_daily_return_benchmark_middle',
                    'annualized_compound_daily_return_below_benchmark_lower',
                    'annualized_compound_daily_return_below_benchmark_upper',
                    'annualized_compound_daily_return_below_benchmark_middle',
                    'annualized_compound_daily_return_benchmark_lower_deviation',
                    'annualized_compound_daily_return_benchmark_upper_deviation',
                    'annualized_compound_daily_return_benchmark_middle_deviation',]
            分别对应的是单利和复利的每日年化收益率，与业绩比较基准下限、上限、中枢来对比
    """
    # 初始化字段列表
    columns_list = ['product_id', 'calculate_date',
                    'annualized_simple_daily_return',
                    'annualized_simple_daily_return_benchmark_lower',
                    'annualized_simple_daily_return_benchmark_upper',
                    'annualized_simple_daily_return_benchmark_middle',
                    'annualized_simple_daily_return_below_benchmark_lower',
                    'annualized_simple_daily_return_below_benchmark_upper',
                    'annualized_simple_daily_return_below_benchmark_middle',
                    'annualized_simple_daily_return_benchmark_lower_deviation',
                    'annualized_simple_daily_return_benchmark_upper_deviation',
                    'annualized_simple_daily_return_benchmark_middle_deviation',
                    'annualized_compound_daily_return',
                    'annualized_compound_daily_return_benchmark_lower',
                    'annualized_compound_daily_return_benchmark_upper',
                    'annualized_compound_daily_return_benchmark_middle',
                    'annualized_compound_daily_return_below_benchmark_lower',
                    'annualized_compound_daily_return_below_benchmark_upper',
                    'annualized_compound_daily_return_below_benchmark_middle',
                    'annualized_compound_daily_return_benchmark_lower_deviation',
                    'annualized_compound_daily_return_benchmark_upper_deviation',
                    'annualized_compound_daily_return_benchmark_middle_deviation',
                    'valid', 'create_time', 'update_time']
    # 如果每日增长率为空
    if daily_growth is None or daily_growth.empty:
        # 如果业绩比较基准每日增长率为空
        if daily_growth_benchmark is None or daily_growth_benchmark.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果不为空，构造年化的业绩比较基准数据
        else:
            annualized_simple_return_benchmark = daily_growth_benchmark[['daily_growth_benchmark_lower',
                                                                         'daily_growth_benchmark_upper']] * 365
            annualized_compound_return_benchmark = (1 + daily_growth_benchmark[['daily_growth_benchmark_lower',
                                                                                'daily_growth_benchmark_upper']]) ** 365 - 1
            # 调整列名
            annualized_simple_return_benchmark.columns = ['annualized_simple_daily_return_benchmark_lower',
                                                          'annualized_simple_daily_return_benchmark_upper']
            annualized_compound_return_benchmark.columns = ['annualized_compound_daily_return_benchmark_lower',
                                                            'annualized_compound_daily_return_benchmark_upper']
            # 新建一列作为业绩比较基准的中枢
            annualized_simple_return_benchmark['annualized_simple_daily_return_benchmark_middle'] = \
                (annualized_simple_return_benchmark['annualized_simple_daily_return_benchmark_lower']
                 + annualized_simple_return_benchmark['annualized_simple_daily_return_benchmark_upper']) / 2
            annualized_compound_return_benchmark['annualized_compound_daily_return_benchmark_middle'] = \
                (annualized_compound_return_benchmark['annualized_compound_daily_return_benchmark_lower']
                 + annualized_compound_return_benchmark['annualized_compound_daily_return_benchmark_upper']) / 2
            use_annualized_daily_return_benchmark = pd.concat([annualized_simple_return_benchmark,
                                                               annualized_compound_return_benchmark], axis=1)
            return Create_Product_Empty_Result(db_info=db_info,
                                               benchmark_data=use_annualized_daily_return_benchmark,
                                               columns_list=columns_list, number=100)
    # 如果每日增长率不为空
    else:
        # 每日年化收益率，年化结果=乘以365
        annualized_simple_daily_return = daily_growth * 365
        annualized_compound_daily_return = (1 + daily_growth) ** 365 - 1
        # 拼接结果
        use_annualized_daily_return = pd.concat([annualized_simple_daily_return,
                                                 annualized_compound_daily_return], axis=1)
        # 修改列名
        use_annualized_daily_return.columns = ['annualized_simple_daily_return', 'annualized_compound_daily_return']
        # 如果业绩比较基准每日增长率为空
        if daily_growth_benchmark is None or daily_growth_benchmark.empty:
            # 设置业绩比较基准列名列表
            use_annualized_daily_return_benchmark_column = ['annualized_simple_daily_return_benchmark_lower',
                                                            'annualized_simple_daily_return_benchmark_upper',
                                                            'annualized_simple_daily_return_benchmark_middle',
                                                            'annualized_compound_daily_return_benchmark_lower',
                                                            'annualized_compound_daily_return_benchmark_upper',
                                                            'annualized_compound_daily_return_benchmark_middle']
            # 设置空的业绩比较基准数据
            use_annualized_daily_return_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_annualized_daily_return_benchmark_column)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果，年化结果=乘以365
            annualized_simple_return_benchmark = daily_growth_benchmark[['daily_growth_benchmark_lower',
                                                                         'daily_growth_benchmark_upper']] * 365
            annualized_compound_return_benchmark = (1 + daily_growth_benchmark[['daily_growth_benchmark_lower',
                                                                                'daily_growth_benchmark_upper']]) ** 365 - 1
            # 调整列名
            annualized_simple_return_benchmark.columns = ['annualized_simple_daily_return_benchmark_lower',
                                                          'annualized_simple_daily_return_benchmark_upper']
            annualized_compound_return_benchmark.columns = ['annualized_compound_daily_return_benchmark_lower',
                                                            'annualized_compound_daily_return_benchmark_upper']
            # 新建一列作为业绩比较基准的中枢
            annualized_simple_return_benchmark['annualized_simple_daily_return_benchmark_middle'] = \
                (annualized_simple_return_benchmark['annualized_simple_daily_return_benchmark_lower']
                 + annualized_simple_return_benchmark['annualized_simple_daily_return_benchmark_upper']) / 2
            annualized_compound_return_benchmark['annualized_compound_daily_return_benchmark_middle'] = \
                (annualized_compound_return_benchmark['annualized_compound_daily_return_benchmark_lower']
                 + annualized_compound_return_benchmark['annualized_compound_daily_return_benchmark_upper']) / 2
            # 拼接结果
            use_annualized_daily_return_benchmark = pd.concat([annualized_simple_return_benchmark,
                                                               annualized_compound_return_benchmark], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table2(product_data=use_annualized_daily_return,
                                   benchmark_data=use_annualized_daily_return_benchmark, number=100)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Max_Drawdown_Time_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                   max_drawdown: pd.DataFrame) -> pd.DataFrame:
    """
    创建最大回撤时间表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param max_drawdown: DataFrame, 最大回撤，index是日期序列，和daily_growth一致
                        columns包含了44列结果：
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
    :return: DataFrame,  最大回撤时间表，index是日期序列，和daily_growth一致
            列名为['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']，其中**和最大回撤的列名一致
    """
    # 初始化字段列表
    columns_list = ['seven_day_max_drawdown', 'seven_day_max_drawdown_start_date', 'seven_day_max_drawdown_end_date',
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
    # 如果最大回撤为空
    if max_drawdown is None or max_drawdown.empty:
        # 返回空结果
        return mydb_module.Return_Empty_Result(
            columns_list=['product_id', 'calculate_date'] + columns_list + ['valid', 'create_time', 'update_time'])
    # 如果最大回撤不为空
    else:
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=max_drawdown)
        return result


def Create_Max_Drawdown_Table(db_info: DataBase_Info_module.DataBaseInfo, max_drawdown: pd.DataFrame,
                              max_drawdown_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建最大回撤表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param max_drawdown: DataFrame, 最大回撤，index是日期序列，和daily_growth一致
                        columns包含了44列结果：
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
    :param max_drawdown_benchmark: DataFrame, 业绩比较基准的最大回撤
            columns是['seven_day_max_drawdown_benchmark_lower', 'month_max_drawdown_benchmark_lower',
            'quarter_max_drawdown_benchmark_lower', 'half_max_drawdown_benchmark_lower',
            'one_year_max_drawdown_benchmark_lower', 'two_year_max_drawdown_benchmark_lower',
            'three_year_max_drawdown_benchmark_lower', 'this_month_max_drawdown_benchmark_lower',
            'this_quarter_max_drawdown_benchmark_lower', 'this_year_max_drawdown_benchmark_lower',
            'establishment_max_drawdown_benchmark_lower',
            'seven_day_max_drawdown_benchmark_upper', 'month_max_drawdown_benchmark_upper',
            'quarter_max_drawdown_benchmark_upper', 'half_max_drawdown_benchmark_upper',
            'one_year_max_drawdown_benchmark_upper', 'two_year_max_drawdown_benchmark_upper',
            'three_year_max_drawdown_benchmark_upper', 'this_month_max_drawdown_benchmark_upper',
            'this_quarter_max_drawdown_benchmark_upper', 'this_year_max_drawdown_benchmark_upper',
            'establishment_max_drawdown_benchmark_upper']
    :return: DataFrame, 最大回撤表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_daily_return',
                    'annualized_daily_return_benchmark_lower',
                    'annualized_daily_return_benchmark_upper',
                    'annualized_daily_return_below_benchmark_lower',
                    'annualized_daily_return_benchmark_lower_deviation',
                    'annualized_daily_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list = Return_Empty_Result_List(index='_max_drawdown', period_list=period_list)
    # 如果最大回撤为空
    if max_drawdown is None or max_drawdown.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=max_drawdown_benchmark,
                                           columns_list=columns_list, number=1)
    # 如果最大回撤不为空
    else:
        # 选取其中最大回撤数值部分的结果
        use_max_drawdown = max_drawdown[[x + '_max_drawdown' for x in period_list]].copy()
        # 如果业绩比较基准最大回撤为空
        if max_drawdown_benchmark is None or max_drawdown_benchmark.empty:
            # 设置业绩比较基准列名列表
            use_max_drawdown_benchmark_columns = (
                    [x + '_max_drawdown_benchmark_lower' for x in period_list]
                    + [x + '_max_drawdown_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_max_drawdown_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_max_drawdown_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_max_drawdown_benchmark = max_drawdown_benchmark.copy()
            # 删除多余列
            use_max_drawdown_benchmark = use_max_drawdown_benchmark.drop(
                ['this_month_max_drawdown_benchmark_lower',
                 'this_month_max_drawdown_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_max_drawdown, benchmark_data=use_max_drawdown_benchmark, number=1)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Volatility_Seven_Day_Basis_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                            volatility_seven_day_basis: pd.DataFrame,
                                            volatility_benchmark_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    创建以7日年化单利收益率为基础的波动率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param volatility_seven_day_basis: DataFrame, 波动率，index是日期序列，和daily_growth一致
                                    columns包含了11列结果：
                                    ['seven_day_volatility', 'month_volatility',
                                     'quarter_volatility', 'half_volatility',
                                     'one_year_volatility', 'two_year_volatility',
                                     'three_year_volatility', 'this_month_volatility',
                                     'this_quarter_volatility', 'this_year_volatility',
                                     'establishment_volatility']
    :param volatility_benchmark_seven_day_basis: DataFrame, 业绩比较基准的波动率
                                columns包含了22列结果：
                                ['seven_day_volatility_benchmark_lower', 'month_volatility_benchmark_lower',
                                 'quarter_volatility_benchmark_lower', 'half_volatility_benchmark_lower',
                                 'one_year_volatility_benchmark_lower', 'two_year_volatility_benchmark_lower',
                                 'three_year_volatility_benchmark_lower', 'this_month_volatility_benchmark_lower',
                                 'this_quarter_volatility_benchmark_lower', 'this_year_volatility_benchmark_lower',
                                 'establishment_volatility_benchmark_lower',
                                 'seven_day_volatility_benchmark_upper', 'month_volatility_benchmark_upper',
                                 'quarter_volatility_benchmark_upper', 'half_volatility_benchmark_upper',
                                 'one_year_volatility_benchmark_upper', 'two_year_volatility_benchmark_upper',
                                 'three_year_volatility_benchmark_upper', 'this_month_volatility_benchmark_upper',
                                 'this_quarter_volatility_benchmark_upper', 'this_year_volatility_benchmark_upper',
                                 'establishment_volatility_benchmark_upper']
    :return: DataFrame, 7日年化单利收益率为基础的波动率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_daily_return',
                    'annualized_daily_return_benchmark_lower',
                    'annualized_daily_return_benchmark_upper',
                    'annualized_daily_return_below_benchmark_lower',
                    'annualized_daily_return_benchmark_lower_deviation',
                    'annualized_daily_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list = Return_Empty_Result_List(index='_volatility', period_list=period_list)
    # 如果波动率为空
    if volatility_seven_day_basis is None or volatility_seven_day_basis.empty:
        return Create_Product_Empty_Result(db_info=db_info,
                                           benchmark_data=volatility_benchmark_seven_day_basis,
                                           columns_list=columns_list, number=1)
    # 如果波动率不为空
    else:
        # 删除多余的波动率
        use_volatility = volatility_seven_day_basis.drop(['seven_day_volatility', 'this_month_volatility'], axis=1)
        # 如果业绩比较基准波动率为空
        if volatility_benchmark_seven_day_basis is None or volatility_benchmark_seven_day_basis.empty:
            # 设置业绩比较基准列名列表
            use_volatility_benchmark_columns = [x + '_volatility_benchmark_lower' for x in period_list] \
                                               + [x + '_volatility_benchmark_upper' for x in period_list]
            # 设置空的业绩比较基准数据
            use_volatility_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_volatility_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_volatility_benchmark = volatility_benchmark_seven_day_basis.copy()
            # 删除多余列
            use_volatility_benchmark = use_volatility_benchmark.drop(
                ['seven_day_volatility_benchmark_lower',
                 'seven_day_volatility_benchmark_upper',
                 'this_month_volatility_benchmark_lower',
                 'this_month_volatility_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_volatility, benchmark_data=use_volatility_benchmark, number=1)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Downward_Volatility_Seven_Day_Basis_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                                     downward_volatility_seven_day_basis: pd.DataFrame,
                                                     downward_volatility_benchmark_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    创建以7日年化单利收益率为基础的下行波动率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param downward_volatility_seven_day_basis: DataFrame, 下行波动率，index是日期序列，和daily_growth一致
                                    columns包含了11列结果：
                                    ['seven_day_downward_downward_volatility', 'month_downward_volatility',
                                     'quarter_downward_volatility', 'half_downward_volatility',
                                     'one_year_downward_volatility', 'two_year_downward_volatility',
                                     'three_year_downward_volatility', 'this_month_downward_volatility',
                                     'this_quarter_downward_volatility', 'this_year_downward_volatility',
                                     'establishment_downward_volatility']
    :param downward_volatility_benchmark_seven_day_basis: DataFrame, 业绩比较基准的下行波动率
                                columns包含了22列结果：
                                ['seven_day_downward_volatility_benchmark_lower', 'month_downward_volatility_benchmark_lower',
                                 'quarter_downward_volatility_benchmark_lower', 'half_downward_volatility_benchmark_lower',
                                 'one_year_downward_volatility_benchmark_lower', 'two_year_downward_volatility_benchmark_lower',
                                 'three_year_downward_volatility_benchmark_lower', 'this_month_downward_volatility_benchmark_lower',
                                 'this_quarter_downward_volatility_benchmark_lower', 'this_year_downward_volatility_benchmark_lower',
                                 'establishment_downward_volatility_benchmark_lower',
                                 'seven_day_downward_volatility_benchmark_upper', 'month_downward_volatility_benchmark_upper',
                                 'quarter_downward_volatility_benchmark_upper', 'half_downward_volatility_benchmark_upper',
                                 'one_year_downward_volatility_benchmark_upper', 'two_year_downward_volatility_benchmark_upper',
                                 'three_year_downward_volatility_benchmark_upper', 'this_month_downward_volatility_benchmark_upper',
                                 'this_quarter_downward_volatility_benchmark_upper', 'this_year_downward_volatility_benchmark_upper',
                                 'establishment_downward_volatility_benchmark_upper']
    :return: DataFrame, 7日年化单利收益率为基础的下行波动率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_daily_return',
                    'annualized_daily_return_benchmark_lower',
                    'annualized_daily_return_benchmark_upper',
                    'annualized_daily_return_below_benchmark_lower',
                    'annualized_daily_return_benchmark_lower_deviation',
                    'annualized_daily_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list = Return_Empty_Result_List(index='_downward_volatility', period_list=period_list)
    # 如果下行波动率为空
    if downward_volatility_seven_day_basis is None or downward_volatility_seven_day_basis.empty:
        return Create_Product_Empty_Result(db_info=db_info,
                                           benchmark_data=downward_volatility_benchmark_seven_day_basis,
                                           columns_list=columns_list, number=1)
    # 如果下行波动率不为空
    else:
        # 删除多余的下行波动率
        use_downward_volatility = downward_volatility_seven_day_basis.drop(
            ['seven_day_downward_volatility', 'this_month_downward_volatility'], axis=1)
        # 如果业绩比较基准下行波动率为空
        if downward_volatility_benchmark_seven_day_basis is None or downward_volatility_benchmark_seven_day_basis.empty:
            # 设置业绩比较基准列名列表
            use_downward_volatility_benchmark_columns = (
                    [x + '_downward_volatility_benchmark_lower' for x in period_list]
                    + [x + '_downward_volatility_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_downward_volatility_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_downward_volatility_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_downward_volatility_benchmark = downward_volatility_benchmark_seven_day_basis.copy()
            # 删除多余列
            use_downward_volatility_benchmark = use_downward_volatility_benchmark.drop(
                ['seven_day_downward_volatility_benchmark_lower',
                 'seven_day_downward_volatility_benchmark_upper',
                 'this_month_downward_volatility_benchmark_lower',
                 'this_month_downward_volatility_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_downward_volatility,
                                   benchmark_data=use_downward_volatility_benchmark, number=1)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Skewness_Seven_Day_Basis_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                          skewness_seven_day_basis: pd.DataFrame,
                                          skewness_benchmark_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    创建以7日年化单利收益率为基础的偏度表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param skewness_seven_day_basis: DataFrame, 偏度，index是日期序列，和daily_growth一致
                                    columns包含了11列结果：
                                    ['seven_day_skewness', 'month_skewness',
                                     'quarter_skewness', 'half_skewness',
                                     'one_year_skewness', 'two_year_skewness',
                                     'three_year_skewness', 'this_month_skewness',
                                     'this_quarter_skewness', 'this_year_skewness',
                                     'establishment_skewness']
    :param skewness_benchmark_seven_day_basis: DataFrame, 业绩比较基准的偏度
                                columns包含了22列：
                                ['seven_day_skewness_benchmark_lower', 'month_skewness_benchmark_lower',
                                 'quarter_skewness_benchmark_lower', 'half_skewness_benchmark_lower',
                                 'one_year_skewness_benchmark_lower', 'two_year_skewness_benchmark_lower',
                                 'three_year_skewness_benchmark_lower', 'this_month_skewness_benchmark_lower',
                                 'this_quarter_skewness_benchmark_lower', 'this_year_skewness_benchmark_lower',
                                 'establishment_skewness_benchmark_lower',
                                 'seven_day_skewness_benchmark_upper', 'month_skewness_benchmark_upper',
                                 'quarter_skewness_benchmark_upper', 'half_skewness_benchmark_upper',
                                 'one_year_skewness_benchmark_upper', 'two_year_skewness_benchmark_upper',
                                 'three_year_skewness_benchmark_upper', 'this_month_skewness_benchmark_upper',
                                 'this_quarter_skewness_benchmark_upper', 'this_year_skewness_benchmark_upper',
                                 'establishment_skewness_benchmark_upper']
    :return: DataFrame, 7日年化单利收益率为基础的偏度表，index是日期，
             columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['skewness_seven_day_basis',
                    'skewness_seven_day_basis_benchmark_lower',
                    'skewness_seven_day_basis_benchmark_upper',
                    'skewness_seven_day_basis_below_benchmark_lower',
                    'skewness_seven_day_basis_benchmark_lower_deviation',
                    'skewness_seven_day_basis_benchmark_upper_deviation']
            分别对应的是表1：近7日、近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list1 = Return_Empty_Result_List(index='_skewness', period_list=period_list[:4])
    columns_list2 = Return_Empty_Result_List(index='_skewness', period_list=period_list[4:7])
    columns_list3 = Return_Empty_Result_List(index='_skewness', period_list=period_list[7:])
    # 如果偏度为空
    if skewness_seven_day_basis is None or skewness_seven_day_basis.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=skewness_benchmark_seven_day_basis,
                                           columns_list=columns_list1, number=1), \
            Create_Product_Empty_Result(db_info=db_info, benchmark_data=skewness_benchmark_seven_day_basis,
                                        columns_list=columns_list2, number=1), \
            Create_Product_Empty_Result(db_info=db_info, benchmark_data=skewness_benchmark_seven_day_basis,
                                        columns_list=columns_list3, number=1)

    # 如果偏度不为空
    else:
        # 删除多余的偏度
        use_skewness = skewness_seven_day_basis.drop(['this_month_skewness'], axis=1)
        # 如果业绩比较基准偏度为空
        if skewness_benchmark_seven_day_basis is None or skewness_benchmark_seven_day_basis.empty:
            # 设置业绩比较基准列名列表
            use_skewness_benchmark_columns = (
                    [x + '_annualized_compound_return_benchmark_lower' for x in period_list]
                    + [x + '_annualized_compound_return_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_skewness_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_skewness_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_skewness_benchmark = skewness_benchmark_seven_day_basis.copy()
            # 删除多余列
            use_skewness_benchmark = use_skewness_benchmark.drop(
                ['this_month_skewness_benchmark_lower', 'this_month_skewness_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_skewness, benchmark_data=use_skewness_benchmark, number=1)
        # 补充常见的列
        result1 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, :24])
        result2 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 24:42])
        result3 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 42:])
        return result1, result2, result3


def Create_Kurtosis_Seven_Day_Basis_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                          kurtosis_seven_day_basis: pd.DataFrame,
                                          kurtosis_benchmark_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    创建以7日年化单利收益率为基础的峰度表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param kurtosis_seven_day_basis: DataFrame, 峰度，index是日期序列，和daily_growth一致
                                    columns包含了11列结果：
                                    ['seven_day_kurtosis', 'month_kurtosis',
                                     'quarter_kurtosis', 'half_kurtosis',
                                     'one_year_kurtosis', 'two_year_kurtosis',
                                     'three_year_kurtosis', 'this_month_kurtosis',
                                     'this_quarter_kurtosis', 'this_year_kurtosis',
                                     'establishment_kurtosis']
    :param kurtosis_benchmark_seven_day_basis: DataFrame, 业绩比较基准的峰度
                                columns是['seven_day_kurtosis_benchmark_lower', 'month_kurtosis_benchmark_lower',
                                'quarter_kurtosis_benchmark_lower', 'half_kurtosis_benchmark_lower',
                                'one_year_kurtosis_benchmark_lower', 'two_year_kurtosis_benchmark_lower',
                                'three_year_kurtosis_benchmark_lower', 'this_month_kurtosis_benchmark_lower',
                                'this_quarter_kurtosis_benchmark_lower', 'this_year_kurtosis_benchmark_lower',
                                'establishment_kurtosis_benchmark_lower',
                                'seven_day_kurtosis_benchmark_upper', 'month_kurtosis_benchmark_upper',
                                'quarter_kurtosis_benchmark_upper', 'half_kurtosis_benchmark_upper',
                                'one_year_kurtosis_benchmark_upper', 'two_year_kurtosis_benchmark_upper',
                                'three_year_kurtosis_benchmark_upper', 'this_month_kurtosis_benchmark_upper',
                                'this_quarter_kurtosis_benchmark_upper', 'this_year_kurtosis_benchmark_upper',
                                'establishment_kurtosis_benchmark_upper']
    :return: DataFrame, 7日年化单利收益率为基础的峰度表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['kurtosis_seven_day_basis',
                    'kurtosis_seven_day_basis_benchmark_lower',
                    'kurtosis_seven_day_basis_benchmark_upper',
                    'kurtosis_seven_day_basis_below_benchmark_lower',
                    'kurtosis_seven_day_basis_benchmark_lower_deviation',
                    'kurtosis_seven_day_basis_benchmark_upper_deviation']
            分别对应的是表1：近7日、近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list1 = Return_Empty_Result_List(index='_kurtosis', period_list=period_list[:4])
    columns_list2 = Return_Empty_Result_List(index='_kurtosis', period_list=period_list[4:7])
    columns_list3 = Return_Empty_Result_List(index='_kurtosis', period_list=period_list[7:])
    # 如果峰度为空
    if kurtosis_seven_day_basis is None or kurtosis_seven_day_basis.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=kurtosis_benchmark_seven_day_basis,
                                           columns_list=columns_list1, number=1), \
            Create_Product_Empty_Result(db_info=db_info, benchmark_data=kurtosis_benchmark_seven_day_basis,
                                        columns_list=columns_list2, number=1), \
            Create_Product_Empty_Result(db_info=db_info, benchmark_data=kurtosis_benchmark_seven_day_basis,
                                        columns_list=columns_list3, number=1)
    # 如果峰度不为空
    else:
        # 删除多余的峰度
        use_kurtosis = kurtosis_seven_day_basis.drop(['this_month_kurtosis'], axis=1)
        # 如果业绩比较基准峰度为空
        if kurtosis_benchmark_seven_day_basis is None or kurtosis_benchmark_seven_day_basis.empty:
            # 设置业绩比较基准列名列表
            use_kurtosis_benchmark_columns = (
                    [x + '_annualized_compound_return_benchmark_lower' for x in period_list]
                    + [x + '_annualized_compound_return_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_kurtosis_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_kurtosis_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_kurtosis_benchmark = kurtosis_benchmark_seven_day_basis.copy()
            # 删除多余列
            use_kurtosis_benchmark = use_kurtosis_benchmark.drop(
                ['this_month_kurtosis_benchmark_lower', 'this_month_kurtosis_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_kurtosis, benchmark_data=use_kurtosis_benchmark, number=1)
        # 补充常见的列
        result1 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, :24])
        result2 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 24:42])
        result3 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 42:])
        return result1, result2, result3


def Create_Sharpe_Seven_Day_Basis_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                        sharpe_seven_day_basis: pd.DataFrame,
                                        sharpe_benchmark_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    创建以7日年化单利收益率为基础的夏普比率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param sharpe_seven_day_basis: DataFrame, 夏普比率，index是日期序列，和daily_growth一致
                                    columns包含了11列结果：
                                    ['seven_day_sharpe', 'month_sharpe',
                                     'quarter_sharpe', 'half_sharpe',
                                     'one_year_sharpe', 'two_year_sharpe',
                                     'three_year_sharpe', 'this_month_sharpe',
                                     'this_quarter_sharpe', 'this_year_sharpe',
                                     'establishment_sharpe']
    :param sharpe_benchmark_seven_day_basis: DataFrame, 业绩比较基准的夏普比率
                                columns是['seven_day_sharpe_benchmark_lower', 'month_sharpe_benchmark_lower',
                                'quarter_sharpe_benchmark_lower', 'half_sharpe_benchmark_lower',
                                'one_year_sharpe_benchmark_lower', 'two_year_sharpe_benchmark_lower',
                                'three_year_sharpe_benchmark_lower', 'this_month_sharpe_benchmark_lower',
                                'this_quarter_sharpe_benchmark_lower', 'this_year_sharpe_benchmark_lower',
                                'establishment_sharpe_benchmark_lower',
                                'seven_day_sharpe_benchmark_upper', 'month_sharpe_benchmark_upper',
                                'quarter_sharpe_benchmark_upper', 'half_sharpe_benchmark_upper',
                                'one_year_sharpe_benchmark_upper', 'two_year_sharpe_benchmark_upper',
                                'three_year_sharpe_benchmark_upper', 'this_month_sharpe_benchmark_upper',
                                'this_quarter_sharpe_benchmark_upper', 'this_year_sharpe_benchmark_upper',
                                'establishment_sharpe_benchmark_upper']
    :return: DataFrame, 7日年化单利收益率为基础的夏普比率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['sharpe',
                    'sharpe_benchmark_lower',
                    'sharpe_benchmark_upper',
                    'sharpe_below_benchmark_lower',
                    'sharpe_benchmark_lower_deviation',
                    'sharpe_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list = Return_Empty_Result_List(index='_sharpe', period_list=period_list)
    # 如果夏普比率为空
    if sharpe_seven_day_basis is None or sharpe_seven_day_basis.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=sharpe_benchmark_seven_day_basis,
                                           columns_list=columns_list, number=1)
    # 如果夏普比率不为空
    else:
        # 删除多余的夏普比率
        use_sharpe = sharpe_seven_day_basis.drop(['seven_day_sharpe', 'this_month_sharpe'], axis=1)
        # 如果业绩比较基准夏普比率为空
        if sharpe_benchmark_seven_day_basis is None or sharpe_benchmark_seven_day_basis.empty:
            # 设置业绩比较基准列名列表
            use_sharpe_benchmark_columns = (
                    [x + '_sharpe_benchmark_lower' for x in period_list]
                    + [x + '_sharpe_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_sharpe_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_sharpe_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_sharpe_benchmark = sharpe_benchmark_seven_day_basis.copy()
            # 删除多余列
            use_sharpe_benchmark = use_sharpe_benchmark.drop(
                ['seven_day_sharpe_benchmark_lower', 'seven_day_sharpe_benchmark_upper',
                 'this_month_sharpe_benchmark_lower', 'this_month_sharpe_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_sharpe, benchmark_data=use_sharpe_benchmark, number=1)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Sortino_Seven_Day_Basis_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                         sortino_seven_day_basis: pd.DataFrame,
                                         sortino_benchmark_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    创建以7日年化单利收益率为基础的索提诺比率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param sortino_seven_day_basis: DataFrame, 索提诺比率，index是日期序列，和daily_growth一致
                                    columns包含了11列结果：
                                    ['seven_day_sortino', 'month_sortino',
                                     'quarter_sortino', 'half_sortino',
                                     'one_year_sortino', 'two_year_sortino',
                                     'three_year_sortino', 'this_month_sortino',
                                     'this_quarter_sortino', 'this_year_sortino',
                                     'establishment_sortino']
    :param sortino_benchmark_seven_day_basis: DataFrame, 业绩比较基准的索提诺比率
                                columns是['seven_day_sortino_benchmark_lower', 'month_sortino_benchmark_lower',
                                'quarter_sortino_benchmark_lower', 'half_sortino_benchmark_lower',
                                'one_year_sortino_benchmark_lower', 'two_year_sortino_benchmark_lower',
                                'three_year_sortino_benchmark_lower', 'this_month_sortino_benchmark_lower',
                                'this_quarter_sortino_benchmark_lower', 'this_year_sortino_benchmark_lower',
                                'establishment_sortino_benchmark_lower',
                                'seven_day_sortino_benchmark_upper', 'month_sortino_benchmark_upper',
                                'quarter_sortino_benchmark_upper', 'half_sortino_benchmark_upper',
                                'one_year_sortino_benchmark_upper', 'two_year_sortino_benchmark_upper',
                                'three_year_sortino_benchmark_upper', 'this_month_sortino_benchmark_upper',
                                'this_quarter_sortino_benchmark_upper', 'this_year_sortino_benchmark_upper',
                                'establishment_sortino_benchmark_upper']
    :return: DataFrame, 7日年化单利收益率为基础的索提诺比率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['sortino',
                    'sortino_benchmark_lower',
                    'sortino_benchmark_upper',
                    'sortino_below_benchmark_lower',
                    'sortino_benchmark_lower_deviation',
                    'sortino_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list = Return_Empty_Result_List(index='_sortino', period_list=period_list)
    # 如果索提诺比率为空
    if sortino_seven_day_basis is None or sortino_seven_day_basis.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=sortino_benchmark_seven_day_basis,
                                           columns_list=columns_list, number=1)
    # 如果索提诺比率不为空
    else:
        # 删除多余的索提诺比率
        use_sortino = sortino_seven_day_basis.drop(['seven_day_sortino', 'this_month_sortino'], axis=1)
        # 如果业绩比较基准索提诺比率为空
        if sortino_benchmark_seven_day_basis is None or sortino_benchmark_seven_day_basis.empty:
            # 设置业绩比较基准列名列表
            use_sortino_benchmark_columns = (
                    [x + '_sortino_benchmark_lower' for x in period_list]
                    + [x + '_sortino_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_sortino_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_sortino_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_sortino_benchmark = sortino_benchmark_seven_day_basis.copy()
            # 删除多余列
            use_sortino_benchmark = use_sortino_benchmark.drop(
                ['seven_day_sortino_benchmark_lower',
                 'seven_day_sortino_benchmark_upper',
                 'this_month_sortino_benchmark_lower',
                 'this_month_sortino_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_sortino, benchmark_data=use_sortino_benchmark, number=1)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Calmar_Seven_Day_Basis_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                        calmar_seven_day_basis: pd.DataFrame,
                                        calmar_benchmark_seven_day_basis: pd.DataFrame) -> tuple[
    pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    创建以7日年化单利收益率为基础的卡玛比率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param calmar_seven_day_basis: DataFrame, 卡玛比率，index是日期序列，和daily_growth一致
                                    columns包含了11列结果：
                                    ['seven_day_calmar', 'month_calmar',
                                     'quarter_calmar', 'half_calmar',
                                     'one_year_calmar', 'two_year_calmar',
                                     'three_year_calmar', 'this_month_calmar',
                                     'this_quarter_calmar', 'this_year_calmar',
                                     'establishment_calmar']
    :param calmar_benchmark_seven_day_basis: DataFrame, 业绩比较基准的卡玛比率
                                columns是['seven_day_calmar_benchmark_lower', 'month_calmar_benchmark_lower',
                                'quarter_calmar_benchmark_lower', 'half_calmar_benchmark_lower',
                                'one_year_calmar_benchmark_lower', 'two_year_calmar_benchmark_lower',
                                'three_year_calmar_benchmark_lower', 'this_month_calmar_benchmark_lower',
                                'this_quarter_calmar_benchmark_lower', 'this_year_calmar_benchmark_lower',
                                'establishment_calmar_benchmark_lower',
                                'seven_day_calmar_benchmark_upper', 'month_calmar_benchmark_upper',
                                'quarter_calmar_benchmark_upper', 'half_calmar_benchmark_upper',
                                'one_year_calmar_benchmark_upper', 'two_year_calmar_benchmark_upper',
                                'three_year_calmar_benchmark_upper', 'this_month_calmar_benchmark_upper',
                                'this_quarter_calmar_benchmark_upper', 'this_year_calmar_benchmark_upper',
                                'establishment_calmar_benchmark_upper']
    :return: DataFrame, 7日年化单利收益率为基础的索提诺比率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['calmar',
                    'calmar_benchmark_lower',
                    'calmar_benchmark_upper',
                    'calmar_below_benchmark_lower',
                    'calmar_benchmark_lower_deviation',
                    'calmar_benchmark_upper_deviation']
            分别对应的是表1：近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list1 = Return_Empty_Result_List(index='_calmar', period_list=period_list[:3])
    columns_list2 = Return_Empty_Result_List(index='_calmar', period_list=period_list[3:6])
    columns_list3 = Return_Empty_Result_List(index='_calmar', period_list=period_list[6:])
    # 如果卡玛比率为空
    if calmar_seven_day_basis is None or calmar_seven_day_basis.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=calmar_benchmark_seven_day_basis,
                                           columns_list=columns_list1, number=1), \
            Create_Product_Empty_Result(db_info=db_info, benchmark_data=calmar_benchmark_seven_day_basis,
                                        columns_list=columns_list2, number=1), \
            Create_Product_Empty_Result(db_info=db_info, benchmark_data=calmar_benchmark_seven_day_basis,
                                        columns_list=columns_list3, number=1)
    # 如果卡玛比率不为空
    else:
        # 删除多余的卡玛比率
        use_calmar = calmar_seven_day_basis.drop(['seven_day_calmar', 'this_month_calmar'], axis=1)
        # 如果业绩比较基准卡玛比率为空
        if calmar_benchmark_seven_day_basis is None or calmar_benchmark_seven_day_basis.empty:
            # 设置业绩比较基准列名列表
            use_calmar_benchmark_columns = (
                    [x + '_calmar_benchmark_lower' for x in period_list]
                    + [x + '_calmar_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_calmar_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_calmar_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_calmar_benchmark = calmar_benchmark_seven_day_basis.copy()
            # 删除多余列
            use_calmar_benchmark = use_calmar_benchmark.drop(
                ['seven_day_calmar_benchmark_lower',
                 'seven_day_calmar_benchmark_upper',
                 'this_month_calmar_benchmark_lower',
                 'this_month_calmar_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_calmar, benchmark_data=use_calmar_benchmark, number=1)
        # 补充常见的列
        result1 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, :18])
        result2 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 18:36])
        result3 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 36:])
        return result1, result2, result3


def Create_Before_Fixed_Fee_Accumulated_Return_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                                     before_fixed_fee_accumulated_return: pd.DataFrame,
                                                     accumulated_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建固定费前累计收益率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param before_fixed_fee_accumulated_return: DataFrame, 固定费前累计收益率，index是日期序列，和daily_growth一致
            columns包含了11列结果：
            ['seven_day_before_fixed_fee_accumulated_return', 'month_before_fixed_fee_accumulated_return',
             'quarter_before_fixed_fee_accumulated_return', 'half_before_fixed_fee_accumulated_return',
             'one_year_before_fixed_fee_accumulated_return', 'two_year_before_fixed_fee_accumulated_return',
             'three_year_before_fixed_fee_accumulated_return', 'this_month_before_fixed_fee_accumulated_return',
             'this_quarter_before_fixed_fee_accumulated_return', 'this_year_before_fixed_fee_accumulated_return',
             'establishment_before_fixed_fee_accumulated_return']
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
    :return: DataFrame, 固定费前累计收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['before_fixed_fee_accumulated_return',
                    'accumulated_return_benchmark_lower',
                    'accumulated_return_benchmark_upper',
                    'before_fixed_fee_accumulated_return_below_benchmark_lower',
                    'before_fixed_fee_accumulated_return_benchmark_lower_deviation',
                    'before_fixed_fee_accumulated_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list = ['seven_day_before_fixed_fee_accumulated_return',
                    'seven_day_accumulated_return_benchmark_lower',
                    'seven_day_accumulated_return_benchmark_upper',
                    'seven_day_before_fixed_fee_accumulated_return_below_benchmark_lower',
                    'seven_day_before_fixed_fee_accumulated_return_benchmark_lower_deviation',
                    'seven_day_before_fixed_fee_accumulated_return_benchmark_upper_deviation',
                    'month_before_fixed_fee_accumulated_return',
                    'month_accumulated_return_benchmark_lower',
                    'month_accumulated_return_benchmark_upper',
                    'month_before_fixed_fee_accumulated_return_below_benchmark_lower',
                    'month_before_fixed_fee_accumulated_return_benchmark_lower_deviation',
                    'month_before_fixed_fee_accumulated_return_benchmark_upper_deviation',
                    'quarter_before_fixed_fee_accumulated_return',
                    'quarter_accumulated_return_benchmark_lower',
                    'quarter_accumulated_return_benchmark_upper',
                    'quarter_before_fixed_fee_accumulated_return_below_benchmark_lower',
                    'quarter_before_fixed_fee_accumulated_return_benchmark_lower_deviation',
                    'quarter_before_fixed_fee_accumulated_return_benchmark_upper_deviation',
                    'half_before_fixed_fee_accumulated_return',
                    'half_accumulated_return_benchmark_lower',
                    'half_accumulated_return_benchmark_upper',
                    'half_before_fixed_fee_accumulated_return_below_benchmark_lower',
                    'half_before_fixed_fee_accumulated_return_benchmark_lower_deviation',
                    'half_before_fixed_fee_accumulated_return_benchmark_upper_deviation',
                    'one_year_before_fixed_fee_accumulated_return',
                    'one_year_accumulated_return_benchmark_lower',
                    'one_year_accumulated_return_benchmark_upper',
                    'one_year_before_fixed_fee_accumulated_return_below_benchmark_lower',
                    'one_year_before_fixed_fee_accumulated_return_benchmark_lower_deviation',
                    'one_year_before_fixed_fee_accumulated_return_benchmark_upper_deviation',
                    'two_year_before_fixed_fee_accumulated_return',
                    'two_year_accumulated_return_benchmark_lower',
                    'two_year_accumulated_return_benchmark_upper',
                    'two_year_before_fixed_fee_accumulated_return_below_benchmark_lower',
                    'two_year_before_fixed_fee_accumulated_return_benchmark_lower_deviation',
                    'two_year_before_fixed_fee_accumulated_return_benchmark_upper_deviation',
                    'three_year_before_fixed_fee_accumulated_return',
                    'three_year_accumulated_return_benchmark_lower',
                    'three_year_accumulated_return_benchmark_upper',
                    'three_year_before_fixed_fee_accumulated_return_below_benchmark_lower',
                    'three_year_before_fixed_fee_accumulated_return_benchmark_lower_deviation',
                    'three_year_before_fixed_fee_accumulated_return_benchmark_upper_deviation',
                    'this_quarter_before_fixed_fee_accumulated_return',
                    'this_quarter_accumulated_return_benchmark_lower',
                    'this_quarter_accumulated_return_benchmark_upper',
                    'this_quarter_before_fixed_fee_accumulated_return_below_benchmark_lower',
                    'this_quarter_before_fixed_fee_accumulated_return_benchmark_lower_deviation',
                    'this_quarter_before_fixed_fee_accumulated_return_benchmark_upper_deviation',
                    'this_year_before_fixed_fee_accumulated_return',
                    'this_year_accumulated_return_benchmark_lower',
                    'this_year_accumulated_return_benchmark_upper',
                    'this_year_before_fixed_fee_accumulated_return_below_benchmark_lower',
                    'this_year_before_fixed_fee_accumulated_return_benchmark_lower_deviation',
                    'this_year_before_fixed_fee_accumulated_return_benchmark_upper_deviation',
                    'establishment_before_fixed_fee_accumulated_return',
                    'establishment_accumulated_return_benchmark_lower',
                    'establishment_accumulated_return_benchmark_upper',
                    'establishment_before_fixed_fee_accumulated_return_below_benchmark_lower',
                    'establishment_before_fixed_fee_accumulated_return_benchmark_lower_deviation',
                    'establishment_before_fixed_fee_accumulated_return_benchmark_upper_deviation', ]
    # 如果固定费前累计收益率为空
    if before_fixed_fee_accumulated_return is None or before_fixed_fee_accumulated_return.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=accumulated_return_benchmark,
                                           columns_list=columns_list, number=100)
    # 如果固定费前累计收益率不为空
    else:
        # 删除本月以来的固定费前累计收益率
        use_before_fixed_fee_accumulated_return = before_fixed_fee_accumulated_return.drop(
            ['this_month_before_fixed_fee_accumulated_return'], axis=1)
        # 如果业绩比较基准累计收益率为空
        if accumulated_return_benchmark is None or accumulated_return_benchmark.empty:
            # 设置业绩比较基准列名列表
            use_accumulated_return_benchmark_columns = \
                [x + '_accumulated_return_benchmark_lower' for x in period_list] \
                + [x + '_accumulated_return_benchmark_upper' for x in period_list]
            # 设置空的业绩比较基准数据
            use_accumulated_return_benchmark = pd.DataFrame(columns=use_accumulated_return_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_accumulated_return_benchmark = accumulated_return_benchmark.copy()
            # 删除结果
            use_accumulated_return_benchmark = use_accumulated_return_benchmark.drop(
                ['this_month_accumulated_return_benchmark_lower',
                 'this_month_accumulated_return_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_before_fixed_fee_accumulated_return,
                                   benchmark_data=use_accumulated_return_benchmark, number=100)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Before_Fixed_Fee_Annualized_Simple_Return_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                                           before_fixed_fee_annualized_simple_return: pd.DataFrame,
                                                           annualized_simple_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建固定费前年化单利收益率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param before_fixed_fee_annualized_simple_return: DataFrame, 固定费前年化单利收益率
            columns包含了11列结果：
            ['seven_day_before_fixed_fee_annualized_simple_return', 'month_before_fixed_fee_annualized_simple_return',
             'quarter_before_fixed_fee_annualized_simple_return', 'half_before_fixed_fee_annualized_simple_return',
             'one_year_before_fixed_fee_annualized_simple_return', 'two_year_before_fixed_fee_annualized_simple_return',
             'three_year_before_fixed_fee_annualized_simple_return', 'this_month_before_fixed_fee_annualized_simple_return',
             'this_quarter_before_fixed_fee_annualized_simple_return', 'this_year_before_fixed_fee_annualized_simple_return',
             'establishment_before_fixed_fee_annualized_simple_return']
    :param annualized_simple_return_benchmark: DataFrame, 业绩比较基准年化单利收益率，index是日期序列，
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
    :return: DataFrame, 固定费前年化单利收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['before_fixed_fee_annualized_simple_return',
                    'annualized_simple_return_benchmark_lower',
                    'annualized_simple_return_benchmark_upper',
                    'before_fixed_fee_annualized_simple_return_below_benchmark_lower',
                    'before_fixed_fee_annualized_simple_return_benchmark_lower_deviation',
                    'before_fixed_fee_annualized_simple_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list = ['seven_day_before_fixed_fee_annualized_simple_return',
                    'seven_day_annualized_simple_return_benchmark_lower',
                    'seven_day_annualized_simple_return_benchmark_upper',
                    'seven_day_before_fixed_fee_annualized_simple_return_below_benchmark_lower',
                    'seven_day_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation',
                    'seven_day_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation',
                    'month_before_fixed_fee_annualized_simple_return',
                    'month_annualized_simple_return_benchmark_lower',
                    'month_annualized_simple_return_benchmark_upper',
                    'month_before_fixed_fee_annualized_simple_return_below_benchmark_lower',
                    'month_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation',
                    'month_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation',
                    'quarter_before_fixed_fee_annualized_simple_return',
                    'quarter_annualized_simple_return_benchmark_lower',
                    'quarter_annualized_simple_return_benchmark_upper',
                    'quarter_before_fixed_fee_annualized_simple_return_below_benchmark_lower',
                    'quarter_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation',
                    'quarter_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation',
                    'half_before_fixed_fee_annualized_simple_return',
                    'half_annualized_simple_return_benchmark_lower',
                    'half_annualized_simple_return_benchmark_upper',
                    'half_before_fixed_fee_annualized_simple_return_below_benchmark_lower',
                    'half_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation',
                    'half_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation',
                    'one_year_before_fixed_fee_annualized_simple_return',
                    'one_year_annualized_simple_return_benchmark_lower',
                    'one_year_annualized_simple_return_benchmark_upper',
                    'one_year_before_fixed_fee_annualized_simple_return_below_benchmark_lower',
                    'one_year_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation',
                    'one_year_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation',
                    'two_year_before_fixed_fee_annualized_simple_return',
                    'two_year_annualized_simple_return_benchmark_lower',
                    'two_year_annualized_simple_return_benchmark_upper',
                    'two_year_before_fixed_fee_annualized_simple_return_below_benchmark_lower',
                    'two_year_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation',
                    'two_year_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation',
                    'three_year_before_fixed_fee_annualized_simple_return',
                    'three_year_annualized_simple_return_benchmark_lower',
                    'three_year_annualized_simple_return_benchmark_upper',
                    'three_year_before_fixed_fee_annualized_simple_return_below_benchmark_lower',
                    'three_year_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation',
                    'three_year_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation',
                    'this_quarter_before_fixed_fee_annualized_simple_return',
                    'this_quarter_annualized_simple_return_benchmark_lower',
                    'this_quarter_annualized_simple_return_benchmark_upper',
                    'this_quarter_before_fixed_fee_annualized_simple_return_below_benchmark_lower',
                    'this_quarter_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation',
                    'this_quarter_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation',
                    'this_year_before_fixed_fee_annualized_simple_return',
                    'this_year_annualized_simple_return_benchmark_lower',
                    'this_year_annualized_simple_return_benchmark_upper',
                    'this_year_before_fixed_fee_annualized_simple_return_below_benchmark_lower',
                    'this_year_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation',
                    'this_year_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation',
                    'establishment_before_fixed_fee_annualized_simple_return',
                    'establishment_annualized_simple_return_benchmark_lower',
                    'establishment_annualized_simple_return_benchmark_upper',
                    'establishment_before_fixed_fee_annualized_simple_return_below_benchmark_lower',
                    'establishment_before_fixed_fee_annualized_simple_return_benchmark_lower_deviation',
                    'establishment_before_fixed_fee_annualized_simple_return_benchmark_upper_deviation', ]
    # 如果固定费前年化单利收益率为空
    if before_fixed_fee_annualized_simple_return is None or before_fixed_fee_annualized_simple_return.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=annualized_simple_return_benchmark,
                                           columns_list=columns_list, number=100)
    # 如果固定费前年化单利收益率不为空
    else:
        # 删除本月以来的固定费前年化单利收益率
        use_before_fixed_fee_annualized_simple_return = before_fixed_fee_annualized_simple_return.drop(
            ['this_month_before_fixed_fee_annualized_simple_return'], axis=1)
        # 如果业绩比较基准年化单利收益率为空
        if annualized_simple_return_benchmark is None or annualized_simple_return_benchmark.empty:
            # 设置业绩比较基准列名列表
            use_annualized_simple_return_benchmark_columns = (
                    [x + '_annualized_simple_return_benchmark_lower' for x in period_list]
                    + [x + '_annualized_simple_return_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_annualized_simple_return_benchmark = pd.DataFrame(
                columns=use_annualized_simple_return_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_annualized_simple_return_benchmark = annualized_simple_return_benchmark.copy()
            # 删除结果
            use_annualized_simple_return_benchmark = use_annualized_simple_return_benchmark.drop(
                ['this_month_annualized_simple_return_benchmark_lower',
                 'this_month_annualized_simple_return_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_before_fixed_fee_annualized_simple_return,
                                   benchmark_data=use_annualized_simple_return_benchmark, number=100)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Before_Fixed_Fee_Annualized_Compound_Return_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                                             before_fixed_fee_annualized_compound_return: pd.DataFrame,
                                                             annualized_compound_return_benchmark: pd.DataFrame):
    """
    创建固定费前年化复利收益率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param before_fixed_fee_annualized_compound_return: DataFrame, 固定费前年化复利收益率
            columns包含了11列结果：
            ['seven_day_before_fixed_fee_annualized_compound_return', 'month_before_fixed_fee_annualized_compound_return',
             'quarter_before_fixed_fee_annualized_compound_return', 'half_before_fixed_fee_annualized_compound_return',
             'one_year_before_fixed_fee_annualized_compound_return', 'two_year_before_fixed_fee_annualized_compound_return',
             'three_year_before_fixed_fee_annualized_compound_return', 'this_month_before_fixed_fee_annualized_compound_return',
             'this_quarter_before_fixed_fee_annualized_compound_return', 'this_year_before_fixed_fee_annualized_compound_return',
             'establishment_before_fixed_fee_annualized_compound_return']
    :param annualized_compound_return_benchmark: DataFrame, 业绩比较基准年化复利收益率，index是日期序列，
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
    :return: DataFrame, 固定费前年化复利收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['before_fixed_fee_annualized_compound_return',
                    'annualized_compound_return_benchmark_lower',
                    'annualized_compound_return_benchmark_upper',
                    'before_fixed_fee_annualized_compound_return_below_benchmark_lower',
                    'before_fixed_fee_annualized_compound_return_benchmark_lower_deviation',
                    'before_fixed_fee_annualized_compound_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list = ['seven_day_before_fixed_fee_annualized_compound_return',
                    'seven_day_annualized_compound_return_benchmark_lower',
                    'seven_day_annualized_compound_return_benchmark_upper',
                    'seven_day_before_fixed_fee_annualized_compound_return_below_benchmark_lower',
                    'seven_day_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation',
                    'seven_day_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation',
                    'month_before_fixed_fee_annualized_compound_return',
                    'month_annualized_compound_return_benchmark_lower',
                    'month_annualized_compound_return_benchmark_upper',
                    'month_before_fixed_fee_annualized_compound_return_below_benchmark_lower',
                    'month_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation',
                    'month_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation',
                    'quarter_before_fixed_fee_annualized_compound_return',
                    'quarter_annualized_compound_return_benchmark_lower',
                    'quarter_annualized_compound_return_benchmark_upper',
                    'quarter_before_fixed_fee_annualized_compound_return_below_benchmark_lower',
                    'quarter_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation',
                    'quarter_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation',
                    'half_before_fixed_fee_annualized_compound_return',
                    'half_annualized_compound_return_benchmark_lower',
                    'half_annualized_compound_return_benchmark_upper',
                    'half_before_fixed_fee_annualized_compound_return_below_benchmark_lower',
                    'half_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation',
                    'half_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation',
                    'one_year_before_fixed_fee_annualized_compound_return',
                    'one_year_annualized_compound_return_benchmark_lower',
                    'one_year_annualized_compound_return_benchmark_upper',
                    'one_year_before_fixed_fee_annualized_compound_return_below_benchmark_lower',
                    'one_year_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation',
                    'one_year_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation',
                    'two_year_before_fixed_fee_annualized_compound_return',
                    'two_year_annualized_compound_return_benchmark_lower',
                    'two_year_annualized_compound_return_benchmark_upper',
                    'two_year_before_fixed_fee_annualized_compound_return_below_benchmark_lower',
                    'two_year_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation',
                    'two_year_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation',
                    'three_year_before_fixed_fee_annualized_compound_return',
                    'three_year_annualized_compound_return_benchmark_lower',
                    'three_year_annualized_compound_return_benchmark_upper',
                    'three_year_before_fixed_fee_annualized_compound_return_below_benchmark_lower',
                    'three_year_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation',
                    'three_year_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation',
                    'this_quarter_before_fixed_fee_annualized_compound_return',
                    'this_quarter_annualized_compound_return_benchmark_lower',
                    'this_quarter_annualized_compound_return_benchmark_upper',
                    'this_quarter_before_fixed_fee_annualized_compound_return_below_benchmark_lower',
                    'this_quarter_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation',
                    'this_quarter_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation',
                    'this_year_before_fixed_fee_annualized_compound_return',
                    'this_year_annualized_compound_return_benchmark_lower',
                    'this_year_annualized_compound_return_benchmark_upper',
                    'this_year_before_fixed_fee_annualized_compound_return_below_benchmark_lower',
                    'this_year_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation',
                    'this_year_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation',
                    'establishment_before_fixed_fee_annualized_compound_return',
                    'establishment_annualized_compound_return_benchmark_lower',
                    'establishment_annualized_compound_return_benchmark_upper',
                    'establishment_before_fixed_fee_annualized_compound_return_below_benchmark_lower',
                    'establishment_before_fixed_fee_annualized_compound_return_benchmark_lower_deviation',
                    'establishment_before_fixed_fee_annualized_compound_return_benchmark_upper_deviation', ]
    # 如果固定费前年化复利收益率为空
    if before_fixed_fee_annualized_compound_return is None or before_fixed_fee_annualized_compound_return.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=annualized_compound_return_benchmark,
                                           columns_list=columns_list, number=100)
    # 如果固定费前年化复利收益率不为空
    else:
        # 删除本月以来的固定费前年化复利收益率
        use_before_fixed_fee_annualized_compound_return = before_fixed_fee_annualized_compound_return.drop(
            ['this_month_before_fixed_fee_annualized_compound_return'], axis=1)
        # 如果业绩比较基准年化复利收益率为空
        if annualized_compound_return_benchmark is None or annualized_compound_return_benchmark.empty:
            # 设置业绩比较基准列名列表
            use_annualized_compound_return_benchmark_columns = (
                    [x + '_annualized_compound_return_benchmark_lower' for x in period_list]
                    + [x + '_annualized_compound_return_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_annualized_compound_return_benchmark = pd.DataFrame(
                columns=use_annualized_compound_return_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_annualized_compound_return_benchmark = annualized_compound_return_benchmark.copy()
            # 删除结果
            use_annualized_compound_return_benchmark = use_annualized_compound_return_benchmark.drop(
                ['this_month_annualized_compound_return_benchmark_lower',
                 'this_month_annualized_compound_return_benchmark_upper'], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_before_fixed_fee_annualized_compound_return,
                                   benchmark_data=use_annualized_compound_return_benchmark, number=100)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Excess_Return_Seven_Day_Basis_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                               annualized_simple_return: pd.DataFrame,
                                               annualized_simple_return_benchmark: pd.DataFrame,
                                               seven_day_annualized_excess_return: pd.Series,
                                               seven_day_annualized_simple_excess_return_market: pd.DataFrame,
                                               seven_day_annualized_simple_excess_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建以7日年化收益率为基础的产品和市场的超额收益率表，注意没有现金管理类的市场基准
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param annualized_simple_return: DataFrame, 年化单利收益率，index是日期序列，
            columns包含了11列结果：
            ['seven_day_annualized_simple_return', 'month_annualized_simple_return',
            'quarter_annualized_simple_return', 'half_annualized_simple_return',
            'one_year_annualized_simple_return', 'two_year_annualized_simple_return',
            'three_year_annualized_simple_return',  'this_month_annualized_simple_return',
            'this_quarter_annualized_simple_return', 'this_year_annualized_simple_return',
            'establishment_annualized_simple_return']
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
    :param seven_day_annualized_excess_return: Series, 产品的7日年化收益率超出无风险收益率的部分
    :param seven_day_annualized_simple_excess_return_market: Series, 市场的7日年化收益率超出无风险收益率的部分
    :param seven_day_annualized_simple_excess_return_benchmark: DataFrame, 业绩比较基准的7日年化单利超额收益率，index是日期序列，
            columns包含了2列结果：
            ['seven_day_annualized_simple_excess_return_benchmark_lower',
             'seven_day_annualized_simple_excess_return_benchmark_upper']
    :return: DataFrame, 每日超额年化收益率表，index是日期，
            columns包含['product_id', 'calculate_date', 'seven_day_annualized_simple_risk_free_return',
                    'seven_day_annualized_simple_return', 'seven_day_annualized_simple_excess_return',
                    'seven_day_annualized_simple_return_market',
                    'seven_day_annualized_simple_excess_return_market', 'valid', 'create_time', 'update_time']
    """
    # 得到列名列表
    columns_list = ['product_id', 'calculate_date', 'seven_day_annualized_simple_risk_free_return',
                    'seven_day_annualized_simple_return', 'seven_day_annualized_simple_excess_return',
                    'seven_day_annualized_simple_return_benchmark_lower',
                    'seven_day_annualized_simple_return_benchmark_upper',
                    'seven_day_annualized_simple_excess_return_benchmark_lower',
                    'seven_day_annualized_simple_excess_return_benchmark_upper',
                    'seven_day_annualized_simple_return_market',
                    'seven_day_annualized_simple_excess_return_market', 'valid', 'create_time', 'update_time']
    # 如果产品的超额收益率或者年化单利收益率为空
    if seven_day_annualized_excess_return is None or seven_day_annualized_excess_return.empty \
            or annualized_simple_return is None or annualized_simple_return.empty:
        # 构造业绩比较基准数据（年化结果乘以100）
        benchmark_parts = []
        if annualized_simple_return_benchmark is not None and not annualized_simple_return_benchmark.empty:
            benchmark_parts.append(annualized_simple_return_benchmark[
                ['seven_day_annualized_simple_return_benchmark_lower',
                 'seven_day_annualized_simple_return_benchmark_upper']] * 100)
        if seven_day_annualized_simple_excess_return_benchmark is not None and \
                not seven_day_annualized_simple_excess_return_benchmark.empty:
            benchmark_parts.append(seven_day_annualized_simple_excess_return_benchmark[
                ['seven_day_annualized_simple_excess_return_benchmark_lower',
                 'seven_day_annualized_simple_excess_return_benchmark_upper']] * 100)
        if benchmark_parts:
            use_benchmark_data = pd.concat(benchmark_parts, axis=1)
            return Create_Product_Empty_Result(db_info=db_info, benchmark_data=use_benchmark_data,
                                               columns_list=columns_list, number=1)
        return mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果产品的超额收益率或者年化单利收益率不为空
    else:
        """
        第一步，计算产品的7日年化单利超额收益率，并合并数据
        """
        # 选取无风险收益装的7日年化收益率
        seven_day_annualized_simple_risk_free_return = db_info.Get_Seven_Day_Annualized_Simple_Risk_Free_Return()
        # 如果结果为空
        if seven_day_annualized_simple_risk_free_return is None or seven_day_annualized_simple_risk_free_return.empty:
            # 那么设置空的结果
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 选取对应的Series
        use_seven_day_annualized_simple_risk_free_return = seven_day_annualized_simple_risk_free_return[
                                                               'seven_day_annualized_simple_return'] * 100
        # 修改列名
        use_seven_day_annualized_simple_risk_free_return.name = 'seven_day_annualized_simple_risk_free_return'
        # 选取产品的7日年化收益率
        use_seven_day_annualized_simple_return = annualized_simple_return['seven_day_annualized_simple_return'] * 100
        # 产品的超额收益率，乘以100
        use_seven_day_annualized_excess_return = seven_day_annualized_excess_return * 100
        # 修改产品超额收益率的列名
        use_seven_day_annualized_excess_return.name = 'seven_day_annualized_simple_excess_return'
        # 合并数据
        mid_result = pd.merge(use_seven_day_annualized_simple_risk_free_return,
                              use_seven_day_annualized_simple_return,
                              how='right', left_index=True, right_index=True)
        mid_result = pd.merge(mid_result, use_seven_day_annualized_excess_return,
                              how='left', left_index=True, right_index=True)
        """
        第二步，计算业绩比较基准的7日年化单利超额收益率，并合并数据
        """
        # 如果业绩比较基准收益率为空
        if annualized_simple_return_benchmark is None or annualized_simple_return_benchmark.empty:
            # 那么设置空的结果
            use_seven_day_annualized_simple_return_benchmark_lower = pd.Series(
                name='seven_day_annualized_simple_return_benchmark_lower', dtype='float')
            use_seven_day_annualized_simple_return_benchmark_upper = pd.Series(
                name='seven_day_annualized_simple_return_benchmark_upper', dtype='float')
        # 如果不为空
        else:
            # 选取对应的Series
            use_seven_day_annualized_simple_return_benchmark_lower = \
                annualized_simple_return_benchmark['seven_day_annualized_simple_return_benchmark_lower'] * 100
            use_seven_day_annualized_simple_return_benchmark_upper = \
                annualized_simple_return_benchmark['seven_day_annualized_simple_return_benchmark_upper'] * 100
        # 合并数据
        mid_result = pd.merge(mid_result, use_seven_day_annualized_simple_return_benchmark_lower,
                              how='left', left_index=True, right_index=True)
        mid_result = pd.merge(mid_result, use_seven_day_annualized_simple_return_benchmark_upper,
                              how='left', left_index=True, right_index=True)
        # 如果业绩比较基准的超额收益率为空
        if seven_day_annualized_simple_excess_return_benchmark is None or \
                seven_day_annualized_simple_excess_return_benchmark.empty:
            # 那么设置空的结果
            use_seven_day_annualized_simple_excess_return_benchmark_lower = pd.Series(
                name='seven_day_annualized_simple_excess_return_benchmark_lower', dtype='float')
            use_seven_day_annualized_simple_excess_return_benchmark_upper = pd.Series(
                name='seven_day_annualized_simple_excess_return_benchmark_upper', dtype='float')
        # 如果不为空
        else:
            # 选取对应的Series
            use_seven_day_annualized_simple_excess_return_benchmark_lower = \
                seven_day_annualized_simple_excess_return_benchmark[
                    'seven_day_annualized_simple_excess_return_benchmark_lower'] * 100
            use_seven_day_annualized_simple_excess_return_benchmark_upper = \
                seven_day_annualized_simple_excess_return_benchmark[
                    'seven_day_annualized_simple_excess_return_benchmark_upper'] * 100
        # 合并数据
        mid_result = pd.merge(mid_result, use_seven_day_annualized_simple_excess_return_benchmark_lower,
                              how='left', left_index=True, right_index=True)
        mid_result = pd.merge(mid_result, use_seven_day_annualized_simple_excess_return_benchmark_upper,
                              how='left', left_index=True, right_index=True)
        """
        第三步，计算市场的7日年化单利超额收益率，并合并数据
        """
        # 获取市场的近7日年化单利收益率，这里需要注意，数据库读取出的是DataFrame
        seven_day_annualized_simple_market_return = db_info.Get_Seven_Day_Annualized_Simple_Market_Return()
        # 如果结果为空
        if seven_day_annualized_simple_market_return is None or seven_day_annualized_simple_market_return.empty:
            # 那么设置空的结果
            use_seven_day_annualized_simple_return_market = pd.Series(name='seven_day_annualized_simple_return_market',
                                                                      dtype='float')
        # 如果不为空
        else:
            # 这里转换成Series
            use_seven_day_annualized_simple_return_market = \
                seven_day_annualized_simple_market_return['seven_day_annualized_simple_return'].astype('float') * 100
            # 修改列名
            use_seven_day_annualized_simple_return_market.name = 'seven_day_annualized_simple_return_market'
        # 市场的超额收益率如果为空
        if seven_day_annualized_simple_excess_return_market is None or seven_day_annualized_simple_excess_return_market.empty:
            # 设置空的市场数据
            use_seven_day_annualized_simple_return_market = pd.Series(name='seven_day_annualized_simple_return_market',
                                                                      dtype='float')
            use_seven_day_annualized_simple_excess_return_market = pd.Series(
                name='seven_day_annualized_simple_excess_return_market', dtype='float')
        # 如果不为空
        else:
            # 市场数据乘以100
            use_seven_day_annualized_simple_excess_return_market = seven_day_annualized_simple_excess_return_market * 100
            # 修改列名
            use_seven_day_annualized_simple_excess_return_market.name = 'seven_day_annualized_simple_excess_return_market'
        # 拼接得到结果
        mid_result = pd.merge(mid_result, use_seven_day_annualized_simple_return_market,
                              how='left', left_index=True, right_index=True)
        mid_result = pd.merge(mid_result, use_seven_day_annualized_simple_excess_return_market,
                              how='left', left_index=True, right_index=True)
        # 全部取10位小数
        mid_result = mid_result.round(10)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Beta_Seven_Day_Basis_Table(db_info: DataBase_Info_module.DataBaseInfo, beta_seven_day_basis: pd.DataFrame,
                                      beta_benchmark_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    创建beta表，以7日年化收益率为基础
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param beta_seven_day_basis: DataFrame, 产品的beta值
                            columns包含了11列结果：
                            ['seven_day_beta', 'month_beta', 'quarter_beta', 'half_beta', 'one_year_beta',
                             'two_year_beta',  'three_year_beta', 'this_month_beta', 'this_quarter_beta',
                             'this_year_beta', 'establishment_beta']
    :param beta_benchmark_seven_day_basis: DataFrame, 业绩比较基准的beta值
                columns包含了22列结果：
                ['seven_day_beta_benchmark_lower', 'month_beta_benchmark_lower', 'quarter_beta_benchmark_lower',
                 'half_beta_benchmark_lower', 'one_year_beta_benchmark_lower', 'two_year_beta_benchmark_lower',
                 'three_year_beta_benchmark_lower', 'this_month_beta_benchmark_lower',
                 'this_quarter_beta_benchmark_lower', 'this_year_beta_benchmark_lower',
                 'establishment_beta_benchmark_lower',
                 'seven_day_beta_benchmark_upper', 'month_beta_benchmark_upper', 'quarter_beta_benchmark_upper',
                 'half_beta_benchmark_upper', 'one_year_beta_benchmark_upper', 'two_year_beta_benchmark_upper',
                 'three_year_beta_benchmark_upper', 'this_month_beta_benchmark_upper',
                 'this_quarter_beta_benchmark_upper', 'this_year_beta_benchmark_upper',
                 'establishment_beta_benchmark_upper', ]
    :return: DataFrame, 7日年化单利收益率为基础的beta指标表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['beta',
                    'beta_benchmark_lower',
                    'beta_benchmark_upper',
                    'beta_below_benchmark_lower',
                    'beta_benchmark_lower_deviation',
                    'beta_benchmark_upper_deviation']
            分别对应的是表1：近7日、近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year', 'three_year',
                   'this_month', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list1 = Return_Empty_Result_List(index='_beta', period_list=period_list[:4])
    columns_list2 = Return_Empty_Result_List(index='_beta', period_list=period_list[4:7])
    columns_list3 = Return_Empty_Result_List(index='_beta', period_list=period_list[7:])
    # 如果beta指数为空
    if beta_seven_day_basis is None or beta_seven_day_basis.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=beta_benchmark_seven_day_basis,
                                           columns_list=columns_list1, number=1), \
            Create_Product_Empty_Result(db_info=db_info, benchmark_data=beta_benchmark_seven_day_basis,
                                        columns_list=columns_list2, number=1), \
            Create_Product_Empty_Result(db_info=db_info, benchmark_data=beta_benchmark_seven_day_basis,
                                        columns_list=columns_list3, number=1)
    # 如果beta指标不为空
    else:
        # 如果业绩比较基准beta指标为空
        if beta_benchmark_seven_day_basis is None or beta_benchmark_seven_day_basis.empty:
            # 设置业绩比较基准列名列表
            use_beta_benchmark_columns = (
                    [x + '_beta_benchmark_lower' for x in period_list]
                    + [x + '_beta_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_beta_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_beta_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_beta_benchmark = beta_benchmark_seven_day_basis.copy()
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=beta_seven_day_basis, benchmark_data=use_beta_benchmark, number=1)
        # 补充常见的列
        result1 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, :24])
        result2 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 24:42])
        result3 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 42:])
        return result1, result2, result3


def Create_Jensen_Seven_Day_Basis_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                        jensen_seven_day_basis: pd.DataFrame,
                                        jensen_benchmark_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    创建詹森alpha表，以7日年化收益率为基础
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param jensen_seven_day_basis: DataFrame, 产品的詹森指标值
                            columns包含了11列结果：
                            ['seven_day_alpha', 'month_alpha', 'quarter_alpha', 'half_alpha', 'one_year_alpha',
                             'two_year_alpha',  'three_year_alpha', 'this_month_alpha', 'this_quarter_alpha',
                             'this_year_alpha', 'establishment_alpha']
    :param jensen_benchmark_seven_day_basis: DataFrame, 业绩比较基准的beta值
                columns包含了22列结果：
                ['seven_day_alpha_benchmark_lower', 'month_alpha_benchmark_lower', 'quarter_alpha_benchmark_lower',
                 'half_alpha_benchmark_lower', 'one_year_alpha_benchmark_lower', 'two_year_alpha_benchmark_lower',
                 'three_year_alpha_benchmark_lower', 'this_month_alpha_benchmark_lower',
                 'this_quarter_alpha_benchmark_lower', 'this_year_alpha_benchmark_lower',
                 'establishment_alpha_benchmark_lower',
                 'seven_day_alpha_benchmark_upper', 'month_alpha_benchmark_upper', 'quarter_alpha_benchmark_upper',
                 'half_alpha_benchmark_upper', 'one_year_alpha_benchmark_upper', 'two_year_alpha_benchmark_upper',
                 'three_year_alpha_benchmark_upper', 'this_month_alpha_benchmark_upper',
                 'this_quarter_alpha_benchmark_upper', 'this_year_alpha_benchmark_upper',
                 'establishment_alpha_benchmark_upper', ]
    :return: DataFrame, 7日年化单利收益率为基础的詹森指标表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['alpha',
                    'alpha_benchmark_lower',
                    'alpha_benchmark_upper',
                    'alpha_below_benchmark_lower',
                    'alpha_benchmark_lower_deviation',
                    'alpha_benchmark_upper_deviation']
            分别对应的是表1：近7日、近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year', 'three_year',
                   'this_month', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list1 = Return_Empty_Result_List(index='_alpha', period_list=period_list[:4])
    columns_list2 = Return_Empty_Result_List(index='_alpha', period_list=period_list[4:7])
    columns_list3 = Return_Empty_Result_List(index='_alpha', period_list=period_list[7:])
    # 如果jensen指数为空
    if jensen_seven_day_basis is None or jensen_seven_day_basis.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=jensen_benchmark_seven_day_basis,
                                           columns_list=columns_list1, number=100), \
            Create_Product_Empty_Result(db_info=db_info, benchmark_data=jensen_benchmark_seven_day_basis,
                                        columns_list=columns_list2, number=100), \
            Create_Product_Empty_Result(db_info=db_info, benchmark_data=jensen_benchmark_seven_day_basis,
                                        columns_list=columns_list3, number=100)
    # 如果jensen指数不为空
    else:
        # 如果业绩比较基准jensen指数为空
        if jensen_benchmark_seven_day_basis is None or jensen_benchmark_seven_day_basis.empty:
            # 设置业绩比较基准列名列表
            use_jensen_benchmark_columns = (
                    [x + '_alpha_benchmark_lower' for x in period_list]
                    + [x + '_alpha_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_jensen_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_jensen_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_jensen_benchmark = jensen_benchmark_seven_day_basis.copy()
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=jensen_seven_day_basis, benchmark_data=use_jensen_benchmark, number=100)
        # 补充常见的列
        result1 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, :24])
        result2 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 24:42])
        result3 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 42:])
        return result1, result2, result3


def Create_Tracking_Error_Seven_Day_Basis_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                                tracking_error_seven_day_basis: pd.DataFrame,
                                                tracking_error_benchmark_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    创建跟踪误差表，以7日年化收益率为基础
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param tracking_error_seven_day_basis: DataFrame, 产品的跟踪误差值
                            columns包含了11列结果：
                            ['seven_day_tracking_error', 'month_tracking_error', 'quarter_tracking_error', 'half_tracking_error', 'one_year_tracking_error',
                             'two_year_tracking_error',  'three_year_tracking_error', 'this_month_tracking_error', 'this_quarter_tracking_error',
                             'this_year_tracking_error', 'establishment_tracking_error']
    :param tracking_error_benchmark_seven_day_basis: DataFrame, 业绩比较基准的跟踪误差Tracking Error，是基于7日年化单利收益率的，columns包含了22列结果：
                            ['seven_day_tracking_error_benchmark_lower', 'month_tracking_error_benchmark_lower', 'quarter_tracking_error_benchmark_lower',
                             'half_tracking_error_benchmark_lower', 'one_year_tracking_error_benchmark_lower', 'two_year_tracking_error_benchmark_lower',
                             'three_year_tracking_error_benchmark_lower', 'this_month_tracking_error_benchmark_lower', 'this_quarter_tracking_error_benchmark_lower',
                             'this_year_tracking_error_benchmark_lower', 'establishment_tracking_error_benchmark_lower',
                             'seven_day_tracking_error_benchmark_upper', 'month_tracking_error_benchmark_upper', 'quarter_tracking_error_benchmark_upper',
                             'half_tracking_error_benchmark_upper', 'one_year_tracking_error_benchmark_upper', 'two_year_tracking_error_benchmark_upper',
                             'three_year_tracking_error_benchmark_upper', 'this_month_tracking_error_benchmark_upper', 'this_quarter_tracking_error_benchmark_upper',
                             'this_year_tracking_error_benchmark_upper', 'establishment_tracking_error_benchmark_upper']
    :return: DataFrame, 7日年化单利收益率为基础的跟踪误差指标表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['tracking_error',
                    'tracking_error_benchmark_lower',
                    'tracking_error_benchmark_upper',
                    'tracking_error_below_benchmark_lower',
                    'tracking_error_benchmark_lower_deviation',
                    'tracking_error_benchmark_upper_deviation']
            分别对应的是表1：近7日、近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year', 'three_year',
                   'this_month', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list1 = Return_Empty_Result_List(index='_tracking_error', period_list=period_list[:4])
    columns_list2 = Return_Empty_Result_List(index='_tracking_error', period_list=period_list[4:7])
    columns_list3 = Return_Empty_Result_List(index='_tracking_error', period_list=period_list[7:])
    # 如果跟踪误差为空
    if tracking_error_seven_day_basis is None or tracking_error_seven_day_basis.empty:
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=tracking_error_benchmark_seven_day_basis,
                                           columns_list=columns_list1, number=1), \
            Create_Product_Empty_Result(db_info=db_info, benchmark_data=tracking_error_benchmark_seven_day_basis,
                                        columns_list=columns_list2, number=1), \
            Create_Product_Empty_Result(db_info=db_info, benchmark_data=tracking_error_benchmark_seven_day_basis,
                                        columns_list=columns_list3, number=1)
    # 如果跟踪误差不为空
    else:
        # 如果业绩比较基准跟踪误差为空
        if tracking_error_benchmark_seven_day_basis is None or tracking_error_benchmark_seven_day_basis.empty:
            # 设置业绩比较基准列名列表
            use_tracking_error_benchmark_columns = (
                    [x + '_tracking_error_benchmark_lower' for x in period_list]
                    + [x + '_tracking_error_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_tracking_error_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_tracking_error_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_tracking_error_benchmark = tracking_error_benchmark_seven_day_basis.copy()
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=tracking_error_seven_day_basis,
                                   benchmark_data=use_tracking_error_benchmark, number=1)
        # 补充常见的列
        result1 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, :24])
        result2 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 24:42])
        result3 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 42:])
        return result1, result2, result3


def Create_Information_Ratio_Seven_Day_Basis_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                                   information_ratio_seven_day_basis: pd.DataFrame,
                                                   information_ratio_benchmark_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    创建跟踪误差表，以7日年化收益率为基础
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param information_ratio_seven_day_basis: DataFrame, 产品的信息比率
                            columns包含了11列结果：
                            ['seven_day_information_ratio', 'month_information_ratio', 'quarter_information_ratio', 'half_information_ratio', 'one_year_information_ratio',
                             'two_year_information_ratio',  'three_year_information_ratio', 'this_month_information_ratio', 'this_quarter_information_ratio',
                             'this_year_information_ratio', 'establishment_information_ratio']
    :param information_ratio_benchmark_seven_day_basis: DataFrame, 业绩比较基准的信息比率，是基于7日年化单利收益率的，columns包含了22列结果：
                            ['seven_day_information_ratio_benchmark_lower', 'month_information_ratio_benchmark_lower', 'quarter_information_ratio_benchmark_lower',
                             'half_information_ratio_benchmark_lower', 'one_year_information_ratio_benchmark_lower', 'two_year_information_ratio_benchmark_lower',
                             'three_year_information_ratio_benchmark_lower', 'this_month_information_ratio_benchmark_lower', 'this_quarter_information_ratio_benchmark_lower',
                             'this_year_information_ratio_benchmark_lower', 'establishment_information_ratio_benchmark_lower',
                             'seven_day_information_ratio_benchmark_upper', 'month_information_ratio_benchmark_upper', 'quarter_information_ratio_benchmark_upper',
                             'half_information_ratio_benchmark_upper', 'one_year_information_ratio_benchmark_upper', 'two_year_information_ratio_benchmark_upper',
                             'three_year_information_ratio_benchmark_upper', 'this_month_information_ratio_benchmark_upper', 'this_quarter_information_ratio_benchmark_upper',
                             'this_year_information_ratio_benchmark_upper', 'establishment_information_ratio_benchmark_upper']
    :return: DataFrame, 7日年化单利收益率为基础的信息比率指标表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['information_ratio',
                    'information_ratio_benchmark_lower',
                    'information_ratio_benchmark_upper',
                    'information_ratio_below_benchmark_lower',
                    'information_ratio_benchmark_lower_deviation',
                    'information_ratio_benchmark_upper_deviation']
            分别对应的是表1：近7日、近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year', 'three_year',
                   'this_month', 'this_quarter', 'this_year', 'establishment']
    # 得到列名列表
    columns_list1 = Return_Empty_Result_List(index='_information_ratio', period_list=period_list[:4])
    columns_list2 = Return_Empty_Result_List(index='_information_ratio', period_list=period_list[4:7])
    columns_list3 = Return_Empty_Result_List(index='_information_ratio', period_list=period_list[7:])
    # 如果信息比率为空
    if information_ratio_seven_day_basis is None or information_ratio_seven_day_basis.empty:
        return Create_Product_Empty_Result(db_info=db_info,
                                           benchmark_data=information_ratio_benchmark_seven_day_basis,
                                           columns_list=columns_list1, number=1), \
            Create_Product_Empty_Result(db_info=db_info,
                                        benchmark_data=information_ratio_benchmark_seven_day_basis,
                                        columns_list=columns_list2, number=1), \
            Create_Product_Empty_Result(db_info=db_info,
                                        benchmark_data=information_ratio_benchmark_seven_day_basis,
                                        columns_list=columns_list3, number=1)
    # 如果信息比率不为空
    else:
        # 复制信息比率数据
        use_information = information_ratio_seven_day_basis.copy()
        # 如果业绩比较基准信息比率为空
        if information_ratio_benchmark_seven_day_basis is None or information_ratio_benchmark_seven_day_basis.empty:
            # 设置业绩比较基准列名列表
            use_information_ratio_benchmark_columns = (
                    [x + '_information_ratio_benchmark_lower' for x in period_list]
                    + [x + '_information_ratio_benchmark_upper' for x in period_list])
            # 设置空的业绩比较基准数据
            use_information_ratio_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_information_ratio_benchmark_columns)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果
            use_information_ratio_benchmark = information_ratio_benchmark_seven_day_basis.copy()
        # 得到对应的数据内容
        mid_result = Create_Table1(product_data=use_information, benchmark_data=use_information_ratio_benchmark,
                                   number=1)
        # 补充常见的列
        result1 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, :24])
        result2 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 24:42])
        result3 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result.iloc[:, 42:])
        return result1, result2, result3


def Create_Seven_Day_Supplement_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                      volatility_seven_day_basis: pd.DataFrame,
                                      volatility_benchmark_seven_day_basis: pd.DataFrame,
                                      downward_volatility_seven_day_basis: pd.DataFrame,
                                      downward_volatility_benchmark_seven_day_basis: pd.DataFrame,
                                      sharpe_seven_day_basis: pd.DataFrame,
                                      sharpe_benchmark_seven_day_basis: pd.DataFrame,
                                      sortino_seven_day_basis: pd.DataFrame,
                                      sortino_benchmark_seven_day_basis: pd.DataFrame,
                                      calmar_seven_day_basis: pd.DataFrame,
                                      calmar_benchmark_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    创建7日维度的数据补充表
    :param db_info: DataBaseInfo, 数据库信息获取类
    :param volatility_seven_day_basis: DataFrame, 波动率，index是日期序列，和daily_growth一致
    :param volatility_benchmark_seven_day_basis: DataFrame, 业绩比较基准的波动率
    :param downward_volatility_seven_day_basis: DataFrame, 下行波动率，index是日期序列，和daily_growth一致
    :param downward_volatility_benchmark_seven_day_basis: DataFrame, 业绩比较基准的下行波动率
    :param sharpe_seven_day_basis: DataFrame, 夏普比率，index是日期序列，和daily_growth一致
    :param sharpe_benchmark_seven_day_basis: DataFrame, 业绩比较基准的夏普比率
    :param sortino_seven_day_basis: DataFrame, 索提诺比率，index是日期序列，和daily_growth一致
    :param sortino_benchmark_seven_day_basis: DataFrame, 业绩比较基准的索提诺比率
    :param calmar_seven_day_basis: DataFrame, 卡玛比率，index是日期序列，和daily_growth一致
    :param calmar_benchmark_seven_day_basis: DataFrame, 业绩比较基准的卡玛比率
    :return: DataFrame, 7日维度的数据补充表，index是日期序列，
             columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
                    ** 包含['seven_day_volatility',
                            'seven_day_volatility_benchmark_lower',
                            'seven_day_volatility_benchmark_upper',
                            'seven_day_volatility_below_benchmark_lower',
                            'seven_day_volatility_benchmark_lower_deviation',
                            'seven_day_volatility_benchmark_upper_deviation',
                            'seven_day_downward_volatility',
                            'seven_day_downward_volatility_benchmark_lower',
                            'seven_day_downward_volatility_benchmark_upper',
                            'seven_day_downward_volatility_below_benchmark_lower',
                            'seven_day_downward_volatility_benchmark_lower_deviation',
                            'seven_day_downward_volatility_benchmark_upper_deviation',
                            'seven_day_sharpe',
                            'seven_day_sharpe_benchmark_lower',
                            'seven_day_sharpe_benchmark_upper',
                            'seven_day_sharpe_below_benchmark_lower',
                            'seven_day_sharpe_benchmark_lower_deviation',
                            'seven_day_sharpe_benchmark_upper_deviation',
                            'seven_day_sortino',
                            'seven_day_sortino_benchmark_lower',
                            'seven_day_sortino_benchmark_upper',
                            'seven_day_sortino_below_benchmark_lower',
                            'seven_day_sortino_benchmark_lower_deviation',
                            'seven_day_sortino_benchmark_upper_deviation',]
                    分别对应的是波动率、下行波动率、夏普比率、索提诺比率、卡玛比率
    """
    # 如果所有产品指标都为空，但业绩比较基准数据不为空
    if (volatility_seven_day_basis is None or volatility_seven_day_basis.empty) \
            and (downward_volatility_seven_day_basis is None or downward_volatility_seven_day_basis.empty) \
            and (sharpe_seven_day_basis is None or sharpe_seven_day_basis.empty) \
            and (sortino_seven_day_basis is None or sortino_seven_day_basis.empty) \
            and (calmar_seven_day_basis is None or calmar_seven_day_basis.empty):
        # 构造业绩比较基准数据
        benchmark_parts = []
        if volatility_benchmark_seven_day_basis is not None and not volatility_benchmark_seven_day_basis.empty:
            benchmark_parts.append(volatility_benchmark_seven_day_basis[
                ['seven_day_volatility_benchmark_lower', 'seven_day_volatility_benchmark_upper']])
        if downward_volatility_benchmark_seven_day_basis is not None and \
                not downward_volatility_benchmark_seven_day_basis.empty:
            benchmark_parts.append(downward_volatility_benchmark_seven_day_basis[
                ['seven_day_downward_volatility_benchmark_lower',
                 'seven_day_downward_volatility_benchmark_upper']])
        if sharpe_benchmark_seven_day_basis is not None and not sharpe_benchmark_seven_day_basis.empty:
            benchmark_parts.append(sharpe_benchmark_seven_day_basis[
                ['seven_day_sharpe_benchmark_lower', 'seven_day_sharpe_benchmark_upper']])
        if sortino_benchmark_seven_day_basis is not None and not sortino_benchmark_seven_day_basis.empty:
            benchmark_parts.append(sortino_benchmark_seven_day_basis[
                ['seven_day_sortino_benchmark_lower', 'seven_day_sortino_benchmark_upper']])
        if calmar_benchmark_seven_day_basis is not None and not calmar_benchmark_seven_day_basis.empty:
            benchmark_parts.append(calmar_benchmark_seven_day_basis[
                ['seven_day_calmar_benchmark_lower', 'seven_day_calmar_benchmark_upper']])
        if benchmark_parts:
            use_benchmark_data = pd.concat(benchmark_parts, axis=1)
            # 得到列名列表
            columns_list = ['product_id', 'calculate_date']
            for metric in ['volatility', 'downward_volatility', 'sharpe', 'sortino', 'calmar']:
                columns_list += ['seven_day_' + metric,
                                 'seven_day_' + metric + '_benchmark_lower',
                                 'seven_day_' + metric + '_benchmark_upper',
                                 'seven_day_' + metric + '_below_benchmark_lower',
                                 'seven_day_' + metric + '_benchmark_lower_deviation',
                                 'seven_day_' + metric + '_benchmark_upper_deviation']
            columns_list += ['valid', 'create_time', 'update_time']
            return Create_Product_Empty_Result(db_info=db_info, benchmark_data=use_benchmark_data,
                                               columns_list=columns_list, number=1)
    # 开始获取需要的数据
    use_volatility = Use_Collumn_Result(data=volatility_seven_day_basis, name=['seven_day_volatility'])
    use_volatility_benchmark = Use_Collumn_Result(data=volatility_benchmark_seven_day_basis,
                                                  name=['seven_day_volatility_benchmark_lower',
                                                        'seven_day_volatility_benchmark_upper'])
    use_downward_volatility = Use_Collumn_Result(data=downward_volatility_seven_day_basis,
                                                 name=['seven_day_downward_volatility'])
    use_downward_volatility_benchmark = Use_Collumn_Result(data=downward_volatility_benchmark_seven_day_basis,
                                                           name=['seven_day_downward_volatility_benchmark_lower',
                                                                 'seven_day_downward_volatility_benchmark_upper'])
    use_sharpe = Use_Collumn_Result(data=sharpe_seven_day_basis, name=['seven_day_sharpe'])
    use_sharpe_benchmark = Use_Collumn_Result(data=sharpe_benchmark_seven_day_basis,
                                              name=['seven_day_sharpe_benchmark_lower',
                                                    'seven_day_sharpe_benchmark_upper'])
    use_sortino = Use_Collumn_Result(data=sortino_seven_day_basis, name=['seven_day_sortino'])
    use_sortino_benchmark = Use_Collumn_Result(data=sortino_benchmark_seven_day_basis,
                                               name=['seven_day_sortino_benchmark_lower',
                                                     'seven_day_sortino_benchmark_upper'])
    use_calmar = Use_Collumn_Result(data=calmar_seven_day_basis, name=['seven_day_calmar'])
    use_calmar_benchmark = Use_Collumn_Result(data=calmar_benchmark_seven_day_basis,
                                              name=['seven_day_calmar_benchmark_lower',
                                                    'seven_day_calmar_benchmark_upper'])
    # 开始拼接数据
    use_date = pd.concat([use_volatility, use_downward_volatility, use_sharpe, use_sortino, use_calmar], axis=1)
    use_date_benchmark = pd.concat([use_volatility_benchmark, use_downward_volatility_benchmark, use_sharpe_benchmark,
                                    use_sortino_benchmark, use_calmar_benchmark, ], axis=1)
    # 得到结果
    mid_result = Create_Table1(product_data=use_date, benchmark_data=use_date_benchmark, number=1)
    # 补充常见的列
    result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
    return result


def Create_This_Month_Supplement_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                       accumulated_return: pd.DataFrame,
                                       annualized_simple_return: pd.DataFrame,
                                       annualized_compound_return: pd.DataFrame,
                                       before_fixed_fee_accumulated_return: pd.DataFrame,
                                       before_fixed_fee_annualized_simple_return: pd.DataFrame,
                                       before_fixed_fee_annualized_compound_return: pd.DataFrame,
                                       accumulated_return_benchmark: pd.DataFrame,
                                       annualized_simple_return_benchmark: pd.DataFrame,
                                       annualized_compound_return_benchmark: pd.DataFrame,
                                       max_drawdown: pd.DataFrame,
                                       max_drawdown_benchmark: pd.DataFrame,
                                       volatility_seven_day_basis: pd.DataFrame,
                                       volatility_benchmark_seven_day_basis: pd.DataFrame,
                                       downward_volatility_seven_day_basis: pd.DataFrame,
                                       downward_volatility_benchmark_seven_day_basis: pd.DataFrame,
                                       skewness_seven_day_basis: pd.DataFrame,
                                       skewness_benchmark_seven_day_basis: pd.DataFrame,
                                       kurtosis_seven_day_basis: pd.DataFrame,
                                       kurtosis_benchmark_seven_day_basis: pd.DataFrame,
                                       sharpe_seven_day_basis: pd.DataFrame,
                                       sharpe_benchmark_seven_day_basis: pd.DataFrame,
                                       sortino_seven_day_basis: pd.DataFrame,
                                       sortino_benchmark_seven_day_basis: pd.DataFrame,
                                       calmar_seven_day_basis: pd.DataFrame,
                                       calmar_benchmark_seven_day_basis: pd.DataFrame) -> tuple[
    pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    创建本月以来的数据补充表
    :param db_info: DataBaseInfo, 数据库信息获取类
    :param accumulated_return: DataFrame, index是日期序列，和daily_growth一致
    :param annualized_simple_return: DataFrame, 年化单利收益率，index是日期序列，
    :param annualized_compound_return: DataFrame, 年化复利收益率，index是日期序列
    :param before_fixed_fee_accumulated_return: DataFrame, 固定费前累计收益率，index是日期序列，和daily_growth一致
    :param before_fixed_fee_annualized_simple_return: DataFrame, 固定费前年化单利收益率
    :param before_fixed_fee_annualized_compound_return: DataFrame, 固定费前年化复利收益率
    :param accumulated_return_benchmark: DataFrame, 业绩比较基准累计收益率，index是与daily_growth一致的结果
    :param annualized_simple_return_benchmark: DataFrame, 年化单利收益率，index是日期序列
    :param annualized_compound_return_benchmark: DataFrame, 年化复利收益率，index是日期序列
    :param max_drawdown: DataFrame, 最大回撤，index是日期序列，和daily_growth一致
    :param max_drawdown_benchmark: DataFrame, 业绩比较基准的最大回撤
    :param volatility_seven_day_basis: DataFrame, 波动率，index是日期序列，和daily_growth一致
    :param volatility_benchmark_seven_day_basis: DataFrame, 业绩比较基准的波动率
    :param downward_volatility_seven_day_basis: DataFrame, 下行波动率，index是日期序列，和daily_growth一致
    :param downward_volatility_benchmark_seven_day_basis: DataFrame, 业绩比较基准的下行波动率
    :param skewness_seven_day_basis: DataFrame, 偏度，index是日期序列，和daily_growth一致
    :param skewness_benchmark_seven_day_basis: DataFrame, 业绩比较基准的偏度
    :param kurtosis_seven_day_basis: DataFrame, 峰度，index是日期序列，和daily_growth一致
    :param kurtosis_benchmark_seven_day_basis: DataFrame, 业绩比较基准的峰度
    :param sharpe_seven_day_basis: DataFrame, 夏普比率，index是日期序列，和daily_growth一致
    :param sharpe_benchmark_seven_day_basis: DataFrame, 业绩比较基准的夏普比率
    :param sortino_seven_day_basis: DataFrame, 索提诺比率，index是日期序列，和daily_growth一致
    :param sortino_benchmark_seven_day_basis: DataFrame, 业绩比较基准的索提诺比率
    :param calmar_seven_day_basis: DataFrame, 卡玛比率，index是日期序列，和daily_growth一致
    :param calmar_benchmark_seven_day_basis: DataFrame, 业绩比较基准的卡玛比率
    :return: DataFrame, 本月以来的数据补充表，index是日期序列，
             columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
                    分别对应的是表1：累计收益率、年化单利收益率、年化复利收益率
                                表2：固定费前累计收益率、固定费前年化单利收益率、固定费前年化复利收益率
                                表3：最大回撤、波动率、下行波动率、偏度、峰度、
                                表4：夏普比率、索提诺比率、卡玛比率、
            表1字段： ['this_month_accumulated_return',
                       'this_month_accumulated_return_benchmark_lower',
                       'this_month_accumulated_return_benchmark_upper',
                       'this_month_accumulated_return_below_benchmark_lower',
                       'this_month_accumulated_return_benchmark_lower_deviation',
                       'this_month_accumulated_return_benchmark_upper_deviation',
                       'this_month_annualized_simple_return',
                       'this_month_annualized_simple_return_benchmark_lower',
                       'this_month_annualized_simple_return_benchmark_upper',
                       'this_month_annualized_simple_return_below_benchmark_lower',
                       'this_month_annualized_simple_return_benchmark_lower_deviation',
                       'this_month_annualized_simple_return_benchmark_upper_deviation',
                       'this_month_annualized_compound_return',
                       'this_month_annualized_compound_return_benchmark_lower',
                       'this_month_annualized_compound_return_benchmark_upper',
                       'this_month_annualized_compound_return_below_benchmark_lower',
                       'this_month_annualized_compound_return_benchmark_lower_deviation',
                       'this_month_annualized_compound_return_benchmark_upper_deviation',]
            表2字段： ['this_month_before_fixed_fee_accumulated_return',
                       'this_month_accumulated_return_benchmark_lower',
                       'this_month_accumulated_return_benchmark_upper',
                       'this_month_accumulated_return_below_benchmark_lower',
                       'this_month_accumulated_return_benchmark_lower_deviation',
                       'this_month_accumulated_return_benchmark_upper_deviation',
                       'this_month_before_fixed_fee_annualized_simple_return',
                       'this_month_annualized_simple_return_benchmark_lower',
                       'this_month_annualized_simple_return_benchmark_upper',
                       'this_month_annualized_simple_return_below_benchmark_lower',
                       'this_month_annualized_simple_return_benchmark_lower_deviation',
                       'this_month_annualized_simple_return_benchmark_upper_deviation',
                       'this_month_before_fixed_fee_annualized_compound_return',
                       'this_month_annualized_compound_return_benchmark_lower',
                       'this_month_annualized_compound_return_benchmark_upper',
                       'this_month_annualized_compound_return_below_benchmark_lower',
                       'this_month_annualized_compound_return_benchmark_lower_deviation',
                       'this_month_annualized_compound_return_benchmark_upper_deviation',]
            表3字段： ['this_month_max_drawdown',
                       'this_month_max_drawdown_benchmark_lower',
                       'this_month_max_drawdown_benchmark_upper',
                       'this_month_max_drawdown_below_benchmark_lower',
                       'this_month_max_drawdown_benchmark_lower_deviation',
                       'this_month_max_drawdown_benchmark_upper_deviation',
                       'this_month_volatility', 'this_month_volatility_benchmark_lower',
                       'this_month_volatility_benchmark_upper',
                       'this_month_volatility_below_benchmark_lower',
                       'this_month_volatility_benchmark_lower_deviation',
                       'this_month_volatility_benchmark_upper_deviation',
                       'this_month_downward_volatility',
                       'this_month_downward_volatility_benchmark_lower',
                       'this_month_downward_volatility_benchmark_upper',
                       'this_month_downward_volatility_below_benchmark_lower',
                       'this_month_downward_volatility_benchmark_lower_deviation',
                       'this_month_downward_volatility_benchmark_upper_deviation',
                       'this_month_skewness', 'this_month_skewness_benchmark_lower',
                       'this_month_skewness_benchmark_upper',
                       'this_month_skewness_below_benchmark_lower',
                       'this_month_skewness_benchmark_lower_deviation',
                       'this_month_skewness_benchmark_upper_deviation', 'this_month_kurtosis',
                       'this_month_kurtosis_benchmark_lower',
                       'this_month_kurtosis_benchmark_upper',
                       'this_month_kurtosis_below_benchmark_lower',
                       'this_month_kurtosis_benchmark_lower_deviation',
                       'this_month_kurtosis_benchmark_upper_deviation',]
            表4字段： ['this_month_sharpe',
                       'this_month_sharpe_benchmark_lower',
                       'this_month_sharpe_benchmark_upper',
                       'this_month_sharpe_below_benchmark_lower',
                       'this_month_sharpe_benchmark_lower_deviation',
                       'this_month_sharpe_benchmark_upper_deviation', 'this_month_sortino',
                       'this_month_sortino_benchmark_lower',
                       'this_month_sortino_benchmark_upper',
                       'this_month_sortino_below_benchmark_lower',
                       'this_month_sortino_benchmark_lower_deviation',
                       'this_month_sortino_benchmark_upper_deviation', 'this_month_calmar',
                       'this_month_calmar_benchmark_lower',
                       'this_month_calmar_benchmark_upper',
                       'this_month_calmar_below_benchmark_lower',
                       'this_month_calmar_benchmark_lower_deviation',
                       'this_month_calmar_benchmark_upper_deviation',]
    """
    # 如果所有产品指标都为空，但业绩比较基准数据不为空
    if (accumulated_return is None or accumulated_return.empty) \
            and (annualized_simple_return is None or annualized_simple_return.empty) \
            and (annualized_compound_return is None or annualized_compound_return.empty) \
            and (before_fixed_fee_accumulated_return is None or before_fixed_fee_accumulated_return.empty) \
            and (before_fixed_fee_annualized_simple_return is None or before_fixed_fee_annualized_simple_return.empty) \
            and (before_fixed_fee_annualized_compound_return is None or before_fixed_fee_annualized_compound_return.empty) \
            and (max_drawdown is None or max_drawdown.empty) \
            and (volatility_seven_day_basis is None or volatility_seven_day_basis.empty) \
            and (downward_volatility_seven_day_basis is None or downward_volatility_seven_day_basis.empty) \
            and (skewness_seven_day_basis is None or skewness_seven_day_basis.empty) \
            and (kurtosis_seven_day_basis is None or kurtosis_seven_day_basis.empty) \
            and (sharpe_seven_day_basis is None or sharpe_seven_day_basis.empty) \
            and (sortino_seven_day_basis is None or sortino_seven_day_basis.empty) \
            and (calmar_seven_day_basis is None or calmar_seven_day_basis.empty):
        # 构造业绩比较基准数据
        benchmark_parts12 = []
        benchmark_parts3 = []
        benchmark_parts4 = []
        if accumulated_return_benchmark is not None and not accumulated_return_benchmark.empty:
            benchmark_parts12.append(accumulated_return_benchmark[
                ['this_month_accumulated_return_benchmark_lower',
                 'this_month_accumulated_return_benchmark_upper']])
        if annualized_simple_return_benchmark is not None and not annualized_simple_return_benchmark.empty:
            benchmark_parts12.append(annualized_simple_return_benchmark[
                ['this_month_annualized_simple_return_benchmark_lower',
                 'this_month_annualized_simple_return_benchmark_upper']])
        if annualized_compound_return_benchmark is not None and not annualized_compound_return_benchmark.empty:
            benchmark_parts12.append(annualized_compound_return_benchmark[
                ['this_month_annualized_compound_return_benchmark_lower',
                 'this_month_annualized_compound_return_benchmark_upper']])
        if max_drawdown_benchmark is not None and not max_drawdown_benchmark.empty:
            benchmark_parts3.append(max_drawdown_benchmark[
                ['this_month_max_drawdown_benchmark_lower', 'this_month_max_drawdown_benchmark_upper']])
        if volatility_benchmark_seven_day_basis is not None and not volatility_benchmark_seven_day_basis.empty:
            benchmark_parts3.append(volatility_benchmark_seven_day_basis[
                ['this_month_volatility_benchmark_lower', 'this_month_volatility_benchmark_upper']])
        if downward_volatility_benchmark_seven_day_basis is not None and \
                not downward_volatility_benchmark_seven_day_basis.empty:
            benchmark_parts3.append(downward_volatility_benchmark_seven_day_basis[
                ['this_month_downward_volatility_benchmark_lower',
                 'this_month_downward_volatility_benchmark_upper']])
        if skewness_benchmark_seven_day_basis is not None and not skewness_benchmark_seven_day_basis.empty:
            benchmark_parts3.append(skewness_benchmark_seven_day_basis[
                ['this_month_skewness_benchmark_lower', 'this_month_skewness_benchmark_upper']])
        if kurtosis_benchmark_seven_day_basis is not None and not kurtosis_benchmark_seven_day_basis.empty:
            benchmark_parts3.append(kurtosis_benchmark_seven_day_basis[
                ['this_month_kurtosis_benchmark_lower', 'this_month_kurtosis_benchmark_upper']])
        if sharpe_benchmark_seven_day_basis is not None and not sharpe_benchmark_seven_day_basis.empty:
            benchmark_parts4.append(sharpe_benchmark_seven_day_basis[
                ['this_month_sharpe_benchmark_lower', 'this_month_sharpe_benchmark_upper']])
        if sortino_benchmark_seven_day_basis is not None and not sortino_benchmark_seven_day_basis.empty:
            benchmark_parts4.append(sortino_benchmark_seven_day_basis[
                ['this_month_sortino_benchmark_lower', 'this_month_sortino_benchmark_upper']])
        if calmar_benchmark_seven_day_basis is not None and not calmar_benchmark_seven_day_basis.empty:
            benchmark_parts4.append(calmar_benchmark_seven_day_basis[
                ['this_month_calmar_benchmark_lower', 'this_month_calmar_benchmark_upper']])
        # 只有存在业绩比较基准数据时才进行回退
        if benchmark_parts12 or benchmark_parts3 or benchmark_parts4:
            # 得到列名列表
            columns_list1 = ['product_id', 'calculate_date']
            for metric_base in ['accumulated_return', 'annualized_simple_return', 'annualized_compound_return']:
                columns_list1 += ['this_month_' + metric_base,
                                  'this_month_' + metric_base + '_benchmark_lower',
                                  'this_month_' + metric_base + '_benchmark_upper',
                                  'this_month_' + metric_base + '_below_benchmark_lower',
                                  'this_month_' + metric_base + '_benchmark_lower_deviation',
                                  'this_month_' + metric_base + '_benchmark_upper_deviation']
            columns_list1 += ['valid', 'create_time', 'update_time']
            columns_list2 = ['product_id', 'calculate_date']
            for metric_base in ['accumulated_return', 'annualized_simple_return', 'annualized_compound_return']:
                columns_list2 += ['this_month_before_fixed_fee_' + metric_base,
                                  'this_month_' + metric_base + '_benchmark_lower',
                                  'this_month_' + metric_base + '_benchmark_upper',
                                  'this_month_' + metric_base + '_below_benchmark_lower',
                                  'this_month_' + metric_base + '_benchmark_lower_deviation',
                                  'this_month_' + metric_base + '_benchmark_upper_deviation']
            columns_list2 += ['valid', 'create_time', 'update_time']
            columns_list3 = ['product_id', 'calculate_date']
            for metric_base in ['max_drawdown', 'volatility', 'downward_volatility', 'skewness', 'kurtosis']:
                columns_list3 += ['this_month_' + metric_base,
                                  'this_month_' + metric_base + '_benchmark_lower',
                                  'this_month_' + metric_base + '_benchmark_upper',
                                  'this_month_' + metric_base + '_below_benchmark_lower',
                                  'this_month_' + metric_base + '_benchmark_lower_deviation',
                                  'this_month_' + metric_base + '_benchmark_upper_deviation']
            columns_list3 += ['valid', 'create_time', 'update_time']
            columns_list4 = ['product_id', 'calculate_date']
            for metric_base in ['sharpe', 'sortino', 'calmar']:
                columns_list4 += ['this_month_' + metric_base,
                                  'this_month_' + metric_base + '_benchmark_lower',
                                  'this_month_' + metric_base + '_benchmark_upper',
                                  'this_month_' + metric_base + '_below_benchmark_lower',
                                  'this_month_' + metric_base + '_benchmark_lower_deviation',
                                  'this_month_' + metric_base + '_benchmark_upper_deviation']
            columns_list4 += ['valid', 'create_time', 'update_time']
            # 拼接结果
            use_benchmark_data12 = pd.concat(benchmark_parts12, axis=1) if benchmark_parts12 else pd.DataFrame()
            use_benchmark_data3 = pd.concat(benchmark_parts3, axis=1) if benchmark_parts3 else pd.DataFrame()
            use_benchmark_data4 = pd.concat(benchmark_parts4, axis=1) if benchmark_parts4 else pd.DataFrame()
            result1 = Create_Product_Empty_Result(db_info=db_info, benchmark_data=use_benchmark_data12,
                                                  columns_list=columns_list1, number=100)
            result2 = Create_Product_Empty_Result(db_info=db_info, benchmark_data=use_benchmark_data12,
                                                  columns_list=columns_list2, number=100)
            result3 = Create_Product_Empty_Result(db_info=db_info, benchmark_data=use_benchmark_data3,
                                                  columns_list=columns_list3, number=1)
            result4 = Create_Product_Empty_Result(db_info=db_info, benchmark_data=use_benchmark_data4,
                                                  columns_list=columns_list4, number=1)
            return result1, result2, result3, result4
    # 开始获取需要的数据
    use_accumulated_return = Use_Collumn_Result(data=accumulated_return, name=['this_month_accumulated_return'])
    use_annualized_simple_return = Use_Collumn_Result(data=annualized_simple_return,
                                                      name=['this_month_annualized_simple_return'])
    use_annualized_compound_return = Use_Collumn_Result(data=annualized_compound_return,
                                                        name=['this_month_annualized_compound_return'])
    use_before_fixed_fee_accumulated_return = Use_Collumn_Result(
        data=before_fixed_fee_accumulated_return,
        name=['this_month_before_fixed_fee_accumulated_return'])
    use_before_fixed_fee_annualized_simple_return = Use_Collumn_Result(
        data=before_fixed_fee_annualized_simple_return,
        name=['this_month_before_fixed_fee_annualized_simple_return'])
    use_before_fixed_fee_annualized_compound_return = Use_Collumn_Result(
        data=before_fixed_fee_annualized_compound_return,
        name=['this_month_before_fixed_fee_annualized_compound_return'])
    use_accumulated_return_benchmark = Use_Collumn_Result(
        data=accumulated_return_benchmark,
        name=['this_month_accumulated_return_benchmark_lower',
              'this_month_accumulated_return_benchmark_upper'])
    use_annualized_simple_return_benchmark = Use_Collumn_Result(
        data=annualized_simple_return_benchmark,
        name=['this_month_annualized_simple_return_benchmark_lower',
              'this_month_annualized_simple_return_benchmark_upper'])
    use_annualized_compound_return_benchmark = Use_Collumn_Result(
        data=annualized_compound_return_benchmark,
        name=['this_month_annualized_compound_return_benchmark_lower',
              'this_month_annualized_compound_return_benchmark_upper'])
    use_max_drawdown = Use_Collumn_Result(data=max_drawdown, name=['this_month_max_drawdown'])
    use_max_drawdown_benchmark = Use_Collumn_Result(data=max_drawdown_benchmark,
                                                    name=['this_month_max_drawdown_benchmark_lower',
                                                          'this_month_max_drawdown_benchmark_upper'])
    use_volatility = Use_Collumn_Result(data=volatility_seven_day_basis, name=['this_month_volatility'])
    use_volatility_benchmark = Use_Collumn_Result(data=volatility_benchmark_seven_day_basis,
                                                  name=['this_month_volatility_benchmark_lower',
                                                        'this_month_volatility_benchmark_upper'])
    use_downward_volatility = Use_Collumn_Result(data=downward_volatility_seven_day_basis,
                                                 name=['this_month_downward_volatility'])
    use_downward_volatility_benchmark = Use_Collumn_Result(data=downward_volatility_benchmark_seven_day_basis,
                                                           name=['this_month_downward_volatility_benchmark_lower',
                                                                 'this_month_downward_volatility_benchmark_upper'])
    use_skewness = Use_Collumn_Result(data=skewness_seven_day_basis, name=['this_month_skewness'])
    use_skewness_benchmark = Use_Collumn_Result(data=skewness_benchmark_seven_day_basis,
                                                name=['this_month_skewness_benchmark_lower',
                                                      'this_month_skewness_benchmark_upper'])
    use_kurtosis = Use_Collumn_Result(data=kurtosis_seven_day_basis, name=['this_month_kurtosis'])
    use_kurtosis_benchmark = Use_Collumn_Result(data=kurtosis_benchmark_seven_day_basis,
                                                name=['this_month_kurtosis_benchmark_lower',
                                                      'this_month_kurtosis_benchmark_upper'])
    use_sharpe = Use_Collumn_Result(data=sharpe_seven_day_basis, name=['this_month_sharpe'])
    use_sharpe_benchmark = Use_Collumn_Result(data=sharpe_benchmark_seven_day_basis,
                                              name=['this_month_sharpe_benchmark_lower',
                                                    'this_month_sharpe_benchmark_upper'])
    use_sortino = Use_Collumn_Result(data=sortino_seven_day_basis, name=['this_month_sortino'])
    use_sortino_benchmark = Use_Collumn_Result(data=sortino_benchmark_seven_day_basis,
                                               name=['this_month_sortino_benchmark_lower',
                                                     'this_month_sortino_benchmark_upper'])
    use_calmar = Use_Collumn_Result(data=calmar_seven_day_basis, name=['this_month_calmar'])
    use_calmar_benchmark = Use_Collumn_Result(data=calmar_benchmark_seven_day_basis,
                                              name=['this_month_calmar_benchmark_lower',
                                                    'this_month_calmar_benchmark_upper'])
    # 开始拼接数据
    use_data1 = pd.concat([use_accumulated_return,
                           use_annualized_simple_return,
                           use_annualized_compound_return], axis=1)
    use_data_benchmark1 = pd.concat([use_accumulated_return_benchmark,
                                     use_annualized_simple_return_benchmark,
                                     use_annualized_compound_return_benchmark], axis=1)
    use_data2 = pd.concat([use_before_fixed_fee_accumulated_return,
                           use_before_fixed_fee_annualized_simple_return,
                           use_before_fixed_fee_annualized_compound_return], axis=1)
    use_data_benchmark2 = pd.concat([use_accumulated_return_benchmark,
                                     use_annualized_simple_return_benchmark,
                                     use_annualized_compound_return_benchmark], axis=1)
    use_data3 = pd.concat([use_max_drawdown, use_volatility, use_downward_volatility, use_skewness, use_kurtosis],
                          axis=1)
    use_data_benchmark3 = pd.concat(
        [use_max_drawdown_benchmark, use_volatility_benchmark, use_downward_volatility_benchmark,
         use_skewness_benchmark, use_kurtosis_benchmark], axis=1)
    use_data4 = pd.concat([use_sharpe, use_sortino, use_calmar, ], axis=1)
    use_data_benchmark4 = pd.concat(
        [use_sharpe_benchmark, use_sortino_benchmark, use_calmar_benchmark, ], axis=1)
    # 得到列名字典
    use_dict1 = {'this_month_before_fixed_fee_accumulated_return': 'this_month_accumulated_return',
                 'this_month_before_fixed_fee_annualized_simple_return': 'this_month_annualized_simple_return',
                 'this_month_before_fixed_fee_annualized_compound_return': 'this_month_annualized_compound_return'}
    use_dict2 = dict(zip(use_dict1.values(), use_dict1.keys()))
    # 调整列名，为了方便后面可以直接使用
    use_data2.columns = [use_dict1[x] if x in use_dict1.keys() else x for x in use_data2.columns]
    # 得到结果
    mid_result1 = Create_Table1(product_data=use_data1, benchmark_data=use_data_benchmark1, number=100)
    mid_result2 = Create_Table1(product_data=use_data2, benchmark_data=use_data_benchmark2, number=100)
    mid_result3 = Create_Table1(product_data=use_data3, benchmark_data=use_data_benchmark3, number=1)
    mid_result4 = Create_Table1(product_data=use_data4, benchmark_data=use_data_benchmark4, number=1)
    # 将列名调整回去
    mid_result2.columns = [use_dict2[x] if x in use_dict2.keys() else x for x in mid_result2.columns]
    # 补充常见的列
    result1 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result1)
    result2 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result2)
    result3 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result3)
    result4 = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result4)
    return result1, result2, result3, result4


def Create_Xingyin_Customise_Index_Table(db_info: DataBase_Info_module.DataBaseInfo, accumulated_return: pd.DataFrame,
                                         annualized_simple_return: pd.DataFrame,
                                         annualized_compound_return: pd.DataFrame,
                                         max_drawdown: pd.DataFrame,
                                         volatility_seven_day_basis: pd.DataFrame,
                                         downward_volatility_seven_day_basis: pd.DataFrame,
                                         nine_month_index: pd.DataFrame) -> pd.DataFrame:
    """
    计算兴银理财定制指标表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param accumulated_return: DataFrame, index是日期序列，和daily_growth一致
    :param annualized_simple_return: DataFrame, 年化单利收益率，index是日期序列，
    :param annualized_compound_return: DataFrame, 年化复利收益率，index是日期序列
    :param max_drawdown: DataFrame, 最大回撤，index是日期序列，和daily_growth一致
    :param volatility_seven_day_basis: DataFrame, 波动率，index是日期序列，和daily_growth一致
    :param downward_volatility_seven_day_basis: DataFrame, 下行波动率，index是日期序列，和daily_growth一致
    :param nine_month_index: DataFrame, 9个月以来的定制指标，
            包含了9个月累计收益率（%）、近9个月年化单利收益率（%）、近9个月年化复利收益率（%）
                近9个月最大回撤率、近9个月收益波动率、近9个月收益下行波动率
    :return: DataFrame, 兴银理财定制指标表，index是日期序列，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
                    ** 包含近9个月累计收益率（%）、近9个月年化单利收益率（%）、近9个月年化复利收益率（%）
                        7日最大回撤率、近9个月最大回撤率、7日收益波动率、7日收益下行波动率、
                        近9个月收益波动率、近9个月收益下行波动率、本月以来累计收益率（%）、
                        本月以来年化单利收益率（%）、本月以来年化复利收益率（%）
    """
    # 初始化列名列表
    columns_list = ['nine_month_accumulated_return',
                    'nine_month_annualized_simple_return', 'nine_month_annualized_compound_return',
                    'seven_day_max_drawdown', 'nine_month_max_drawdown', 'seven_day_volatility',
                    'seven_day_downward_volatility', 'nine_month_volatility',
                    'nine_month_downward_volatility', 'this_month_accumulated_return',
                    'this_month_annualized_simple_return', 'this_month_annualized_compound_return']
    # 初始化结果
    mid_result = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 调整日期范围，因为9个月以来的数据日期最准，既考虑了daily_growth的日期范围，也考虑了combined_net_value的日期范围
    mid_result = mid_result.reindex(nine_month_index.index)
    # 开始获取需要的数据
    use_accumulated_return = Use_Collumn_Result(data=accumulated_return, name=['this_month_accumulated_return'])
    use_annualized_simple_return = Use_Collumn_Result(data=annualized_simple_return,
                                                      name=['this_month_annualized_simple_return'])
    use_annualized_compound_return = Use_Collumn_Result(data=annualized_compound_return,
                                                        name=['this_month_annualized_compound_return'])
    use_max_drawdown = Use_Collumn_Result(data=max_drawdown, name=['seven_day_max_drawdown'])
    use_volatility = Use_Collumn_Result(data=volatility_seven_day_basis, name=['seven_day_volatility'])
    use_downward_volatility = Use_Collumn_Result(data=downward_volatility_seven_day_basis,
                                                 name=['seven_day_downward_volatility'])
    # 然后赋值
    mid_result[nine_month_index.columns] = nine_month_index
    mid_result[use_accumulated_return.columns] = use_accumulated_return
    mid_result[use_annualized_simple_return.columns] = use_annualized_simple_return
    mid_result[use_annualized_compound_return.columns] = use_annualized_compound_return
    mid_result[use_max_drawdown.columns] = use_max_drawdown
    mid_result[use_volatility.columns] = use_volatility
    mid_result[use_downward_volatility.columns] = use_downward_volatility
    # 获取收益率列名
    return_columns = ['nine_month_accumulated_return',
                      'nine_month_annualized_simple_return',
                      'nine_month_annualized_compound_return',
                      'this_month_accumulated_return',
                      'this_month_annualized_simple_return',
                      'this_month_annualized_compound_return', ]
    # 最后收益率乘以100
    mid_result[return_columns] = mid_result[return_columns] * 100
    # 补充其他信息
    result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
    return result


def Create_Table_Open_Period(db_info: DataBase_Info_module.DataBaseInfo, open_period_index: pd.DataFrame,
                             open_period_index_benchmark: pd.DataFrame,
                             index_list: list, number: int):
    """
    创建开放周期指标表的内容
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param open_period_index: DataFrame, 开放周期指标
    :param open_period_index_benchmark: DataFrame, 开放周期业绩比较基准指标
    :param index_list: list, 指标名称列表
    :param number: int, 倍数
    :return: :return: DataFrame, 指标表，每个产品的列，都有6个对应内容，分别为：
            ['产品信息', '业绩比较基准下限', '业绩比较基准下限', '是否低于业绩比较基准下限',
            '业绩比较基准下限偏差', '业绩比较基准上限偏差']
            [index, index_benchmark_lower, index_benchmark_upper, index_below_benchmark_lower,
            index_benchmark_lower_deviation, index_benchmark_upper_deviation]
    """
    # 开始对列名列表进行扩充
    benchmark_columns_list = [x.replace('_seven_day_basis', '_benchmark_lower_seven_day_basis') \
                                  if '_seven_day_basis' in x else x + '_benchmark_lower' for x in index_list] \
                             + [x.replace('_seven_day_basis', '_benchmark_upper_seven_day_basis') \
                                    if '_seven_day_basis' in x else x + '_benchmark_upper' for x in index_list]
    # 开始初始化结果
    # 首先检查对应的数据是否存在，
    if open_period_index is None or open_period_index.empty:
        # 如果业绩比较基准数据为空，返回空数据
        if open_period_index_benchmark is None or open_period_index_benchmark.empty:
            return mydb_module.Return_Empty_Result(
                columns_list=['period_start_date', 'period_end_date'] + index_list + benchmark_columns_list)
        # 如果业绩比较基准数据不为空，则构造结果：产品指标列为空，业绩比较基准列填充
        all_columns_list = ['period_start_date', 'period_end_date']
        benchmark_part_columns = []
        for index in index_list:
            benchmark_lower_column = index.replace('_seven_day_basis', '_benchmark_lower_seven_day_basis') \
                if '_seven_day_basis' in index else index + '_benchmark_lower'
            benchmark_upper_column = index.replace('_seven_day_basis', '_benchmark_upper_seven_day_basis') \
                if '_seven_day_basis' in index else index + '_benchmark_upper'
            all_columns_list += [index, benchmark_lower_column, benchmark_upper_column,
                                 index + '_below_benchmark_lower',
                                 index + '_benchmark_lower_deviation',
                                 index + '_benchmark_upper_deviation']
            if benchmark_lower_column in open_period_index_benchmark.columns:
                benchmark_part_columns.append(benchmark_lower_column)
            if benchmark_upper_column in open_period_index_benchmark.columns:
                benchmark_part_columns.append(benchmark_upper_column)
        result = pd.DataFrame(columns=all_columns_list)
        # 填充period_start_date和period_end_date
        if 'period_start_date' in open_period_index_benchmark.columns and \
                'period_end_date' in open_period_index_benchmark.columns:
            result['period_start_date'] = open_period_index_benchmark['period_start_date'].values
            result['period_end_date'] = open_period_index_benchmark['period_end_date'].values
        # 填充业绩比较基准列
        for col in benchmark_part_columns:
            if col in result.columns:
                result[col] = (open_period_index_benchmark[col].astype('float') * number).round(10).values
        return result
    # 选取产品列名列表
    product_columns_list = open_period_index.columns.tolist()
    # 判断两边的列名列表是否一致
    if product_columns_list != ['period_start_date', 'period_end_date'] + index_list:
        # 进行报错
        raise ValueError('错误内容：开放周期指标表的列名列表对不上！数据的列表列表为{}，提供的列名列表为{}\n'
                         '报错位置：请检查Create_Table.py中Create_Table_Open_Period函数！\n'
                         '问题产品：{}'.format(product_columns_list[2:], index_list, db_info.product_id))
    # 初始化结果
    result = pd.DataFrame()
    # 循环遍历产品数据
    for index in index_list:
        # 得到实际使用的列表
        use_index_list = ['period_start_date', 'period_end_date'] + [index]
        # 得到对应产品数据，乘以相应倍数
        use_open_period_index = open_period_index[use_index_list].copy()
        # 乘以相应的倍数
        use_open_period_index[index] = use_open_period_index[index] * number
        # 选取10位小数
        use_open_period_index[index] = use_open_period_index[index].astype('float').round(10)
        # 得到对应的业绩比较基准列名列表
        benchmark_lower_column = index.replace('_seven_day_basis', '_benchmark_lower_seven_day_basis') \
            if '_seven_day_basis' in index else index + '_benchmark_lower'
        benchmark_upper_column = index.replace('_seven_day_basis', '_benchmark_upper_seven_day_basis') \
            if '_seven_day_basis' in index else index + '_benchmark_upper'
        # 如果有业绩比较基准数据，乘以相应倍数
        if open_period_index_benchmark is not None and not open_period_index_benchmark.empty:
            # 得到对应业绩比较基准数据
            use_open_period_index_benchmark = \
                open_period_index_benchmark[['period_start_date', 'period_end_date'] \
                                            + [benchmark_lower_column, benchmark_upper_column]]
            # 乘以相应倍数
            use_open_period_index_benchmark[benchmark_lower_column] = \
                use_open_period_index_benchmark[benchmark_lower_column] * number
            use_open_period_index_benchmark[benchmark_upper_column] = \
                use_open_period_index_benchmark[benchmark_upper_column] * number
            # 选取10位小数
            use_open_period_index_benchmark[benchmark_lower_column] = \
                use_open_period_index_benchmark[benchmark_lower_column].astype('float').round(10)
            use_open_period_index_benchmark[benchmark_upper_column] = \
                use_open_period_index_benchmark[benchmark_upper_column].astype('float').round(10)
            # 对对应的字段调整格式
            use_open_period_index[['period_start_date', 'period_end_date']] = \
                use_open_period_index[['period_start_date', 'period_end_date']].astype('datetime64[ns]')
            use_open_period_index_benchmark[['period_start_date', 'period_end_date']] = \
                use_open_period_index_benchmark[['period_start_date', 'period_end_date']].astype('datetime64[ns]')
            # 直接拼接结果
            merge_result = pd.merge(use_open_period_index,
                                    use_open_period_index_benchmark, how='left',
                                    on=['period_start_date', 'period_end_date'])
            # 防护旧版本 numpy 的 void() 报错
            _ensure_no_void_dtype(merge_result)
            """
            计算是否低于业绩比较基准下限
            """
            # 判断产品数据和业绩比较基准下限是否为空
            product_empty = merge_result[index].isna()
            benchmark_lower_empty = merge_result[benchmark_lower_column].isna()
            # 然后得到判断结果，低于业绩比较基准下限
            merge_result[index + '_below_benchmark_lower'] = (merge_result[index] < merge_result[benchmark_lower_column]).astype('float')
            # 接着有一项为空的值转为空值
            merge_result.loc[product_empty | benchmark_lower_empty, index + '_below_benchmark_lower'] = np.nan
            # 接着再赋值0和1
            merge_result.loc[merge_result[index + '_below_benchmark_lower'] == 1,
                             index + '_below_benchmark_lower'] = 1
            merge_result.loc[merge_result[index + '_below_benchmark_lower'] == 0,
                             index + '_below_benchmark_lower'] = 0
            """
            计算超出业绩比较基准下限和上限的部分
            """
            # 然后计算超出下限和超出上限的部分
            merge_result[index + '_benchmark_lower_deviation'] = \
                merge_result[index] - merge_result[benchmark_lower_column]
            merge_result[index + '_benchmark_upper_deviation'] = \
                merge_result[index] - merge_result[benchmark_upper_column]
        # 如果没有业绩比较基准数据
        else:
            # 设置原始数据
            merge_result = use_open_period_index.copy()
            # 直接将业绩比较结果赋值为空
            merge_result[benchmark_lower_column] = np.nan
            merge_result[benchmark_upper_column] = np.nan
            # 直接将新计算的结果赋值为空
            merge_result[index + '_below_benchmark_lower'] = np.nan
            merge_result[index + '_benchmark_lower_deviation'] = np.nan
            merge_result[index + '_benchmark_upper_deviation'] = np.nan
        # 如果结果为空
        if result.empty:
            # 那么直接将这次合并的结果赋值
            result = merge_result.copy()
        # 如果结果不为空
        else:
            # 那么直接将这次合并的结果赋值
            result = pd.merge(result, merge_result, how='outer', on=['period_start_date', 'period_end_date'])
    return result


def Create_Table_Open_Period2(db_info: DataBase_Info_module.DataBaseInfo, open_period_index: pd.DataFrame,
                              open_period_index_benchmark: pd.DataFrame,
                              index_list: list, number: int):
    """
    创建开放周期指标表2的内容，与开放周期指标表1的区别在于，增加了业绩比较基准中枢的内容
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param open_period_index: DataFrame, 开放周期指标
    :param open_period_index_benchmark: DataFrame, 开放周期业绩比较基准指标
    :param index_list: list, 指标名称列表
    :param number: int, 倍数
    :return: :return: DataFrame, 指标表，每个产品的列，都有6个对应内容，分别为：
            ['产品信息', '业绩比较基准下限', '业绩比较基准上限', '业绩比较基准中枢',
            '是否低于业绩比较基准下限', '是否低于业绩比较基准上限', '是否低于业绩比较基准中枢',
            '业绩比较基准下限偏差', '业绩比较基准上限偏差', '业绩比较基准中枢偏差']
            [index, index_benchmark_lower, index_benchmark_upper, index_benchmark_middle,
            index_below_benchmark_lower, index_below_benchmark_upper, index_below_benchmark_middle,
            index_benchmark_lower_deviation, index_benchmark_upper_deviation, index_below_benchmark_middle_deviation]
    """
    # 开始对列名列表进行扩充
    benchmark_columns_list = [x.replace('_seven_day_basis', '_benchmark_lower_seven_day_basis') \
                                  if '_seven_day_basis' in x else x + '_benchmark_lower' for x in index_list] \
                             + [x.replace('_seven_day_basis', '_benchmark_upper_seven_day_basis') \
                                    if '_seven_day_basis' in x else x + '_benchmark_upper' for x in index_list]
    # 开始初始化结果
    # 首先检查对应的数据是否存在，
    if open_period_index is None or open_period_index.empty:
        # 如果业绩比较基准数据为空，返回空数据
        if open_period_index_benchmark is None or open_period_index_benchmark.empty:
            return mydb_module.Return_Empty_Result(
                columns_list=['period_start_date', 'period_end_date'] + index_list + benchmark_columns_list)
        # 如果业绩比较基准数据不为空，则构造结果：产品指标列为空，业绩比较基准列填充
        all_columns_list = ['period_start_date', 'period_end_date']
        benchmark_part_columns = []
        for index in index_list:
            # 根据指标类型得到相应的业绩比较基准列名
            if 'before_fixed_fee' in index:
                benchmark_lower_column = index.replace('_before_fixed_fee', '') + '_benchmark_lower'
                benchmark_upper_column = index.replace('_before_fixed_fee', '') + '_benchmark_upper'
                benchmark_middle_column = index.replace('_before_fixed_fee', '') + '_benchmark_middle'
                below_benchmark_lower_column = index + '_below_benchmark_lower'
                below_benchmark_upper_column = index + '_below_benchmark_upper'
                below_benchmark_middle_column = index + '_below_benchmark_middle'
                benchmark_lower_deviation_column = index + '_benchmark_lower_deviation'
                benchmark_upper_deviation_column = index + '_benchmark_upper_deviation'
                benchmark_middle_deviation_column = index + '_benchmark_middle_deviation'
            elif '_seven_day_basis' in index:
                benchmark_lower_column = index.replace('_seven_day_basis', '_benchmark_lower_seven_day_basis')
                benchmark_upper_column = index.replace('_seven_day_basis', '_benchmark_upper_seven_day_basis')
                benchmark_middle_column = index.replace('_seven_day_basis', '_benchmark_middle_seven_day_basis')
                below_benchmark_lower_column = index.replace('_seven_day_basis', '_below_benchmark_lower_seven_day_basis')
                below_benchmark_upper_column = index.replace('_seven_day_basis', '_below_benchmark_upper_seven_day_basis')
                below_benchmark_middle_column = index.replace('_seven_day_basis', '_below_benchmark_middle_seven_day_basis')
                benchmark_lower_deviation_column = index.replace('_seven_day_basis',
                                                                 '_benchmark_lower_deviation_seven_day_basis')
                benchmark_upper_deviation_column = index.replace('_seven_day_basis',
                                                                 '_benchmark_upper_deviation_seven_day_basis')
                benchmark_middle_deviation_column = index.replace('_seven_day_basis',
                                                                  '_benchmark_middle_deviation_seven_day_basis')
            else:
                benchmark_lower_column = index + '_benchmark_lower'
                benchmark_upper_column = index + '_benchmark_upper'
                benchmark_middle_column = index + '_benchmark_middle'
                below_benchmark_lower_column = index + '_below_benchmark_lower'
                below_benchmark_upper_column = index + '_below_benchmark_upper'
                below_benchmark_middle_column = index + '_below_benchmark_middle'
                benchmark_lower_deviation_column = index + '_benchmark_lower_deviation'
                benchmark_upper_deviation_column = index + '_benchmark_upper_deviation'
                benchmark_middle_deviation_column = index + '_benchmark_middle_deviation'
            all_columns_list += [index, benchmark_lower_column, benchmark_upper_column, benchmark_middle_column,
                                 below_benchmark_lower_column, below_benchmark_upper_column,
                                 below_benchmark_middle_column, benchmark_lower_deviation_column,
                                 benchmark_upper_deviation_column, benchmark_middle_deviation_column]
            for col in [benchmark_lower_column, benchmark_upper_column, benchmark_middle_column]:
                if col in open_period_index_benchmark.columns:
                    benchmark_part_columns.append(col)
        result = pd.DataFrame(columns=all_columns_list)
        # 填充period_start_date和period_end_date
        if 'period_start_date' in open_period_index_benchmark.columns and \
                'period_end_date' in open_period_index_benchmark.columns:
            result['period_start_date'] = open_period_index_benchmark['period_start_date'].values
            result['period_end_date'] = open_period_index_benchmark['period_end_date'].values
        # 填充业绩比较基准列
        for col in benchmark_part_columns:
            if col in result.columns:
                result[col] = (open_period_index_benchmark[col].astype('float') * number).round(10).values
        return result
    # 选取产品列名列表
    product_columns_list = open_period_index.columns.tolist()
    # 判断两边的列名列表是否一致
    if product_columns_list != ['period_start_date', 'period_end_date'] + index_list:
        # 进行报错
        raise ValueError('错误内容：开放周期指标表的列名列表对不上！数据的列表列表为{}，提供的列名列表为{}\n'
                         '报错位置：请检查Create_Table.py中Create_Table_Open_Period函数！\n'
                         '问题产品：{}'.format(product_columns_list[2:], index_list, db_info.product_id))
    # 初始化结果
    result = pd.DataFrame()
    # 循环遍历产品数据
    for index in index_list:
        # 得到实际使用的列表
        use_index_list = ['period_start_date', 'period_end_date'] + [index]
        # 得到对应产品数据，乘以相应倍数
        use_open_period_index = open_period_index[use_index_list].copy()
        # 乘以相应的倍数
        use_open_period_index[index] = use_open_period_index[index] * number
        # 选取10位小数
        use_open_period_index[index] = use_open_period_index[index].astype('float').round(10)
        # 如果是固定费前的指标
        if 'before_fixed_fee' in index:
            # 得到对应的业绩比较基准列名
            benchmark_lower_column = index.replace('_before_fixed_fee', '') + '_benchmark_lower'
            benchmark_upper_column = index.replace('_before_fixed_fee', '') + '_benchmark_upper'
            benchmark_middle_column = index.replace('_before_fixed_fee', '') + '_benchmark_middle'
            # 设置结果列
            below_benchmark_lower_column = index + '_below_benchmark_lower'
            below_benchmark_upper_column = index + '_below_benchmark_upper'
            below_benchmark_middle_column = index + '_below_benchmark_middle'
            benchmark_lower_deviation_column = index + '_benchmark_lower_deviation'
            benchmark_upper_deviation_column = index + '_benchmark_upper_deviation'
            benchmark_middle_deviation_column = index + '_benchmark_middle_deviation'
        # 如果是有7日基准的指标
        elif '_seven_day_basis' in index:
            # 得到对应的业绩比较基准列名
            benchmark_lower_column = index.replace('_seven_day_basis', '_benchmark_lower_seven_day_basis')
            benchmark_upper_column = index.replace('_seven_day_basis', '_benchmark_upper_seven_day_basis')
            benchmark_middle_column = index.replace('_seven_day_basis', '_benchmark_middle_seven_day_basis')
            # 设置结果列
            below_benchmark_lower_column = index.replace('_seven_day_basis', '_below_benchmark_lower_seven_day_basis')
            below_benchmark_upper_column = index.replace('_seven_day_basis', '_below_benchmark_upper_seven_day_basis')
            below_benchmark_middle_column = index.replace('_seven_day_basis', '_below_benchmark_middle_seven_day_basis')
            benchmark_lower_deviation_column = index.replace('_seven_day_basis',
                                                             '_benchmark_lower_deviation_seven_day_basis')
            benchmark_upper_deviation_column = index.replace('_seven_day_basis',
                                                             '_benchmark_upper_deviation_seven_day_basis')
            benchmark_middle_deviation_column = index.replace('_seven_day_basis',
                                                              '_benchmark_middle_deviation_seven_day_basis')
        # 如果不是固定费前的指标
        else:
            # 得到对应的业绩比较基准列名
            benchmark_lower_column = index + '_benchmark_lower'
            benchmark_upper_column = index + '_benchmark_upper'
            benchmark_middle_column = index + '_benchmark_middle'
            # 设置结果列
            below_benchmark_lower_column = index + '_below_benchmark_lower'
            below_benchmark_upper_column = index + '_below_benchmark_upper'
            below_benchmark_middle_column = index + '_below_benchmark_middle'
            benchmark_lower_deviation_column = index + '_benchmark_lower_deviation'
            benchmark_upper_deviation_column = index + '_benchmark_upper_deviation'
            benchmark_middle_deviation_column = index + '_benchmark_middle_deviation'
        # 如果有业绩比较基准数据，乘以相应倍数
        if open_period_index_benchmark is not None and not open_period_index_benchmark.empty:
            # 得到对应业绩比较基准数据
            use_open_period_index_benchmark = \
                open_period_index_benchmark[['period_start_date', 'period_end_date'] \
                                            + [benchmark_lower_column, benchmark_upper_column, benchmark_middle_column]]
            # 乘以相应倍数
            use_open_period_index_benchmark[benchmark_lower_column] = \
                use_open_period_index_benchmark[benchmark_lower_column] * number
            use_open_period_index_benchmark[benchmark_upper_column] = \
                use_open_period_index_benchmark[benchmark_upper_column] * number
            use_open_period_index_benchmark[benchmark_middle_column] = \
                use_open_period_index_benchmark[benchmark_middle_column] * number
            # 选取10位小数
            use_open_period_index_benchmark[benchmark_lower_column] = \
                use_open_period_index_benchmark[benchmark_lower_column].astype('float').round(10)
            use_open_period_index_benchmark[benchmark_upper_column] = \
                use_open_period_index_benchmark[benchmark_upper_column].astype('float').round(10)
            use_open_period_index_benchmark[benchmark_middle_column] = \
                use_open_period_index_benchmark[benchmark_middle_column].astype('float').round(10)
            # 对对应的字段调整格式
            use_open_period_index[['period_start_date', 'period_end_date']] = \
                use_open_period_index[['period_start_date', 'period_end_date']].astype('datetime64[ns]')
            use_open_period_index_benchmark[['period_start_date', 'period_end_date']] = \
                use_open_period_index_benchmark[['period_start_date', 'period_end_date']].astype('datetime64[ns]')
            # 直接拼接结果
            merge_result = pd.merge(use_open_period_index,
                                    use_open_period_index_benchmark, how='left',
                                    on=['period_start_date', 'period_end_date'])
            # 防护旧版本 numpy 的 void() 报错
            _ensure_no_void_dtype(merge_result)
            """
            计算是否低于业绩比较基准下限、上限、中枢
            """
            # 判断产品数据和业绩比较基准下限、上限、中枢是否为空
            product_empty = merge_result[index].isna()
            benchmark_lower_empty = merge_result[benchmark_lower_column].isna()
            benchmark_upper_empty = merge_result[benchmark_upper_column].isna()
            benchmark_middle_empty = merge_result[benchmark_middle_column].isna()
            # 然后得到判断结果，低于业绩比较基准下限、上限、中枢
            merge_result[below_benchmark_lower_column] = (merge_result[index] < merge_result[benchmark_lower_column]).astype('float')
            merge_result[below_benchmark_upper_column] = (merge_result[index] < merge_result[benchmark_upper_column]).astype('float')
            merge_result[below_benchmark_middle_column] = (merge_result[index] < merge_result[
                benchmark_middle_column]).astype('float')
            # 接着有一项为空的值转为空值
            merge_result.loc[product_empty | benchmark_lower_empty, below_benchmark_lower_column] = np.nan
            merge_result.loc[product_empty | benchmark_upper_empty, below_benchmark_upper_column] = np.nan
            merge_result.loc[product_empty | benchmark_middle_empty, below_benchmark_middle_column] = np.nan
            # 接着再赋值0和1
            merge_result.loc[merge_result[below_benchmark_lower_column] == 1, below_benchmark_lower_column] = 1
            merge_result.loc[merge_result[below_benchmark_lower_column] == 0, below_benchmark_lower_column] = 0
            merge_result.loc[merge_result[below_benchmark_upper_column] == 1, below_benchmark_upper_column] = 1
            merge_result.loc[merge_result[below_benchmark_upper_column] == 0, below_benchmark_upper_column] = 0
            merge_result.loc[merge_result[below_benchmark_middle_column] == 1, below_benchmark_middle_column] = 1
            merge_result.loc[merge_result[below_benchmark_middle_column] == 0, below_benchmark_middle_column] = 0
            """
            计算超出业绩比较基准下限、上限、中枢的部分
            """
            # 然后计算超出下限、上限、中枢的部分
            merge_result[benchmark_lower_deviation_column] = \
                merge_result[index] - merge_result[benchmark_lower_column]
            merge_result[benchmark_upper_deviation_column] = \
                merge_result[index] - merge_result[benchmark_upper_column]
            merge_result[benchmark_middle_deviation_column] = \
                merge_result[index] - merge_result[benchmark_middle_column]
        # 如果没有业绩比较基准数据
        else:
            # 设置原始数据
            merge_result = use_open_period_index.copy()
            # 直接将业绩比较结果赋值为空
            merge_result[benchmark_lower_column] = np.nan
            merge_result[benchmark_upper_column] = np.nan
            merge_result[benchmark_middle_column] = np.nan
            # 直接将新计算的结果赋值为空
            merge_result[below_benchmark_lower_column] = np.nan
            merge_result[below_benchmark_upper_column] = np.nan
            merge_result[below_benchmark_middle_column] = np.nan
            merge_result[benchmark_lower_deviation_column] = np.nan
            merge_result[benchmark_upper_deviation_column] = np.nan
            merge_result[benchmark_middle_deviation_column] = np.nan
        # 如果结果为空
        if result.empty:
            # 那么直接将这次合并的结果赋值
            result = merge_result.copy()
        # 如果结果不为空
        else:
            # 那么直接将这次合并的结果赋值
            result = pd.merge(result, merge_result, how='outer', on=['period_start_date', 'period_end_date'])
    # 防护旧版本 numpy 的 void() 报错
    return _ensure_no_void_dtype(result)


def Create_Accumulated_Return_Table2(db_info: DataBase_Info_module.DataBaseInfo, accumulated_return: pd.DataFrame,
                                     accumulated_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建累计收益率表2，作为累计收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param accumulated_return: DataFrame, index是日期序列，和daily_growth一致
                            columns包含了11列结果：
                            ['seven_day_accumulated_return', 'month_accumulated_return',
                             'quarter_accumulated_return', 'half_accumulated_return',
                             'one_year_accumulated_return', 'two_year_accumulated_return',
                             'three_year_accumulated_return', 'this_month_accumulated_return',
                             'this_quarter_accumulated_return', 'this_year_accumulated_return',
                             'establishment_accumulated_return']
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
    :return: DataFrame, 累计收益率表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['accumulated_return_benchmark_middle',
                    'accumulated_return_below_benchmark_upper',
                    'accumulated_return_below_benchmark_middle',
                    'accumulated_return_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_month', 'this_quarter', 'this_year', 'establishment']
    add_columns_list = ['accumulated_return_benchmark_middle', 'accumulated_return_below_benchmark_upper',
                        'accumulated_return_below_benchmark_middle', 'accumulated_return_benchmark_middle_deviation']
    # 然后得到列名列表
    columns_list = [x + '_' + y for x in period_list for y in add_columns_list]
    # 如果累计收益率为空
    if accumulated_return is None or accumulated_return.empty:
        # 如果业绩比较基准数据为空，返回空结果
        if accumulated_return_benchmark is None or accumulated_return_benchmark.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果业绩比较基准数据不为空，则计算中枢并构造结果
        use_accumulated_return_benchmark = accumulated_return_benchmark.copy()
        for period in period_list:
            use_accumulated_return_benchmark[period + '_accumulated_return_benchmark_middle'] = \
                (use_accumulated_return_benchmark[period + '_accumulated_return_benchmark_lower'] +
                 use_accumulated_return_benchmark[period + '_accumulated_return_benchmark_upper']) / 2
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=use_accumulated_return_benchmark,
                                           columns_list=columns_list, number=100)
    # 如果累计收益率不为空
    else:
        # 得到使用的累计收益率
        use_accumulated_return = accumulated_return.copy()
        # 如果使用的业绩比较基准累计收益率为空
        if accumulated_return_benchmark is None or accumulated_return_benchmark.empty:
            # 那么直接设置返回的空值结果
            use_accumulated_return_benchmark = pd.DataFrame(
                columns=[x + '_accumulated_return_benchmark_lower' for x in period_list]
                        + [x + '_accumulated_return_benchmark_upper' for x in period_list]
                        + [x + '_accumulated_return_benchmark_middle' for x in period_list])
        # 如果业绩比较基准累计收益率不为空
        else:
            # 那么需要计算相应的业绩比较基准中枢的情况
            # 先复制原有的业绩比较基准数据
            use_accumulated_return_benchmark = accumulated_return_benchmark.copy()
            # 开始按照时间循环
            for period in period_list:
                # 得到相应的业绩比较基准中枢
                use_accumulated_return_benchmark[period + '_accumulated_return_benchmark_middle'] = \
                    (use_accumulated_return_benchmark[period + '_accumulated_return_benchmark_lower'] +
                     use_accumulated_return_benchmark[period + '_accumulated_return_benchmark_upper']) / 2
        # 得到调整后的数据内容
        mid_result = Create_Table3(product_data=use_accumulated_return,
                                   benchmark_data=use_accumulated_return_benchmark,
                                   number=100)
        # 补充创建的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Annualized_Simple_Return_Table2(db_info: DataBase_Info_module.DataBaseInfo,
                                           annualized_simple_return: pd.DataFrame,
                                           annualized_simple_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建年化单利收益率表2，作为年化单利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param annualized_simple_return: DataFrame, 年化单利收益率，index是日期序列，
            columns包含了11列结果：
            ['seven_day_annualized_simple_return', 'month_annualized_simple_return',
            'quarter_annualized_simple_return', 'half_annualized_simple_return',
            'one_year_annualized_simple_return', 'two_year_annualized_simple_return',
            'three_year_annualized_simple_return',  'this_month_annualized_simple_return',
            'this_quarter_annualized_simple_return', 'this_year_annualized_simple_return',
            'establishment_annualized_simple_return']
    :param annualized_simple_return_benchmark: DataFrame, 年化单利收益率，index是日期序列，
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
    :return: DataFrame, 年化单利收益率表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_simple_return_benchmark_middle',
                    'annualized_simple_return_below_benchmark_upper',
                    'annualized_simple_return_below_benchmark_middle',
                    'annualized_simple_return_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_month', 'this_quarter', 'this_year', 'establishment']
    add_columns_list = ['annualized_simple_return_benchmark_middle', 'annualized_simple_return_below_benchmark_upper',
                        'annualized_simple_return_below_benchmark_middle',
                        'annualized_simple_return_benchmark_middle_deviation']
    # 然后得到列名列表
    columns_list = [x + '_' + y for x in period_list for y in add_columns_list]
    # 如果年化单利收益率为空
    if annualized_simple_return is None or annualized_simple_return.empty:
        # 如果业绩比较基准数据为空，返回空结果
        if annualized_simple_return_benchmark is None or annualized_simple_return_benchmark.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果业绩比较基准数据不为空，则计算中枢并构造结果
        use_annualized_simple_return_benchmark = annualized_simple_return_benchmark.copy()
        for period in period_list:
            use_annualized_simple_return_benchmark[period + '_annualized_simple_return_benchmark_middle'] = \
                (use_annualized_simple_return_benchmark[period + '_annualized_simple_return_benchmark_lower'] +
                 use_annualized_simple_return_benchmark[period + '_annualized_simple_return_benchmark_upper']) / 2
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=use_annualized_simple_return_benchmark,
                                           columns_list=columns_list, number=100)
    # 如果年化单利收益率不为空
    else:
        # 得到使用的年化单利收益率
        use_annualized_simple_return = annualized_simple_return.copy()
        # 如果使用的业绩比较基准年化单利收益率为空
        if annualized_simple_return_benchmark is None or annualized_simple_return_benchmark.empty:
            # 那么直接设置返回的空值结果
            use_annualized_simple_return_benchmark = pd.DataFrame(
                columns=[x + '_annualized_simple_return_benchmark_lower' for x in period_list]
                        + [x + '_annualized_simple_return_benchmark_upper' for x in period_list]
                        + [x + '_annualized_simple_return_benchmark_middle' for x in period_list])
        # 如果业绩比较基准年化单利收益率不为空
        else:
            # 那么需要计算相应的业绩比较基准中枢的情况
            # 先复制原有的业绩比较基准数据
            use_annualized_simple_return_benchmark = annualized_simple_return_benchmark.copy()
            # 开始按照时间循环
            for period in period_list:
                # 得到相应的业绩比较基准中枢
                use_annualized_simple_return_benchmark[period + '_annualized_simple_return_benchmark_middle'] = \
                    (use_annualized_simple_return_benchmark[period + '_annualized_simple_return_benchmark_lower'] +
                     use_annualized_simple_return_benchmark[period + '_annualized_simple_return_benchmark_upper']) / 2
        # 得到调整后的数据内容
        mid_result = Create_Table3(product_data=use_annualized_simple_return,
                                   benchmark_data=use_annualized_simple_return_benchmark,
                                   number=100)
        # 补充创建的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Annualized_Compound_Return_Table2(db_info: DataBase_Info_module.DataBaseInfo,
                                             annualized_compound_return: pd.DataFrame,
                                             annualized_compound_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建年化复利收益率表2，作为年化复利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param annualized_compound_return: DataFrame, 年化复利收益率，index是日期序列，
            columns包含了11列结果：
            ['seven_day_annualized_compound_return', 'month_annualized_compound_return',
            'quarter_annualized_compound_return', 'half_annualized_compound_return',
            'one_year_annualized_compound_return', 'two_year_annualized_compound_return',
            'three_year_annualized_compound_return',  'this_month_annualized_compound_return',
            'this_quarter_annualized_compound_return', 'this_year_annualized_compound_return',
            'establishment_annualized_compound_return']
    :param annualized_compound_return_benchmark: DataFrame, 年化复利收益率，index是日期序列，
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
    :return: DataFrame, 年化复利收益率表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_compound_return_benchmark_middle',
                    'annualized_compound_return_below_benchmark_upper',
                    'annualized_compound_return_below_benchmark_middle',
                    'annualized_compound_return_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_month', 'this_quarter', 'this_year', 'establishment']
    add_columns_list = ['annualized_compound_return_benchmark_middle',
                        'annualized_compound_return_below_benchmark_upper',
                        'annualized_compound_return_below_benchmark_middle',
                        'annualized_compound_return_benchmark_middle_deviation']
    # 然后得到列名列表
    columns_list = [x + '_' + y for x in period_list for y in add_columns_list]
    # 如果年化复利收益率为空
    if annualized_compound_return is None or annualized_compound_return.empty:
        # 如果业绩比较基准数据为空，返回空结果
        if annualized_compound_return_benchmark is None or annualized_compound_return_benchmark.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果业绩比较基准数据不为空，则计算中枢并构造结果
        use_annualized_compound_return_benchmark = annualized_compound_return_benchmark.copy()
        for period in period_list:
            use_annualized_compound_return_benchmark[period + '_annualized_compound_return_benchmark_middle'] = \
                (use_annualized_compound_return_benchmark[period + '_annualized_compound_return_benchmark_lower'] +
                 use_annualized_compound_return_benchmark[period + '_annualized_compound_return_benchmark_upper']) / 2
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=use_annualized_compound_return_benchmark,
                                           columns_list=columns_list, number=100)
    # 如果年化复利收益率不为空
    else:
        # 得到使用的年化复利收益率
        use_annualized_compound_return = annualized_compound_return.copy()
        # 如果使用的业绩比较基准年化复利收益率为空
        if annualized_compound_return_benchmark is None or annualized_compound_return_benchmark.empty:
            # 那么直接设置返回的空值结果
            use_annualized_compound_return_benchmark = pd.DataFrame(
                columns=[x + '_annualized_compound_return_benchmark_lower' for x in period_list]
                        + [x + '_annualized_compound_return_benchmark_upper' for x in period_list]
                        + [x + '_annualized_compound_return_benchmark_middle' for x in period_list])
        # 如果业绩比较基准年化复利收益率不为空
        else:
            # 那么需要计算相应的业绩比较基准中枢的情况
            # 先复制原有的业绩比较基准数据
            use_annualized_compound_return_benchmark = annualized_compound_return_benchmark.copy()
            # 开始按照时间循环
            for period in period_list:
                # 得到相应的业绩比较基准中枢
                use_annualized_compound_return_benchmark[period + '_annualized_compound_return_benchmark_middle'] = \
                    (use_annualized_compound_return_benchmark[period + '_annualized_compound_return_benchmark_lower'] +
                     use_annualized_compound_return_benchmark[
                         period + '_annualized_compound_return_benchmark_upper']) / 2
        # 得到调整后的数据内容
        mid_result = Create_Table3(product_data=use_annualized_compound_return,
                                   benchmark_data=use_annualized_compound_return_benchmark,
                                   number=100)
        # 补充创建的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Use_Collumn_Result_Open_Period(data: pd.DataFrame, name: list, except_list: list):
    """
    判断是否为空数据，如果为空，则返回对应的空结果，
    :param data: DataFrame, 原始数据
    :param name: list->str, 使用的列名列表
    :param except_list: list->str, 排除的列名列表
    :return: DataFrame, 如果原先为空值，则返回空结果，否则从原有数据中取出相应列
    """
    # 判断是否为空数据
    if data is None or data.empty:
        # 返回空结果
        return mydb_module.Return_Empty_Result(columns_list=name)
    # 如果数据不为空
    else:
        # 判断具体列名是否在数据中
        if all(x in data.columns for x in name) and all(x in data.columns for x in except_list):
            # 选取需要的数据
            use_data = data[except_list + name].copy()
            try:
                # 然后对相应的列进行转换
                use_data[name] = use_data[name].astype('float')
                return use_data
            except Exception as e:
                print('报错：{}'.format(e))
                print('内容:{}'.format(name))
                return mydb_module.Return_Empty_Result(columns_list=name)
        # 如果有不在的数据，则返回空结果
        else:
            # 返回空结果
            return mydb_module.Return_Empty_Result(columns_list=name)


def Create_Before_Fixed_Fee_Accumulated_Return_Table2(db_info: DataBase_Info_module.DataBaseInfo,
                                                      before_fixed_fee_accumulated_return: pd.DataFrame,
                                                      accumulated_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建固定费前累计收益率表2，作为固定费前累计收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param before_fixed_fee_accumulated_return: DataFrame, 固定费前累计收益率，index是日期序列，和daily_growth一致
            columns包含了11列结果：
            ['seven_day_before_fixed_fee_accumulated_return', 'month_before_fixed_fee_accumulated_return',
             'quarter_before_fixed_fee_accumulated_return', 'half_before_fixed_fee_accumulated_return',
             'one_year_before_fixed_fee_accumulated_return', 'two_year_before_fixed_fee_accumulated_return',
             'three_year_before_fixed_fee_accumulated_return', 'this_month_before_fixed_fee_accumulated_return',
             'this_quarter_before_fixed_fee_accumulated_return', 'this_year_before_fixed_fee_accumulated_return',
             'establishment_before_fixed_fee_accumulated_return']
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
    :return: DataFrame, 固定费前累计收益率表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['accumulated_return_benchmark_middle',
                    'before_fixed_fee_accumulated_return_below_benchmark_upper',
                    'before_fixed_fee_accumulated_return_below_benchmark_middle',
                    'before_fixed_fee_accumulated_return_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_month', 'this_quarter', 'this_year', 'establishment']
    add_columns_list = ['accumulated_return_benchmark_middle',
                        'before_fixed_fee_accumulated_return_below_benchmark_upper',
                        'before_fixed_fee_accumulated_return_below_benchmark_middle',
                        'before_fixed_fee_accumulated_return_benchmark_middle_deviation']
    # 然后得到列名列表
    columns_list = [x + '_' + y for x in period_list for y in add_columns_list]
    # 如果固定费前累计收益率为空
    if before_fixed_fee_accumulated_return is None or before_fixed_fee_accumulated_return.empty:
        # 如果业绩比较基准数据为空，返回空结果
        if accumulated_return_benchmark is None or accumulated_return_benchmark.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果业绩比较基准数据不为空，则计算中枢并构造结果
        use_accumulated_return_benchmark = accumulated_return_benchmark.copy()
        for period in period_list:
            use_accumulated_return_benchmark[period + '_accumulated_return_benchmark_middle'] = \
                (use_accumulated_return_benchmark[period + '_accumulated_return_benchmark_lower'] +
                 use_accumulated_return_benchmark[period + '_accumulated_return_benchmark_upper']) / 2
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=use_accumulated_return_benchmark,
                                           columns_list=columns_list, number=100)
    # 如果固定费前累计收益率不为空
    else:
        # 得到使用的累计收益率
        use_before_fixed_fee_accumulated_return = before_fixed_fee_accumulated_return.copy()
        # 如果使用的业绩比较基准累计收益率为空
        if accumulated_return_benchmark is None or accumulated_return_benchmark.empty:
            # 那么直接设置返回的空值结果
            use_accumulated_return_benchmark = pd.DataFrame(
                columns=[x + '_accumulated_return_benchmark_lower' for x in period_list]
                        + [x + '_accumulated_return_benchmark_upper' for x in period_list]
                        + [x + '_accumulated_return_benchmark_middle' for x in period_list])
        # 如果业绩比较基准累计收益率不为空
        else:
            # 那么需要计算相应的业绩比较基准中枢的情况
            # 先复制原有的业绩比较基准数据
            use_accumulated_return_benchmark = accumulated_return_benchmark.copy()
            # 开始按照时间循环
            for period in period_list:
                # 得到相应的业绩比较基准中枢
                use_accumulated_return_benchmark[period + '_accumulated_return_benchmark_middle'] = \
                    (use_accumulated_return_benchmark[period + '_accumulated_return_benchmark_lower'] +
                     use_accumulated_return_benchmark[period + '_accumulated_return_benchmark_upper']) / 2
        # 得到调整后的数据内容
        mid_result = Create_Table3(product_data=use_before_fixed_fee_accumulated_return,
                                   benchmark_data=use_accumulated_return_benchmark,
                                   number=100)
        # 补充创建的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Before_Fixed_Fee_Annualized_Simple_Return_Table2(db_info: DataBase_Info_module.DataBaseInfo,
                                                            before_fixed_fee_annualized_simple_return: pd.DataFrame,
                                                            annualized_simple_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建累计收益率表2，作为固定费前年化单利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param before_fixed_fee_annualized_simple_return: DataFrame, 固定费前年化单利收益率
            columns包含了11列结果：
            ['seven_day_before_fixed_fee_annualized_simple_return', 'month_before_fixed_fee_annualized_simple_return',
             'quarter_before_fixed_fee_annualized_simple_return', 'half_before_fixed_fee_annualized_simple_return',
             'one_year_before_fixed_fee_annualized_simple_return', 'two_year_before_fixed_fee_annualized_simple_return',
             'three_year_before_fixed_fee_annualized_simple_return', 'this_month_before_fixed_fee_annualized_simple_return',
             'this_quarter_before_fixed_fee_annualized_simple_return', 'this_year_before_fixed_fee_annualized_simple_return',
             'establishment_before_fixed_fee_annualized_simple_return']
    :param annualized_simple_return_benchmark: DataFrame, 业绩比较基准年化单利收益率，index是日期序列，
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
    :return: DataFrame, 固定费前年化单利表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['accumulated_return_benchmark_middle',
                    'accumulated_return_below_benchmark_upper',
                    'accumulated_return_below_benchmark_middle',
                    'accumulated_return_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_month', 'this_quarter', 'this_year', 'establishment']
    add_columns_list = ['annualized_simple_return_benchmark_middle',
                        'before_fixed_fee_annualized_simple_return_below_benchmark_upper',
                        'before_fixed_fee_annualized_simple_return_below_benchmark_middle',
                        'before_fixed_fee_annualized_simple_return_benchmark_middle_deviation']
    # 然后得到列名列表
    columns_list = [x + '_' + y for x in period_list for y in add_columns_list]
    # 如果固定费前年化单利收益率为空
    if before_fixed_fee_annualized_simple_return is None or before_fixed_fee_annualized_simple_return.empty:
        # 如果业绩比较基准数据为空，返回空结果
        if annualized_simple_return_benchmark is None or annualized_simple_return_benchmark.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果业绩比较基准数据不为空，则计算中枢并构造结果
        use_annualized_simple_return_benchmark = annualized_simple_return_benchmark.copy()
        for period in period_list:
            use_annualized_simple_return_benchmark[period + '_annualized_simple_return_benchmark_middle'] = \
                (use_annualized_simple_return_benchmark[period + '_annualized_simple_return_benchmark_lower'] +
                 use_annualized_simple_return_benchmark[period + '_annualized_simple_return_benchmark_upper']) / 2
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=use_annualized_simple_return_benchmark,
                                           columns_list=columns_list, number=100)
    # 如果年化单利收益率不为空
    else:
        # 得到使用的固定费前年化单利收益率
        use_before_fixed_fee_annualized_simple_return = before_fixed_fee_annualized_simple_return.copy()
        # 如果使用的业绩比较基准年化单利收益率为空
        if annualized_simple_return_benchmark is None or annualized_simple_return_benchmark.empty:
            # 那么直接设置返回的空值结果
            use_annualized_simple_return_benchmark = pd.DataFrame(
                columns=[x + '_annualized_simple_return_benchmark_lower' for x in period_list]
                        + [x + '_annualized_simple_return_benchmark_upper' for x in period_list]
                        + [x + '_annualized_simple_return_benchmark_middle' for x in period_list])
        # 如果业绩比较基准年化单利收益率不为空
        else:
            # 那么需要计算相应的业绩比较基准中枢的情况
            # 先复制原有的业绩比较基准数据
            use_annualized_simple_return_benchmark = annualized_simple_return_benchmark.copy()
            # 开始按照时间循环
            for period in period_list:
                # 得到相应的业绩比较基准中枢
                use_annualized_simple_return_benchmark[period + '_annualized_simple_return_benchmark_middle'] = \
                    (use_annualized_simple_return_benchmark[period + '_annualized_simple_return_benchmark_lower'] +
                     use_annualized_simple_return_benchmark[period + '_annualized_simple_return_benchmark_upper']) / 2
        # 得到调整后的数据内容
        mid_result = Create_Table3(product_data=use_before_fixed_fee_annualized_simple_return,
                                   benchmark_data=use_annualized_simple_return_benchmark,
                                   number=100)
        # 补充创建的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Before_Fixed_Fee_Annualized_Compound_Return_Table2(db_info: DataBase_Info_module.DataBaseInfo,
                                                              before_fixed_fee_annualized_compound_return: pd.DataFrame,
                                                              annualized_compound_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建累计收益率表2，作为固定费前年化复利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param before_fixed_fee_annualized_compound_return: DataFrame, 固定费前年化复利收益率
            columns包含了11列结果：
            ['seven_day_before_fixed_fee_annualized_compound_return', 'month_before_fixed_fee_annualized_compound_return',
             'quarter_before_fixed_fee_annualized_compound_return', 'half_before_fixed_fee_annualized_compound_return',
             'one_year_before_fixed_fee_annualized_compound_return', 'two_year_before_fixed_fee_annualized_compound_return',
             'three_year_before_fixed_fee_annualized_compound_return', 'this_month_before_fixed_fee_annualized_compound_return',
             'this_quarter_before_fixed_fee_annualized_compound_return', 'this_year_before_fixed_fee_annualized_compound_return',
             'establishment_before_fixed_fee_annualized_compound_return']
    :param annualized_compound_return_benchmark: DataFrame, 业绩比较基准年化复利收益率，index是日期序列，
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
    :return: DataFrame, 固定费前年化复利表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['accumulated_return_benchmark_middle',
                    'accumulated_return_below_benchmark_upper',
                    'accumulated_return_below_benchmark_middle',
                    'accumulated_return_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_month', 'this_quarter', 'this_year', 'establishment']
    add_columns_list = ['annualized_compound_return_benchmark_middle',
                        'before_fixed_fee_annualized_compound_return_below_benchmark_upper',
                        'before_fixed_fee_annualized_compound_return_below_benchmark_middle',
                        'before_fixed_fee_annualized_compound_return_benchmark_middle_deviation']
    # 然后得到列名列表
    columns_list = [x + '_' + y for x in period_list for y in add_columns_list]
    # 如果固定费前年化复利收益率为空
    if before_fixed_fee_annualized_compound_return is None or before_fixed_fee_annualized_compound_return.empty:
        # 如果业绩比较基准数据为空，返回空结果
        if annualized_compound_return_benchmark is None or annualized_compound_return_benchmark.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果业绩比较基准数据不为空，则计算中枢并构造结果
        use_annualized_compound_return_benchmark = annualized_compound_return_benchmark.copy()
        for period in period_list:
            use_annualized_compound_return_benchmark[period + '_annualized_compound_return_benchmark_middle'] = \
                (use_annualized_compound_return_benchmark[period + '_annualized_compound_return_benchmark_lower'] +
                 use_annualized_compound_return_benchmark[period + '_annualized_compound_return_benchmark_upper']) / 2
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=use_annualized_compound_return_benchmark,
                                           columns_list=columns_list, number=100)
    # 如果年化复利收益率不为空
    else:
        # 得到使用的固定费前年化复利收益率
        use_before_fixed_fee_annualized_compound_return = before_fixed_fee_annualized_compound_return.copy()
        # 如果使用的业绩比较基准年化复利收益率为空
        if annualized_compound_return_benchmark is None or annualized_compound_return_benchmark.empty:
            # 那么直接设置返回的空值结果
            use_annualized_compound_return_benchmark = pd.DataFrame(
                columns=[x + '_annualized_compound_return_benchmark_lower' for x in period_list]
                        + [x + '_annualized_compound_return_benchmark_upper' for x in period_list]
                        + [x + '_annualized_compound_return_benchmark_middle' for x in period_list])
        # 如果业绩比较基准年化复利收益率不为空
        else:
            # 那么需要计算相应的业绩比较基准中枢的情况
            # 先复制原有的业绩比较基准数据
            use_annualized_compound_return_benchmark = annualized_compound_return_benchmark.copy()
            # 开始按照时间循环
            for period in period_list:
                # 得到相应的业绩比较基准中枢
                use_annualized_compound_return_benchmark[period + '_annualized_compound_return_benchmark_middle'] = \
                    (use_annualized_compound_return_benchmark[period + '_annualized_compound_return_benchmark_lower'] +
                     use_annualized_compound_return_benchmark[
                         period + '_annualized_compound_return_benchmark_upper']) / 2
        # 得到调整后的数据内容
        mid_result = Create_Table3(product_data=use_before_fixed_fee_annualized_compound_return,
                                   benchmark_data=use_annualized_compound_return_benchmark,
                                   number=100)
        # 补充创建的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Add_Common_Columns_Open_Period(product_id: str, use_data: pd.DataFrame):
    """
    给开放周期指标添加常用列
    :param product_id: str, 产品ID
    :param use_data: DataFrame, 数据核心内容
    :return: DataFrame, 已添加['product_id', 'valid', 'create_time', 'update_time']的结果
    """
    # 如果使用的数据不为空
    if use_data is not None and not use_data.empty:
        # 先初始化结果
        result = use_data.copy()
        # 插入product_id
        result.insert(loc=0, column='product_id', value=product_id)
        # 找到开始日期和结束日期列，并转化为日期格式
        start_date_column = result['period_start_date'].astype('datetime64[ns]').dt.strftime('%Y-%m-%d')
        end_date_column = result['period_end_date'].astype('datetime64[ns]').dt.strftime('%Y-%m-%d')
        # 插入计算日期
        result.insert(loc=1, column='calculate_date', value=start_date_column + '&' + end_date_column)
        # 统一日期列的格式：全部转为「YYYY-MM-DD」字符串。
        # 说明：最大回撤的三个日期列由 numpy 数组运算得到，原始类型为 numpy.datetime64，
        #       直接落库/导出会呈现「2026-05-29T00:00:00.000000000」这种带 T 和纳秒的格式，
        #       既与数据库 DATE 列不一致，也与 period_start_date / period_end_date 的呈现不一致。
        period_date_columns = ['period_start_date', 'period_end_date',
                               'period_max_drawdown_start_date', 'period_max_drawdown_end_date',
                               'period_max_drawdown_fix_date']
        for use_column in period_date_columns:
            # 该列存在时才处理（仅最大回撤表包含三个回撤日期列）
            if use_column in result.columns:
                result[use_column] = pd.to_datetime(
                    result[use_column], errors='coerce').dt.strftime('%Y-%m-%d')
        # 删去index的日期
        result.reset_index(inplace=True, drop=True)
        # 赋值基础信息
        result['valid'] = 1
        result['update_time'] = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
        result['create_time'] = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
    # 如果数据为空
    else:
        # 获得之前的空列名列表
        columns = use_data.columns.tolist()
        # 设置新的列名列表
        new_columns = ['product_id', 'calculate_date'] + columns + ['valid', 'create_time', 'update_time']
        # 初始化结果
        result = pd.DataFrame(columns=new_columns)
    return result


def Create_Open_Period_Index_Table(db_info: DataBase_Info_module.DataBaseInfo, open_period_index: pd.DataFrame,
                                   open_period_index_benchmark: pd.DataFrame) -> tuple[
    pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    计算开放周期指标表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param open_period_index: DataFrame, 开放周期指标，index是日期序列，columns包含开放周期指标名称
                    ['period_start_date', 'period_end_date',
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
    :param open_period_index_benchmark: DataFrame, 业绩比较基准的开放周期指标，index是日期序列，columns包含开放周期指标名称
                    ['period_start_date', 'period_end_date',
                     'period_accumulated_return_benchmark_lower',
                     'period_annualized_simple_return_benchmark_lower',
                     'period_annualized_compound_return_benchmark_lower',
                     'period_max_drawdown_benchmark_lower',
                     'period_volatility_benchmark_lower_seven_day_basis',
                     'period_downward_volatility_benchmark_lower_seven_day_basis',
                     'period_skewness_benchmark_lower_seven_day_basis',
                     'period_kurtosis_benchmark_lower_seven_day_basis',
                     'period_sharpe_benchmark_lower_seven_day_basis',
                     'period_sortino_benchmark_lower_seven_day_basis',
                     'period_calmar_benchmark_lower_seven_day_basis',
                     'period_beta_benchmark_lower_seven_day_basis',
                     'period_alpha_benchmark_lower_seven_day_basis',
                     'period_tracking_error_benchmark_lower_seven_day_basis',
                     'period_information_ratio_benchmark_lower_seven_day_basis',
                     'period_accumulated_return_benchmark_upper',
                     'period_annualized_simple_return_benchmark_upper',
                     'period_annualized_compound_return_benchmark_upper',
                     'period_max_drawdown_benchmark_upper',
                     'period_volatility_benchmark_upper_seven_day_basis',
                     'period_downward_volatility_benchmark_upper_seven_day_basis',
                     'period_skewness_benchmark_upper_seven_day_basis',
                     'period_kurtosis_benchmark_upper_seven_day_basis',
                     'period_sharpe_benchmark_upper_seven_day_basis',
                     'period_sortino_benchmark_upper_seven_day_basis',
                     'period_calmar_benchmark_upper_seven_day_basis',
                     'period_beta_benchmark_upper_seven_day_basis',
                     'period_alpha_benchmark_upper_seven_day_basis',
                     'period_tracking_error_benchmark_upper_seven_day_basis',
                     'period_information_ratio_benchmark_upper_seven_day_basis',
                     'period_accumulated_return_benchmark_middle',
                     'period_annualized_simple_return_benchmark_middle',
                     'period_annualized_compound_return_benchmark_middle',
                     'period_max_drawdown_benchmark_middle',
                     'period_volatility_benchmark_middle_seven_day_basis',
                     'period_downward_volatility_benchmark_middle_seven_day_basis',
                     'period_skewness_benchmark_middle_seven_day_basis',
                     'period_kurtosis_benchmark_middle_seven_day_basis']
    :return: DataFrame, 开放周期指标表，index是日期序列，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            表1：累计收益率、年化单利收益率、年化复利收益率，涉及业绩比较基准中枢
            表2：费前累计收益率、费前年化单利收益率、费前年化复利收益率，涉及业绩比较基准中枢
            表3：最大回撤，收益率波动率，收益率下行波动率，偏度、峰度，涉及业绩比较基准中枢
            表4：夏普比率，索提诺比率，卡玛比率
            表5：beta值，詹森指数，跟踪误差，信息比率
    """
    """
    第一步，计算收益率表
    """
    # 获取收益率数据
    period_return = Use_Collumn_Result_Open_Period(data=open_period_index,
                                                   name=columns_dict['return'],
                                                   except_list=['period_start_date', 'period_end_date'])
    # 获取业绩比较基准的收益率数据
    period_return_benchmark = Use_Collumn_Result_Open_Period(
        data=open_period_index_benchmark, name=benchmark_columns_dict['return'],
        except_list=['period_start_date', 'period_end_date'])
    # 得到对应的结果
    period_return_result = Create_Table_Open_Period2(db_info=db_info, open_period_index=period_return,
                                                     open_period_index_benchmark=period_return_benchmark,
                                                     index_list=columns_dict['return'], number=100)
    """
    第二步，计算费前收益率表
    """
    # 获取费前收益率数据
    period_before_fixed_fee_return = Use_Collumn_Result_Open_Period(
        data=open_period_index, name=columns_dict['before_fixed_fee_return'],
        except_list=['period_start_date', 'period_end_date'])
    # 获取业绩比较基准的费前收益率数据
    period_before_fixed_fee_return_benchmark = Use_Collumn_Result_Open_Period(
        data=open_period_index_benchmark, name=benchmark_columns_dict['before_fixed_fee_return'],
        except_list=['period_start_date', 'period_end_date'])
    # 得到对应的结果
    period_before_fixed_fee_return_result = Create_Table_Open_Period2(
        db_info=db_info, open_period_index=period_before_fixed_fee_return,
        open_period_index_benchmark=period_before_fixed_fee_return_benchmark,
        index_list=columns_dict['before_fixed_fee_return'], number=100)
    """
    第三步，计算风险指标表
    """
    # 获取风险数据
    period_risk = Use_Collumn_Result_Open_Period(
        data=open_period_index, name=columns_dict['risk'],
        except_list=['period_start_date', 'period_end_date'])
    # 获取业绩比较基准的收益率数据
    period_risk_benchmark = Use_Collumn_Result_Open_Period(
        data=open_period_index_benchmark, name=benchmark_columns_dict['risk'],
        except_list=['period_start_date', 'period_end_date'])
    # 得到对应的结果
    period_risk_result = Create_Table_Open_Period2(db_info=db_info, open_period_index=period_risk,
                                                   open_period_index_benchmark=period_risk_benchmark,
                                                   index_list=columns_dict['risk'], number=1)

    # 然后调整一下顺序
    """
    第四步，计算风险调整后收益表
    """
    # 获取风险调整后收益数据
    period_risk_adjust_return = Use_Collumn_Result_Open_Period(
        data=open_period_index, name=columns_dict['risk_adjust_return'],
        except_list=['period_start_date', 'period_end_date'])
    # 获取业绩比较基准的风险调整后收益数据
    period_risk_adjust_return_benchmark = Use_Collumn_Result_Open_Period(
        data=open_period_index_benchmark, name=benchmark_columns_dict['risk_adjust_return'],
        except_list=['period_start_date', 'period_end_date'])
    # 得到对应的结果
    period_risk_adjusted_return_result = Create_Table_Open_Period(db_info=db_info,
                                                                  open_period_index=period_risk_adjust_return,
                                                                  open_period_index_benchmark=period_risk_adjust_return_benchmark,
                                                                  index_list=columns_dict['risk_adjust_return'],
                                                                  number=1)
    """
    第五步，计算信息比率表
    """
    # 获取信息比率数据
    period_information_ratio = Use_Collumn_Result_Open_Period(
        data=open_period_index, name=columns_dict['information_ratio'],
        except_list=['period_start_date', 'period_end_date'])
    # 获取业绩比较基准的信息比率数据
    period_information_ratio_benchmark = Use_Collumn_Result_Open_Period(
        data=open_period_index_benchmark, name=benchmark_columns_dict['information_ratio'],
        except_list=['period_start_date', 'period_end_date'])
    # 得到对应的结果
    period_information_ratio_result = Create_Table_Open_Period(db_info=db_info,
                                                               open_period_index=period_information_ratio,
                                                               open_period_index_benchmark=period_information_ratio_benchmark,
                                                               index_list=columns_dict['information_ratio'],
                                                               number=1)
    """
    第六步，生成结果
    """
    open_period_table1 = Add_Common_Columns_Open_Period(product_id=db_info.product_id, use_data=period_return_result)
    open_period_table2 = Add_Common_Columns_Open_Period(product_id=db_info.product_id,
                                                        use_data=period_before_fixed_fee_return_result)
    open_period_table3 = Add_Common_Columns_Open_Period(product_id=db_info.product_id, use_data=period_risk_result)
    open_period_table4 = Add_Common_Columns_Open_Period(product_id=db_info.product_id,
                                                        use_data=period_risk_adjusted_return_result)
    open_period_table5 = Add_Common_Columns_Open_Period(product_id=db_info.product_id,
                                                        use_data=period_information_ratio_result)
    return open_period_table1, open_period_table2, open_period_table3, open_period_table4, open_period_table5


def Create_Open_Period_Max_Drawdown_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                          open_period_index: pd.DataFrame) -> pd.DataFrame:
    """
    计算投资周期最大回撤表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param open_period_index: DataFrame, 开放周期指标，index是日期序列，columns包含开放周期指标名称
                    ['period_start_date', 'period_end_date',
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
    :return: DataFrame, 投资周期最大回撤表，index是日期序列，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            其中**代表['period_max_drawdown', 'period_max_drawdown_start_date', 'period_max_drawdown_end_date',
                       'period_max_drawdown_fix_date']
    """
    # 设置列名列表
    columns_list = ['product_id', 'calculate_date', 'period_start_date', 'period_end_date',
                    'period_max_drawdown', 'period_max_drawdown_start_date',
                    'period_max_drawdown_end_date', 'period_max_drawdown_fix_date', 'valid', 'create_time',
                    'update_time']
    # 如果开放周期指标为空
    if open_period_index is None or open_period_index.empty:
        return mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果开放周期指标不为空
    else:
        # 得到最大回撤数据
        open_period_max_drawdown = open_period_index[
            ['period_start_date', 'period_end_date',
             'period_max_drawdown', 'period_max_drawdown_start_date', 'period_max_drawdown_end_date',
             'period_max_drawdown_fix_date']].copy()
        # 调整结果，添加通用列名
        result = Add_Common_Columns_Open_Period(product_id=db_info.product_id, use_data=open_period_max_drawdown)
        return result


def Create_Positive_Return_Table(db_info, daily_growth: pd.Series, accumulated_return: pd.DataFrame):
    """
    计算产品正收益表，判断产品的收益率是否为正
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param daily_growth: Series, 每日增长率，name是daily_growth
                    参考数据：
                    2022-09-27    0.000017
                    2022-09-28    0.000017
                    2022-09-29    0.000017
                    2022-09-30    0.000017
                    2022-10-01    0.000017
    :param accumulated_return: DataFrame, index是日期序列，和daily_growth一致
                            columns包含了11列结果：
                            ['seven_day_accumulated_return', 'month_accumulated_return',
                             'quarter_accumulated_return', 'half_accumulated_return',
                             'one_year_accumulated_return', 'two_year_accumulated_return',
                             'three_year_accumulated_return', 'this_month_accumulated_return',
                             'this_quarter_accumulated_return', 'this_year_accumulated_return',
                             'establishment_accumulated_return']
    :return: DataFrame, 产品正收益表，index是日期序列，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            其中**代表['daily_return_positive', 'seven_day_return_positive', 'month_return_positive',
                       'quarter_return_positive', 'half_return_positive', 'one_year_return_positive',
                       'two_year_return_positive', 'three_year_return_positive', 'this_month_return_positive',
                       'this_quarter_return_positive', 'this_year_return_positive', 'establishment_return_positive']
    """
    # 设置列名列表
    columns_list = ['product_id', 'calculate_date', 'daily_return_positive', 'seven_day_return_positive',
                    'month_return_positive', 'quarter_return_positive', 'half_return_positive',
                    'one_year_return_positive', 'two_year_return_positive', 'three_year_return_positive',
                    'this_month_return_positive', 'this_quarter_return_positive', 'this_year_return_positive',
                    'establishment_return_positive', 'valid', 'create_time', 'update_time']
    # 如果每日增长率为空
    if daily_growth is None or daily_growth.empty:
        # 如果累计收益率为空
        if accumulated_return is None or accumulated_return.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果累计收益率为空
        else:
            # 初始化结果
            positive_return = pd.DataFrame(columns=['daily_return_positive', 'seven_day_return_positive',
                                                    'month_return_positive', 'quarter_return_positive',
                                                    'half_return_positive', 'one_year_return_positive',
                                                    'two_year_return_positive', 'three_year_return_positive',
                                                    'this_month_return_positive', 'this_quarter_return_positive',
                                                    'this_year_return_positive', 'establishment_return_positive'],
                                           index=accumulated_return.index)
            # 设置判断对应的数据是否为空
            for each in ['seven_day_accumulated_return', 'month_accumulated_return',
                         'quarter_accumulated_return', 'half_accumulated_return',
                         'one_year_accumulated_return', 'two_year_accumulated_return',
                         'three_year_accumulated_return', 'this_month_accumulated_return',
                         'this_quarter_accumulated_return', 'this_year_accumulated_return',
                         'establishment_accumulated_return']:
                # 得到对应的列名
                column_name = each.replace('accumulated_return', 'return_positive')
                # 找到空值的内容
                empty_data = accumulated_return[each].isna()
                # 获取是否大于0的结果
                positive_return_result = accumulated_return[each] > 0
                # 然后得到对应的结果
                positive_return.loc[positive_return_result == True, column_name] = 1
                positive_return.loc[positive_return_result == False, column_name] = 0
                # 再把空值进行填充
                positive_return.loc[empty_data, column_name] = np.nan
    # 如果每日增长率不为空
    else:
        # 初始化结果
        positive_return = pd.DataFrame(columns=['daily_return_positive', 'seven_day_return_positive',
                                                'month_return_positive', 'quarter_return_positive',
                                                'half_return_positive', 'one_year_return_positive',
                                                'two_year_return_positive', 'three_year_return_positive',
                                                'this_month_return_positive', 'this_quarter_return_positive',
                                                'this_year_return_positive', 'establishment_return_positive'],
                                       index=daily_growth.index)
        # 得到对应的列名
        column_name = 'daily_return_positive'
        # 找到空值的结果
        empty_data = daily_growth.isna()
        # 得到是否大于0的结果
        positive_return_result = daily_growth > 0
        # 然后得到对应的结果
        positive_return.loc[positive_return_result == True, column_name] = 1
        positive_return.loc[positive_return_result == False, column_name] = 0
        # 再把空值进行填充
        positive_return.loc[empty_data, column_name] = np.nan
        # 如果累计收益率不为空
        if accumulated_return is not None and not accumulated_return.empty:
            # 设置判断对应的数据是否为空
            for each in ['seven_day_accumulated_return', 'month_accumulated_return',
                         'quarter_accumulated_return', 'half_accumulated_return',
                         'one_year_accumulated_return', 'two_year_accumulated_return',
                         'three_year_accumulated_return', 'this_month_accumulated_return',
                         'this_quarter_accumulated_return', 'this_year_accumulated_return',
                         'establishment_accumulated_return']:
                # 得到对应的列名
                column_name = each.replace('accumulated_return', 'return_positive')
                # 找到空值的内容
                empty_data = accumulated_return[each].isna()
                # 获取是否大于0的结果
                positive_return_result = accumulated_return[each] > 0
                # 然后得到对应的结果
                positive_return.loc[positive_return_result == True, column_name] = 1
                positive_return.loc[positive_return_result == False, column_name] = 0
                # 再把空值进行填充
                positive_return.loc[empty_data, column_name] = np.nan
    # 添加对应的列
    result = Add_Common_Columns(product_id=db_info.product_id, use_data=positive_return)
    return result


def Create_Positive_Return_Benchmark_Table(db_info, daily_growth_benchmark: pd.Series,
                                           accumulated_return_benchmark: pd.DataFrame):
    """
    计算正收益表，判断产品的收益率是否为正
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
    :return: DataFrame, 业绩比较基准正收益表，index是日期序列，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            其中**代表不同期限的业绩比较基准下限、上限、中枢是否为正的判断结果
    """
    # 设置日期列表
    period_list = ['daily', 'seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year', 'three_year',
                   'this_month', 'this_quarter', 'this_year', 'establishment']
    # 设置业绩比较基准列表
    benchmark_list = ['_return_benchmark_lower_positive',
                      '_return_benchmark_upper_positive',
                      '_return_benchmark_middle_positive']
    # 然后得到里面的内容列表
    use_columns_list = [x + y for x in period_list for y in benchmark_list]
    # 设置列名列表
    columns_list = ['product_id', 'calculate_date'] + use_columns_list + ['valid', 'create_time', 'update_time']
    # 如果每日增长率为空
    if daily_growth_benchmark is None or daily_growth_benchmark.empty:
        # 如果累计收益率为空
        if accumulated_return_benchmark is None or accumulated_return_benchmark.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果累计收益率不为空
        else:
            # 初始化结果
            positive_return_benchmark = pd.DataFrame(columns=use_columns_list,
                                                     index=accumulated_return_benchmark.index)
            # 设置判断对应的数据是否为空
            for benchmark_lower_column in ['seven_day_accumulated_return_benchmark_lower',
                                           'month_accumulated_return_benchmark_lower',
                                           'quarter_accumulated_return_benchmark_lower',
                                           'half_accumulated_return_benchmark_lower',
                                           'one_year_accumulated_return_benchmark_lower',
                                           'two_year_accumulated_return_benchmark_lower',
                                           'three_year_accumulated_return_benchmark_lower',
                                           'this_month_accumulated_return_benchmark_lower',
                                           'this_quarter_accumulated_return_benchmark_lower',
                                           'this_year_accumulated_return_benchmark_lower',
                                           'establishment_accumulated_return_benchmark_lower']:
                # 得到对应的列名
                benchmark_upper_column = benchmark_lower_column.replace('lower', 'upper')
                benchmark_middle_column = benchmark_lower_column.replace('lower', 'middle')
                use_lower_column = benchmark_lower_column.replace('_accumulated', '') + '_positive'
                use_upper_column = benchmark_upper_column.replace('_accumulated', '') + '_positive'
                use_middle_column = benchmark_middle_column.replace('_accumulated', '') + '_positive'
                # 找到空值的内容
                empty_data_lower = accumulated_return_benchmark[benchmark_lower_column].isna()
                empty_data_upper = accumulated_return_benchmark[benchmark_upper_column].isna()
                empty_data_middle = empty_data_lower | empty_data_upper
                # 获取是否大于0的结果
                positive_return_result_lower = accumulated_return_benchmark[benchmark_lower_column] > 0
                positive_return_result_upper = accumulated_return_benchmark[benchmark_upper_column] > 0
                positive_return_result_middle = (accumulated_return_benchmark[benchmark_lower_column]
                                                 + accumulated_return_benchmark[benchmark_upper_column]) / 2 > 0
                # 然后得到对应的结果
                positive_return_benchmark.loc[positive_return_result_lower == True, use_lower_column] = 1
                positive_return_benchmark.loc[positive_return_result_lower == False, use_lower_column] = 0
                positive_return_benchmark.loc[positive_return_result_upper == True, use_upper_column] = 1
                positive_return_benchmark.loc[positive_return_result_upper == False, use_upper_column] = 0
                positive_return_benchmark.loc[positive_return_result_middle == True, use_middle_column] = 1
                positive_return_benchmark.loc[positive_return_result_middle == False, use_middle_column] = 0
                # 再把空值进行填充
                positive_return_benchmark.loc[empty_data_lower, use_lower_column] = np.nan
                positive_return_benchmark.loc[empty_data_upper, use_upper_column] = np.nan
                positive_return_benchmark.loc[empty_data_middle, use_middle_column] = np.nan
    # 如果每日增长率不为空
    else:
        # 初始化结果
        positive_return_benchmark = pd.DataFrame(columns=use_columns_list,
                                                 index=daily_growth_benchmark.index)
        # 得到对应的列名
        benchmark_lower_column = 'daily_growth_benchmark_lower'
        benchmark_upper_column = 'daily_growth_benchmark_upper'
        benchmark_middle_column = 'daily_growth_benchmark_middle'
        benchmark_lower_column2 = 'daily_return_benchmark_lower_positive'
        benchmark_upper_column2 = 'daily_return_benchmark_upper_positive'
        benchmark_middle_column2 = 'daily_return_benchmark_middle_positive'
        # 找到空值的结果
        empty_data_lower = daily_growth_benchmark[benchmark_lower_column].isna()
        empty_data_upper = daily_growth_benchmark[benchmark_upper_column].isna()
        empty_data_middle = empty_data_lower | empty_data_upper
        # 得到是否大于0的结果
        positive_return_result_lower = daily_growth_benchmark[benchmark_lower_column] > 0
        positive_return_result_upper = daily_growth_benchmark[benchmark_upper_column] > 0
        positive_return_result_middle = (daily_growth_benchmark[benchmark_lower_column]
                                         + daily_growth_benchmark[benchmark_upper_column]) / 2 > 0
        # 然后得到对应的结果
        positive_return_benchmark.loc[positive_return_result_lower == True, benchmark_lower_column2] = 1
        positive_return_benchmark.loc[positive_return_result_lower == False, benchmark_lower_column2] = 0
        positive_return_benchmark.loc[positive_return_result_upper == True, benchmark_upper_column2] = 1
        positive_return_benchmark.loc[positive_return_result_upper == False, benchmark_upper_column2] = 0
        positive_return_benchmark.loc[positive_return_result_middle == True, benchmark_middle_column2] = 1
        positive_return_benchmark.loc[positive_return_result_middle == False, benchmark_middle_column2] = 0
        # 再把空值进行填充
        positive_return_benchmark.loc[empty_data_lower, benchmark_lower_column2] = np.nan
        positive_return_benchmark.loc[empty_data_upper, benchmark_upper_column2] = np.nan
        positive_return_benchmark.loc[empty_data_middle, benchmark_middle_column2] = np.nan
        # 如果累计收益率不为空
        if accumulated_return_benchmark is not None and not accumulated_return_benchmark.empty:
            # 设置判断对应的数据是否为空
            for benchmark_lower_column in ['seven_day_accumulated_return_benchmark_lower',
                                           'month_accumulated_return_benchmark_lower',
                                           'quarter_accumulated_return_benchmark_lower',
                                           'half_accumulated_return_benchmark_lower',
                                           'one_year_accumulated_return_benchmark_lower',
                                           'two_year_accumulated_return_benchmark_lower',
                                           'three_year_accumulated_return_benchmark_lower',
                                           'this_month_accumulated_return_benchmark_lower',
                                           'this_quarter_accumulated_return_benchmark_lower',
                                           'this_year_accumulated_return_benchmark_lower',
                                           'establishment_accumulated_return_benchmark_lower']:
                # 得到对应的列名
                benchmark_upper_column = benchmark_lower_column.replace('lower', 'upper')
                benchmark_middle_column = benchmark_lower_column.replace('lower', 'middle')
                use_lower_column = benchmark_lower_column.replace('_accumulated', '') + '_positive'
                use_upper_column = benchmark_upper_column.replace('_accumulated', '') + '_positive'
                use_middle_column = benchmark_middle_column.replace('_accumulated', '') + '_positive'
                # 找到空值的内容
                empty_data_lower = accumulated_return_benchmark[benchmark_lower_column].isna()
                empty_data_upper = accumulated_return_benchmark[benchmark_upper_column].isna()
                empty_data_middle = empty_data_lower | empty_data_upper
                # 获取是否大于0的结果
                positive_return_result_lower = accumulated_return_benchmark[benchmark_lower_column] > 0
                positive_return_result_upper = accumulated_return_benchmark[benchmark_upper_column] > 0
                positive_return_result_middle = (accumulated_return_benchmark[benchmark_lower_column]
                                                 + accumulated_return_benchmark[benchmark_upper_column]) / 2 > 0
                # 然后得到对应的结果
                positive_return_benchmark.loc[positive_return_result_lower == True, use_lower_column] = 1
                positive_return_benchmark.loc[positive_return_result_lower == False, use_lower_column] = 0
                positive_return_benchmark.loc[positive_return_result_upper == True, use_upper_column] = 1
                positive_return_benchmark.loc[positive_return_result_upper == False, use_upper_column] = 0
                positive_return_benchmark.loc[positive_return_result_middle == True, use_middle_column] = 1
                positive_return_benchmark.loc[positive_return_result_middle == False, use_middle_column] = 0
                # 再把空值进行填充
                positive_return_benchmark.loc[empty_data_lower, use_lower_column] = np.nan
                positive_return_benchmark.loc[empty_data_upper, use_upper_column] = np.nan
                positive_return_benchmark.loc[empty_data_middle, use_middle_column] = np.nan
    # 添加对应的列
    result = Add_Common_Columns(product_id=db_info.product_id, use_data=positive_return_benchmark)
    return result


def Create_Positive_Open_Period_Return_Table(db_info, open_period_index: pd.DataFrame,
                                             open_period_index_benchmark: pd.DataFrame):
    """
    计算开放周期指标表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param open_period_index: DataFrame, 开放周期指标，index是日期序列，columns包含开放周期指标名称
                    ['period_start_date', 'period_end_date',
                     'period_accumulated_return', 'period_annualized_simple_return', 'period_annualized_compound_return',
                     'period_before_fixed_fee_accumulated_return',
                     'period_before_fixed_fee_annualized_simple_return',
                     'period_before_fixed_fee_annualized_compound_return'
                     'period_max_drawdown', 'period_volatility_seven_day_basis',
                     'period_downward_volatility_seven_day_basis', 'period_skewness_seven_day_basis',
                     'period_kurtosis_seven_day_basis',
                     'period_sharpe_seven_day_basis', 'period_sortino_seven_day_basis',
                     'period_calmar_seven_day_basis',
                     'period_beta_seven_day_basis', 'period_alpha_seven_day_basis',
                     'period_tracking_error_seven_day_basis', 'period_information_ratio_seven_day_basis']
    :param open_period_index_benchmark: DataFrame, 业绩比较基准的开放周期指标，index是日期序列，columns包含开放周期指标名称
                    ['period_start_date', 'period_end_date',
                     'period_accumulated_return_benchmark_lower',
                     'period_annualized_simple_return_benchmark_lower',
                     'period_annualized_compound_return_benchmark_lower',
                     'period_max_drawdown_benchmark_lower',
                     'period_volatility_benchmark_lower_seven_day_basis',
                     'period_downward_volatility_benchmark_lower_seven_day_basis',
                     'period_skewness_benchmark_lower_seven_day_basis',
                     'period_kurtosis_benchmark_lower_seven_day_basis',
                     'period_sharpe_benchmark_lower_seven_day_basis',
                     'period_sortino_benchmark_lower_seven_day_basis',
                     'period_calmar_benchmark_lower_seven_day_basis',
                     'period_beta_benchmark_lower_seven_day_basis',
                     'period_alpha_benchmark_lower_seven_day_basis',
                     'period_tracking_error_benchmark_lower_seven_day_basis',
                     'period_information_ratio_benchmark_lower_seven_day_basis',
                     'period_accumulated_return_benchmark_upper',
                     'period_annualized_simple_return_benchmark_upper',
                     'period_annualized_compound_return_benchmark_upper',
                     'period_max_drawdown_benchmark_upper',
                     'period_volatility_benchmark_upper_seven_day_basis',
                     'period_downward_volatility_benchmark_upper_seven_day_basis',
                     'period_skewness_benchmark_upper_seven_day_basis',
                     'period_kurtosis_benchmark_upper_seven_day_basis',
                     'period_sharpe_benchmark_upper_seven_day_basis',
                     'period_sortino_benchmark_upper_seven_day_basis',
                     'period_calmar_benchmark_upper_seven_day_basis',
                     'period_beta_benchmark_upper_seven_day_basis',
                     'period_alpha_benchmark_upper_seven_day_basis',
                     'period_tracking_error_benchmark_upper_seven_day_basis',
                     'period_information_ratio_benchmark_upper_seven_day_basis']
    :return: DataFrame, 业绩比较基准正收益表，index是日期序列，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            其中**代表period_start_date, period_end_date, period_return_positive，period_return_benchmark_lower_positive，
                      period_return_benchmark_upper_positive，period_return_benchmark_middle_positive
    """
    # 创建内容列表
    use_columns_list = ['period_start_date', 'period_end_date', 'period_return_positive',
                        'period_return_benchmark_lower_positive',
                        'period_return_benchmark_upper_positive',
                        'period_return_benchmark_middle_positive', ]
    # 然后得到列名列表
    columns_list = ['product_id', 'calculate_date'] + use_columns_list + ['valid', 'create_time', 'update_time']
    # 如果产品的数据为空
    if open_period_index is None or open_period_index.empty:
        # 如果业绩比较基准数据为空，返回空结果
        if open_period_index_benchmark is None or open_period_index_benchmark.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果业绩比较基准数据不为空，则构造结果
        data = pd.DataFrame(columns=use_columns_list, index=open_period_index_benchmark.index)
        if 'period_start_date' in open_period_index_benchmark.columns:
            data['period_start_date'] = open_period_index_benchmark['period_start_date'].values
        if 'period_end_date' in open_period_index_benchmark.columns:
            data['period_end_date'] = open_period_index_benchmark['period_end_date'].values
        if 'period_accumulated_return_benchmark_lower' in open_period_index_benchmark.columns and \
                'period_accumulated_return_benchmark_upper' in open_period_index_benchmark.columns:
            # 开始获取数据为空的内容
            empty_data_lower = open_period_index_benchmark['period_accumulated_return_benchmark_lower'].isna()
            empty_data_upper = open_period_index_benchmark['period_accumulated_return_benchmark_upper'].isna()
            empty_data_middle = empty_data_lower | empty_data_upper
            # 然后得到大于0的判断结果
            positive_return_result_lower = \
                open_period_index_benchmark['period_accumulated_return_benchmark_lower'] > 0
            positive_return_result_upper = \
                open_period_index_benchmark['period_accumulated_return_benchmark_upper'] > 0
            positive_return_result_middle = \
                (open_period_index_benchmark['period_accumulated_return_benchmark_lower'] +
                 open_period_index_benchmark['period_accumulated_return_benchmark_upper']) / 2 > 0
            # 然后开始赋值
            data.loc[positive_return_result_lower == True, 'period_return_benchmark_lower_positive'] = 1
            data.loc[positive_return_result_lower == False, 'period_return_benchmark_lower_positive'] = 0
            data.loc[positive_return_result_upper == True, 'period_return_benchmark_upper_positive'] = 1
            data.loc[positive_return_result_upper == False, 'period_return_benchmark_upper_positive'] = 0
            data.loc[positive_return_result_middle == True, 'period_return_benchmark_middle_positive'] = 1
            data.loc[positive_return_result_middle == False, 'period_return_benchmark_middle_positive'] = 0
            # 最后填充空值
            data.loc[empty_data_lower, 'period_return_benchmark_lower_positive'] = np.nan
            data.loc[empty_data_upper, 'period_return_benchmark_upper_positive'] = np.nan
            data.loc[empty_data_middle, 'period_return_benchmark_middle_positive'] = np.nan
        # 添加投资周期的常见列
        result = Add_Common_Columns_Open_Period(product_id=db_info.product_id, use_data=data)
        return result
    # 如果不为空
    else:
        # 初始化结果
        data = pd.DataFrame(columns=use_columns_list, index=open_period_index.index)
        # 开始获取数据为空的内容
        empty_data = open_period_index['period_accumulated_return'].isna()
        # 然后得到大于0的判断结果
        positive_return_result = open_period_index['period_accumulated_return'] > 0
        # 然后得到对应的结果
        data.loc[positive_return_result == True, 'period_return_positive'] = 1
        data.loc[positive_return_result == False, 'period_return_positive'] = 0
        # 再把空值进行填充
        data.loc[empty_data, 'period_return_positive'] = np.nan
        # 然后判断是否有业绩比较基准数据
        if open_period_index_benchmark is not None and not open_period_index_benchmark.empty:
            # 开始获取数据为空的内容
            empty_data_lower = open_period_index_benchmark['period_accumulated_return_benchmark_lower'].isna()
            empty_data_upper = open_period_index_benchmark['period_accumulated_return_benchmark_upper'].isna()
            empty_data_middle = empty_data_lower | empty_data_upper
            # 然后得到大于0的判断结果
            positive_return_result_lower = open_period_index_benchmark['period_accumulated_return_benchmark_lower'] > 0
            positive_return_result_upper = open_period_index_benchmark['period_accumulated_return_benchmark_upper'] > 0
            positive_return_result_middle = \
                (open_period_index_benchmark['period_accumulated_return_benchmark_lower'] +
                 open_period_index_benchmark['period_accumulated_return_benchmark_upper']) / 2 > 0
            # 然后开始赋值
            data.loc[positive_return_result_lower == True, 'period_return_benchmark_lower_positive'] = 1
            data.loc[positive_return_result_lower == False, 'period_return_benchmark_lower_positive'] = 0
            data.loc[positive_return_result_upper == True, 'period_return_benchmark_upper_positive'] = 1
            data.loc[positive_return_result_upper == False, 'period_return_benchmark_upper_positive'] = 0
            data.loc[positive_return_result_middle == True, 'period_return_benchmark_middle_positive'] = 1
            data.loc[positive_return_result_middle == False, 'period_return_benchmark_middle_positive'] = 0
            # 最后填充空值
            data.loc[empty_data_lower, 'period_return_benchmark_lower_positive'] = np.nan
            data.loc[empty_data_upper, 'period_return_benchmark_upper_positive'] = np.nan
            data.loc[empty_data_middle, 'period_return_benchmark_middle_positive'] = np.nan
        # 添加投资周期的常见列
        result = Add_Common_Columns_Open_Period(product_id=db_info.product_id, use_data=data)
        return result


def Create_Max_Drawdown_Table2(db_info, max_drawdown: pd.DataFrame,
                               max_drawdown_benchmark: pd.DataFrame,
                               max_drawdown_benchmark_middle: pd.DataFrame) -> pd.DataFrame:
    """
    创建最大回撤表2，作为最大回撤表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param max_drawdown: DataFrame, 最大回撤，index是日期序列，和daily_growth一致
                        columns包含了33列结果：
            ['seven_day_max_drawdown', 'seven_day_max_drawdown_start_date', 'seven_day_max_drawdown_end_date',
             'seven_day_max_drawdown_back_date',
             'month_max_drawdown', 'month_max_drawdown_start_date', 'month_max_drawdown_end_date',
             'month_max_drawdown_back_date'
             'quarter_max_drawdown', 'quarter_max_drawdown_start_date', 'quarter_max_drawdown_end_date',
             'quarter_max_drawdown_back_date',
             'half_max_drawdown', 'half_max_drawdown_start_date', 'half_max_drawdown_end_date',
             'half_max_drawdown_back_date',
             'one_year_max_drawdown', 'one_year_max_drawdown_start_date', 'one_year_max_drawdown_end_date',
             'one_year_max_drawdown_back_date',
             'two_year_max_drawdown', 'two_year_max_drawdown_start_date', 'two_year_max_drawdown_end_date',
             'two_year_max_drawdown_back_date',
             'three_year_max_drawdown', 'three_year_max_drawdown_start_date',
             'three_year_max_drawdown_end_date', 'three_year_max_drawdown_back_date',
             'this_month_max_drawdown', 'this_month_max_drawdown_start_date',
             'this_month_max_drawdown_end_date', 'this_month_max_drawdown_back_date',
             'this_quarter_max_drawdown', 'this_quarter_max_drawdown_start_date',
             'this_quarter_max_drawdown_end_date', 'this_quarter_max_drawdown_back_date',
             'this_year_max_drawdown', 'this_year_max_drawdown_start_date', 'this_year_max_drawdown_end_date',
             'this_year_max_drawdown_back_date',
             'establishment_max_drawdown', 'establishment_max_drawdown_start_date',
             'establishment_max_drawdown_end_date', 'establishment_max_drawdown_back_date']
    :param max_drawdown_benchmark: DataFrame, 业绩比较基准的最大回撤
            columns是['seven_day_max_drawdown_benchmark_lower', 'month_max_drawdown_benchmark_lower',
            'quarter_max_drawdown_benchmark_lower', 'half_max_drawdown_benchmark_lower',
            'one_year_max_drawdown_benchmark_lower', 'two_year_max_drawdown_benchmark_lower',
            'three_year_max_drawdown_benchmark_lower', 'this_month_max_drawdown_benchmark_lower',
            'this_quarter_max_drawdown_benchmark_lower', 'this_year_max_drawdown_benchmark_lower',
            'establishment_max_drawdown_benchmark_lower',
            'seven_day_max_drawdown_benchmark_upper', 'month_max_drawdown_benchmark_upper',
            'quarter_max_drawdown_benchmark_upper', 'half_max_drawdown_benchmark_upper',
            'one_year_max_drawdown_benchmark_upper', 'two_year_max_drawdown_benchmark_upper',
            'three_year_max_drawdown_benchmark_upper', 'this_month_max_drawdown_benchmark_upper',
            'this_quarter_max_drawdown_benchmark_upper', 'this_year_max_drawdown_benchmark_upper',
            'establishment_max_drawdown_benchmark_upper']
    :param max_drawdown_benchmark_middle: DataFrame, 业绩比较基准中枢的最大回撤
            columns是['seven_day_max_drawdown_benchmark_middle', 'month_max_drawdown_benchmark_middle',
            'quarter_max_drawdown_benchmark_middle', 'half_max_drawdown_benchmark_middle',
            'one_year_max_drawdown_benchmark_middle', 'two_year_max_drawdown_benchmark_middle',
            'three_year_max_drawdown_benchmark_middle', 'this_month_max_drawdown_benchmark_middle',
            'this_quarter_max_drawdown_benchmark_middle', 'this_year_max_drawdown_benchmark_middle',
            'establishment_max_drawdown_benchmark_middle']
    :return: DataFrame, 最大回撤表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['max_drawdown_benchmark_middle',
                    'max_drawdown_below_benchmark_upper',
                    'max_drawdown_below_benchmark_middle',
                    'max_drawdown_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_month', 'this_quarter', 'this_year', 'establishment']
    add_columns_list = ['max_drawdown_benchmark_middle', 'max_drawdown_below_benchmark_upper',
                        'max_drawdown_below_benchmark_middle', 'max_drawdown_benchmark_middle_deviation']
    max_drawdown_list = [x + '_max_drawdown' for x in period_list]
    # 然后得到列名列表
    columns_list = [x + '_' + y for x in period_list for y in add_columns_list]
    # 如果最大回撤为空
    if max_drawdown is None or max_drawdown.empty:
        # 如果业绩比较基准数据为空，返回空结果
        if max_drawdown_benchmark is None or max_drawdown_benchmark.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果业绩比较基准数据不为空，则计算中枢并构造结果
        use_max_drawdown_benchmark = max_drawdown_benchmark.copy()
        if max_drawdown_benchmark_middle is not None and not max_drawdown_benchmark_middle.empty:
            for period in period_list:
                use_max_drawdown_benchmark[period + '_max_drawdown_benchmark_middle'] = \
                    max_drawdown_benchmark_middle[period + '_max_drawdown_benchmark_middle']
        return Create_Product_Empty_Result(db_info=db_info, benchmark_data=use_max_drawdown_benchmark,
                                           columns_list=columns_list, number=1)
    # 如果最大回撤不为空
    else:
        # 得到使用的最大回撤
        use_max_drawdown = max_drawdown[max_drawdown_list].copy()
        # 如果使用的业绩比较基准最大回撤为空
        if max_drawdown_benchmark is None or max_drawdown_benchmark.empty:
            # 那么直接设置返回的空值结果
            use_max_drawdown_benchmark = pd.DataFrame(
                columns=[x + '_max_drawdown_benchmark_lower' for x in period_list]
                        + [x + '_max_drawdown_benchmark_upper' for x in period_list]
                        + [x + '_max_drawdown_benchmark_middle' for x in period_list])
        # 如果业绩比较基准最大回撤不为空
        else:
            # 那么需要添加相应的业绩比较基准中枢的情况
            # 先复制原有的业绩比较基准数据
            use_max_drawdown_benchmark = max_drawdown_benchmark.copy()
            # 开始按照时间循环
            # 业绩比较基准中枢可能为空（上游该指标为空），为空时跳过中枢列，避免空值下标报错
            if max_drawdown_benchmark_middle is not None and not max_drawdown_benchmark_middle.empty:
                for period in period_list:
                    # 得到相应的业绩比较基准中枢
                    use_max_drawdown_benchmark[period + '_max_drawdown_benchmark_middle'] = \
                        max_drawdown_benchmark_middle[period + '_max_drawdown_benchmark_middle']
        # 得到调整后的数据内容
        mid_result = Create_Table3(product_data=use_max_drawdown,
                                   benchmark_data=use_max_drawdown_benchmark,
                                   number=1)
        # 补充创建的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Volatility_Seven_Day_Basis_Table2(db_info: DataBase_Info_module.DataBaseInfo,
                                             volatility_seven_day_basis: pd.DataFrame,
                                             volatility_benchmark_seven_day_basis: pd.DataFrame,
                                             volatility_benchmark_middle_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    创建波动率表2，作为波动率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param volatility_seven_day_basis: DataFrame, 波动率，index是日期序列，和daily_growth一致
                                    columns包含了11列结果：
                                    ['seven_day_volatility', 'month_volatility',
                                     'quarter_volatility', 'half_volatility',
                                     'one_year_volatility', 'two_year_volatility',
                                     'three_year_volatility', 'this_month_volatility',
                                     'this_quarter_volatility', 'this_year_volatility',
                                     'establishment_volatility']
    :param volatility_benchmark_seven_day_basis: DataFrame, 业绩比较基准的波动率
                                columns包含了22列结果：
                                ['seven_day_volatility_benchmark_lower', 'month_volatility_benchmark_lower',
                                 'quarter_volatility_benchmark_lower', 'half_volatility_benchmark_lower',
                                 'one_year_volatility_benchmark_lower', 'two_year_volatility_benchmark_lower',
                                 'three_year_volatility_benchmark_lower', 'this_month_volatility_benchmark_lower',
                                 'this_quarter_volatility_benchmark_lower', 'this_year_volatility_benchmark_lower',
                                 'establishment_volatility_benchmark_lower',
                                 'seven_day_volatility_benchmark_upper', 'month_volatility_benchmark_upper',
                                 'quarter_volatility_benchmark_upper', 'half_volatility_benchmark_upper',
                                 'one_year_volatility_benchmark_upper', 'two_year_volatility_benchmark_upper',
                                 'three_year_volatility_benchmark_upper', 'this_month_volatility_benchmark_upper',
                                 'this_quarter_volatility_benchmark_upper', 'this_year_volatility_benchmark_upper',
                                 'establishment_volatility_benchmark_upper']
    :param volatility_benchmark_middle_seven_day_basis: DataFrame, 基于业绩比较基准中枢的七日年化收益率计算的波动率，index是日期序列，columns包含了22列结果：
            ['seven_day_volatility_benchmark_middle', 'month_volatility_benchmark_middle',
             'quarter_volatility_benchmark_middle', 'half_volatility_benchmark_middle',
             'one_year_volatility_benchmark_middle', 'two_year_volatility_benchmark_middle',
             'three_year_volatility_benchmark_middle',  'this_month_volatility_benchmark_middle',
             'this_quarter_volatility_benchmark_middle', 'this_year_volatility_benchmark_middle',
             'establishment_volatility_benchmark_middle']
    :return: DataFrame, 最大回撤表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['volatility_benchmark_middle',
                    'volatility_below_benchmark_upper',
                    'volatility_below_benchmark_middle',
                    'volatility_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_month', 'this_quarter', 'this_year', 'establishment']
    add_columns_list = ['volatility_benchmark_middle', 'volatility_below_benchmark_upper',
                        'volatility_below_benchmark_middle', 'volatility_benchmark_middle_deviation']
    # 然后得到列名列表
    columns_list = [x + '_' + y for x in period_list for y in add_columns_list]
    # 如果波动率为空
    if volatility_seven_day_basis is None or volatility_seven_day_basis.empty:
        # 如果业绩比较基准数据为空，返回空结果
        if volatility_benchmark_seven_day_basis is None or volatility_benchmark_seven_day_basis.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果业绩比较基准数据不为空，则计算中枢并构造结果
        use_volatility_benchmark_seven_day_basis = volatility_benchmark_seven_day_basis.copy()
        if volatility_benchmark_middle_seven_day_basis is not None and \
                not volatility_benchmark_middle_seven_day_basis.empty:
            for period in period_list:
                use_volatility_benchmark_seven_day_basis[period + '_volatility_benchmark_middle'] = \
                    volatility_benchmark_middle_seven_day_basis[period + '_volatility_benchmark_middle']
        return Create_Product_Empty_Result(db_info=db_info,
                                           benchmark_data=use_volatility_benchmark_seven_day_basis,
                                           columns_list=columns_list, number=1)
    # 如果波动率不为空
    else:
        # 得到使用的波动率
        use_volatility_seven_day_basis = volatility_seven_day_basis.copy()
        # 如果使用的业绩比较基准波动率为空
        if volatility_benchmark_seven_day_basis is None or volatility_benchmark_seven_day_basis.empty:
            # 那么直接设置返回的空值结果
            use_volatility_benchmark_seven_day_basis = pd.DataFrame(
                columns=[x + '_volatility_benchmark_lower' for x in period_list]
                        + [x + '_volatility_benchmark_upper' for x in period_list]
                        + [x + '_volatility_benchmark_middle' for x in period_list])
        # 如果业绩比较基准波动率不为空
        else:
            # 那么需要添加相应的业绩比较基准中枢的情况
            # 先复制原有的业绩比较基准数据
            use_volatility_benchmark_seven_day_basis = volatility_benchmark_seven_day_basis.copy()
            # 开始按照时间循环
            # 业绩比较基准中枢可能为空（上游该指标为空），为空时跳过中枢列，避免空值下标报错
            if volatility_benchmark_middle_seven_day_basis is not None and \
                    not volatility_benchmark_middle_seven_day_basis.empty:
                for period in period_list:
                    # 得到相应的业绩比较基准中枢
                    use_volatility_benchmark_seven_day_basis[period + '_volatility_benchmark_middle'] = \
                        volatility_benchmark_middle_seven_day_basis[period + '_volatility_benchmark_middle']
        # 得到调整后的数据内容
        mid_result = Create_Table3(product_data=use_volatility_seven_day_basis,
                                   benchmark_data=use_volatility_benchmark_seven_day_basis,
                                   number=1)
        # 补充创建的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Downward_Volatility_Seven_Day_Basis_Table2(db_info: DataBase_Info_module.DataBaseInfo,
                                                      downward_volatility_seven_day_basis: pd.DataFrame,
                                                      downward_volatility_benchmark_seven_day_basis: pd.DataFrame,
                                                      downward_volatility_benchmark_middle_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    创建下行波动率表2，作为下行波动率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param downward_volatility_seven_day_basis: DataFrame, 下行波动率，index是日期序列，和daily_growth一致
                                    columns包含了11列结果：
                                    ['seven_day_downward_volatility', 'month_downward_volatility',
                                     'quarter_downward_volatility', 'half_downward_volatility',
                                     'one_year_downward_volatility', 'two_year_downward_volatility',
                                     'three_year_downward_volatility', 'this_month_downward_volatility',
                                     'this_quarter_downward_volatility', 'this_year_downward_volatility',
                                     'establishment_downward_volatility']
    :param downward_volatility_benchmark_seven_day_basis: DataFrame, 业绩比较基准的下行波动率
                                columns包含了22列结果：
                                ['seven_day_downward_volatility_benchmark_lower', 'month_downward_volatility_benchmark_lower',
                                 'quarter_downward_volatility_benchmark_lower', 'half_downward_volatility_benchmark_lower',
                                 'one_year_downward_volatility_benchmark_lower', 'two_year_downward_volatility_benchmark_lower',
                                 'three_year_downward_volatility_benchmark_lower', 'this_month_downward_volatility_benchmark_lower',
                                 'this_quarter_downward_volatility_benchmark_lower', 'this_year_downward_volatility_benchmark_lower',
                                 'establishment_downward_volatility_benchmark_lower',
                                 'seven_day_downward_volatility_benchmark_upper', 'month_downward_volatility_benchmark_upper',
                                 'quarter_downward_volatility_benchmark_upper', 'half_downward_volatility_benchmark_upper',
                                 'one_year_downward_volatility_benchmark_upper', 'two_year_downward_volatility_benchmark_upper',
                                 'three_year_downward_volatility_benchmark_upper', 'this_month_downward_volatility_benchmark_upper',
                                 'this_quarter_downward_volatility_benchmark_upper', 'this_year_downward_volatility_benchmark_upper',
                                 'establishment_downward_volatility_benchmark_upper']
    :param downward_volatility_benchmark_middle_seven_day_basis: DataFrame, 基于业绩比较基准中枢的七日年化收益率计算的下行波动率，index是日期序列，columns包含了22列结果：
            ['seven_day_downward_volatility_benchmark_middle', 'month_downward_volatility_benchmark_middle',
             'quarter_downward_volatility_benchmark_middle', 'half_downward_volatility_benchmark_middle',
             'one_year_downward_volatility_benchmark_middle', 'two_year_downward_volatility_benchmark_middle',
             'three_year_downward_volatility_benchmark_middle',  'this_month_downward_volatility_benchmark_middle',
             'this_quarter_downward_volatility_benchmark_middle', 'this_year_downward_volatility_benchmark_middle',
             'establishment_downward_volatility_benchmark_middle']
    :return: DataFrame, 最大回撤表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['downward_volatility_benchmark_middle',
                    'downward_volatility_below_benchmark_upper',
                    'downward_volatility_below_benchmark_middle',
                    'downward_volatility_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year',
                   'three_year', 'this_month', 'this_quarter', 'this_year', 'establishment']
    add_columns_list = ['downward_volatility_benchmark_middle', 'downward_volatility_below_benchmark_upper',
                        'downward_volatility_below_benchmark_middle', 'downward_volatility_benchmark_middle_deviation']
    # 然后得到列名列表
    columns_list = [x + '_' + y for x in period_list for y in add_columns_list]
    # 如果下行波动率为空
    if downward_volatility_seven_day_basis is None or downward_volatility_seven_day_basis.empty:
        # 如果业绩比较基准数据为空，返回空结果
        if downward_volatility_benchmark_seven_day_basis is None or downward_volatility_benchmark_seven_day_basis.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果业绩比较基准数据不为空，则计算中枢并构造结果
        use_downward_volatility_benchmark_seven_day_basis = downward_volatility_benchmark_seven_day_basis.copy()
        if downward_volatility_benchmark_middle_seven_day_basis is not None and \
                not downward_volatility_benchmark_middle_seven_day_basis.empty:
            for period in period_list:
                use_downward_volatility_benchmark_seven_day_basis[period + '_downward_volatility_benchmark_middle'] = \
                    downward_volatility_benchmark_middle_seven_day_basis[
                        period + '_downward_volatility_benchmark_middle']
        return Create_Product_Empty_Result(db_info=db_info,
                                           benchmark_data=use_downward_volatility_benchmark_seven_day_basis,
                                           columns_list=columns_list, number=1)
    # 如果下行波动率不为空
    else:
        # 得到使用的下行波动率
        use_downward_volatility_seven_day_basis = downward_volatility_seven_day_basis.copy()
        # 如果使用的业绩比较基准下行波动率为空
        if downward_volatility_benchmark_seven_day_basis is None or downward_volatility_benchmark_seven_day_basis.empty:
            # 那么直接设置返回的空值结果
            use_downward_volatility_benchmark_seven_day_basis = pd.DataFrame(
                columns=[x + '_downward_volatility_benchmark_lower' for x in period_list]
                        + [x + '_downward_volatility_benchmark_upper' for x in period_list]
                        + [x + '_downward_volatility_benchmark_middle' for x in period_list])
        # 如果业绩比较基准下行波动率不为空
        else:
            # 那么需要添加相应的业绩比较基准中枢的情况
            # 先复制原有的业绩比较基准数据
            use_downward_volatility_benchmark_seven_day_basis = downward_volatility_benchmark_seven_day_basis.copy()
            # 开始按照时间循环
            # 业绩比较基准中枢可能为空（上游该指标为空），为空时跳过中枢列，避免空值下标报错
            if downward_volatility_benchmark_middle_seven_day_basis is not None and \
                    not downward_volatility_benchmark_middle_seven_day_basis.empty:
                for period in period_list:
                    # 得到相应的业绩比较基准中枢
                    use_downward_volatility_benchmark_seven_day_basis[period + '_downward_volatility_benchmark_middle'] = \
                        downward_volatility_benchmark_middle_seven_day_basis[
                            period + '_downward_volatility_benchmark_middle']
        # 得到调整后的数据内容
        mid_result = Create_Table3(product_data=use_downward_volatility_seven_day_basis,
                                   benchmark_data=use_downward_volatility_benchmark_seven_day_basis,
                                   number=1)
        # 补充创建的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Before_Fixed_Fee_Annualized_Daily_Return_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                                          daily_sum_fixed_fee: pd.Series,
                                                          daily_growth: pd.Series,
                                                          daily_growth_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    创建每日固定费前年化收益率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param daily_sum_fixed_fee: Series, 每日固定费用，name是daily_sum_fixed_fee
    :param daily_growth: Series, 每日增长率，name是daily_growth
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
    :return: DataFrame, 每日年化收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['before_fixed_fee_annualized_simple_daily_return',
                    'annualized_simple_daily_return_benchmark_lower',
                    'annualized_simple_daily_return_benchmark_upper',
                    'annualized_simple_daily_return_benchmark_middle',
                    'annualized_simple_daily_return_below_benchmark_lower',
                    'annualized_simple_daily_return_below_benchmark_upper',
                    'annualized_simple_daily_return_below_benchmark_middle',
                    'annualized_simple_daily_return_benchmark_lower_deviation',
                    'annualized_simple_daily_return_benchmark_upper_deviation',
                    'annualized_simple_daily_return_benchmark_middle_deviation',
                    'before_fixed_fee_annualized_compound_daily_return',
                    'annualized_compound_daily_return_benchmark_lower',
                    'annualized_compound_daily_return_benchmark_upper',
                    'annualized_compound_daily_return_benchmark_middle',
                    'annualized_compound_daily_return_below_benchmark_lower',
                    'annualized_compound_daily_return_below_benchmark_upper',
                    'annualized_compound_daily_return_below_benchmark_middle',
                    'annualized_compound_daily_return_benchmark_lower_deviation',
                    'annualized_compound_daily_return_benchmark_upper_deviation',
                    'annualized_compound_daily_return_benchmark_middle_deviation',]
            分别对应的是按照年化单利和复利计算的固定费前收益率，并且和业绩比较基准下限、上限、中枢对比。
    """
    # 初始化字段列表
    columns_list = ['product_id', 'calculate_date',
                    'before_fixed_fee_annualized_simple_daily_return',
                    'annualized_simple_daily_return_benchmark_lower',
                    'annualized_simple_daily_return_benchmark_upper',
                    'annualized_simple_daily_return_benchmark_middle',
                    'annualized_simple_daily_return_below_benchmark_lower',
                    'annualized_simple_daily_return_below_benchmark_upper',
                    'annualized_simple_daily_return_below_benchmark_middle',
                    'annualized_simple_daily_return_benchmark_lower_deviation',
                    'annualized_simple_daily_return_benchmark_upper_deviation',
                    'annualized_simple_daily_return_benchmark_middle_deviation',
                    'before_fixed_fee_annualized_compound_daily_return',
                    'annualized_compound_daily_return_benchmark_lower',
                    'annualized_compound_daily_return_benchmark_upper',
                    'annualized_compound_daily_return_benchmark_middle',
                    'annualized_compound_daily_return_below_benchmark_lower',
                    'annualized_compound_daily_return_below_benchmark_upper',
                    'annualized_compound_daily_return_below_benchmark_middle',
                    'annualized_compound_daily_return_benchmark_lower_deviation',
                    'annualized_compound_daily_return_benchmark_upper_deviation',
                    'annualized_compound_daily_return_benchmark_middle_deviation',
                    'valid', 'create_time', 'update_time']
    # 如果每日增长率为空
    if daily_growth is None or daily_growth.empty or daily_sum_fixed_fee is None or daily_sum_fixed_fee.empty:
        # 如果业绩比较基准每日增长率为空
        if daily_growth_benchmark is None or daily_growth_benchmark.empty:
            return mydb_module.Return_Empty_Result(columns_list=columns_list)
        # 如果不为空，构造年化的业绩比较基准数据
        else:
            annualized_simple_return_benchmark = daily_growth_benchmark[['daily_growth_benchmark_lower',
                                                                         'daily_growth_benchmark_upper']] * 365
            annualized_compound_return_benchmark = (1 + daily_growth_benchmark[['daily_growth_benchmark_lower',
                                                                                'daily_growth_benchmark_upper']]) ** 365 - 1
            # 调整列名
            annualized_simple_return_benchmark.columns = ['annualized_simple_daily_return_benchmark_lower',
                                                          'annualized_simple_daily_return_benchmark_upper']
            annualized_compound_return_benchmark.columns = ['annualized_compound_daily_return_benchmark_lower',
                                                            'annualized_compound_daily_return_benchmark_upper']
            # 新建一列作为业绩比较基准的中枢
            annualized_simple_return_benchmark['annualized_simple_daily_return_benchmark_middle'] = \
                (annualized_simple_return_benchmark['annualized_simple_daily_return_benchmark_lower']
                 + annualized_simple_return_benchmark['annualized_simple_daily_return_benchmark_upper']) / 2
            annualized_compound_return_benchmark['annualized_compound_daily_return_benchmark_middle'] = \
                (annualized_compound_return_benchmark['annualized_compound_daily_return_benchmark_lower']
                 + annualized_compound_return_benchmark['annualized_compound_daily_return_benchmark_upper']) / 2
            use_annualized_daily_return_benchmark = pd.concat([annualized_simple_return_benchmark,
                                                               annualized_compound_return_benchmark], axis=1)
            return Create_Product_Empty_Result(db_info=db_info,
                                               benchmark_data=use_annualized_daily_return_benchmark,
                                               columns_list=columns_list, number=100)
    # 如果每日增长率不为空
    else:
        # 每日固定费前年化收益率，年化结果=乘以365
        before_fixed_fee_annualized_simple_daily_return = (daily_sum_fixed_fee.astype('float') + daily_growth.astype(
            'float')) * 365
        before_fixed_fee_annualized_compound_daily_return = (1 + daily_sum_fixed_fee.astype(
            'float') + daily_growth.astype('float')) ** 365 - 1
        # 拼接结果
        use_annualized_daily_return = pd.concat([before_fixed_fee_annualized_simple_daily_return,
                                                 before_fixed_fee_annualized_compound_daily_return], axis=1)
        # 修改列名
        use_annualized_daily_return.columns = ['annualized_simple_daily_return', 'annualized_compound_daily_return']
        # 如果业绩比较基准每日增长率为空
        if daily_growth_benchmark is None or daily_growth_benchmark.empty:
            # 设置业绩比较基准列名列表
            use_annualized_daily_return_benchmark_column = ['annualized_simple_daily_return_benchmark_lower',
                                                            'annualized_simple_daily_return_benchmark_upper',
                                                            'annualized_simple_daily_return_benchmark_middle',
                                                            'annualized_compound_daily_return_benchmark_lower',
                                                            'annualized_compound_daily_return_benchmark_upper',
                                                            'annualized_compound_daily_return_benchmark_middle']
            # 设置空的业绩比较基准数据
            use_annualized_daily_return_benchmark = mydb_module.Return_Empty_Result(
                columns_list=use_annualized_daily_return_benchmark_column)
        # 如果有业绩比较基准数据
        else:
            # 直接复制业绩比较基准结果，年化结果=乘以365
            annualized_simple_return_benchmark = daily_growth_benchmark[['daily_growth_benchmark_lower',
                                                                         'daily_growth_benchmark_upper']] * 365
            annualized_compound_return_benchmark = (1 + daily_growth_benchmark[['daily_growth_benchmark_lower',
                                                                                'daily_growth_benchmark_upper']]) ** 365 - 1
            # 调整列名
            annualized_simple_return_benchmark.columns = ['annualized_simple_daily_return_benchmark_lower',
                                                          'annualized_simple_daily_return_benchmark_upper']
            annualized_compound_return_benchmark.columns = ['annualized_compound_daily_return_benchmark_lower',
                                                            'annualized_compound_daily_return_benchmark_upper']
            # 新建一列作为业绩比较基准的中枢
            annualized_simple_return_benchmark['annualized_simple_daily_return_benchmark_middle'] = \
                (annualized_simple_return_benchmark['annualized_simple_daily_return_benchmark_lower']
                 + annualized_simple_return_benchmark['annualized_simple_daily_return_benchmark_upper']) / 2
            annualized_compound_return_benchmark['annualized_compound_daily_return_benchmark_middle'] = \
                (annualized_compound_return_benchmark['annualized_compound_daily_return_benchmark_lower']
                 + annualized_compound_return_benchmark['annualized_compound_daily_return_benchmark_upper']) / 2
            # 拼接结果
            use_annualized_daily_return_benchmark = pd.concat([annualized_simple_return_benchmark,
                                                               annualized_compound_return_benchmark], axis=1)
        # 得到对应的数据内容
        mid_result = Create_Table2(product_data=use_annualized_daily_return,
                                   benchmark_data=use_annualized_daily_return_benchmark, number=100)
        # 调整列名
        mid_result.rename(columns={'annualized_simple_daily_return': 'before_fixed_fee_annualized_simple_daily_return',
                                   'annualized_compound_daily_return': 'before_fixed_fee_annualized_compound_daily_return'},
                          inplace=True)
        # 补充常见的列
        result = Add_Common_Columns(product_id=db_info.product_id, use_data=mid_result)
        return result


def Create_Overcome_Benchmark_Ratio_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                          overcome_benchmark_ratio: pd.DataFrame) -> pd.DataFrame:
    """
    创建业绩比较基准胜率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param overcome_benchmark_ratio: DataFrame, index是日期序列，和daily_growth一致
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
    :return: DataFrame, 产品战胜业绩比较基准下限、上限和中枢的比率，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            分别对应的是表1：近7日，近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day_overcome_benchmark_lower_ratio', 'seven_day_overcome_benchmark_upper_ratio',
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
    # 如果胜率为空
    if overcome_benchmark_ratio is None or overcome_benchmark_ratio.empty:
        return Add_Common_Columns(product_id=db_info.product_id, use_data=pd.DataFrame(columns=period_list[:12])), \
            Add_Common_Columns(product_id=db_info.product_id, use_data=pd.DataFrame(columns=period_list[12:21])), \
            Add_Common_Columns(product_id=db_info.product_id, use_data=pd.DataFrame(columns=period_list[21:]))
    # 如果胜率不为空
    else:
        # 补充常见的列
        result1 = Add_Common_Columns(product_id=db_info.product_id, use_data=overcome_benchmark_ratio.iloc[:, :12])
        result2 = Add_Common_Columns(product_id=db_info.product_id, use_data=overcome_benchmark_ratio.iloc[:, 12:21])
        result3 = Add_Common_Columns(product_id=db_info.product_id, use_data=overcome_benchmark_ratio.iloc[:, 21:])
        return result1, result2, result3


def Create_Open_Period_Overcome_Benchmark_Ratio_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                                      open_period_overcome_benchmark_ratio: pd.DataFrame) -> pd.DataFrame:
    """
    创建投资周期业绩比较基准胜率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param open_period_overcome_benchmark_ratio: pd.DataFrame, 胜率数据，包含以下列：
            'period_start_date', 'period_end_date',
            'period_overcome_benchmark_lower_ratio',
            'period_overcome_benchmark_upper_ratio',
            'period_overcome_benchmark_middle_ratio'
    :return: DataFrame, 产品战胜业绩比较基准下限、上限和中枢的比率，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
    """
    # 初始化期限列表
    period_list = ['period_start_date', 'period_end_date',
                   'period_overcome_benchmark_lower_ratio',
                   'period_overcome_benchmark_upper_ratio',
                   'period_overcome_benchmark_middle_ratio']
    # 如果胜率为空
    if open_period_overcome_benchmark_ratio is None or open_period_overcome_benchmark_ratio.empty:
        return Add_Common_Columns_Open_Period(product_id=db_info.product_id, use_data=pd.DataFrame(columns=period_list))
    # 如果胜率不为空
    else:
        # 补充常见的列
        result = Add_Common_Columns_Open_Period(product_id=db_info.product_id,
                                                use_data=open_period_overcome_benchmark_ratio)
        return result


def Create_Net_Value_Under_One_Ratio_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                           net_value_under_one_ratio: pd.DataFrame) -> pd.DataFrame:
    """
    创建破净率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param net_value_under_one_ratio: DataFrame, index是日期序列，和daily_growth一致
            columns包含了11列结果：
            ['seven_day_net_value_under_one_ratio', 'month_net_value_under_one_ratio',
             'quarter_net_value_under_one_ratio',  'half_net_value_under_one_ratio',
             'one_year_net_value_under_one_ratio', 'two_year_net_value_under_one_ratio',
             'three_year_net_value_under_one_ratio', 'this_month_net_value_under_one_ratio',
             'this_quarter_net_value_under_one_ratio', 'this_year_net_value_under_one_ratio',
             'establishment_net_value_under_one_ratio', 'seven_day_accumulated_net_value_under_one_ratio',
             'month_accumulated_net_value_under_one_ratio', 'quarter_accumulated_net_value_under_one_ratio',
             'half_accumulated_net_value_under_one_ratio', 'one_year_accumulated_net_value_under_one_ratio',
             'two_year_accumulated_net_value_under_one_ratio', 'three_year_accumulated_net_value_under_one_ratio',
             'this_month_accumulated_net_value_under_one_ratio', 'this_quarter_accumulated_net_value_under_one_ratio',
             'this_year_accumulated_net_value_under_one_ratio', 'establishment_accumulated_net_value_under_one_ratio',]
    :return: DataFrame, 产品破净率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            分别对应的是表1：近7日，近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本月以来、本季以来、今年以来、成立以来。
    """
    # 初始化期限列表
    period_list = ['seven_day_net_value_under_one_ratio', 'seven_day_accumulated_net_value_under_one_ratio',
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
    # 如果胜率为空
    if net_value_under_one_ratio is None or net_value_under_one_ratio.empty:
        return mydb_module.Return_Empty_Result(columns_list=period_list[:8]), \
            mydb_module.Return_Empty_Result(columns_list=period_list[8:14]), \
            mydb_module.Return_Empty_Result(columns_list=period_list[14:])
    # 如果胜率不为空
    else:
        # 补充常见的列
        result1 = Add_Common_Columns(product_id=db_info.product_id, use_data=net_value_under_one_ratio.iloc[:, :8])
        result2 = Add_Common_Columns(product_id=db_info.product_id, use_data=net_value_under_one_ratio.iloc[:, 8:14])
        result3 = Add_Common_Columns(product_id=db_info.product_id, use_data=net_value_under_one_ratio.iloc[:, 14:])
    return result1, result2, result3


def Create_Open_Period_Net_Value_Under_One_Ratio_Table(db_info: DataBase_Info_module.DataBaseInfo,
                                                       open_period_net_value_under_one_ratio: pd.DataFrame) -> pd.DataFrame:
    """
    创建投资周期业绩的破净率表
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param open_period_net_value_under_one_ratio: pd.DataFrame, 破净率数据，包含以下列：
            'period_start_date', 'period_end_date',
            'period_net_value_under_one_ratio',
            'period_accumulated_net_value_under_one_ratio'
    :return: DataFrame, 产品破净率，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
    """
    # 初始化期限列表
    period_list = ['period_start_date', 'period_end_date',
                   'period_net_value_under_one_ratio',
                   'period_accumulated_net_value_under_one_ratio']
    # 如果胜率为空
    if open_period_net_value_under_one_ratio is None or open_period_net_value_under_one_ratio.empty:
        return Add_Common_Columns_Open_Period(product_id=db_info.product_id, use_data=pd.DataFrame(columns=period_list))
    # 如果胜率不为空
    else:
        # 补充常见的列
        result = Add_Common_Columns_Open_Period(product_id=db_info.product_id,
                                                use_data=open_period_net_value_under_one_ratio)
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
    # 错误信息列表, [{'product_id': product_id, '报错位置': 'combined_net_value', '报错内容': str(e)}]
    error_list = []
    # 初始化使用文字
    use_text = ''
    # 设置开始时间
    starttime0 = datetime.datetime.now()
    # 设置操作时间的中文格式
    starttime0_date = starttime0.strftime('%Y年%m月%d日')
    starttime0_time = starttime0.strftime('%H时%M分%S秒')
    # 初始化结果
    # 是否已经保存表架构
    save_table_schema = False
    # 初始化表架构的表
    table_schema = pd.DataFrame(columns=['表名', '字段名'])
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
        db_info = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            DataBase_Info_module.DataBaseInfo)(product_id=product_id)
        # 第二步，获取合并后的净值数据
        use_text = 'combined_net_value'
        combined_net_value = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Combined_Net_Value_module.Get_Combined_Value)(db_info=db_info)
        # 第三步，计算每日增长率
        use_text = 'interpolate_net_value\ndaily_growth'
        interpolate_net_value, daily_growth = mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=2)(
            Interpolate_Net_Value_Daily_Growth_module.Calculate_Interpolate_Net_Value_Daily_Growth)(
            db_info=db_info, combined_net_value=combined_net_value)
        # 第四步，计算业绩比较基准的每日增长率
        use_text = 'daily_growth_benchmark'
        daily_growth_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=2)(
            Daily_Growth_Benchmark_module.Calculate_Daily_Growth_Benchmark)(db_info=db_info)
        # 第五步，计算每日增长率表
        use_text = 'daily_growth_table'
        daily_growth_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Daily_Growth_Table)(
            db_info=db_info, daily_growth=daily_growth, daily_growth_benchmark=daily_growth_benchmark)
        # 第六步，计算累计净值与单位净值的比率
        use_text = 'accumulated_net_ratio'
        accumulated_net_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Net_Ratio_module.Calculate_Accumulate_Net_Ratio)(
            db_info=db_info, interpolate_net_value=interpolate_net_value)
        # 第七步，计算累计收益率
        use_text = 'accumulated_return'
        accumulated_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Return_module.Calculate_Accumulated_Return)(
            daily_growth=daily_growth, accumulated_net_ratio=accumulated_net_ratio)
        # 第八步，计算业绩比较基准的累计收益率
        use_text = 'accumulated_return_benchmark'
        accumulated_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Return_Benchmark_module.Calculate_Accumulated_Return_Benchmark)(
            daily_growth_benchmark=daily_growth_benchmark)
        # 第九步，计算累计收益率表
        use_text = 'accumulated_return_table'
        accumulated_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Accumulated_Return_Table)(
            db_info=db_info, accumulated_return=accumulated_return,
            accumulated_return_benchmark=accumulated_return_benchmark)
        # 第十步，计算业绩比较基准插值净值数据
        use_text = 'interpolate_net_value_benchmark'
        interpolate_net_value_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Interpolate_Net_Value_Benchmark_module.Calculate_Interpolate_Net_Value_Benchmark)(
            accumulated_return_benchmark=accumulated_return_benchmark)
        # 第十一步，计算净值插值表
        use_text = 'interpolate_net_value_table'
        interpolate_net_value_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Interpolate_Net_Value_Table)(
            db_info=db_info, interpolate_net_value=interpolate_net_value,
            interpolate_net_value_benchmark=interpolate_net_value_benchmark)
        # 第十二步，计算年化单利收益率
        use_text = 'annualized_simple_return'
        annualized_simple_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Annualized_Simple_Return_module.Calculate_Annualized_Simple_Return)(
            accumulated_return=accumulated_return)
        # 第十三步，计算业绩比较基准年化单利收益率
        use_text = 'annualized_simple_return_benchmark'
        annualized_simple_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Annualized_Simple_Return_Benchmark_module.Calculate_Annualized_Simple_Return_Benchmark)(
            db_info=db_info, accumulated_return_benchmark=accumulated_return_benchmark)
        # 第十四步，计算年化单利收益率表
        use_text = 'annualized_simple_return_table'
        annualized_simple_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Annualized_Simple_Return_Table)(
            db_info=db_info, annualized_simple_return=annualized_simple_return,
            annualized_simple_return_benchmark=annualized_simple_return_benchmark)
        # 第十五步，计算年化复利收益率
        use_text = 'annualized_compound_return'
        annualized_compound_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Annualized_Compound_Return_module.Calculate_Annualized_Compound_Return)(
            accumulated_return=accumulated_return)
        # 第十六步，计算业绩比较基准年化复利收益率
        use_text = 'annualized_compound_return_benchmark'
        annualized_compound_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Annualized_Compound_Return_Benchmark_module.Calculate_Annualized_Compound_Return_Benchmark)(
            db_info=db_info, accumulated_return_benchmark=accumulated_return_benchmark,
            daily_growth_benchmark=daily_growth_benchmark)
        # 第十七步，计算年化复利收益率表
        use_text = 'annualized_compound_return_table'
        annualized_compound_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Annualized_Compound_Return_Table)(
            db_info=db_info, annualized_compound_return=annualized_compound_return,
            annualized_compound_return_benchmark=annualized_compound_return_benchmark)
        # 第十八步，计算每日年化收益率表
        use_text = 'annualized_daily_return_table'
        annualized_daily_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Annualized_Daily_Return_Table)(
            db_info=db_info, daily_growth=daily_growth, daily_growth_benchmark=daily_growth_benchmark)
        # 第十九步，计算最大回撤
        use_text = 'max_drawdown'
        max_drawdown = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Max_Drawdown_module.Calculate_Max_Drawdown)(
            db_info=db_info, combined_net_value=combined_net_value, interpolate_net_value=interpolate_net_value)
        # 第二十步，计算最大回撤时间表
        use_text = 'max_drawdown_time_table'
        max_drawdown_time_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Max_Drawdown_Time_Table)(db_info=db_info, max_drawdown=max_drawdown)
        # 第二十一步，计算业绩比较基准最大回撤表
        use_text = 'max_drawdown_benchmark'
        max_drawdown_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Max_Drawdown_Benchmark_module.Calculate_Max_Drawdown_Benchmark)(
            db_info=db_info, interpolate_value_benchmark=interpolate_net_value_benchmark)
        # 第二十二步，计算最大回撤表
        use_text = 'max_drawdown_table'
        max_drawdown_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Max_Drawdown_Table)(
            db_info=db_info, max_drawdown=max_drawdown, max_drawdown_benchmark=max_drawdown_benchmark)
        # 第二十三步，计算波动率
        use_text = 'volatility_seven_day_basis'
        volatility_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Volatility_Seven_Day_Basis_module.Calculate_Volatility_Seven_Day_Basis)(
            db_info=db_info, annualized_simple_return=annualized_simple_return,
            annualized_compound_return=annualized_compound_return)
        # 第二十四步，计算业绩比较基准的波动率
        use_text = 'volatility_benchmark_seven_day_basis'
        volatility_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Volatility_Benchmark_Seven_Day_Basis_module.Calculate_Volatility_Benchmark_Seven_Day_Basis)(
            db_info=db_info, annualized_simple_return_benchmark=annualized_simple_return_benchmark)
        # 第二十五步，计算波动率表
        use_text = 'volatility_seven_day_basis_table'
        volatility_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Volatility_Seven_Day_Basis_Table)(
            db_info=db_info, volatility_seven_day_basis=volatility_seven_day_basis,
            volatility_benchmark_seven_day_basis=volatility_benchmark_seven_day_basis)
        # 第二十六步，计算7日年化收益率的超额收益率
        use_text = 'seven_day_annualized_excess_return'
        seven_day_annualized_excess_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Excess_Return_Seven_Day_basis)(
            db_info=db_info, annualized_simple_return=annualized_simple_return,
            annualized_compound_return=annualized_compound_return)
        # 第二十七步，计算下行波动率
        use_text = 'downward_volatility_seven_day_basis'
        downward_volatility_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Downward_Volatility_Seven_Day_Basis_module.Calculate_Downward_Volatility_Seven_Day_Basis)(
            db_info=db_info, seven_day_annualized_excess_return=seven_day_annualized_excess_return)
        # 第二十八步，计算业绩比较基准的7日年化收益率的超额收益率
        use_text = 'seven_day_annualized_simple_excess_return_benchmark'
        seven_day_annualized_simple_excess_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_Benchmark_module.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Benchmark)(
            db_info=db_info, annualized_simple_return_benchmark=annualized_simple_return_benchmark)
        # 第二十九步，计算业绩比较基准的下行波动率
        use_text = 'downward_volatility_benchmark_seven_day_basis'
        downward_volatility_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Downward_Volatility_Benchmark_Seven_Day_Basis_module.Calculate_Downward_Volatility_Benchmark_Seven_Day_Basis)(
            db_info=db_info,
            seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark)
        # 第三十步，计算下行波动率表
        use_text = 'downward_volatility_seven_day_basis_table'
        downward_volatility_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Downward_Volatility_Seven_Day_Basis_Table)(
            db_info=db_info, downward_volatility_seven_day_basis=downward_volatility_seven_day_basis,
            downward_volatility_benchmark_seven_day_basis=downward_volatility_benchmark_seven_day_basis)
        # 第三十一步，计算偏度
        use_text = 'skewness_seven_day_basis'
        skewness_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Skewness_Seven_Day_Basis_module.Calculate_Skewness_Seven_Day_Basis)(
            db_info=db_info, annualized_simple_return=annualized_simple_return,
            annualized_compound_return=annualized_compound_return)
        # 第三十二步，计算业绩比较基准的偏度表
        use_text = 'skewness_benchmark_seven_day_basis'
        skewness_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Skewness_Benchmark_Seven_Day_Basis_module.Calculate_Skewness_Benchmark_Seven_Day_Basis)(
            db_info=db_info, annualized_simple_return_benchmark=annualized_simple_return_benchmark)
        # 第三十三步，计算偏度表
        use_text = 'skewness_seven_day_basis_table1-3'
        skewness_seven_day_basis_table1, skewness_seven_day_basis_table2, skewness_seven_day_basis_table3 = mydb_module.Try_Except2(
            use_dict=use_dict, text=use_text, num=3)(
            Create_Skewness_Seven_Day_Basis_Table)(
            db_info=db_info, skewness_seven_day_basis=skewness_seven_day_basis,
            skewness_benchmark_seven_day_basis=skewness_benchmark_seven_day_basis)
        # 第三十四步，计算峰度
        use_text = 'kurtosis_seven_day_basis'
        kurtosis_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Kurtosis_Seven_Day_Basis_module.Calculate_Kurtosis_Seven_Day_Basis)(
            db_info=db_info, annualized_simple_return=annualized_simple_return,
            annualized_compound_return=annualized_compound_return)
        # 第三十五步，计算业绩比较基准的峰度表
        use_text = 'kurtosis_benchmark_seven_day_basis'
        kurtosis_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Kurtosis_Benchmark_Seven_Day_Basis_module.Calculate_Kurtosis_Benchmark_Seven_Day_Basis)(
            db_info=db_info, annualized_simple_return_benchmark=annualized_simple_return_benchmark)
        # 第三十六步，计算峰度表
        use_text = 'kurtosis_seven_day_basis_table1-3'
        kurtosis_seven_day_basis_table1, kurtosis_seven_day_basis_table2, kurtosis_seven_day_basis_table3 = mydb_module.Try_Except2(
            use_dict=use_dict, text=use_text, num=3)(
            Create_Kurtosis_Seven_Day_Basis_Table)(
            db_info=db_info, kurtosis_seven_day_basis=kurtosis_seven_day_basis,
            kurtosis_benchmark_seven_day_basis=kurtosis_benchmark_seven_day_basis)
        # 第三十七步，计算7日年化收益率不同统计周期的均值
        use_text = 'annualized_mean_excess_return'
        annualized_mean_excess_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Annualized_Mean_Excess_Return)(
            db_info=db_info, seven_day_annualized_excess_return=seven_day_annualized_excess_return)
        # 第三十八步，计算夏普比率
        use_text = 'sharpe_seven_day_basis'
        sharpe_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Sharpe_Seven_Day_Basis_module.Calculate_Sharpe_Seven_Day_Basis)(
            annualized_mean_excess_return=annualized_mean_excess_return,
            volatility_seven_day_basis=volatility_seven_day_basis)
        # 第三十九步，计算业绩比较基准的7日年化收益率不同统计周期的均值
        use_text = 'annualized_simple_mean_excess_return_benchmark'
        annualized_simple_mean_excess_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_Benchmark_module.Calculate_Annualized_Simple_Mean_Excess_Return_Benchmark)(
            db_info=db_info,
            seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark)
        # 第四十步，计算业绩比较基准的7日年化收益率的夏普比率
        use_text = 'sharpe_benchmark_seven_day_basis'
        sharpe_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Sharpe_Benchmark_Seven_Day_Basis_module.Calculate_Sharpe_Benchmark_Seven_Day_Basis)(
            annualized_simple_mean_excess_return_benchmark=annualized_simple_mean_excess_return_benchmark,
            volatility_benchmark_seven_day_basis=volatility_benchmark_seven_day_basis)
        # 第四十一步，计算夏普比率表
        use_text = 'sharpe_seven_day_basis_table'
        sharpe_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Sharpe_Seven_Day_Basis_Table)(
            db_info=db_info, sharpe_seven_day_basis=sharpe_seven_day_basis,
            sharpe_benchmark_seven_day_basis=sharpe_benchmark_seven_day_basis)
        # 第四十二步，计算索提诺比率
        use_text = 'sortino_seven_day_basis'
        sortino_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Sortino_Seven_Day_Basis_module.Calculate_Sortino_Seven_Day_Basis)(
            annualized_mean_excess_return=annualized_mean_excess_return,
            downward_volatility_seven_day_basis=downward_volatility_seven_day_basis)
        # 第四十三步，计算业绩比较基准的索提诺比率
        use_text = 'sortino_benchmark_seven_day_basis'
        sortino_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Sortino_Benchmark_Seven_Day_Basis_module.Calculate_Sortino_Benchmark_Seven_Day_Basis)(
            annualized_simple_mean_excess_return_benchmark=annualized_simple_mean_excess_return_benchmark,
            downward_volatility_benchmark_seven_day_basis=downward_volatility_benchmark_seven_day_basis)
        # 第四十四步，计算索提诺比率表
        use_text = 'sortino_seven_day_basis_table'
        sortino_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Sortino_Seven_Day_Basis_Table)(
            db_info=db_info, sortino_seven_day_basis=sortino_seven_day_basis,
            sortino_benchmark_seven_day_basis=sortino_benchmark_seven_day_basis)
        # 第四十五步，计算卡玛比率
        use_text = 'calmar_seven_day_basis'
        calmar_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calmar_Seven_Day_Basis_module.Calculate_Calmar_Seven_Day_Basis)(
            db_info=db_info, annualized_simple_return=annualized_simple_return,
            annualized_compound_return=annualized_compound_return, max_drawdown=max_drawdown)
        # 第四十六步，计算业绩比较基准的卡玛比率
        use_text = 'calmar_benchmark_seven_day_basis'
        calmar_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calmar_Benchmark_Seven_Day_Basis_module.Calculate_Calmar_Benchmark_Seven_Day_Basis)(
            db_info=db_info, annualized_simple_return_benchmark=annualized_simple_return_benchmark,
            max_drawdown_benchmark=max_drawdown_benchmark)
        # 第四十七步，计算卡玛比率表
        use_text = 'calmar_seven_day_basis_table1-3'
        calmar_seven_day_basis_table1, calmar_seven_day_basis_table2, calmar_seven_day_basis_table3 = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(
                Create_Calmar_Seven_Day_Basis_Table)(
                db_info=db_info, calmar_seven_day_basis=calmar_seven_day_basis,
                calmar_benchmark_seven_day_basis=calmar_benchmark_seven_day_basis)
        # 第四十八步，计算每日固定费率
        use_text = 'daily_sum_fixed_fee'
        daily_sum_fixed_fee = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Before_Fixed_Fee_Accumulated_Return_module.Calculate_Daily_Sum_Fixed_Fee)(
            db_info=db_info, accumulated_return=accumulated_return)
        # 第四十九步，计算固定费前累计收益率
        use_text = 'before_fixed_fee_accumulated_return'
        before_fixed_fee_accumulated_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Before_Fixed_Fee_Accumulated_Return_module.Calculate_Before_Fixed_Fee_Accumulated_Return)(
            db_info=db_info, accumulated_return=accumulated_return, daily_sum_fixed_fee=daily_sum_fixed_fee)
        # 第五十步，计算费前累计收益率表
        use_text = 'before_fixed_fee_accumulated_return_table'
        before_fixed_fee_accumulated_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Before_Fixed_Fee_Accumulated_Return_Table)(
            db_info=db_info, before_fixed_fee_accumulated_return=before_fixed_fee_accumulated_return,
            accumulated_return_benchmark=accumulated_return_benchmark)
        # 第五十一步，计算费前年化单利收益率
        use_text = 'before_fixed_fee_annualized_simple_return'
        before_fixed_fee_annualized_simple_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Before_Fixed_Fee_Annualized_Simple_Return_module.Calculate_Before_Fixed_Fee_Annualized_Simple_Return)(
            before_fixed_fee_accumulated_return=before_fixed_fee_accumulated_return)
        # 第五十二步，计算费前年化单利收益率表
        use_text = 'before_fixed_fee_annualized_simple_return_table'
        before_fixed_fee_annualized_simple_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Before_Fixed_Fee_Annualized_Simple_Return_Table)(
            db_info=db_info, before_fixed_fee_annualized_simple_return=before_fixed_fee_annualized_simple_return,
            annualized_simple_return_benchmark=annualized_simple_return_benchmark)
        # 第五十三步，计算费前年化复利收益率
        use_text = 'before_fixed_fee_annualized_compound_return'
        before_fixed_fee_annualized_compound_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Before_Fixed_Fee_Annualized_Compound_Return_module.Calculate_Before_Fixed_Fee_Annualized_Compound_Return)(
            before_fixed_fee_accumulated_return=before_fixed_fee_accumulated_return)
        # 第五十四步，计算费前年化复利收益率表
        use_text = 'before_fixed_fee_annualized_compound_return_table'
        before_fixed_fee_annualized_compound_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Before_Fixed_Fee_Annualized_Compound_Return_Table)(
            db_info=db_info, before_fixed_fee_annualized_compound_return=before_fixed_fee_annualized_compound_return,
            annualized_compound_return_benchmark=annualized_compound_return_benchmark)
        # 第五十五步，计算7日年化收益率的市场超额收益率
        use_text = 'seven_day_annualized_simple_excess_return_market'
        seven_day_annualized_simple_excess_return_market = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market)(
            db_info=db_info)
        # 第五十六步，计算7日年化收益率的超额收益率表
        use_text = 'excess_return_seven_day_basis_table'
        excess_return_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Excess_Return_Seven_Day_Basis_Table)(
            db_info=db_info, annualized_simple_return=annualized_simple_return,
            annualized_simple_return_benchmark=annualized_simple_return_benchmark,
            seven_day_annualized_excess_return=seven_day_annualized_excess_return,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market,
            seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark)
        # 第五十七步，计算Beta指标
        use_text = 'beta_seven_day_basis'
        beta_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Beta_Seven_Day_Basis_module.Calculate_Beta_Seven_Day_Basis)(
            seven_day_annualized_excess_return=seven_day_annualized_excess_return,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 第五十八步，计算业绩比计较基准的Beta指标
        use_text = 'beta_benchmark_seven_day_basis'
        beta_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Beta_Benchmark_Seven_Day_Basis_module.Calculate_Beta_Benchmark_Seven_Day_Basis)(
            db_info=db_info,
            seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 第五十九步，计算Beta指标表
        use_text = 'beta_seven_day_basis_table1-3'
        beta_seven_day_basis_table1, beta_seven_day_basis_table2, beta_seven_day_basis_table3 = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(Create_Beta_Seven_Day_Basis_Table)(
                db_info=db_info, beta_seven_day_basis=beta_seven_day_basis,
                beta_benchmark_seven_day_basis=beta_benchmark_seven_day_basis)
        # 第六十步，计算市场超额收益率的均值
        use_text = 'annualized_simple_mean_excess_return_market'
        annualized_simple_mean_excess_return_market = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Annualized_Mean_Excess_Return)(
            db_info=db_info, seven_day_annualized_excess_return=seven_day_annualized_simple_excess_return_market)
        # 第六十一步，计算Jensen Alpha
        use_text = 'jensen_seven_day_basis'
        jensen_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Jensen_Seven_Day_Basis_module.Calculate_Jensen_Seven_Day_Basis)(
            db_info=db_info, beta_seven_day_basis=beta_seven_day_basis,
            annualized_mean_excess_return=annualized_mean_excess_return,
            annualized_simple_mean_excess_return_market=annualized_simple_mean_excess_return_market)
        # 第六十二步，计算业绩比较基准的Jensen Alpha
        use_text = 'jensen_benchmark_seven_day_basis'
        jensen_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Jensen_Benchmark_Seven_Day_Basis_module.Calculate_Jensen_Benchmark_Seven_Day_Basis)(
            db_info=db_info, beta_benchmark_seven_day_basis=beta_benchmark_seven_day_basis,
            annualized_simple_mean_excess_return_benchmark=annualized_simple_mean_excess_return_benchmark,
            annualized_simple_mean_excess_return_market=annualized_simple_mean_excess_return_market)
        # 第六十三步，计算Jensen Alpha表
        use_text = 'jensen_seven_day_basis_table1-3'
        jensen_seven_day_basis_table1, jensen_seven_day_basis_table2, jensen_seven_day_basis_table3 = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(
                Create_Jensen_Seven_Day_Basis_Table)(
                db_info=db_info, jensen_seven_day_basis=jensen_seven_day_basis,
                jensen_benchmark_seven_day_basis=jensen_benchmark_seven_day_basis)
        # 第六十四步，计算跟踪误差
        use_text = 'tracking_error_seven_day_basis'
        tracking_error_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Tracking_Error_Seven_Day_Basis_module.Calculate_Tracking_Error_Seven_Day_Basis)(
            beta_seven_day_basis=beta_seven_day_basis,
            seven_day_annualized_excess_return=seven_day_annualized_excess_return,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 第六十五步，计算业绩比较基准的跟踪误差
        use_text = 'tracking_error_benchmark_seven_day_basis'
        tracking_error_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Tracking_Error_Benchmark_Seven_Day_Basis_module.Calculate_Tracking_Error_Benchmark_Seven_Day_Basis)(
            db_info=db_info, beta_benchmark_seven_day_basis=beta_benchmark_seven_day_basis,
            seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 第六十六步，计算跟踪误差表
        use_text = 'tracking_error_seven_day_basis_table1-3'
        tracking_error_seven_day_basis_table1, tracking_error_seven_day_basis_table2, tracking_error_seven_day_basis_table3 = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(
                Create_Tracking_Error_Seven_Day_Basis_Table)(
                db_info=db_info,
                tracking_error_seven_day_basis=tracking_error_seven_day_basis,
                tracking_error_benchmark_seven_day_basis=tracking_error_benchmark_seven_day_basis)
        # 第六十七步，计算信息比率
        use_text = 'information_ratio_seven_day_basis'
        information_ratio_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Information_Ratio_Seven_Day_Basis_module.Calculate_Information_Ratio_Seven_Day_Basis)(
            jensen_seven_day_basis=jensen_seven_day_basis,
            tracking_error_seven_day_basis=tracking_error_seven_day_basis)
        # 第六十八步，计算业绩比较基准的信息比率
        use_text = 'information_ratio_benchmark_seven_day_basis'
        information_ratio_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Information_Ratio_Benchmark_Seven_Day_Basis_module.Calculate_Information_Ratio_Benchmark_Seven_Day_Basis)(
            db_info=db_info,
            jensen_benchmark_seven_day_basis=jensen_benchmark_seven_day_basis,
            tracking_error_benchmark_seven_day_basis=tracking_error_benchmark_seven_day_basis)
        # 第六十九步，计算信息比率表
        use_text = 'information_ratio_seven_day_basis_table1-3'
        information_ratio_seven_day_basis_table1, information_ratio_seven_day_basis_table2, information_ratio_seven_day_basis_table3 = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(
                Create_Information_Ratio_Seven_Day_Basis_Table)(
                db_info=db_info, information_ratio_seven_day_basis=information_ratio_seven_day_basis,
                information_ratio_benchmark_seven_day_basis=information_ratio_benchmark_seven_day_basis)
        # 第七十步，计算近7日指标的补充表
        use_text = 'seven_day_supplement_table'
        seven_day_supplement_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Seven_Day_Supplement_Table)(
            db_info=db_info,
            volatility_seven_day_basis=volatility_seven_day_basis,
            volatility_benchmark_seven_day_basis=volatility_benchmark_seven_day_basis,
            downward_volatility_seven_day_basis=downward_volatility_seven_day_basis,
            downward_volatility_benchmark_seven_day_basis=downward_volatility_benchmark_seven_day_basis,
            sharpe_seven_day_basis=sharpe_seven_day_basis,
            sharpe_benchmark_seven_day_basis=sharpe_benchmark_seven_day_basis,
            sortino_seven_day_basis=sortino_seven_day_basis,
            sortino_benchmark_seven_day_basis=sortino_benchmark_seven_day_basis,
            calmar_seven_day_basis=calmar_seven_day_basis,
            calmar_benchmark_seven_day_basis=calmar_benchmark_seven_day_basis, )
        # 第七十一步，计算本月以来指标的补充表
        use_text = 'this_month_supplement_table1-4'
        (this_month_supplement_return_table, this_month_supplement_before_fixed_fee_return_table,
         this_month_supplement_risk_table, this_month_supplement_risk_adjust_return_table) = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=4)(Create_This_Month_Supplement_Table)(
                db_info=db_info,
                accumulated_return=accumulated_return,
                annualized_simple_return=annualized_simple_return,
                annualized_compound_return=annualized_compound_return,
                before_fixed_fee_accumulated_return=before_fixed_fee_accumulated_return,
                before_fixed_fee_annualized_simple_return=before_fixed_fee_annualized_simple_return,
                before_fixed_fee_annualized_compound_return=before_fixed_fee_annualized_compound_return,
                accumulated_return_benchmark=accumulated_return_benchmark,
                annualized_simple_return_benchmark=annualized_simple_return_benchmark,
                annualized_compound_return_benchmark=annualized_compound_return_benchmark,
                max_drawdown=max_drawdown,
                max_drawdown_benchmark=max_drawdown_benchmark,
                volatility_seven_day_basis=volatility_seven_day_basis,
                volatility_benchmark_seven_day_basis=volatility_benchmark_seven_day_basis,
                downward_volatility_seven_day_basis=downward_volatility_seven_day_basis,
                downward_volatility_benchmark_seven_day_basis=downward_volatility_benchmark_seven_day_basis,
                skewness_seven_day_basis=skewness_seven_day_basis,
                skewness_benchmark_seven_day_basis=skewness_benchmark_seven_day_basis,
                kurtosis_seven_day_basis=kurtosis_seven_day_basis,
                kurtosis_benchmark_seven_day_basis=kurtosis_benchmark_seven_day_basis,
                sharpe_seven_day_basis=sharpe_seven_day_basis,
                sharpe_benchmark_seven_day_basis=sharpe_benchmark_seven_day_basis,
                sortino_seven_day_basis=sortino_seven_day_basis,
                sortino_benchmark_seven_day_basis=sortino_benchmark_seven_day_basis,
                calmar_seven_day_basis=calmar_seven_day_basis,
                calmar_benchmark_seven_day_basis=calmar_benchmark_seven_day_basis)
        # 第七十二步，计算兴银定制的9个月以来的指标
        use_text = 'nine_month_index'
        nine_month_index = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Xingyin_Customise_module.Calculate_Nine_Month_Index)(
            db_info=db_info, combined_net_value=combined_net_value, daily_growth=daily_growth,
            accumulated_net_ratio=accumulated_net_ratio, annualized_simple_return=annualized_simple_return,
            interpolate_net_value=interpolate_net_value,
            seven_day_annualized_excess_return=seven_day_annualized_excess_return)
        # 第七十三步，计算兴银定制的指标表
        use_text = 'xinyin_customize_index_table'
        xinyin_customise_index_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Xingyin_Customise_Index_Table)(
            db_info=db_info, accumulated_return=accumulated_return,
            annualized_simple_return=annualized_simple_return,
            annualized_compound_return=annualized_compound_return,
            max_drawdown=max_drawdown,
            volatility_seven_day_basis=volatility_seven_day_basis,
            downward_volatility_seven_day_basis=downward_volatility_seven_day_basis,
            nine_month_index=nine_month_index)
        # 第七十四步，计算开放周期指标表
        use_text = 'open_period_index'
        open_period_index = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Open_Period_Index_module.Calculate_Open_Period_Index)(
            db_info=db_info, combined_net_value=combined_net_value,
            interpolate_net_value=interpolate_net_value,
            daily_growth=daily_growth, accumulated_net_ratio=accumulated_net_ratio,
            annualized_simple_return=annualized_simple_return,
            seven_day_annualized_excess_return=seven_day_annualized_excess_return,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market,
            daily_sum_fixed_fee=daily_sum_fixed_fee)
        # 第七十五步，计算开放周期指标表
        use_text = 'open_period_index_benchmark'
        open_period_index_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Open_Period_Index_Benchmark_module.Calculate_Open_Period_Index_benchmark)(
            db_info=db_info,
            daily_growth_benchmark=daily_growth_benchmark,
            interpolate_net_value_benchmark=interpolate_net_value_benchmark,
            accumulated_return_benchmark=accumulated_return_benchmark,
            annualized_simple_return_benchmark=annualized_simple_return_benchmark,
            seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 第七十六步，计算开放周期指标表
        use_text = 'open_period_index_table1-5'
        (open_period_return_table, open_period_before_fixed_fee_return_table,
         open_period_risk_table, open_period_risk_adjust_return_table,
         open_period_information_ratio_table) = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=5)(Create_Open_Period_Index_Table)(
                db_info=db_info,
                open_period_index=open_period_index,
                open_period_index_benchmark=open_period_index_benchmark)
        # 第七十七步，计算开放周期最大回撤表
        use_text = 'open_period_max_drawdown_table'
        open_period_max_drawdown_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Open_Period_Max_Drawdown_Table)(
            db_info=db_info, open_period_index=open_period_index)
        # 第七十八步，计算累计收益率表2，作为累计收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'accumulated_return_table2'
        accumulated_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Accumulated_Return_Table2)(
            db_info=db_info, accumulated_return=accumulated_return,
            accumulated_return_benchmark=accumulated_return_benchmark)
        # 第七十九步，计算年化单利收益率表2，作为年化单利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'annualized_simple_return_table2'
        annualized_simple_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Annualized_Simple_Return_Table2)(
            db_info=db_info, annualized_simple_return=annualized_simple_return,
            annualized_simple_return_benchmark=annualized_simple_return_benchmark)
        # 第八十步，计算年化复利收益率表2，作为年化复利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'annualized_compound_return_table2'
        annualized_compound_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Annualized_Compound_Return_Table2)(
            db_info=db_info, annualized_compound_return=annualized_compound_return,
            annualized_compound_return_benchmark=annualized_compound_return_benchmark)
        # 第八十一步，计算固定费前累计收益率表2，作为固定费前累计收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'before_fixed_fee_accumulated_return_table2'
        before_fixed_fee_accumulated_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Before_Fixed_Fee_Accumulated_Return_Table2)(
            db_info=db_info, before_fixed_fee_accumulated_return=before_fixed_fee_accumulated_return,
            accumulated_return_benchmark=accumulated_return_benchmark)
        # 第八十二步，计算固定费前年化单利收益率表2，作为固定费前年化单利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'before_fixed_fee_annualized_simple_return_table2'
        before_fixed_fee_annualized_simple_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Before_Fixed_Fee_Annualized_Simple_Return_Table2)(
            db_info=db_info, before_fixed_fee_annualized_simple_return=before_fixed_fee_annualized_simple_return,
            annualized_simple_return_benchmark=annualized_simple_return_benchmark)
        # 第八十三步，计算固定费前年化复利收益率表2，作为固定费前年化复利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'before_fixed_fee_annualized_compound_return_table2'
        before_fixed_fee_annualized_compound_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Before_Fixed_Fee_Annualized_Compound_Return_Table2)(
            db_info=db_info, before_fixed_fee_annualized_compound_return=before_fixed_fee_annualized_compound_return,
            annualized_compound_return_benchmark=annualized_compound_return_benchmark)
        # 第八十四步，计算业绩比较基准中枢的最大回撤
        use_text = 'max_drawdown_benchmark_middle'
        max_drawdown_benchmark_middle = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Benchmark_Middle_module.Calculate_Max_Drawdown_Benchmark)(
            db_info=db_info, interpolate_value_benchmark=interpolate_net_value_benchmark)
        # 第八十五步，计算最大回撤表2，作为最大回撤表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'max_drawdown_table2'
        max_drawdown_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Max_Drawdown_Table2)(db_info=db_info, max_drawdown=max_drawdown,
                                        max_drawdown_benchmark=max_drawdown_benchmark,
                                        max_drawdown_benchmark_middle=max_drawdown_benchmark_middle)
        # 第八十六步，计算业绩比较基准中枢的近7日年化收益率
        use_text = 'seven_day_annualized_simple_return_benchmark_middle'
        seven_day_annualized_simple_return_benchmark_middle = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Benchmark_Middle_module.Calculate_Seven_Day_Annualized_Simple_Return_Benchmark_Middle)(
            annualized_simple_return_benchmark=annualized_simple_return_benchmark)
        # 第八十七步，计算业绩比较基准中枢的波动率
        use_text = 'volatility_benchmark_middle_seven_day_basis'
        volatility_benchmark_middle_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Benchmark_Middle_module.Calculate_Volatility_Benchmark_Middle_Seven_Day_Basis)(
            db_info=db_info, seven_day_annualized_simple_return_benchmark_middle= \
                seven_day_annualized_simple_return_benchmark_middle)
        # 第八十八步，计算波动率2，作为波动率的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'volatility_seven_day_basis_table2'
        volatility_seven_day_basis_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Volatility_Seven_Day_Basis_Table2)(
            db_info=db_info, volatility_seven_day_basis=volatility_seven_day_basis,
            volatility_benchmark_seven_day_basis=volatility_benchmark_seven_day_basis,
            volatility_benchmark_middle_seven_day_basis=volatility_benchmark_middle_seven_day_basis)
        # 第八十九步，计算业绩比较基准中枢的下行波动率
        use_text = 'downward_volatility_benchmark_middle_seven_day_basis'
        downward_volatility_benchmark_middle_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict,
                                                                                       text=use_text)(
            Benchmark_Middle_module.Calculate_Downward_Volatility_Benchmark_Middle_Seven_Day_Basis)(
            db_info=db_info, seven_day_annualized_simple_return_benchmark_middle= \
                seven_day_annualized_simple_return_benchmark_middle)
        # 第九十步，计算下行波动率2，作为下行波动率的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'downward_volatility_seven_day_basis_table2'
        downward_volatility_seven_day_basis_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Downward_Volatility_Seven_Day_Basis_Table2)(
            db_info=db_info, downward_volatility_seven_day_basis=downward_volatility_seven_day_basis,
            downward_volatility_benchmark_seven_day_basis=downward_volatility_benchmark_seven_day_basis,
            downward_volatility_benchmark_middle_seven_day_basis=downward_volatility_benchmark_middle_seven_day_basis)
        # 第九十一步，计算固定费前的每日年化收益率表
        use_text = 'before_fixed_fee_annualized_daily_return_table'
        before_fixed_fee_annualized_daily_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Before_Fixed_Fee_Annualized_Daily_Return_Table)(
            db_info=db_info, daily_sum_fixed_fee=daily_sum_fixed_fee,
            daily_growth=daily_growth, daily_growth_benchmark=daily_growth_benchmark)
        # 第九十二步，计算产品战胜业绩比较基准的胜率
        use_text = 'overcome_benchmark_ratio'
        overcome_benchmark_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Overcome_Benchmark_Ratio_module.Calculate_Overcome_Benchmark_Ratio)(
            db_info=db_info, daily_growth=daily_growth, daily_growth_benchmark=daily_growth_benchmark)
        # 第九十三步，计算产品战胜业绩比较基准的胜率表
        use_text = 'overcome_benchmark_ratio_table1-3'
        overcome_benchmark_ratio_table1, overcome_benchmark_ratio_table2, overcome_benchmark_ratio_table3 = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(
                Create_Overcome_Benchmark_Ratio_Table)(
                db_info=db_info, overcome_benchmark_ratio=overcome_benchmark_ratio)
        # 第九十四步，计算投资周期的产品战胜业绩比较基准的胜率
        use_text = 'open_period_overcome_benchmark_ratio'
        open_period_overcome_benchmark_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Overcome_Benchmark_Ratio_module.Calculate_Open_Period_Overcome_Benchmark_Ratio)(
            db_info=db_info, daily_growth=daily_growth, daily_growth_benchmark=daily_growth_benchmark)
        # 第九十五步，计算投资周期的产品战胜业绩比较基准的胜率表
        use_text = 'open_period_overcome_benchmark_ratio_table'
        open_period_overcome_benchmark_ratio_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Open_Period_Overcome_Benchmark_Ratio_Table)(
            db_info=db_info, open_period_overcome_benchmark_ratio=open_period_overcome_benchmark_ratio)
        # 第九十六步，计算产品的破净率
        use_text = 'net_value_under_one_ratio'
        net_value_under_one_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Net_Value_Under_One_Ratio_module.Calculate_Net_Value_Under_One_Ratio)(combined_net_value=combined_net_value)
        # 第九十七步，计算产品的破净率表
        use_text = 'net_value_under_one_ratio_table1-3'
        net_value_under_one_ratio_table1, net_value_under_one_ratio_table2, net_value_under_one_ratio_table3 = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(
                Create_Net_Value_Under_One_Ratio_Table)(
                db_info=db_info, net_value_under_one_ratio=net_value_under_one_ratio)
        # 第九十八步，计算投资周期的产品破净率表
        use_text = 'open_period_net_value_under_one_ratio'
        open_period_net_value_under_one_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Net_Value_Under_One_Ratio_module.Calculate_Open_Period_Net_Value_Under_One_Ratio)(
            db_info=db_info, combined_net_value=combined_net_value)
        # 第九十九步，计算投资周期的产品破净率表
        use_text = 'open_period_net_value_under_one_ratio_table'
        open_period_net_value_under_one_ratio_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Create_Open_Period_Net_Value_Under_One_Ratio_Table)(
            db_info=db_info, open_period_net_value_under_one_ratio=open_period_net_value_under_one_ratio)
        # 保存结果
        single_result = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'daily_growth': daily_growth,
            'daily_growth_benchmark': daily_growth_benchmark,
            'daily_growth_table': daily_growth_table,
            'interpolate_net_value': interpolate_net_value,
            'interpolate_net_value_benchmark': interpolate_net_value_benchmark,
            'interpolate_net_value_table': interpolate_net_value_table,
            'accumulated_net_ratio': accumulated_net_ratio,
            'accumulated_return': accumulated_return,
            'accumulated_return_benchmark': accumulated_return_benchmark,
            'accumulated_return_table': accumulated_return_table,
            'annualized_simple_return': annualized_simple_return,
            'annualized_simple_return_benchmark': annualized_simple_return_benchmark,
            'annualized_simple_return_table': annualized_simple_return_table,
            'annualized_compound_return': annualized_compound_return,
            'annualized_compound_return_benchmark': annualized_compound_return_benchmark,
            'annualized_compound_return_table': annualized_compound_return_table,
            'annualized_daily_return_table': annualized_daily_return_table,
            'max_drawdown': max_drawdown,
            'max_drawdown_benchmark': max_drawdown_benchmark,
            'max_drawdown_table': max_drawdown_table,
            'volatility_seven_day_basis': volatility_seven_day_basis,
            'volatility_benchmark_seven_day_basis': volatility_benchmark_seven_day_basis,
            'volatility_seven_day_basis_table': volatility_seven_day_basis_table,
            'downward_volatility_seven_day_basis': downward_volatility_seven_day_basis,
            'downward_volatility_benchmark_seven_day_basis': downward_volatility_benchmark_seven_day_basis,
            'downward_volatility_seven_day_basis_table': downward_volatility_seven_day_basis_table,
            'skewness_seven_day_basis': skewness_seven_day_basis,
            'skewness_benchmark_seven_day_basis': skewness_benchmark_seven_day_basis,
            'skewness_seven_day_basis_table1': skewness_seven_day_basis_table1,
            'skewness_seven_day_basis_table2': skewness_seven_day_basis_table2,
            'skewness_seven_day_basis_table3': skewness_seven_day_basis_table3,
            'kurtosis_seven_day_basis': kurtosis_seven_day_basis,
            'kurtosis_benchmark_seven_day_basis': kurtosis_benchmark_seven_day_basis,
            'kurtosis_seven_day_basis_table1': kurtosis_seven_day_basis_table1,
            'kurtosis_seven_day_basis_table2': kurtosis_seven_day_basis_table2,
            'kurtosis_seven_day_basis_table3': kurtosis_seven_day_basis_table3,
            'seven_day_annualized_simple_excess_return': seven_day_annualized_excess_return,
            'annualized_mean_excess_return': annualized_mean_excess_return,
            'sharpe_seven_day_basis': sharpe_seven_day_basis,
            'seven_day_annualized_simple_excess_return_benchmark': seven_day_annualized_simple_excess_return_benchmark,
            'annualized_simple_mean_excess_return_benchmark': annualized_simple_mean_excess_return_benchmark,
            'sharpe_benchmark_seven_day_basis': sharpe_benchmark_seven_day_basis,
            'sharpe_seven_day_basis_table': sharpe_seven_day_basis_table,
            'sortino_seven_day_basis': sortino_seven_day_basis,
            'sortino_benchmark_seven_day_basis': sortino_benchmark_seven_day_basis,
            'sortino_seven_day_basis_table': sortino_seven_day_basis_table,
            'calmar_seven_day_basis': calmar_seven_day_basis,
            'calmar_benchmark_seven_day_basis': calmar_benchmark_seven_day_basis,
            'calmar_seven_day_basis_table1': calmar_seven_day_basis_table1,
            'calmar_seven_day_basis_table2': calmar_seven_day_basis_table2,
            'calmar_seven_day_basis_table3': calmar_seven_day_basis_table3,
            'before_fixed_fee_accumulated_return': before_fixed_fee_accumulated_return,
            'before_fixed_fee_accumulated_return_table': before_fixed_fee_accumulated_return_table,
            'before_fixed_fee_annualized_simple_return': before_fixed_fee_annualized_simple_return,
            'before_fixed_fee_annualized_simple_return_table': before_fixed_fee_annualized_simple_return_table,
            'before_fixed_fee_annualized_compound_return': before_fixed_fee_annualized_compound_return,
            'before_fixed_fee_annualized_compound_return_table': before_fixed_fee_annualized_compound_return_table,
            'seven_day_annualized_simple_excess_return_market': seven_day_annualized_simple_excess_return_market,
            'excess_return_seven_day_basis_table': excess_return_seven_day_basis_table,
            'beta_seven_day_basis': beta_seven_day_basis,
            'beta_benchmark_seven_day_basis': beta_benchmark_seven_day_basis,
            'beta_seven_day_basis_table1': beta_seven_day_basis_table1,
            'beta_seven_day_basis_table2': beta_seven_day_basis_table2,
            'beta_seven_day_basis_table3': beta_seven_day_basis_table3,
            'annualized_simple_mean_excess_return_market': annualized_simple_mean_excess_return_market,
            'jensen_seven_day_basis': jensen_seven_day_basis,
            'jensen_benchmark_seven_day_basis': jensen_benchmark_seven_day_basis,
            'jensen_seven_day_basis_table1': jensen_seven_day_basis_table1,
            'jensen_seven_day_basis_table2': jensen_seven_day_basis_table2,
            'jensen_seven_day_basis_table3': jensen_seven_day_basis_table3,
            'tracking_error_seven_day_basis': tracking_error_seven_day_basis,
            'tracking_error_benchmark_seven_day_basis': tracking_error_benchmark_seven_day_basis,
            'tracking_error_seven_day_basis_table1': tracking_error_seven_day_basis_table1,
            'tracking_error_seven_day_basis_table2': tracking_error_seven_day_basis_table2,
            'tracking_error_seven_day_basis_table3': tracking_error_seven_day_basis_table3,
            'information_ratio_seven_day_basis': information_ratio_seven_day_basis,
            'information_ratio_benchmark_seven_day_basis': information_ratio_benchmark_seven_day_basis,
            'information_ratio_seven_day_basis_table1': information_ratio_seven_day_basis_table1,
            'information_ratio_seven_day_basis_table2': information_ratio_seven_day_basis_table2,
            'information_ratio_seven_day_basis_table3': information_ratio_seven_day_basis_table3,
            'seven_day_supplement_table': seven_day_supplement_table,
            'this_month_supplement_return_table': this_month_supplement_return_table,
            'this_month_supplement_before_fixed_fee_return_table': this_month_supplement_before_fixed_fee_return_table,
            'this_month_supplement_risk_table': this_month_supplement_risk_table,
            'this_month_supplement_risk_adjust_return_table': this_month_supplement_risk_adjust_return_table,
            'xinyin_customise_index_table': xinyin_customise_index_table,
            'open_period_index': open_period_index,
            'open_period_index_benchmark': open_period_index_benchmark,
            'open_period_return_table': open_period_return_table,
            'open_period_before_fixed_fee_return_table': open_period_before_fixed_fee_return_table,
            'open_period_risk_table': open_period_risk_table,
            'open_period_risk_adjust_return_table': open_period_risk_adjust_return_table,
            'open_period_information_ratio_table': open_period_information_ratio_table,
            'accumulated_return_table2': accumulated_return_table2,
            'annualized_simple_return_table2': annualized_simple_return_table2,
            'annualized_compound_return_table2': annualized_compound_return_table2,
            'before_fixed_fee_accumulated_return_table2': before_fixed_fee_accumulated_return_table2,
            'before_fixed_fee_annualized_simple_return_table2': before_fixed_fee_annualized_simple_return_table2,
            'before_fixed_fee_annualized_compound_return_table2': before_fixed_fee_annualized_compound_return_table2,
            """
            以下正收益率表原本用于统计产品的正收益率数量，目的是为了给北银理财用于统计使用的，后续这部分北银理财更换了统计方式，所以暂时不再使用。
            """
            """
            'positive_return_table': positive_return_table,
            'positive_return_benchmark_table': positive_return_benchmark_table,
            'positive_open_period_return_table': positive_open_period_return_table,
            """
            'max_drawdown_benchmark_middle': max_drawdown_benchmark_middle,
            'max_drawdown_table2': max_drawdown_table2,
            'seven_day_annualized_simple_return_benchmark_middle': seven_day_annualized_simple_return_benchmark_middle,
            'volatility_benchmark_middle_seven_day_basis': volatility_benchmark_middle_seven_day_basis,
            'volatility_seven_day_basis_table2': volatility_seven_day_basis_table2,
            'downward_volatility_benchmark_middle_seven_day_basis': downward_volatility_benchmark_middle_seven_day_basis,
            'downward_volatility_seven_day_basis_table2': downward_volatility_seven_day_basis_table2,
            'before_fixed_fee_annualized_daily_return_table': before_fixed_fee_annualized_daily_return_table,
            'overcome_benchmark_ratio': overcome_benchmark_ratio,
            'overcome_benchmark_ratio_table1': overcome_benchmark_ratio_table1,
            'overcome_benchmark_ratio_table2': overcome_benchmark_ratio_table2,
            'overcome_benchmark_ratio_table3': overcome_benchmark_ratio_table3,
            'open_period_overcome_benchmark_ratio': open_period_overcome_benchmark_ratio,
            'open_period_overcome_benchmark_ratio_table': open_period_overcome_benchmark_ratio_table,
            'net_value_under_one_ratio': net_value_under_one_ratio,
            'net_value_under_one_ratio_table1': net_value_under_one_ratio_table1,
            'net_value_under_one_ratio_table2': net_value_under_one_ratio_table2,
            'net_value_under_one_ratio_table3': net_value_under_one_ratio_table3,
            'open_period_net_value_under_one_ratio': open_period_net_value_under_one_ratio,
            'open_period_net_value_under_one_ratio_table': open_period_net_value_under_one_ratio_table,
        }
        # # 进行异常检查
        # Test_Table_Abnormal_Data_module.Test_Table_Abnormal_Data(db_info=db_info, use_dict=use_dict,
        #                                                          result=single_result, warning_count=warning_count,
        #                                                          warning_savename=warning_savename)
        # 添加到最后的结果字典里
        result[name] = single_result
        # 如果还没有设置表架构：
        if not save_table_schema:
            # 保存表架构
            for key, value in single_result.items():
                # 如果表名里面有table字样，并且该步确实产出了 DataFrame（失败时可能为 None），才记录表结构
                if 'table' in key and isinstance(value, pd.DataFrame):
                    # 获取这个表的结构
                    this_table_structure = pd.DataFrame(tuple(zip([key] * len(value.columns),
                                                                  value.columns)),
                                                        columns=['表名', '字段名'])
                    # 拼接结果
                    table_schema = pd.concat([table_schema, this_table_structure], axis=0, ignore_index=True)
            # 修改标签
            save_table_schema = True
            # 输出结果
            table_schema.to_excel(r'.\表架构.xlsx')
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
    file_name = '所有指标计算错误信息-2024年07月15日 23时10分12秒 筛选'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        data = pd.read_csv(r'./全量产品测试结果/{}.csv'.format(file_name))
        # 读取对应的product_id
        product_ids = dict(zip(range(data.shape[0]), data['product_id'].copy()))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '测试': '1dbe508ddcbc4b79af7260cb19b6e9de',
            # '计算结果不为0，但是数据库为0': '0030a5c98fc843839833f59d498aad34',
            # '投资周期开始日期没有净值的产品': '1862551407944b9bb728c6c208672589',
            # '测试长时间产品1': '422a3a8d0d89435294f627cb7a68aee1',
            # '测试长时间产品2': '677a9a2ac16e4cb8b85a89c6c1e5c197',
            # '数据更新日期不齐': '8fc1e535d26e494dadcdcd2f869d0d4e',
            # '计算不如不完整': '4762f8f70e6f45a8a43cc41d287480ab',
            # '不计算的现金管理类1': '8dc12ef7fbe648eeafcaa3cd60df6fb1',
            # '不计算的现金管理类2': '250640e763eb48b28a37e0fb0b5e6f5c',
            # '计算不全面的现金管理类1': '3d1675b0783542faa1f31f5e38752914',
            # '计算不全面的现金管理类2': 'c6600cd5540443cb82f1e8f3d0effb57',
            # '现金管理类一般理财2': 'eec4c345ae284d34b0deee0b1f2fe9b9',
            # '结果太大的一般理财1': '6bc0f848108b4ae4975176d7cd42af3e',
            # '没有收益率但是有其他指标的一般理财1': '10415c0efacd4e329c69262976c37aeb',
            # '结果太大的一般理财2': '2bc993fbb608432a8226322cd6dfce91',
            # 'cannot unpack non-iterable NoneType object': '6200844674584e0ba7a9b97ebd984110',
            # "'NoneType' object is not subscriptable": 'ddb37f7377d545839c37052462f9ce07',
            # "'NoneType' object has no attribute 'copy'": 'a987e678092a4bbc94c36c68640ba133',
            # "unsupported operand type(s) for +: 'float' and 'decimal.Decimal'": '5fd748ac2f6a4fbd8def917848d6a74a',
            # "unsupported operand type(s) for *: 'NoneType' and 'int'": '061c7d5d00b44d0e814c91f9f0d31bf9',
            # '7日年化收益率不准-杭州银行': 'c257b2993a024c75a1e8ad60809f56d0',
            # '日期报错的一般理财5': 'dd6c3293203842979fe69db59860cc63',
            # "'>' not supported between instances of 'Timestamp' and 'float'": '00027ed138394c9dbb219ed977383742',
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
            # '测试一般理财1':'00010caddfc64cdcb97d5165c7b15046',
            # '测试一般理财2': '0002859e41e5418cb3bd31bf3a7f4be0',
            # 'index没有年份的一般理财': '0c3f825c75e64afea931708f8ca47f87',
            # 'index出现空值的理财1': '94fa72ac3a164fd0a50cadb7eed9ac69',
            # '出现重复index的理财1': '856bd581f97940dc98d5c337048704b4',
            # '出现净值更早的一般理财1': '10f9a34aba76497fa3310d995dca81c7',
            # "存在比成立日期更早的业绩比较基准日期！1": '0066d94a8c95491294af361aad44e18f',
            # '开放式产品一般理财1': 'c23fd525229042969f92bf85dac1ce80',
            '固定收益类一般理财1': '0030a5c98fc843839833f59d498aad34',
            # '现金管理类一般理财1': '4fb2adbba89341108338ad1ecb92d4cb',
            # '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            # '缺少参数的一般理财1': '0009db5badd145659293cf4c6aea7003',
            # '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            # '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            # '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            # '净值更新的结构理财1': 'jgfbdfd18eaeb04ab59efbb148c63110c6',
            # '开放式净值结构理财1': 'jgafaec1a53040454bbfd59ea097631340',
            # '封闭式净值结构理财1': 'jg42ec84beecfb4c6ca818b9f11a385d91',
            # '7天开放式数值型业绩比较基准1': '08a8b2ef3ce24bb1a7fd6654037c3c04',
            # '7天开放式指数型业绩比较基准1': '679506371ad64761934fef3dd4d3ed49',
            # '200天开放式范围型业绩比较基准1': '683ffb8aa71a49aabe16b8440c0d2e83',
            # '200天开放式指数型业绩比较基准1': '8db47bdfa8324d4aa5bf2fc4d28f2dfa',
            # '整体报错1': '0c3b0ad811a04a938383fc21a588d755',
            # '整体报错2': '0c3bb7ea23c04cd3a9a40ced90c38133',
            # '整体报错3': '0c422fe4c0a34b64a38df6c91a851d94',
            # '统计的指标计算有误，统计指标为kurt，有误的指定开始频率为M 1': 'ba38e44cfdb045549dfab16b765d00d3',
            # '统计的指标计算有误，统计指标为kurt，有误的指定开始频率为M 2': '0f4c8932d48e40948941f68c7ce04179',
            # '统计的指标计算有误，统计指标为kurt，有误的指定开始频率为M 3': '91b7a9af42eb4ba9b260b5065800e918',
            # '统计的指标计算有误，统计指标为kurt，有误的指定开始频率为M 4': '0b53c44b1f8048949bacaa45792b96a0',
            # '统计的指标计算有误，统计指标为kurt，有误的指定开始频率为M 5': '600001fc02d44a219a70e4512968ead5',
            # "unsupported operand type(s) for /: 'decimal.Decimal' and 'float'1": 'c6459e8b7c8a43a98263c64a0c6d670a',
            # "unsupported operand type(s) for /: 'decimal.Decimal' and 'float'2": '2bc993fbb608432a8226322cd6dfce91',
            # "'NoneType' object is not subscriptable1":'e8459bd1813a43819461acd52b761481',
            # "'NoneType' object is not subscriptable2":'70dd3887ef244adcb014902cda2fb3c2',
            # "'NoneType' object is not subscriptable3":'ee10a5f4ae7d4636aa152bbb7682a7cc',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
