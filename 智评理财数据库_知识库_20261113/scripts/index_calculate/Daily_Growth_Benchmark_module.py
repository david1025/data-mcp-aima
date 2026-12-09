"""
创建日期：2024年6月11日 21点58分
创建人：崔彦达

本模块用于计算业绩比较基准的每日增长率

模块包含函数解读：
1、 Calculate_Daily_Growth_Benchmark(db_info: DataBase_Info_module.DataBaseInfo) -> pd.DataFrame:
    计算业绩比较基准的每日增长率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :return: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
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

8、 Main_Mode(product_ids, filename)
    主程序函数，用于循环使用
    :param product_ids: dict, key值为检查原因，value值为product_id
    :param filename: str, 错误信息保存的文件名
    :return: dict->dict, 第一层key值为检查原因，第二层key值为存储的数据名称，第三层key值为存储的数据内容
"""

# 导入python自带模块
# 导入输出不同颜色的模块，其中Fore是具体颜色的函数，init是初始化，方便窗口使用
from colorama import Fore, init
# 导入警告模块
import warnings
# 导入时间模块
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
# 忽略警告信息
warnings.filterwarnings('ignore')

# 导入自行搭建的模块
# 导入数据库计算模块
import mydb_module
# 导入数据库基本信息模块
import DataBase_Info_module
# 导入合并净值模块
import Combined_Net_Value_module


def Calculate_Daily_Growth_Benchmark(db_info: DataBase_Info_module.DataBaseInfo) -> pd.DataFrame:
    """
    计算业绩比较基准的每日增长率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :return: DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
            columns分别是下限和上限的每日增长率，部分情景下两边一致，增加一列benchmark_type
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
    """
    # 初始化列名列表
    columns_list = ['benchmark_type', 'daily_growth_benchmark_lower', 'daily_growth_benchmark_upper']
    # 每日增长率的数值列
    value_columns_list = ['daily_growth_benchmark_lower', 'daily_growth_benchmark_upper']
    # 指数型业绩比较基准类型集合
    index_type_set = ('单一债券指数型', '范围债券指数型', '单一股票指数型', '范围股票指数型')
    # 初始化结果DataFrame
    daily_growth_benchmark = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 获取数据库中业绩比较基准的每日增长率
    daily_growth_benchmark_database = db_info.Get_Benchmark_Daily_Growth_DataBase()
    # 如果业绩比较基准数据库中每日增长率为空，那么直接为空
    if daily_growth_benchmark_database is None or daily_growth_benchmark_database.empty:
        return daily_growth_benchmark
    # 数据库中同一日期可能存在多条记录，先按日期排序并去重（同日期保留最后一条），
    # 否则后续 reindex 会因索引存在重复标签而报错
    daily_growth_benchmark_database = daily_growth_benchmark_database.sort_index()
    daily_growth_benchmark_database = daily_growth_benchmark_database[
        ~daily_growth_benchmark_database.index.duplicated(keep='last')]
    """
    这里需要获取最后一条业绩比较基准类型
    如果最后一条是指数，那么需要整体上内部ffill
    如果最后一条是其他，那么需要ffill到最新的日期
    """
    # 获取最后一条的业绩比较基准类型
    benchmark_type = daily_growth_benchmark_database['benchmark_type'].values[-1]
    # 如果业绩比较基准类型为空（包含None和NaN）
    if pd.isnull(benchmark_type) \
            or benchmark_type in ('未披露', '不设置'):
        # 则直接返回空结果
        return daily_growth_benchmark
    # 分别获取业绩比较基准的开始日期和产品的开始日期
    database_start_date = daily_growth_benchmark_database.index.min()
    # 如果子产品成立日期为空，则按照数据库里业绩比较基准的第一个日期向后延伸
    if db_info.sub_product_start_date is None:
        sub_product_start_date = database_start_date
    # 如果子产品成立日期不为空
    else:
        sub_product_start_date = pd.to_datetime(db_info.sub_product_start_date)
    """
    数值型、利率型的数据库中只记录了基准的调整点，
    所以需要先按完整日期范围展开成每日数据并向后填充，再按起始日期裁剪，
    否则新增份额的起始日在数据库中无记录，向后填充也取不到值，会导致整列为空
    所以，这里先进行全部的按日展开，然后在根据最新的业绩比较基准类型不同，确定截取的日期范围
    最终的截取日期=[子产品实际成立日期, 对应的结束日期]
    对应的结束日期: 
        1、最新业绩比较基准类型是数值型、利率型，那么截取到产品结束日期和最新日期的最小值
        2、最新业绩比较基准类型是指数型，那么截取到产品结束日期和数据库中业绩比较基准结束日期的最小值
    """
    # 这里获取最大的结束日期，即产品结束日期和当前日期的最小值
    # 如果产品结束日期为空（例如开放式产品没有填写到期日），则以当前日期为准，避免 min(None, 日期) 报错
    current_date = pd.to_datetime(datetime.datetime.now())
    if db_info.sub_product_end_date is None:
        end_date = current_date
    else:
        end_date = min(pd.to_datetime(db_info.sub_product_end_date), current_date)
    # 先展开成每日数据
    daily_growth_benchmark = daily_growth_benchmark_database.reindex(
        pd.date_range(database_start_date, end_date, freq='D'))
    """
    指数型业绩比较基准在数据库中本身就是每日数据，
    这里需要检查指数型的数据和它之后的下一个类型之间是否存在日期间隔，
    如果存在间隔，说明该区间的基准值缺失，这些间隔日期需要一直保持为空值，
    不能通过向后填充来补全（否则会把指数型的最后一个值错误地延伸到新类型生效之前）。
    """
    # 将业绩比较基准类型向后填充到每一天，得到每一天所属的业绩比较基准类型
    use_benchmark_type = daily_growth_benchmark['benchmark_type'].ffill()
    # 标记每一天是否属于指数型业绩比较基准，且当天在数据库中本身没有记录（即为间隔日）
    # 这里用"当天原始记录为空"来界定"间隔日"，DB中真实存在的指数型记录不会受影响
    index_gap_mask = use_benchmark_type.isin(index_type_set) \
        & daily_growth_benchmark['benchmark_type'].isna()
    # 向后填充结果，这样就保证了，所有业绩比较基准的每日增长率中间没有空值
    daily_growth_benchmark.ffill(inplace=True)
    # 将指数型间隔日期的数值重新置为空值，保证这些日期保持为空
    daily_growth_benchmark.loc[index_gap_mask, value_columns_list] = np.nan
    """
    如果数据库最早的一条（或前若干条）每日增长率本身为空，
    向后填充没有可用的来源，会在结果最前面残留空值。
    为了确保最终结果没有空值，这里剔除前导空值行，
    即结果从第一个三项均有效的日期开始；如果整列都为空，则返回空结果
    """
    # 这里进行开始日期判断
    # 如果是新增份额
    if db_info.is_first_sub_product is False:
        # 那么选取日期是子产品成立日期的次日开始
        use_start_date = max(database_start_date, sub_product_start_date + datetime.timedelta(days=1))
    # 如果不是新增份额
    else:
        # 那么选取日期是子产品成立日期
        use_start_date = sub_product_start_date
    # 如果最新业绩比较基准类型是数值型或者利率型业绩比较基准
    if benchmark_type in ('单一数值型', '范围型', '单一利率型', '范围利率型', '条件型'):
        pass
    # 如果最新业绩比较基准类型是指数型业绩比较基准
    elif benchmark_type in ('单一债券指数型', '范围债券指数型',
                            '单一股票指数型', '范围股票指数型'):
        # 再做结束日期判断，产品结束日期、业绩比较基准结束日期、当前日期的最小值
        end_date = min(end_date, daily_growth_benchmark_database.index.max())
    # 如果是其他情况
    else:
        # 进行报错
        raise ValueError('错误内容：业绩比较基准类型错误，出现了未知类型！具体为{}\n'
                         '报错位置：请检查Daily_Growth_Benchmark_module.py中Calculate_Daily_Growth_Benchmark函数！\n'
                         '问题产品：{}'.format(benchmark_type, db_info.product_id))
    # 截取相应的数据
    daily_growth_benchmark = daily_growth_benchmark.loc[use_start_date:end_date]
    # 选取需要的列
    daily_growth_benchmark = daily_growth_benchmark[columns_list].copy()
    return daily_growth_benchmark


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
        try:
            # 第一步，创建数据库信息获取类
            use_text = 'db_info'
            db_info = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(DataBase_Info_module.DataBaseInfo)(
                product_id=product_id)
            # 第二步，计算业绩比较基准的每日增长率
            use_text = 'daily_growth_benchmark'
            daily_growth_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
                Calculate_Daily_Growth_Benchmark)(db_info=db_info)
            # 保存结果
            result[name] = {
                'db_info': db_info,
                'daily_growth_benchmark': daily_growth_benchmark,
            }
        except Exception as e:
            # 填充到错误列表，并且存储到文件
            error_list = mydb_module.Error_Save(error_list=error_list, product_id=product_id, e=e,
                                                text=use_text, savefile=savefile, savename=savename)
            continue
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
    # 将发现的错误信息保存到dataframe
    error_df = pd.DataFrame(error_list)
    return result, error_df


