"""
创建日期：2024年6月9日 14点47分
创建人：崔彦达
本模块是基于之前白植超写的模块net_value_module进行完善
目的是计算每日增长率

原net_value_module模块的相关信息如下：
    #!/user/bin/env/ python
    # -*- coding: utf-8 -*-
    # project: PythonProjects
    # Author：Chardman
    # file： Net_Value_module.py
    # date：2023/7/31 10:48

补充说明
增长率：这里是指从t1到t2，值从v1变为v2，增长率=(v2-v1)/v1=v2/v1-1，
        一般记为某某_growth, 例如daily_growth, 这是每日增长率，也是计算收益率等指标的基础
收益率：这里是指经过年化之后的增长率，一般记为某某_yield或某某_return
        例如，daily_yeild, 这是披露的每日收益率，已经年化之后的结果

模块包含函数解读：
1、 Net_Value_Interpolate_Function(net_value: pd.Series) -> pd.Series
    对累计净值数据进行线性插值，补充相关的缺失结果
    :param net_value: Series, 累计净值数据，index为日期，value为累计净值
    :return: Series, 插值后的净值数据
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

2、 Calculate_Cash_Product_Daily_Growth(revenue_per_10k_share: pd.Series, accumulated_net: pd.Series,
                                        daily_yield: pd.Series) -> pd.Series
    现金管理类产品计算每日收益率
    :param accumulated_net: Series, 累计净值数据，index为日期，value为累计净值
    :param revenue_per_10k_share: Series, 万份收益数据，index为日期，value为万份收益
    :param daily_yield: Series, 披露的每日收益率数据，一般仅有现金管理类产品有
    :return: Series, 每日增长率
            参考数据：
            2022-09-27    0.000017
            2022-09-28    0.000017
            2022-09-29    0.000017
            2022-09-30    0.000017
            2022-10-01    0.000017

3、 Calculate_Cash_Product_Interpolate_Value(accumulated_net: pd.Series, revenue_per_10k_share: pd.Series,
                                             daily_yield: pd.Series, daily_growth: pd.Series) -> pd.Series
    根据每日增长率，计算插值净值
    :param accumulated_net: Series, 累计净值数据，index为日期，value为累计净值
    :param revenue_per_10k_share: Series, 万份收益数据，index为日期，value为万份收益
    :param daily_yield: Series, 披露的每日收益率数据，一般仅有现金管理类产品有
    :param daily_growth: pd.Series, 每日增长率，name是daily_growth
            参考数据：
            2022-09-27    0.000017
            2022-09-28    0.000017
            2022-09-29    0.000017
            2022-09-30    0.000017
            2022-10-01    0.000017
    :return: pd.DataFrame, 插值净值，包含了单位净值和累计净值的插值结果
                        interpolate_net_value  interpolate_accumulated_net_value
            2020-06-30               1.000087                           1.000087
            2020-07-01               1.000149                           1.000149
            2020-07-02               1.000238                           1.000238
            2020-07-03               1.000329                           1.000329
            2020-07-04               1.000419                           1.000419

4、 Calculate_Non_Cash_Product_Interpolate_Value(net_worth: pd.Series, accumulated_net: pd.Series) -> pd.DataFrame
    计算非现金类产品的插值净值
    :param net_worth: pd.Series, 单位净值数据，index为日期，value为单位净值
    :param accumulated_net: pd.Series, 累计净值数据，index为日期，value为累计净值
    :return: pd.DataFrame, 插值净值，包含了单位净值和累计净值的插值结果
                        interpolate_net_value  interpolate_accumulated_net_value
            2020-06-30               1.000087                           1.000087
            2020-07-01               1.000149                           1.000149
            2020-07-02               1.000238                           1.000238
            2020-07-03               1.000329                           1.000329
            2020-07-04               1.000419                           1.000419

5、 Calculate_Non_Cash_Product_Daily_Growth(interpolate_accumulated_net_value: pd.Series) -> pd.Series
    非现金管理类产品用净值计算每日增长率
    :param accumulated_net: Series, 插值后的累计净值数据，index为日期，value为累计净值
    :return: Series, 计算的每日增长率结果
            参考数据
            yield_date
            2022-06-22    0.3400
            2022-07-06    0.2900
            2022-07-20    0.4300
            2022-08-26    0.3000
            2022-08-31    0.3300
            2022-11-28    0.0600
            2023-01-18    0.3200
            2023-01-11    0.2900
            2023-03-08    0.2100

6、 Calculate_Interpolate_Net_Value_Daily_Growth(db_info: DataBase_Info_module.DataBaseInfo,
                                                combined_net_value: pd.DataFrame) -> (pd.DataFrame, pd.Series)
    获取产品的插值净值和每日增长率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param combined_net_value: DataFrame, 包含了单位净值、累计净值、分红金额、万份收益、七日年化收益率
                            net_worth  accumulated_net  ...  revenue_per_10k_share  yield_7d
            net_worth_date                              ...
            2020-09-09         1.0000           1.0000  ...                    NaN       NaN
            2020-09-10         1.0001           1.0001  ...                    NaN       NaN
            2020-09-11         1.0001           1.0001  ...                    NaN       NaN
            2020-09-12         1.0002           1.0002  ...                    NaN       NaN
            2020-09-13         1.0003           1.0003  ...                    NaN       NaN
    :return: 插值净值和每日增长率
            pd.DataFrame, 插值净值，包含了单位净值和累计净值的插值结果
                        interpolate_net_value  interpolate_accumulated_net_value
            2020-06-30               1.000087                           1.000087
            2020-07-01               1.000149                           1.000149
            2020-07-02               1.000238                           1.000238
            2020-07-03               1.000329                           1.000329
            2020-07-04               1.000419                           1.000419
            pd.Series, 每日增长率，name是daily_growth
            参考数据：
            2022-09-27    0.000017
            2022-09-28    0.000017
            2022-09-29    0.000017
            2022-09-30    0.000017
            2022-10-01    0.000017

7、 Main_Mode(product_ids, filename)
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
import numba as nb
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


def Net_Value_Interpolate_Function(net_value: pd.Series) -> pd.Series:
    """
    对累计净值数据进行线性插值，补充相关的缺失结果
    :param net_value: Series, 累计净值数据，index为日期，value为累计净值
    :return: Series, 插值后的净值数据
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
    # 删除ljjz=NA的行
    net_value.dropna(inplace=True)
    # 如果历史净值不是空的
    if not net_value.empty:
        # 净值数据的最早日期
        min_date = net_value.index.min()
        # 净值数据的最晚日期
        max_date = net_value.index.max()
        # 从最早日期到最晚日期的连续日期
        continued_date_range = pd.date_range(start=min_date, end=max_date, freq='D')
        # 用reindex()方法对累计净值（ljjz）进行重新索引
        net_value = net_value.reindex(continued_date_range)
        # 用interpolate()方法对累计净值（ljjz）数据进行线性插值，
        # method=linear表示插值方法为线性的，
        # limit_area表示只有当处于2个净值中间的nan才进行补充
        interpolated_net = net_value.interpolate(method='linear', axis=0, limit_area='inside')
        # 按照index进行排序
        interpolated_net.sort_index(ascending=True, inplace=True)
    # 如果历史净值是空值
    else:
        # 设置空的结果
        interpolated_net = pd.Series(dtype='float', name=net_value.name)
    return interpolated_net


