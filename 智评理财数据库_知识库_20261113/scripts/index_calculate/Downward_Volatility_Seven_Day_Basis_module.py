"""
创建日期：2024年6月27日 16点54分
创建人：崔彦达

本模块用于计算基于七日年化收益率计算的下行波动率。

模块包含函数解读：
1、 Calculate_Downward_Volatility_Seven_Day_Basis_Diff(diff: int, data: pd.Series) -> pd.Series
    计算指定间隔时间的下行波动率
    :param diff: int, 计算收益率间隔天数
    :param data:  Series, 列名为seven_day_annualized_excess_return
    :return: result, Series, 下行波动率结果，还没有开方

2、 Calculate_Downward_Volatility_Seven_Day_Basis_From_Date(
        group: list, freq: str, index_name: list, data: pd.Series) -> pd.DataFrame
    计算本月、本季度、今年以来的下行波动率
    :param group: list, 对daily_growth的index进行分组的内容
    :param freq: str, 对daily_growth的index进行分组的频率
    :param index_name: list, 对daily_growth的index进行分组的索引名称
    :param data: Series, 列名为seven_day_annualized_excess_return
    :return: result, Series, 下行波动率结果，还没有开方

3、 Calculate_Establishment_Downward_Volatility_Seven_Day_Basis(data: pd.Series) -> pd.DataFrame
    计算成立以来下行波动率
    :param data: Series, 列名为seven_day_annualized_excess_return
    :return: result, Series, 下行波动率结果，还没有开方

4、 Calculate_Single_Downward_Volatility_Seven_Day_Basis(data: pd.Series) -> pd.DataFrame
    计算单只产品的下行波动率和下行波动率日期
    :param data: Series, 列名为seven_day_annualized_excess_return
    :param calculate_date: bool, 是否计算下行波动率日期，默认不计算
    :return: DataFrame, 基于七日年化收益率计算的下行波动率，index是日期序列，columns包含了11列结果：
            ['seven_day_downward_volatility', 'month_downward_volatility',
             'quarter_downward_volatility', 'half_downward_volatility',
             'one_year_downward_volatility', 'two_year_downward_volatility',
             'three_year_downward_volatility',  'this_month_downward_volatility',
             'this_quarter_downward_volatility', 'this_year_downward_volatility',
             'establishment_downward_volatility']

5、 Calculate_Downward_Volatility_Seven_Day_Basis(db_info: DataBase_Info_module.DataBaseInfo,
                                                  seven_day_annualized_excess_return: pd.DataFrame) -> pd.DataFrame
    计算基于七日年化收益率计算的下行波动率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param seven_day_annualized_excess_return: Series, 列名为seven_day_annualized_excess_return
    :return: DataFrame, 基于七日年化收益率计算的下行波动率，index是日期序列，columns包含了11列结果：
            ['seven_day_downward_volatility', 'month_downward_volatility',
             'quarter_downward_volatility', 'half_downward_volatility',
             'one_year_downward_volatility', 'two_year_downward_volatility',
             'three_year_downward_volatility',  'this_month_downward_volatility',
             'this_quarter_downward_volatility', 'this_year_downward_volatility',
             'establishment_downward_volatility']

6、 Main_Mode(product_ids, savefile, savename)
    主程序函数，用于循环使用
    :param product_ids: dict, key值为检查原因，value值为product_id
    :param savefile: str, 错误信息保存的文件夹
    :param savename: str, 错误信息保存的文件名
    :return: dict->dict, 第一层key值为检查原因，第二层key值为存储的数据名称，第三层key值为存储的数据内容
"""

# 导入python自带模块
# 导入输出不同颜色的模块，其中Fore是具体颜色的函数，init是初始化，方便窗口使用
from colorama import Fore, init
# 导入numpy加速库
# import numba
# from scipy import stats
# 导入日期库
import datetime
import pandas as pd
import numpy as np
# 导入月末日期、季末日期和年末日期
from pandas.tseries.offsets import MonthEnd, QuarterEnd, YearEnd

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
# 导入累计净值与单位净值模块
import Accumulated_Net_Ratio_module
# 导入累计收益率模块
import Accumulated_Return_module
# 导入年化单利收益率模块
import Annualized_Simple_Return_module
# 导入年化复利收益率模块
import Annualized_Compound_Return_module
# 导入基于7日年化单利收益率计算指标的模块
import Index_Calculate_Seven_Day_Basis_module
# 导入超额收益率模块
import Excess_Return_module


