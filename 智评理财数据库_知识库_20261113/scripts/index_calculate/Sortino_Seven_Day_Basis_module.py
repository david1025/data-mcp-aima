"""
创建日期：2024年06月28日 17点30分
创建人：崔彦达

本模块用于计算理财产品的索提诺比率，
计算公式为：Sortino_Ratio = E(R_p - R_f) / downward_sigma_p
其中，需要注意的是：
1、收益按照近7日年化收益率的口径计算，无风险收益率按照一年期定期存款利率
2、分子在计算出超额收益之后，计算统计周期内的期望，例如一个月内的近7日年化单利收益率的期望
3、下行波动率是按照近7日年化收益率的口径计算，无风险收益率按照一年期定期存款利率
4、在索提诺比率计算的过程中，如果下行波动率过低，会设置相应的最低值，以保障数据有效性。

模块包含函数解读：
1、 Calculate_Sortino_Seven_Day_Basis(annualized_simple_mean_excess_return: pd.DataFrame,
                                     downward_volatility_seven_day_basis: pd.DataFrame)->pd.DataFrame
    计算索提诺比率，其中超额收益率使用近7日年化超额收益率的均值，下行波动率使用近7日年化收益率的下行波动率
    :param annualized_simple_mean_excess_return: DataFrame, 基于七日年化收益率计算的超额收益率，index是日期序列，columns包含了11列结果：
                                    ['seven_day_mean_annualized_simple_return', 'month_mean_annualized_simple_return',
                                     'quarter_mean_annualized_simple_return', 'half_mean_annualized_simple_return',
                                     'one_year_mean_annualized_simple_return', 'two_year_mean_annualized_simple_return',
                                     'three_year_mean_annualized_simple_return',  'this_month_mean_annualized_simple_return',
                                     'this_quarter_mean_annualized_simple_return', 'this_year_mean_annualized_simple_return',
                                     'establishment_mean_annualized_simple_return']
    :param downward_volatility_seven_day_basis: DataFrame, 基于七日年化收益率计算的下行波动率，index是日期序列，columns包含了11列结果：
                                    ['seven_day_downward_volatility', 'month_downward_volatility',
                                     'quarter_downward_volatility', 'half_downward_volatility',
                                     'one_year_downward_volatility', 'two_year_downward_volatility',
                                     'three_year_downward_volatility',  'this_month_downward_volatility',
                                     'this_quarter_downward_volatility', 'this_year_downward_volatility',
                                     'establishment_downward_volatility']
    :return: result, DataFrame, 从0开始的自增序号对应的索提诺比率结果
                    columns包含了11列结果：
                    ['seven_day_sortino', 'month_sortino', 'quarter_sortino', 'half_sortino',
                     'one_year_sortino', 'two_year_sortino', 'three_year_sortino',  'this_month_sortino',
                     'this_quarter_sortino', 'this_year_sortino', 'establishment_sortino']

2、 Main_Mode(database, product_ids, filename)
    主程序函数，用于循环使用
    :param database: 数据库连接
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
# 导入合并后净值模块
import Combined_Net_Value_module
# 导入每日增长率模块
import Interpolate_Net_Value_Daily_Growth_module
# 导入累计净值与单位净值比率模块
import Accumulated_Net_Ratio_module
# 导入累计收益率模块
import Accumulated_Return_module
# 导入年化复利收益率模块
import Annualized_Simple_Return_module
# 导入年化复利收益率模块
import Annualized_Compound_Return_module
# 导入下行波动率模块
import Downward_Volatility_Seven_Day_Basis_module
# 导入收益率均值模块
import Mean_Annualized_Simple_Return_module
# 导入超额收益率模块
import Excess_Return_module

# 设置下行波动率的下限
min_downward_volatility = 0.001


def Calculate_Sortino_Seven_Day_Basis(annualized_mean_excess_return: pd.DataFrame,
                                      downward_volatility_seven_day_basis: pd.DataFrame)->pd.DataFrame:
    """
    计算索提诺比率，其中超额收益率使用近7日年化超额收益率的均值，下行波动率使用近7日年化收益率的下行波动率
    :param annualized_mean_excess_return: DataFrame, 基于七日年化收益率计算的超额收益率均值，index是日期序列，columns包含了11列结果：
                                    ['seven_day_mean_annualized_return', 'month_mean_annualized_return',
                                     'quarter_mean_annualized_return', 'half_mean_annualized_return',
                                     'one_year_mean_annualized_return', 'two_year_mean_annualized_return',
                                     'three_year_mean_annualized_return',  'this_month_mean_annualized_return',
                                     'this_quarter_mean_annualized_return', 'this_year_mean_annualized_return',
                                     'establishment_mean_annualized_return']
    :param downward_volatility_seven_day_basis: DataFrame, 基于七日年化收益率计算的下行波动率，index是日期序列，columns包含了11列结果：
                                    ['seven_day_downward_volatility', 'month_downward_volatility',
                                     'quarter_downward_volatility', 'half_downward_volatility',
                                     'one_year_downward_volatility', 'two_year_downward_volatility',
                                     'three_year_downward_volatility',  'this_month_downward_volatility',
                                     'this_quarter_downward_volatility', 'this_year_downward_volatility',
                                     'establishment_downward_volatility']
    :return: sortino_seven_day_basis, DataFrame, 从0开始的自增序号对应的索提诺比率结果
            columns包含了11列结果：
            ['seven_day_sortino', 'month_sortino', 'quarter_sortino', 'half_sortino',
             'one_year_sortino', 'two_year_sortino', 'three_year_sortino',  'this_month_sortino',
             'this_quarter_sortino', 'this_year_sortino', 'establishment_sortino']
    """
    # 设置列名列表
    columns_list = ['seven_day_sortino', 'month_sortino', 'quarter_sortino', 'half_sortino',
                    'one_year_sortino', 'two_year_sortino', 'three_year_sortino', 'this_month_sortino',
                    'this_quarter_sortino', 'this_year_sortino', 'establishment_sortino']
    # 判断参数是否为空
    annualized_mean_excess_return_empty = annualized_mean_excess_return is None or annualized_mean_excess_return.empty
    downward_volatility_seven_day_basis_empty = downward_volatility_seven_day_basis is None or downward_volatility_seven_day_basis.empty
    # 初始化结果
    sortino_seven_day_basis = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果有一个结果为空
    if annualized_mean_excess_return_empty or annualized_mean_excess_return_empty:
        # 返回空值结果
        return sortino_seven_day_basis
    # 否则开始计算
    else:
        # 设置复制值，避免修改原值
        mean_excess_return = annualized_mean_excess_return.copy()
        downward_volatility = downward_volatility_seven_day_basis.copy()
        # 第一步，对下行波动率进行处理，确保所有数据都在最低值以上
        # 设置最低值
        downward_volatility.clip(lower=min_downward_volatility, upper=None, inplace=True)

        # 第二步，将单利年化收益率和下行波动率的日期index进行统一
        # 如果不一致
        if mean_excess_return.index.min() != downward_volatility.index.min() \
                or mean_excess_return.index.max() != downward_volatility.index.max():
            # 找到两者的交集，即开始日期的最大值和结束日期的最小值
            start_date = max(mean_excess_return.index.min(),
                             downward_volatility.index.min())
            end_date = min(mean_excess_return.index.max(),
                           downward_volatility.index.max())
            # 然后得到对应的日期序列
            date_range = pd.date_range(start=start_date, end=end_date, freq='D')
            # 然后对日期序列进行重新索引
            mean_excess_return = mean_excess_return.reindex(date_range)
            downward_volatility = downward_volatility.reindex(date_range)
        # 设置循环列表
        use_column_list = ['seven_day_{}', 'month_{}', 'quarter_{}', 'half_{}',
                           'one_year_{}', 'two_year_{}', 'three_year_{}',
                           'this_month_{}', 'this_quarter_{}', 'this_year_{}', 'establishment_{}']
        # 开始按列循环
        for each_column in use_column_list:
            # 得到对应列名
            mean_column = each_column.format('mean_annualized_return')
            downward_volatility_column = each_column.format('downward_volatility')
            sortino_column = each_column.format('sortino')
            # 进行计算
            sortino_seven_day_basis[sortino_column] = mean_excess_return[mean_column].astype('float') / \
                                                      downward_volatility[downward_volatility_column].astype('float')
    return sortino_seven_day_basis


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
        # 第二步，获取合并后的净值数据
        use_text = 'combined_net_value'
        combined_net_value = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Combined_Net_Value_module.Get_Combined_Value)(
            db_info=db_info)
        # 第三步，获取插值净值和每日收益率
        use_text = 'interpolate_net_value\ndaily_growth'
        interpolate_net_value, daily_growth = mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=2)(
            Interpolate_Net_Value_Daily_Growth_module.Calculate_Interpolate_Net_Value_Daily_Growth)(
            db_info=db_info, combined_net_value=combined_net_value)
        # 第四步，计算累计净值除以单位净值的比例
        use_text = 'accmulated_net_ratio'
        accmulated_net_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Net_Ratio_module.Calculate_Accumulate_Net_Ratio)(
            db_info=db_info, interpolate_net_value=interpolate_net_value)
        # 第五步，计算累计收益率
        use_text = 'accumulated_return'
        accumulated_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Return_module.Calculate_Accumulated_Return)(
            daily_growth=daily_growth, accumulated_net_ratio=accmulated_net_ratio)
        # 第六步，计算年化单利收益率
        use_text = 'annualized_simple_return'
        annualized_simple_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Annualized_Simple_Return_module.Calculate_Annualized_Simple_Return)(
            accumulated_return=accumulated_return)
        # 第七步，计算年化复利收益率
        use_text = 'annualized_compound_return'
        annualized_compound_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Annualized_Compound_Return_module.Calculate_Annualized_Compound_Return)(
            accumulated_return=accumulated_return)
        # 第八步，计算7日年化收益率的超额收益率
        use_text = 'seven_day_annualized_excess_return'
        seven_day_annualized_excess_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Excess_Return_Seven_Day_basis)(
            db_info=db_info, annualized_simple_return=annualized_simple_return,
            annualized_compound_return=annualized_compound_return)
        # 第九步，计算7日年化收益率不同统计周期的均值
        use_text = 'annualized_mean_excess_return'
        annualized_mean_excess_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Annualized_Mean_Excess_Return)(
            db_info=db_info, seven_day_annualized_excess_return=seven_day_annualized_excess_return)
        # 第十步，计算下行波动率
        use_text = 'downward_volatility_seven_day_basis'
        downward_volatility_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Downward_Volatility_Seven_Day_Basis_module.Calculate_Downward_Volatility_Seven_Day_Basis)(
            db_info=db_info, seven_day_annualized_excess_return=seven_day_annualized_excess_return)
        # 第十一步，计算索提诺比率
        use_text = 'sortino_seven_day_basis'
        sortino_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Sortino_Seven_Day_Basis)(
            annualized_mean_excess_return=annualized_mean_excess_return,
            downward_volatility_seven_day_basis=downward_volatility_seven_day_basis)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'daily_growth': daily_growth,
            'accmulated_net_ratio': accmulated_net_ratio,
            'accumulated_return': accumulated_return,
            'annualized_simple_return': annualized_simple_return,
            'annualized_compound_return': annualized_compound_return,
            'seven_day_annualized_excess_return': seven_day_annualized_excess_return,
            'annualized_mean_excess_return': annualized_mean_excess_return,
            'downward_volatility_seven_day_basis': downward_volatility_seven_day_basis,
            'sortino_seven_day_basis': sortino_seven_day_basis,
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
    file_name = '索提诺比率计算错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            # '尝试读取空字符的一般理财1': '02ef02ad4bac4966a3da76e2768ed220',
            # '净值全部为空的一般理财': '002a08376cdc42388163c163e5fbc3ac',
            # '更新较慢并且有异常值': '8c6434ed23fb434ab5d16f81e1d70231',
            # '计算特别慢的一般理财1': 'odd3317e014a4e2690187728ce86e737',
            # 'index没有年份的一般理财': '0c3f825c75e64afea931708f8ca47f87',
            # 'index出现空值的理财1': '94fa72ac3a164fd0a50cadb7eed9ac69',
            # '出现重复index的理财1': '856bd581f97940dc98d5c337048704b4',
            # '出现净值更早的一般理财1': '10f9a34aba76497fa3310d995dca81c7',
            '现金管理类一般理财1': '0030a5c98fc843839833f59d498aad34',
            '现金管理类一般理财2': '37a93efb7de247039d99ac553fd056c4',
            '新增份额的一般理财1': 'adf6603378ea40b3853a99cf54ea8da5',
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