def Calculate_Cash_Product_Daily_Growth(revenue_per_10k_share: pd.Series, accumulated_net: pd.Series, daily_yield: pd.Series) -> pd.Series:
    """
    现金管理类产品计算每日收益率
    :param accumulated_net: Series, 累计净值数据，index为日期，value为累计净值
    :param revenue_per_10k_share: Series, 万份收益数据，index为日期，value为万份收益
    :param daily_yield: Series, 披露的每日收益率数据，一般仅有现金管理类产品有
    :return: Series, 每日增长率
            参考数据：
            2022-09-27    0.000017
            2022-09-28    0.000017
            2022-09-29    0.000017
            2022-09-30    0.000017
            2022-10-01    0.000017
    """
    # 如果是现金管理类产品，可能披露的是万份收益、每日收益率或净值
    # 1. 用净值计算的每日增长率
    # 如果净值数据dataframe不是空的
    if accumulated_net is not None and not accumulated_net.empty:
        # 对净值进行线性插值
        interpolated_net = Net_Value_Interpolate_Function(net_value=accumulated_net)
        # 如果线性差值后的结果是空
        if interpolated_net.empty:
            # 设置为空序列
            net_value_growth = pd.Series(dtype='float', name='growth_jz')
        # 如果不为空
        else:
            # 计算净值的每日增长率，结果是一个Series，第1个日期的净值为NA
            net_value_growth = interpolated_net.pct_change()
            # 重命名Series
            net_value_growth = net_value_growth.rename('growth_jz')
            # 删除净值计算的每日增长率数据中的NA
            net_value_growth.dropna(axis=0, inplace=True)
    else:
        net_value_growth = pd.Series(dtype='float', name='growth_jz')

    # 2.用万份收益计算的每日增长率
    # 如果净值数据dataframe不是空的
    if revenue_per_10k_share is not None and not revenue_per_10k_share.empty:
        # 删除wfsy=NA的行
        revenue_per_10k_share.dropna(inplace=True)
        # 每日增长率=万份收益 / 10000
        revenue_10k_growth = revenue_per_10k_share / 10000
        # 重命名
        revenue_10k_growth = revenue_10k_growth.rename('growth_10k')
    else:
        revenue_10k_growth = pd.Series(dtype='float', name='growth_10k')

    # 3. 用每日收益率计算的每日增长率
    # 如果历史每日收益率数据dataframe不是空的
    if daily_yield is not None and not daily_yield.empty:
        # 每日增长率 = 每日收益率 / 100 / 365
        daily_yield_growth = daily_yield / 100 / 365
        # 修改名称
        daily_yield_growth = daily_yield_growth.rename('growth_dy')
    else:
        daily_yield_growth = pd.Series(dtype='float', name='growth_dy')

    # 合并不同方式计算的每日增长率
    growth_data = pd.concat([net_value_growth, revenue_10k_growth, daily_yield_growth], axis=1)
    # 如果合并后的结果为空
    if growth_data is None or growth_data.empty:
        # 直接返回空序列
        return pd.Series(dtype='float', name='daily_growth')
    # 将合并dataframe的index转为日期格式
    growth_data.index = pd.to_datetime(growth_data.index, errors='coerce')
    # 获取index的最小值和最大值
    min_date = growth_data.index.min()
    max_date = growth_data.index.max()
    # 获取对应的日期范围，作为index
    date_range = pd.date_range(start=min_date, end=max_date, freq='D')
    # 用reindex()方法对每日增长率数据进行重新索引
    growth_data = growth_data.reindex(date_range)

    # 5. 确定每日增长率选取
    # 5.1 有万份收益的情况下，优先用万份收益计算
    mask1 = growth_data.loc[:, 'growth_10k'].notnull()
    growth_data.loc[mask1, 'daily_growth'] = growth_data.loc[mask1, 'growth_10k']
    # 5.2 没有万份收益，但是有每日收益率的情况下，优先使用每日收益率计算
    mask2 = growth_data.loc[:, 'growth_dy'].notnull()
    # 如果满足条件的数据不为空
    if not growth_data.loc[~mask1 & mask2, 'growth_dy'].empty:
        growth_data.loc[~mask1 & mask2, 'daily_growth'] = growth_data.loc[~mask1 & mask2, 'growth_dy']
    # 5.3 既没有万分收益，也没有每日收益率的情况下，使用净值计算
    # 如果满足条件的数据不为空
    if not growth_data.loc[~mask1 & ~mask2, 'growth_jz'].empty:
        growth_data.loc[~mask1 & ~mask2, 'daily_growth'] = growth_data.loc[~mask1 & ~mask2, 'growth_jz']

    # 5.4 如果产品存在万份收益或每日收益率数据（非纯净值计算），则净值兜底
    #     的0值很可能是净值期平坦导致的虚假值，清除为NaN。
    #     如果产品仅有净值数据（纯净值计算型现金管理类），则保留净值计算结果。
    if mask1.any() or mask2.any():
        zero_mask = (growth_data['daily_growth'] == 0) & (~mask1) & (~mask2)
        growth_data.loc[zero_mask, 'daily_growth'] = np.nan

    # 6. 结果设置，选取每日增长率数据，得到一个Series
    daily_growth = growth_data.loc[:, 'daily_growth']
    return daily_growth


