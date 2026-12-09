"""
创建日期：2024年6月23日 10点32分
创建人：崔彦达

本模块用于计算业绩比较基准的年化单利收益率

模块包含函数解读：
1、 Calculate_Annualized_Simple_Return_Benchmark(db_info: DataBase_Info_module.DataBaseInfo,
                                                 accumulated_return_benchmark: pd.DataFrame) -> pd.DataFrame
    计算业绩比较基准的年化单利收益率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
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
    :return: DataFrame, 业绩比较基准的年化单利收益率，index是日期序列，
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
# 导入业绩比较基准每日增长率模块
import Daily_Growth_Benchmark_module
# 导入业绩比较基准累计收益率模块
import Accumulated_Return_Benchmark_module
# 导入年化单利收益率模块
import Annualized_Simple_Return_module


def Calculate_Annualized_Simple_Return_Benchmark(db_info: DataBase_Info_module.DataBaseInfo,
                                                 accumulated_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    计算业绩比较基准的年化单利收益率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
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
    :return: DataFrame, 业绩比较基准的年化单利收益率，index是日期序列，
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
    """
    # 初始化需要用到的列名
    period_list = ['seven_day', 'month', 'quarter', 'half', 'one_year', 'two_year', 'three_year', 'this_month',
                   'this_quarter', 'this_year', 'establishment']
    # 得到对应的结果列
    columns_list = [x + '_annualized_simple_return_benchmark_lower' for x in period_list] + \
                   [x + '_annualized_simple_return_benchmark_upper' for x in period_list]
    # 初始化结果
    annualized_simple_return_benchmark = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果累计收益率为空
    if accumulated_return_benchmark is None or accumulated_return_benchmark.empty:
        return annualized_simple_return_benchmark
    # 如果不为空
    else:
        """
        第一步，计算业绩比较基准下限结果
        """
        # 获取业绩比较基准累计收益率和年化单利收益率的下限列名
        accumulated_return_benchmark_lower_columns = [x + '_accumulated_return_benchmark_lower' for x in period_list]
        annualized_simple_return_benchmark_lower_columns = [x + '_annualized_simple_return_benchmark_lower' for x in
                                                            period_list]
        # 选取对应的数据
        accumulated_return_benchmark_lower = accumulated_return_benchmark[
            accumulated_return_benchmark_lower_columns].copy()
        # 修改列名
        accumulated_return_benchmark_lower.columns = [x + '_accumulated_return' for x in period_list]
        # 计算年化单利收益率的下限
        annualized_simple_return_benchmark_lower = Annualized_Simple_Return_module.Calculate_Annualized_Simple_Return(
            accumulated_return=accumulated_return_benchmark_lower)
        # 如果计算结果不为空
        if annualized_simple_return_benchmark_lower is not None and not annualized_simple_return_benchmark_lower.empty:
            # 修改列名
            annualized_simple_return_benchmark_lower.columns = annualized_simple_return_benchmark_lower_columns
            # 然后将结果合并到最后年化单利收益率中
            annualized_simple_return_benchmark[annualized_simple_return_benchmark_lower_columns] = \
                annualized_simple_return_benchmark_lower.copy()
        """
        计算业绩比较基准上限结果
        """
        # 获取业绩比较基准年化单利收益率上限列名
        annualized_simple_return_benchmark_upper_columns = [x + '_annualized_simple_return_benchmark_upper' for x in
                                                            period_list]
        # 如果业绩比较基准累计收益率下限和上限一样
        if accumulated_return_benchmark['establishment_accumulated_return_benchmark_lower'].equals(
                accumulated_return_benchmark['establishment_accumulated_return_benchmark_upper']):
            # 直接复制业绩比较基准年化单利收益率的下限结果
            annualized_simple_return_benchmark[annualized_simple_return_benchmark_upper_columns] = \
                annualized_simple_return_benchmark_lower.values
        # 如果下限和上限不一样
        else:
            # 选取对应的数据
            accumulated_return_benchmark_upper = accumulated_return_benchmark[
                [x + '_accumulated_return_benchmark_upper' for x in period_list]].copy()
            # 修改列名
            accumulated_return_benchmark_upper.columns = [x + '_accumulated_return' for x in period_list]
            # 计算年化单利收益率的上限
            annualized_simple_return_benchmark_upper = Annualized_Simple_Return_module.Calculate_Annualized_Simple_Return(
                accumulated_return=accumulated_return_benchmark_upper)
            # 如果计算结果不为空
            if annualized_simple_return_benchmark_upper is not None and not annualized_simple_return_benchmark_upper.empty:
                # 修改列名
                annualized_simple_return_benchmark_upper.columns = annualized_simple_return_benchmark_upper_columns
                # 然后将结果合并到最后年化单利收益率中
                annualized_simple_return_benchmark[annualized_simple_return_benchmark_upper_columns] = \
                    annualized_simple_return_benchmark_upper.copy()
        # 返回结果
        return annualized_simple_return_benchmark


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
        # 第二步，计算业绩比较基准的每日增长率
        use_text = 'daily_growth_benchmark'
        daily_growth_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Daily_Growth_Benchmark_module.Calculate_Daily_Growth_Benchmark)(db_info=db_info)
        # 第三步，计算业绩比较基准的累计收益率
        use_text = 'accumulated_return_benchmark'
        accumulated_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Return_Benchmark_module.Calculate_Accumulated_Return_Benchmark)(
            daily_growth_benchmark=daily_growth_benchmark)
        # 第四步，计算业绩比较基准的年化单利收益率
        use_text = 'annualized_simple_return_benchmark'
        annualized_simple_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Annualized_Simple_Return_Benchmark)(
            db_info=db_info, accumulated_return_benchmark=accumulated_return_benchmark)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'daily_growth_benchmark': daily_growth_benchmark,
            'accumulated_return_benchmark': accumulated_return_benchmark,
            'annualized_simple_return_benchmark': annualized_simple_return_benchmark,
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
    file_name = '业绩比较基准年化单利收益率错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '数值型业绩比较基准': 'cf2be3d23abb48c1a5420e403a5233c2',
            '业绩比较基准调整1': '28f4a7e956da41dcb26664a24d3bd088',
            '业绩比较基准调整2': 'd90829eef92a4c78ac42ba248594bab5',
            # "'NoneType' object has no attribute 'copy'": 'a987e678092a4bbc94c36c68640ba133',
            # "unsupported operand type(s) for +: 'float' and 'decimal.Decimal'": '5fd748ac2f6a4fbd8def917848d6a74a',
            # "存在比成立日期更早的业绩比较基准日期！1": 'feadfb8e36124f848cb224756c698c0a',
            # '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            # '利率型业绩比较基准2': '4fb2adbba89341108338ad1ecb92d4cb',
            # '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            # '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            # '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            # '净值更新的结构理财1': 'jgfbdfd18eaeb04ab59efbb148c63110c6',
            # '开放式净值结构理财1': 'jg28410ea88e3f459fa0321422ce6aa9ee',
            # '开放式净值结构理财2': 'jgafaec1a53040454bbfd59ea097631340',
            # '封闭式净值结构理财1': 'jg42ec84beecfb4c6ca818b9f11a385d91',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