# @mydb_module.TimeCompute4(text1='计算指定时间区间的下行波动率')
def Calculate_Downward_Volatility_Seven_Day_Basis_Diff(diff: int, data: pd.Series,
                                                       investment_type: str = None) -> pd.Series:
    """
    计算指定间隔时间的下行波动率
    :param diff: int, 计算收益率间隔天数
    :param data: Series, 列名为seven_day_annualized_excess_return
    :param investment_type: str, 产品投资类型，现金管理类需要做空值检查
    :return: result, Series, 下行波动率结果，还没有开方
    """
    if data is not None and not data.empty:
        if investment_type == '现金管理类':
            result = data.rolling(window=diff, min_periods=1).apply(
                lambda x: np.nan if np.any(np.isnan(x)) else np.mean(x), raw=True)
        else:
            result = data.rolling(window=diff, min_periods=1).mean()
        result.iloc[:diff] = np.nan
        return result
    else:
        return None


# @mydb_module.TimeCompute4(text1='计算指定时间开始的下行波动率')
def Calculate_Downward_Volatility_Seven_Day_Basis_From_Date(
        group: list, freq: str, index_name: list, data: pd.Series,
        investment_type: str = None) -> pd.DataFrame:
    """
    计算本月、本季度、今年以来的下行波动率
    :param group: list, 对daily_growth的index进行分组的内容
    :param freq: str, 对daily_growth的index进行分组的频率
    :param index_name: list, 对daily_growth的index进行分组的索引名称
    :param data: Series, 列名为seven_day_annualized_excess_return
    :param investment_type: str, 产品投资类型，现金管理类需要做空值检查
    :return: result, Series, 下行波动率结果，还没有开方
    """
    if data is not None and not data.empty:
        groups = data.groupby(group, group_keys=False)
        result_list = []
        for group_name, group_data in groups:
            if not group_data.empty and not group_data.isnull().all().all():
                if investment_type == '现金管理类':
                    group_result = group_data.expanding(min_periods=2).apply(
                        lambda x: np.nan if np.any(np.isnan(x)) else np.mean(x), raw=True)
                else:
                    group_result = group_data.expanding(min_periods=2).mean()
                result_list.append(group_result)
        # 如果有数据
        if len(result_list) > 0:
            # 所有计算结果合并成一个dataframe
            result = pd.concat(result_list, axis=0)
            return result
        # 如果没有数据
        else:
            return None
    # 如果净值数据为空
    else:
        return None


# @mydb_module.TimeCompute4(text1='计算成立以来的下行波动率')
def Calculate_Establishment_Downward_Volatility_Seven_Day_Basis(data: pd.Series,
                                                                investment_type: str = None) -> pd.DataFrame:
    """
    计算成立以来下行波动率
    :param data: Series, 列名为seven_day_annualized_excess_return
    :param investment_type: str, 产品投资类型，现金管理类需要做空值检查
    :return: result, Series, 下行波动率结果，还没有开方
    """
    if data is not None and not data.empty:
        if investment_type == '现金管理类':
            result = data.expanding(min_periods=1).apply(
                lambda x: np.nan if np.any(np.isnan(x)) else np.mean(x), raw=True)
        else:
            result = data.expanding(min_periods=1).mean()
        return result


def Calculate_Single_Downward_Volatility_Seven_Day_Basis(data: pd.Series,
                                                          investment_type: str = None) -> pd.DataFrame:
    """
    计算单只产品的下行波动率和下行波动率日期
    :param data: Series, 列名为seven_day_annualized_excess_return
    :param investment_type: str, 产品投资类型，现金管理类需要做空值检查
    :return: DataFrame, 基于七日年化收益率计算的下行波动率，index是日期序列，columns包含了11列结果：
            ['seven_day_downward_volatility', 'month_downward_volatility',
             'quarter_downward_volatility', 'half_downward_volatility',
             'one_year_downward_volatility', 'two_year_downward_volatility',
             'three_year_downward_volatility',  'this_month_downward_volatility',
             'this_quarter_downward_volatility', 'this_year_downward_volatility',
             'establishment_downward_volatility']
    """
    # 初始化列名列表
    columns_list = ['seven_day_downward_volatility', 'month_downward_volatility',
                    'quarter_downward_volatility', 'half_downward_volatility',
                    'one_year_downward_volatility', 'two_year_downward_volatility',
                    'three_year_downward_volatility', 'this_month_downward_volatility',
                    'this_quarter_downward_volatility', 'this_year_downward_volatility',
                    'establishment_downward_volatility']
    # 初始化结果
    downward_volatility_seven_day_basis = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果净值数据不是空的
    if data is not None and not data.empty:
        # 找到日期范围
        date_range = pd.date_range(start=data.index.min(), end=data.index.max(), freq='D')
        # 调整原始数据的日期进行计算
        use_data = data.reindex(index=date_range)
        # 因为下行波动率是本身的平方和，所以这里直接平方方便后面计算
        use_data = np.square(use_data)
        """
        第一步，计算指定日期的下行波动率
        """
        # 调整index
        downward_volatility_seven_day_basis = downward_volatility_seven_day_basis.reindex(index=use_data.index)
        # 初始化对应的列名和数值
        use_name_list = ['seven_day_downward_volatility', 'month_downward_volatility',
                         'quarter_downward_volatility', 'half_downward_volatility',
                         'one_year_downward_volatility', 'two_year_downward_volatility',
                         'three_year_downward_volatility']
        use_num_list = [7, 30, 90, 180, 365, 730, 1095]
        # 循环计算
        for col_name, num in zip(use_name_list, use_num_list):
            # 计算指定日期的下行波动率
            downward_volatility_seven_day_basis[col_name] = \
                Calculate_Downward_Volatility_Seven_Day_Basis_Diff(diff=num, data=use_data,
                                                                    investment_type=investment_type)
        """
        第二步，计算本月、本季度、本年以来的下行波动率
        """
        # 初始化对应的列名和分组方式
        use_name_list2 = ['this_month_downward_volatility', 'this_quarter_downward_volatility',
                          'this_year_downward_volatility', ]
        use_group_list = [[use_data.index.year, use_data.index.month],
                          [use_data.index.year, use_data.index.quarter],
                          [use_data.index.year]]
        use_freq = ['M', 'Q', 'Y']
        use_index_name = [['year', 'month', 'date'],
                          ['year', 'quarter', 'date'],
                          ['year', 'date']]
        # 循环计算
        for col_name, group, freq, index_name in zip(use_name_list2, use_group_list, use_freq, use_index_name):
            # 计算指定日期的下行波动率
            downward_volatility_seven_day_basis[col_name] = \
                Calculate_Downward_Volatility_Seven_Day_Basis_From_Date(group=group, freq=freq, index_name=index_name,
                                                                        data=use_data,
                                                                        investment_type=investment_type)
        """
        第三步，计算成立以来下行波动率
        """
        # 计算成立以来的下行波动率
        downward_volatility_seven_day_basis['establishment_downward_volatility'] = \
            Calculate_Establishment_Downward_Volatility_Seven_Day_Basis(data=use_data,
                                                                         investment_type=investment_type)
    return downward_volatility_seven_day_basis