def Calculate_Cash_Product_Interpolate_Value(db_info:DataBase_Info_module.DataBaseInfo,
                                             net_worth: pd.Series, accumulated_net: pd.Series, revenue_per_10k_share: pd.Series, daily_yield: pd.Series, daily_growth: pd.Series) -> pd.Series:
    """
    根据每日增长率，计算插值净值
    :param db_info: DataBaseInfo, 数据库对象
    :param net_worth: pd.Series, 单位净值数据，index为日期，value为单位净值
    :param accumulated_net: Series, 累计净值数据，index为日期，value为累计净值
    :param revenue_per_10k_share: Series, 万份收益数据，index为日期，value为万份收益
    :param daily_yield: Series, 披露的每日收益率数据，一般仅有现金管理类产品有
    :param daily_growth: pd.Series, 每日增长率，name是daily_growth
            参考数据：
            2022-09-27    0.000017
            2022-09-28    0.000017
            2022-09-29    0.000017
            2022-09-30    0.000017
            2022-10-01    0.000017
    :return: pd.DataFrame, 插值净值，包含了单位净值和累计净值的插值结果
                        interpolate_net_value  interpolate_accumulated_net_value
            2020-06-30               1.000087                           1.000087
            2020-07-01               1.000149                           1.000149
            2020-07-02               1.000238                           1.000238
            2020-07-03               1.000329                           1.000329
            2020-07-04               1.000419                           1.000419
    """
    # 初始化结果列名列表
    columns_list = ['interpolate_net_value', 'interpolate_accumulated_net_value',
                    'disclosed_net_value', 'disclosed_accumulated_net_value']
    # 初始化结果
    interpolated_net_value = pd.DataFrame(columns=columns_list)
    # 如果每日增长率指标为空
    if daily_growth is None or daily_growth.empty or daily_growth.isnull().all():
        # 直接返回空结果
        return interpolated_net_value
    # 如果每日增长率指标不为空
    else:
        """
        计算累计净值的插值结果
        计算方法：累计净值=每日增长率+1的累积乘积，然后添加初始日期为1的结果
        """
        # 因为对于现金管理类产品而言，已经将每日增长率按照日期逐日填充
        # 所以不需要进行额外处理，直接得到累计增长率+1的结果，得到累计净值的结果
        single_interpolated_net_value = (daily_growth.astype('float') + 1).cumprod()
        single_interpolated_net_value.loc[daily_growth.index[daily_growth.isna()]] = np.nan
        # 找到计算的开始日期减一天
        initial_date = daily_growth.index.min() - datetime.timedelta(days=1)
        # 添加到结果中
        single_interpolated_net_value.loc[initial_date] = 1
        # 调整顺序
        single_interpolated_net_value.sort_index(ascending=True, inplace=True)
        # 赋值累计净值的插值结果
        interpolated_net_value['interpolate_accumulated_net_value'] = single_interpolated_net_value
        # 添加两列展示原始披露的净值数据
        interpolated_net_value['disclosed_net_value'] = np.nan
        interpolated_net_value['disclosed_accumulated_net_value'] = np.nan
        # 如果净值数据第一天存在重复（即披露的首日与 initial_date 之间或同日存在两条记录），
        # 则将披露的初始净值前移到 initial_date（min_date - 1），避免与插值结果在首日冲突
        # 此时需要先扩展 index（initial_date 一般已在 index 中），以保证前移后的披露值不丢失
        min_dg_date = daily_growth.index.min()
        if net_worth is not None and not net_worth.empty:
            valid_nw = net_worth.dropna()
            if initial_date in valid_nw.index and min_dg_date in valid_nw.index:
                first_nw_value = valid_nw.loc[min_dg_date]
                if first_nw_value != 1 and first_nw_value != valid_nw.loc[initial_date]:
                    if initial_date not in interpolated_net_value.index:
                        interpolated_net_value.loc[initial_date] = np.nan
        if accumulated_net is not None and not accumulated_net.empty:
            valid_an = accumulated_net.dropna()
            if initial_date in valid_an.index and min_dg_date in valid_an.index:
                first_an_value = valid_an.loc[min_dg_date]
                if first_an_value != 1 and first_an_value != valid_an.loc[initial_date]:
                    if initial_date not in interpolated_net_value.index:
                        interpolated_net_value.loc[initial_date] = np.nan
        # 然后执行常规赋值逻辑（包含首日前移）
        if net_worth is not None and not net_worth.empty:
            valid_nw = net_worth.dropna()
            use_nw = valid_nw.copy()
            if initial_date in use_nw.index and min_dg_date in use_nw.index:
                first_nw_value = valid_nw.loc[min_dg_date]
                if first_nw_value != 1 and first_nw_value != valid_nw.loc[initial_date]:
                    use_nw = use_nw.drop(index=min_dg_date, errors='ignore')
                    use_nw.loc[initial_date] = first_nw_value
            common_nw = use_nw.index.intersection(interpolated_net_value.index)
            interpolated_net_value.loc[common_nw, 'disclosed_net_value'] = use_nw.loc[common_nw]
        if accumulated_net is not None and not accumulated_net.empty:
            valid_an = accumulated_net.dropna()
            use_an = valid_an.copy()
            if initial_date in use_an.index and min_dg_date in use_an.index:
                first_an_value = valid_an.loc[min_dg_date]
                if first_an_value != 1 and first_an_value != valid_an.loc[initial_date]:
                    use_an = use_an.drop(index=min_dg_date, errors='ignore')
                    use_an.loc[initial_date] = first_an_value
            common_an = use_an.index.intersection(interpolated_net_value.index)
            interpolated_net_value.loc[common_an, 'disclosed_accumulated_net_value'] = use_an.loc[common_an]
        # 如果存在原始累计净值披露数据，则覆盖回插值结果中（仅当插值净值为空时）
        if accumulated_net is not None and not accumulated_net.empty:
            valid_accumulated_net = accumulated_net.dropna()
            nan_inter = interpolated_net_value['interpolate_accumulated_net_value'].isna()
            common_idx = valid_accumulated_net.index.intersection(
                interpolated_net_value.loc[nan_inter].index)
            if len(common_idx) > 0:
                interpolated_net_value.loc[common_idx, 'interpolate_accumulated_net_value'] = \
                    valid_accumulated_net.loc[common_idx]
        """
        计算单位净值的插值结果
        计算方法：
        第一步，计算净值部分的插值结果
        第二步，将万份收益对应的日期单位净值设置为与累计净值一致
        第三步，将每日收益率对应的日期单位净值设置为累计净值一致
        第二步和第三步的开始时间，要比对应日期早一天。因为收益率是前一天的净值计算的
        """
        # 设置最全的日期范围
        date_range = pd.date_range(start=initial_date, end=daily_growth.index.max(), freq='D')
        # 初始化日期范围
        use_interpolated_net = pd.Series(index=date_range, dtype='float', name='interpolate_net_value')
        # 设置最初的结果为1
        use_interpolated_net.iloc[0] = 1
        # 如果净值部分结果不为空，并且单位净值结果不为空
        if accumulated_net is not None and not accumulated_net.empty and not accumulated_net.isnull().all():
            # 单位净值不为空
            if net_worth is not None and not net_worth.empty and not net_worth.isnull().all():
                # 得到分红数据
                dividend_amount = accumulated_net - net_worth
                # 然后调整分红数据的日期范围
                dividend_amount = dividend_amount.reindex(interpolated_net_value.index)
                # 将中间的空值向后填充
                dividend_amount = dividend_amount.ffill()
            # 如果单位净值为空
            else:
                # 设置分红金额为0
                dividend_amount = pd.Series(index=interpolated_net_value.index, data=0)
            # 赋值单位净值的插值结果，等于累计净值减去分红数据
            use_interpolated_net = interpolated_net_value['interpolate_accumulated_net_value'] - dividend_amount
        # 如果万份收益部分不为空
        if revenue_per_10k_share is not None and not revenue_per_10k_share.empty and not revenue_per_10k_share.isnull().all():
            # 调整日期范围
            use_index = revenue_per_10k_share.index - datetime.timedelta(days=1)
            # 将这一部分的单位净值设置为1
            use_interpolated_net.loc[use_index] = single_interpolated_net_value.loc[use_index]
        # 如果每日收益率部分为空
        if daily_yield is not None and not daily_yield.empty and not daily_yield.isnull().all():
            # 调整日期范围
            use_index = daily_yield.index - datetime.timedelta(days=1)
            # 将这一部分的单位净值设置为1
            use_interpolated_net.loc[use_index] = single_interpolated_net_value.loc[use_index]
        # 最后将中间空值向后填充
        use_interpolated_net = use_interpolated_net.ffill()
        # 对于每日增长率为空值的日期，单位净值也设为空值，不跳过空值
        use_interpolated_net.loc[daily_growth.index[daily_growth.isna()]] = np.nan
        # 如果存在原始单位净值披露数据，则覆盖回插值结果中
        if net_worth is not None and not net_worth.empty:
            valid_net_worth = net_worth.dropna()
            common_idx = valid_net_worth.index.intersection(use_interpolated_net.index)
            use_interpolated_net.loc[common_idx] = valid_net_worth.loc[common_idx]
        # 赋值单位净值的插值结果
        interpolated_net_value['interpolate_net_value'] = use_interpolated_net
        # 按照日期排序
        interpolated_net_value.sort_index(inplace=True)
        return interpolated_net_value


