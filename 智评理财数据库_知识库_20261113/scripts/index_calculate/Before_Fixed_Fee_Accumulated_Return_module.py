"""
创建日期：2024年6月29日
创建人：崔彦达

本模块用于计算固定费前累计收益率
计算方式：
固定费前累计收益率 = 产品累计收益率（复利模式） + 固定累计费率（单利模式）

模块包含函数解读：
1、 Calculate_Combined_Fixed_Fee(db_info)
    计算合并后的固定费率历史情况
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :return: DataFrame, 合并后的固定费率历史情况，列名为['sales_fee', 'custody_fee', 'fixed_management_fee', 'sum_fixed_fee']

2、 Calculate_Before_Fixed_Fee_Accumulated_Return(db_info, accumulated_return: pd.DataFrame)
    计算固定费前累计收益率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param accumulated_return: DataFrame, index是日期序列，和daily_growth一致
                                columns包含了11列结果：
                            ['seven_day_accumulated_return', 'month_accumulated_return',
                             'quarter_accumulated_return', 'half_accumulated_return',
                             'one_year_accumulated_return', 'two_year_accumulated_return',
                             'three_year_accumulated_return', 'this_month_accumulated_return',
                             'this_quarter_accumulated_return', 'this_year_accumulated_return',
                             'establishment_accumulated_return']
    :return: DataFrame, index是日期序列，和daily_growth一致
            columns包含了11列结果：
            ['seven_day_before_fixed_fee_accumulated_return', 'month_before_fixed_fee_accumulated_return',
             'quarter_before_fixed_fee_accumulated_return', 'half_before_fixed_fee_accumulated_return',
             'one_year_before_fixed_fee_accumulated_return', 'two_year_before_fixed_fee_accumulated_return',
             'three_year_before_fixed_fee_accumulated_return', 'this_month_before_fixed_fee_accumulated_return',
             'this_quarter_before_fixed_fee_accumulated_return', 'this_year_before_fixed_fee_accumulated_return',
             'establishment_before_fixed_fee_accumulated_return']

3、 Main_Mode(product_ids, savefile, savename)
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


def Calculate_Combined_Fixed_Fee(db_info: DataBase_Info_module.DataBaseInfo) -> pd.DataFrame:
    """
    计算合并后的固定费率历史情况
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :return: DataFrame, 合并后的固定费率历史情况，列名为['sales_fee', 'custody_fee', 'fixed_management_fee', 'sum_fixed_fee']
    """
    # 初始化列名列表
    columns_list = ['sales_fee', 'custody_fee', 'fixed_management_fee', 'sum_fixed_fee']
    """
    第一步，获取基本信息
    """
    # 获取产品类型，一般理财还是简易理财
    pro_types = db_info.Get_Product_Types()
    # 获取产品的说明书固定费率
    instruction_fixed_fee = db_info.Get_Instruction_Fixed_Fee()
    # 获取产品的历史固定费率
    history_fixed_fee = db_info.Get_History_Fixed_Fee()
    try:
        # 尝试替换其中的None值，避免无法发现问题
        instruction_fixed_fee = instruction_fixed_fee.replace({None: np.nan})
    except:
        # 如果替换失败
        pass
    try:
        # 尝试替换其中的None值，避免无法发现问题
        history_fixed_fee = history_fixed_fee.replace({None: np.nan})
    except:
        # 如果替换失败
        pass
    # 判断是否为空数据
    instruction_fixed_fee_empty = instruction_fixed_fee is None or instruction_fixed_fee.empty or instruction_fixed_fee.isnull().all().all()
    history_fixed_fee_empty = history_fixed_fee is None or history_fixed_fee.empty or history_fixed_fee.isnull().all().all()
    # 若两者都为空，则报错
    if instruction_fixed_fee_empty and history_fixed_fee_empty:
        return mydb_module.Return_Empty_Result(columns_list=columns_list)
    """
    第二步，补充数据
    """
    # 如果没有历史费率，但是有说明书费率，那么使用开始日期进行补充
    if history_fixed_fee_empty and not instruction_fixed_fee_empty:
        # 补充历史费率需要用到产品登记编码维度的开始日期，
        # 如果该日期为空，说明底层数据缺失，需要明确报错，便于数据组补数
        if pd.isnull(db_info.product_start_date):
            raise ValueError('错误内容：产品登记编码维度的开始日期为空，属于底层数据缺失！\n'
                             '缺少数据字段：lh_dc_wealth_product_schedule.actual_start_date'
                             '（产品登记编码维度的开始日期，product_start_date）\n'
                             '报错位置：请检查Before_Fixed_Fee_Accumulated_Return_module.py中'
                             'Calculate_Combined_Fixed_Fee函数！\n'
                             '问题产品：{}'.format(db_info.product_id))
        # 将对应的结果填充到历史费率中
        history_fixed_fee = pd.DataFrame(
            index=[db_info.product_start_date],
            data={'sales_fee': [instruction_fixed_fee['sales_fee'].values[0]],
                  'custody_fee': [instruction_fixed_fee['custody_fee'].values[0]],
                  'fixed_management_fee': [instruction_fixed_fee['fixed_management_fee'].values[0]], })
    # 如果是一般理财
    if pro_types == '一般理财':
        # 那么对所有历史费率的空值填充为0
        history_fixed_fee = history_fixed_fee.fillna(0)
    # 如果是简易理财
    elif pro_types == '简易理财':
        # 那么不做处理
        pass
    # 其他情况，报错
    else:
        raise ValueError('错误内容：出现了非一般理财和简易理财的产品类型，具体类型为{}！\n'
                         '报错位置：请检查Before_Fixed_Fee_Accumulated_Return.py中Calculate_Combined_Fixed_Fee函数！\n'
                         '问题产品：{}'.format(pro_types, db_info.product_id))
    """
    第三步，计算合并后的固定费率
    """
    # 复制历史费率数据
    sum_fixed_fee = history_fixed_fee.copy()
    # 计算总的固定费率
    sum_fixed_fee['sum_fixed_fee'] = sum_fixed_fee.sum(axis=1)
    # 调整格式
    sum_fixed_fee = sum_fixed_fee.astype('float')
    return sum_fixed_fee


def Calculate_Daily_Sum_Fixed_Fee(db_info: DataBase_Info_module.DataBaseInfo,
                              accumulated_return: pd.DataFrame) -> pd.Series:
    """
    计算每日固定费率求和
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param accumulated_return: DataFrame, index是日期序列，和daily_growth一致
                                columns包含了11列结果：
                            ['seven_day_accumulated_return', 'month_accumulated_return',
                             'quarter_accumulated_return', 'half_accumulated_return',
                             'one_year_accumulated_return', 'two_year_accumulated_return',
                             'three_year_accumulated_return', 'this_month_accumulated_return',
                             'this_quarter_accumulated_return', 'this_year_accumulated_return',
                             'establishment_accumulated_return']
    :return: Series, 每日固定费率求和，index是日期序列，列名是sum_fixed_fee
    """
    # 如果结果为空
    if accumulated_return is None or accumulated_return.empty:
        return mydb_module.Return_Empty_Result(columns_list=['sum_fixed_fee'], Is_Series=True)
    """
    第一步，获取历史固定费率数据，获取总费率
    """
    # 获取合并后的固定费率数据
    sum_fixed_fee = Calculate_Combined_Fixed_Fee(db_info=db_info)
    # 如果总费率为空
    if sum_fixed_fee is None or sum_fixed_fee.empty:
        return mydb_module.Return_Empty_Result(columns_list=['sum_fixed_fee'], Is_Series=True)
    # 选取固定总费率
    sum_fixed_fee = sum_fixed_fee['sum_fixed_fee'].copy()
    """
    第二步，计算累计费率
    """
    # 首先判断日期是否一致
    if sum_fixed_fee.index.min() > accumulated_return.index.min():
        print(YELLOW + '警告内容：合并后的固定费率开始日期应小于等于累计收益率开始日期！累计收益率开始日期为{}, 合并后的固定费率开始日期为{}！\n'
                       '警告位置：请检查Before_Fixed_Fee_Accumulated_Return.py中Calculate_Daily_Fixed_Fee函数！\n'
                       '问题产品：{}'.format(accumulated_return.index.min(), sum_fixed_fee.index.min(),
                                            db_info.product_id) + END)
        return mydb_module.Return_Empty_Result(columns_list=['sum_fixed_fee'], Is_Series=True)
    # 获取日期范围
    date_range = pd.date_range(start=sum_fixed_fee.index.min(), end=accumulated_return.index.max(), freq='D')
    # 然后调整index
    sum_fixed_fee = sum_fixed_fee.reindex(date_range)
    # 向后填充
    sum_fixed_fee = sum_fixed_fee.ffill()
    # 这里得到每日收益率
    daily_sum_fixed_fee = sum_fixed_fee / 365 / 100
    return daily_sum_fixed_fee


def Calculate_Before_Fixed_Fee_Accumulated_Return(db_info: DataBase_Info_module.DataBaseInfo,
                                                  accumulated_return: pd.DataFrame,
                                                  daily_sum_fixed_fee: pd.Series) -> pd.DataFrame:
    """
    计算固定费前累计收益率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param accumulated_return: DataFrame, index是日期序列，和daily_growth一致
                                columns包含了11列结果：
                            ['seven_day_accumulated_return', 'month_accumulated_return',
                             'quarter_accumulated_return', 'half_accumulated_return',
                             'one_year_accumulated_return', 'two_year_accumulated_return',
                             'three_year_accumulated_return', 'this_month_accumulated_return',
                             'this_quarter_accumulated_return', 'this_year_accumulated_return',
                             'establishment_accumulated_return']
    :param daily_sum_fixed_fee: Series, 每日固定费率，index是日期序列，列名是sum_fixed_fee
    :return: DataFrame, index是日期序列，和daily_growth一致
            columns包含了11列结果：
            ['seven_day_before_fixed_fee_accumulated_return', 'month_before_fixed_fee_accumulated_return',
             'quarter_before_fixed_fee_accumulated_return', 'half_before_fixed_fee_accumulated_return',
             'one_year_before_fixed_fee_accumulated_return', 'two_year_before_fixed_fee_accumulated_return',
             'three_year_before_fixed_fee_accumulated_return', 'this_month_before_fixed_fee_accumulated_return',
             'this_quarter_before_fixed_fee_accumulated_return', 'this_year_before_fixed_fee_accumulated_return',
             'establishment_before_fixed_fee_accumulated_return']
    """
    # 初始化列名列表
    columns_list = ['seven_day_before_fixed_fee_accumulated_return', 'month_before_fixed_fee_accumulated_return',
                    'quarter_before_fixed_fee_accumulated_return', 'half_before_fixed_fee_accumulated_return',
                    'one_year_before_fixed_fee_accumulated_return', 'two_year_before_fixed_fee_accumulated_return',
                    'three_year_before_fixed_fee_accumulated_return', 'this_month_before_fixed_fee_accumulated_return',
                    'this_quarter_before_fixed_fee_accumulated_return', 'this_year_before_fixed_fee_accumulated_return',
                    'establishment_before_fixed_fee_accumulated_return']
    # 初始化结果
    before_fixed_fee_accumulated_return = mydb_module.Return_Empty_Result(columns_list=columns_list)
    # 如果累计收益率为空，则直接返回空结果
    if accumulated_return is None or accumulated_return.empty:
        return before_fixed_fee_accumulated_return
    # 计算累计费率，使用单利模式
    accumulated_sum_fixed_fee = Accumulated_Return_module.Calculate_Accumulated_Return(daily_growth=daily_sum_fixed_fee, daily_growth_compound=False)
    # 如果累计费率为空
    if accumulated_sum_fixed_fee is None or accumulated_sum_fixed_fee.empty:
        return before_fixed_fee_accumulated_return
    # 如果不为空
    else:
        # 得到相加结果即为两边的最后结果
        before_fixed_fee_accumulated_return = accumulated_return.astype('float') \
                                              + accumulated_sum_fixed_fee.astype('float')
        # 调整列名
        before_fixed_fee_accumulated_return.columns = columns_list
        return before_fixed_fee_accumulated_return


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
        accmulated_net_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Net_Ratio_module.Calculate_Accumulate_Net_Ratio)(
            db_info=db_info, interpolate_net_value=interpolate_net_value)
        # 第五步，计算累计收益率
        use_text = 'accumulated_return'
        accumulated_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Accumulated_Return_module.Calculate_Accumulated_Return)(
            daily_growth=daily_growth, accumulated_net_ratio=accmulated_net_ratio)
        # 第六步，计算每日固定费率
        use_text = 'daily_sum_fixed_fee'
        daily_sum_fixed_fee = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Daily_Sum_Fixed_Fee)(
            db_info=db_info, accumulated_return=accumulated_return)
        # 第七步，计算固定费前累计收益率
        use_text = 'before_fixed_fee_accumulated_return'
        before_fixed_fee_accumulated_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            Calculate_Before_Fixed_Fee_Accumulated_Return)(
            db_info=db_info, accumulated_return=accumulated_return, daily_sum_fixed_fee=daily_sum_fixed_fee)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'daily_growth': daily_growth,
            'accmulated_net_ratio': accmulated_net_ratio,
            'accumulated_return': accumulated_return,
            'daily_sum_fixed_fee': daily_sum_fixed_fee,
            'before_fixed_fee_accumulated_return': before_fixed_fee_accumulated_return,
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
    file_name = '固定费前累计收益率计算错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            # '合并后的固定费率开始日期应大于等于累计收益率开始日期！1':'ddf3495288bd4d3e9b4950950cef6a08',
            # '合并后的固定费率开始日期应大于等于累计收益率开始日期！2':'bde41a83e02f4077942e6f489484628a',
            # '合并后的固定费率开始日期应大于等于累计收益率开始日期！3':'5a74f89be49f46c4b7098540a87f4866',
            # '合并后的固定费率开始日期应大于等于累计收益率开始日期！4':'8b1bf57fa4c946228faf4c8fab1614c0',
            # '合并后的固定费率开始日期应大于等于累计收益率开始日期！5':'087f81a3c4ba43c681a72b800b97bd3b',
            # '合并后的固定费率开始日期应大于等于累计收益率开始日期！6': '0ed0ebe4de03423eb0de230d628ef182',
            # '合并后的固定费率开始日期应大于等于累计收益率开始日期！7': '0f8c320233724338839583d0f0d55e9b',
            # '尝试读取空字符的一般理财1': '02ef02ad4bac4966a3da76e2768ed220',
            # '净值全部为空的一般理财': '002a08376cdc42388163c163e5fbc3ac',
            # '更新较慢并且有异常值': '8c6434ed23fb434ab5d16f81e1d70231',
            # '计算特别慢的一般理财1': 'odd3317e014a4e2690187728ce86e737',
            # 'index没有年份的一般理财': '0c3f825c75e64afea931708f8ca47f87',
            # 'index出现空值的理财1': '94fa72ac3a164fd0a50cadb7eed9ac69',
            # '出现重复index的理财1': '856bd581f97940dc98d5c337048704b4',
            # '出现净值更早的一般理财1': '10f9a34aba76497fa3310d995dca81c7',
            # '现金管理类一般理财1': '0030a5c98fc843839833f59d498aad34',
            # '现金管理类一般理财2': '37a93efb7de247039d99ac553fd056c4',
            # '新增份额的一般理财1': 'adf6603378ea40b3853a99cf54ea8da5',
            # '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            # '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            # '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            # '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            # '净值更新的结构理财1': 'jgfbdfd18eaeb04ab59efbb148c63110c6',
            # '开放式净值结构理财1': 'jgafaec1a53040454bbfd59ea097631340',
            '封闭式净值结构理财1': 'jg42ec84beecfb4c6ca818b9f11a385d91',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
