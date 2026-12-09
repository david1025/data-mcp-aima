"""
创建日期：2024年7月3日 22点05分
创建人：崔彦达

本模块用于计算业绩比较基准以7日年化收益率为基准的信息比率指标。
计算公式：信息比率 = (E(业绩比较基准7日年化单利超额收益率) - beta * E(市场7日年化单利超额收益率)) / Std(业绩比较基准7日年化单利收益率 - beta * 市场7日年化单利收益率)
                   = jensen_benchmark_seven_day_basis / tracking_error_benchmark_seven_day_basis

模块包含函数解读：
1、 Calculate_Information_Ratio_Benchmark_Seven_Day_Basis(db_info, jensen_benchmark_seven_day_basis: pd.DataFrame,
                                                          tracking_error_benchmark_seven_day_basis: pd.DataFrame)
    计算业绩比较基准以7日年化收益率为基准的信息比率指标。
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param jensen_benchmark_seven_day_basis: DataFrame, 包含了Alpha值，index是日期序列，columns包含了22列结果：
                ['seven_day_alpha_benchmark_lower', 'month_alpha_benchmark_lower', 'quarter_alpha_benchmark_lower',
                 'half_alpha_benchmark_lower', 'one_year_alpha_benchmark_lower', 'two_year_alpha_benchmark_lower',
                 'three_year_alpha_benchmark_lower', 'this_month_alpha_benchmark_lower', 'this_quarter_alpha_benchmark_lower',
                 'this_year_alpha_benchmark_lower', 'establishment_alpha_benchmark_lower',
                 'seven_day_alpha_benchmark_upper', 'month_alpha_benchmark_upper', 'quarter_alpha_benchmark_upper',
                 'half_alpha_benchmark_upper', 'one_year_alpha_benchmark_upper', 'two_year_alpha_benchmark_upper',
                 'three_year_alpha_benchmark_upper', 'this_month_alpha_benchmark_upper', 'this_quarter_alpha_benchmark_upper',
                 'this_year_alpha_benchmark_upper', 'establishment_alpha_benchmark_upper', ]
    :param tracking_error_benchmark_seven_day_basis: DataFrame, 业绩比较基准的跟踪误差Tracking Error，是基于7日年化单利收益率的，columns包含了22列结果：
            ['seven_day_tracking_error_benchmark_lower', 'month_tracking_error_benchmark_lower', 'quarter_tracking_error_benchmark_lower',
             'half_tracking_error_benchmark_lower', 'one_year_tracking_error_benchmark_lower', 'two_year_tracking_error_benchmark_lower',
             'three_year_tracking_error_benchmark_lower', 'this_month_tracking_error_benchmark_lower', 'this_quarter_tracking_error_benchmark_lower',
             'this_year_tracking_error_benchmark_lower', 'establishment_tracking_error_benchmark_lower',
             'seven_day_tracking_error_benchmark_upper', 'month_tracking_error_benchmark_upper', 'quarter_tracking_error_benchmark_upper',
             'half_tracking_error_benchmark_upper', 'one_year_tracking_error_benchmark_upper', 'two_year_tracking_error_benchmark_upper',
             'three_year_tracking_error_benchmark_upper', 'this_month_tracking_error_benchmark_upper', 'this_quarter_tracking_error_benchmark_upper',
             'this_year_tracking_error_benchmark_upper', 'establishment_tracking_error_benchmark_upper']
    :return: DataFrame, 业绩比较基准以7日年化单利收益率为基准的信息比率，columns包含了22列结果：
            ['seven_day_information_ratio_benchmark_lower', 'month_information_ratio_benchmark_lower', 'quarter_information_ratio_benchmark_lower',
             'half_information_ratio_benchmark_lower', 'one_year_information_ratio_benchmark_lower', 'two_year_information_ratio_benchmark_lower',
             'three_year_information_ratio_benchmark_lower', 'this_month_information_ratio_benchmark_lower', 'this_quarter_information_ratio_benchmark_lower',
             'this_year_information_ratio_benchmark_lower', 'establishment_information_ratio_benchmark_lower',
             'seven_day_information_ratio_benchmark_upper', 'month_information_ratio_benchmark_upper', 'quarter_information_ratio_benchmark_upper',
             'half_information_ratio_benchmark_upper', 'one_year_information_ratio_benchmark_upper', 'two_year_information_ratio_benchmark_upper',
             'three_year_information_ratio_benchmark_upper', 'this_month_information_ratio_benchmark_upper', 'this_quarter_information_ratio_benchmark_upper',
             'this_year_information_ratio_benchmark_upper', 'establishment_information_ratio_benchmark_upper',]

2、 Main_Mode(product_ids, savefile, savename)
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
# 导入业绩比较基准每日增长率模块
import Daily_Growth_Benchmark_module
# 导入业绩比较基准的累计收益率模块
import Accumulated_Return_Benchmark_module
# 导入业绩比较基准的年化收益率模块
import Annualized_Simple_Return_Benchmark_module
# 导入超额年化单利收益率模块
import Excess_Return_module
# 导入业绩比较基准的超额收益率模块
import Excess_Return_Benchmark_module
# 导入beta计算模块
import Beta_Benchmark_Seven_Day_Basis_module
# 导入业绩比较基准的jensen指数模块
import Jensen_Benchmark_Seven_Day_Basis_module
# 导入业绩比较基准的tracking error计算模块
import Tracking_Error_Benchmark_Seven_Day_Basis_module


def Calculate_Information_Ratio_Benchmark_Block_Seven_Day_Basis(db_info: DataBase_Info_module.DataBaseInfo,
                                                                benchmark_type: str, columns_list: list,
                                                                jensen_benchmark_seven_day_basis: pd.DataFrame,
                                                                tracking_error_benchmark_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    计算业绩比较基准以7日年化收益率为基准的信息比率指标。
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param benchmark_type: str, 业绩比较基准类型
    :param columns_list: list, 列表列名
    :param jensen_benchmark_seven_day_basis: DataFrame, 包含了Alpha值，index是日期序列，columns包含了22列结果：
                ['seven_day_alpha_benchmark_lower', 'month_alpha_benchmark_lower', 'quarter_alpha_benchmark_lower',
                 'half_alpha_benchmark_lower', 'one_year_alpha_benchmark_lower', 'two_year_alpha_benchmark_lower',
                 'three_year_alpha_benchmark_lower', 'this_month_alpha_benchmark_lower', 'this_quarter_alpha_benchmark_lower',
                 'this_year_alpha_benchmark_lower', 'establishment_alpha_benchmark_lower',
                 'seven_day_alpha_benchmark_upper', 'month_alpha_benchmark_upper', 'quarter_alpha_benchmark_upper',
                 'half_alpha_benchmark_upper', 'one_year_alpha_benchmark_upper', 'two_year_alpha_benchmark_upper',
                 'three_year_alpha_benchmark_upper', 'this_month_alpha_benchmark_upper', 'this_quarter_alpha_benchmark_upper',
                 'this_year_alpha_benchmark_upper', 'establishment_alpha_benchmark_upper', ]
    :param tracking_error_benchmark_seven_day_basis: DataFrame, 业绩比较基准的跟踪误差Tracking Error，是基于7日年化单利收益率的，columns包含了22列结果：
            ['seven_day_tracking_error_benchmark_lower', 'month_tracking_error_benchmark_lower', 'quarter_tracking_error_benchmark_lower',
             'half_tracking_error_benchmark_lower', 'one_year_tracking_error_benchmark_lower', 'two_year_tracking_error_benchmark_lower',
             'three_year_tracking_error_benchmark_lower', 'this_month_tracking_error_benchmark_lower', 'this_quarter_tracking_error_benchmark_lower',
             'this_year_tracking_error_benchmark_lower', 'establishment_tracking_error_benchmark_lower',
             'seven_day_tracking_error_benchmark_upper', 'month_tracking_error_benchmark_upper', 'quarter_tracking_error_benchmark_upper',
             'half_tracking_error_benchmark_upper', 'one_year_tracking_error_benchmark_upper', 'two_year_tracking_error_benchmark_upper',
             'three_year_tracking_error_benchmark_upper', 'this_month_tracking_error_benchmark_upper', 'this_quarter_tracking_error_benchmark_upper',
             'this_year_tracking_error_benchmark_upper', 'establishment_tracking_error_benchmark_upper']
    :return: DataFrame, 业绩比较基准以7日年化单利收益率为基准的信息比率，columns包含了22列结果：
            ['seven_day_information_ratio_benchmark_lower', 'month_information_ratio_benchmark_lower', 'quarter_information_ratio_benchmark_lower',
             'half_information_ratio_benchmark_lower', 'one_year_information_ratio_benchmark_lower', 'two_year_information_ratio_benchmark_lower',
             'three_year_information_ratio_benchmark_lower', 'this_month_information_ratio_benchmark_lower', 'this_quarter_information_ratio_benchmark_lower',
             'this_year_information_ratio_benchmark_lower', 'establishment_information_ratio_benchmark_lower',
             'seven_day_information_ratio_benchmark_upper', 'month_information_ratio_benchmark_upper', 'quarter_information_ratio_benchmark_upper',
             'half_information_ratio_benchmark_upper', 'one_year_information_ratio_benchmark_upper', 'two_year_information_ratio_benchmark_upper',
             'three_year_information_ratio_benchmark_upper', 'this_month_information_ratio_benchmark_upper', 'this_quarter_information_ratio_benchmark_upper',
             'this_year_information_ratio_benchmark_upper', 'establishment_information_ratio_benchmark_upper',]
    """
    # 初始化结果DataFrame
    information_ratio_benchmark_seven_day_basis = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 判断是否有数据
    jensen_benchmark_seven_day_basis_empty = jensen_benchmark_seven_day_basis is None or jensen_benchmark_seven_day_basis.empty
    tracking_error_benchmark_seven_day_basis_empty = tracking_error_benchmark_seven_day_basis is None or tracking_error_benchmark_seven_day_basis.empty
    # 如果没有数据
    if jensen_benchmark_seven_day_basis_empty or tracking_error_benchmark_seven_day_basis_empty:
        # 直接返回空结果
        return information_ratio_benchmark_seven_day_basis
    """
    第一步，根据业绩比较基准类型，判断不计算的情况
    """
    # 根据业绩比较基准类型进行区分
    # 如果是数值型、利率型、未披露
    if benchmark_type in (None, '未披露', '不设置', '无波动类型'):
        # 直接返回空结果
        return information_ratio_benchmark_seven_day_basis
    # 如果不是
    else:
        """
        第二步，计算业绩比较基准下限的信息比率
        """
        # 如果跟踪误差为0，则直接替换为空值，避免后续除不尽
        tracking_error_benchmark_seven_day_basis = tracking_error_benchmark_seven_day_basis.replace(0, np.nan)
        # 初始化期限列表
        period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year', 'three_year', 'this_month',
                       'this_quarter', 'this_year', 'establishment']
        # 循环计算信息比率
        for period in period_list:
            # 得到对应的列名
            column_name = '{}_information_ratio_benchmark_lower'.format(period)
            jensen_column_name = '{}_alpha_benchmark_lower'.format(period)
            tracking_error_column_name = '{}_tracking_error_benchmark_lower'.format(period)
            # 计算信息比率
            information_ratio_benchmark_seven_day_basis[column_name] = \
                jensen_benchmark_seven_day_basis[jensen_column_name] \
                / tracking_error_benchmark_seven_day_basis[tracking_error_column_name]
        """
        第三步，根据业绩比较基准类型，计算业绩比较基准上限的信息比率
        """
        # 如果是单一指数型的
        if benchmark_type == '单一指数型':
            # 开始对列名进行循环
            for column_name_lower in columns_list[:11]:
                # 得到业绩比较基准上限的列名
                column_name_upper = column_name_lower.replace('_lower', '_upper')
                # 计算结果
                information_ratio_benchmark_seven_day_basis[column_name_upper] = \
                    information_ratio_benchmark_seven_day_basis[column_name_lower]
        # 如果是范围型
        elif benchmark_type == '范围指数型':
            # 循环计算信息比率
            for period in period_list:
                # 得到对应的列名
                column_name = '{}_information_ratio_benchmark_upper'.format(period)
                jensen_column_name = '{}_alpha_benchmark_upper'.format(period)
                tracking_error_column_name = '{}_tracking_error_benchmark_upper'.format(period)
                # 计算信息比率
                information_ratio_benchmark_seven_day_basis[column_name] = \
                    jensen_benchmark_seven_day_basis[jensen_column_name] \
                    / tracking_error_benchmark_seven_day_basis[tracking_error_column_name]
        # 如果是其他
        else:
            raise ValueError('错误内容：业绩比较基准类型错误，出现了未知类型！具体为{}\n'
                             '报错位置：请检查Jensen_Benchmark_Seven_Day_Basis_module.py中Calculate_Beta_Benchmark_Seven_Day_Basis函数！\n'
                             '问题产品：{}'.format(benchmark_type, db_info.product_id))
        # 最后调整格式
        information_ratio_benchmark_seven_day_basis = information_ratio_benchmark_seven_day_basis.astype('float')
        # 最后返回结果
        return information_ratio_benchmark_seven_day_basis


