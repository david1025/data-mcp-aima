"""
创建时间：2024年6月11日 14点32分
创建人：崔彦达

功能描述：
本模块用于计算累计净值除以单位净值的比例。

模块包含函数解读：
1、 Calculate_Accumulate_Net_Ratio(db_info: DataBase_Info_module.DataBaseInfo,
                                   interpolate_net_value: pd.DataFrame, daily_growth: pd.Series) -> pd.Series:
    计算累计净值除以单位净值的比例，
    这里需要每日增长率的原因是有现金管理类的产品，不是用净值计算的，所以这些日期需要补充之前结果
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param combined_net_value: DataFrame, 记录单位净值、累计净值、万份收益、7日年化收益率、初始净值以及初始净值判断
                    参考数据：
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
    :return: Series, 插值后的累计净值除以单位净值，如果有初始净值，那么第一天的就是累计净值除以初始净值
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

2、 Main_Mode(product_ids, filename)
    主程序函数，用于循环使用
    :param product_ids: dict, key值为检查原因，value值为product_id
    :param filename: str, 错误信息保存的文件名
    :return: dict->dict, 第一层key值为检查原因，第二层key值为存储的数据名称，第三层key值为存储的数据内容
"""

# 导入python自带模块
# 导入输出不同颜色的模块，其中Fore是具体颜色的函数，init是初始化，方便窗口使用
from colorama import Fore, init
# 导入日期库
import datetime
import pandas as pd
import numpy as np
import warnings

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
# 忽略警告
warnings.filterwarnings("ignore")
# 导入自行搭建的模块
# 导入数据库计算模块
import mydb_module
# 导入数据库基本信息模块
import DataBase_Info_module
# 导入合并后净值模块
import Combined_Net_Value_module
# 导入每日增长率模块
import Interpolate_Net_Value_Daily_Growth_module


def Calculate_Accumulate_Net_Ratio(db_info: DataBase_Info_module.DataBaseInfo,
                                   interpolate_net_value: pd.DataFrame) -> pd.Series:
    """
    计算累计净值除以单位净值的比例，
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param interpolate_net_value: pd.DataFrame, 插值净值，包含了单位净值和累计净值的插值结果
                        interpolate_net_value  interpolate_accumulated_net_value
            2020-09-09                 1.0000                             1.0000
            2020-09-10                 1.0001                             1.0001
            2020-09-11                 1.0001                             1.0001
            2020-09-12                 1.0002                             1.0002
            2020-09-13                 1.0003                             1.0003
    :return: Series, 插值后的累计净值除以单位净值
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
    """
    """
    第一步，做初始化和获取参数
    """
    # 初始化列名
    columns_list = ['accumulate_net_ratio']
    # 初始化结果
    accumulated_net_ratio = mydb_module.Return_Empty_Result(columns_list=columns_list, Is_Series=True)
    # 如果插值净值为空
    if interpolate_net_value is None or interpolate_net_value.empty:
        # 返回空结果
        return accumulated_net_ratio
    # 现金管理类产品不使用净值口径（以万份收益/披露收益率为准），其累计净值比固定为1
    if getattr(db_info, 'investment_type', None) == '现金管理类':
        accumulated_net_ratio = pd.Series(1.0, index=interpolate_net_value.index, dtype='float')
        return accumulated_net_ratio
    """
    第二步，计算累计净值除以单位净值的比例，使用插值后的累计净值除以单位净值 
    """
    # 得到对应的单位净值与累计净值比例
    accumulated_net_ratio = interpolate_net_value['interpolate_accumulated_net_value'] / interpolate_net_value[
        'interpolate_net_value']
    # 修改格式
    accumulated_net_ratio = accumulated_net_ratio.astype('float')
    return accumulated_net_ratio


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
            Combined_Net_Value_module.Get_Combined_Value)(
            db_info=db_info)
        # 第三步，获取每日增长率
        use_text = 'interpolate_net_value\ndaily_growth'
        interpolate_net_value, daily_growth = mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=2)(
            Interpolate_Net_Value_Daily_Growth_module.Calculate_Interpolate_Net_Value_Daily_Growth)(
            db_info=db_info, combined_net_value=combined_net_value)
        # 第四步，计算累计净值除以单位净值的比例
        use_text = 'accmulated_net_ratio'
        accmulated_net_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Accumulate_Net_Ratio)(
            db_info=db_info, interpolate_net_value=interpolate_net_value)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'daily_growth': daily_growth,
            'accmulated_net_ratio': accmulated_net_ratio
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
    file_name = '累计净值与单位净值比例错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '收益率不一致的问题': '00436d6df1494c56b6fb651113d7175c',
            # '开始日期不唯一': '68a9c14bf90745e9b1f26955cf1730d9',
            # "Length of values (764) does not match length of index (827)": 'abcea51201404e6db5f35f357f64975f',
            # '收益率计算不准3': 'e70bba5ccbd64a069ce19ce74eb00511',
            # '封闭式净值结构理财1': 'jg42ec84beecfb4c6ca818b9f11a385d91',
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
            # '固定收益类一般理财1': '0030a5c98fc843839833f59d498aad34',
            # '新增份额的一般理财1': 'adf6603378ea40b3853a99cf54ea8da5',
            '现金管理类一般理财1': '4fb2adbba89341108338ad1ecb92d4cb',
            '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            # '净值更新的结构理财1': 'jgfbdfd18eaeb04ab59efbb148c63110c6',
            # '开放式净值结构理财1': 'jgafaec1a53040454bbfd59ea097631340',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