def Calculate_Downward_Volatility_Seven_Day_Basis(db_info: DataBase_Info_module.DataBaseInfo,
                                                  seven_day_annualized_excess_return: pd.DataFrame) -> pd.DataFrame:
    """
    计算基于七日年化收益率计算的下行波动率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param seven_day_annualized_excess_return: Series, 列名为seven_day_annualized_excess_return
    :return: DataFrame, 基于七日年化收益率计算的下行波动率，index是日期序列，columns包含了11列结果：
            ['seven_day_downward_volatility', 'month_downward_volatility',
             'quarter_downward_volatility', 'half_downward_volatility',
             'one_year_downward_volatility', 'two_year_downward_volatility',
             'three_year_downward_volatility',  'this_month_downward_volatility',
             'this_quarter_downward_volatility', 'this_year_downward_volatility',
             'establishment_downward_volatility']
    """
    # 初始化列名列表
    columns_list = ['seven_day_downward_volatility', 'month_downward_volatility',
                    'quarter_downward_volatility', 'half_downward_volatility',
                    'one_year_downward_volatility', 'two_year_downward_volatility',
                    'three_year_downward_volatility', 'this_month_downward_volatility',
                    'this_quarter_downward_volatility', 'this_year_downward_volatility',
                    'establishment_downward_volatility']
    # 初始化结果
    downward_volatility_seven_day_basis = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果年化超额收益率为空，则直接返回空结果
    if seven_day_annualized_excess_return is None or seven_day_annualized_excess_return.empty:
        # 返回结果
        return downward_volatility_seven_day_basis
    # 如果不为空
    else:
        # 复制使用的数据
        use_seven_day_annualized_excess_return = seven_day_annualized_excess_return.copy()
        # 将低于0的值设置为0
        use_seven_day_annualized_excess_return.clip(lower=None, upper=0, inplace=True)
        # 计算平方和的均值
        downward_volatility_seven_day_basis = Calculate_Single_Downward_Volatility_Seven_Day_Basis(
            data=use_seven_day_annualized_excess_return,
            investment_type=db_info.investment_type)
        # 因为返回的是平方和的均值，所以需要开方
        downward_volatility_seven_day_basis = downward_volatility_seven_day_basis ** 0.5
        return downward_volatility_seven_day_basis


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
        use_text = 'seven_day_annualized_simple_excess_return'
        seven_day_annualized_excess_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Excess_Return_module.Calculate_Excess_Return_Seven_Day_basis)(
            db_info=db_info, annualized_simple_return=annualized_simple_return,
            annualized_compound_return=annualized_compound_return)
        # 第九步，计算下行波动率结果
        use_text = 'downward_volatility_seven_day_basis'
        downward_volatility_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Downward_Volatility_Seven_Day_Basis)(
            db_info=db_info, seven_day_annualized_excess_return=seven_day_annualized_excess_return)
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
            'downward_volatility_seven_day_basis': downward_volatility_seven_day_basis,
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
    file_name = '下行波动率计算错误列表'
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
