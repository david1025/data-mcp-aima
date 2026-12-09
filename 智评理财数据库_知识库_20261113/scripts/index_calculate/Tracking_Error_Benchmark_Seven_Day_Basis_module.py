"""
创建日期：2024年7月3日 16点52分
创建人：崔彦达

本模块用于计算业绩比较基准基于7日年化收益率的跟踪误差

模块包含函数解读：
1、 Calculate_Tracking_Error_Benchmark_Seven_Day_Basis(beta_benchmark_seven_day_basis: pd.DataFrame,
                                                       seven_day_annualized_simple_excess_return_benchmark: pd.DataFrame,
                                                       seven_day_annualized_simple_excess_return_market: pd.DataFrame)
    :param beta_benchmark_seven_day_basis:DataFrame, 业绩比较基准的beta值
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
    :param seven_day_annualized_simple_excess_return_benchmark: DataFrame, 业绩比较基准上下限的7日年化单利超额收益率，index是日期序列，columns包含了2列结果：
                                        ['seven_day_annualized_simple_excess_return_benchmark_lower',
                                         'seven_day_annualized_simple_excess_return_benchmark_upper']
    :param seven_day_annualized_simple_excess_return_market: Series, 列名为seven_day_annualized_simple_return
    :return:  DataFrame, 业绩比较基准的跟踪误差Tracking Error，是基于7日年化单利收益率的，columns包含了22列结果：
            ['seven_day_tracking_error_benchmark_lower', 'month_tracking_error_benchmark_lower', 'quarter_tracking_error_benchmark_lower',
             'half_tracking_error_benchmark_lower', 'one_year_tracking_error_benchmark_lower', 'two_year_tracking_error_benchmark_lower',
             'three_year_tracking_error_benchmark_lower', 'this_month_tracking_error_benchmark_lower', 'this_quarter_tracking_error_benchmark_lower',
             'this_year_tracking_error_benchmark_lower', 'establishment_tracking_error_benchmark_lower',
             'seven_day_tracking_error_benchmark_upper', 'month_tracking_error_benchmark_upper', 'quarter_tracking_error_benchmark_upper',
             'half_tracking_error_benchmark_upper', 'one_year_tracking_error_benchmark_upper', 'two_year_tracking_error_benchmark_upper',
             'three_year_tracking_error_benchmark_upper', 'this_month_tracking_error_benchmark_upper', 'this_quarter_tracking_error_benchmark_upper',
             'this_year_tracking_error_benchmark_upper', 'establishment_tracking_error_benchmark_upper']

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
import Beta_Seven_Day_Basis_module
# 导入业绩比较基准的beta值模块
import Beta_Benchmark_Seven_Day_Basis_module
# 导入tracking error计算模块
import Tracking_Error_Seven_Day_Basis_module


def Calculate_Tracking_Error_Benchmark_Seven_Day_Basis(db_info: DataBase_Info_module.DataBaseInfo,
                                                       beta_benchmark_seven_day_basis: pd.DataFrame,
                                                       seven_day_annualized_simple_excess_return_benchmark: pd.DataFrame,
                                                       seven_day_annualized_simple_excess_return_market: pd.DataFrame,
                                                       show: bool = False) -> pd.DataFrame:
    """
    计算业绩比较基准的跟踪误差Tracking Error，是基于7日年化单利收益率的
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param beta_benchmark_seven_day_basis:DataFrame, 业绩比较基准的beta值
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
    :param seven_day_annualized_simple_excess_return_benchmark: DataFrame, 业绩比较基准上下限的7日年化单利超额收益率，index是日期序列，columns包含了2列结果：
                                        ['seven_day_annualized_simple_excess_return_benchmark_lower',
                                         'seven_day_annualized_simple_excess_return_benchmark_upper']
    :param seven_day_annualized_simple_excess_return_market: Series, 列名为seven_day_annualized_simple_return
    :param show: bool, 是否展示
    :return: DataFrame, 业绩比较基准的跟踪误差Tracking Error，是基于7日年化单利收益率的，columns包含了22列结果：
            ['seven_day_tracking_error_benchmark_lower', 'month_tracking_error_benchmark_lower', 'quarter_tracking_error_benchmark_lower',
             'half_tracking_error_benchmark_lower', 'one_year_tracking_error_benchmark_lower', 'two_year_tracking_error_benchmark_lower',
             'three_year_tracking_error_benchmark_lower', 'this_month_tracking_error_benchmark_lower', 'this_quarter_tracking_error_benchmark_lower',
             'this_year_tracking_error_benchmark_lower', 'establishment_tracking_error_benchmark_lower',
             'seven_day_tracking_error_benchmark_upper', 'month_tracking_error_benchmark_upper', 'quarter_tracking_error_benchmark_upper',
             'half_tracking_error_benchmark_upper', 'one_year_tracking_error_benchmark_upper', 'two_year_tracking_error_benchmark_upper',
             'three_year_tracking_error_benchmark_upper', 'this_month_tracking_error_benchmark_upper', 'this_quarter_tracking_error_benchmark_upper',
             'this_year_tracking_error_benchmark_upper', 'establishment_tracking_error_benchmark_upper']
    """
    # 初始化列名列表
    columns_list = ['seven_day_tracking_error_benchmark', 'month_tracking_error_benchmark',
                    'quarter_tracking_error_benchmark', 'half_tracking_error_benchmark',
                    'one_year_tracking_error_benchmark', 'two_year_tracking_error_benchmark',
                    'three_year_tracking_error_benchmark', 'this_month_tracking_error_benchmark',
                    'this_quarter_tracking_error_benchmark', 'this_year_tracking_error_benchmark',
                    'establishment_tracking_error_benchmark']
    columns_list1 = [x + '_lower' for x in columns_list]
    columns_list2 = [x + '_upper' for x in columns_list]
    # 初始化结果
    tracking_error_benchmark_seven_day_basis = mydb_module.Return_Empty_Result(
        columns_list=columns_list1 + columns_list2)
    # 判断是否为空
    beta_benchmark_seven_day_basis_empty = beta_benchmark_seven_day_basis is None or beta_benchmark_seven_day_basis.empty
    seven_day_annualized_simple_excess_return_benchmark_empty = seven_day_annualized_simple_excess_return_benchmark is None or seven_day_annualized_simple_excess_return_benchmark.empty
    seven_day_annualized_simple_excess_return_market_empty = seven_day_annualized_simple_excess_return_market is None or seven_day_annualized_simple_excess_return_market.empty
    # 如果为空
    if beta_benchmark_seven_day_basis_empty or seven_day_annualized_simple_excess_return_benchmark_empty \
            or seven_day_annualized_simple_excess_return_market_empty:
        # 返回空结果
        return tracking_error_benchmark_seven_day_basis
    # 得到业绩比较基准数据库的每日增长率
    benchmark_daily_growth_database = db_info.Get_Benchmark_Daily_Growth_DataBase()
    # 将数据进行拼接
    # 拼接后的列为'interpolate_net_value_benchmark_lower', 'interpolate_net_value_benchmark_upper','benchmark_type'
    use_data = pd.merge(seven_day_annualized_simple_excess_return_benchmark,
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
        return tracking_error_benchmark_seven_day_basis
    # 设置需要的业绩比基准的beta列名
    beta_benchmark_lower_columns = ['seven_day_beta_benchmark_lower', 'month_beta_benchmark_lower',
                                    'quarter_beta_benchmark_lower',
                                    'half_beta_benchmark_lower', 'one_year_beta_benchmark_lower',
                                    'two_year_beta_benchmark_lower',
                                    'three_year_beta_benchmark_lower', 'this_month_beta_benchmark_lower',
                                    'this_quarter_beta_benchmark_lower', 'this_year_beta_benchmark_lower',
                                    'establishment_beta_benchmark_lower']
    """
    第二步，计算业绩比较基准下限的跟踪误差
    """
    # 选取业绩比较基准下限的7日年化单利超额收益率
    seven_day_annualized_simple_excess_return_benchmark_lower = \
        seven_day_annualized_simple_excess_return_benchmark[
            'seven_day_annualized_simple_excess_return_benchmark_lower'].copy()
    # 如果业绩比较基准下限为空
    if seven_day_annualized_simple_excess_return_benchmark_lower is None or seven_day_annualized_simple_excess_return_benchmark_lower.empty:
        # 设置为空结果
        tracking_error_benchmark_lower = mydb_module.Return_Empty_Result(columns_list=columns_list1)
    # 如果不为空
    else:
        # 选取业绩比较基准下限的beta值
        beta_benchmark_lower = beta_benchmark_seven_day_basis[beta_benchmark_lower_columns].copy()
        # 调整列名
        beta_benchmark_lower.columns = [x.replace('_benchmark_lower', '') for x in beta_benchmark_lower.columns]
        # 然后跟踪误差
        tracking_error_benchmark_lower = Tracking_Error_Seven_Day_Basis_module.Calculate_Tracking_Error_Seven_Day_Basis(
            beta_seven_day_basis=beta_benchmark_lower,
            seven_day_annualized_excess_return=seven_day_annualized_simple_excess_return_benchmark_lower,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 调整列名
        tracking_error_benchmark_lower.columns = [x + '_benchmark_lower' for x in
                                                 tracking_error_benchmark_lower.columns]
    """
    第三步，根据业绩比较基准类型，计算业绩比较基准上限的跟踪误差
    """
    # 选取业绩比较基准上限的7日年化单利超额收益率
    seven_day_annualized_simple_excess_return_benchmark_upper = \
        seven_day_annualized_simple_excess_return_benchmark[
            'seven_day_annualized_simple_excess_return_benchmark_upper'].copy()
    # 如果业绩比较基准上限为空
    if seven_day_annualized_simple_excess_return_benchmark_upper is None or seven_day_annualized_simple_excess_return_benchmark_upper.empty:
        # 设置为空结果
        tracking_error_benchmark_upper = mydb_module.Return_Empty_Result(columns_list=columns_list2)
    # 如果不为空
    else:
        # 选取业绩比较基准上限的beta列名
        beta_benchmark_upper_columns = [x.replace('_lower', '_upper') for x in beta_benchmark_lower_columns]
        # 选取业绩比较基准上限的beta值
        beta_benchmark_upper = beta_benchmark_seven_day_basis[beta_benchmark_upper_columns].copy()
        # 调整列名
        beta_benchmark_upper.columns = [x.replace('_benchmark_upper', '') for x in beta_benchmark_upper.columns]
        # 然后计算跟踪误差
        tracking_error_benchmark_upper = Tracking_Error_Seven_Day_Basis_module.Calculate_Tracking_Error_Seven_Day_Basis(
            beta_seven_day_basis=beta_benchmark_upper,
            seven_day_annualized_excess_return=seven_day_annualized_simple_excess_return_benchmark_upper,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 调整列名
        tracking_error_benchmark_upper.columns = [x + '_benchmark_upper' for x in
                                                 tracking_error_benchmark_upper.columns]
    # 最后合并结果
    tracking_error_benchmark_seven_day_basis = pd.concat(
        [tracking_error_benchmark_lower, tracking_error_benchmark_upper], axis=1)
    # 调整格式
    tracking_error_benchmark_seven_day_basis = tracking_error_benchmark_seven_day_basis.astype('float')
    """
    现在对结果进行最后处理，将所有无波动范围内的tracking_error都设置为空
    这样的目的是避免单一数值型业绩比较基准的调整，也会产生相应的tracking_error结果。这个和直觉不一致
    这样调整的副作用是如果之前是指数型，后面是数值型，那么成立以来后面部分的tracking_error为空，只有当切换成为指数型的时候，
    才会有继续有正常的tracking_error结果
    """
    # 得到无波动率类型的筛选条件
    mask = use_data['benchmark_type_new'] == '无波动类型'
    # 得到对应的index
    indices = use_data[mask].index
    # 选取重叠的部分
    common_indices = indices.intersection(tracking_error_benchmark_seven_day_basis.index)
    # 步骤2：对 dfB 中这些索引的行进行操作
    # 使用 .where()：条件为 isna() 的位置保留原值（即NaN），否则设为0
    tracking_error_benchmark_seven_day_basis.loc[common_indices] = tracking_error_benchmark_seven_day_basis.loc[
        common_indices].where(
        tracking_error_benchmark_seven_day_basis.loc[common_indices].isna(), np.nan)
    # 后面去掉所有的空行
    tracking_error_benchmark_seven_day_basis.dropna(how='all', inplace=True)
    return tracking_error_benchmark_seven_day_basis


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
        # 第八步，计算业绩比较基准的Tracking_Error跟踪误差
        use_text = 'tracking_error_benchmark_seven_day_basis'
        tracking_error_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Tracking_Error_Benchmark_Seven_Day_Basis)(
            db_info=db_info, beta_benchmark_seven_day_basis=beta_benchmark_seven_day_basis,
            seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'daily_growth_benchmark': daily_growth_benchmark,
            'accumulated_return_benchmark': accumulated_return_benchmark,
            'annualized_simple_return_benchmark': annualized_simple_return_benchmark,
            'seven_day_annualized_simple_excess_return_benchmark': seven_day_annualized_simple_excess_return_benchmark,
            'beta_benchmark_seven_day_basis': beta_benchmark_seven_day_basis,
            'tracking_error_benchmark_seven_day_basis': tracking_error_benchmark_seven_day_basis,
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
    file_name = '业绩比较基准7日年化单利收益率的跟踪误差指标计算错误列表'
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
            # '尝试读取空字符的一般理财1': '02ef02ad4bac4966a3da76e2768ed220',
            # '净值全部为空的一般理财': '002a08376cdc42388163c163e5fbc3ac',
            # '更新较慢并且有异常值': '8c6434ed23fb434ab5d16f81e1d70231',
            # '计算特别慢的一般理财1': 'odd3317e014a4e2690187728ce86e737',
            # 'index没有年份的一般理财': '0c3f825c75e64afea931708f8ca47f87',
            # 'index出现空值的理财1': '94fa72ac3a164fd0a50cadb7eed9ac69',
            # '出现重复index的理财1': '856bd581f97940dc98d5c337048704b4',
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
