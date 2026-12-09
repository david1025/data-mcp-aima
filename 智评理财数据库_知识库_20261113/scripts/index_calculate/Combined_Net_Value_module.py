"""
创建日期：2025年3月17日 15点21分
创建人：崔彦达
本模块基于之前的代码进行修改
功能描述：
    该模块用于获取初始净值+历史净值数据，并返回结果
    这里的初始净值，使用的是获取产品登记编码维度的成立日期，
    然后增加成立日期为初始净值，添加1为初始净值。

模块包含函数解读
1、 Get_Combined_Value(db_info: DataBase_Info_module.DataBaseInfo)->pd.DataFrame
    获取初始净值+历史净值数据
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :return: DataFrame, 包含了单位净值、累计净值、分红金额、万份收益、七日年化收益率
                            net_worth  accumulated_net  ...  revenue_per_10k_share  yield_7d
            net_worth_date                              ...
            2020-09-09         1.0000           1.0000  ...                    NaN       NaN
            2020-09-10         1.0001           1.0001  ...                    NaN       NaN
            2020-09-11         1.0001           1.0001  ...                    NaN       NaN
            2020-09-12         1.0002           1.0002  ...                    NaN       NaN
            2020-09-13         1.0003           1.0003  ...                    NaN       NaN

2、 Main_Mode(product_ids, filename)
    主程序函数，用于循环使用
    :param product_ids: dict, key值为检查原因，value值为product_id
    :param filename: str, 错误信息保存的文件名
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

# 导入自行搭建的模块
# 导入数据库计算模块
import mydb_module
# 导入数据库基本信息模块
import DataBase_Info_module


def Get_Combined_Value(db_info: DataBase_Info_module.DataBaseInfo)->pd.DataFrame:
    """
    获取初始净值+历史净值数据
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :return: DataFrame, 包含了单位净值、累计净值、分红金额、万份收益、七日年化收益率
                            net_worth  accumulated_net  ...  revenue_per_10k_share  yield_7d
            net_worth_date                              ...
            2020-09-09         1.0000           1.0000  ...                    NaN       NaN
            2020-09-10         1.0001           1.0001  ...                    NaN       NaN
            2020-09-11         1.0001           1.0001  ...                    NaN       NaN
            2020-09-12         1.0002           1.0002  ...                    NaN       NaN
            2020-09-13         1.0003           1.0003  ...                    NaN       NaN
    """
    # 获取产品登记编码维度的成立日期
    product_start_date = db_info.Get_Product_Start_Date()
    # 获取子产品的成立日期
    sub_product_start_date = db_info.Get_Sub_Product_Start_Date()
    # 初始化结果
    use_net_value =  mydb_module.Return_Empty_Result(
            columns_list=['net_worth', 'accumulated_net', 'dividend_amount', 'revenue_per_10k_share', 'yield_7d'],
            index_name='net_worth_date')
    # 如果无法判断是否为第一个产品
    if db_info.is_first_sub_product is None:
        return use_net_value
    # 如果都有数据
    else:
        # 如果是最早成立的产品
        if db_info.is_first_sub_product:
            # 那么得到对应的初始净值日期，即成立日期减一天
            initial_date = product_start_date - datetime.timedelta(days=1)
            # 然后判断初始净值日期大于等于历史净值日期的最小值
            if initial_date >= db_info.net_value.index.min():
                print(YELLOW + '初始净值日期大于等于历史净值日期的最小值，需要检查！\n'
                               '产品ID：{}\n'
                               '初始净值日期：{}\n'
                               '历史净值日期的最小值：{}\n'.format(db_info.product_id, initial_date,
                                                                  db_info.net_value.index.min()) + END)
                return mydb_module.Return_Empty_Result(
                    columns_list=['net_worth', 'accumulated_net', 'dividend_amount',
                                  'revenue_per_10k_share', 'yield_7d'],
                    index_name='net_worth_date')
            # 如果初始净值日期小于历史净值日期的最小值
            else:
                # 得到对应的原始净值数据
                use_net_value = db_info.Get_Net_Value()
                # 那么增加相应日期的结果
                use_net_value.loc[initial_date, ['net_worth', 'accumulated_net']] = 1
        # 如果子产品成立日期小于产品成立日期
        else:
            # 那么得到对应的原始净值数据
            use_net_value = db_info.Get_Net_Value()
        # 然后调整一下日期顺序
        use_net_value.sort_index(ascending=True, inplace=True)
        # 调整为float类型
        use_net_value = use_net_value.astype(float)
        return use_net_value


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
        # 第二步，获取合并后的净值数据
        use_text = 'combined_net_value'
        combined_net_value = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Get_Combined_Value)(db_info=db_info)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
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
    file_name = '合并净值错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取cvs
    else:
        # 设置测试的product_id
        product_ids = {
            # "'NoneType' object has no attribute 'Get_Original_Net_Value'": '00743cd9a8ea4a41af88afba2047b31f',
            # "Neither `start` nor `end` can be NaT": 'ed167081645d4217b94909950903c709',
            # "object of type 'NoneType' has no len()1": '0d3d0e1d57074e31b0d687ca1d738994',
            # "object of type 'NoneType' has no len()2": '34ac71ac79454da590f20532a3252962',
            # "object of type 'NoneType' has no len()3": '32cd1dc48ba24f1d8d30f3114abb4faf',
            # "object of type 'NoneType' has no len()4": '7841a5efe6bf46a4b9b67e1ae64fcf9b',
            # "object of type 'NoneType' has no len()5": '0153e04611834ba58f661ce766d1c3e9',
            # "object of type 'NoneType' has no len()6": '58c19921b49141429cd3e67d6d8cd116',
            # "object of type 'NoneType' has no len()7": 'a3851ff35c98477d825ee7fef82a3339',
            '现金管理类一般理财1': '0030a5c98fc843839833f59d498aad34',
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
