"""
创建日期：2024年7月2日 15点27分
创建人：崔彦达

本模块用于计算信息比率指标。
计算公式：信息比率 = (E(产品7日年化单利超额收益率) - beta * E(市场7日年化单利超额收益率)) / Std(产品7日年化单利收益率 - beta * 市场7日年化单利收益率)
                   = jensen_seven_day_basis / tracking_error_seven_day_basis

模块包含函数解读：
1、 Calculate_Information_Ratio_Seven_Day_Basis(jensen_seven_day_basis: pd.DataFrame,
                                                tracking_error_seven_day_basis: pd.DataFrame)
    计算7日年化单利收益率为基准的信息比率
    :param jensen_seven_day_basis: DataFrame, 包含了Alpha值，index是日期序列，columns包含了11列结果：
                ['seven_day_alpha', 'month_alpha', 'quarter_alpha', 'half_alpha', 'one_year_alpha',
                 'two_year_alpha',  'three_year_alpha', 'this_month_alpha', 'this_quarter_alpha',
                 'this_year_alpha', 'establishment_alpha']
    :param tracking_error_seven_day_basis: DataFrame, 产品的跟踪误差Tracking Error，是基于7日年化单利收益率的，columns包含了11列结果：
            ['seven_day_tracking_error', 'month_tracking_error', 'quarter_tracking_error', 'half_tracking_error', 'one_year_tracking_error',
             'two_year_tracking_error',  'three_year_tracking_error', 'this_month_tracking_error', 'this_quarter_tracking_error',
             'this_year_tracking_error', 'establishment_tracking_error']
    :return: DataFrame, 以7日年化单利收益率为基准的信息比率，columns包含了11列结果：
            ['seven_day_information_ratio', 'month_information_ratio', 'quarter_information_ratio', 'half_information_ratio', 'one_year_information_ratio',
             'two_year_information_ratio',  'three_year_information_ratio', 'this_month_information_ratio', 'this_quarter_information_ratio',
             'this_year_information_ratio', 'establishment_information_ratio']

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
# 导入合并后净值模块
import Combined_Net_Value_module
# 导入插值净值和每日增长率模块
import Interpolate_Net_Value_Daily_Growth_module
# 导入累计净值与单位净值比率模块
import Accumulated_Net_Ratio_module
# 导入累计收益率模块
import Accumulated_Return_module
# 导入年化单利收益率模块
import Annualized_Simple_Return_module
# 导入年化复利收益率模块
import Annualized_Compound_Return_module
# 导入收益率均值模块
import Mean_Annualized_Simple_Return_module
# 导入超额收益率模块
import Excess_Return_module
# 导入Beta模块
import Beta_Seven_Day_Basis_module
# 导入詹森指数模块
import Jensen_Seven_Day_Basis_module
# 导入跟踪误差模块
import Tracking_Error_Seven_Day_Basis_module


def Calculate_Information_Ratio_Seven_Day_Basis(jensen_seven_day_basis: pd.DataFrame,
                                                tracking_error_seven_day_basis: pd.DataFrame) -> pd.DataFrame:
    """
    计算7日年化单利收益率为基准的信息比率
    :param jensen_seven_day_basis: DataFrame, 包含了Alpha值，index是日期序列，columns包含了11列结果：
                ['seven_day_alpha', 'month_alpha', 'quarter_alpha', 'half_alpha', 'one_year_alpha',
                 'two_year_alpha',  'three_year_alpha', 'this_month_alpha', 'this_quarter_alpha',
                 'this_year_alpha', 'establishment_alpha']
    :param tracking_error_seven_day_basis: DataFrame, 产品的跟踪误差Tracking Error，是基于7日年化单利收益率的，columns包含了11列结果：
            ['seven_day_tracking_error', 'month_tracking_error', 'quarter_tracking_error', 'half_tracking_error', 'one_year_tracking_error',
             'two_year_tracking_error',  'three_year_tracking_error', 'this_month_tracking_error', 'this_quarter_tracking_error',
             'this_year_tracking_error', 'establishment_tracking_error']
    :return: DataFrame, 以7日年化单利收益率为基准的信息比率，columns包含了11列结果：
            ['seven_day_information_ratio', 'month_information_ratio', 'quarter_information_ratio', 'half_information_ratio', 'one_year_information_ratio',
             'two_year_information_ratio',  'three_year_information_ratio', 'this_month_information_ratio', 'this_quarter_information_ratio',
             'this_year_information_ratio', 'establishment_information_ratio']
    """
    # 初始化列名列表
    columns_list = ['seven_day_information_ratio', 'month_information_ratio', 'quarter_information_ratio',
                    'half_information_ratio', 'one_year_information_ratio', 'two_year_information_ratio',
                    'three_year_information_ratio', 'this_month_information_ratio', 'this_quarter_information_ratio',
                    'this_year_information_ratio', 'establishment_information_ratio']
    # 初始化结果DataFrame
    information_ratio_seven_day_basis = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 判断数据是否为空
    jensen_seven_day_basis_empty = jensen_seven_day_basis is None or jensen_seven_day_basis.empty
    tracking_error_seven_day_basis_empty = tracking_error_seven_day_basis is None or tracking_error_seven_day_basis.empty
    # 如果没有数据
    if jensen_seven_day_basis_empty or tracking_error_seven_day_basis_empty:
        # 直接返回空结果
        return information_ratio_seven_day_basis
    # 如果有数据
    else:
        # 如果跟踪误差为0，则直接替换为空值
        tracking_error_seven_day_basis = tracking_error_seven_day_basis.replace(0, np.nan)
        # 做好列名结果
        jensen_columns = jensen_seven_day_basis.columns.tolist()
        tracking_error_columns = tracking_error_seven_day_basis.columns.tolist()
        # 进行配对
        use_pairs = zip(columns_list, jensen_columns, tracking_error_columns)
        # 开始循环计算
        for column_name, jensen_column_name, tracking_error_column_name in use_pairs:
            # 计算信息比率
            information_ratio_seven_day_basis[column_name] = jensen_seven_day_basis[jensen_column_name] / \
                                                             tracking_error_seven_day_basis[tracking_error_column_name]
        # 最后修改格式
        information_ratio_seven_day_basis = information_ratio_seven_day_basis.astype('float')
        return information_ratio_seven_day_basis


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
        # 第十步，计算7日年化收益率的市场超额收益率
        use_text = 'seven_day_annualized_simple_excess_return_market'
        seven_day_annualized_simple_excess_return_market = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market)(
            db_info=db_info)
        # 第十一步，计算Beat指标
        use_text = 'beta_seven_day_basis'
        beta_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Beta_Seven_Day_Basis_module.Calculate_Beta_Seven_Day_Basis)(
            seven_day_annualized_excess_return=seven_day_annualized_excess_return,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 第十二步，计算市场超额收益率的均值
        use_text = 'annualized_simple_mean_excess_return_market'
        annualized_simple_mean_excess_return_market = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Annualized_Mean_Excess_Return)(
            db_info=db_info, seven_day_annualized_excess_return=seven_day_annualized_simple_excess_return_market)
        # 第十三步，计算Jensen Alpha
        use_text = 'jensen_seven_day_basis'
        jensen_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Jensen_Seven_Day_Basis_module.Calculate_Jensen_Seven_Day_Basis)(
            db_info=db_info, beta_seven_day_basis=beta_seven_day_basis,
            annualized_mean_excess_return=annualized_mean_excess_return,
            annualized_simple_mean_excess_return_market=annualized_simple_mean_excess_return_market)
        # 第十四步，计算Tracking_Error的跟踪误差
        use_text = 'tracking_error_seven_day_basis'
        tracking_error_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Tracking_Error_Seven_Day_Basis_module.Calculate_Tracking_Error_Seven_Day_Basis)(
            beta_seven_day_basis=beta_seven_day_basis,
            seven_day_annualized_excess_return=seven_day_annualized_excess_return,
            seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
        # 第十五步，计算信息比率
        use_text = 'information_ratio_seven_day_basis'
        information_ratio_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Information_Ratio_Seven_Day_Basis)(
            jensen_seven_day_basis=jensen_seven_day_basis,
            tracking_error_seven_day_basis=tracking_error_seven_day_basis)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'daily_growth': daily_growth,
            'accmulated_net_ratio': accmulated_net_ratio,
            'accumulated_return': accumulated_return,
            'annualized_simple_return': annualized_simple_return,
            'seven_day_annualized_excess_return': seven_day_annualized_excess_return,
            'annualized_mean_excess_return': annualized_mean_excess_return,
            'seven_day_annualized_simple_excess_return_market': seven_day_annualized_simple_excess_return_market,
            'beta_seven_day_basis': beta_seven_day_basis,
            'jensen_seven_day_basis': jensen_seven_day_basis,
            'tracking_error_seven_day_basis': tracking_error_seven_day_basis,
            'information_ratio_seven_day_basis': information_ratio_seven_day_basis,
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
    file_name = '信息比率计算错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '成立以来信息比率为空的一般理财1': '319f225606e8468497a1b85b35638bbe',
            '成立以来信息比率为空的一般理财2': 'd9520e489c8e4f448b53fddc1b386e82',
            # '结果太大的一般理财1': '6bc0f848108b4ae4975176d7cd42af3e',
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