def Calculate_Information_Ratio_Benchmark_Seven_Day_Basis(db_info: DataBase_Info_module.DataBaseInfo,
                                                          jensen_benchmark_seven_day_basis: pd.DataFrame,
                                                          tracking_error_benchmark_seven_day_basis: pd.DataFrame,
                                                          show: bool = False) -> pd.DataFrame:
    """
    计算业绩比较基准以7日年化收益率为基准的信息比率指标。
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param jensen_benchmark_seven_day_basis: DataFrame, 包含了Alpha值，index是日期序列，columns包含了22列结果：
                ['seven_day_alpha_benchmark_lower', 'month_alpha_benchmark_lower', 'quarter_alpha_benchmark_lower', 
                 'half_alpha_benchmark_lower', 'one_year_alpha_benchmark_lower', 'two_year_alpha_benchmark_lower', 
                 'three_year_alpha_benchmark_lower', 'this_month_alpha_benchmark_lower', 'this_quarter_alpha_benchmark_lower',
                 'this_year_alpha_benchmark_lower', 'establishment_alpha_benchmark_lower',
                 'seven_day_alpha_benchmark_upper', 'month_alpha_benchmark_upper', 'quarter_alpha_benchmark_upper', 
                 'half_alpha_benchmark_upper', 'one_year_alpha_benchmark_upper', 'two_year_alpha_benchmark_upper', 
                 'three_year_alpha_benchmark_upper', 'this_month_alpha_benchmark_upper', 'this_quarter_alpha_benchmark_upper',
                 'this_year_alpha_benchmark_upper', 'establishment_alpha_benchmark_upper', ]
    :param tracking_error_benchmark_seven_day_basis: DataFrame, 业绩比较基准的跟踪误差Tracking Error，是基于7日年化单利收益率的，columns包含了22列结果：
            ['seven_day_tracking_error_benchmark_lower', 'month_tracking_error_benchmark_lower', 'quarter_tracking_error_benchmark_lower', 
             'half_tracking_error_benchmark_lower', 'one_year_tracking_error_benchmark_lower', 'two_year_tracking_error_benchmark_lower', 
             'three_year_tracking_error_benchmark_lower', 'this_month_tracking_error_benchmark_lower', 'this_quarter_tracking_error_benchmark_lower',
             'this_year_tracking_error_benchmark_lower', 'establishment_tracking_error_benchmark_lower',
             'seven_day_tracking_error_benchmark_upper', 'month_tracking_error_benchmark_upper', 'quarter_tracking_error_benchmark_upper', 
             'half_tracking_error_benchmark_upper', 'one_year_tracking_error_benchmark_upper', 'two_year_tracking_error_benchmark_upper', 
             'three_year_tracking_error_benchmark_upper', 'this_month_tracking_error_benchmark_upper', 'this_quarter_tracking_error_benchmark_upper',
             'this_year_tracking_error_benchmark_upper', 'establishment_tracking_error_benchmark_upper']
    :param show: bool, 是否展示
    :return: DataFrame, 业绩比较基准以7日年化单利收益率为基准的信息比率，columns包含了22列结果：
            ['seven_day_information_ratio_benchmark_lower', 'month_information_ratio_benchmark_lower', 'quarter_information_ratio_benchmark_lower', 
             'half_information_ratio_benchmark_lower', 'one_year_information_ratio_benchmark_lower', 'two_year_information_ratio_benchmark_lower', 
             'three_year_information_ratio_benchmark_lower', 'this_month_information_ratio_benchmark_lower', 'this_quarter_information_ratio_benchmark_lower',
             'this_year_information_ratio_benchmark_lower', 'establishment_information_ratio_benchmark_lower',
             'seven_day_information_ratio_benchmark_upper', 'month_information_ratio_benchmark_upper', 'quarter_information_ratio_benchmark_upper', 
             'half_information_ratio_benchmark_upper', 'one_year_information_ratio_benchmark_upper', 'two_year_information_ratio_benchmark_upper', 
             'three_year_information_ratio_benchmark_upper', 'this_month_information_ratio_benchmark_upper', 'this_quarter_information_ratio_benchmark_upper',
             'this_year_information_ratio_benchmark_upper', 'establishment_information_ratio_benchmark_upper',]
    """
    # 初始化列名列表
    columns_list = ['seven_day_information_ratio_benchmark', 'month_information_ratio_benchmark',
                    'quarter_information_ratio_benchmark', 'half_information_ratio_benchmark',
                    'one_year_information_ratio_benchmark', 'two_year_information_ratio_benchmark',
                    'three_year_information_ratio_benchmark', 'this_month_information_ratio_benchmark',
                    'this_quarter_information_ratio_benchmark', 'this_year_information_ratio_benchmark',
                    'establishment_information_ratio_benchmark']
    columns_list1 = [x + '_lower' for x in columns_list]
    columns_list2 = [x + '_upper' for x in columns_list]
    # 初始化结果DataFrame
    information_ratio_benchmark_seven_day_basis = mydb_module.Return_Empty_Result(
        columns_list=columns_list1 + columns_list2)
    # 判断是否有数据
    jensen_benchmark_seven_day_basis_empty = jensen_benchmark_seven_day_basis is None or jensen_benchmark_seven_day_basis.empty
    tracking_error_benchmark_seven_day_basis_empty = tracking_error_benchmark_seven_day_basis is None or tracking_error_benchmark_seven_day_basis.empty
    # 如果没有数据
    if jensen_benchmark_seven_day_basis_empty or tracking_error_benchmark_seven_day_basis_empty:
        # 直接返回空结果
        return information_ratio_benchmark_seven_day_basis
    # 得到业绩比较基准数据库的每日增长率
    benchmark_daily_growth_database = db_info.Get_Benchmark_Daily_Growth_DataBase()
    # 将数据进行拼接
    # 拼接后的列为'interpolate_net_value_benchmark_lower', 'interpolate_net_value_benchmark_upper','benchmark_type'
    use_data = pd.merge(jensen_benchmark_seven_day_basis,
                        benchmark_daily_growth_database[['benchmark_type']],
                        left_index=True, right_index=True, how='left')
    """
    因为插值数据会往前算一天，作为第0天的初始净值。这时候业绩比较基准类型不存在
    所以，我们需要对这个第0天的业绩比较基准类型设置为第二行数据
    如果第二行数据也为空，说明业绩比较基准日期设置有问题，需要报错
    """
    # 如果第0行数据为空
    if pd.isnull(use_data['benchmark_type'].values[0]):
        # 将第1行数据复制到第0行
        use_data['benchmark_type'].values[0] = use_data['benchmark_type'].values[1]
    # 然后内部向后填充，将benchmark_type填充到所有日期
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
        return information_ratio_benchmark_seven_day_basis
    """
    第二步，计算业绩比较基准下限的信息比率
    """
    # 如果跟踪误差为0，则直接替换为空值，避免后续除不尽
    tracking_error_benchmark_seven_day_basis = tracking_error_benchmark_seven_day_basis.replace(0, np.nan)
    # 初始化期限列表
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year', 'three_year', 'this_month',
                   'this_quarter', 'this_year', 'establishment']
    # 循环计算信息比率
    for period in period_list:
        # 得到对应的列名
        column_name = '{}_information_ratio_benchmark_lower'.format(period)
        jensen_column_name = '{}_alpha_benchmark_lower'.format(period)
        tracking_error_column_name = '{}_tracking_error_benchmark_lower'.format(period)
        # 计算信息比率
        information_ratio_benchmark_seven_day_basis[column_name] = \
            jensen_benchmark_seven_day_basis[jensen_column_name] \
            / tracking_error_benchmark_seven_day_basis[tracking_error_column_name]
    """
    第三步，根据业绩比较基准类型，计算业绩比较基准上限的信息比率
    """
    # 循环计算信息比率
    for period in period_list:
        # 得到对应的列名
        column_name = '{}_information_ratio_benchmark_upper'.format(period)
        jensen_column_name = '{}_alpha_benchmark_upper'.format(period)
        tracking_error_column_name = '{}_tracking_error_benchmark_upper'.format(period)
        # 计算信息比率
        information_ratio_benchmark_seven_day_basis[column_name] = \
            jensen_benchmark_seven_day_basis[jensen_column_name] \
            / tracking_error_benchmark_seven_day_basis[tracking_error_column_name]
    # 最后调整格式
    information_ratio_benchmark_seven_day_basis = information_ratio_benchmark_seven_day_basis.astype('float')
    """
    现在对结果进行最后处理，将所有无波动范围内的information_ratio都设置为空
    这样的目的是避免单一数值型业绩比较基准的调整，也会产生相应的information_ratio结果。这个和直觉不一致
    这样调整的副作用是如果之前是指数型，后面是数值型，那么成立以来后面部分的information_ratio为空，只有当切换成为指数型的时候，
    才会有继续有正常的information_ratio结果
    """
    # 得到无波动率类型的筛选条件
    mask = use_data['benchmark_type_new'] == '无波动类型'
    # 得到对应的index
    indices = use_data[mask].index
    # 选取重叠的部分
    common_indices = indices.intersection(information_ratio_benchmark_seven_day_basis.index)
    # 步骤2：对 dfB 中这些索引的行进行操作
    # 使用 .where()：条件为 isna() 的位置保留原值（即NaN），否则设为0
    information_ratio_benchmark_seven_day_basis.loc[common_indices] = information_ratio_benchmark_seven_day_basis.loc[
        common_indices].where(
        information_ratio_benchmark_seven_day_basis.loc[common_indices].isna(), np.nan)
    # 后面去掉所有的空行
    information_ratio_benchmark_seven_day_basis.dropna(how='all', inplace=True)
    # 最后返回结果
    return information_ratio_benchmark_seven_day_basis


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
        # 第四步，计算业绩比较基准的年化收益率
        use_text = 'annualized_simple_return_benchmark'
        annualized_simple_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Annualized_Simple_Return_Benchmark_module.Calculate_Annualized_Simple_Return_Benchmark)(
            db_info=db_info, accumulated_return_benchmark=accumulated_return_benchmark)
        # 第五步，计算业绩比较基准的7日年化收益率的超额收益率
        use_text = 'seven_day_annualized_simple_excess_return_benchmark'
        seven_day_annualized_simple_excess_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_Benchmark_module.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Benchmark)(
            db_info=db_info, annualized_simple_return_benchmark=annualized_simple_return_benchmark)
        # 第六步，计算7日年化收益率的市场超额收益率
        use_text = 'seven_day_annualized_simple_excess_return_market'
        seven_day_annualized_simple_excess_return_market = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market)(
            db_info=db_info)
        # 第七步，计算业绩比较基准的beta指标
        use_text = 'beta_benchmark_seven_day_basis'
        beta_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Beta_Benchmark_Seven_Day_Basis_module.Calculate_Beta_Benchmark_Seven_Day_Basis)(
            db_info=db_info,
            seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 第八步，计算业绩比较基准的7日年化收益率不同统计周期的均值
        use_text = 'annualized_simple_mean_excess_return_benchmark'
        annualized_simple_mean_excess_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_Benchmark_module.Calculate_Annualized_Simple_Mean_Excess_Return_Benchmark)(
            db_info=db_info,
            seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark)
        # 第九步，计算市场超额收益率的均值
        use_text = 'annualized_simple_mean_excess_return_market'
        annualized_simple_mean_excess_return_market = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Annualized_Mean_Excess_Return)(
            db_info=db_info, seven_day_annualized_excess_return=seven_day_annualized_simple_excess_return_market)
        # 第十步，计算业绩比较基准的Jensen结果
        use_text = 'jensen_benchmark_seven_day_basis'
        jensen_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Jensen_Benchmark_Seven_Day_Basis_module.Calculate_Jensen_Benchmark_Seven_Day_Basis)(
            db_info=db_info, beta_benchmark_seven_day_basis=beta_benchmark_seven_day_basis,
            annualized_simple_mean_excess_return_benchmark=annualized_simple_mean_excess_return_benchmark,
            annualized_simple_mean_excess_return_market=annualized_simple_mean_excess_return_market)
        # 第十一步，计算业绩比较基准的Tracking_Error跟踪误差
        use_text = 'tracking_error_benchmark_seven_day_basis'
        tracking_error_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Tracking_Error_Benchmark_Seven_Day_Basis_module.Calculate_Tracking_Error_Benchmark_Seven_Day_Basis)(
            db_info=db_info, beta_benchmark_seven_day_basis=beta_benchmark_seven_day_basis,
            seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 第十二步，计算业绩比较基准的信息比率
        use_text = 'information_ratio_benchmark_seven_day_basis'
        information_ratio_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Information_Ratio_Benchmark_Seven_Day_Basis)(
            db_info=db_info, jensen_benchmark_seven_day_basis=jensen_benchmark_seven_day_basis,
            tracking_error_benchmark_seven_day_basis=tracking_error_benchmark_seven_day_basis)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'daily_growth_benchmark': daily_growth_benchmark,
            'accumulated_return_benchmark': accumulated_return_benchmark,
            'annualized_simple_return_benchmark': annualized_simple_return_benchmark,
            'seven_day_annualized_simple_excess_return_benchmark': seven_day_annualized_simple_excess_return_benchmark,
            'beta_benchmark_seven_day_basis': beta_benchmark_seven_day_basis,
            'annualized_simple_mean_excess_return_benchmark': annualized_simple_mean_excess_return_benchmark,
            'annualized_simple_mean_excess_return_market': annualized_simple_mean_excess_return_market,
            'jensen_benchmark_seven_day_basis': jensen_benchmark_seven_day_basis,
            'tracking_error_benchmark_seven_day_basis': tracking_error_benchmark_seven_day_basis,
            'information_ratio_benchmark_seven_day_basis': information_ratio_benchmark_seven_day_basis,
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
    file_name = '业绩比较基准7日年化单利收益率的信息比率指标计算错误列表'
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
            # '结果太大的一般理财1':'6bc0f848108b4ae4975176d7cd42af3e',
            # '尝试读取空字符的一般理财1': '02ef02ad4bac4966a3da76e2768ed220',
            # '净值全部为空的一般理财': '002a08376cdc42388163c163e5fbc3ac',
            # '更新较慢并且有异常值': '8c6434ed23fb434ab5d16f81e1d70231',
            # '计算特别慢的一般理财1': 'odd3317e014a4e2690187728ce86e737',
            # 'index没有年份的一般理财': '0c3f825c75e64afea931708f8ca47f87',
            # 'index出现空值的理财1': '94fa72ac3a164fd0a50cadb7eed9ac69',
            # '出现重复index的理财1': '856bd581f97940dc98d5c337048704b4',
            # '出现净值更早的一般理财1': '10f9a34aba76497fa3310d995dca81c7',
            # '固定收益类一般理财1': '0030a5c98fc843839833f59d498aad34',
            # '现金管理类一般理财1': '4fb2adbba89341108338ad1ecb92d4cb',
            # '业绩比较基准在数值型和范围型调整': 'd567ed4be34b4ac6a5a13eb48cc8f2b3',
            # '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            # '利率型业绩比较基准2': '4fb2adbba89341108338ad1ecb92d4cb',
            # '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            # '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            # '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            # '条件型业绩比较基准1': 'jg2c00a0c7872041b5b44266f9fc857e72',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