def Calculate_Non_Cash_Product_Interpolate_Value(net_worth: pd.Series, accumulated_net: pd.Series) -> pd.DataFrame:
    """
    计算非现金类产品的插值净值
    :param net_worth: pd.Series, 单位净值数据，index为日期，value为单位净值
    :param accumulated_net: pd.Series, 累计净值数据，index为日期，value为累计净值
    :return: pd.DataFrame, 插值净值，包含了单位净值和累计净值的插值结果
                        interpolate_net_value  interpolate_accumulated_net_value
            2020-06-30               1.000087                           1.000087
            2020-07-01               1.000149                           1.000149
            2020-07-02               1.000238                           1.000238
            2020-07-03               1.000329                           1.000329
            2020-07-04               1.000419                           1.000419
    """
    # 初始化结果列名列表
    columns_list = ['interpolate_net_value', 'interpolate_accumulated_net_value',
                    'disclosed_net_value', 'disclosed_accumulated_net_value']
    # 初始化结果
    interpolated_net_value = pd.DataFrame(columns=columns_list)
    # 如果单位净值数据为空
    if net_worth is None or net_worth.empty or net_worth.isnull().all():
        # 如果累计净值数据为空
        if accumulated_net is None or accumulated_net.empty or accumulated_net.isnull().all():
            # 直接返回空结果
            return interpolated_net_value
        # 如果累计净值数据不为空
        else:
            # 计算累计净值的插值结果
            interpolated_net_value['interpolate_accumulated_net_value'] = Net_Value_Interpolate_Function(net_value=accumulated_net)
            # 赋值单位净值的插值结果
            interpolated_net_value['interpolate_net_value'] = None
    # 如果单位净值数据不为空
    else:
        # 如果累计净值数据为空
        if accumulated_net is None or accumulated_net.empty or accumulated_net.isnull().all():
            # 计算单位净值的插值结果
            interpolated_net_value['interpolate_net_value'] = Net_Value_Interpolate_Function(net_value=net_worth)
            # 赋值累计净值的插值结果
            interpolated_net_value['interpolate_accumulated_net_value'] = None
        # 如果累计净值数据不为空
        else:
            # 得到分红数据
            dividend_amount = accumulated_net - net_worth
            # 计算累计净值的插值结果
            interpolated_net_value['interpolate_accumulated_net_value'] = Net_Value_Interpolate_Function(net_value=accumulated_net)
            # 然后调整分红数据的日期范围
            dividend_amount = dividend_amount.reindex(interpolated_net_value.index)
            # 将中间的空值向后填充
            dividend_amount = dividend_amount.ffill()
            # 赋值单位净值的插值结果，等于累计净值减去分红数据
            interpolated_net_value['interpolate_net_value'] = \
                interpolated_net_value['interpolate_accumulated_net_value'] - dividend_amount
    # 添加两列展示原始披露的净值数据
    interpolated_net_value['disclosed_net_value'] = np.nan
    interpolated_net_value['disclosed_accumulated_net_value'] = np.nan
    # 如果净值数据第一天存在重复（即披露的首日与首日 - 1 之间或同日存在两条记录），
    # 则将披露的初始净值前移到首日 - 1（min_date - 1），避免与插值结果在首日冲突
    if not interpolated_net_value.empty:
        first_interpolate_date = interpolated_net_value.index.min()
        shift_date = first_interpolate_date - datetime.timedelta(days=1)
        # 仅当披露数据中 shift_date 与首日 first_interpolate_date 同时存在，
        # 且首日披露值不是 1（即首日存在两条记录）时，才把首日的披露值前移到 shift_date
        # 此时需要先扩展 index，才能保证前移后的披露值不丢失
        if net_worth is not None and not net_worth.empty:
            valid_nw = net_worth.dropna()
            if shift_date in valid_nw.index and first_interpolate_date in valid_nw.index:
                first_nw_value = valid_nw.loc[first_interpolate_date]
                if first_nw_value != 1 and first_nw_value != valid_nw.loc[shift_date]:
                    # 提前扩展 index 以包含 shift_date
                    if shift_date not in interpolated_net_value.index:
                        interpolated_net_value.loc[shift_date] = np.nan
        if accumulated_net is not None and not accumulated_net.empty:
            valid_an = accumulated_net.dropna()
            if shift_date in valid_an.index and first_interpolate_date in valid_an.index:
                first_an_value = valid_an.loc[first_interpolate_date]
                if first_an_value != 1 and first_an_value != valid_an.loc[shift_date]:
                    if shift_date not in interpolated_net_value.index:
                        interpolated_net_value.loc[shift_date] = np.nan
        # 然后执行常规赋值逻辑（包含首日前移）
        if net_worth is not None and not net_worth.empty:
            valid_nw = net_worth.dropna()
            use_nw = valid_nw.copy()
            if shift_date in use_nw.index and first_interpolate_date in use_nw.index:
                first_nw_value = valid_nw.loc[first_interpolate_date]
                if first_nw_value != 1 and first_nw_value != valid_nw.loc[shift_date]:
                    use_nw = use_nw.drop(index=first_interpolate_date, errors='ignore')
                    use_nw.loc[shift_date] = first_nw_value
            common_nw = use_nw.index.intersection(interpolated_net_value.index)
            interpolated_net_value.loc[common_nw, 'disclosed_net_value'] = use_nw.loc[common_nw]
        if accumulated_net is not None and not accumulated_net.empty:
            valid_an = accumulated_net.dropna()
            use_an = valid_an.copy()
            if shift_date in use_an.index and first_interpolate_date in use_an.index:
                first_an_value = valid_an.loc[first_interpolate_date]
                if first_an_value != 1 and first_an_value != valid_an.loc[shift_date]:
                    use_an = use_an.drop(index=first_interpolate_date, errors='ignore')
                    use_an.loc[shift_date] = first_an_value
            common_an = use_an.index.intersection(interpolated_net_value.index)
            interpolated_net_value.loc[common_an, 'disclosed_accumulated_net_value'] = use_an.loc[common_an]
    # 按照日期排序
    interpolated_net_value.sort_index(inplace=True)
    return interpolated_net_value


