"""
创建日期：2024年7月7日 19点54分
创建人：崔彦达

本模块用于计算兴银理财的定制字段，包括近9个月累计收益率（%）、近9个月年化单利收益率（%）、近9个月年化复利收益率（%）
                                        近9个月最大回撤率、近9个月收益波动率、近9个月收益下行波动率

模块包含函数解读：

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
# 导入最大回撤模块
import Max_Drawdown_module
# 导入指标计算模块
import Index_Calculate_Seven_Day_Basis_module
# 导入下行波动率模块
import Downward_Volatility_Seven_Day_Basis_module
# 导入超额收益模块
import Excess_Return_module


def Calculate_Nine_Month_Max_Drawdown(data: pd.DataFrame) -> pd.DataFrame:
    """
    计算9个月以来的最大回撤率
    :param data: DataFrame, 包含了单位净值和累计净值的结果
                            net_worth  accumulated_net
        net_worth_date
        2021-03-31         1.0000           1.0000
        2021-04-01         1.0000           1.0000
        2021-04-07         1.0000           1.0000
        2021-04-14         1.0004           1.0004
        2021-04-21         1.0010           1.0010
    :return: DataFrame, 列名为
    ['nine_month_max_drawdown', 'nine_month_max_drawdown_start_date', 'month_max_drawdown_end_date',]
    """
    # 再判断累计净值是否为空
    if data is None or data.empty:
        # 那么直接返回空结果
        return mydb_module.Return_Empty_Result(columns_list=['nine_month_max_drawdown'], Is_Series=True)
    # 如果累计净值不为空
    else:
        # 那么只计算9个月以来的最大回撤
        nine_month_max_drawdown = Max_Drawdown_module.Calculate_Max_Drawdown_Diff(
            diff=270, data=data, calculate_date=False)
        return nine_month_max_drawdown


def Calculate_Nine_Month_Index(db_info: DataBase_Info_module.DataBaseInfo, combined_net_value: pd.DataFrame,
                               interpolate_net_value: pd.DataFrame, daily_growth: pd.Series,
                               accumulated_net_ratio: pd.Series, annualized_simple_return: pd.DataFrame,
                               seven_day_annualized_excess_return: pd.Series) -> pd.DataFrame:
    """
    计算9个月以来的定制指标
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param combined_net_value: DataFrame, 包含了单位净值、累计净值、万份收益、七日年化收益率、初始净值以及初始净值判断
                          dwjz    ljjz  wfsy  qrnhsyl  csjz  is_initial
            jz_date
            2021-04-01  1.0000  1.0000   NaN      NaN   1.0         1.0
            2021-04-07  1.0000  1.0000   NaN      NaN   NaN         NaN
            2021-04-14  1.0004  1.0004   NaN      NaN   NaN         NaN
            2021-04-21  1.0010  1.0010   NaN      NaN   NaN         NaN
            2021-04-28  1.0017  1.0017   NaN      NaN   NaN         NaN
    :param interpolate_net_value: pd.DataFrame, 插值净值，包含了单位净值和累计净值的插值结果
                        interpolate_net_value  interpolate_accumulated_net_value
            2020-09-09                 1.0000                             1.0000
            2020-09-10                 1.0001                             1.0001
            2020-09-11                 1.0001                             1.0001
            2020-09-12                 1.0002                             1.0002
            2020-09-13                 1.0003                             1.0003
    :param daily_growth: Series, 每日增长率
                        参考数据：
                        2022-09-27    0.000017
                        2022-09-28    0.000017
                        2022-09-29    0.000017
                        2022-09-30    0.000017
                        2022-10-01    0.000017
    :param accumulated_net_ratio: Series, 插值后的累计净值除以单位净值，如果有初始净值，那么第一天的就是累计净值除以初始净值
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
    :param annualized_simple_return: DataFrame, 年化单利收益率，index是日期序列，
                                columns包含了11列结果：
                                ['seven_day_annualized_simple_return', 'month_annualized_simple_return',
                                'quarter_annualized_simple_return', 'half_annualized_simple_return',
                                'one_year_annualized_simple_return', 'two_year_annualized_simple_return',
                                'three_year_annualized_simple_return',  'this_month_annualized_simple_return',
                                'this_quarter_annualized_simple_return', 'this_year_annualized_simple_return',
                                'establishment_annualized_simple_return']
    :param seven_day_annualized_excess_return: Series, 列名为seven_day_annualized_excess_return
    :return: DataFrame, 9个月以来的定制指标，
            包含了9个月累计收益率（%）、近9个月年化单利收益率（%）、近9个月年化复利收益率（%）
                近9个月最大回撤率、近9个月收益波动率、近9个月收益下行波动率
    """
    # 初始化列名列表
    columns_list = ['nine_month_accumulated_return', 'nine_month_annualized_simple_return',
                    'nine_month_annualized_compound_return', 'nine_month_max_drawdown',
                    'nine_month_volatility', 'nine_month_downward_volatility']
    # 初始化结果
    nine_month_index = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 判断产品的类型
    if db_info.investment_type == '现金管理类':
        # 如果插值净值不为空
        if interpolate_net_value is not None and not interpolate_net_value.empty:
            # 选取需要的数据
            use_data = interpolate_net_value.copy()
            # 修改列名
            use_data.rename(columns={'interpolate_net_value': 'net_worth',
                                     'interpolate_accumulated_net_value': 'accumulated_net'}, inplace=True)
        # 如果为空
        else:
            # 设置使用数据为空
            use_data = None
    # 如果数据类型不为空
    else:
        # 如果合并净值不为空
        if combined_net_value is not None and not combined_net_value.empty:
            # 选取需要的数据
            use_data = combined_net_value.copy()
            # 修改列名
            use_data = combined_net_value[['net_worth', 'accumulated_net']].copy()
        # 如果为空
        else:
            # 设置使用数据为空
            use_data = None
    # 如果有数据
    if use_data is not None and not use_data.empty:
        # 找到日期范围
        date_range = pd.date_range(start=use_data.index.min(), end=use_data.index.max(), freq='D')
        # 调整原始数据的日期进行计算
        use_data = use_data.reindex(index=date_range)
        # 计算9个月以来的最大回撤
        nine_month_max_drawdown = Calculate_Nine_Month_Max_Drawdown(data=use_data)
    # 如果没有数据
    else:
        # 设置为空结果
        nine_month_max_drawdown = mydb_module.Return_Empty_Result(columns_list=['nine_month_max_drawdown'], Is_Series=True)
    # 判断每日增长率是否为空
    if daily_growth is None or daily_growth.empty:
        # 如果数据为空
        if nine_month_max_drawdown is None or nine_month_max_drawdown.empty:
            # 那么直接返回空结果
            return nine_month_index
        # 如果数据不为空
        else:
            # 调整数据index
            nine_month_index = nine_month_index.reindex(
                nine_month_max_drawdown.loc[db_info.sub_product_start_date:use_data.index.max()].index)
            # 填充数据
            nine_month_index['nine_month_max_drawdown'] = nine_month_max_drawdown
            return nine_month_index
    # 如果有每日增长率
    else:
        # 计算9个月以来的累计收益率
        nine_month_accumulated_return = Accumulated_Return_module.Calculate_Accumulated_Return_Diff(
            diff=270, daily_growth=daily_growth, accumulated_net_ratio=accumulated_net_ratio)
        # 计算9个月以来的年化单利收益率、年化复利收益率
        nine_month_annualized_simple_return = Annualized_Simple_Return_module.Calculate_Annulized_Simple_Return_Diff(
            diff=270, accumulated_return=nine_month_accumulated_return)
        nine_month_annualized_compound_return = Annualized_Compound_Return_module.Calculate_Annulized_Compound_Return_Diff(
            diff=270, accumulated_return=nine_month_accumulated_return)
        # 如果年化单利收益率为空
        if annualized_simple_return is None or annualized_simple_return.empty:
            # 那么直接返回空结果
            nine_month_volatility = mydb_module.Return_Empty_Result(columns_list=['nine_month_volatility'],
                                                                    Is_Series=True)
            nine_month_downward_volatility = mydb_module.Return_Empty_Result(
                columns_list=['nine_month_downward_volatility'], Is_Series=True)
        else:
            # 选取近7日年化单利收益率
            seven_day_annualized_simple_return = annualized_simple_return['seven_day_annualized_simple_return'].copy()
            # 如果还是空
            if seven_day_annualized_simple_return is None or seven_day_annualized_simple_return.empty:
                # 那么直接返回空结果
                nine_month_volatility = mydb_module.Return_Empty_Result(columns_list=['nine_month_volatility'],
                                                                        Is_Series=True)
            # 如果不为空
            else:
                # 计算9个月以来的波动率和下行波动率
                nine_month_volatility = Index_Calculate_Seven_Day_Basis_module.Calculate_Index_Diff(
                    db_info=db_info, diff=270, index_name='vol',
                    seven_day_annualized_return=seven_day_annualized_simple_return)
        # 如果近7日年化单利超额收益率为空
        if seven_day_annualized_excess_return is None or seven_day_annualized_excess_return.empty:
            # 那么直接返回空结果
            nine_month_downward_volatility = mydb_module.Return_Empty_Result(
                columns_list=['nine_month_downward_volatility'], Is_Series=True)
        # 如果不为空
        else:
            # 那么对近7日年化单利超额收益率设置上限为0
            seven_day_annualized_excess_return2 = seven_day_annualized_excess_return.clip(lower=None, upper=0)
            # 将调整后的结果进行平方
            use_data = np.square(seven_day_annualized_excess_return2)
            # 计算9个月以来的下行平方和
            nine_month_downward_volatility = Downward_Volatility_Seven_Day_Basis_module.Calculate_Downward_Volatility_Seven_Day_Basis_Diff(
                diff=270, data=use_data)
        # 调整数据index
        nine_month_index = nine_month_index.reindex(pd.date_range(db_info.sub_product_start_date, use_data.index.max(), freq='D'))
        # 最后赋值数据
        nine_month_index['nine_month_accumulated_return'] = nine_month_accumulated_return
        nine_month_index['nine_month_annualized_simple_return'] = nine_month_annualized_simple_return
        nine_month_index['nine_month_annualized_compound_return'] = nine_month_annualized_compound_return
        nine_month_index['nine_month_max_drawdown'] = nine_month_max_drawdown
        nine_month_index['nine_month_volatility'] = nine_month_volatility
        nine_month_index['nine_month_downward_volatility'] = nine_month_downward_volatility
        # 调整格式
        nine_month_index = nine_month_index.astype('float')
        return nine_month_index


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
        # 第三步，获取产品插值净值和每日增长率
        use_text = 'interpolate_net_value\ndaily_growth'
        interpolate_net_value, daily_growth = mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=2)(
            Interpolate_Net_Value_Daily_Growth_module.Calculate_Interpolate_Net_Value_Daily_Growth)(
            db_info=db_info, combined_net_value=combined_net_value)
        # 第四步，计算累计净值除以单位净值的比例
        use_text = 'accmulated_net_ratio'
        accumulated_net_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Net_Ratio_module.Calculate_Accumulate_Net_Ratio)(
            db_info=db_info, interpolate_net_value=interpolate_net_value)
        # 第五步，计算累计收益率
        use_text = 'accumulated_return'
        accumulated_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Return_module.Calculate_Accumulated_Return)(
            daily_growth=daily_growth, accumulated_net_ratio=accumulated_net_ratio)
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
        use_text = 'seven_day_annualized_simple_excess_return'
        seven_day_annualized_excess_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Excess_Return_Seven_Day_basis)(
            db_info=db_info, annualized_simple_return=annualized_simple_return,
            annualized_compound_return=annualized_compound_return)
        # 第九步，计算9个月以来的相关指标
        use_text = 'nine_month_index'
        nine_month_index = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Nine_Month_Index)(
            db_info=db_info, combined_net_value=combined_net_value, interpolate_net_value=interpolate_net_value,
            daily_growth=daily_growth, accumulated_net_ratio=accumulated_net_ratio,
            annualized_simple_return=annualized_simple_return,
            seven_day_annualized_excess_return=seven_day_annualized_excess_return)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'interpolate_net_value': interpolate_net_value,
            'daily_growth': daily_growth,
            'accumulated_net_ratio': accumulated_net_ratio,
            'accumulated_return': accumulated_return,
            'annualized_simple_return': annualized_simple_return,
            'nine_month_index': nine_month_index,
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
    file_name = '兴银定制指标计算错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '计算结果不为0，但是数据库为0': '0030a5c98fc843839833f59d498aad34',
            # '尝试读取空字符的一般理财1': '02ef02ad4bac4966a3da76e2768ed220',
            # '净值全部为空的一般理财': '002a08376cdc42388163c163e5fbc3ac',
            # '更新较慢并且有异常值': '8c6434ed23fb434ab5d16f81e1d70231',
            # '计算特别慢的一般理财1': 'odd3317e014a4e2690187728ce86e737',
            # 'index没有年份的一般理财': '0c3f825c75e64afea931708f8ca47f87',
            # 'index出现空值的理财1': '94fa72ac3a164fd0a50cadb7eed9ac69',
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