# 如果是主程序运行
if __name__ == '__main__':
    print()
    # 设置是否读取csv
    read_csv = False
    # 设置文件名称
    file_name = '业绩比较基准每日增长率错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取cvs
    else:
        # 设置测试的product_id
        product_ids = {
            '业绩比较基准调整1': '28f4a7e956da41dcb26664a24d3bd088',
            '业绩比较基准调整2': 'd90829eef92a4c78ac42ba248594bab5',
            # "unsupported operand type(s) for /: 'decimal.Decimal' and 'float'": 'c6459e8b7c8a43a98263c64a0c6d670a',
            # "'NoneType' object has no attribute 'copy'": 'a987e678092a4bbc94c36c68640ba133',
            # "unsupported operand type(s) for +: 'float' and 'decimal.Decimal'": '5fd748ac2f6a4fbd8def917848d6a74a',
            # "存在比成立日期更早的业绩比较基准日期！1": '0066d94a8c95491294af361aad44e18f',
            # '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            # '利率型业绩比较基准2': '4fb2adbba89341108338ad1ecb92d4cb',
            # '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            # '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            # '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            # '条件型业绩比较基准1': 'jg234e789debcc48cab2d50f2419016c12',
            # '开放式净值结构理财1': 'jg28410ea88e3f459fa0321422ce6aa9ee',
            # '开放式净值结构理财2': 'jgafaec1a53040454bbfd59ea097631340',
            # '封闭式净值结构理财1': 'jg42ec84beecfb4c6ca818b9f11a385d91',
        }
    # 得到计算结果和报错信息
    result, error_df = Main_Mode(product_ids=product_ids,
                                 savefile=r'.\单只产品测试结果',
                                 savename='单只产品{}'.format(file_name))
    print()
