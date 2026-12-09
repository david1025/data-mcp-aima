"""
创建日期：2024年6月19日 9点54分
创建人：崔彦达

本模块用于计算业绩比较基准的插值后净值

模块包含函数解读：
1、 Calculate_Interpolate_Value_Benchmark(accumulated_return_benchmark: pd.DataFrame) -> pd.DataFrame
    获取业绩比较基准的每日净值插值结果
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
    :return: DataFrame, 业绩比较基准每日净值插值结果
            参考数据：
                            interpolate_value_benchmark_lower      interpolate_value_benchmark_upper
            2021-04-01                               1.000082                               1.000082
            2021-04-02                               1.000164                               1.000164
            2021-04-03                               1.000247                               1.000247
            2021-04-04                               1.000329                               1.000329
            2021-04-05                               1.000411                               1.000411

2、 Main_Mode(product_ids, savefile, savename):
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
# 导入业绩比较基准累计收益率模块
import Accumulated_Return_Benchmark_module


def Calculate_Interpolate_Net_Value_Benchmark(accumulated_return_benchmark: pd.DataFrame) -> pd.DataFrame:
    """
    获取业绩比较基准的每日净值插值结果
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
    :return: DataFrame, 业绩比较基准每日净值插值结果
            参考数据：
                        interpolate_net_value_benchmark_lower  interpolate_net_value_benchmark_upper
            2021-03-31                               1.000000                               1.000000
            2021-04-01                               1.000082                               1.000082
            2021-04-02                               1.000164                               1.000164
            2021-04-03                               1.000247                               1.000247
            2021-04-04                               1.000329                               1.000329
    """
    # 初始化列名列表
    columns_list = ['interpolate_net_value_benchmark_lower', 'interpolate_net_value_benchmark_upper']
    # 如果每日增长率为空
    if accumulated_return_benchmark is None or accumulated_return_benchmark.empty:
        return mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果不为空
    else:
        # 选取需要的列
        use_columns = ['establishment_accumulated_return_benchmark_lower',
                       'establishment_accumulated_return_benchmark_upper']
        # 选取需要的数据
        establishment_accumulated_return_benchmark = accumulated_return_benchmark[use_columns].copy()
        # 然后得到对应的净值结果
        interpolate_net_value_benchmark = 1 + establishment_accumulated_return_benchmark.astype('float')
        # 调整列名
        interpolate_net_value_benchmark.columns = columns_list
        # 添加初始日期
        initial_date = accumulated_return_benchmark.index.min() - datetime.timedelta(days=1)
        # 然后填充初始净值
        interpolate_net_value_benchmark.loc[initial_date, :] = 1
        # 调整index顺序
        interpolate_net_value_benchmark = interpolate_net_value_benchmark.sort_index()
        return interpolate_net_value_benchmark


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
        # 第二步，计算业绩比较基准每日增长率和累计收益率
        use_text = 'daily_growth_benchmark\naccumulated_return_benchmark'
        daily_growth_benchmark, accumulated_return_benchmark \
            = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Return_Benchmark_module.Calculate_Daily_Growth_Accumulated_Return_Benchmark)(
            db_info=db_info)
        # 第三步，获取业绩比较基准插值后结果
        use_text = 'interpolate_net_value_benchmark'
        interpolate_net_value_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Interpolate_Net_Value_Benchmark)(
            accumulated_return_benchmark=accumulated_return_benchmark)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'daily_growth_benchmark': daily_growth_benchmark,
            'accumulated_return_benchmark': accumulated_return_benchmark,
            'interpolate_net_value_benchmark': interpolate_net_value_benchmark,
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
    file_name = '业绩比较基准净值插值错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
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
            '新增份额的一般理财1': 'adf6603378ea40b3853a99cf54ea8da5',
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
