"""
创建日期：2024年6月24日14点12分
创建人：崔彦达
本模块是目的是计算业绩比较基准的最大回撤

模块包含函数解读：
1、 Calculate_Max_Drawdown_Benchmark(db_info, interpolate_value_benchmark:pd.DataFrame)
    计算业绩比较基准的最大回撤
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param interpolate_value_benchmark: DataFrame, 业绩比较基准每日净值插值结果
            参考数据：
                            interpolate_value_benchmark_lower      interpolate_value_benchmark_upper
            2021-04-01                               1.000082                               1.000082
            2021-04-02                               1.000164                               1.000164
            2021-04-03                               1.000247                               1.000247
            2021-04-04                               1.000329                               1.000329
            2021-04-05                               1.000411                               1.000411
    :return: DataFrame, 业绩比较基准的最大回撤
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
# 导入业绩比较基准插值净值模块
import Interpolate_Net_Value_Benchmark_module
# 导入最大回撤模块
import Max_Drawdown_module


def Calculate_Max_Drawdown_Benchmark(db_info: DataBase_Info_module.DataBaseInfo,
                                     interpolate_value_benchmark: pd.DataFrame,
                                     show: bool = False) -> pd.DataFrame:
    """
    计算业绩比较基准的最大回撤
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param interpolate_value_benchmark: DataFrame, 业绩比较基准每日净值插值结果
            参考数据：
                        interpolate_net_value_benchmark_lower  interpolate_net_value_benchmark_upper
            2021-03-31                               1.000000                               1.000000
            2021-04-01                               1.000082                               1.000082
            2021-04-02                               1.000164                               1.000164
            2021-04-03                               1.000247                               1.000247
            2021-04-04                               1.000329                               1.000329
    :param show: 是否展示期间内容
    :return: DataFrame, 业绩比较基准的最大回撤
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
    """
    # 初始化列名列表
    columns_list = ['seven_day_max_drawdown_benchmark', 'month_max_drawdown_benchmark',
                    'quarter_max_drawdown_benchmark', 'half_max_drawdown_benchmark',
                    'one_year_max_drawdown_benchmark', 'two_year_max_drawdown_benchmark',
                    'three_year_max_drawdown_benchmark', 'this_month_max_drawdown_benchmark',
                    'this_quarter_max_drawdown_benchmark', 'this_year_max_drawdown_benchmark',
                    'establishment_max_drawdown_benchmark']
    columns_list1 = [x + '_lower' for x in columns_list]
    columns_list2 = [x + '_upper' for x in columns_list]
    # 得到初始化的结果
    max_drawdown_benchmark = mydb_module.Return_Empty_Result(columns_list=columns_list1 + columns_list2)
    # 如果插值后净值数据为空，则直接跳过
    if interpolate_value_benchmark is None or interpolate_value_benchmark.empty:
        return max_drawdown_benchmark
    # 得到业绩比较基准数据库的每日增长率
    benchmark_daily_growth_database = db_info.Get_Benchmark_Daily_Growth_DataBase()
    # 将数据进行拼接
    # 拼接后的列为'interpolate_net_value_benchmark_lower', 'interpolate_net_value_benchmark_upper','benchmark_type'
    use_data = pd.merge(interpolate_value_benchmark, benchmark_daily_growth_database[['benchmark_type']],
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
        max_drawdown_benchmark = max_drawdown_benchmark.reindex(interpolate_value_benchmark.index)
        # 设置全部数据为0
        max_drawdown_benchmark = max_drawdown_benchmark.fillna(0)
        return max_drawdown_benchmark
    # 如果是指数型
    # 获取业绩比较基准下限模拟的净值数据，记得转成DataFrame
    interpolate_value_benchmark_lower = interpolate_value_benchmark[
        ['interpolate_net_value_benchmark_lower']].copy()
    # 如果业绩比较基准下限模拟的净值数据为空
    if interpolate_value_benchmark_lower.empty:
        # 设置下限的最大回撤为空
        max_drawdown_benchmark_lower = mydb_module.Return_Empty_Result(columns_list=columns_list1)
    # 如果不为空
    else:
        # 添加成立日期前一天的净值数据
        interpolate_value_benchmark_lower.loc[db_info.sub_product_start_date - datetime.timedelta(days=1)] = 1.0
        # 然后，按照日期排序
        interpolate_value_benchmark_lower = interpolate_value_benchmark_lower.sort_index()
        # 拼接数据，方便得到一个单位净值和累计净值
        data = pd.concat([interpolate_value_benchmark_lower, interpolate_value_benchmark_lower], axis=1)
        # 修改列名
        data.columns = ['net_worth', 'accumulated_net']
        # 最后计算对应最大回撤结果，不计算相应日期
        max_drawdown_benchmark_lower = Max_Drawdown_module.Calculate_Single_Max_Drawdown(
            data=data, calculate_date=False)
        # 如果是有结果
        if max_drawdown_benchmark_lower is not None and not max_drawdown_benchmark_lower.empty:
            # 选取对应的日期
            # 需要选取具体的日期范围
            max_drawdown_benchmark_lower = max_drawdown_benchmark_lower.loc[
                                           db_info.sub_product_start_date:pd.Timestamp.today()].copy()
        # 修改列名
        max_drawdown_benchmark_lower.columns = [x + '_benchmark_lower' for x in
                                                max_drawdown_benchmark_lower.columns]
    # 获取业绩比较基准上限模拟的净值数据
    interpolate_value_benchmark_upper = interpolate_value_benchmark[
        'interpolate_net_value_benchmark_upper'].copy()
    # 如果业绩比较基准上限模拟的净值数据为空
    if interpolate_value_benchmark_upper.empty:
        # 设置业绩比较基准上限最大回撤为空
        max_drawdown_benchmark_upper = mydb_module.Return_Empty_Result(columns_list=columns_list2)
    # 如果不为空
    else:
        # 添加成立日期前一天的净值数据
        interpolate_value_benchmark_upper.loc[
            db_info.sub_product_start_date - datetime.timedelta(days=1)] = 1.0
        # 然后，按照日期排序
        interpolate_value_benchmark_upper = interpolate_value_benchmark_upper.sort_index()
        # 拼接数据，方便得到一个单位净值和累计净值
        data = pd.concat([interpolate_value_benchmark_upper, interpolate_value_benchmark_upper], axis=1)
        # 修改列名
        data.columns = ['net_worth', 'accumulated_net']
        # 然后计算对应最大回撤结果
        max_drawdown_benchmark_upper = Max_Drawdown_module.Calculate_Single_Max_Drawdown(
            data=data, calculate_date=False)
        # 如果是有结果
        if max_drawdown_benchmark_upper is not None and not max_drawdown_benchmark_upper.empty:
            # 选取对应的日期
            max_drawdown_benchmark_upper = max_drawdown_benchmark_upper.loc[
                                           db_info.sub_product_start_date:pd.Timestamp.today()].copy()
        # 修改列名
        max_drawdown_benchmark_upper.columns = [x + '_benchmark_upper' for x in
                                                max_drawdown_benchmark_upper.columns]
    # 合并结果
    max_drawdown_benchmark = pd.concat(
        [max_drawdown_benchmark_lower, max_drawdown_benchmark_upper], axis=1)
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
    # common_indices = indices.intersection(max_drawdown_benchmark.index)
    # # 步骤2：对 dfB 中这些索引的行进行操作
    # # 使用 .where()：条件为 isna() 的位置保留原值（即NaN），否则设为0
    # max_drawdown_benchmark.loc[common_indices] = max_drawdown_benchmark.loc[common_indices].where(
    #     max_drawdown_benchmark.loc[common_indices].isna(), 0)
    return max_drawdown_benchmark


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
        # 第四步，获取业绩比较基准每日净值插值结果
        use_text = 'interpolate_value_benchmark'
        interpolate_net_value_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Interpolate_Net_Value_Benchmark_module.Calculate_Interpolate_Net_Value_Benchmark)(
            accumulated_return_benchmark=accumulated_return_benchmark)
        # 第五步，计算业绩比较基准的最大回撤
        use_text = 'max_drawdown_benchmark'
        max_drawdown_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Max_Drawdown_Benchmark)(
            db_info=db_info, interpolate_value_benchmark=interpolate_net_value_benchmark, show=True)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'daily_growth_benchmark': daily_growth_benchmark,
            'accumulated_return_benchmark': accumulated_return_benchmark,
            'interpolate_net_value_benchmark': interpolate_net_value_benchmark,
            'max_drawdown_benchmark': max_drawdown_benchmark,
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
    file_name = '业绩比较基准最大回撤错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            '业绩比较基准调整1': '28f4a7e956da41dcb26664a24d3bd088',
            '业绩比较基准调整2': 'd90829eef92a4c78ac42ba248594bab5',
            # '整体报错3': '0c422fe4c0a34b64a38df6c91a851d94',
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
            # '现金管理类一般理财1': '4fb2adbba89341108338ad1ecb92d4cb',
            # '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            # '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            # '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            # '净值更新的结构理财1': 'jgfbdfd18eaeb04ab59efbb148c63110c6',
            # '开放式净值结构理财1': 'jgafaec1a53040454bbfd59ea097631340',
            # '封闭式净值结构理财1': 'jg42ec84beecfb4c6ca818b9f11a385d91',
            # '业绩比较基准在数值型和范围型调整': 'd567ed4be34b4ac6a5a13eb48cc8f2b3',
            # '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            '利率型业绩比较基准2': '4fb2adbba89341108338ad1ecb92d4cb',
            '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            # '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            # '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            # '条件型业绩比较基准1': 'jg234e789debcc48cab2d50f2419016c12',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
