"""
创建日期：2024年6月25日 17点34分
创建人：崔彦达

本模块用于创建业绩比较基准中枢的相关指标，包括近7日年化收益率、最大回撤、波动率、下行波动率

模块包含函数解读：

"""

# 导入python自带模块
# 导入输出不同颜色的模块，其中Fore是具体颜色的函数，init是初始化，方便窗口使用
from colorama import Fore, init
# 导入numpy加速库
# import numba
# from scipy import stats
# 导入日期库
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

# 导入自行搭建的模块
# 导入数据库计算模块
import mydb_module
# 导入数据库信息模块
import DataBase_Info_module
# 导入合并净值模块
import Combined_Net_Value_module
# 导入业绩比较基准每日增长率模块
import Daily_Growth_Benchmark_module
# 导入业绩比较基准累计收益率模块
import Accumulated_Return_Benchmark_module
# 导入业绩比较基准差值模块
import Interpolate_Net_Value_Benchmark_module
# 导入最大回撤模块
import Max_Drawdown_module
# 导入业绩比较基准的年华单利收益率模块
import Annualized_Simple_Return_Benchmark_module
# 导入指标计算模块
import Index_Calculate_Seven_Day_Basis_module


def Calculate_Max_Drawdown_Benchmark(db_info: DataBase_Info_module,
                                     interpolate_net_value_benchmark: pd.DataFrame, show: bool = False) -> pd.DataFrame:
    """
    计算业绩比较基准中枢的最大回撤
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param interpolate_net_value_benchmark: DataFrame, 业绩比较基准每日净值插值结果
            参考数据：
                            interpolate_value_benchmark_lower      interpolate_value_benchmark_upper
            2021-04-01                               1.000082                               1.000082
            2021-04-02                               1.000164                               1.000164
            2021-04-03                               1.000247                               1.000247
            2021-04-04                               1.000329                               1.000329
            2021-04-05                               1.000411                               1.000411
    :param show: bool, 是否展示
    :return: DataFrame, 业绩比较基准中枢的最大回撤
            columns是['seven_day_max_drawdown_benchmark_middle', 'month_max_drawdown_benchmark_middle',
            'quarter_max_drawdown_benchmark_middle', 'half_max_drawdown_benchmark_middle',
            'one_year_max_drawdown_benchmark_middle', 'two_year_max_drawdown_benchmark_middle',
            'three_year_max_drawdown_benchmark_middle', 'this_month_max_drawdown_benchmark_middle',
            'this_quarter_max_drawdown_benchmark_middle', 'this_year_max_drawdown_benchmark_middle',
            'establishment_max_drawdown_benchmark_middle']
    """
    # 初始化列名列表
    columns_list = ['seven_day_max_drawdown_benchmark_middle', 'month_max_drawdown_benchmark_middle',
                    'quarter_max_drawdown_benchmark_middle', 'half_max_drawdown_benchmark_middle',
                    'one_year_max_drawdown_benchmark_middle', 'two_year_max_drawdown_benchmark_middle',
                    'three_year_max_drawdown_benchmark_middle', 'this_month_max_drawdown_benchmark_middle',
                    'this_quarter_max_drawdown_benchmark_middle', 'this_year_max_drawdown_benchmark_middle',
                    'establishment_max_drawdown_benchmark_middle']
    # 得到初始化的结果
    max_drawdown_benchmark_middle = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果业绩比较基准的插值净值为空（例如单边业绩比较基准没有净值数据），直接返回空结果
    if interpolate_net_value_benchmark is None or interpolate_net_value_benchmark.empty:
        return max_drawdown_benchmark_middle
    # 得到业绩比较基准数据库的每日增长率
    benchmark_daily_growth_database = db_info.Get_Benchmark_Daily_Growth_DataBase()
    # 如果结果为空
    if benchmark_daily_growth_database is None or benchmark_daily_growth_database.empty:
        return max_drawdown_benchmark_middle
    # 将数据进行拼接
    # 拼接后的列为'interpolate_net_value_benchmark_lower', 'interpolate_net_value_benchmark_upper','benchmark_type'
    use_data = pd.merge(interpolate_net_value_benchmark,
                        benchmark_daily_growth_database[['benchmark_type']],
                        left_index=True, right_index=True, how='left')
    """
    因为插值数据会往前算一天，作为第0天的初始净值。这时候业绩比较基准类型不存在
    所以，我们需要对这个第0天的业绩比较基准类型设置为第二行数据
    如果第二行数据也为空，说明业绩比较基准日期设置有问题，需要报错
    """
    # 如果拼接后为空（例如两边日期对不上），直接返回空结果，避免下面按位置取值越界
    if use_data.empty or 'benchmark_type' not in use_data.columns:
        return max_drawdown_benchmark_middle
    # 如果第0行数据为空
    if pd.isnull(use_data['benchmark_type'].values[0]):
        # 将第1行数据复制到第0行（只有一行数据时无处可取，保持为空）
        if len(use_data) > 1:
            use_data['benchmark_type'].values[0] = use_data['benchmark_type'].values[1]
    # 然后内部向后填充，将benchmark_type填充到所有日期
    use_data.ffill(inplace=True)
    """
    因为数值型和利率型的处理方法是一样的，指数型的处理方法是不一样的
    所以为了方便额外增加一列映射，减少计算量
    """  # 初始化映射字典
    benchmark_type_dict = {
        '单一数值型': '无回撤类型', '范围型': '无回撤类型',
        '单一利率型': '无回撤类型', '范围利率型': '无回撤类型',
        '条件型': '无回撤类型',
        '单一债券指数型': '指数型', '范围债券指数型': '指数型',
        '单一股票指数型': '指数型', '范围股票指数型': '指数型',
        '未披露': '未披露', '不设置': '不设置'
    }
    # 创建新的一列
    use_data['benchmark_type_new'] = use_data['benchmark_type'].map(benchmark_type_dict)
    # 得到去重后的新类型
    unique_benchmark_type_new = use_data['benchmark_type_new'].unique()
    # 如果全部没有单一指数型或范围指数型
    if '指数型' not in unique_benchmark_type_new:
        # 那么直接调整index
        max_drawdown_benchmark_middle = max_drawdown_benchmark_middle.reindex(interpolate_net_value_benchmark.index)
        # 设置全部数据为0
        max_drawdown_benchmark_middle = max_drawdown_benchmark_middle.fillna(0)
        return max_drawdown_benchmark_middle
    # 如果是指数型
    # 获取业绩比较基准中枢模拟的净值数据
    interpolate_value_benchmark_middle = \
        (interpolate_net_value_benchmark['interpolate_net_value_benchmark_lower']
         + interpolate_net_value_benchmark['interpolate_net_value_benchmark_upper']) / 2
    # 添加成立日期前一天的净值数据
    interpolate_value_benchmark_middle.loc[db_info.sub_product_start_date - datetime.timedelta(days=1)] = 1.0
    # 然后，按照日期排序
    interpolate_value_benchmark_middle = interpolate_value_benchmark_middle.sort_index()
    # 拼接数据，方便得到一个单位净值和累计净值
    data = pd.concat([interpolate_value_benchmark_middle, interpolate_value_benchmark_middle], axis=1)
    # 修改列名
    data.columns = ['net_worth', 'accumulated_net']
    # 最后计算对应最大回撤结果，不计算相应日期
    max_drawdown_benchmark_middle = Max_Drawdown_module.Calculate_Single_Max_Drawdown(
        data=data, calculate_date=False)
    # 如果是有结果
    if max_drawdown_benchmark_middle is not None and not max_drawdown_benchmark_middle.empty:
        # 选取对应的日期
        # 需要选取具体的日期范围
        max_drawdown_benchmark_middle = max_drawdown_benchmark_middle.loc[
                                        db_info.sub_product_start_date:pd.Timestamp.today()].copy()
    # 修改列名
    max_drawdown_benchmark_middle.columns = [x + '_benchmark_middle' for x in
                                             max_drawdown_benchmark_middle.columns]
    # """
    # 现在对结果进行最后处理，将所有非指数型范围内的最大回撤都设置为0
    # 这样的目的是避免单一数值型业绩比较基准的调整，也会产生相应的最大回撤结果。这个和直觉不一致
    # 这样调整的副作用是如果之前是指数型，后面是数值型，那么成立以来后面部分的最大回撤为0，只有当切换成为指数型的时候，
    # 才会有继续有正常的最大回撤结果
    # """
    # # 得到无最大回撤类型的筛选条件
    # mask = use_data['benchmark_type_new'] != '指数型'
    # # 得到对应的index
    # indices = use_data[mask].index
    # # 选取重叠的部分
    # common_indices = indices.intersection(max_drawdown_benchmark_middle.index)
    # # 步骤2：对 dfB 中这些索引的行进行操作
    # # 使用 .where()：条件为 isna() 的位置保留原值（即NaN），否则设为0
    # max_drawdown_benchmark_middle.loc[common_indices] = max_drawdown_benchmark_middle.loc[common_indices].where(
    #     max_drawdown_benchmark_middle.loc[common_indices].isna(), 0)
    return max_drawdown_benchmark_middle