def Calculate_Non_Cash_Product_Daily_Growth(interpolate_accumulated_net_value: pd.Series) -> pd.Series:
    """
    非现金管理类产品用净值计算每日增长率
    :param interpolate_accumulated_net_value: Series, 插值后的累计净值数据，index为日期，value为累计净值
    :return: Series, 计算的每日增长率结果
            参考数据
            yield_date
            2022-06-22    0.3400
            2022-07-06    0.2900
            2022-07-20    0.4300
            2022-08-26    0.3000
            2022-08-31    0.3300
            2022-11-28    0.0600
            2023-01-18    0.3200
            2023-01-11    0.2900
            2023-03-08    0.2100
    """
    # 用净值计算的每日增长率
    if interpolate_accumulated_net_value is not None and not interpolate_accumulated_net_value.empty and not interpolate_accumulated_net_value.isnull().all():
        # 计算净值的每日增长率，结果是一个Series，第1个日期的净值为NA
        daily_growth = interpolate_accumulated_net_value.pct_change()
        # 重命名Series
        daily_growth = daily_growth.rename('daily_growth')
        # 删除净值计算的每日增长率数据中的NA
        daily_growth.dropna(axis=0, inplace=True)
    # 如果没有历史净值
    else:
        # 结果为空Series
        daily_growth = pd.Series(dtype='float', name='daily_growth')
    return daily_growth


