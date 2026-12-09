"""
创建日期：2024年6月20日 14点58分
创建人：崔彦达

本模块目标是计算年化单利收益率

模块包含函数解读：
1、 Calculate_Annulized_Simple_Return_Diff(diff: int, accumulated_return: pd.DataFrame) -> pd.Series
    计算指定间隔时间的年化单利收益率
    :param diff: int, 计算收益率间隔天数
    :param accumulated_return: Series, 从0开始的自增序号对应的收益率结果
                            参考数据：
                            2021-04-01         NaN
                            2021-04-02         NaN
                            2021-04-03         NaN
                            2021-04-04         NaN
                            2021-04-05         NaN
                                            ...
                            2023-07-29    0.000561
                            2023-07-30    0.000561
                            2023-07-31    0.000561
                            2023-08-01    0.000561
                            2023-08-02    0.000561
                            Freq: D, Name: seven_day_accumulated_return, Length: 854, dtype: float64
    :return: result, Series, 年化单利收益率
            参考数据：
            2021-04-01         NaN
            2021-04-02         NaN
            2021-04-03         NaN
            2021-04-04         NaN
            2021-04-05         NaN
            ...
            2023-07-29    0.000561
            2023-07-30    0.000561
            2023-07-31    0.000561
            2023-08-01    0.000561
            2023-08-02    0.000561
            Freq: D, Name: seven_day_accumulated_return, Length: 854, dtype: float64

2、 Calculate_Annualized_Simple_Return_From_Date(freq: str, accumulated_return: pd.Series) -> pd.Series
    计算本月、本季度、今年以来的年化单利收益率
    :param freq: str, 对累计收益率进行分组的index进行分组的频率
    :param accumulated_return: Series, 从0开始的自增序号对应的收益率结果
                            参考数据：
                            2021-04-01         NaN
                            2021-04-02         NaN
                            2021-04-03         NaN
                            2021-04-04         NaN
                            2021-04-05         NaN
                                            ...
                            2023-07-29    0.000561
                            2023-07-30    0.000561
                            2023-07-31    0.000561
                            2023-08-01    0.000561
                            2023-08-02    0.000561
                            Freq: D, Name: this_quarter_accumulated_return, Length: 854, dtype: float64
    :return: result, Series, 计算本月、本季度、今年以来的年化单利收益率
            参考数据：
            2021-04-01    0.000000
            2021-04-02    0.000000
            2021-04-03    0.000000
            2021-04-04    0.000000
            2021-04-05    0.000000
                            ...
            2023-07-29    0.002302
            2023-07-30    0.002382
            2023-07-31    0.002463
            2023-08-01    0.002543
            2023-08-02    0.002623
            Freq: D, Name: this_quarter_annualized_simple_return, Length: 854, dtype: float64

3、 Calculate_Establishment_Annualized_Simple_Return(accumulated_return: pd.Series) -> pd.Series
    计算成立以来年化单利收益率
    :param accumulated_return: Series, 从0开始的自增序号对应的收益率结果
                            参考数据：
                            2021-04-01         NaN
                            2021-04-02         NaN
                            2021-04-03         NaN
                            2021-04-04         NaN
                            2021-04-05         NaN
                                            ...
                            2023-07-29    0.000561
                            2023-07-30    0.000561
                            2023-07-31    0.000561
                            2023-08-01    0.000561
                            2023-08-02    0.000561
                            Freq: D, Name: this_quarter_accumulated_return, Length: 854, dtype: float64
    :return: result, Series, 从0开始的自增序号对应的收益率结果
            参考数据：
            2021-04-01    0.000000
            2021-04-02    0.000000
            2021-04-03    0.000000
            2021-04-04    0.000000
            2021-04-05    0.000000
                            ...
            2023-07-29    0.029997
            2023-07-30    0.029999
            2023-07-31    0.030001
            2023-08-01    0.030002
            2023-08-02    0.030004
            Freq: D, Name: establishment_annualized_simple_return, Length: 854, dtype: float64

4、 Calculate_Annualized_Simple_Return(accumulated_return: pd.DataFrame) -> pd.DataFrame
    计算所有的年化单利收益率
    :param accumulated_return: Series, 从0开始的自增序号对应的收益率结果
                            参考数据：
                            2021-04-01         NaN
                            2021-04-02         NaN
                            2021-04-03         NaN
                            2021-04-04         NaN
                            2021-04-05         NaN
                                            ...
                            2023-07-29    0.000561
                            2023-07-30    0.000561
                            2023-07-31    0.000561
                            2023-08-01    0.000561
                            2023-08-02    0.000561
                            Freq: D, Name: this_quarter_accumulated_return, Length: 854, dtype: float64
    :return: DataFrame, 年化单利收益率，index是日期序列，
            columns包含了10列结果：
            ['seven_day_annualized_simple_return', 'month_annualized_simple_return',
            'quarter_annualized_simple_return', 'half_annualized_simple_return',
            'one_year_annualized_simple_return', 'two_year_annualized_simple_return',
            'three_year_annualized_simple_return',  'this_month_annualized_simple_return',
            'this_quarter_annualized_simple_return', 'this_year_annualized_simple_return',
            'establishment_annualized_simple_return']

5、 Main_Mode(product_ids, savefile, savename)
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
# 导入数据库链接模块
import DataBase_Info_module
# 导入合并后净值模块
import Combined_Net_Value_module
# 导入每日增长率模块
import Interpolate_Net_Value_Daily_Growth_module
# 导入累计净值与单位净值比例的模块
import Accumulated_Net_Ratio_module
# 导入累计收益率模块
import Accumulated_Return_module


def Calculate_Annulized_Simple_Return_Diff(diff: int, accumulated_return: pd.DataFrame) -> pd.Series:
    """
    计算指定间隔时间的年化单利收益率
    :param diff: int, 计算收益率间隔天数
    :param accumulated_return: Series, 从0开始的自增序号对应的收益率结果
                            参考数据：
                            2021-04-01         NaN
                            2021-04-02         NaN
                            2021-04-03         NaN
                            2021-04-04         NaN
                            2021-04-05         NaN
                                            ...
                            2023-07-29    0.000561
                            2023-07-30    0.000561
                            2023-07-31    0.000561
                            2023-08-01    0.000561
                            2023-08-02    0.000561
                            Freq: D, Name: seven_day_accumulated_return, Length: 854, dtype: float64
    :return: result, Series, 年化单利收益率
            参考数据：
            2021-04-01         NaN
            2021-04-02         NaN
            2021-04-03         NaN
            2021-04-04         NaN
            2021-04-05         NaN
            ...
            2023-07-29    0.000561
            2023-07-30    0.000561
            2023-07-31    0.000561
            2023-08-01    0.000561
            2023-08-02    0.000561
            Freq: D, Name: seven_day_accumulated_return, Length: 854, dtype: float64
    """
    # 如果累计收益率不是空的
    if accumulated_return is not None and not accumulated_return.empty:
        # 计算年化收益率-单利
        result = accumulated_return.astype('float') / diff * 365
    else:
        # 设置为空的结果
        result = pd.Series(dtype='float')
    return result


def Calculate_Annualized_Simple_Return_From_Date(freq: str, accumulated_return: pd.Series) -> pd.Series:
    """
    计算本月、本季度、今年以来的年化单利收益率
    :param freq: str, 对累计收益率进行分组的index进行分组的频率
    :param accumulated_return: Series, 从0开始的自增序号对应的收益率结果
                            参考数据：
                            2021-04-01         NaN
                            2021-04-02         NaN
                            2021-04-03         NaN
                            2021-04-04         NaN
                            2021-04-05         NaN
                                            ...
                            2023-07-29    0.000561
                            2023-07-30    0.000561
                            2023-07-31    0.000561
                            2023-08-01    0.000561
                            2023-08-02    0.000561
                            Freq: D, Name: this_quarter_accumulated_return, Length: 854, dtype: float64
    :return: result, Series, 计算本月、本季度、今年以来的年化单利收益率
            参考数据：
            2021-04-01    0.000000
            2021-04-02    0.000000
            2021-04-03    0.000000
            2021-04-04    0.000000
            2021-04-05    0.000000
                            ...
            2023-07-29    0.002302
            2023-07-30    0.002382
            2023-07-31    0.002463
            2023-08-01    0.002543
            2023-08-02    0.002623
            Freq: D, Name: this_quarter_annualized_simple_return, Length: 854, dtype: float64
    """
    # 如果累计收益率不是空的
    if accumulated_return is not None and not accumulated_return.empty:
        # 设置开始日期
        start_date = accumulated_return.index.min()
        # 然后获取所有日期的对应频率的开始日期
        # 这里有一个问题，就是成立日所在的月份、季度、年份，开始日期不再是成立日期，而是对应的期初日期，需要调整
        index_freq_start_date = accumulated_return.index.to_period(freq).start_time
        # 得到真实使用的列表，这样最小的是成立日期
        # 转化成Series
        start_date_series = pd.Series([x if x >= start_date else start_date for x in index_freq_start_date])
        # 得到每日累计收益率对应的天数
        time_diff = (pd.Series(accumulated_return.index) - start_date_series).dt.days + 1
        # 修改index
        time_diff.index = accumulated_return.index
        # 得到年化收益率
        result = accumulated_return.astype('float') / time_diff * 365
    # 如果累计收益率为空
    else:
        # 设置为空数据
        result = pd.Series(dtype='float')
    return result


def Calculate_Establishment_Annualized_Simple_Return(accumulated_return: pd.Series) -> pd.Series:
    """
    计算成立以来年化单利收益率
    :param accumulated_return: Series, 从0开始的自增序号对应的收益率结果
                            参考数据：
                            2021-04-01         NaN
                            2021-04-02         NaN
                            2021-04-03         NaN
                            2021-04-04         NaN
                            2021-04-05         NaN
                                            ...
                            2023-07-29    0.000561
                            2023-07-30    0.000561
                            2023-07-31    0.000561
                            2023-08-01    0.000561
                            2023-08-02    0.000561
                            Freq: D, Name: this_quarter_accumulated_return, Length: 854, dtype: float64
    :return: result, Series, 从0开始的自增序号对应的收益率结果
            参考数据：
            2021-04-01    0.000000
            2021-04-02    0.000000
            2021-04-03    0.000000
            2021-04-04    0.000000
            2021-04-05    0.000000
                            ...
            2023-07-29    0.029997
            2023-07-30    0.029999
            2023-07-31    0.030001
            2023-08-01    0.030002
            2023-08-02    0.030004
            Freq: D, Name: establishment_annualized_simple_return, Length: 854, dtype: float64
    """
    # 如果累计收益率不是空的
    if accumulated_return is not None and not accumulated_return.empty:
        # 计算得到时间间隔
        time_diff = (accumulated_return.index - accumulated_return.index.min()).days + 1
        # 计算成立以来年化收益率-单利
        result = accumulated_return.astype('float') / time_diff * 365
    # 如果没有每日增长率
    else:
        # 计算成立以来年化收益率，设置为空
        result = pd.Series(dtype='float')
    return result


def Calculate_Annualized_Simple_Return(accumulated_return: pd.DataFrame) -> pd.DataFrame:
    """
    计算所有的年化单利收益率
    :param accumulated_return: Series, 从0开始的自增序号对应的收益率结果
                            参考数据：
                            2021-04-01         NaN
                            2021-04-02         NaN
                            2021-04-03         NaN
                            2021-04-04         NaN
                            2021-04-05         NaN
                            ...
                            2023-07-29    0.000561
                            2023-07-30    0.000561
                            2023-07-31    0.000561
                            2023-08-01    0.000561
                            2023-08-02    0.000561
                            Freq: D, Name: this_quarter_accumulated_return, Length: 854, dtype: float64
    :return: DataFrame, 年化单利收益率，index是日期序列，
            columns包含了11列结果：
            ['seven_day_annualized_simple_return', 'month_annualized_simple_return',
            'quarter_annualized_simple_return', 'half_annualized_simple_return',
            'one_year_annualized_simple_return', 'two_year_annualized_simple_return',
            'three_year_annualized_simple_return',  'this_month_annualized_simple_return',
            'this_quarter_annualized_simple_return', 'this_year_annualized_simple_return',
            'establishment_annualized_simple_return']
    """
    # 初始化列名列表
    columns_list = ['seven_day_annualized_simple_return', 'month_annualized_simple_return',
                    'quarter_annualized_simple_return', 'half_annualized_simple_return',
                    'one_year_annualized_simple_return', 'two_year_annualized_simple_return',
                    'three_year_annualized_simple_return', 'this_month_annualized_simple_return',
                    'this_quarter_annualized_simple_return', 'this_year_annualized_simple_return',
                    'establishment_annualized_simple_return']
    # 初始化结果
    annualized_simple_return = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果每日增长率为空
    if accumulated_return is None or accumulated_return.empty:
        # 返回空值
        return annualized_simple_return
    # 补充日期列，目的是避免先计算的7日年化收益率，造成后面的日期减少
    annualized_simple_return = annualized_simple_return.reindex(accumulated_return.index)
    """
    第一步，计算指定日期的年化单利收益率
    """
    # 初始化对应的列名和数值
    use_name_list = ['seven_day_annualized_simple_return', 'month_annualized_simple_return',
                     'quarter_annualized_simple_return', 'half_annualized_simple_return',
                     'one_year_annualized_simple_return', 'two_year_annualized_simple_return',
                     'three_year_annualized_simple_return']
    use_num_list = [7, 30, 90, 180, 365, 730, 1095]
    # 循环计算
    for col_name, num in zip(use_name_list, use_num_list):
        # 替换列名
        accumulated_column = col_name.replace('_annualized_simple_return', '_accumulated_return')
        # 计算指定日期的年化单利收益率
        annualized_simple_return[col_name] = Calculate_Annulized_Simple_Return_Diff(
            diff=num, accumulated_return=accumulated_return[accumulated_column])
    """
    第二步，计算本月、本季度、本年以来的年化单利收益率
    """
    # 初始化对应的列名和分组方式
    use_name_list2 = ['this_month_annualized_simple_return', 'this_quarter_annualized_simple_return',
                      'this_year_annualized_simple_return']
    use_freq = ['M', 'Q', 'Y']
    # 循环计算
    for col_name, freq in zip(use_name_list2, use_freq):
        # 替换列名
        accumulated_column = col_name.replace('_annualized_simple_return', '_accumulated_return')
        # 计算从某个日期开始的年化单利收益率
        annualized_simple_return[col_name] = Calculate_Annualized_Simple_Return_From_Date(
            freq=freq, accumulated_return=accumulated_return[accumulated_column])
    """
    第三步，计算成立以来年化单利收益率
    """
    annualized_simple_return['establishment_annualized_simple_return'] = \
        Calculate_Establishment_Annualized_Simple_Return(
            accumulated_return=accumulated_return['establishment_accumulated_return'])
    # 调整格式
    annualized_simple_return = annualized_simple_return.astype('float')
    return annualized_simple_return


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
        # 第三步，获取产品插值净值和每日增长率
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
            Calculate_Annualized_Simple_Return)(
            accumulated_return=accumulated_return)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'daily_growth': daily_growth,
            'accmulated_net_ratio': accmulated_net_ratio,
            'accumulated_return': accumulated_return,
            'annualized_simple_return': annualized_simple_return,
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
    file_name = '年化单利收益率错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '数值型业绩比较基准': 'cf2be3d23abb48c1a5420e403a5233c2',
            '成立以来年化收益率有误': 'ee139e5587bf410d8f1e564725eec95f',
            # '测试': '48767c1d19ee464887d34fde3bdcf335',
            # '近7日年化单利收益率异常值1': '000625123ade437db177ac6d5d121b71',
            # '近7日年化单利收益率异常值2': '0016e2b6c6ef4356b2fe7b21a1645179',
            "unsupported operand type(s) for -: 'numpy.ndarray' and 'Timedelta'": 'c257b2993a024c75a1e8ad60809f56d0',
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
            # '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            # '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            # '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            # '净值更新的结构理财1': 'jgfbdfd18eaeb04ab59efbb148c63110c6',
            # '开放式净值结构理财1': 'jgafaec1a53040454bbfd59ea097631340',
            # '封闭式净值结构理财1': 'jg42ec84beecfb4c6ca818b9f11a385d91',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