def Calculate_Seven_Day_Annualized_Simple_Return_Benchmark_Middle(
        annualized_simple_return_benchmark: pd.DataFrame) -> pd.Series:
    """
    计算业绩比较基准中枢的近7日年化收益率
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
    :return: Series, 业绩比较基准中枢的近7日年化收益率
            seven_day_annualized_simple_return_benchmark_middle
    """
    # 判断数据是否为空
    if annualized_simple_return_benchmark is None or annualized_simple_return_benchmark.empty:
        return mydb_module.Return_Empty_Result(columns_list=['seven_day_annualized_simple_return_benchmark_middle'],
                                               Is_Series=True)
    # 如果不为空
    else:
        # 直接得到相应结果
        result = (annualized_simple_return_benchmark['seven_day_annualized_simple_return_benchmark_lower'] +
                  annualized_simple_return_benchmark['seven_day_annualized_simple_return_benchmark_upper']) / 2
        return result


def Calculate_Volatility_Benchmark_Middle_Seven_Day_Basis(db_info: DataBase_Info_module.DataBaseInfo,
                                                          seven_day_annualized_simple_return_benchmark_middle: pd.Series,
                                                          show: bool = False) -> pd.DataFrame:
    """
    计算基于业绩比较基准中枢的七日年化收益率计算波动率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param seven_day_annualized_simple_return_benchmark_middle: Series, 业绩比较基准中枢的近7日年化收益率
            seven_day_annualized_simple_return_benchmark_middle
    :param show: bool, 是否展示
    :return: DataFrame, 基于业绩比较基准中枢的七日年化收益率计算的波动率，index是日期序列，columns包含了22列结果：
            ['seven_day_volatility_benchmark_middle', 'month_volatility_benchmark_middle',
             'quarter_volatility_benchmark_middle', 'half_volatility_benchmark_middle',
             'one_year_volatility_benchmark_middle', 'two_year_volatility_benchmark_middle',
             'three_year_volatility_benchmark_middle',  'this_month_volatility_benchmark_middle',
             'this_quarter_volatility_benchmark_middle', 'this_year_volatility_benchmark_middle',
             'establishment_volatility_benchmark_middle']
    """
    # 初始化列名列表
    columns_list = ['seven_day_volatility_benchmark_middle', 'month_volatility_benchmark_middle',
                    'quarter_volatility_benchmark_middle', 'half_volatility_benchmark_middle',
                    'one_year_volatility_benchmark_middle', 'two_year_volatility_benchmark_middle',
                    'three_year_volatility_benchmark_middle', 'this_month_volatility_benchmark_middle',
                    'this_quarter_volatility_benchmark_middle', 'this_year_volatility_benchmark_middle',
                    'establishment_volatility_benchmark_middle']
    # 初始化结果
    volatility_benchmark_middle_seven_day_basis = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 得到业绩比较基准数据库的每日增长率
    benchmark_daily_growth_database = db_info.Get_Benchmark_Daily_Growth_DataBase()
    # 如果结果为空
    if benchmark_daily_growth_database is None or benchmark_daily_growth_database.empty:
        return volatility_benchmark_middle_seven_day_basis
    # 如果业绩比较基准的中枢收益率为空（例如单边业绩比较基准没有数据），直接返回空结果
    if seven_day_annualized_simple_return_benchmark_middle is None or seven_day_annualized_simple_return_benchmark_middle.empty:
        return volatility_benchmark_middle_seven_day_basis
    # 增加名称
    seven_day_annualized_simple_return_benchmark_middle.name = 'seven_day_annualized_simple_return_benchmark_middle'
    # 将数据进行拼接
    # 拼接后的列为'interpolate_net_value_benchmark_lower', 'interpolate_net_value_benchmark_upper','benchmark_type'
    use_data = pd.merge(seven_day_annualized_simple_return_benchmark_middle,
                        benchmark_daily_growth_database[['benchmark_type']],
                        left_index=True, right_index=True, how='left')
    """
    因为插值数据会往前算一天，作为第0天的初始净值。这时候业绩比较基准类型不存在
    所以，我们需要对这个第0天的业绩比较基准类型设置为第二行数据
    如果第二行数据也为空，说明业绩比较基准日期设置有问题，需要报错
    """
    # 如果拼接后为空（例如两边日期对不上），直接返回空结果，避免下面按位置取值越界
    if use_data.empty or 'benchmark_type' not in use_data.columns:
        return volatility_benchmark_middle_seven_day_basis
    # 如果第0行数据为空
    if pd.isnull(use_data['benchmark_type'].values[0]):
        # 将第1行数据复制到第0行（只有一行数据时无处可取，保持为空）
        if len(use_data) > 1:
            use_data['benchmark_type'].values[0] = use_data['benchmark_type'].values[1]
    use_data.ffill(inplace=True)
    """
    因为数值型和利率型的处理方法是一样的，指数型的处理方法是不一样的
    所以为了方便额外增加一列映射，减少计算量
    """
    # 初始化映射字典
    benchmark_type_dict = {
        '单一数值型': '无波动类型', '范围型': '无波动类型',
        '单一利率型': '无波动类型', '范围利率型': '无波动类型',
        '条件型': '无波动类型',
        '单一债券指数型': '单一指数型', '范围债券指数型': '范围指数型',
        '单一股票指数型': '单一指数型', '范围股票指数型': '范围指数型',
        '未披露': '未披露', '不设置': '不设置'
    }
    # 创建新的一列
    use_data['benchmark_type_new'] = use_data['benchmark_type'].map(benchmark_type_dict)
    # 如果去重后只有"无波动率类型"
    if (use_data['benchmark_type_new'] == '无波动类型').all():
        # 获取产品成立日期、结束日期
        product_start_date = db_info.sub_product_start_date
        product_end_date = db_info.sub_product_end_date
        # 得到日期范围
        date_range = pd.date_range(start=product_start_date, end=product_end_date, freq='D')
        # 调整index
        volatility_benchmark_middle_seven_day_basis = volatility_benchmark_middle_seven_day_basis.reindex(date_range)
        # 直接赋值为0
        volatility_benchmark_middle_seven_day_basis.fillna(0, inplace=True)
    # 如果是指数型
    # 如果年化单利收益率为空，则直接返回空结果
    if seven_day_annualized_simple_return_benchmark_middle is not None and not seven_day_annualized_simple_return_benchmark_middle.empty:
        # 获取产品成立日期、结束日期
        product_start_date = db_info.sub_product_start_date
        product_end_date = db_info.sub_product_end_date
        # 调整index
        volatility_benchmark_middle_seven_day_basis = volatility_benchmark_middle_seven_day_basis.reindex(
            pd.date_range(start=product_start_date, end=product_end_date, freq='D'))
        # 得到计算的内容
        data = seven_day_annualized_simple_return_benchmark_middle.copy()
        # 计算对应的波动率结果
        volatility_benchmark_middle_seven_day_basis = Index_Calculate_Seven_Day_Basis_module.Calculate_Single_Index_DataFrame(
            db_info=db_info, seven_day_annualized_return=data, index_name='vol')
        # 如果计算的有结果
        if volatility_benchmark_middle_seven_day_basis is not None and not volatility_benchmark_middle_seven_day_basis.empty:
            # 选取相应日期
            volatility_benchmark_middle_seven_day_basis = volatility_benchmark_middle_seven_day_basis.loc[
                                                          product_start_date:product_end_date, :].copy()
        # 修改列名
        volatility_benchmark_middle_seven_day_basis.columns = \
            [x + '_benchmark_middle' for x in volatility_benchmark_middle_seven_day_basis.columns]
        # """
        # 现在对结果进行最后处理，将所有无波动率范围内的波动率都设置为0
        # 这样的目的是避免单一数值型业绩比较基准的调整，也会产生相应的波动率结果。这个和直觉不一致
        # 这样调整的副作用是如果之前是指数型，后面是数值型，那么成立以来后面部分的波动率为0，只有当切换成为指数型的时候，
        # 才会有继续有正常的波动率结果
        # """
        # # 得到无波动率类型的筛选条件
        # mask = use_data['benchmark_type_new'] == '无波动类型'
        # # 得到对应的index
        # indices = use_data[mask].index
        # # 选取重叠的部分
        # common_indices = indices.intersection(volatility_benchmark_middle_seven_day_basis.index)
        # # 步骤2：对 dfB 中这些索引的行进行操作
        # # 使用 .where()：条件为 isna() 的位置保留原值（即NaN），否则设为0
        # volatility_benchmark_middle_seven_day_basis.loc[common_indices] = volatility_benchmark_middle_seven_day_basis.loc[
        #     common_indices].where(volatility_benchmark_middle_seven_day_basis.loc[common_indices].isna(), 0)
    return volatility_benchmark_middle_seven_day_basis