def Calculate_Interpolate_Net_Value_Daily_Growth(db_info: DataBase_Info_module.DataBaseInfo,
                                                 combined_net_value: pd.DataFrame) -> (pd.DataFrame, pd.Series):
    """
    获取产品的插值净值和每日增长率
    :param db_info: DataBase_Info_module.DataBaseInfo, 数据库信息类
    :param combined_net_value: DataFrame, 包含了单位净值、累计净值、分红金额、万份收益、七日年化收益率
                            net_worth  accumulated_net  ...  revenue_per_10k_share  yield_7d
            net_worth_date                              ...
            2020-09-09         1.0000           1.0000  ...                    NaN       NaN
            2020-09-10         1.0001           1.0001  ...                    NaN       NaN
            2020-09-11         1.0001           1.0001  ...                    NaN       NaN
            2020-09-12         1.0002           1.0002  ...                    NaN       NaN
            2020-09-13         1.0003           1.0003  ...                    NaN       NaN
    :return: 插值净值和每日增长率
            pd.DataFrame, 插值净值，包含了单位净值和累计净值的插值结果
                        interpolate_net_value  interpolate_accumulated_net_value
            2020-09-09                 1.0000                             1.0000
            2020-09-10                 1.0001                             1.0001
            2020-09-11                 1.0001                             1.0001
            2020-09-12                 1.0002                             1.0002
            2020-09-13                 1.0003                             1.0003
            pd.Series, 每日增长率，name是daily_growth
            参考数据：
            2022-09-27    0.000017
            2022-09-28    0.000017
            2022-09-29    0.000017
            2022-09-30    0.000017
            2022-10-01    0.000017
    """
    # 第一步，设置初始化结果
    # 设置初始化的列名
    interpolate_columns_list = ['interpolate_net_value', 'interpolate_accumulated_net_value']
    daily_growth_columns_list = ['daily_growth']
    # 设置初始化的结果
    interpolate_net_value = mydb_module.Return_Empty_Result(columns_list=interpolate_columns_list, Is_Series=False)
    daily_growth = mydb_module.Return_Empty_Result(columns_list=daily_growth_columns_list, Is_Series=True)
    # 第二步，对数据进行判断，如果录入是空，则返回空数据
    if combined_net_value is None or combined_net_value.empty:
        return interpolate_net_value, daily_growth
    # 如果有数据
    else:
        # 获取单位净值和累计净值
        net_worth = combined_net_value['net_worth'].copy()
        accumulated_net = combined_net_value['accumulated_net'].copy()
        # 第三步，根据投资性质进行逐步判断
        # 如果是现金管理类
        if db_info.investment_type == '现金管理类':
            # 获取每日收益率
            daily_yield = db_info.Get_Daily_Yield()
            # 获取万份收益和累计净值
            revenue_per_10k_share = combined_net_value['revenue_per_10k_share'].copy()
            accumulated_net = combined_net_value['accumulated_net'].copy()
            # 现金管理类，先计算每日增长率
            daily_growth = Calculate_Cash_Product_Daily_Growth(revenue_per_10k_share=revenue_per_10k_share,
                                                               accumulated_net=accumulated_net, daily_yield=daily_yield)
            # 然后计算插值结果
            interpolate_net_value = Calculate_Cash_Product_Interpolate_Value(db_info=db_info, net_worth=net_worth,
                                                                             revenue_per_10k_share=revenue_per_10k_share,
                                                                             accumulated_net=accumulated_net,
                                                                             daily_yield=daily_yield,
                                                                             daily_growth=daily_growth)
        # 如果是非现金管理类
        else:
            # 非现金类产品，先计算插值结果
            interpolate_net_value = Calculate_Non_Cash_Product_Interpolate_Value(net_worth=net_worth,
                                                                                 accumulated_net=accumulated_net)
            # 然后计算每日增长率
            daily_growth = Calculate_Non_Cash_Product_Daily_Growth(
                interpolate_accumulated_net_value=interpolate_net_value['interpolate_accumulated_net_value'])
        return interpolate_net_value, daily_growth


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
    # 错误信息列表, [{'product_id': product_id, '报错位置': 'combined_net_value', '报错内容': str(e)}]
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
        interpolate_net_value, daily_growth = mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=2)(Calculate_Interpolate_Net_Value_Daily_Growth)(
            db_info=db_info, combined_net_value=combined_net_value)
        # 保存结果
        result[name] = {
            'db_info': db_info,
            'combined_net_value': combined_net_value,
            'interpolate_net_value': interpolate_net_value,
            'daily_growth': daily_growth,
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
    file_name = '数据库基本信息错误列表'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            # "unsupported operand type(s) for *: 'decimal.Decimal' and 'float'":'8a9e2221b06b4f04a986ecb7c2107c6f',
            '净值计算': 'f2602fd6680743149fe007119450579b',
            # '测试插值净值新增披露净值': '9f29a63cba784ea09592b44bcfb95acb',
            # '合并后的固定费率开始日期应大于等于累计收益率开始日期！2': 'bde41a83e02f4077942e6f489484628a',
            # "'NoneType' object is not subscriptable": 'ddb37f7377d545839c37052462f9ce07',
            # '现金管理类产品缺少中间的万份收益': '004a9e64dc9c4fdb9a5fcb1f9fee2deb',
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
            # '现金管理类一般理财2': '37a93efb7de247039d99ac553fd056c4',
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