def Calculate_Downward_Volatility_Benchmark_Middle_Seven_Day_Basis(db_info: DataBase_Info_module.DataBaseInfo,
                                                                   seven_day_annualized_simple_return_benchmark_middle: pd.Series,
                                                                   show: bool = False) -> pd.DataFrame:
    """
    计算基于业绩比较基准中枢的七日年化收益率计算下行波动率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param seven_day_annualized_simple_return_benchmark_middle: Series, 业绩比较基准中枢的近7日年化收益率
            seven_day_annualized_simple_return_benchmark_middle
    :param show: bool, 是否展示
    :return: DataFrame, 基于业绩比较基准中枢的七日年化收益率计算的下行波动率，index是日期序列，columns包含了22列结果：
            ['seven_day_downward_volatility_benchmark_middle', 'month_downward_volatility_benchmark_middle',
             'quarter_downward_volatility_benchmark_middle', 'half_downward_volatility_benchmark_middle',
             'one_year_downward_volatility_benchmark_middle', 'two_year_downward_volatility_benchmark_middle',
             'three_year_downward_volatility_benchmark_middle',  'this_month_downward_volatility_benchmark_middle',
             'this_quarter_downward_volatility_benchmark_middle', 'this_year_downward_volatility_benchmark_middle',
             'establishment_downward_volatility_benchmark_middle']
    """
    # 初始化列名列表
    columns_list = ['seven_day_downward_volatility_benchmark_middle', 'month_downward_volatility_benchmark_middle',
                    'quarter_downward_volatility_benchmark_middle', 'half_downward_volatility_benchmark_middle',
                    'one_year_downward_volatility_benchmark_middle', 'two_year_downward_volatility_benchmark_middle',
                    'three_year_downward_volatility_benchmark_middle',
                    'this_month_downward_volatility_benchmark_middle',
                    'this_quarter_downward_volatility_benchmark_middle',
                    'this_year_downward_volatility_benchmark_middle',
                    'establishment_downward_volatility_benchmark_middle']
    # 初始化结果
    downward_volatility_benchmark_middle_seven_day_basis = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 得到业绩比较基准数据库的每日增长率
    benchmark_daily_growth_database = db_info.Get_Benchmark_Daily_Growth_DataBase()
    # 如果结果为空
    if benchmark_daily_growth_database is None or benchmark_daily_growth_database.empty:
        return downward_volatility_benchmark_middle_seven_day_basis
    # 如果业绩比较基准的中枢收益率为空（例如单边业绩比较基准没有数据），直接返回空结果
    if seven_day_annualized_simple_return_benchmark_middle is None or seven_day_annualized_simple_return_benchmark_middle.empty:
        return downward_volatility_benchmark_middle_seven_day_basis
    # 添加名称
    seven_day_annualized_simple_return_benchmark_middle.name = 'seven_day_annualized_simple_return_benchmark_middle'
    # 将数据进行拼接
    # 拼接后的列为'interpolate_net_value_benchmark_lower', 'interpolate_net_value_benchmark_upper','benchmark_type'
    use_data = pd.merge(seven_day_annualized_simple_return_benchmark_middle,
                        benchmark_daily_growth_database[['benchmark_type']],
                        left_index=True, right_index=True, how='left')
    """
    因为插值数据会往前算一天，作为第0天的初始净值。这时候业绩比较基准类型不存在
    所以，我们需要对这个第0天的业绩比较基准类型设置为第二行数据
    如果第二行数据也为空，说明业绩比较基准日期设置有问题，需要报错
    """
    # 如果拼接后为空（例如两边日期对不上），直接返回空结果，避免下面按位置取值越界
    if use_data.empty or 'benchmark_type' not in use_data.columns:
        return downward_volatility_benchmark_middle_seven_day_basis
    # 如果第0行数据为空
    if pd.isnull(use_data['benchmark_type'].values[0]):
        # 将第1行数据复制到第0行（只有一行数据时无处可取，保持为空）
        if len(use_data) > 1:
            use_data['benchmark_type'].values[0] = use_data['benchmark_type'].values[1]
    use_data.ffill(inplace=True)
    """
    因为数值型和利率型的处理方法是一样的，指数型的处理方法是不一样的
    所以为了方便额外增加一列映射，减少计算量
    """
    # 初始化映射字典
    benchmark_type_dict = {
        '单一数值型': '无波动类型', '范围型': '无波动类型',
        '单一利率型': '无波动类型', '范围利率型': '无波动类型',
        '条件型': '无波动类型',
        '单一债券指数型': '单一指数型', '范围债券指数型': '范围指数型',
        '单一股票指数型': '单一指数型', '范围股票指数型': '范围指数型',
        '未披露': '未披露', '不设置': '不设置'
    }
    # 创建新的一列
    use_data['benchmark_type_new'] = use_data['benchmark_type'].map(benchmark_type_dict)
    # 如果去重后只有"无波动率类型"
    if (use_data['benchmark_type_new'] == '无波动类型').all():
        # 获取产品成立日期、结束日期
        product_start_date = db_info.sub_product_start_date
        product_end_date = db_info.sub_product_end_date
        # 得到日期范围
        date_range = pd.date_range(start=product_start_date, end=product_end_date, freq='D')
        # 调整index
        downward_volatility_benchmark_middle_seven_day_basis = downward_volatility_benchmark_middle_seven_day_basis.reindex(date_range)
        # 直接赋值为0
        downward_volatility_benchmark_middle_seven_day_basis.fillna(0, inplace=True)
    # 如果是指数型
    # 如果年化单利收益率为空，则直接返回空结果
    if seven_day_annualized_simple_return_benchmark_middle is not None and not seven_day_annualized_simple_return_benchmark_middle.empty:
        # 获取产品成立日期、结束日期
        product_start_date = db_info.sub_product_start_date
        product_end_date = db_info.sub_product_end_date
        # 调整index
        downward_volatility_benchmark_middle_seven_day_basis = downward_volatility_benchmark_middle_seven_day_basis.reindex(
            pd.date_range(start=product_start_date, end=product_end_date, freq='D'))
        # 得到计算的内容
        data = seven_day_annualized_simple_return_benchmark_middle.copy()
        # 计算对应的波动率结果
        downward_volatility_benchmark_middle_seven_day_basis = Index_Calculate_Seven_Day_Basis_module.Calculate_Single_Index_DataFrame(
            db_info=db_info, seven_day_annualized_return=data, index_name='dvol')
        # 如果计算的有结果
        if downward_volatility_benchmark_middle_seven_day_basis is not None and not downward_volatility_benchmark_middle_seven_day_basis.empty:
            # 选取相应日期
            downward_volatility_benchmark_middle_seven_day_basis = downward_volatility_benchmark_middle_seven_day_basis.loc[
                                                          product_start_date:product_end_date, :].copy()
        # 修改列名
        downward_volatility_benchmark_middle_seven_day_basis.columns = \
            [x + '_benchmark_middle' for x in downward_volatility_benchmark_middle_seven_day_basis.columns]
        # """
        # 现在对结果进行最后处理，将所有无波动率范围内的波动率都设置为0
        # 这样的目的是避免单一数值型业绩比较基准的调整，也会产生相应的波动率结果。这个和直觉不一致
        # 这样调整的副作用是如果之前是指数型，后面是数值型，那么成立以来后面部分的波动率为0，只有当切换成为指数型的时候，
        # 才会有继续有正常的波动率结果
        # """
        # # 得到无波动率类型的筛选条件
        # mask = use_data['benchmark_type_new'] == '无波动类型'
        # # 得到对应的index
        # indices = use_data[mask].index
        # # 选取重叠的部分
        # common_indices = indices.intersection(downward_volatility_benchmark_middle_seven_day_basis.index)
        # # 步骤2：对 dfB 中这些索引的行进行操作
        # # 使用 .where()：条件为 isna() 的位置保留原值（即NaN），否则设为0
        # downward_volatility_benchmark_middle_seven_day_basis.loc[common_indices] = downward_volatility_benchmark_middle_seven_day_basis.loc[
        #     common_indices].where(downward_volatility_benchmark_middle_seven_day_basis.loc[common_indices].isna(), 0)
    return downward_volatility_benchmark_middle_seven_day_basis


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
        db_info = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            DataBase_Info_module.DataBaseInfo)(product_id=product_id)
        # 第二步，计算业绩比较基准的每日增长率
        use_text = 'daily_growth_benchmark'
        daily_growth_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Daily_Growth_Benchmark_module.Calculate_Daily_Growth_Benchmark)(db_info=db_info)
        # 第三步，计算业绩比较基准的累计收益率
        use_text = 'accumulated_return_benchmark'
        accumulated_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Return_Benchmark_module.Calculate_Accumulated_Return_Benchmark)(
            daily_growth_benchmark=daily_growth_benchmark)
        # 第四步，计算业绩比较基准插值净值数据
        use_text = 'interpolate_net_value_benchmark'
        interpolate_net_value_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Interpolate_Net_Value_Benchmark_module.Calculate_Interpolate_Net_Value_Benchmark)(
            accumulated_return_benchmark=accumulated_return_benchmark)
        # 第五步，计算业绩比较基准中枢的最大回撤
        use_text = 'max_drawdown_benchmark_middle'
        max_drawdown_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Max_Drawdown_Benchmark)(
            db_info=db_info, interpolate_net_value_benchmark=interpolate_net_value_benchmark)
        # 第六步，计算业绩比较基准年化单利收益率
        use_text = 'annualized_simple_return_benchmark'
        annualized_simple_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Annualized_Simple_Return_Benchmark_module.Calculate_Annualized_Simple_Return_Benchmark)(
            db_info=db_info, accumulated_return_benchmark=accumulated_return_benchmark)
        # 第七步，计算业绩比较基准中枢的近7日年化收益率
        use_text = 'seven_day_annualized_simple_return_benchmark_middle'
        seven_day_annualized_simple_return_benchmark_middle = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Seven_Day_Annualized_Simple_Return_Benchmark_Middle)(
            annualized_simple_return_benchmark=annualized_simple_return_benchmark)
        # 第八步，计算业绩比较基准中枢的波动率
        use_text = 'volatility_benchmark_middle_seven_day_basis'
        volatility_benchmark_middle_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Volatility_Benchmark_Middle_Seven_Day_Basis)(
            db_info=db_info,
            seven_day_annualized_simple_return_benchmark_middle=seven_day_annualized_simple_return_benchmark_middle)
        # 第九步，计算业绩比较基准中枢的下行波动率
        use_text = 'downward_volatility_benchmark_middle_seven_day_basis'
        downward_volatility_benchmark_middle_seven_day_basis = mydb_module.Try_Except2(
            use_dict=use_dict, text=use_text)(
            Calculate_Downward_Volatility_Benchmark_Middle_Seven_Day_Basis)(
            db_info=db_info, seven_day_annualized_simple_return_benchmark_middle= \
                seven_day_annualized_simple_return_benchmark_middle)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'daily_growth_benchmark': daily_growth_benchmark,
            'accumulated_return_benchmark': accumulated_return_benchmark,
            'interpolate_net_value_benchmark': interpolate_net_value_benchmark,
            'max_drawdown_benchmark': max_drawdown_benchmark,
            'annualized_simple_return_benchmark': annualized_simple_return_benchmark,
            'seven_day_annualized_simple_return_benchmark_middle': seven_day_annualized_simple_return_benchmark_middle,
            'volatility_benchmark_middle_seven_day_basis': volatility_benchmark_middle_seven_day_basis,
            'downward_volatility_benchmark_middle_seven_day_basis': downward_volatility_benchmark_middle_seven_day_basis,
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
    file_name = '业绩比较基准中枢计算指标错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '业绩比较基准调整1': '28f4a7e956da41dcb26664a24d3bd088',
            '业绩比较基准调整2': 'd90829eef92a4c78ac42ba248594bab5',
            '利率型业绩比较基准2': '4fb2adbba89341108338ad1ecb92d4cb',
            '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
