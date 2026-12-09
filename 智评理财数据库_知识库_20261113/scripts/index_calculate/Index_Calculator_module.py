"""

本模块为指标计算的基类，目的是将所有的指标计算相关内容集中到一个模块中，便于维护和更新。
适用场景：
1、适用于银行理财、公募基金等需要依赖单位净值、累计净值、分红金额、万份收益、每日收益进行计算的产品
2、本模块用于计算相应指标，包括收益、风险和风险调整后收益

"""

"""
导入系统模块
"""
# 导入时间库
import datetime
# 导入输出不同颜色的模块，其中Fore是具体颜色的函数，init是初始化，方便窗口使用
from colorama import Fore, init
import pandas as pd
import numpy as np

"""
设置系统全局变量
"""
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

"""
导入自定义模块
"""
# 导入基础模块
import mydb_module
# 导入数据库类模块
import DataBase_Info_module
# 导入合并净值模块
import Combined_Net_Value_module
# 导入每日增长率模块
import Interpolate_Net_Value_Daily_Growth_module
# 导入业绩比较基准的每日增长率模块
import Daily_Growth_Benchmark_module
# 导入累计净值与单位净值的插值模块
import Accumulated_Net_Ratio_module
# 导入累计收益率模块
import Accumulated_Return_module
# 导入业绩比较基准的累计收益率模块
import Accumulated_Return_Benchmark_module
# 导入业绩比较基准的净值插值模块
import Interpolate_Net_Value_Benchmark_module
# 导入年化单利收益率模块
import Annualized_Simple_Return_module
# 导入业绩比较基准的年化单利收益率
import Annualized_Simple_Return_Benchmark_module
# 导入年化复利收益率模块
import Annualized_Compound_Return_module
# 导入年化复利收益率的基准模块
import Annualized_Compound_Return_Benchmark_module
# 导入最大回撤模块
import Max_Drawdown_module
# 导入业绩比较基准的最大回撤模块
import Max_Drawdown_Benchmark_module
# 导入7日年化收益率计算波动率模块
import Volatility_Seven_Day_Basis_module
# 导入7日年化收益率计算业绩比较基准波动率模块
import Volatility_Benchmark_Seven_Day_Basis_module
# 导入超额收益率的模块
import Excess_Return_module
# 导入7日年化收益率计算下行波动率模块
import Downward_Volatility_Seven_Day_Basis_module
# 导入业绩比较基准的超额收益率的模块
import Excess_Return_Benchmark_module
# 导入7日年化收益率计算业绩比较基准下行波动率模块
import Downward_Volatility_Benchmark_Seven_Day_Basis_module
# 导入7日年化收益率计算偏度模块
import Skewness_Seven_Day_Basis_module
# 导入7日年化收益率计算业绩比较基准偏度模块
import Skewness_Benchmark_Seven_Day_Basis_module
# 导入7日年化收益率计算峰度模块
import Kurtosis_Seven_Day_Basis_module
# 导入7日年化收益率计算业绩比较基准峰度模块
import Kurtosis_Benchmark_Seven_Day_Basis_module
# 导入7日年化收益率计算夏普比率模块
import Sharpe_Seven_Day_Basis_module
# 导入7日年化收益率计算业绩比较基准夏普比率模块
import Sharpe_Benchmark_Seven_Day_Basis_module
# 导入7日年化收益率计算索提诺比率模块
import Sortino_Seven_Day_Basis_module
# 导入7日年化收益率计算业绩比较基准索提诺比率模块
import Sortino_Benchmark_Seven_Day_Basis_module
# 导入7日年化收益率计算卡玛比率模块
import Calmar_Seven_Day_Basis_module
# 导入7日年化收益率计算业绩比较基准卡玛比率模块
import Calmar_Benchmark_Seven_Day_Basis_module
# 导入固定费前累计收益率模块
import Before_Fixed_Fee_Accumulated_Return_module
# 导入固定费前年化单利收益率模块
import Before_Fixed_Fee_Annualized_Simple_Return_module
# 导入固定费前年化复利收益率模块
import Before_Fixed_Fee_Annualized_Compound_Return_module
# 导入beta模块
import Beta_Seven_Day_Basis_module
# 导入业绩比较基准beta模块
import Beta_Benchmark_Seven_Day_Basis_module
# 导入jensen模块
import Jensen_Seven_Day_Basis_module
# 导入业绩比较基准jensen模块
import Jensen_Benchmark_Seven_Day_Basis_module
# 导入跟踪误差模块
import Tracking_Error_Seven_Day_Basis_module
# 导入业绩比较基准跟踪误差模块
import Tracking_Error_Benchmark_Seven_Day_Basis_module
# 导入信息比率模块
import Information_Ratio_Seven_Day_Basis_module
# 导入业绩比较基准信息比率模块
import Information_Ratio_Benchmark_Seven_Day_Basis_module
# 导入兴银理财定制指标表
import Xingyin_Customise_module
# 导入投资周期模块
import Open_Period_Index_module
# 导入投资周期的业绩比较基准模块
import Open_Period_Index_Benchmark_module
# 导入业绩比较基准中枢模块
import Benchmark_Middle_module
# 导入胜率模块
import Overcome_Benchmark_Ratio_module
# 导入破净模块
import Net_Value_Under_One_Ratio_module
# 导入创建数据库模块
import Create_Table_module


class IndexCalculator(DataBase_Info_module.DataBaseInfo):
    """
    指标计算类，继承自DataBaseInfo类，用于计算指标
    """

    def __init__(self, product_id: str = None, show: bool = True) -> None:
        """
        初始化指标计算的类
        :param product_id: str, 产品ID, 默认为None
        :param class_type: str, 产品类型，应该为'wealth'或者'fund', 默认为None
        :param show: bool, 是否显示计算过程，默认True
        """
        # 调用父类的初始化方法
        super().__init__(product_id=product_id, show=show)
        # 初始化其他属性
        self.combined_net_value = None
        self.net_worth = None
        self.accumulated_net = None
        self.dividend_amount = None
        self.revenue_per_10k_share = None
        self.yield_7d = None
        self.interpolate_net_value = None
        self.daily_growth = None
        self.daily_growth_benchmark = None
        self.accumulated_return_benchmark = None
        self.interpolate_net_value_benchmark = None
        self.accumulated_return = None
        self.annualized_simple_return = None
        self.annualized_simple_return_benchmark = None
        self.annualized_compound_return = None
        self.annualized_compound_return_benchmark = None
        self.max_drawdown = None
        self.max_drawdown_benchmark = None
        self.volatility_seven_day_basis = None
        self.volatility_benchmark_seven_day_basis = None
        self.seven_day_annualized_excess_return = None
        self.downward_volatility_seven_day_basis = None
        self.seven_day_annualized_simple_excess_return_benchmark = None
        self.downward_volatility_benchmark_seven_day_basis = None
        self.skewness_seven_day_basis = None
        self.skewness_benchmark_seven_day_basis = None
        self.kurtosis_seven_day_basis = None
        self.kurtosis_benchmark_seven_day_basis = None
        self.annualized_mean_excess_return = None
        self.sharpe_seven_day_basis = None
        self.annualized_simple_mean_excess_return_benchmark = None
        self.sharpe_benchmark_seven_day_basis = None
        self.sortino_seven_day_basis = None
        self.sortino_benchmark_seven_day_basis = None
        self.calmar_seven_day_basis = None
        self.calmar_benchmark_seven_day_basis = None
        self.daily_sum_fixed_fee = None
        self.before_fixed_fee_accumulated_return = None
        self.before_fixed_fee_annualized_simple_return = None
        self.before_fixed_fee_annualized_compound_return = None
        self.beta_seven_day_basis = None
        self.beta_benchmark_seven_day_basis = None
        self.jensen_seven_day_basis = None
        self.jensen_benchmark_seven_day_basis = None
        self.tracking_error_seven_day_basis = None
        self.tracking_error_benchmark_seven_day_basis = None
        self.information_ratio_seven_day_basis = None
        self.information_ratio_benchmark_seven_day_basis = None
        self.nine_month_index = None
        self.open_period_index = None
        self.open_period_index_benchmark = None
        self.seven_day_annualized_simple_return_benchmark_middle = None
        self.volatility_benchmark_middle_seven_day_basis = None
        self.downward_volatility_benchmark_middle_seven_day_basis = None
        self.overcome_benchmark_ratio = None
        self.open_period_overcome_benchmark_ratio = None
        self.net_value_under_one_ratio = None
        self.open_period_net_value_under_one_ratio = None
        self.daily_growth_table = None
        self.interpolate_net_value_table = None
        self.accumulated_return_table = None
        self.annualized_simple_return_table = None
        self.annualized_compound_return_table = None
        self.annualized_daily_return_table = None
        self.max_drawdown_time_table = None
        self.max_drawdown_table = None
        self.volatility_seven_day_basis_table = None
        self.downward_volatility_seven_day_basis_table = None
        self.skewness_seven_day_basis_table1 = None
        self.skewness_seven_day_basis_table2 = None
        self.skewness_seven_day_basis_table3 = None
        self.kurtosis_seven_day_basis_table1 = None
        self.kurtosis_seven_day_basis_table2 = None
        self.kurtosis_seven_day_basis_table3 = None
        self.sharpe_seven_day_basis_table = None
        self.sortino_seven_day_basis_table = None
        self.calmar_seven_day_basis_table1 = None
        self.calmar_seven_day_basis_table2 = None
        self.calmar_seven_day_basis_table3 = None
        self.before_fixed_fee_accumulated_return_table = None
        self.before_fixed_fee_annualized_simple_return_table = None
        self.before_fixed_fee_annualized_compound_return_table = None
        self.seven_day_annualized_simple_excess_return_market = None
        self.excess_return_seven_day_basis_table = None
        self.beta_seven_day_basis_table1 = None
        self.beta_seven_day_basis_table2 = None
        self.beta_seven_day_basis_table3 = None
        self.jensen_seven_day_basis_table1 = None
        self.jensen_seven_day_basis_table2 = None
        self.jensen_seven_day_basis_table3 = None
        self.tracking_error_seven_day_basis_table1 = None
        self.tracking_error_seven_day_basis_table2 = None
        self.tracking_error_seven_day_basis_table3 = None
        self.information_ratio_seven_day_basis_table1 = None
        self.information_ratio_seven_day_basis_table2 = None
        self.information_ratio_seven_day_basis_table3 = None
        self.seven_day_supplement_table = None
        self.this_month_supplement_return_table = None
        self.this_month_supplement_before_fixed_fee_return_table = None
        self.this_month_supplement_risk_table = None
        self.this_month_supplement_risk_adjust_return_table = None
        self.xinyin_customise_index_table = None
        self.open_period_return_table = None
        self.open_period_before_fixed_fee_return_table = None
        self.open_period_risk_table = None
        self.open_period_risk_adjust_return_table = None
        self.open_period_information_ratio_table = None
        self.open_period_max_drawdown_table = None
        self.accumulated_return_table2 = None
        self.annualized_simple_return_table2 = None
        self.annualized_compound_return_table2 = None
        self.before_fixed_fee_accumulated_return_table2 = None
        self.before_fixed_fee_annualized_simple_return_table2 = None
        self.before_fixed_fee_annualized_compound_return_table2 = None
        self.max_drawdown_table2 = None
        self.volatility_seven_day_basis_table2 = None
        self.downward_volatility_seven_day_basis_table2 = None
        self.before_fixed_fee_annualized_daily_return_table = None
        self.overcome_benchmark_ratio_table1 = None
        self.overcome_benchmark_ratio_table2 = None
        self.overcome_benchmark_ratio_table3 = None
        self.open_period_overcome_benchmark_ratio_table = None
        self.net_value_under_one_ratio_table1 = None
        self.net_value_under_one_ratio_table2 = None
        self.net_value_under_one_ratio_table3 = None
        self.open_period_net_value_under_one_ratio_table = None
        self.accumulated_net_ratio = None
        self.max_drawdown_benchmark_middle = None
        self.annualized_simple_mean_excess_return_market = None

    def Calculate_Combined_Net_Value(self) -> pd.DataFrame:
        """
        获取合并净值
        :return: DataFrame, 包含了单位净值、累计净值、分红金额、万份收益、七日年化收益率
                            net_worth  accumulated_net  ...  revenue_per_10k_share  yield_7d
            net_worth_date                              ...
            2020-09-09         1.0000           1.0000  ...                    NaN       NaN
            2020-09-10         1.0001           1.0001  ...                    NaN       NaN
            2020-09-11         1.0001           1.0001  ...                    NaN       NaN
            2020-09-12         1.0002           1.0002  ...                    NaN       NaN
            2020-09-13         1.0003           1.0003  ...                    NaN       NaN
        """
        # 如果还没有读取合并净值
        if 'combined_net_value' not in self.read_dict.keys():
            # 如果没有净值数据
            if not self.has_net_value:
                # 设置合并净值为空
                combined_net_value = None
                # 设置属性
                setattr(self, 'combined_net_value', None)
                setattr(self, 'net_worth', None)
                setattr(self, 'accumulated_net', None)
                setattr(self, 'dividend_amount', None)
                setattr(self, 'revenue_per_10k_share', None)
                setattr(self, 'yield_7d', None)
            # 如果有净值数据
            else:
                # 获取合并净值
                combined_net_value = Combined_Net_Value_module.Get_Combined_Value(db_info=self)
                # 设置属性
                setattr(self, 'combined_net_value', combined_net_value)
                setattr(self, 'net_worth', combined_net_value['net_worth'].dropna())
                setattr(self, 'accumulated_net', combined_net_value['accumulated_net'].dropna())
                setattr(self, 'dividend_amount', combined_net_value['dividend_amount'].dropna())
                setattr(self, 'revenue_per_10k_share', combined_net_value['revenue_per_10k_share'].dropna())
                setattr(self, 'yield_7d', combined_net_value['yield_7d'].dropna())
            # 同时添加多个属性
            self.data_dict['net_worth'] = '单位净值，即每日净值相加，一共{}条数据'.format(
                0 if self.net_worth is None else len(self.net_worth))
            self.data_dict['accumulated_net'] = '累计净值，即单位净值加上累计分红金额，一共{}条数据'.format(
                0 if self.accumulated_net is None else len(self.accumulated_net))
            self.data_dict['dividend_amount'] = '分红金额，即本次分红金额，一共{}条数据'.format(
                0 if self.dividend_amount is None else len(self.dividend_amount))
            self.data_dict['revenue_per_10k_share'] = '万份收益，即每万份资产产生的收益，一共{}条数据'.format(
                0 if self.revenue_per_10k_share is None else len(self.revenue_per_10k_share))
            self.data_dict['yield_7d'] = '七日年化收益率，即现金管理类披露的七日年化收益率，一共{}条数据'.format(
                0 if self.yield_7d is None else len(self.yield_7d))
            # 添加解释
            self.data_dict['combined_net_value'] = '合并净值，即添加了初始净值的净值数据，\n' \
                                                   '\tindex为：net_worth_date：净值日期\n' \
                                                   '\tDataFrame列名为：\n' \
                                                   '\t\tnet_worth：单位净值，\n' \
                                                   '\t\taccumulated_net：累计净值，\n' \
                                                   '\t\tdividend_amount：分红金额，\n' \
                                                   '\t\trevenue_per_10k_share：万份收益，\n' \
                                                   '\t\tyield_7d：7日收益率\n' \
                                                   '\t一共{}条数据'.format(
                0 if combined_net_value is None else len(combined_net_value))
            # 添加确认信息
            self.read_dict.update({'combined_net_value': True, 'net_worth': True, 'accumulated_net': True,
                                   'dividend_amount': True, 'revenue_per_10k_share': True, 'yield_7d': True})
            # 显示计算过程
            if self.show:
                print('已计算：合并净值')
        return self.combined_net_value

    def Calculate_Interpolate_Net_Value_Daily_Growth(self) -> (pd.DataFrame, pd.Series):
        """
        获取插值净值和每日增长率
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
        # 如果插值净值和每日增长率没有读取
        if 'interpolate_net_value' not in self.read_dict.keys() or 'daily_growth' not in self.read_dict.keys():
            # 读取合并净值，如果读取过，直接有属性，如果没有读取过，可以计算并且赋值属性
            combined_net_value = self.Calculate_Combined_Net_Value()
            # 获取每日增长率
            interpolate_net_value, daily_growth = Interpolate_Net_Value_Daily_Growth_module.Calculate_Interpolate_Net_Value_Daily_Growth(
                db_info=self, combined_net_value=combined_net_value)
            # 设置属性
            setattr(self, 'interpolate_net_value', interpolate_net_value)
            setattr(self, 'daily_growth', daily_growth)
            # 添加解释
            self.data_dict['interpolate_net_value'] = '插值净值，即单位净值和累计净值进行插值，一共{}条数据'.format(
                0 if interpolate_net_value is None else len(interpolate_net_value))
            self.data_dict['daily_growth'] = \
                '每日增长率，即单位净值除以前一日单位净值，现金管理类产品还考虑了万份收益和每日增长率，一共{}条数据'.format(
                    0 if daily_growth is None else len(daily_growth))
            # 添加确认信息
            self.read_dict.update({'interpolate_net_value': True, 'daily_growth': True})
            # 显示计算过程
            if self.show:
                print('已计算：插值净值')
                print('已计算：每日增长率')
        return self.interpolate_net_value, self.daily_growth

    def Calculate_Daily_Growth_Benchmark(self) -> pd.DataFrame:
        """
        获取业绩比较基准的每日增长率
        :return: daily_growth_benchmark
            daily_growth_benchmark, DataFrame, index是指数与产品日期重叠的部分，同时受到当天时间影响，包含成立日当天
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
        """
        # 如果业绩比较基准的每日增长率和累计收益率没有读取
        if 'daily_growth_benchmark' not in self.read_dict.keys():
            # 获取业绩比较基准的每日增长率
            daily_growth_benchmark = Daily_Growth_Benchmark_module.Calculate_Daily_Growth_Benchmark(
                db_info=self)
            # 设置属性
            setattr(self, 'daily_growth_benchmark', daily_growth_benchmark)
            # 添加解释
            self.data_dict['daily_growth_benchmark'] = '业绩比较基准的每日增长率，一共{}条数据'.format(
                0 if daily_growth_benchmark is None else len(daily_growth_benchmark))
            # 添加确认信息
            self.read_dict.update({'daily_growth_benchmark': True})
            # 显示计算过程
            if self.show:
                print('已计算：业绩比较基准的每日增长率')
        return self.daily_growth_benchmark

    def Calculate_Accumulated_Net_Ratio(self) -> pd.Series:
        """
        计算累计净值与单位净值的比例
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
        # 如果累计净值与单位净值的比例没有读取
        if 'accumulated_net_ratio' not in self.read_dict.keys():
            # 获取插值净值和每日增长率
            interpolate_net_value, daily_growth = self.Calculate_Interpolate_Net_Value_Daily_Growth()
            # 获取累计净值与单位净值的比例
            accumulated_net_ratio = Accumulated_Net_Ratio_module.Calculate_Accumulate_Net_Ratio(db_info=self,
                                                                                                interpolate_net_value=interpolate_net_value)
            # 设置属性
            setattr(self, 'accumulated_net_ratio', accumulated_net_ratio)
            # 添加解释
            self.data_dict['accumulated_net_ratio'] = '累计净值与单位净值的比例，一共{}条数据'.format(
                0 if accumulated_net_ratio is None else len(accumulated_net_ratio))
            # 添加确认信息
            self.read_dict.update({'accumulated_net_ratio': True})
            # 显示计算过程
            if self.show:
                print('已计算：累计净值与单位净值的比例')
        return self.accumulated_net_ratio

    def Calculate_Accumulated_Return(self) -> pd.DataFrame:
        """
        计算累计收益率
        :return: DataFrame, index是日期序列，和daily_growth一致
            columns包含了11列结果：
            ['seven_day_accumulated_return', 'month_accumulated_return',
             'quarter_accumulated_return', 'half_accumulated_return',
             'one_year_accumulated_return', 'two_year_accumulated_return',
             'three_year_accumulated_return', 'this_month_accumulated_return',
             'this_quarter_accumulated_return', 'this_year_accumulated_return',
             'establishment_accumulated_return']
        """
        # 如果累计收益率没有读取
        if 'accumulated_return' not in self.read_dict.keys():
            # 获取累计净值与单位净值的比例
            self.Calculate_Accumulated_Net_Ratio()
            # 获取累计收益率
            accumulated_return = Accumulated_Return_module.Calculate_Accumulated_Return(
                daily_growth=self.daily_growth, accumulated_net_ratio=self.accumulated_net_ratio,
                investment_type=self.investment_type)
            # 设置属性
            setattr(self, 'accumulated_return', accumulated_return)
            # 添加解释
            self.data_dict['accumulated_return'] = '累计收益率，一共{}条数据'.format(
                0 if accumulated_return is None else len(accumulated_return))
            # 添加确认信息
            self.read_dict.update({'accumulated_return': True})
            # 显示计算过程
            if self.show:
                print('已计算：累计收益率')
        return self.accumulated_return

    def Calculate_Accumulated_Return_Benchmark(self) -> pd.DataFrame:
        """
        计算业绩比较基准的累计收益率
        :return: DataFrame, index是日期序列，和daily_growth一致
            columns包含了11列结果：
            ['seven_day_accumulated_return', 'month_accumulated_return',
             'quarter_accumulated_return', 'half_accumulated_return',
             'one_year_accumulated_return', 'two_year_accumulated_return',
             'three_year_accumulated_return', 'this_month_accumulated_return',
             'this_quarter_accumulated_return', 'this_year_accumulated_return',
             'establishment_accumulated_return']
        """
        # 如果业绩比较基准的累计收益率没有读取
        if 'accumulated_return_benchmark' not in self.read_dict.keys():
            # 获取业绩比较基准的每日增长率
            daily_growth_benchmark = self.Calculate_Daily_Growth_Benchmark()
            # 获取累计收益率
            accumulated_return_benchmark = Accumulated_Return_Benchmark_module.Calculate_Accumulated_Return_Benchmark(
                daily_growth_benchmark=daily_growth_benchmark)
            # 设置属性
            setattr(self, 'accumulated_return_benchmark', accumulated_return_benchmark)
            # 添加解释
            self.data_dict['accumulated_return_benchmark'] = '业绩比较基准累计收益率，一共{}条数据'.format(
                0 if accumulated_return_benchmark is None else len(accumulated_return_benchmark))
            # 添加确认信息
            self.read_dict.update({'accumulated_return_benchmark': True})
            # 显示计算过程
            if self.show:
                print('已计算：业绩比较基准累计收益率')
        return self.accumulated_return_benchmark

    def Calculate_Interpolate_Net_Value_Benchmark(self) -> pd.DataFrame:
        """
        计算业绩比较基准的插值净值
        :return: DataFrame, 业绩比较基准每日净值插值结果
            参考数据：
                        interpolate_net_value_benchmark_lower  interpolate_net_value_benchmark_upper
            2021-03-31                               1.000000                               1.000000
            2021-04-01                               1.000082                               1.000082
            2021-04-02                               1.000164                               1.000164
            2021-04-03                               1.000247                               1.000247
            2021-04-04                               1.000329                               1.000329
        """
        # 如果业绩比较基准的每日净值插值结果没有读取
        if 'interpolate_net_value_benchmark' not in self.read_dict.keys():
            # 获取业绩比较基准的累计收益率
            accumulated_return_benchmark = self.Calculate_Accumulated_Return_Benchmark()
            # 获取业绩比较基准的每日净值插值结果
            interpolate_net_value_benchmark = Interpolate_Net_Value_Benchmark_module.Calculate_Interpolate_Net_Value_Benchmark(
                accumulated_return_benchmark=accumulated_return_benchmark)
            # 设置属性
            setattr(self, 'interpolate_net_value_benchmark', interpolate_net_value_benchmark)
            # 添加解释
            self.data_dict['interpolate_net_value_benchmark'] = '业绩比较基准每日净值插值结果，一共{}条数据'.format(
                0 if interpolate_net_value_benchmark is None else len(interpolate_net_value_benchmark))
            # 添加确认信息
            self.read_dict.update({'interpolate_net_value_benchmark': True})
            # 显示计算过程
            if self.show:
                print('已计算：业绩比较基准每日净值插值结果')
        return self.interpolate_net_value_benchmark

    def Calculate_Annualized_Simple_Return(self) -> pd.DataFrame:
        """
        计算年化单利收益率
        :return: DataFrame, 年化单利收益率，index是日期序列，
            columns包含了11列结果：
            ['seven_day_annualized_simple_return', 'month_annualized_simple_return',
            'quarter_annualized_simple_return', 'half_annualized_simple_return',
            'one_year_annualized_simple_return', 'two_year_annualized_simple_return',
            'three_year_annualized_simple_return',  'this_month_annualized_simple_return',
            'this_quarter_annualized_simple_return', 'this_year_annualized_simple_return',
            'establishment_annualized_simple_return']
        """
        # 如果年化单利收益率没有读取
        if 'annualized_simple_return' not in self.read_dict.keys():
            # 获取累计收益率
            self.Calculate_Accumulated_Return()
            # 获取年化单利收益率
            annualized_simple_return = Annualized_Simple_Return_module.Calculate_Annualized_Simple_Return(
                accumulated_return=self.accumulated_return)
            # 设置属性
            setattr(self, 'annualized_simple_return', annualized_simple_return)
            # 添加解释
            self.data_dict['annualized_simple_return'] = '年化单利收益率，一共{}条数据'.format(
                0 if annualized_simple_return is None else len(annualized_simple_return))
            # 添加确认信息
            self.read_dict.update({'annualized_simple_return': True})
            # 显示计算过程
            if self.show:
                print('已计算：年化单利收益率')
        return self.annualized_simple_return

    def Calculate_Annualized_Simple_Return_Benchmark(self) -> pd.DataFrame:
        """
        计算业绩比较基准的年化单利收益率
        :return: DataFrame, 业绩比较基准的年化单利收益率，index是日期序列，
            columns包含了22列结果：
            ['seven_day_annualized_simple_return_benchmark_lower', 'month_annualized_simple_return_benchmark_lower',
            'quarter_annualized_simple_return_benchmark_lower', 'half_annualized_simple_return_benchmark_lower',
            'one_year_annualized_simple_return_benchmark_lower', 'two_year_annualized_simple_return_benchmark_lower',
            'three_year_annualized_simple_return_benchmark_lower',  'this_month_annualized_simple_return_benchmark_lower',
            'this_quarter_annualized_simple_return_benchmark_lower', 'this_year_annualized_simple_return_benchmark_lower',
            'establishment_annualized_simple_return_benchmark_lower',
            'seven_day_annualized_simple_return_benchmark_upper', 'month_annualized_simple_return_benchmark_upper',
            'quarter_annualized_simple_return_benchmark_upper', 'half_annualized_simple_return_benchmark_upper',
            'one_year_annualized_simple_return_benchmark_upper', 'two_year_annualized_simple_return_benchmark_upper',
            'three_year_annualized_simple_return_benchmark_upper',  'this_month_annualized_simple_return_benchmark_upper',
            'this_quarter_annualized_simple_return_benchmark_upper', 'this_year_annualized_simple_return_benchmark_upper',
            'establishment_annualized_simple_return_benchmark_upper']
        """
        # 如果业绩比较基准的年化单利收益率没有读取
        if 'annualized_simple_return_benchmark' not in self.read_dict.keys():
            # 获取业绩比较基准的累计收益率
            self.Calculate_Accumulated_Return_Benchmark()
            # 获取业绩比较基准的年化单利收益率
            annualized_simple_return_benchmark = Annualized_Simple_Return_Benchmark_module.Calculate_Annualized_Simple_Return_Benchmark(
                db_info=self, accumulated_return_benchmark=self.accumulated_return_benchmark)
            # 设置属性
            setattr(self, 'annualized_simple_return_benchmark', annualized_simple_return_benchmark)
            # 添加解释
            self.data_dict['annualized_simple_return_benchmark'] = \
                '业绩比较基准的年化单利收益率，一共{}条数据'.format(
                    0 if annualized_simple_return_benchmark is None else len(annualized_simple_return_benchmark))
            # 添加确认信息
            self.read_dict.update({'annualized_simple_return_benchmark': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准的年化单利收益率')
        return self.annualized_simple_return_benchmark

    def Calculate_Annualized_Compound_Return(self) -> pd.DataFrame:
        """
        计算年化复利收益率
        :return: DataFrame, 年化复利收益率，index是日期序列，
            columns包含了11列结果：
            ['seven_day_annualized_compound_return', 'month_annualized_compound_return',
            'quarter_annualized_compound_return', 'half_annualized_compound_return',
            'one_year_annualized_compound_return', 'two_year_annualized_compound_return',
            'three_year_annualized_compound_return',  'this_month_annualized_compound_return',
            'this_quarter_annualized_compound_return', 'this_year_annualized_compound_return',
            'establishment_annualized_compound_return']
        """
        # 如果年化复利收益率没有读取
        if 'annualized_compound_return' not in self.read_dict.keys():
            # 获取累计收益率
            self.Calculate_Accumulated_Return()
            # 获取年化复利收益率
            annualized_compound_return = Annualized_Compound_Return_module.Calculate_Annualized_Compound_Return(
                accumulated_return=self.accumulated_return)
            # 设置属性
            setattr(self, 'annualized_compound_return', annualized_compound_return)
            # 添加解释
            self.data_dict['annualized_compound_return'] = '年化复利收益率，一共{}条数据'.format(
                0 if annualized_compound_return is None else len(annualized_compound_return))
            # 添加确认信息
            self.read_dict.update({'annualized_compound_return': True})
            # 显示结果
            if self.show:
                print('已计算：年化复利收益率')
        return self.annualized_compound_return

    def Calculate_Annualized_Compound_Return_Benchmark(self) -> pd.DataFrame:
        """
        计算业绩比较基准的年化复利收益率
        :return: DataFrame, 年化复利收益率，index是日期序列，
            columns包含了22列结果：
            ['seven_day_annualized_compound_return_benchmark_lower', 'month_annualized_compound_return_benchmark_lower',
            'quarter_annualized_compound_return_benchmark_lower', 'half_annualized_compound_return_benchmark_lower',
            'one_year_annualized_compound_return_benchmark_lower', 'two_year_annualized_compound_return_benchmark_lower',
            'three_year_annualized_compound_return_benchmark_lower',  'this_month_annualized_compound_return_benchmark_lower',
            'this_quarter_annualized_compound_return_benchmark_lower', 'this_year_annualized_compound_return_benchmark_lower',
            'establishment_annualized_compound_return_benchmark_lower',
            'seven_day_annualized_compound_return_benchmark_upper', 'month_annualized_compound_return_benchmark_upper',
            'quarter_annualized_compound_return_benchmark_upper', 'half_annualized_compound_return_benchmark_upper',
            'one_year_annualized_compound_return_benchmark_upper', 'two_year_annualized_compound_return_benchmark_upper',
            'three_year_annualized_compound_return_benchmark_upper',  'this_month_annualized_compound_return_benchmark_upper',
            'this_quarter_annualized_compound_return_benchmark_upper', 'this_year_annualized_compound_return_benchmark_upper',
            'establishment_annualized_compound_return_benchmark_upper']
        """
        # 如果业绩比较基准的年化复利收益率没有读取
        if 'annualized_compound_return_benchmark' not in self.read_dict.keys():
            # 获取业绩比较基准的累计收益率
            accumulated_return_benchmark = self.Calculate_Accumulated_Return_Benchmark()
            daily_growth_benchmark = self.Calculate_Daily_Growth_Benchmark()
            # 获取业绩比较基准的年化复利收益率
            annualized_compound_return_benchmark = Annualized_Compound_Return_Benchmark_module.Calculate_Annualized_Compound_Return_Benchmark(
                db_info=self, accumulated_return_benchmark=accumulated_return_benchmark,
                daily_growth_benchmark=daily_growth_benchmark)
            # 设置属性
            setattr(self, 'annualized_compound_return_benchmark', annualized_compound_return_benchmark)
            # 添加解释
            self.data_dict['annualized_compound_return_benchmark'] = \
                '业绩比较基准的年化复利收益率，一共{}条数据'.format(
                    0 if annualized_compound_return_benchmark is None else len(
                        annualized_compound_return_benchmark))
            # 添加确认信息
            self.read_dict.update({'annualized_compound_return_benchmark': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准的年化复利收益率')
        return self.annualized_compound_return_benchmark

    def Calculate_Max_Drawdown(self) -> pd.DataFrame:
        """
        计算最大回撤
        :return: pd.DataFrame, 最大回撤，包含了最大回撤和最大回撤时间，
            最大回撤：DataFrame, index是日期序列，和daily_growth一致
            columns包含了33列结果：
            ['seven_day_max_drawdown', 'seven_day_max_drawdown_start_date', 'seven_day_max_drawdown_end_date',
             'seven_day_max_drawdown_back_date',
             'month_max_drawdown', 'month_max_drawdown_start_date', 'month_max_drawdown_end_date',
             'month_max_drawdown_back_date'
             'quarter_max_drawdown', 'quarter_max_drawdown_start_date', 'quarter_max_drawdown_end_date',
             'quarter_max_drawdown_back_date',
             'half_max_drawdown', 'half_max_drawdown_start_date', 'half_max_drawdown_end_date',
             'half_max_drawdown_back_date',
             'one_year_max_drawdown', 'one_year_max_drawdown_start_date', 'one_year_max_drawdown_end_date',
             'one_year_max_drawdown_back_date',
             'two_year_max_drawdown', 'two_year_max_drawdown_start_date', 'two_year_max_drawdown_end_date',
             'two_year_max_drawdown_back_date',
             'three_year_max_drawdown', 'three_year_max_drawdown_start_date',
             'three_year_max_drawdown_end_date', 'three_year_max_drawdown_back_date',
             'this_month_max_drawdown', 'this_month_max_drawdown_start_date',
             'this_month_max_drawdown_end_date', 'this_month_max_drawdown_back_date',
             'this_quarter_max_drawdown', 'this_quarter_max_drawdown_start_date',
             'this_quarter_max_drawdown_end_date', 'this_quarter_max_drawdown_back_date',
             'this_year_max_drawdown', 'this_year_max_drawdown_start_date', 'this_year_max_drawdown_end_date',
             'this_year_max_drawdown_back_date',
             'establishment_max_drawdown', 'establishment_max_drawdown_start_date',
             'establishment_max_drawdown_end_date', 'establishment_max_drawdown_back_date']
        """
        # 如果最大回撤没有读取
        if 'max_drawdown' not in self.read_dict.keys():
            # 获取合并后的净值
            combined_net_value = self.Calculate_Combined_Net_Value()
            # 获取插值净值和每日增长率
            interpolate_net_value, daily_growth = self.Calculate_Interpolate_Net_Value_Daily_Growth()
            # 获取最大回撤
            max_drawdown = Max_Drawdown_module.Calculate_Max_Drawdown(
                db_info=self, combined_net_value=combined_net_value,
                interpolate_net_value=interpolate_net_value)
            # 设置属性
            setattr(self, 'max_drawdown', max_drawdown)
            # 添加解释
            self.data_dict['max_drawdown'] = '最大回撤，一共{}条数据'.format(
                0 if max_drawdown is None else len(max_drawdown))
            # 添加确认信息
            self.read_dict.update({'max_drawdown': True})
            # 显示结果
            if self.show:
                print('已计算：最大回撤')
        return self.max_drawdown

    def Calculate_Max_Drawdown_Benchmark(self) -> pd.DataFrame:
        """
        计算业绩比较基准最大回撤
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
        # 如果业绩比较基准的最大回撤没有读取
        if 'max_drawdown_benchmark' not in self.read_dict.keys():
            # 获取业绩比较基准的插值净值，也会计算好每日增长率和累计收益率
            self.Calculate_Interpolate_Net_Value_Benchmark()
            # 获取业绩比较基准的最大回撤
            max_drawdown_benchmark = Max_Drawdown_Benchmark_module.Calculate_Max_Drawdown_Benchmark(
                db_info=self, interpolate_value_benchmark=self.interpolate_net_value_benchmark)
            # 设置属性
            setattr(self, 'max_drawdown_benchmark', max_drawdown_benchmark)
            # 添加解释
            self.data_dict['max_drawdown_benchmark'] = '业绩比较基准的最大回撤，一共{}条数据'.format(
                0 if max_drawdown_benchmark is None else len(max_drawdown_benchmark))
            # 添加确认信息
            self.read_dict.update({'max_drawdown_benchmark': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准的最大回撤')
        return self.max_drawdown_benchmark

    def Calculate_Volatility_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算波动率，根据7日年化收益率的结果
        :return: DataFrame, 基于七日年化收益率计算的波动率，index是日期序列，columns包含了11列结果：
            ['seven_day_volatility', 'month_volatility',
             'quarter_volatility', 'half_volatility',
             'one_year_volatility', 'two_year_volatility',
             'three_year_volatility',  'this_month_volatility',
             'this_quarter_volatility', 'this_year_volatility',
             'establishment_volatility']
        """
        # 如果波动率没有读取
        if 'volatility_seven_day_basis' not in self.read_dict.keys():
            # 获取年化单利收益率
            annualized_simple_return = self.Calculate_Annualized_Simple_Return()
            # 获取年化复利收益率
            annualized_compound_return = self.Calculate_Annualized_Compound_Return()
            # 计算波动率
            volatility_seven_day_basis = Volatility_Seven_Day_Basis_module.Calculate_Volatility_Seven_Day_Basis(
                db_info=self, annualized_simple_return=annualized_simple_return,
                annualized_compound_return=annualized_compound_return)
            # 设置属性
            setattr(self, 'volatility_seven_day_basis', volatility_seven_day_basis)
            # 添加解释
            self.data_dict['volatility_seven_day_basis'] = '基于七日年化收益率计算的波动率，一共{}条数据'.format(
                0 if volatility_seven_day_basis is None else len(volatility_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'volatility_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：基于七日年化收益率计算的波动率')
        return self.volatility_seven_day_basis

    def Calculate_Volatility_Benchmark_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算业绩比较基准的波动率，根据7日年化收益率的结果
        :return: DataFrame, 基于七日年化收益率计算的波动率，index是日期序列，columns包含了22列结果：
            ['seven_day_volatility_benchmark_lower', 'month_volatility_benchmark_lower',
             'quarter_volatility_benchmark_lower', 'half_volatility_benchmark_lower',
             'one_year_volatility_benchmark_lower', 'two_year_volatility_benchmark_lower',
             'three_year_volatility_benchmark_lower',  'this_month_volatility_benchmark_lower',
             'this_quarter_volatility_benchmark_lower', 'this_year_volatility_benchmark_lower',
             'establishment_volatility_benchmark_lower',
             'seven_day_volatility_benchmark_upper', 'month_volatility_benchmark_upper',
             'quarter_volatility_benchmark_upper', 'half_volatility_benchmark_upper',
             'one_year_volatility_benchmark_upper', 'two_year_volatility_benchmark_upper',
             'three_year_volatility_benchmark_upper',  'this_month_volatility_benchmark_upper',
             'this_quarter_volatility_benchmark_upper', 'this_year_volatility_benchmark_upper',
             'establishment_volatility_benchmark_upper']
        """
        # 如果业绩比较基准的波动率没有读取
        if 'volatility_benchmark_seven_day_basis' not in self.read_dict.keys():
            # 获取业绩比较基准的年化单利收益率
            annualized_simple_return_benchmark = self.Calculate_Annualized_Simple_Return_Benchmark()
            # 计算业绩比较基准的波动率
            volatility_benchmark_seven_day_basis = Volatility_Benchmark_Seven_Day_Basis_module.Calculate_Volatility_Benchmark_Seven_Day_Basis(
                db_info=self, annualized_simple_return_benchmark=annualized_simple_return_benchmark)
            # 设置属性
            setattr(self, 'volatility_benchmark_seven_day_basis', volatility_benchmark_seven_day_basis)
            # 添加解释
            self.data_dict[
                'volatility_benchmark_seven_day_basis'] = '基于七日年化收益率计算的业绩比较基准的波动率，一共{}条数据'.format(
                0 if volatility_benchmark_seven_day_basis is None else len(volatility_benchmark_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'volatility_benchmark_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：基于七日年化收益率计算的业绩比较基准的波动率')
        return self.volatility_benchmark_seven_day_basis

    def Calculate_Seven_Day_Annualized_Excess_Return(self) -> pd.Series:
        """
        计算7日年化收益率的超额收益率
        :return: Series, 列名为seven_day_annualized_excess_return
        """
        # 如果7日年化收益率的超额收益率没有读取
        if 'seven_day_annualized_excess_return' not in self.read_dict.keys():
            # 获取年化单利收益率
            annualized_simple_return = self.Calculate_Annualized_Simple_Return()
            # 获取年化复利收益率
            annualized_compound_return = self.Calculate_Annualized_Compound_Return()
            # 计算7日年化收益率的超额收益率
            seven_day_annualized_excess_return = Excess_Return_module.Calculate_Excess_Return_Seven_Day_basis(
                db_info=self, annualized_simple_return=annualized_simple_return,
                annualized_compound_return=annualized_compound_return)
            # 设置属性
            setattr(self, 'seven_day_annualized_excess_return', seven_day_annualized_excess_return)
            # 添加解释
            self.data_dict['seven_day_annualized_excess_return'] = '7日年化收益率的超额收益率，一共{}条数据'.format(
                0 if seven_day_annualized_excess_return is None else len(seven_day_annualized_excess_return))
            # 添加确认信息
            self.read_dict.update({'seven_day_annualized_excess_return': True})
            # 显示结果
            if self.show:
                print('已计算：7日年化收益率的超额收益率')
        return self.seven_day_annualized_excess_return

    def Calculate_Downward_Volatility_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算下行波动率
        :return: ['seven_day_downward_volatility', 'month_downward_volatility',
                  'quarter_downward_volatility', 'half_downward_volatility',
                  'one_year_downward_volatility', 'two_year_downward_volatility',
                  'three_year_downward_volatility',  'this_month_downward_volatility',
                  'this_quarter_downward_volatility', 'this_year_downward_volatility',
                  'establishment_downward_volatility']
        """
        # 如果下行波动率没有读取
        if 'downward_volatility_seven_day_basis' not in self.read_dict.keys():
            # 获取7日年化收益率的超额收益率
            seven_day_annualized_excess_return = self.Calculate_Seven_Day_Annualized_Excess_Return()
            # 计算下行波动率
            downward_volatility_seven_day_basis = Downward_Volatility_Seven_Day_Basis_module.Calculate_Downward_Volatility_Seven_Day_Basis(
                db_info=self, seven_day_annualized_excess_return=seven_day_annualized_excess_return)
            # 设置属性
            setattr(self, 'downward_volatility_seven_day_basis', downward_volatility_seven_day_basis)
            # 添加解释
            self.data_dict['downward_volatility_seven_day_basis'] = '下行波动率，一共{}条数据'.format(
                0 if downward_volatility_seven_day_basis is None else len(downward_volatility_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'downward_volatility_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：下行波动率')
        return self.downward_volatility_seven_day_basis

    def Calculate_Seven_Day_Annualized_Simple_Excess_Return_Benchmark(self) -> pd.Series:
        """
        计算业绩比较基准的7日年化收益率的超额收益率
        :return: Series, 列名为seven_day_annualized_simple_excess_return_benchmark
        """
        # 如果业绩比较基准的7日年化收益率的超额收益率没有读取
        if 'seven_day_annualized_simple_excess_return_benchmark' not in self.read_dict.keys():
            # 获取业绩比较基准的年化单利收益率
            annualized_simple_return_benchmark = self.Calculate_Annualized_Simple_Return_Benchmark()
            # 计算业绩比较基准的7日年化收益率的超额收益率
            seven_day_annualized_simple_excess_return_benchmark = Excess_Return_Benchmark_module.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Benchmark(
                db_info=self, annualized_simple_return_benchmark=annualized_simple_return_benchmark)
            # 设置属性
            setattr(self, 'seven_day_annualized_simple_excess_return_benchmark',
                    seven_day_annualized_simple_excess_return_benchmark)
            # 添加解释
            self.data_dict[
                'seven_day_annualized_simple_excess_return_benchmark'] = '业绩比较基准的7日年化收益率的超额收益率，一共{}条数据'.format(
                0 if seven_day_annualized_simple_excess_return_benchmark is None else len(
                    seven_day_annualized_simple_excess_return_benchmark))
            # 添加确认信息
            self.read_dict.update({'seven_day_annualized_simple_excess_return_benchmark': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准的7日年化收益率的超额收益率')
        return self.seven_day_annualized_simple_excess_return_benchmark

    def Calculate_Downward_Volatility_Benchmark_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算业绩比较基准的下行波动率
        :return: ['seven_day_downward_volatility_benchmark_lower', 'month_downward_volatility_benchmark_lower',
                  'quarter_downward_volatility_benchmark_lower', 'half_downward_volatility_benchmark_lower',
                  'one_year_downward_volatility_benchmark_lower', 'two_year_downward_volatility_benchmark_lower',
                  'three_year_downward_volatility_benchmark_lower',  'this_month_downward_volatility_benchmark_lower',
                  'this_quarter_downward_volatility_benchmark_lower', 'this_year_downward_volatility_benchmark_lower',
                  'establishment_downward_volatility_benchmark_lower',
                  'seven_day_downward_volatility_benchmark_upper', 'month_downward_volatility_benchmark_upper',
                  'quarter_downward_volatility_benchmark_upper', 'half_downward_volatility_benchmark_upper',
                  'one_year_downward_volatility_benchmark_upper', 'two_year_downward_volatility_benchmark_upper',
                  'three_year_downward_volatility_benchmark_upper',  'this_month_downward_volatility_benchmark_upper',
                  'this_quarter_downward_volatility_benchmark_upper', 'this_year_downward_volatility_benchmark_upper',
                  'establishment_downward_volatility_benchmark_upper']
        """
        # 如果业绩比较基准的下行波动率没有读取
        if 'downward_volatility_benchmark_seven_day_basis' not in self.read_dict.keys():
            # 获取业绩比较基准的7日年化收益率的超额收益率
            seven_day_annualized_simple_excess_return_benchmark = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Benchmark()
            # 计算业绩比较基准的下行波动率
            downward_volatility_benchmark_seven_day_basis = Downward_Volatility_Benchmark_Seven_Day_Basis_module.Calculate_Downward_Volatility_Benchmark_Seven_Day_Basis(
                db_info=self,
                seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark)
            # 设置属性
            setattr(self, 'downward_volatility_benchmark_seven_day_basis',
                    downward_volatility_benchmark_seven_day_basis)
            # 添加解释
            self.data_dict[
                'downward_volatility_benchmark_seven_day_basis'] = '业绩比较基准的下行波动率，一共{}条数据'.format(
                0 if downward_volatility_benchmark_seven_day_basis is None else len(
                    downward_volatility_benchmark_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'downward_volatility_benchmark_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准的下行波动率')
        return self.downward_volatility_benchmark_seven_day_basis

    def Calculate_Skewness_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算基于七日年化收益率计算的偏度
        :return: DataFrame, 基于七日年化收益率计算的偏度，index是日期序列，columns包含了11列结果：
                ['seven_day_skewness', 'month_skewness',
                 'quarter_skewness', 'half_skewness',
                 'one_year_skewness', 'two_year_skewness',
                 'three_year_skewness',  'this_month_skewness',
                 'this_quarter_skewness', 'this_year_skewness',
                 'establishment_skewness']
        """
        # 如果基于七日年化收益率计算的偏度没有读取
        if 'skewness_seven_day_basis' not in self.read_dict.keys():
            # 获取年化单利收益率
            annualized_simple_return = self.Calculate_Annualized_Simple_Return()
            # 获取年化复利收益率
            annualized_compound_return = self.Calculate_Annualized_Compound_Return()
            # 计算基于七日年化收益率计算的偏度
            skewness_seven_day_basis = Skewness_Seven_Day_Basis_module.Calculate_Skewness_Seven_Day_Basis(
                db_info=self, annualized_simple_return=annualized_simple_return,
                annualized_compound_return=annualized_compound_return)
            # 设置属性
            setattr(self, 'skewness_seven_day_basis', skewness_seven_day_basis)
            # 添加解释
            self.data_dict['skewness_seven_day_basis'] = '基于七日年化收益率计算的偏度，一共{}条数据'.format(
                0 if skewness_seven_day_basis is None else len(skewness_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'skewness_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：基于七日年化收益率计算的偏度')
        return self.skewness_seven_day_basis

    def Calculate_Skewness_Benchmark_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算业绩比较基准的偏度
        :return: DataFrame, 基于七日年化收益率计算的偏度，index是日期序列，columns包含了22列结果：
            ['seven_day_skewness_benchmark_lower', 'month_skewness_benchmark_lower',
             'quarter_skewness_benchmark_lower', 'half_skewness_benchmark_lower',
             'one_year_skewness_benchmark_lower', 'two_year_skewness_benchmark_lower',
             'three_year_skewness_benchmark_lower',  'this_month_skewness_benchmark_lower',
             'this_quarter_skewness_benchmark_lower', 'this_year_skewness_benchmark_lower',
             'establishment_skewness_benchmark_lower',
             'seven_day_skewness_benchmark_upper', 'month_skewness_benchmark_upper',
             'quarter_skewness_benchmark_upper', 'half_skewness_benchmark_upper',
             'one_year_skewness_benchmark_upper', 'two_year_skewness_benchmark_upper',
             'three_year_skewness_benchmark_upper',  'this_month_skewness_benchmark_upper',
             'this_quarter_skewness_benchmark_upper', 'this_year_skewness_benchmark_upper',
             'establishment_skewness_benchmark_upper']
        """
        # 如果业绩比较基准的偏度没有读取
        if 'skewness_benchmark_seven_day_basis' not in self.read_dict.keys():
            # 获取业绩比较基准的7日年化收益率的超额收益率
            annualized_simple_return_benchmark = self.Calculate_Annualized_Simple_Return_Benchmark()
            # 计算业绩比较基准的偏度
            skewness_benchmark_seven_day_basis = Skewness_Benchmark_Seven_Day_Basis_module.Calculate_Skewness_Benchmark_Seven_Day_Basis(
                db_info=self, annualized_simple_return_benchmark=annualized_simple_return_benchmark)
            # 设置属性
            setattr(self, 'skewness_benchmark_seven_day_basis', skewness_benchmark_seven_day_basis)
            # 添加解释
            self.data_dict['skewness_benchmark_seven_day_basis'] = '业绩比较基准的偏度，一共{}条数据'.format(
                0 if skewness_benchmark_seven_day_basis is None else len(skewness_benchmark_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'skewness_benchmark_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准的偏度')
        return self.skewness_benchmark_seven_day_basis

    def Calculate_Kurtosis_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算峰度数据
        :return: DataFrame, 基于七日年化收益率计算的峰度，index是日期序列，columns包含了11列结果：
            ['seven_day_kurtosis', 'month_kurtosis',
             'quarter_kurtosis', 'half_kurtosis',
             'one_year_kurtosis', 'two_year_kurtosis',
             'three_year_kurtosis',  'this_month_kurtosis',
             'this_quarter_kurtosis', 'this_year_kurtosis',
             'establishment_kurtosis']
        """
        # 如果基于七日年化收益率计算的峰度没有读取
        if 'kurtosis_seven_day_basis' not in self.read_dict.keys():
            # 获取年化单利收益率
            annualized_simple_return = self.Calculate_Annualized_Simple_Return()
            # 获取年化复利收益率
            annualized_compound_return = self.Calculate_Annualized_Compound_Return()
            # 计算基于七日年化收益率计算的峰度
            kurtosis_seven_day_basis = Kurtosis_Seven_Day_Basis_module.Calculate_Kurtosis_Seven_Day_Basis(
                db_info=self, annualized_simple_return=annualized_simple_return,
                annualized_compound_return=annualized_compound_return)
            # 设置属性
            setattr(self, 'kurtosis_seven_day_basis', kurtosis_seven_day_basis)
            # 添加解释
            self.data_dict['kurtosis_seven_day_basis'] = '基于七日年化收益率计算的峰度，一共{}条数据'.format(
                0 if kurtosis_seven_day_basis is None else len(kurtosis_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'kurtosis_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：基于七日年化收益率计算的峰度')
        return self.kurtosis_seven_day_basis

    def Calculate_Kurtosis_Benchmark_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算业绩比较基准的峰度
        :return: DataFrame, 基于七日年化收益率计算的峰度，index是日期序列，columns包含了22列结果：
            ['seven_day_kurtosis_benchmark_lower', 'month_kurtosis_benchmark_lower',
             'quarter_kurtosis_benchmark_lower', 'half_kurtosis_benchmark_lower',
             'one_year_kurtosis_benchmark_lower', 'two_year_kurtosis_benchmark_lower',
             'three_year_kurtosis_benchmark_lower',  'this_month_kurtosis_benchmark_lower',
             'this_quarter_kurtosis_benchmark_lower', 'this_year_kurtosis_benchmark_lower',
             'establishment_kurtosis_benchmark_lower',
             'seven_day_kurtosis_benchmark_upper', 'month_kurtosis_benchmark_upper',
             'quarter_kurtosis_benchmark_upper', 'half_kurtosis_benchmark_upper',
             'one_year_kurtosis_benchmark_upper', 'two_year_kurtosis_benchmark_upper',
             'three_year_kurtosis_benchmark_upper',  'this_month_kurtosis_benchmark_upper',
             'this_quarter_kurtosis_benchmark_upper', 'this_year_kurtosis_benchmark_upper',
             'establishment_kurtosis_benchmark_upper']
        """
        # 如果业绩比较基准的峰度没有读取
        if 'kurtosis_benchmark_seven_day_basis' not in self.read_dict.keys():
            # 获取业绩比较基准的7日年化收益率的超额收益率
            annualized_simple_return_benchmark = self.Calculate_Annualized_Simple_Return_Benchmark()
            # 计算业绩比较基准的峰度
            kurtosis_benchmark_seven_day_basis = Kurtosis_Benchmark_Seven_Day_Basis_module.Calculate_Kurtosis_Benchmark_Seven_Day_Basis(
                db_info=self, annualized_simple_return_benchmark=annualized_simple_return_benchmark)
            # 设置属性
            setattr(self, 'kurtosis_benchmark_seven_day_basis', kurtosis_benchmark_seven_day_basis)
            # 添加解释
            self.data_dict['kurtosis_benchmark_seven_day_basis'] = '业绩比较基准的峰度，一共{}条数据'.format(
                0 if kurtosis_benchmark_seven_day_basis is None else len(kurtosis_benchmark_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'kurtosis_benchmark_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准的峰度')
        return self.kurtosis_benchmark_seven_day_basis

    def Calculate_Annualized_Mean_Excess_Return(self) -> pd.DataFrame:
        """
        计算7日年化平均超额收益率
        :return: DataFrame, 基于七日年化收益率计算的超额收益率均值，index是日期序列，columns包含了11列结果：
                ['seven_day_mean_annualized_return', 'month_mean_annualized_return',
                 'quarter_mean_annualized_return', 'half_mean_annualized_return',
                 'one_year_mean_annualized_return', 'two_year_mean_annualized_return',
                 'three_year_mean_annualized_return',  'this_month_mean_annualized_return',
                 'this_quarter_mean_annualized_return', 'this_year_mean_annualized_return',
                 'establishment_mean_annualized_return']
        """
        # 如果7日年化平均超额收益率没有读取
        if 'annualized_mean_excess_return' not in self.read_dict.keys():
            # 计算7日年化超额收益率
            seven_day_annualized_excess_return = self.Calculate_Seven_Day_Annualized_Excess_Return()
            # 计算7日年化平均超额收益率在不同时间周期上的平均值
            annualized_mean_excess_return = Excess_Return_module.Calculate_Annualized_Mean_Excess_Return(
                db_info=self, seven_day_annualized_excess_return=seven_day_annualized_excess_return)
            # 设置属性
            setattr(self, 'annualized_mean_excess_return', annualized_mean_excess_return)
            # 添加解释
            self.data_dict['annualized_mean_excess_return'] = '7日年化平均超额收益率，一共{}条数据'.format(
                0 if annualized_mean_excess_return is None else len(annualized_mean_excess_return))
            # 添加确认信息
            self.read_dict.update({'annualized_mean_excess_return': True})
            # 显示结果
            if self.show:
                print('已计算：7日年化平均超额收益率')
        return self.annualized_mean_excess_return

    def Calculate_Sharpe_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算夏普比率数据
        :return: DataFrame, 基于七日年化收益率计算的夏普比率，index是日期序列，columns包含了11列结果：
            ['seven_day_sharpe', 'month_sharpe',
             'quarter_sharpe', 'half_sharpe',
             'one_year_sharpe', 'two_year_sharpe',
             'three_year_sharpe',  'this_month_sharpe',
             'this_quarter_sharpe', 'this_year_sharpe',
             'establishment_sharpe']
        """
        # 如果基于七日年化收益率计算的夏普比率没有读取
        if 'sharpe_seven_day_basis' not in self.read_dict.keys():
            # 获取统计周期的7日年化超额收益率的均值
            annualized_mean_excess_return = self.Calculate_Annualized_Mean_Excess_Return()
            # 获取7日年化收益率的波动率
            volatility_seven_day_basis = self.Calculate_Volatility_Seven_Day_Basis()
            # 计算基于七日年化收益率计算的夏普比率
            sharpe_seven_day_basis = Sharpe_Seven_Day_Basis_module.Calculate_Sharpe_Seven_Day_Basis(
                annualized_mean_excess_return=annualized_mean_excess_return,
                volatility_seven_day_basis=volatility_seven_day_basis)
            # 设置属性
            setattr(self, 'sharpe_seven_day_basis', sharpe_seven_day_basis)
            # 添加解释
            self.data_dict['sharpe_seven_day_basis'] = '基于七日年化收益率计算的夏普比率，一共{}条数据'.format(
                0 if sharpe_seven_day_basis is None else len(sharpe_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'sharpe_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：基于七日年化收益率计算的夏普比率')
        return self.sharpe_seven_day_basis

    def Calculate_Annualized_Simple_Mean_Excess_Return_Benchmark(self) -> pd.DataFrame:
        """
        计算业绩比较基准的7日年化平均超额收益率
        :return: DataFrame, 基于七日年化收益率计算的超额收益率均值，index是日期序列，columns包含了22列结果：
            ['seven_day_mean_annualized_return_benchmark_lower', 'month_mean_annualized_return_benchmark_lower',
             'quarter_mean_annualized_return_benchmark_lower', 'half_mean_annualized_return_benchmark_lower',
             'one_year_mean_annualized_return_benchmark_lower', 'two_year_mean_annualized_return_benchmark_lower',
             'three_year_mean_annualized_return_benchmark_lower',  'this_month_mean_annualized_return_benchmark_lower',
             'this_quarter_mean_annualized_return_benchmark_lower', 'this_year_mean_annualized_return_benchmark_lower',
             'establishment_mean_annualized_return_benchmark_lower',
             'seven_day_mean_annualized_return_benchmark_upper', 'month_mean_annualized_return_benchmark_upper',
             'quarter_mean_annualized_return_benchmark_upper', 'half_mean_annualized_return_benchmark_upper',
             'one_year_mean_annualized_return_benchmark_upper', 'two_year_mean_annualized_return_benchmark_upper',
             'three_year_mean_annualized_return_benchmark_upper',  'this_month_mean_annualized_return_benchmark_upper',
             'this_quarter_mean_annualized_return_benchmark_upper', 'this_year_mean_annualized_return_benchmark_upper',
             'establishment_mean_annualized_return_benchmark_upper']
        """
        # 如果业绩比较基准的7日年化平均超额收益率没有读取
        if 'annualized_simple_mean_excess_return_benchmark' not in self.read_dict.keys():
            # 获取业绩比较基准的7日年化超额收益率
            seven_day_annualized_simple_excess_return_benchmark = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Benchmark()
            # 计算业绩比较基准的7日年化平均超额收益率
            annualized_simple_mean_excess_return_benchmark = Excess_Return_Benchmark_module.Calculate_Annualized_Simple_Mean_Excess_Return_Benchmark(
                db_info=self,
                seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark)
            # 设置属性
            setattr(self, 'annualized_simple_mean_excess_return_benchmark',
                    annualized_simple_mean_excess_return_benchmark)
            # 添加解释
            self.data_dict[
                'annualized_simple_mean_excess_return_benchmark'] = '业绩比较基准的7日年化平均超额收益率，一共{}条数据'.format(
                0 if annualized_simple_mean_excess_return_benchmark is None else len(
                    annualized_simple_mean_excess_return_benchmark))
            # 添加确认信息
            self.read_dict.update({'annualized_simple_mean_excess_return_benchmark': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准的7日年化平均超额收益率')
        return self.annualized_simple_mean_excess_return_benchmark

    def Calculate_Sharpe_Benchmark_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算业绩比较基准的夏普比率
        :return: DataFrame, 基于七日年化收益率计算的夏普比率，index是日期序列，columns包含了22列结果：
            ['seven_day_sharpe_benchmark_lower', 'month_sharpe_benchmark_lower',
             'quarter_sharpe_benchmark_lower', 'half_sharpe_benchmark_lower',
             'one_year_sharpe_benchmark_lower', 'two_year_sharpe_benchmark_lower',
             'three_year_sharpe_benchmark_lower',  'this_month_sharpe_benchmark_lower',
             'this_quarter_sharpe_benchmark_lower', 'this_year_sharpe_benchmark_lower',
             'establishment_sharpe_benchmark_lower',
             'seven_day_sharpe_benchmark_upper', 'month_sharpe_benchmark_upper',
             'quarter_sharpe_benchmark_upper', 'half_sharpe_benchmark_upper',
             'one_year_sharpe_benchmark_upper', 'two_year_sharpe_benchmark_upper',
             'three_year_sharpe_benchmark_upper',  'this_month_sharpe_benchmark_upper',
             'this_quarter_sharpe_benchmark_upper', 'this_year_sharpe_benchmark_upper',
             'establishment_sharpe_benchmark_upper']
        """
        # 如果业绩比较基准的夏普比率没有读取
        if 'sharpe_benchmark_seven_day_basis' not in self.read_dict.keys():
            # 获取业绩比较基准的7日年化收益率的超额收益率在不同时间周期上的平均值
            annualized_simple_mean_excess_return_benchmark = self.Calculate_Annualized_Simple_Mean_Excess_Return_Benchmark()
            # 获取7日年化收益率计算的波动率
            volatility_benchmark_seven_day_basis = self.Calculate_Volatility_Benchmark_Seven_Day_Basis()
            # 计算业绩比较基准的夏普比率
            sharpe_benchmark_seven_day_basis = Sharpe_Benchmark_Seven_Day_Basis_module.Calculate_Sharpe_Benchmark_Seven_Day_Basis(
                annualized_simple_mean_excess_return_benchmark=annualized_simple_mean_excess_return_benchmark,
                volatility_benchmark_seven_day_basis=volatility_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'sharpe_benchmark_seven_day_basis', sharpe_benchmark_seven_day_basis)
            # 添加解释
            self.data_dict['sharpe_benchmark_seven_day_basis'] = '业绩比较基准的夏普比率，一共{}条数据'.format(
                0 if sharpe_benchmark_seven_day_basis is None else len(sharpe_benchmark_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'sharpe_benchmark_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：基于七日年化收益率计算的业绩比较基准夏普比率')
        return self.sharpe_benchmark_seven_day_basis

    def Calculate_Sortino_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算索提诺比率数据
        :return: sortino_seven_day_basis, DataFrame, 从0开始的自增序号对应的索提诺比率结果
            columns包含了11列结果：
            ['seven_day_sortino', 'month_sortino', 'quarter_sortino', 'half_sortino',
             'one_year_sortino', 'two_year_sortino', 'three_year_sortino',  'this_month_sortino',
             'this_quarter_sortino', 'this_year_sortino', 'establishment_sortino']
        """
        # 如果基于七日年化收益率计算的索提诺比率没有读取
        if 'sortino_seven_day_basis' not in self.read_dict.keys():
            # 获取统计周期的7日年化超额收益率的均值
            annualized_mean_excess_return = self.Calculate_Annualized_Mean_Excess_Return()
            # 获取7日年化收益率的下行波动率
            downward_volatility_seven_day_basis = self.Calculate_Downward_Volatility_Seven_Day_Basis()
            # 计算基于七日年化收益率计算的索提诺比率
            sortino_seven_day_basis = Sortino_Seven_Day_Basis_module.Calculate_Sortino_Seven_Day_Basis(
                annualized_mean_excess_return=annualized_mean_excess_return,
                downward_volatility_seven_day_basis=downward_volatility_seven_day_basis)
            # 设置属性
            setattr(self, 'sortino_seven_day_basis', sortino_seven_day_basis)
            # 添加解释
            self.data_dict['sortino_seven_day_basis'] = '基于七日年化收益率计算的索提诺比率，一共{}条数据'.format(
                0 if sortino_seven_day_basis is None else len(sortino_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'sortino_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：基于七日年化收益率计算的索提诺比率')
        return self.sortino_seven_day_basis

    def Calculate_Sortino_Benchmark_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算7日年化收益率计算的业绩比较基准索提诺比率
        :return: DataFrame, 从0开始的自增序号对应的索提诺比率结果
            columns包含了22列结果：
            ['seven_day_sortino_benchmark_lower', 'month_sortino_benchmark_lower', 'quarter_sortino_benchmark_lower', 'half_sortino_benchmark_lower',
             'one_year_sortino_benchmark_lower', 'two_year_sortino_benchmark_lower', 'three_year_sortino_benchmark_lower',  'this_month_sortino_benchmark_lower',
             'this_quarter_sortino_benchmark_lower', 'this_year_sortino_benchmark_lower', 'establishment_sortino_benchmark_lower',
             'seven_day_sortino_benchmark_upper', 'month_sortino_benchmark_upper', 'quarter_sortino_benchmark_upper', 'half_sortino_benchmark_upper',
             'one_year_sortino_benchmark_upper', 'two_year_sortino_benchmark_upper', 'three_year_sortino_benchmark_upper',  'this_month_sortino_benchmark_upper',
             'this_quarter_sortino_benchmark_upper', 'this_year_sortino_benchmark_upper', 'establishment_sortino_benchmark_upper']
        """
        # 如果业绩比较基准的7日年化超额收益率没有读取
        if 'sortino_benchmark_seven_day_basis' not in self.read_dict.keys():
            # 获取业绩比较基准的7日年化超额收益率
            annualized_simple_mean_excess_return_benchmark = self.Calculate_Annualized_Simple_Mean_Excess_Return_Benchmark()
            # 获取7日年化收益率计算的下行波动率
            downward_volatility_benchmark_seven_day_basis = self.Calculate_Downward_Volatility_Benchmark_Seven_Day_Basis()
            # 计算业绩比较基准的7日年化超额收益率的索提诺比率
            sortino_benchmark_seven_day_basis = Sortino_Benchmark_Seven_Day_Basis_module.Calculate_Sortino_Benchmark_Seven_Day_Basis(
                annualized_simple_mean_excess_return_benchmark=annualized_simple_mean_excess_return_benchmark,
                downward_volatility_benchmark_seven_day_basis=downward_volatility_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'sortino_benchmark_seven_day_basis', sortino_benchmark_seven_day_basis)
            # 添加解释
            self.data_dict[
                'sortino_benchmark_seven_day_basis'] = '业绩比较基准的7日年化超额收益率的索提诺比率，一共{}条数据'.format(
                0 if sortino_benchmark_seven_day_basis is None else len(sortino_benchmark_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'sortino_benchmark_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：基于七日年化收益率计算的业绩比较基准索提诺比率')
        return self.sortino_benchmark_seven_day_basis

    def Calculate_Calmar_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算卡玛比率数据
        :return: calmar_seven_day_basis, DataFrame, 从0开始的自增序号对应的卡玛比率结果
            columns包含了11列结果：
            ['seven_day_calmar', 'month_calmar', 'quarter_calmar', 'half_calmar',
             'one_year_calmar', 'two_year_calmar', 'three_year_calmar',  'this_month_calmar',
             'this_quarter_calmar', 'this_year_calmar', 'establishment_calmar']
        """
        # 如果基于七日年化收益率计算的卡玛比率没有读取
        if 'calmar_seven_day_basis' not in self.read_dict.keys():
            # 获取年化单利收益率
            annualized_simple_return = self.Calculate_Annualized_Simple_Return()
            # 获取年化复利收益率
            annualized_compound_return = self.Calculate_Annualized_Compound_Return()
            # 获取最大回撤
            max_drawdown = self.Calculate_Max_Drawdown()
            # 计算基于七日年化收益率计算的卡玛比率
            calmar_seven_day_basis = Calmar_Seven_Day_Basis_module.Calculate_Calmar_Seven_Day_Basis(
                db_info=self, annualized_simple_return=annualized_simple_return,
                annualized_compound_return=annualized_compound_return, max_drawdown=max_drawdown)
            # 设置属性
            setattr(self, 'calmar_seven_day_basis', calmar_seven_day_basis)
            # 添加解释
            self.data_dict['calmar_seven_day_basis'] = '基于七日年化收益率计算的卡玛比率，一共{}条数据'.format(
                0 if calmar_seven_day_basis is None else len(calmar_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'calmar_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：基于七日年化收益率计算的卡玛比率')
        return self.calmar_seven_day_basis

    def Calculate_Calmar_Benchmark_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算7日年化收益率计算的业绩比较基准卡玛比率
        :return: DataFrame, 从0开始的自增序号对应的卡玛比率结果
            columns包含了22列结果：
            ['seven_day_calmar_benchmark_lower', 'month_calmar_benchmark_lower', 'quarter_calmar_benchmark_lower', 'half_calmar_benchmark_lower',
             'one_year_calmar_benchmark_lower', 'two_year_calmar_benchmark_lower', 'three_year_calmar_benchmark_lower',  'this_month_calmar_benchmark_lower',
             'this_quarter_calmar_benchmark_lower', 'this_year_calmar_benchmark_lower', 'establishment_calmar_benchmark_lower',
             'seven_day_calmar_benchmark_upper', 'month_calmar_benchmark_upper', 'quarter_calmar_benchmark_upper', 'half_calmar_benchmark_upper',
             'one_year_calmar_benchmark_upper', 'two_year_calmar_benchmark_upper', 'three_year_calmar_benchmark_upper',  'this_month_calmar_benchmark_upper',
             'this_quarter_calmar_benchmark_upper', 'this_year_calmar_benchmark_upper', 'establishment_calmar_benchmark_upper']
        """
        # 如果业绩比较基准的7日年化超额收益率没有读取
        if 'calmar_benchmark_seven_day_basis' not in self.read_dict.keys():
            # 获取业绩比较基准的年化单利收益率
            annualized_simple_return_benchmark = self.Calculate_Annualized_Simple_Return_Benchmark()
            # 获取业绩比较基准的最大回撤
            max_drawdown_benchmark = self.Calculate_Max_Drawdown_Benchmark()
            # 计算业绩比较基准的7日年化超额收益率的卡玛比率
            calmar_benchmark_seven_day_basis = Calmar_Benchmark_Seven_Day_Basis_module.Calculate_Calmar_Benchmark_Seven_Day_Basis(
                db_info=self, annualized_simple_return_benchmark=annualized_simple_return_benchmark,
                max_drawdown_benchmark=max_drawdown_benchmark)
            # 设置属性
            setattr(self, 'calmar_benchmark_seven_day_basis', calmar_benchmark_seven_day_basis)
            # 添加解释
            self.data_dict[
                'calmar_benchmark_seven_day_basis'] = '业绩比较基准的7日年化超额收益率的卡玛比率，一共{}条数据'.format(
                0 if calmar_benchmark_seven_day_basis is None else len(calmar_benchmark_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'calmar_benchmark_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：基于七日年化收益率计算的业绩比较基准卡玛比率')
        return self.calmar_benchmark_seven_day_basis

    def Calculate_Daily_Sum_Fixed_Fee(self) -> pd.Series:
        """
        获取每日固定费率
        :return: None or Series, 每日固定费率
        """
        # 如果每日固定费率没有读取
        if 'daily_sum_fixed_fee' not in self.read_dict.keys():
            # 获取累计收益率
            accumulated_return = self.Calculate_Accumulated_Return()
            # 获取每日固定费率
            daily_sum_fixed_fee = Before_Fixed_Fee_Accumulated_Return_module.Calculate_Daily_Sum_Fixed_Fee(
                db_info=self, accumulated_return=accumulated_return)
            # 设置属性
            setattr(self, 'daily_sum_fixed_fee', daily_sum_fixed_fee)
            # 添加解释
            self.data_dict['daily_sum_fixed_fee'] = '每日固定费率，一共{}条数据'.format(
                0 if daily_sum_fixed_fee is None else len(daily_sum_fixed_fee))
            # 添加确认信息
            self.read_dict.update({'daily_sum_fixed_fee': True})
            # 显示结果
            if self.show:
                print('已计算：每日固定费率')
        return self.daily_sum_fixed_fee

    def Calculate_Before_Fixed_Fee_Accumulated_Return(self) -> pd.DataFrame:
        """
        获取固定费前的累计收益率
        :return: None or DataFrame, 固定费前的累计收益率，index是日期序列，和daily_growth一致
            columns包含了11列结果：
            ['seven_day_before_fixed_fee_accumulated_return', 'month_before_fixed_fee_accumulated_return',
             'quarter_before_fixed_fee_accumulated_return', 'half_before_fixed_fee_accumulated_return',
             'one_year_before_fixed_fee_accumulated_return', 'two_year_before_fixed_fee_accumulated_return',
             'three_year_before_fixed_fee_accumulated_return', 'this_month_before_fixed_fee_accumulated_return',
             'this_quarter_before_fixed_fee_accumulated_return', 'this_year_before_fixed_fee_accumulated_return',
             'establishment_before_fixed_fee_accumulated_return']
        """
        # 如果固定费前的累计收益率没有读取
        if 'before_fixed_fee_accumulated_return' not in self.read_dict.keys():
            # 获取累计收益率
            accumulated_return = self.Calculate_Accumulated_Return()
            # 获取每日固定费率
            daily_sum_fixed_fee = self.Calculate_Daily_Sum_Fixed_Fee()
            # 计算固定费前的累计收益率
            before_fixed_fee_accumulated_return = Before_Fixed_Fee_Accumulated_Return_module.Calculate_Before_Fixed_Fee_Accumulated_Return(
                db_info=self, accumulated_return=accumulated_return, daily_sum_fixed_fee=daily_sum_fixed_fee)
            # 设置属性
            setattr(self, 'before_fixed_fee_accumulated_return', before_fixed_fee_accumulated_return)
            # 添加解释
            self.data_dict['before_fixed_fee_accumulated_return'] = '固定费前的累计收益率，一共{}条数据'.format(
                0 if before_fixed_fee_accumulated_return is None else len(before_fixed_fee_accumulated_return))
            # 添加确认信息
            self.read_dict.update({'before_fixed_fee_accumulated_return': True})
            # 显示结果
            if self.show:
                print('已计算：固定费前的累计收益率')
        return self.before_fixed_fee_accumulated_return

    def Calculate_Before_Fixed_Fee_Annualized_Simple_Return(self) -> pd.DataFrame:
        """
        获取固定费前的年化单利收益率
        :return: DataFrame, 固定费前年化单利收益率
            columns包含了11列结果：
            ['seven_day_before_fixed_fee_annualized_simple_return', 'month_before_fixed_fee_annualized_simple_return',
             'quarter_before_fixed_fee_annualized_simple_return', 'half_before_fixed_fee_annualized_simple_return',
             'one_year_before_fixed_fee_annualized_simple_return', 'two_year_before_fixed_fee_annualized_simple_return',
             'three_year_before_fixed_fee_annualized_simple_return', 'this_month_before_fixed_fee_annualized_simple_return',
             'this_quarter_before_fixed_fee_annualized_simple_return', 'this_year_before_fixed_fee_annualized_simple_return',
             'establishment_before_fixed_fee_annualized_simple_return']
        """
        # 如果固定费前的年化单利收益率没有读取
        if 'before_fixed_fee_annualized_simple_return' not in self.read_dict.keys():
            # 获取固定费前的累计收益率
            before_fixed_fee_accumulated_return = self.Calculate_Before_Fixed_Fee_Accumulated_Return()
            # 计算固定费前的年化单利收益率
            before_fixed_fee_annualized_simple_return = Before_Fixed_Fee_Annualized_Simple_Return_module.Calculate_Before_Fixed_Fee_Annualized_Simple_Return(
                before_fixed_fee_accumulated_return=before_fixed_fee_accumulated_return)
            # 设置属性
            setattr(self, 'before_fixed_fee_annualized_simple_return', before_fixed_fee_annualized_simple_return)
            # 添加解释
            self.data_dict[
                'before_fixed_fee_annualized_simple_return'] = '固定费前的年化单利收益率，一共{}条数据'.format(
                0 if before_fixed_fee_annualized_simple_return is None else len(
                    before_fixed_fee_annualized_simple_return))
            # 添加确认信息
            self.read_dict.update({'before_fixed_fee_annualized_simple_return': True})
            # 显示结果
            if self.show:
                print('已计算：固定费前的年化单利收益率')
        return self.before_fixed_fee_annualized_simple_return

    def Calculate_Before_Fixed_Fee_Annualized_Compound_Return(self) -> pd.DataFrame:
        """
        获取固定费前的年化复利收益率
        :return: DataFrame, 固定费前年化复利收益率
            columns包含了11列结果：
            ['seven_day_before_fixed_fee_annualized_compound_return', 'month_before_fixed_fee_annualized_compound_return',
             'quarter_before_fixed_fee_annualized_compound_return', 'half_before_fixed_fee_annualized_compound_return',
             'one_year_before_fixed_fee_annualized_compound_return', 'two_year_before_fixed_fee_annualized_compound_return',
             'three_year_before_fixed_fee_annualized_compound_return', 'this_month_before_fixed_fee_annualized_compound_return',
             'this_quarter_before_fixed_fee_annualized_compound_return', 'this_year_before_fixed_fee_annualized_compound_return',
             'establishment_before_fixed_fee_annualized_compound_return']
        """
        # 如果固定费前的年化复利收益率没有读取
        if 'before_fixed_fee_annualized_compound_return' not in self.read_dict.keys():
            # 获取固定费前的年化单利收益率
            before_fixed_fee_accumulated_return = self.Calculate_Before_Fixed_Fee_Accumulated_Return()
            # 计算固定费前的年化复利收益率
            before_fixed_fee_annualized_compound_return = Before_Fixed_Fee_Annualized_Compound_Return_module.Calculate_Before_Fixed_Fee_Annualized_Compound_Return(
                before_fixed_fee_accumulated_return=before_fixed_fee_accumulated_return)
            # 设置属性
            setattr(self, 'before_fixed_fee_annualized_compound_return',
                    before_fixed_fee_annualized_compound_return)
            # 添加解释
            self.data_dict[
                'before_fixed_fee_annualized_compound_return'] = '固定费前的年化复利收益率，一共{}条数据'.format(
                0 if before_fixed_fee_annualized_compound_return is None else len(
                    before_fixed_fee_annualized_compound_return))
            # 添加确认信息
            self.read_dict.update({'before_fixed_fee_annualized_compound_return': True})
            # 显示结果
            if self.show:
                print('已计算：固定费前的年化复利收益率')
        return self.before_fixed_fee_annualized_compound_return

    def Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market(self) -> pd.Series:
        """
        计算7日年化单利超额市场收益率
        :return: pd.Series, 7日年化单利超额市场收益率
        """
        # 如果7日年化单利超额市场收益率没有读取
        if 'seven_day_annualized_simple_excess_return_market' not in self.read_dict.keys():
            # 获取7日年化单利超额市场收益率
            seven_day_annualized_simple_excess_return_market = Excess_Return_module.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market(
                db_info=self)
            # 设置属性
            setattr(self, 'seven_day_annualized_simple_excess_return_market',
                    seven_day_annualized_simple_excess_return_market)
            # 添加解释
            self.data_dict[
                'seven_day_annualized_simple_excess_return_market'] = '7日年化单利超额市场收益率，一共{}条数据'.format(
                0 if seven_day_annualized_simple_excess_return_market is None else len(
                    seven_day_annualized_simple_excess_return_market))
            # 添加确认信息
            self.read_dict.update({'seven_day_annualized_simple_excess_return_market': True})
            # 显示结果
            if self.show:
                print('已计算：7日年化单利超额市场收益率')
        return self.seven_day_annualized_simple_excess_return_market

    def Calculate_Beta_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算产品的beta值
        :return: DataFrame, 产品的beta值
            columns包含了11列结果：
            ['seven_day_beta', 'month_beta', 'quarter_beta', 'half_beta', 'one_year_beta',
             'two_year_beta',  'three_year_beta', 'this_month_beta', 'this_quarter_beta',
             'this_year_beta', 'establishment_beta']
        """
        # 如果beta值没有读取
        if 'beta_seven_day_basis' not in self.read_dict.keys():
            # 获取产品7日超额收益率
            seven_day_annualized_excess_return = self.Calculate_Seven_Day_Annualized_Excess_Return()
            # 获取市场7日超额收益率
            seven_day_annualized_simple_excess_return_market = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market()
            # 获取beta值
            beta_seven_day_basis = Beta_Seven_Day_Basis_module.Calculate_Beta_Seven_Day_Basis(
                seven_day_annualized_excess_return=seven_day_annualized_excess_return,
                seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
            # 设置属性
            setattr(self, 'beta_seven_day_basis', beta_seven_day_basis)
            # 添加解释
            self.data_dict['beta_seven_day_basis'] = '7日beta值，一共{}条数据'.format(
                0 if beta_seven_day_basis is None else len(beta_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'beta_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：beta数据')
        return self.beta_seven_day_basis

    def Calculate_Beta_Benchmark_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算业绩比较基准的beta值
        :return: DataFrame, 产品的beta值
            columns包含了22列结果：
            ['seven_day_beta_benchmark_lower', 'month_beta_benchmark_lower', 'quarter_beta_benchmark_lower',
             'half_beta_benchmark_lower', 'one_year_beta_benchmark_lower', 'two_year_beta_benchmark_lower',
             'three_year_beta_benchmark_lower', 'this_month_beta_benchmark_lower',
             'this_quarter_beta_benchmark_lower', 'this_year_beta_benchmark_lower',
             'establishment_beta_benchmark_lower',
             'seven_day_beta_benchmark_upper', 'month_beta_benchmark_upper', 'quarter_beta_benchmark_upper',
             'half_beta_benchmark_upper', 'one_year_beta_benchmark_upper', 'two_year_beta_benchmark_upper',
             'three_year_beta_benchmark_upper', 'this_month_beta_benchmark_upper',
             'this_quarter_beta_benchmark_upper', 'this_year_beta_benchmark_upper',
             'establishment_beta_benchmark_upper', ]
        """
        # 如果beta值没有读取
        if 'beta_benchmark_seven_day_basis' not in self.read_dict.keys():
            # 获取产品7日超额收益率
            seven_day_annualized_simple_excess_return_benchmark = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Benchmark()
            # 获取市场7日超额收益率
            seven_day_annualized_simple_excess_return_market = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market()
            # 获取beta值
            beta_benchmark_seven_day_basis = Beta_Benchmark_Seven_Day_Basis_module.Calculate_Beta_Benchmark_Seven_Day_Basis(
                db_info=self,
                seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark,
                seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
            # 设置属性
            setattr(self, 'beta_benchmark_seven_day_basis', beta_benchmark_seven_day_basis)
            # 添加解释
            self.data_dict['beta_benchmark_seven_day_basis'] = '7日业绩比较基准beta值，一共{}条数据'.format(
                0 if beta_benchmark_seven_day_basis is None else len(beta_benchmark_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'beta_benchmark_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准beta数据')
        return self.beta_benchmark_seven_day_basis

    def Calculate_Annualized_Simple_Mean_Excess_Return_Market(self) -> pd.DataFrame:
        """
        计算市场的超额年化平均收益率
        :return: DataFrame, 基于七日年化收益率计算的超额收益率，index是日期序列，columns包含了11列结果：
            ['seven_day_mean_annualized_return', 'month_mean_annualized_return',
             'quarter_mean_annualized_return', 'half_mean_annualized_return',
             'one_year_mean_annualized_return', 'two_year_mean_annualized_return',
             'three_year_mean_annualized_return',  'this_month_mean_annualized_return',
             'this_quarter_mean_annualized_return', 'this_year_mean_annualized_return',
             'establishment_mean_annualized_return']
        """
        # 如果超额年化平均收益率没有读取
        if 'annualized_simple_mean_excess_return_market' not in self.read_dict.keys():
            # 获取7日年化单利超额市场收益率
            seven_day_annualized_simple_excess_return_market = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market()
            # 计算超额年化平均收益率
            annualized_simple_mean_excess_return_market = Excess_Return_module.Calculate_Annualized_Mean_Excess_Return(
                db_info=self, seven_day_annualized_excess_return=seven_day_annualized_simple_excess_return_market)
            # 设置属性
            setattr(self, 'annualized_simple_mean_excess_return_market',
                    annualized_simple_mean_excess_return_market)
            # 添加解释
            self.data_dict[
                'annualized_simple_mean_excess_return_market'] = '基于七日年化收益率计算的超额收益率均值，一共{}条数据'.format(
                0 if annualized_simple_mean_excess_return_market is None else len(
                    annualized_simple_mean_excess_return_market))
            # 添加确认信息
            self.read_dict.update({'annualized_simple_mean_excess_return_market': True})
            # 显示结果
            if self.show:
                print('已计算：基于七日年化收益率计算的超额收益率均值')
        return self.annualized_simple_mean_excess_return_market

    def Calculate_Jensen_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算产品的jensen数据
        :return: DataFrame, 包含了Alpha值，index是日期序列，columns包含了11列结果：
                ['seven_day_alpha', 'month_alpha', 'quarter_alpha', 'half_alpha', 'one_year_alpha',
                 'two_year_alpha',  'three_year_alpha', 'this_month_alpha', 'this_quarter_alpha',
                 'this_year_alpha', 'establishment_alpha']
        """
        # 如果jensen数据没有读取
        if 'jensen_seven_day_basis' not in self.read_dict.keys():
            # 那么获取产品beta结果
            beta_seven_day_basis = self.Calculate_Beta_Seven_Day_Basis()
            # 获取产品超额年化收益率
            annualized_mean_excess_return = self.Calculate_Annualized_Mean_Excess_Return()
            # 获取市场超额年化收益率
            annualized_simple_mean_excess_return_market = self.Calculate_Annualized_Simple_Mean_Excess_Return_Market()
            # 计算jensen数据
            jensen_seven_day_basis = Jensen_Seven_Day_Basis_module.Calculate_Jensen_Seven_Day_Basis(
                db_info=self, beta_seven_day_basis=beta_seven_day_basis,
                annualized_mean_excess_return=annualized_mean_excess_return,
                annualized_simple_mean_excess_return_market=annualized_simple_mean_excess_return_market)
            # 设置属性
            setattr(self, 'jensen_seven_day_basis', jensen_seven_day_basis)
            # 添加解释
            self.data_dict['jensen_seven_day_basis'] = 'Jensen数据，一共{}条数据'.format(
                0 if jensen_seven_day_basis is None else len(jensen_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'jensen_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：Jensen数据')
        return self.jensen_seven_day_basis

    def Calculate_Jensen_Benchmark_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算业绩比较基准的jensen数据
        :return: DataFrame, 包含了Alpha值，index是日期序列，columns包含了22列结果：
                ['seven_day_alpha_benchmark_lower', 'month_alpha_benchmark_lower', 'quarter_alpha_benchmark_lower',
                 'half_alpha_benchmark_lower', 'one_year_alpha_benchmark_lower', 'two_year_alpha_benchmark_lower',
                 'three_year_alpha_benchmark_lower', 'this_month_alpha_benchmark_lower',
                 'this_quarter_alpha_benchmark_lower', 'this_year_alpha_benchmark_lower',
                 'establishment_alpha_benchmark_lower',
                 'seven_day_alpha_benchmark_upper', 'month_alpha_benchmark_upper', 'quarter_alpha_benchmark_upper',
                 'half_alpha_benchmark_upper', 'one_year_alpha_benchmark_upper', 'two_year_alpha_benchmark_upper',
                 'three_year_alpha_benchmark_upper', 'this_month_alpha_benchmark_upper',
                 'this_quarter_alpha_benchmark_upper', 'this_year_alpha_benchmark_upper',
                 'establishment_alpha_benchmark_upper', ]
        """
        # 如果jensen数据没有读取
        if 'jensen_benchmark_seven_day_basis' not in self.read_dict.keys():
            # 那么获取产品beta结果
            beta_benchmark_seven_day_basis = self.Calculate_Beta_Benchmark_Seven_Day_Basis()
            # 获取产品超额年化收益率
            annualized_simple_mean_excess_return_benchmark = self.Calculate_Annualized_Simple_Mean_Excess_Return_Benchmark()
            # 获取市场超额年化收益率
            annualized_simple_mean_excess_return_market = self.Calculate_Annualized_Simple_Mean_Excess_Return_Market()
            # 计算jensen数据
            jensen_benchmark_seven_day_basis = Jensen_Benchmark_Seven_Day_Basis_module.Calculate_Jensen_Benchmark_Seven_Day_Basis(
                db_info=self, beta_benchmark_seven_day_basis=beta_benchmark_seven_day_basis,
                annualized_simple_mean_excess_return_benchmark=annualized_simple_mean_excess_return_benchmark,
                annualized_simple_mean_excess_return_market=annualized_simple_mean_excess_return_market)
            # 设置属性
            setattr(self, 'jensen_benchmark_seven_day_basis', jensen_benchmark_seven_day_basis)
            # 添加解释
            self.data_dict['jensen_benchmark_seven_day_basis'] = 'Jensen数据，一共{}条数据'.format(
                0 if jensen_benchmark_seven_day_basis is None else len(jensen_benchmark_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'jensen_benchmark_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准Jensen数据')
        return self.jensen_benchmark_seven_day_basis

    def Calculate_Tracking_Error_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算产品的tracking error数据
        :return: DataFrame, 包含了tracking error值，index是日期序列，columns包含了11列结果：
                ['seven_day_tracking_error', 'month_tracking_error', 'quarter_tracking_error', 'half_tracking_error',
                 'one_year_tracking_error', 'two_year_tracking_error', 'three_year_tracking_error',
                 'this_month_tracking_error', 'this_quarter_tracking_error', 'this_year_tracking_error',
                 'establishment_tracking_error']
        """
        # 如果tracking error数据没有读取
        if 'tracking_error_seven_day_basis' not in self.read_dict.keys():
            # 那么获取产品beta结果
            beta_seven_day_basis = self.Calculate_Beta_Seven_Day_Basis()
            # 获取产品7日年化超额收益率
            seven_day_annualized_excess_return = self.Calculate_Seven_Day_Annualized_Excess_Return()
            # 获取市场7日年化单利超额收益率
            seven_day_annualized_simple_excess_return_market = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market()
            # 计算tracking error数据
            tracking_error_seven_day_basis = Tracking_Error_Seven_Day_Basis_module.Calculate_Tracking_Error_Seven_Day_Basis(
                beta_seven_day_basis=beta_seven_day_basis,
                seven_day_annualized_excess_return=seven_day_annualized_excess_return,
                seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
            # 设置属性
            setattr(self, 'tracking_error_seven_day_basis', tracking_error_seven_day_basis)
            # 添加解释
            self.data_dict['tracking_error_seven_day_basis'] = 'Tracking Error数据，一共{}条数据'.format(
                0 if tracking_error_seven_day_basis is None else len(tracking_error_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'tracking_error_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：跟踪误差数据')
        return self.tracking_error_seven_day_basis

    def Calculate_Tracking_Error_Benchmark_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算业绩比较基准的tracking error数据
        :return: DataFrame, 包含了tracking error值，index是日期序列，columns包含了22列结果：
                ['seven_day_tracking_error_benchmark_lower', 'month_tracking_error_benchmark_lower',
                 'quarter_tracking_error_benchmark_lower', 'half_tracking_error_benchmark_lower',
                 'one_year_tracking_error_benchmark_lower', 'two_year_tracking_error_benchmark_lower',
                 'three_year_tracking_error_benchmark_lower', 'this_month_tracking_error_benchmark_lower',
                 'this_quarter_tracking_error_benchmark_lower', 'this_year_tracking_error_benchmark_lower',
                 'establishment_tracking_error_benchmark_lower',
                'seven_day_tracking_error_benchmark_upper', 'month_tracking_error_benchmark_upper',
                 'quarter_tracking_error_benchmark_upper', 'half_tracking_error_benchmark_upper',
                 'one_year_tracking_error_benchmark_upper', 'two_year_tracking_error_benchmark_upper',
                 'three_year_tracking_error_benchmark_upper', 'this_month_tracking_error_benchmark_upper',
                 'this_quarter_tracking_error_benchmark_upper', 'this_year_tracking_error_benchmark_upper',
                 'establishment_tracking_error_benchmark_upper', ]
        """
        # 如果tracking error数据没有读取
        if 'tracking_error_benchmark_seven_day_basis' not in self.read_dict.keys():
            # 那么获取业绩比较基准的beta结果
            beta_benchmark_seven_day_basis = self.Calculate_Beta_Benchmark_Seven_Day_Basis()
            # 获取业绩比较基准上下限的7日年化单利超额收益率
            seven_day_annualized_simple_excess_return_benchmark = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Benchmark()
            # 获取市场7日年化单利超额收益率
            seven_day_annualized_simple_excess_return_market = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market()
            # 计算tracking error数据
            tracking_error_benchmark_seven_day_basis = Tracking_Error_Benchmark_Seven_Day_Basis_module.Calculate_Tracking_Error_Benchmark_Seven_Day_Basis(
                db_info=self, beta_benchmark_seven_day_basis=beta_benchmark_seven_day_basis,
                seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark,
                seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
            # 设置属性
            setattr(self, 'tracking_error_benchmark_seven_day_basis', tracking_error_benchmark_seven_day_basis)
            # 添加解释
            self.data_dict['tracking_error_benchmark_seven_day_basis'] = 'Tracking Error数据，一共{}条数据'.format(
                0 if tracking_error_benchmark_seven_day_basis is None else len(
                    tracking_error_benchmark_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'tracking_error_benchmark_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准跟踪误差数据')
        return self.tracking_error_benchmark_seven_day_basis

    def Calculate_Information_Ratio_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算产品的信息比率
        :return: DataFrame, 以7日年化单利收益率为基准的信息比率，columns包含了11列结果：
            ['seven_day_information_ratio', 'month_information_ratio', 'quarter_information_ratio', 'half_information_ratio', 'one_year_information_ratio',
             'two_year_information_ratio',  'three_year_information_ratio', 'this_month_information_ratio', 'this_quarter_information_ratio',
             'this_year_information_ratio', 'establishment_information_ratio']
        """
        # 如果信息比率数据没有读取
        if 'information_ratio_seven_day_basis' not in self.read_dict.keys():
            # 获取产品的jensen数据
            jensen_seven_day_basis = self.Calculate_Jensen_Seven_Day_Basis()
            # 获取产品的跟踪误差数据
            tracking_error_seven_day_basis = self.Calculate_Tracking_Error_Seven_Day_Basis()
            # 计算信息比率数据
            information_ratio_seven_day_basis = Information_Ratio_Seven_Day_Basis_module.Calculate_Information_Ratio_Seven_Day_Basis(
                jensen_seven_day_basis=jensen_seven_day_basis,
                tracking_error_seven_day_basis=tracking_error_seven_day_basis)
            # 设置属性
            setattr(self, 'information_ratio_seven_day_basis', information_ratio_seven_day_basis)
            # 添加解释
            self.data_dict['information_ratio_seven_day_basis'] = '信息比率数据，一共{}条数据'.format(
                0 if information_ratio_seven_day_basis is None else len(information_ratio_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'information_ratio_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：信息比率数据')
        return self.information_ratio_seven_day_basis

    def Calculate_Information_Ratio_Benchmark_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算业绩比较基准的信息比率
        :return: DataFrame, 以7日年化单利收益率为基准的信息比率，columns包含了22列结果：
            ['seven_day_information_ratio_benchmark_lower', 'month_information_ratio_benchmark_lower',
             'quarter_information_ratio_benchmark_lower', 'half_information_ratio_benchmark_lower',
             'one_year_information_ratio_benchmark_lower', 'two_year_information_ratio_benchmark_lower',
             'three_year_information_ratio_benchmark_lower', 'this_month_information_ratio_benchmark_lower',
             'this_quarter_information_ratio_benchmark_lower', 'this_year_information_ratio_benchmark_lower',
             'establishment_information_ratio_benchmark_lower',
            'seven_day_information_ratio_benchmark_upper', 'month_information_ratio_benchmark_upper',
             'quarter_information_ratio_benchmark_upper', 'half_information_ratio_benchmark_upper',
             'one_year_information_ratio_benchmark_upper', 'two_year_information_ratio_benchmark_upper',
             'three_year_information_ratio_benchmark_upper', 'this_month_information_ratio_benchmark_upper',
             'this_quarter_information_ratio_benchmark_upper', 'this_year_information_ratio_benchmark_upper',
             'establishment_information_ratio_benchmark_upper', ]
        """
        # 如果信息比率数据没有读取
        if 'information_ratio_benchmark_seven_day_basis' not in self.read_dict.keys():
            # 获取产品的jensen数据
            jensen_benchmark_seven_day_basis = self.Calculate_Jensen_Benchmark_Seven_Day_Basis()
            # 获取产品的跟踪误差数据
            tracking_error_benchmark_seven_day_basis = self.Calculate_Tracking_Error_Benchmark_Seven_Day_Basis()
            # 计算信息比率数据
            information_ratio_benchmark_seven_day_basis = Information_Ratio_Benchmark_Seven_Day_Basis_module.Calculate_Information_Ratio_Benchmark_Seven_Day_Basis(
                db_info=self, jensen_benchmark_seven_day_basis=jensen_benchmark_seven_day_basis,
                tracking_error_benchmark_seven_day_basis=tracking_error_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'information_ratio_benchmark_seven_day_basis',
                    information_ratio_benchmark_seven_day_basis)
            # 添加解释
            self.data_dict['information_ratio_benchmark_seven_day_basis'] = '信息比率数据，一共{}条数据'.format(
                0 if information_ratio_benchmark_seven_day_basis is None else len(
                    information_ratio_benchmark_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'information_ratio_benchmark_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准信息比率数据')
        return self.information_ratio_benchmark_seven_day_basis

    def Calculate_Nine_Month_Index(self) -> pd.DataFrame:
        """
        计算9个月指标
        :return: DataFrame, 9个月以来的定制指标，
            包含了9个月累计收益率（%）、近9个月年化单利收益率（%）、近9个月年化复利收益率（%）
                近9个月最大回撤率、近9个月收益波动率、近9个月收益下行波动率
        """
        # 如果9个月指标数据没有读取
        if 'nine_month_index' not in self.read_dict.keys():
            # 获取产品的合并净值
            combined_net_value = self.Calculate_Combined_Net_Value()
            # 获取产品的每日增长率
            interpolate_net_value, daily_growth = self.Calculate_Interpolate_Net_Value_Daily_Growth()
            # 获取产品的累计收益率
            accumulated_net_ratio = self.Calculate_Accumulated_Net_Ratio()
            # 获取产品的年化单利收益率
            annualized_simple_return = self.Calculate_Annualized_Simple_Return()
            # 获取市场7日年化单利超额收益率
            seven_day_annualized_excess_return = self.Calculate_Seven_Day_Annualized_Excess_Return()
            # 计算9个月指标数据
            nine_month_index = Xingyin_Customise_module.Calculate_Nine_Month_Index(
                db_info=self, combined_net_value=combined_net_value,
                interpolate_net_value=interpolate_net_value, daily_growth=daily_growth,
                accumulated_net_ratio=accumulated_net_ratio, annualized_simple_return=annualized_simple_return,
                seven_day_annualized_excess_return=seven_day_annualized_excess_return)
            # 设置属性
            setattr(self, 'nine_month_index', nine_month_index)
            # 添加解释
            self.data_dict['nine_month_index'] = '9个月指标数据，一共{}条数据'.format(
                0 if nine_month_index is None else len(nine_month_index))
            # 添加确认信息
            self.read_dict.update({'nine_month_index': True})
            # 显示结果
            if self.show:
                print('已计算：9个月指标数据')
        return self.nine_month_index

    def Calculate_Open_Period_Index(self) -> pd.DataFrame:
        """
        计算开放周期指标
        :return: DataFrame, 开放周期指标，包含了开放期累计收益率（%）、开放期年化单利收益率（%）、开放期年化复利收益率（%）
            包括：1、收益率相关：累计收益率，年化单利收益率，年化复利收益率
                  2、最大回撤相关：最大回撤，最大回撤开始日期， 最大回撤结束日期，最大回撤修复日期，
                  3、风险相关：收益率波动率，收益率下行波动率，偏度、峰度
                  4、风险调整后收益相关：夏普比率，索提诺比率，卡玛比率
                  5、信息比率相关：beta值，詹森指数，跟踪误差，信息比率
        """
        # 如果开放周期指标数据没有读取
        if 'open_period_index' not in self.read_dict.keys():
            # 获取产品的合并净值
            combined_net_value = self.Calculate_Combined_Net_Value()
            # 获取产品的每日增长率
            interpolate_net_value, daily_growth = self.Calculate_Interpolate_Net_Value_Daily_Growth()
            # 获取产品的累计净值除以单位净值的比例
            accumulated_net_ratio = self.Calculate_Accumulated_Net_Ratio()
            # 获取每日固定费率
            daily_sum_fixed_fee = self.Calculate_Daily_Sum_Fixed_Fee()
            # 获取产品的年化单利收益率
            annualized_simple_return = self.Calculate_Annualized_Simple_Return()
            # 获取产品的近7日年化单利超额收益率
            seven_day_annualized_excess_return = self.Calculate_Seven_Day_Annualized_Excess_Return()
            # 获取市场的近7日年化单利超额收益率
            seven_day_annualized_simple_excess_return_market = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market()
            # 得到投资周期指标
            open_period_index = Open_Period_Index_module.Calculate_Open_Period_Index(
                db_info=self, combined_net_value=combined_net_value,
                interpolate_net_value=interpolate_net_value, daily_growth=daily_growth,
                accumulated_net_ratio=accumulated_net_ratio, daily_sum_fixed_fee=daily_sum_fixed_fee,
                annualized_simple_return=annualized_simple_return,
                seven_day_annualized_excess_return=seven_day_annualized_excess_return,
                seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
            # 设置属性
            setattr(self, 'open_period_index', open_period_index)
            # 添加解释
            self.data_dict['open_period_index'] = '开放周期指标数据，一共{}条数据'.format(
                0 if open_period_index is None else len(open_period_index))
            # 添加确认信息
            self.read_dict.update({'open_period_index': True})
            # 显示结果
            if self.show:
                print('已计算：开放周期指标数据')
        return self.open_period_index

    def Calculate_Open_Period_Index_Benchmark(self) -> pd.DataFrame:
        """
        计算业绩比较基准的投资周期指标
        :return: DataFrame, 业绩比较基准的开放周期指标，index是日期序列，columns包含了11列结果：
            1、收益率相关：累计收益率，年化单利收益率，年化复利收益率,  这里面是有业绩比较基准中枢
            2、风险相关：最大回撤，收益率波动率，收益率下行波动率，偏度、峰度， 这里面是有业绩比较基准中枢
            3、风险调整后收益相关：夏普比率，索提诺比率，卡玛比率
            4、信息比率相关：beta值，詹森指数，跟踪误差，信息比率
        """
        # 如果开放周期指标数据没有读取
        if 'open_period_index_benchmark' not in self.read_dict.keys():
            # 获取业绩比较基准的增长率和插值净值
            daily_growth_benchmark = self.Calculate_Daily_Growth_Benchmark()
            accumulated_return_benchmark = self.Calculate_Accumulated_Return_Benchmark()
            # 获取业绩比较基准的插值净值
            interpolate_net_value_benchmark = self.Calculate_Interpolate_Net_Value_Benchmark()
            # 获取业绩比较基准的年化单利收益率
            annualized_simple_return_benchmark = self.Calculate_Annualized_Simple_Return_Benchmark()
            # 获取业绩比较基准的近7日年化单利超额收益率
            seven_day_annualized_simple_excess_return_benchmark = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Benchmark()
            # 获取市场的近7日年化单利超额收益率
            seven_day_annualized_simple_excess_return_market = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market()
            # 得到业绩比较基准的投资周期指标
            open_period_index_benchmark = Open_Period_Index_Benchmark_module.Calculate_Open_Period_Index_benchmark(
                db_info=self, daily_growth_benchmark=daily_growth_benchmark,
                interpolate_net_value_benchmark=interpolate_net_value_benchmark,
                accumulated_return_benchmark=accumulated_return_benchmark,
                annualized_simple_return_benchmark=annualized_simple_return_benchmark,
                seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark,
                seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market)
            # 设置属性
            setattr(self, 'open_period_index_benchmark', open_period_index_benchmark)
            # 添加解释
            self.data_dict['open_period_index_benchmark'] = '业绩比较基准的开放周期指标数据，一共{}条数据'.format(
                0 if open_period_index_benchmark is None else len(open_period_index_benchmark))
            # 添加确认信息
            self.read_dict.update({'open_period_index_benchmark': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准的开放周期指标数据')
        return self.open_period_index_benchmark

    def Calculate_Max_Drawdown_Benchmark_Middle(self) -> pd.DataFrame:
        """
        得到业绩比较基准中枢的最大回撤
        :return: DataFrame, 业绩比较基准中枢的最大回撤
            columns是['seven_day_max_drawdown_benchmark_middle', 'month_max_drawdown_benchmark_middle',
            'quarter_max_drawdown_benchmark_middle', 'half_max_drawdown_benchmark_middle',
            'one_year_max_drawdown_benchmark_middle', 'two_year_max_drawdown_benchmark_middle',
            'three_year_max_drawdown_benchmark_middle', 'this_month_max_drawdown_benchmark_middle',
            'this_quarter_max_drawdown_benchmark_middle', 'this_year_max_drawdown_benchmark_middle',
            'establishment_max_drawdown_benchmark_middle']
        """
        # 如果没有读取过
        if 'max_drawdown_benchmark_middle' not in self.read_dict.keys():
            # 读取业绩比较基准插值结果
            interpolate_net_value_benchmark = self.Calculate_Interpolate_Net_Value_Benchmark()
            # 创建业绩比较基准中枢的最大回撤
            max_drawdown_benchmark_middle = Benchmark_Middle_module.Calculate_Max_Drawdown_Benchmark(
                db_info=self, interpolate_net_value_benchmark=interpolate_net_value_benchmark)
            # 设置属性
            setattr(self, 'max_drawdown_benchmark_middle', max_drawdown_benchmark_middle)
            # 添加解释
            self.data_dict['max_drawdown_benchmark_middle'] = '业绩比较基准中枢的最大回撤，一共{}条数据'.format(
                0 if max_drawdown_benchmark_middle is None else len(max_drawdown_benchmark_middle))
            # 添加确认信息
            self.read_dict.update({'max_drawdown_benchmark_middle': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准中枢的最大回撤')
        return self.max_drawdown_benchmark_middle

    def Calculate_Seven_Day_Annualized_Simple_Return_Benchmark_Middle(self) -> pd.Series:
        """
        计算业绩比较基准中枢的近7日年化收益率
        :return: Series, 业绩比较基准中枢的近7日年化收益率
            seven_day_annualized_simple_return_benchmark_middle
        """
        # 如果没有读取过
        if 'seven_day_annualized_simple_return_benchmark_middle' not in self.read_dict.keys():
            # 读取业绩比较基准年化单利收益率
            annualized_simple_return_benchmark = self.Calculate_Annualized_Simple_Return_Benchmark()
            # 计算业绩比较基准中枢的近7日年化收益率
            seven_day_annualized_simple_return_benchmark_middle = Benchmark_Middle_module.Calculate_Seven_Day_Annualized_Simple_Return_Benchmark_Middle(
                annualized_simple_return_benchmark=annualized_simple_return_benchmark)
            # 设置属性
            setattr(self, 'seven_day_annualized_simple_return_benchmark_middle',
                    seven_day_annualized_simple_return_benchmark_middle)
            # 添加解释
            self.data_dict[
                'seven_day_annualized_simple_return_benchmark_middle'] = '业绩比较基准中枢的近7日年化收益率，一共{}条数据'.format(
                0 if seven_day_annualized_simple_return_benchmark_middle is None else len(
                    seven_day_annualized_simple_return_benchmark_middle))
            # 添加确认信息
            self.read_dict.update({'seven_day_annualized_simple_return_benchmark_middle': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准中枢的近7日年化收益率')
        return self.seven_day_annualized_simple_return_benchmark_middle

    def Calculate_Volatility_Benchmark_Middle_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算基于业绩比较基准中枢的七日年化收益率计算波动率
        :return: DataFrame, 基于业绩比较基准中枢的七日年化收益率计算的波动率，index是日期序列，columns包含了22列结果：
            ['seven_day_volatility_benchmark_middle', 'month_volatility_benchmark_middle',
             'quarter_volatility_benchmark_middle', 'half_volatility_benchmark_middle',
             'one_year_volatility_benchmark_middle', 'two_year_volatility_benchmark_middle',
             'three_year_volatility_benchmark_middle',  'this_month_volatility_benchmark_middle',
             'this_quarter_volatility_benchmark_middle', 'this_year_volatility_benchmark_middle',
             'establishment_volatility_benchmark_middle']
        """
        # 如果没有读取过
        if 'volatility_benchmark_middle_seven_day_basis' not in self.read_dict.keys():
            # 读取业绩比较基准7日年化单利收益率
            seven_day_annualized_simple_return_benchmark_middle = self.Calculate_Seven_Day_Annualized_Simple_Return_Benchmark_Middle()
            # 计算基于业绩比较基准中枢的七日年化收益率计算波动率
            volatility_benchmark_middle_seven_day_basis = Benchmark_Middle_module.Calculate_Volatility_Benchmark_Middle_Seven_Day_Basis(
                db_info=self,
                seven_day_annualized_simple_return_benchmark_middle=seven_day_annualized_simple_return_benchmark_middle)
            # 设置属性
            setattr(self, 'volatility_benchmark_middle_seven_day_basis',
                    volatility_benchmark_middle_seven_day_basis)
            # 添加解释
            self.data_dict[
                'volatility_benchmark_middle_seven_day_basis'] = '基于业绩比较基准中枢的七日年化收益率计算波动率，一共{}条数据'.format(
                0 if volatility_benchmark_middle_seven_day_basis is None else len(
                    volatility_benchmark_middle_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'volatility_benchmark_middle_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：基于业绩比较基准中枢的七日年化收益率计算波动率')
        return self.volatility_benchmark_middle_seven_day_basis

    def Calculate_Downward_Volatility_Benchmark_Middle_Seven_Day_Basis(self) -> pd.DataFrame:
        """
        计算基于业绩比较基准中枢的七日年化收益率计算下行波动率
        :return: DataFrame, 基于业绩比较基准中枢的七日年化收益率计算的下行波动率，index是日期序列，columns包含了22列结果：
            ['seven_day_downward_volatility_benchmark_middle', 'month_downward_volatility_benchmark_middle',
             'quarter_downward_volatility_benchmark_middle', 'half_downward_volatility_benchmark_middle',
             'one_year_downward_volatility_benchmark_middle', 'two_year_downward_volatility_benchmark_middle',
             'three_year_downward_volatility_benchmark_middle',  'this_month_downward_volatility_benchmark_middle',
             'this_quarter_downward_volatility_benchmark_middle', 'this_year_downward_volatility_benchmark_middle',
             'establishment_downward_volatility_benchmark_middle']
        """
        # 如果没有读取过
        if 'downward_volatility_benchmark_middle_seven_day_basis' not in self.read_dict.keys():
            # 读取业绩比较基准7日年化单利收益率
            seven_day_annualized_simple_return_benchmark_middle = self.Calculate_Seven_Day_Annualized_Simple_Return_Benchmark_Middle()
            # 计算基于业绩比较基准中枢的七日年化收益率计算的下行波动率
            downward_volatility_benchmark_middle_seven_day_basis = Benchmark_Middle_module.Calculate_Downward_Volatility_Benchmark_Middle_Seven_Day_Basis(
                db_info=self,
                seven_day_annualized_simple_return_benchmark_middle=seven_day_annualized_simple_return_benchmark_middle)
            # 设置属性
            setattr(self, 'downward_volatility_benchmark_middle_seven_day_basis',
                    downward_volatility_benchmark_middle_seven_day_basis)
            # 添加解释
            self.data_dict[
                'downward_volatility_benchmark_middle_seven_day_basis'] = '基于业绩比较基准中枢的七日年化收益率计算的下行波动率，一共{}条数据'.format(
                0 if downward_volatility_benchmark_middle_seven_day_basis is None else len(
                    downward_volatility_benchmark_middle_seven_day_basis))
            # 添加确认信息
            self.read_dict.update({'downward_volatility_benchmark_middle_seven_day_basis': True})
            # 显示结果
            if self.show:
                print('已计算：基于业绩比较基准中枢的七日年化收益率计算的下行波动率')
        return self.downward_volatility_benchmark_middle_seven_day_basis

    def Calculate_Overcome_Benchmark_Ratio(self) -> pd.DataFrame:
        """
        计算年化单利每日收益率与业绩比较基准相比的胜率
        :return: DataFrame, index是日期序列，和daily_growth一致
            columns包含了33列结果：
            ['seven_day_overcome_benchmark_lower_ratio', 'seven_day_overcome_benchmark_upper_ratio',
             'seven_day_overcome_benchmark_middle_ratio', 'month_overcome_benchmark_lower_ratio',
             'month_overcome_benchmark_upper_ratio', 'month_overcome_benchmark_middle_ratio',
             'quarter_overcome_benchmark_lower_ratio', 'quarter_overcome_benchmark_upper_ratio',
             'quarter_overcome_benchmark_middle_ratio', 'half_overcome_benchmark_lower_ratio',
             'half_overcome_benchmark_upper_ratio', 'half_overcome_benchmark_middle_ratio',
             'one_year_overcome_benchmark_lower_ratio', 'one_year_overcome_benchmark_upper_ratio',
             'one_year_overcome_benchmark_middle_ratio', 'two_year_overcome_benchmark_lower_ratio',
             'two_year_overcome_benchmark_upper_ratio', 'two_year_overcome_benchmark_middle_ratio',
             'three_year_overcome_benchmark_lower_ratio', 'three_year_overcome_benchmark_upper_ratio',
             'three_year_overcome_benchmark_middle_ratio', 'this_month_overcome_benchmark_lower_ratio',
             'this_month_overcome_benchmark_upper_ratio', 'this_month_overcome_benchmark_middle_ratio',
             'this_quarter_overcome_benchmark_lower_ratio', 'this_quarter_overcome_benchmark_upper_ratio',
             'this_quarter_overcome_benchmark_middle_ratio', 'this_year_overcome_benchmark_lower_ratio',
             'this_year_overcome_benchmark_upper_ratio', 'this_year_overcome_benchmark_middle_ratio',
             'establishment_overcome_benchmark_lower_ratio', 'establishment_overcome_benchmark_upper_ratio',
             'establishment_overcome_benchmark_middle_ratio', ]
        """
        # 如果没有读取过
        if 'overcome_benchmark_ratio' not in self.read_dict.keys():
            # 读取每日增长率
            interpolate_net_value, daily_growth = self.Calculate_Interpolate_Net_Value_Daily_Growth()
            # 读取业绩比较基准的每日增长率
            daily_growth_benchmark = self.Calculate_Daily_Growth_Benchmark()
            # 计算年化单利每日收益率与业绩比较基准相比的胜率
            overcome_benchmark_ratio = Overcome_Benchmark_Ratio_module.Calculate_Overcome_Benchmark_Ratio(
                db_info=self, daily_growth=daily_growth, daily_growth_benchmark=daily_growth_benchmark)
            # 设置属性
            setattr(self, 'overcome_benchmark_ratio', overcome_benchmark_ratio)
            # 添加解释
            self.data_dict['overcome_benchmark_ratio'] = \
                '年化单利每日收益率与业绩比较基准相比的胜率，一共{}条数据'.format(
                    0 if overcome_benchmark_ratio is None else len(overcome_benchmark_ratio))
            # 添加确认信息
            self.read_dict.update({'overcome_benchmark_ratio': True})
            # 显示结果
            if self.show:
                print('已计算：年化单利每日收益率与业绩比较基准相比的胜率')
        return self.overcome_benchmark_ratio

    def Calculate_Open_Period_Overcome_Benchmark_Ratio(self) -> pd.DataFrame:
        """
        计算投资周期产品战胜业绩比较基准的胜率
        :return: pd.DataFrame, 胜率数据，包含以下列：
            'period_start_date', 'period_end_date',
            'period_overcome_benchmark_lower_ratio',
            'period_overcome_benchmark_upper_ratio',
            'period_overcome_benchmark_middle_ratio'
        """
        # 如果没有读取过
        if 'open_period_overcome_benchmark_ratio' not in self.read_dict.keys():
            # 读取每日增长率
            interpolate_net_value, daily_growth = self.Calculate_Interpolate_Net_Value_Daily_Growth()
            # 读取业绩比较基准的每日增长率
            daily_growth_benchmark = self.Calculate_Daily_Growth_Benchmark()
            # 计算投资周期产品战胜业绩比较基准的胜率
            open_period_overcome_benchmark_ratio = Overcome_Benchmark_Ratio_module.Calculate_Open_Period_Overcome_Benchmark_Ratio(
                db_info=self, daily_growth=daily_growth, daily_growth_benchmark=daily_growth_benchmark)
            # 设置属性
            setattr(self, 'open_period_overcome_benchmark_ratio', open_period_overcome_benchmark_ratio)
            # 添加解释
            self.data_dict['open_period_overcome_benchmark_ratio'] = \
                '投资周期产品战胜业绩比较基准的胜率，一共{}条数据'.format(
                    0 if open_period_overcome_benchmark_ratio is None else len(
                        open_period_overcome_benchmark_ratio))
            # 添加确认信息
            self.read_dict.update({'open_period_overcome_benchmark_ratio': True})
            # 显示结果
            if self.show:
                print('已计算：投资周期产品战胜业绩比较基准的胜率')
        return self.open_period_overcome_benchmark_ratio

    def Calculate_Net_Value_Under_One_Ratio(self) -> pd.DataFrame:
        """
        计算破净率，这里的破净率是指，统计周期内披露的净值小于1的数量，除以统计周期内披露的净值数量
        :return: DataFrame, index是日期序列，和daily_growth一致
            columns包含了11列结果：
            ['seven_day_net_value_under_one_ratio', 'seven_day_accumulated_net_value_under_one_ratio',
                   'month_net_value_under_one_ratio', 'month_accumulated_net_value_under_one_ratio',
                   'quarter_net_value_under_one_ratio', 'quarter_accumulated_net_value_under_one_ratio',
                   'half_net_value_under_one_ratio', 'half_accumulated_net_value_under_one_ratio',
                   'one_year_net_value_under_one_ratio', 'one_year_accumulated_net_value_under_one_ratio',
                   'two_year_net_value_under_one_ratio', 'two_year_accumulated_net_value_under_one_ratio',
                   'three_year_net_value_under_one_ratio', 'three_year_accumulated_net_value_under_one_ratio',
                   'this_month_net_value_under_one_ratio', 'this_month_accumulated_net_value_under_one_ratio',
                   'this_quarter_net_value_under_one_ratio', 'this_quarter_accumulated_net_value_under_one_ratio',
                   'this_year_net_value_under_one_ratio', 'this_year_accumulated_net_value_under_one_ratio',
                   'establishment_net_value_under_one_ratio', 'establishment_accumulated_net_value_under_one_ratio',]
        """
        # 如果没有读取过
        if 'net_value_under_one_ratio' not in self.read_dict.keys():
            # 读取合并后的净值
            combined_net_value = self.Calculate_Combined_Net_Value()
            # 计算投资周期产品战胜业绩比较基准的胜率
            net_value_under_one_ratio = Net_Value_Under_One_Ratio_module.Calculate_Net_Value_Under_One_Ratio(
                combined_net_value=combined_net_value)
            # 设置属性
            setattr(self, 'net_value_under_one_ratio', net_value_under_one_ratio)
            # 添加解释
            self.data_dict['net_value_under_one_ratio'] = '破净率，一共{}条数据'.format(
                0 if net_value_under_one_ratio is None else len(net_value_under_one_ratio))
            # 添加确认信息
            self.read_dict.update({'net_value_under_one_ratio': True})
            # 显示结果
            if self.show:
                print('已计算：破净率')
        return self.net_value_under_one_ratio

    def Calculate_Open_Period_Net_Value_Under_One_Ratio(self) -> pd.DataFrame:
        """
        计算投资周期产品的破净率
        :return: DataFrame, 投资周期净值破净率，一共是4列
                    'period_start_date', 'period_end_date',
                    'period_net_value_under_one_ratio',
                    'period_accumulated_net_value_under_one_ratio'
        """
        # 如果没有读取过
        if 'open_period_net_value_under_one_ratio' not in self.read_dict.keys():
            # 读取合并后的净值
            combined_net_value = self.Calculate_Combined_Net_Value()
            # 计算投资周期产品战胜业绩比较基准的胜率
            open_period_net_value_under_one_ratio = Net_Value_Under_One_Ratio_module.Calculate_Open_Period_Net_Value_Under_One_Ratio(
                db_info=self, combined_net_value=combined_net_value)
            # 设置属性
            setattr(self, 'open_period_net_value_under_one_ratio', open_period_net_value_under_one_ratio)
            # 添加解释
            self.data_dict['open_period_net_value_under_one_ratio'] = '投资周期产品的破净率，一共{}条数据'.format(
                0 if open_period_net_value_under_one_ratio is None else len(open_period_net_value_under_one_ratio))
            # 添加确认信息
            self.read_dict.update({'open_period_net_value_under_one_ratio': True})
            # 显示结果
            if self.show:
                print('已计算：投资周期产品的破净率')
        return self.open_period_net_value_under_one_ratio

    def Create_Daily_Growth_Table(self) -> pd.DataFrame:
        """
        创建每日增长率表格
        :return: DataFrame, 每日增长率表，index是日期，
            columns包含['product_id', 'calculate_date', 'daily_growth',
                        'daily_growth_benchmark_lower', 'daily_growth_benchmark_upper',
                        'valid', 'create_time', 'update_time']
        """
        # 如果每日增长率表格没有读取
        if 'daily_growth_table' not in self.read_dict.keys():
            # 获取产品的每日增长率和插值净值
            interpolate_net_value, daily_growth = self.Calculate_Interpolate_Net_Value_Daily_Growth()
            # 获取业绩比较基准的每日增长率
            daily_growth_benchmark = self.Calculate_Daily_Growth_Benchmark()
            # 计算每日增长率表
            daily_growth_table = Create_Table_module.Create_Daily_Growth_Table(
                db_info=self, daily_growth=daily_growth, daily_growth_benchmark=daily_growth_benchmark)
            # 设置属性
            setattr(self, 'daily_growth_table', daily_growth_table)
            # 添加解释
            self.data_dict['daily_growth_table'] = '每日增长率表，一共{}条数据'.format(
                0 if daily_growth_table is None else len(daily_growth_table))
            # 添加确认信息
            self.read_dict.update({'daily_growth_table': True})
            # 显示结果
            if self.show:
                print('已计算：每日增长率表格')
        return self.daily_growth_table

    def Create_Interpolate_Net_Value_Table(self) -> pd.DataFrame:
        """
        获取插值净值表
        :return: DataFrame, 插值净值表，index是日期，
            columns包含['product_id', 'calculate_date', 'interpolate_net_value',
                        'interpolate_accumulated_net_value', 'interpolate_net_value_benchmark_lower',
                        'interpolate_net_value_benchmark_upper', 'valid', 'create_time', 'update_time']
        """
        # 如果没有读取过
        if 'interpolate_net_value_table' not in self.read_dict.keys():
            # 读取插值后的净值和每日增长率
            interpolate_net_value, daily_growth = self.Calculate_Interpolate_Net_Value_Daily_Growth()
            # 读取业绩比较基准的插值结果
            interpolate_net_value_benchmark = self.Calculate_Interpolate_Net_Value_Benchmark()
            # 创建插值净值表
            interpolate_net_value_table = Create_Table_module.Create_Interpolate_Net_Value_Table(
                db_info=self, interpolate_net_value=interpolate_net_value,
                interpolate_net_value_benchmark=interpolate_net_value_benchmark)
            # 设置属性
            setattr(self, 'interpolate_net_value_table', interpolate_net_value_table)
            # 添加解释
            self.data_dict['interpolate_net_value_table'] = '插值净值表，一共{}条数据'.format(
                0 if interpolate_net_value_table is None else len(interpolate_net_value_table))
            # 添加确认信息
            self.read_dict.update({'interpolate_net_value_table': True})
            # 显示结果
            if self.show:
                print('已计算：插值净值表')
        return self.interpolate_net_value_table

    def Create_Accumulated_Return_Table(self) -> pd.DataFrame:
        """
        获取累计收益率表
        :return: DataFrame, 累计收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['accumulated_return',
                    'accumulated_return_benchmark_lower',
                    'accumulated_return_benchmark_upper',
                    'accumulated_return_below_benchmark_lower',
                    'accumulated_return_benchmark_lower_deviation',
                    'accumulated_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'accumulated_return_table' not in self.read_dict.keys():
            # 读取累计收益率
            accumulated_return = self.Calculate_Accumulated_Return()
            # 读取业绩比较基准的每日增长率和累计收益率
            accumulated_return_benchmark = self.Calculate_Accumulated_Return_Benchmark()
            # 创建累计收益率表
            accumulated_return_table = Create_Table_module.Create_Accumulated_Return_Table(
                db_info=self, accumulated_return=accumulated_return,
                accumulated_return_benchmark=accumulated_return_benchmark)
            # 设置属性
            setattr(self, 'accumulated_return_table', accumulated_return_table)
            # 添加解释
            self.data_dict['accumulated_return_table'] = '累计收益率表，一共{}条数据'.format(
                0 if accumulated_return_table is None else len(accumulated_return_table))
            # 添加确认信息
            self.read_dict.update({'accumulated_return_table': True})
            # 显示结果
            if self.show:
                print('已计算：累计收益率表')
        return self.accumulated_return_table

    def Create_Annualized_Simple_Return_Table(self) -> pd.DataFrame:
        """
        获取年化单利收益率表
        :return: DataFrame, 年化单利收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_simple_return',
                    'annualized_simple_return_benchmark_lower',
                    'annualized_simple_return_benchmark_upper',
                    'annualized_simple_return_below_benchmark_lower',
                    'annualized_simple_return_benchmark_lower_deviation',
                    'annualized_simple_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'annualized_simple_return_table' not in self.read_dict.keys():
            # 读取年化单利收益率
            annualized_simple_return = self.Calculate_Annualized_Simple_Return()
            # 读取业绩比较基准的年化单利收益率
            annualized_simple_return_benchmark = self.Calculate_Annualized_Simple_Return_Benchmark()
            # 创建年化单利收益率表
            annualized_simple_return_table = Create_Table_module.Create_Annualized_Simple_Return_Table(
                db_info=self, annualized_simple_return=annualized_simple_return,
                annualized_simple_return_benchmark=annualized_simple_return_benchmark)
            # 设置属性
            setattr(self, 'annualized_simple_return_table', annualized_simple_return_table)
            # 添加解释
            self.data_dict['annualized_simple_return_table'] = '年化单利收益率表，一共{}条数据'.format(
                0 if annualized_simple_return_table is None else len(annualized_simple_return_table))
            # 添加确认信息
            self.read_dict.update({'annualized_simple_return_table': True})
            # 显示结果
            if self.show:
                print('已计算：年化单利收益率表')
        return self.annualized_simple_return_table

    def Create_Annualized_Compound_Return_Table(self) -> pd.DataFrame:
        """
        获取年化复利收益率表
        :return: DataFrame, 年化复利收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_compound_return',
                    'annualized_compound_return_benchmark_lower',
                    'annualized_compound_return_benchmark_upper',
                    'annualized_compound_return_below_benchmark_lower',
                    'annualized_compound_return_benchmark_lower_deviation',
                    'annualized_compound_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'annualized_compound_return_table' not in self.read_dict.keys():
            # 读取年化复利收益率
            annualized_compound_return = self.Calculate_Annualized_Compound_Return()
            # 读取业绩比较基准的年化复利收益率
            annualized_compound_return_benchmark = self.Calculate_Annualized_Compound_Return_Benchmark()
            # 创建年化复利收益率表
            annualized_compound_return_table = Create_Table_module.Create_Annualized_Compound_Return_Table(
                db_info=self, annualized_compound_return=annualized_compound_return,
                annualized_compound_return_benchmark=annualized_compound_return_benchmark)
            # 设置属性
            setattr(self, 'annualized_compound_return_table', annualized_compound_return_table)
            # 添加解释
            self.data_dict['annualized_compound_return_table'] = '年化复利收益率表，一共{}条数据'.format(
                0 if annualized_compound_return_table is None else len(annualized_compound_return_table))
            # 添加确认信息
            self.read_dict.update({'annualized_compound_return_table': True})
            # 显示结果
            if self.show:
                print('已计算：年化复利收益率表')
        return self.annualized_compound_return_table

    def Create_Annualized_Daily_Return_Table(self) -> pd.DataFrame:
        """
        创建每日年化收益率表
        :return: DataFrame, 每日年化收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_simple_daily_return',
                    'annualized_simple_daily_return_benchmark_lower',
                    'annualized_simple_daily_return_benchmark_upper',
                    'annualized_simple_daily_return_benchmark_middle',
                    'annualized_simple_daily_return_below_benchmark_lower',
                    'annualized_simple_daily_return_below_benchmark_upper',
                    'annualized_simple_daily_return_below_benchmark_middle',
                    'annualized_simple_daily_return_benchmark_lower_deviation',
                    'annualized_simple_daily_return_benchmark_upper_deviation',
                    'annualized_simple_daily_return_benchmark_middle_deviation',
                    'annualized_compound_daily_return',
                    'annualized_compound_daily_return_benchmark_lower',
                    'annualized_compound_daily_return_benchmark_upper',
                    'annualized_compound_daily_return_benchmark_middle',
                    'annualized_compound_daily_return_below_benchmark_lower',
                    'annualized_compound_daily_return_below_benchmark_upper',
                    'annualized_compound_daily_return_below_benchmark_middle',
                    'annualized_compound_daily_return_benchmark_lower_deviation',
                    'annualized_compound_daily_return_benchmark_upper_deviation',
                    'annualized_compound_daily_return_benchmark_middle_deviation',]
            分别对应的是单利和复利的每日年化收益率，与业绩比较基准下限、上限、中枢来对比
        """
        # 如果没有读取过
        if 'annualized_daily_return_table' not in self.read_dict.keys():
            # 读取每日增长率
            interpolate_net_value, daily_growth = self.Calculate_Interpolate_Net_Value_Daily_Growth()
            # 读取业绩比较基准的每日增长率
            daily_growth_benchmark = self.Calculate_Daily_Growth_Benchmark()
            # 创建每日年化收益率表
            annualized_daily_return_table = Create_Table_module.Create_Annualized_Daily_Return_Table(
                db_info=self, daily_growth=daily_growth, daily_growth_benchmark=daily_growth_benchmark)
            # 设置属性
            setattr(self, 'annualized_daily_return_table', annualized_daily_return_table)
            # 添加解释
            self.data_dict['annualized_daily_return_table'] = '每日年化收益率表，一共{}条数据'.format(
                0 if annualized_daily_return_table is None else len(annualized_daily_return_table))
            # 添加确认信息
            self.read_dict.update({'annualized_daily_return_table': True})
            # 显示结果
            if self.show:
                print('已计算：每日年化收益率表')
        return self.annualized_daily_return_table

    def Create_Max_Drawdown_Time_Table(self) -> pd.DataFrame:
        """
        获取年化最大回撤时间表
        :return: DataFrame,  最大回撤时间表，index是日期序列，和daily_growth一致
            列名为['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']，其中**和最大回撤的列名一致
        """
        # 如果没有读取过
        if 'max_drawdown_time_table' not in self.read_dict.keys():
            # 读取最大回撤
            max_drawdown = self.Calculate_Max_Drawdown()
            # 创建最大回撤时间表
            max_drawdown_time_table = Create_Table_module.Create_Max_Drawdown_Time_Table(db_info=self,
                                                                                         max_drawdown=max_drawdown)
            # 设置属性
            setattr(self, 'max_drawdown_time_table', max_drawdown_time_table)
            # 添加解释
            self.data_dict['max_drawdown_time_table'] = '最大回撤时间表，一共{}条数据'.format(
                0 if max_drawdown_time_table is None else len(max_drawdown_time_table))
            # 添加确认信息
            self.read_dict.update({'max_drawdown_time_table': True})
            # 显示结果
            if self.show:
                print('已计算：最大回撤时间表')
        return self.max_drawdown_time_table

    def Create_Max_Drawdown_Table(self) -> pd.DataFrame:
        """
        获取最大回撤表
        :return: DataFrame, 最大回撤表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_daily_return',
                    'annualized_daily_return_benchmark_lower',
                    'annualized_daily_return_benchmark_upper',
                    'annualized_daily_return_below_benchmark_lower',
                    'annualized_daily_return_benchmark_lower_deviation',
                    'annualized_daily_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'max_drawdown_table' not in self.read_dict.keys():
            # 读取最大回撤
            max_drawdown = self.Calculate_Max_Drawdown()
            # 读取业绩比较基准的最大回撤
            max_drawdown_benchmark = self.Calculate_Max_Drawdown_Benchmark()
            # 创建最大回撤表
            max_drawdown_table = Create_Table_module.Create_Max_Drawdown_Table(
                db_info=self, max_drawdown=max_drawdown, max_drawdown_benchmark=max_drawdown_benchmark)
            # 设置属性
            setattr(self, 'max_drawdown_table', max_drawdown_table)
            # 添加解释
            self.data_dict['max_drawdown_table'] = '最大回撤表，一共{}条数据'.format(
                0 if max_drawdown_table is None else len(max_drawdown_table))
            # 添加确认信息
            self.read_dict.update({'max_drawdown_table': True})
            # 显示结果
            if self.show:
                print('已计算：最大回撤表')
        return self.max_drawdown_table

    def Create_Volatility_Seven_Day_Basis_Table(self) -> pd.DataFrame:
        """
        计算波动率表
        return: DataFrame, 7日年化单利收益率为基础的波动率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_daily_return',
                    'annualized_daily_return_benchmark_lower',
                    'annualized_daily_return_benchmark_upper',
                    'annualized_daily_return_below_benchmark_lower',
                    'annualized_daily_return_benchmark_lower_deviation',
                    'annualized_daily_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'volatility_seven_day_basis_table' not in self.read_dict.keys():
            # 读取波动率
            volatility_seven_day_basis = self.Calculate_Volatility_Seven_Day_Basis()
            # 读取业绩比较基准的波动率
            volatility_benchmark_seven_day_basis = self.Calculate_Volatility_Benchmark_Seven_Day_Basis()
            # 创建波动率表
            volatility_seven_day_basis_table = Create_Table_module.Create_Volatility_Seven_Day_Basis_Table(
                db_info=self, volatility_seven_day_basis=volatility_seven_day_basis,
                volatility_benchmark_seven_day_basis=volatility_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'volatility_seven_day_basis_table', volatility_seven_day_basis_table)
            # 添加解释
            self.data_dict['volatility_seven_day_basis_table'] = '波动率表，一共{}条数据'.format(
                0 if volatility_seven_day_basis_table is None else len(volatility_seven_day_basis_table))
            # 添加确认信息
            self.read_dict.update({'volatility_seven_day_basis_table': True})
            # 显示结果
            if self.show:
                print('已计算：波动率表')
        return self.volatility_seven_day_basis_table

    def Create_Downward_Volatility_Seven_Day_Basis_Table(self) -> pd.DataFrame:
        """
        创建下行波动率表
        :return: DataFrame, 7日年化单利收益率为基础的下行波动率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_daily_return',
                    'annualized_daily_return_benchmark_lower',
                    'annualized_daily_return_benchmark_upper',
                    'annualized_daily_return_below_benchmark_lower',
                    'annualized_daily_return_benchmark_lower_deviation',
                    'annualized_daily_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'downward_volatility_seven_day_basis_table' not in self.read_dict.keys():
            # 读取下行波动率
            downward_volatility_seven_day_basis = self.Calculate_Downward_Volatility_Seven_Day_Basis()
            # 读取业绩比较基准的下行波动率
            downward_volatility_benchmark_seven_day_basis = self.Calculate_Downward_Volatility_Benchmark_Seven_Day_Basis()
            # 创建下行波动率表
            downward_volatility_seven_day_basis_table = Create_Table_module.Create_Downward_Volatility_Seven_Day_Basis_Table(
                db_info=self, downward_volatility_seven_day_basis=downward_volatility_seven_day_basis,
                downward_volatility_benchmark_seven_day_basis=downward_volatility_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'downward_volatility_seven_day_basis_table', downward_volatility_seven_day_basis_table)
            # 添加解释
            self.data_dict['downward_volatility_seven_day_basis_table'] = '下行波动率表，一共{}条数据'.format(
                0 if downward_volatility_seven_day_basis_table is None else len(
                    downward_volatility_seven_day_basis_table))
            # 添加确认信息
            self.read_dict.update({'downward_volatility_seven_day_basis_table': True})
            # 显示结果
            if self.show:
                print('已计算：下行波动率表')
        return self.downward_volatility_seven_day_basis_table

    def Create_Skewness_Seven_Day_Basis_Table(self) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        创建偏度表
        :return: DataFrame, 7日年化单利收益率为基础的偏度表，index是日期，
             columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['skewness_seven_day_basis',
                    'skewness_seven_day_basis_benchmark_lower',
                    'skewness_seven_day_basis_benchmark_upper',
                    'skewness_seven_day_basis_below_benchmark_lower',
                    'skewness_seven_day_basis_benchmark_lower_deviation',
                    'skewness_seven_day_basis_benchmark_upper_deviation']
            分别对应的是表1：近7日、近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'skewness_seven_day_basis_table1' not in self.read_dict.keys() \
                or 'skewness_seven_day_basis_table2' not in self.read_dict.keys() \
                or 'skewness_seven_day_basis_table3' not in self.read_dict.keys():
            # 读取偏度
            skewness_seven_day_basis = self.Calculate_Skewness_Seven_Day_Basis()
            # 读取业绩比较基准的偏度
            skewness_benchmark_seven_day_basis = self.Calculate_Skewness_Benchmark_Seven_Day_Basis()
            # 创建偏度表
            skewness_seven_day_basis_table1, skewness_seven_day_basis_table2, skewness_seven_day_basis_table3 = Create_Table_module.Create_Skewness_Seven_Day_Basis_Table(
                db_info=self, skewness_seven_day_basis=skewness_seven_day_basis,
                skewness_benchmark_seven_day_basis=skewness_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'skewness_seven_day_basis_table1', skewness_seven_day_basis_table1)
            setattr(self, 'skewness_seven_day_basis_table2', skewness_seven_day_basis_table2)
            setattr(self, 'skewness_seven_day_basis_table3', skewness_seven_day_basis_table3)
            # 添加解释
            self.data_dict['skewness_seven_day_basis_table1'] = '偏度表1，一共{}条数据'.format(
                0 if skewness_seven_day_basis_table1 is None else len(skewness_seven_day_basis_table1))
            self.data_dict['skewness_seven_day_basis_table2'] = '偏度表2，一共{}条数据'.format(
                0 if skewness_seven_day_basis_table2 is None else len(skewness_seven_day_basis_table2))
            self.data_dict['skewness_seven_day_basis_table3'] = '偏度表3，一共{}条数据'.format(
                0 if skewness_seven_day_basis_table3 is None else len(skewness_seven_day_basis_table3))
            # 添加确认信息
            self.read_dict.update({'skewness_seven_day_basis_table1': True})
            self.read_dict.update({'skewness_seven_day_basis_table2': True})
            self.read_dict.update({'skewness_seven_day_basis_table3': True})
            # 显示结果
            if self.show:
                print('已计算：偏度表1-3')
        return self.skewness_seven_day_basis_table1, self.skewness_seven_day_basis_table2, self.skewness_seven_day_basis_table3

    def Create_Kurtosis_Seven_Day_Basis_Table(self) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        创建峰度表
        :return: DataFrame, 7日年化单利收益率为基础的峰度表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['kurtosis_seven_day_basis',
                    'kurtosis_seven_day_basis_benchmark_lower',
                    'kurtosis_seven_day_basis_benchmark_upper',
                    'kurtosis_seven_day_basis_below_benchmark_lower',
                    'kurtosis_seven_day_basis_benchmark_lower_deviation',
                    'kurtosis_seven_day_basis_benchmark_upper_deviation']
            分别对应的是表1：近7日、近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'kurtosis_seven_day_basis_table1' not in self.read_dict.keys() \
                or 'kurtosis_seven_day_basis_table2' not in self.read_dict.keys() \
                or 'kurtosis_seven_day_basis_table3' not in self.read_dict.keys():
            # 读取峰度
            kurtosis_seven_day_basis = self.Calculate_Kurtosis_Seven_Day_Basis()
            # 读取业绩比较基准的峰度
            kurtosis_benchmark_seven_day_basis = self.Calculate_Kurtosis_Benchmark_Seven_Day_Basis()
            # 创建峰度表
            kurtosis_seven_day_basis_table1, kurtosis_seven_day_basis_table2, kurtosis_seven_day_basis_table3 = Create_Table_module.Create_Kurtosis_Seven_Day_Basis_Table(
                db_info=self, kurtosis_seven_day_basis=kurtosis_seven_day_basis,
                kurtosis_benchmark_seven_day_basis=kurtosis_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'kurtosis_seven_day_basis_table1', kurtosis_seven_day_basis_table1)
            setattr(self, 'kurtosis_seven_day_basis_table2', kurtosis_seven_day_basis_table2)
            setattr(self, 'kurtosis_seven_day_basis_table3', kurtosis_seven_day_basis_table3)
            # 添加解释
            self.data_dict['kurtosis_seven_day_basis_table1'] = '峰度表1，一共{}条数据'.format(
                0 if kurtosis_seven_day_basis_table1 is None else len(kurtosis_seven_day_basis_table1))
            self.data_dict['kurtosis_seven_day_basis_table2'] = '峰度表2，一共{}条数据'.format(
                0 if kurtosis_seven_day_basis_table2 is None else len(kurtosis_seven_day_basis_table2))
            self.data_dict['kurtosis_seven_day_basis_table3'] = '峰度表3，一共{}条数据'.format(
                0 if kurtosis_seven_day_basis_table3 is None else len(kurtosis_seven_day_basis_table3))
            # 添加确认信息
            self.read_dict.update({'kurtosis_seven_day_basis_table1': True})
            self.read_dict.update({'kurtosis_seven_day_basis_table2': True})
            self.read_dict.update({'kurtosis_seven_day_basis_table3': True})
            # 显示结果
            if self.show:
                print('已计算：峰度表1-3')
        return self.kurtosis_seven_day_basis_table1, self.kurtosis_seven_day_basis_table2, self.kurtosis_seven_day_basis_table3

    def Create_Sharpe_Seven_Day_Basis_Table(self) -> pd.DataFrame:
        """
        创建夏普比率表
        :return: DataFrame, 7日年化单利收益率为基础的夏普比率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['sharpe',
                    'sharpe_benchmark_lower',
                    'sharpe_benchmark_upper',
                    'sharpe_below_benchmark_lower',
                    'sharpe_benchmark_lower_deviation',
                    'sharpe_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'sharpe_seven_day_basis_table' not in self.read_dict.keys():
            # 读取夏普比率
            sharpe_seven_day_basis = self.Calculate_Sharpe_Seven_Day_Basis()
            # 读取业绩比较基准的夏普比率
            sharpe_benchmark_seven_day_basis = self.Calculate_Sharpe_Benchmark_Seven_Day_Basis()
            # 创建夏普比率表
            sharpe_seven_day_basis_table = Create_Table_module.Create_Sharpe_Seven_Day_Basis_Table(
                db_info=self, sharpe_seven_day_basis=sharpe_seven_day_basis,
                sharpe_benchmark_seven_day_basis=sharpe_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'sharpe_seven_day_basis_table', sharpe_seven_day_basis_table)
            # 添加解释
            self.data_dict['sharpe_seven_day_basis_table'] = '夏普比率表，一共{}条数据'.format(
                0 if sharpe_seven_day_basis_table is None else len(
                    sharpe_seven_day_basis_table))
            # 添加确认信息
            self.read_dict.update({'sharpe_seven_day_basis_table': True})
            # 显示结果
            if self.show:
                print('已计算：夏普比率表')
        return self.sharpe_seven_day_basis_table

    def Create_Sortino_Seven_Day_Basis_Table(self) -> pd.DataFrame:
        """
        创建索提诺比率表
        :return:DataFrame, 7日年化单利收益率为基础的索提诺比率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['sortino',
                    'sortino_benchmark_lower',
                    'sortino_benchmark_upper',
                    'sortino_below_benchmark_lower',
                    'sortino_benchmark_lower_deviation',
                    'sortino_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'sortino_seven_day_basis_table' not in self.read_dict.keys():
            # 读取索提诺比率
            sortino_seven_day_basis = self.Calculate_Sortino_Seven_Day_Basis()
            # 读取业绩比较基准的索提诺比率
            sortino_benchmark_seven_day_basis = self.Calculate_Sortino_Benchmark_Seven_Day_Basis()
            # 创建索提诺比率表
            sortino_seven_day_basis_table = Create_Table_module.Create_Sortino_Seven_Day_Basis_Table(
                db_info=self, sortino_seven_day_basis=sortino_seven_day_basis,
                sortino_benchmark_seven_day_basis=sortino_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'sortino_seven_day_basis_table', sortino_seven_day_basis_table)
            # 添加解释
            self.data_dict['sortino_seven_day_basis_table'] = '索提诺比率表，一共{}条数据'.format(
                0 if sortino_seven_day_basis_table is None else len(
                    sortino_seven_day_basis_table))
            # 添加确认信息
            self.read_dict.update({'sortino_seven_day_basis_table': True})
            # 显示结果
            if self.show:
                print('已计算：索提诺比率表')
        return self.sortino_seven_day_basis_table

    def Create_Calmar_Seven_Day_Basis_Table(self) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        计算卡玛比率
        :return: DataFrame, 7日年化单利收益率为基础的索提诺比率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['calmar',
                    'calmar_benchmark_lower',
                    'calmar_benchmark_upper',
                    'calmar_below_benchmark_lower',
                    'calmar_benchmark_lower_deviation',
                    'calmar_benchmark_upper_deviation']
            分别对应的是表1：近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'calmar_seven_day_basis_table1' not in self.read_dict.keys() \
                or 'calmar_seven_day_basis_table2' not in self.read_dict.keys() \
                or 'calmar_seven_day_basis_table3' not in self.read_dict.keys():
            # 读取卡码比率
            calmar_seven_day_basis = self.Calculate_Calmar_Seven_Day_Basis()
            # 读取业绩比较基准的卡码比率
            calmar_benchmark_seven_day_basis = self.Calculate_Calmar_Benchmark_Seven_Day_Basis()
            # 创建卡码比率表
            calmar_seven_day_basis_table1, calmar_seven_day_basis_table2, calmar_seven_day_basis_table3 = \
                Create_Table_module.Create_Calmar_Seven_Day_Basis_Table(
                    db_info=self, calmar_seven_day_basis=calmar_seven_day_basis,
                    calmar_benchmark_seven_day_basis=calmar_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'calmar_seven_day_basis_table1', calmar_seven_day_basis_table1)
            setattr(self, 'calmar_seven_day_basis_table2', calmar_seven_day_basis_table2)
            setattr(self, 'calmar_seven_day_basis_table3', calmar_seven_day_basis_table3)
            # 添加解释
            self.data_dict['calmar_seven_day_basis_table1'] = '卡码比率表1，一共{}条数据'.format(
                0 if calmar_seven_day_basis_table1 is None else len(calmar_seven_day_basis_table1))
            self.data_dict['calmar_seven_day_basis_table2'] = '卡码比率表2，一共{}条数据'.format(
                0 if calmar_seven_day_basis_table2 is None else len(calmar_seven_day_basis_table2))
            self.data_dict['calmar_seven_day_basis_table3'] = '卡码比率表3，一共{}条数据'.format(
                0 if calmar_seven_day_basis_table3 is None else len(calmar_seven_day_basis_table3))
            # 添加确认信息
            self.read_dict.update({'calmar_seven_day_basis_table1': True})
            self.read_dict.update({'calmar_seven_day_basis_table2': True})
            self.read_dict.update({'calmar_seven_day_basis_table3': True})
            # 显示结果
            if self.show:
                print('已计算：卡码比率表1-3')
        return self.calmar_seven_day_basis_table1, self.calmar_seven_day_basis_table2, self.calmar_seven_day_basis_table3

    def Create_Before_Fixed_Fee_Accumulated_Return_Table(self) -> pd.DataFrame:
        """
        创建固定费用前累计收益率表
        :return: DataFrame, 固定费前累计收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['before_fixed_fee_accumulated_return',
                    'accumulated_return_benchmark_lower',
                    'accumulated_return_benchmark_upper',
                    'before_fixed_fee_accumulated_return_below_benchmark_lower',
                    'before_fixed_fee_accumulated_return_benchmark_lower_deviation',
                    'before_fixed_fee_accumulated_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'before_fixed_fee_accumulated_return_table' not in self.read_dict.keys():
            # 读取固定费前累计收益率
            before_fixed_fee_accumulated_return = self.Calculate_Before_Fixed_Fee_Accumulated_Return()
            # 读取业绩比较基准的累计收益率
            accumulated_return_benchmark = self.Calculate_Accumulated_Return_Benchmark()
            # 创建固定费前累计收益率表
            before_fixed_fee_accumulated_return_table = Create_Table_module.Create_Before_Fixed_Fee_Accumulated_Return_Table(
                db_info=self, before_fixed_fee_accumulated_return=before_fixed_fee_accumulated_return,
                accumulated_return_benchmark=accumulated_return_benchmark)
            # 设置属性
            setattr(self, 'before_fixed_fee_accumulated_return_table', before_fixed_fee_accumulated_return_table)
            # 添加解释
            self.data_dict[
                'before_fixed_fee_accumulated_return_table'] = '固定费前累计收益率表，一共{}条数据'.format(
                0 if before_fixed_fee_accumulated_return_table is None else len(
                    before_fixed_fee_accumulated_return_table))
            # 添加确认信息
            self.read_dict.update({'before_fixed_fee_accumulated_return_table': True})
            # 显示结果
            if self.show:
                print('已计算：固定费前累计收益率表')
        return self.before_fixed_fee_accumulated_return_table

    def Create_Before_Fixed_Fee_Annualized_Simple_Return_Table(self) -> pd.DataFrame:
        """
        创建固定费前年化单利收益率表
        :return: DataFrame, 固定费前年化单利收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['before_fixed_fee_annualized_simple_return',
                    'annualized_simple_return_benchmark_lower',
                    'annualized_simple_return_benchmark_upper',
                    'before_fixed_fee_annualized_simple_return_below_benchmark_lower',
                    'before_fixed_fee_annualized_simple_return_benchmark_lower_deviation',
                    'before_fixed_fee_annualized_simple_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'before_fixed_fee_annualized_simple_return_table' not in self.read_dict.keys():
            # 读取固定费前年化单利收益率
            before_fixed_fee_annualized_simple_return = self.Calculate_Before_Fixed_Fee_Annualized_Simple_Return()
            # 读取业绩比较基准的年化单利收益率
            annualized_simple_return_benchmark = self.Calculate_Annualized_Simple_Return_Benchmark()
            # 创建固定费前年化单利收益率表
            before_fixed_fee_annualized_simple_return_table = Create_Table_module.Create_Before_Fixed_Fee_Annualized_Simple_Return_Table(
                db_info=self, before_fixed_fee_annualized_simple_return=before_fixed_fee_annualized_simple_return,
                annualized_simple_return_benchmark=annualized_simple_return_benchmark)
            # 设置属性
            setattr(self, 'before_fixed_fee_annualized_simple_return_table',
                    before_fixed_fee_annualized_simple_return_table)
            # 添加解释
            self.data_dict[
                'before_fixed_fee_annualized_simple_return_table'] = '固定费前年化单利收益率表，一共{}条数据'.format(
                0 if before_fixed_fee_annualized_simple_return_table is None else len(
                    before_fixed_fee_annualized_simple_return_table))
            # 添加确认信息
            self.read_dict.update({'before_fixed_fee_annualized_simple_return_table': True})
            # 显示结果
            if self.show:
                print('已计算：固定费前年化单利收益率表')
        return self.before_fixed_fee_annualized_simple_return_table

    def Create_Before_Fixed_Fee_Annualized_Compound_Return_Table(self) -> pd.DataFrame:
        """
        创建固定费前年化复利收益率表
        :return: DataFrame, 固定费前年化复利收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['before_fixed_fee_annualized_compound_return',
                    'annualized_compound_return_benchmark_lower',
                    'annualized_compound_return_benchmark_upper',
                    'before_fixed_fee_annualized_compound_return_below_benchmark_lower',
                    'before_fixed_fee_annualized_compound_return_benchmark_lower_deviation',
                    'before_fixed_fee_annualized_compound_return_benchmark_upper_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'before_fixed_fee_annualized_compound_return_table' not in self.read_dict.keys():
            # 读取固定费前年化复利收益率
            before_fixed_fee_annualized_compound_return = self.Calculate_Before_Fixed_Fee_Annualized_Compound_Return()
            # 读取业绩比较基准的年化复利收益率
            annualized_compound_return_benchmark = self.Calculate_Annualized_Compound_Return_Benchmark()
            # 创建固定费前年化复利收益率表
            before_fixed_fee_annualized_compound_return_table = Create_Table_module.Create_Before_Fixed_Fee_Annualized_Compound_Return_Table(
                db_info=self,
                before_fixed_fee_annualized_compound_return=before_fixed_fee_annualized_compound_return,
                annualized_compound_return_benchmark=annualized_compound_return_benchmark)
            # 设置属性
            setattr(self, 'before_fixed_fee_annualized_compound_return_table',
                    before_fixed_fee_annualized_compound_return_table)
            # 添加解释
            self.data_dict[
                'before_fixed_fee_annualized_compound_return_table'] = '固定费前年化复利收益率表，一共{}条数据'.format(
                0 if before_fixed_fee_annualized_compound_return_table is None else len(
                    before_fixed_fee_annualized_compound_return_table))
            # 添加确认信息
            self.read_dict.update({'before_fixed_fee_annualized_compound_return_table': True})
            # 显示结果
            if self.show:
                print('已计算：固定费前年化复利收益率表')
        return self.before_fixed_fee_annualized_compound_return_table

    def Create_Excess_Return_Seven_Day_Basis_Table(self) -> pd.DataFrame:
        """
        创建超额年化收益率表
        :return: DataFrame, 每日超额年化收益率表，index是日期，
            columns包含['product_id', 'calculate_date', 'seven_day_annualized_simple_risk_free_return',
                    'seven_day_annualized_simple_return', 'seven_day_annualized_simple_excess_return',
                    'seven_day_annualized_simple_return_market',
                    'seven_day_annualized_simple_excess_return_market', 'valid', 'create_time', 'update_time']
        """
        # 如果没有读取过
        if 'excess_return_seven_day_basis_table' not in self.read_dict.keys():
            # 读取年化单利收益率
            annualized_simple_return = self.Calculate_Annualized_Simple_Return()
            # 读取业绩比较基准的年化单利收益率
            annualized_simple_return_benchmark = self.Calculate_Annualized_Simple_Return_Benchmark()
            # 读取近7日年化超额收益率
            seven_day_annualized_excess_return = self.Calculate_Seven_Day_Annualized_Excess_Return()
            # 读取市场的近7日年化超额收益率
            seven_day_annualized_simple_excess_return_market = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market()
            # 读取业绩比较基准的近7日年化超额收益率
            seven_day_annualized_simple_excess_return_benchmark = self.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Benchmark()
            # 创建7日年化收益率的超额收益率表
            excess_return_seven_day_basis_table = Create_Table_module.Create_Excess_Return_Seven_Day_Basis_Table(
                db_info=self, annualized_simple_return=annualized_simple_return,
                annualized_simple_return_benchmark=annualized_simple_return_benchmark,
                seven_day_annualized_excess_return=seven_day_annualized_excess_return,
                seven_day_annualized_simple_excess_return_market=seven_day_annualized_simple_excess_return_market,
                seven_day_annualized_simple_excess_return_benchmark=seven_day_annualized_simple_excess_return_benchmark)
            # 设置属性
            setattr(self, 'excess_return_seven_day_basis_table', excess_return_seven_day_basis_table)
            # 添加解释
            self.data_dict[
                'excess_return_seven_day_basis_table'] = '7日年化收益率的超额收益率表，一共{}条数据'.format(
                0 if excess_return_seven_day_basis_table is None else len(
                    excess_return_seven_day_basis_table))
            # 添加确认信息
            self.read_dict.update({'excess_return_seven_day_basis_table': True})
            # 显示结果
            if self.show:
                print('已计算：7日年化收益率的超额收益率表')
        return self.excess_return_seven_day_basis_table

    def Create_Beta_Seven_Day_Basis_Table(self) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        创建beta表
        :return: DataFrame, 7日年化单利收益率为基础的beta指标表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['beta',
                    'beta_benchmark_lower',
                    'beta_benchmark_upper',
                    'beta_below_benchmark_lower',
                    'beta_benchmark_lower_deviation',
                    'beta_benchmark_upper_deviation']
            分别对应的是表1：近7日、近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'beta_seven_day_basis_table1' not in self.read_dict.keys() \
                or 'beta_seven_day_basis_table2' not in self.read_dict.keys() \
                or 'beta_seven_day_basis_table3' not in self.read_dict.keys():
            # 读取beta值
            beta_seven_day_basis = self.Calculate_Beta_Seven_Day_Basis()
            # 读取业绩比较基准的beta值
            beta_benchmark_seven_day_basis = self.Calculate_Beta_Benchmark_Seven_Day_Basis()
            # 创建beta表
            beta_seven_day_basis_table1, beta_seven_day_basis_table2, beta_seven_day_basis_table3 = Create_Table_module.Create_Beta_Seven_Day_Basis_Table(
                db_info=self, beta_seven_day_basis=beta_seven_day_basis,
                beta_benchmark_seven_day_basis=beta_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'beta_seven_day_basis_table1', beta_seven_day_basis_table1)
            setattr(self, 'beta_seven_day_basis_table2', beta_seven_day_basis_table2)
            setattr(self, 'beta_seven_day_basis_table3', beta_seven_day_basis_table3)
            # 添加解释
            self.data_dict['beta_seven_day_basis_table1'] = 'beta表1，一共{}条数据'.format(
                0 if beta_seven_day_basis_table1 is None else len(beta_seven_day_basis_table1))
            self.data_dict['beta_seven_day_basis_table2'] = 'beta表2，一共{}条数据'.format(
                0 if beta_seven_day_basis_table2 is None else len(beta_seven_day_basis_table2))
            self.data_dict['beta_seven_day_basis_table3'] = 'beta表3，一共{}条数据'.format(
                0 if beta_seven_day_basis_table3 is None else len(beta_seven_day_basis_table3))
            # 添加确认信息
            self.read_dict.update({'beta_seven_day_basis_table1': True})
            self.read_dict.update({'beta_seven_day_basis_table2': True})
            self.read_dict.update({'beta_seven_day_basis_table3': True})
            # 显示结果
            if self.show:
                print('已计算：beta表1-3')
        return self.beta_seven_day_basis_table1, self.beta_seven_day_basis_table2, self.beta_seven_day_basis_table3

    def Create_Jensen_Seven_Day_Basis_Table(self) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        创建jensen表
        :return: DataFrame, 7日年化单利收益率为基础的jensen指标表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['jensen',
                    'jensen_benchmark_lower',
                    'jensen_benchmark_upper',
                    'jensen_below_benchmark_lower',
                    'jensen_benchmark_lower_deviation',
                    'jensen_benchmark_upper_deviation']
            分别对应的是表1：近7日、近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'jensen_seven_day_basis_table1' not in self.read_dict.keys() \
                or 'jensen_seven_day_basis_table2' not in self.read_dict.keys() \
                or 'jensen_seven_day_basis_table3' not in self.read_dict.keys():
            # 读取jensen值
            jensen_seven_day_basis = self.Calculate_Jensen_Seven_Day_Basis()
            # 读取业绩比较基准的jensen值
            jensen_benchmark_seven_day_basis = self.Calculate_Jensen_Benchmark_Seven_Day_Basis()
            # 创建jensen表
            jensen_seven_day_basis_table1, jensen_seven_day_basis_table2, jensen_seven_day_basis_table3 = Create_Table_module.Create_Jensen_Seven_Day_Basis_Table(
                db_info=self, jensen_seven_day_basis=jensen_seven_day_basis,
                jensen_benchmark_seven_day_basis=jensen_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'jensen_seven_day_basis_table1', jensen_seven_day_basis_table1)
            setattr(self, 'jensen_seven_day_basis_table2', jensen_seven_day_basis_table2)
            setattr(self, 'jensen_seven_day_basis_table3', jensen_seven_day_basis_table3)
            # 添加解释
            self.data_dict['jensen_seven_day_basis_table1'] = 'jensen表1，一共{}条数据'.format(
                0 if jensen_seven_day_basis_table1 is None else len(jensen_seven_day_basis_table1))
            self.data_dict['jensen_seven_day_basis_table2'] = 'jensen表1，一共{}条数据'.format(
                0 if jensen_seven_day_basis_table2 is None else len(jensen_seven_day_basis_table2))
            self.data_dict['jensen_seven_day_basis_table3'] = 'jensen表1，一共{}条数据'.format(
                0 if jensen_seven_day_basis_table3 is None else len(jensen_seven_day_basis_table3))
            # 添加确认信息
            self.read_dict.update({'jensen_seven_day_basis_table1': True})
            self.read_dict.update({'jensen_seven_day_basis_table2': True})
            self.read_dict.update({'jensen_seven_day_basis_table3': True})
            # 显示结果
            if self.show:
                print('已计算：jensen表1-3')
        return self.jensen_seven_day_basis_table1, self.jensen_seven_day_basis_table2, self.jensen_seven_day_basis_table3

    def Create_Tracking_Error_Seven_Day_Basis_Table(self) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        创建跟踪误差表
        :return: DataFrame, 7日年化单利收益率为基础的跟踪误差指标表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['tracking_error',
                    'tracking_error_benchmark_lower',
                    'tracking_error_benchmark_upper',
                    'tracking_error_below_benchmark_lower',
                    'tracking_error_benchmark_lower_deviation',
                    'tracking_error_benchmark_upper_deviation']
            分别对应的是表1：近7日、近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'tracking_error_seven_day_basis_table1' not in self.read_dict.keys() \
                or 'tracking_error_seven_day_basis_table2' not in self.read_dict.keys() \
                or 'tracking_error_seven_day_basis_table3' not in self.read_dict.keys():
            # 读取跟踪误差值
            tracking_error_seven_day_basis = self.Calculate_Tracking_Error_Seven_Day_Basis()
            # 读取业绩比较基准的跟踪误差值
            tracking_error_benchmark_seven_day_basis = self.Calculate_Tracking_Error_Benchmark_Seven_Day_Basis()
            # 创建跟踪误差表
            tracking_error_seven_day_basis_table1, tracking_error_seven_day_basis_table2, tracking_error_seven_day_basis_table3 = Create_Table_module.Create_Tracking_Error_Seven_Day_Basis_Table(
                db_info=self, tracking_error_seven_day_basis=tracking_error_seven_day_basis,
                tracking_error_benchmark_seven_day_basis=tracking_error_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'tracking_error_seven_day_basis_table1', tracking_error_seven_day_basis_table1)
            setattr(self, 'tracking_error_seven_day_basis_table2', tracking_error_seven_day_basis_table2)
            setattr(self, 'tracking_error_seven_day_basis_table3', tracking_error_seven_day_basis_table3)
            # 添加解释
            self.data_dict['tracking_error_seven_day_basis_table1'] = '跟踪误差表1，一共{}条数据'.format(
                0 if tracking_error_seven_day_basis_table1 is None else len(tracking_error_seven_day_basis_table1))
            self.data_dict['tracking_error_seven_day_basis_table2'] = '跟踪误差表2，一共{}条数据'.format(
                0 if tracking_error_seven_day_basis_table2 is None else len(tracking_error_seven_day_basis_table2))
            self.data_dict['tracking_error_seven_day_basis_table3'] = '跟踪误差表3，一共{}条数据'.format(
                0 if tracking_error_seven_day_basis_table3 is None else len(tracking_error_seven_day_basis_table3))
            # 添加确认信息
            self.read_dict.update({'tracking_error_seven_day_basis_table1': True})
            self.read_dict.update({'tracking_error_seven_day_basis_table2': True})
            self.read_dict.update({'tracking_error_seven_day_basis_table3': True})
            # 显示结果
            if self.show:
                print('已计算：跟踪误差表1-3')
        return self.tracking_error_seven_day_basis_table1, self.tracking_error_seven_day_basis_table2, self.tracking_error_seven_day_basis_table3

    def Create_Information_Ratio_Seven_Day_Basis_Table(self) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        创建信息比率表
        :return: DataFrame, 7日年化单利收益率为基础的信息比率指标表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['information_ratio',
                    'information_ratio_benchmark_lower',
                    'information_ratio_benchmark_upper',
                    'information_ratio_below_benchmark_lower',
                    'information_ratio_benchmark_lower_deviation',
                    'information_ratio_benchmark_upper_deviation']
            分别对应的是表1：近7日、近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'information_ratio_seven_day_basis_table1' not in self.read_dict.keys() \
                or 'information_ratio_seven_day_basis_table2' not in self.read_dict.keys() \
                or 'information_ratio_seven_day_basis_table3' not in self.read_dict.keys():
            # 读取信息比率值
            information_ratio_seven_day_basis = self.Calculate_Information_Ratio_Seven_Day_Basis()
            # 读取业绩比较基准的信息比率值
            information_ratio_benchmark_seven_day_basis = self.Calculate_Information_Ratio_Benchmark_Seven_Day_Basis()
            # 创建信息比率表
            information_ratio_seven_day_basis_table1, information_ratio_seven_day_basis_table2, information_ratio_seven_day_basis_table3 = Create_Table_module.Create_Information_Ratio_Seven_Day_Basis_Table(
                db_info=self, information_ratio_seven_day_basis=information_ratio_seven_day_basis,
                information_ratio_benchmark_seven_day_basis=information_ratio_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'information_ratio_seven_day_basis_table1', information_ratio_seven_day_basis_table1)
            setattr(self, 'information_ratio_seven_day_basis_table2', information_ratio_seven_day_basis_table2)
            setattr(self, 'information_ratio_seven_day_basis_table3', information_ratio_seven_day_basis_table3)
            # 添加解释
            self.data_dict['information_ratio_seven_day_basis_table1'] = '信息比率表1，一共{}条数据'.format(
                0 if information_ratio_seven_day_basis_table1 is None else len(
                    information_ratio_seven_day_basis_table1))
            self.data_dict['information_ratio_seven_day_basis_table2'] = '信息比率表2，一共{}条数据'.format(
                0 if information_ratio_seven_day_basis_table2 is None else len(
                    information_ratio_seven_day_basis_table2))
            self.data_dict['information_ratio_seven_day_basis_table3'] = '信息比率表3，一共{}条数据'.format(
                0 if information_ratio_seven_day_basis_table3 is None else len(
                    information_ratio_seven_day_basis_table3))
            # 添加确认信息
            self.read_dict.update({'information_ratio_seven_day_basis_table1': True})
            self.read_dict.update({'information_ratio_seven_day_basis_table2': True})
            self.read_dict.update({'information_ratio_seven_day_basis_table3': True})
            # 显示结果
            if self.show:
                print('已计算：信息比率表1-3')
        return self.information_ratio_seven_day_basis_table1, self.information_ratio_seven_day_basis_table2, self.information_ratio_seven_day_basis_table3

    def Create_Seven_Day_Supplement_Table(self) -> pd.DataFrame:
        """
        创建7日指标补充表
        :return: DataFrame, 7日维度的数据补充表，index是日期序列，
             columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
                    ** 包含['seven_day_volatility',
                            'seven_day_volatility_benchmark_lower',
                            'seven_day_volatility_benchmark_upper',
                            'seven_day_volatility_below_benchmark_lower',
                            'seven_day_volatility_benchmark_lower_deviation',
                            'seven_day_volatility_benchmark_upper_deviation',
                            'seven_day_downward_volatility',
                            'seven_day_downward_volatility_benchmark_lower',
                            'seven_day_downward_volatility_benchmark_upper',
                            'seven_day_downward_volatility_below_benchmark_lower',
                            'seven_day_downward_volatility_benchmark_lower_deviation',
                            'seven_day_downward_volatility_benchmark_upper_deviation',
                            'seven_day_sharpe',
                            'seven_day_sharpe_benchmark_lower',
                            'seven_day_sharpe_benchmark_upper',
                            'seven_day_sharpe_below_benchmark_lower',
                            'seven_day_sharpe_benchmark_lower_deviation',
                            'seven_day_sharpe_benchmark_upper_deviation',
                            'seven_day_sortino',
                            'seven_day_sortino_benchmark_lower',
                            'seven_day_sortino_benchmark_upper',
                            'seven_day_sortino_below_benchmark_lower',
                            'seven_day_sortino_benchmark_lower_deviation',
                            'seven_day_sortino_benchmark_upper_deviation',]
                    分别对应的是波动率、下行波动率、夏普比率、索提诺比率、卡玛比率
        """
        # 如果没有读取过
        if 'seven_day_supplement_table' not in self.read_dict.keys():
            # 读取7日年化波动率
            volatility_seven_day_basis = self.Calculate_Volatility_Seven_Day_Basis()
            # 读取业绩比较基准的7日年化波动率
            volatility_benchmark_seven_day_basis = self.Calculate_Volatility_Benchmark_Seven_Day_Basis()
            # 读取7日年化下行波动率
            downward_volatility_seven_day_basis = self.Calculate_Downward_Volatility_Seven_Day_Basis()
            # 读取业绩比较基准的7日年化下行波动率
            downward_volatility_benchmark_seven_day_basis = self.Calculate_Downward_Volatility_Benchmark_Seven_Day_Basis()
            # 读取7日年化夏普比率
            sharpe_seven_day_basis = self.Calculate_Sharpe_Seven_Day_Basis()
            # 读取业绩比较基准的7日年化夏普比率
            sharpe_benchmark_seven_day_basis = self.Calculate_Sharpe_Benchmark_Seven_Day_Basis()
            # 读取7日年化索提诺比率
            sortino_seven_day_basis = self.Calculate_Sortino_Seven_Day_Basis()
            # 读取业绩比较基准的7日年化索提诺比率
            sortino_benchmark_seven_day_basis = self.Calculate_Sortino_Benchmark_Seven_Day_Basis()
            # 读取7日年化卡玛比率
            calmar_seven_day_basis = self.Calculate_Calmar_Seven_Day_Basis()
            # 读取业绩比较基准的7日年化卡玛比率
            calmar_benchmark_seven_day_basis = self.Calculate_Calmar_Benchmark_Seven_Day_Basis()
            # 创建7日指标补充表
            seven_day_supplement_table = Create_Table_module.Create_Seven_Day_Supplement_Table(
                db_info=self, volatility_seven_day_basis=volatility_seven_day_basis,
                volatility_benchmark_seven_day_basis=volatility_benchmark_seven_day_basis,
                downward_volatility_seven_day_basis=downward_volatility_seven_day_basis,
                downward_volatility_benchmark_seven_day_basis=downward_volatility_benchmark_seven_day_basis,
                sharpe_seven_day_basis=sharpe_seven_day_basis,
                sharpe_benchmark_seven_day_basis=sharpe_benchmark_seven_day_basis,
                sortino_seven_day_basis=sortino_seven_day_basis,
                sortino_benchmark_seven_day_basis=sortino_benchmark_seven_day_basis,
                calmar_seven_day_basis=calmar_seven_day_basis,
                calmar_benchmark_seven_day_basis=calmar_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'seven_day_supplement_table', seven_day_supplement_table)
            # 添加解释
            self.data_dict['seven_day_supplement_table'] = '7日指标补充表，一共{}条数据'.format(
                0 if seven_day_supplement_table is None else len(seven_day_supplement_table))
            # 添加确认信息
            self.read_dict.update({'seven_day_supplement_table': True})
            # 显示结果
            if self.show:
                print('已计算：7日指标补充表')
        return self.seven_day_supplement_table

    def Create_This_Month_Supplement_Table(self) -> pd.DataFrame:
        """
        创建本月以来指标的补充表
        :return: DataFrame, 本月以来的数据补充表，index是日期序列，
             columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
                    分别对应的是表1：累计收益率、年化单利收益率、年化复利收益率
                                表2：固定费前累计收益率、固定费前年化单利收益率、固定费前年化复利收益率
                                表3：最大回撤、波动率、下行波动率、偏度、峰度、
                                表4：夏普比率、索提诺比率、卡玛比率、
            表1字段： ['this_month_accumulated_return',
                       'this_month_accumulated_return_benchmark_lower',
                       'this_month_accumulated_return_benchmark_upper',
                       'this_month_accumulated_return_below_benchmark_lower',
                       'this_month_accumulated_return_benchmark_lower_deviation',
                       'this_month_accumulated_return_benchmark_upper_deviation',
                       'this_month_annualized_simple_return',
                       'this_month_annualized_simple_return_benchmark_lower',
                       'this_month_annualized_simple_return_benchmark_upper',
                       'this_month_annualized_simple_return_below_benchmark_lower',
                       'this_month_annualized_simple_return_benchmark_lower_deviation',
                       'this_month_annualized_simple_return_benchmark_upper_deviation',
                       'this_month_annualized_compound_return',
                       'this_month_annualized_compound_return_benchmark_lower',
                       'this_month_annualized_compound_return_benchmark_upper',
                       'this_month_annualized_compound_return_below_benchmark_lower',
                       'this_month_annualized_compound_return_benchmark_lower_deviation',
                       'this_month_annualized_compound_return_benchmark_upper_deviation',]
            表2字段： ['this_month_before_fixed_fee_accumulated_return',
                       'this_month_accumulated_return_benchmark_lower',
                       'this_month_accumulated_return_benchmark_upper',
                       'this_month_accumulated_return_below_benchmark_lower',
                       'this_month_accumulated_return_benchmark_lower_deviation',
                       'this_month_accumulated_return_benchmark_upper_deviation',
                       'this_month_before_fixed_fee_annualized_simple_return',
                       'this_month_annualized_simple_return_benchmark_lower',
                       'this_month_annualized_simple_return_benchmark_upper',
                       'this_month_annualized_simple_return_below_benchmark_lower',
                       'this_month_annualized_simple_return_benchmark_lower_deviation',
                       'this_month_annualized_simple_return_benchmark_upper_deviation',
                       'this_month_before_fixed_fee_annualized_compound_return',
                       'this_month_annualized_compound_return_benchmark_lower',
                       'this_month_annualized_compound_return_benchmark_upper',
                       'this_month_annualized_compound_return_below_benchmark_lower',
                       'this_month_annualized_compound_return_benchmark_lower_deviation',
                       'this_month_annualized_compound_return_benchmark_upper_deviation',]
            表3字段： ['this_month_max_drawdown',
                       'this_month_max_drawdown_benchmark_lower',
                       'this_month_max_drawdown_benchmark_upper',
                       'this_month_max_drawdown_below_benchmark_lower',
                       'this_month_max_drawdown_benchmark_lower_deviation',
                       'this_month_max_drawdown_benchmark_upper_deviation',
                       'this_month_volatility', 'this_month_volatility_benchmark_lower',
                       'this_month_volatility_benchmark_upper',
                       'this_month_volatility_below_benchmark_lower',
                       'this_month_volatility_benchmark_lower_deviation',
                       'this_month_volatility_benchmark_upper_deviation',
                       'this_month_downward_volatility',
                       'this_month_downward_volatility_benchmark_lower',
                       'this_month_downward_volatility_benchmark_upper',
                       'this_month_downward_volatility_below_benchmark_lower',
                       'this_month_downward_volatility_benchmark_lower_deviation',
                       'this_month_downward_volatility_benchmark_upper_deviation',
                       'this_month_skewness', 'this_month_skewness_benchmark_lower',
                       'this_month_skewness_benchmark_upper',
                       'this_month_skewness_below_benchmark_lower',
                       'this_month_skewness_benchmark_lower_deviation',
                       'this_month_skewness_benchmark_upper_deviation', 'this_month_kurtosis',
                       'this_month_kurtosis_benchmark_lower',
                       'this_month_kurtosis_benchmark_upper',
                       'this_month_kurtosis_below_benchmark_lower',
                       'this_month_kurtosis_benchmark_lower_deviation',
                       'this_month_kurtosis_benchmark_upper_deviation',]
            表4字段： ['this_month_sharpe',
                       'this_month_sharpe_benchmark_lower',
                       'this_month_sharpe_benchmark_upper',
                       'this_month_sharpe_below_benchmark_lower',
                       'this_month_sharpe_benchmark_lower_deviation',
                       'this_month_sharpe_benchmark_upper_deviation', 'this_month_sortino',
                       'this_month_sortino_benchmark_lower',
                       'this_month_sortino_benchmark_upper',
                       'this_month_sortino_below_benchmark_lower',
                       'this_month_sortino_benchmark_lower_deviation',
                       'this_month_sortino_benchmark_upper_deviation', 'this_month_calmar',
                       'this_month_calmar_benchmark_lower',
                       'this_month_calmar_benchmark_upper',
                       'this_month_calmar_below_benchmark_lower',
                       'this_month_calmar_benchmark_lower_deviation',
                       'this_month_calmar_benchmark_upper_deviation',]
        """
        # 如果没有读取过
        if 'this_month_supplement_return_table' not in self.read_dict.keys() \
                or 'this_month_supplement_before_fixed_fee_return_table' not in self.read_dict.keys() \
                or 'this_month_supplement_risk_table' not in self.read_dict.keys() \
                or 'this_month_supplement_risk_adjust_return_table' not in self.read_dict.keys():
            # 读取累计收益率
            accumulated_return = self.Calculate_Accumulated_Return()
            # 读取年化单利收益率
            annualized_simple_return = self.Calculate_Annualized_Simple_Return()
            # 读取年化复利收益率
            annualized_compound_return = self.Calculate_Annualized_Compound_Return()
            # 读取固定费前累计收益率
            before_fixed_fee_accumulated_return = self.Calculate_Before_Fixed_Fee_Accumulated_Return()
            # 读取固定费前年化单利收益率
            before_fixed_fee_annualized_simple_return = self.Calculate_Before_Fixed_Fee_Annualized_Simple_Return()
            # 读取固定费前年化复利收益率
            before_fixed_fee_annualized_compound_return = self.Calculate_Before_Fixed_Fee_Annualized_Compound_Return()
            # 读取业绩比较基准的累计收益率
            accumulated_return_benchmark = self.Calculate_Accumulated_Return_Benchmark()
            # 读取业绩比较基准的年化单利收益率
            annualized_simple_return_benchmark = self.Calculate_Annualized_Simple_Return_Benchmark()
            # 读取业绩比较基准的年化复利收益率
            annualized_compound_return_benchmark = self.Calculate_Annualized_Compound_Return_Benchmark()
            # 读取最大回撤
            max_drawdown = self.Calculate_Max_Drawdown()
            # 读取业绩比较基准的最大回撤
            max_drawdown_benchmark = self.Calculate_Max_Drawdown_Benchmark()
            # 读取波动率
            volatility_seven_day_basis = self.Calculate_Volatility_Seven_Day_Basis()
            # 读取业绩比较基准的波动率
            volatility_benchmark_seven_day_basis = self.Calculate_Volatility_Benchmark_Seven_Day_Basis()
            # 读取下行波动率
            downward_volatility_seven_day_basis = self.Calculate_Downward_Volatility_Seven_Day_Basis()
            # 读取业绩比较基准的下行波动率
            downward_volatility_benchmark_seven_day_basis = self.Calculate_Downward_Volatility_Benchmark_Seven_Day_Basis()
            # 读取偏度
            skewness_seven_day_basis = self.Calculate_Skewness_Seven_Day_Basis()
            # 读取业绩比较基准的偏度
            skewness_benchmark_seven_day_basis = self.Calculate_Skewness_Benchmark_Seven_Day_Basis()
            # 读取峰度
            kurtosis_seven_day_basis = self.Calculate_Kurtosis_Seven_Day_Basis()
            # 读取业绩比较基准的峰度
            kurtosis_benchmark_seven_day_basis = self.Calculate_Kurtosis_Benchmark_Seven_Day_Basis()
            # 读取夏普比率
            sharpe_seven_day_basis = self.Calculate_Sharpe_Seven_Day_Basis()
            # 读取业绩比较基准的夏普比率
            sharpe_benchmark_seven_day_basis = self.Calculate_Sharpe_Benchmark_Seven_Day_Basis()
            # 读取索提诺比率
            sortino_seven_day_basis = self.Calculate_Sortino_Seven_Day_Basis()
            # 读取业绩比较基准的索提诺比率
            sortino_benchmark_seven_day_basis = self.Calculate_Sortino_Benchmark_Seven_Day_Basis()
            # 读取卡玛比率
            calmar_seven_day_basis = self.Calculate_Calmar_Seven_Day_Basis()
            # 读取业绩比较基准的卡玛比率
            calmar_benchmark_seven_day_basis = self.Calculate_Calmar_Benchmark_Seven_Day_Basis()
            # 得到本月以来的补充指标的表
            this_month_supplement_return_table, this_month_supplement_before_fixed_fee_return_table, \
                this_month_supplement_risk_table, this_month_supplement_risk_adjust_return_table = Create_Table_module.Create_This_Month_Supplement_Table(
                db_info=self, accumulated_return=accumulated_return,
                annualized_simple_return=annualized_simple_return,
                annualized_compound_return=annualized_compound_return,
                before_fixed_fee_accumulated_return=before_fixed_fee_accumulated_return,
                before_fixed_fee_annualized_simple_return=before_fixed_fee_annualized_simple_return,
                before_fixed_fee_annualized_compound_return=before_fixed_fee_annualized_compound_return,
                accumulated_return_benchmark=accumulated_return_benchmark,
                annualized_simple_return_benchmark=annualized_simple_return_benchmark,
                annualized_compound_return_benchmark=annualized_compound_return_benchmark,
                max_drawdown=max_drawdown,
                max_drawdown_benchmark=max_drawdown_benchmark,
                volatility_seven_day_basis=volatility_seven_day_basis,
                volatility_benchmark_seven_day_basis=volatility_benchmark_seven_day_basis,
                downward_volatility_seven_day_basis=downward_volatility_seven_day_basis,
                downward_volatility_benchmark_seven_day_basis=downward_volatility_benchmark_seven_day_basis,
                skewness_seven_day_basis=skewness_seven_day_basis,
                skewness_benchmark_seven_day_basis=skewness_benchmark_seven_day_basis,
                kurtosis_seven_day_basis=kurtosis_seven_day_basis,
                kurtosis_benchmark_seven_day_basis=kurtosis_benchmark_seven_day_basis,
                sharpe_seven_day_basis=sharpe_seven_day_basis,
                sharpe_benchmark_seven_day_basis=sharpe_benchmark_seven_day_basis,
                sortino_seven_day_basis=sortino_seven_day_basis,
                sortino_benchmark_seven_day_basis=sortino_benchmark_seven_day_basis,
                calmar_seven_day_basis=calmar_seven_day_basis,
                calmar_benchmark_seven_day_basis=calmar_benchmark_seven_day_basis)
            # 设置属性
            setattr(self, 'this_month_supplement_return_table', this_month_supplement_return_table)
            setattr(self, 'this_month_supplement_before_fixed_fee_return_table',
                    this_month_supplement_before_fixed_fee_return_table)
            setattr(self, 'this_month_supplement_risk_table', this_month_supplement_risk_table)
            setattr(self, 'this_month_supplement_risk_adjust_return_table',
                    this_month_supplement_risk_adjust_return_table)
            # 添加解释
            self.data_dict['this_month_supplement_return_table'] = '本月以来收益率表，一共{}条数据'.format(
                0 if this_month_supplement_return_table is None else len(this_month_supplement_return_table))
            self.data_dict[
                'this_month_supplement_before_fixed_fee_return_table'] = '本月以来固定费前收益率表，一共{}条数据'.format(
                0 if this_month_supplement_before_fixed_fee_return_table is None else len(
                    this_month_supplement_before_fixed_fee_return_table))
            self.data_dict['this_month_supplement_risk_table'] = '本月以来风险表，一共{}条数据'.format(
                0 if this_month_supplement_risk_table is None else len(this_month_supplement_risk_table))
            self.data_dict[
                'this_month_supplement_risk_adjust_return_table'] = '本月以来风险调整后收益表，一共{}条数据'.format(
                0 if this_month_supplement_risk_adjust_return_table is None else len(
                    this_month_supplement_risk_adjust_return_table))
            # 添加到读取字典
            self.read_dict.update({'this_month_supplement_return_table': True})
            self.read_dict.update({'this_month_supplement_before_fixed_fee_return_table': True})
            self.read_dict.update({'this_month_supplement_risk_table': True})
            self.read_dict.update({'this_month_supplement_risk_adjust_return_table': True})
            # 如果展示
            if self.show:
                print('已计算本月以来收益率表')
                print('已计算本月以来固定费前收益率表')
                print('已计算本月以来风险表')
                print('已计算本月以来风险调整后收益表')
        return self.this_month_supplement_return_table, self.this_month_supplement_before_fixed_fee_return_table, \
            self.this_month_supplement_risk_table, self.this_month_supplement_risk_adjust_return_table

    def Create_Xingyin_Customise_Index_Table(self) -> pd.DataFrame:
        """
        创建兴银理财定制表
        :return: DataFrame, 兴银理财定制指标表，index是日期序列，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
                    ** 包含近9个月累计收益率（%）、近9个月年化单利收益率（%）、近9个月年化复利收益率（%）
                        7日最大回撤率、近9个月最大回撤率、7日收益波动率、7日收益下行波动率、
                        近9个月收益波动率、近9个月收益下行波动率、本月以来累计收益率（%）、
                        本月以来年化单利收益率（%）、本月以来年化复利收益率（%）、
        """
        # 如果没有读取过
        if 'xinyin_customise_index_table' not in self.read_dict.keys():
            # 读取累计收益率
            accmulated_return = self.Calculate_Accumulated_Return()
            # 读取年化单利收益率
            annualized_simple_return = self.Calculate_Annualized_Simple_Return()
            # 读取年化复利收益率
            annualized_compound_return = self.Calculate_Annualized_Compound_Return()
            # 读取最大回撤
            max_drawdown = self.Calculate_Max_Drawdown()
            # 读取波动率
            volatility_seven_day_basis = self.Calculate_Volatility_Seven_Day_Basis()
            # 读取下行波动率
            downward_volatility_seven_day_basis = self.Calculate_Downward_Volatility_Seven_Day_Basis()
            # 读取9个月指标结果
            nine_month_index = self.Calculate_Nine_Month_Index()
            # 创建兴银理财定制表
            xinyin_customise_index_table = Create_Table_module.Create_Xingyin_Customise_Index_Table(db_info=self,
                                                                                                    accumulated_return=accmulated_return,
                                                                                                    annualized_simple_return=annualized_simple_return,
                                                                                                    annualized_compound_return=annualized_compound_return,
                                                                                                    max_drawdown=max_drawdown,
                                                                                                    volatility_seven_day_basis=volatility_seven_day_basis,
                                                                                                    downward_volatility_seven_day_basis=downward_volatility_seven_day_basis,
                                                                                                    nine_month_index=nine_month_index)
            # 设置属性
            setattr(self, 'xinyin_customise_index_table', xinyin_customise_index_table)
            # 添加解释
            self.data_dict['xinyin_customise_index_table'] = '兴银理财定制表，一共{}条数据'.format(
                0 if xinyin_customise_index_table is None else len(xinyin_customise_index_table))
            # 添加确认信息
            self.read_dict.update({'xinyin_customise_index_table': True})
            # 显示结果
            if self.show:
                print('已计算：兴银理财定制表')
        return self.xinyin_customise_index_table

    def Create_Open_Period_Index_Table(self) -> tuple[
        pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        创建投资周期指标表
        :return: DataFrame, 开放周期指标表，index是日期序列，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            表1：累计收益率、年化单利收益率、年化复利收益率，涉及业绩比较基准中枢
            表2：费前累计收益率、费前年化单利收益率、费前年化复利收益率，涉及业绩比较基准中枢
            表3：最大回撤，收益率波动率，收益率下行波动率，偏度、峰度，涉及业绩比较基准中枢
            表4：夏普比率，索提诺比率，卡玛比率
            表5：beta值，詹森指数，跟踪误差，信息比率
        """
        # 如果没有读取过
        if 'open_period_return_table' not in self.read_dict.keys() \
                or 'open_period_before_fixed_fee_return_table' not in self.read_dict.keys() \
                or 'open_period_risk_table' not in self.read_dict.keys() \
                or 'open_period_risk_adjust_return_table' not in self.read_dict.keys() \
                or 'open_period_information_ratio_table' not in self.read_dict.keys():
            # 读取投资周期指标
            open_period_index = self.Calculate_Open_Period_Index()
            # 读取业绩比较基准的投资周期指标
            open_period_index_benchmark = self.Calculate_Open_Period_Index_Benchmark()
            # 创建投资周长期表
            (open_period_return_table, open_period_before_fixed_fee_return_table,
             open_period_risk_table, open_period_risk_adjust_return_table,
             open_period_information_ratio_table) = Create_Table_module.Create_Open_Period_Index_Table(db_info=self,
                                                                                                       open_period_index=open_period_index,
                                                                                                       open_period_index_benchmark=open_period_index_benchmark)
            # 设置属性
            setattr(self, 'open_period_return_table', open_period_return_table)
            setattr(self, 'open_period_before_fixed_fee_return_table', open_period_before_fixed_fee_return_table)
            setattr(self, 'open_period_risk_table', open_period_risk_table)
            setattr(self, 'open_period_risk_adjust_return_table', open_period_risk_adjust_return_table)
            setattr(self, 'open_period_information_ratio_table', open_period_information_ratio_table)
            # 添加解释
            self.data_dict['open_period_return_table'] = '投资周期收益率表，一共{}条数据'.format(
                0 if open_period_return_table is None else len(open_period_return_table))
            self.data_dict[
                'open_period_before_fixed_fee_return_table'] = '投资周期费前收益率表，一共{}条数据'.format(
                0 if open_period_before_fixed_fee_return_table is None else len(
                    open_period_before_fixed_fee_return_table))
            self.data_dict['open_period_risk_table'] = '投资周期风险指标表，一共{}条数据'.format(
                0 if open_period_risk_table is None else len(open_period_risk_table))
            self.data_dict[
                'open_period_risk_adjust_return_table'] = '投资周期风险调整后收益指标表，一共{}条数据'.format(
                0 if open_period_risk_adjust_return_table is None else len(open_period_risk_adjust_return_table))
            self.data_dict['open_period_information_ratio_table'] = '投资周期信息比率表，一共{}条数据'.format(
                0 if open_period_information_ratio_table is None else len(open_period_information_ratio_table))
            # 添加确认信息
            self.read_dict.update({'open_period_return_table': True})
            self.read_dict.update({'open_period_before_fixed_fee_return_table': True})
            self.read_dict.update({'open_period_risk_table': True})
            self.read_dict.update({'open_period_risk_adjust_return_table': True})
            self.read_dict.update({'open_period_information_ratio_table': True})
            # 显示结果
            if self.show:
                print('已计算：投资周期收益率表')
                print('已计算：投资周期费前收益率表')
                print('已计算：投资周期收益率表')
                print('已计算：投资周期风险调整后收益指标表')
                print('已计算：投资周期信息比率表')
        return self.open_period_return_table, self.open_period_before_fixed_fee_return_table, \
            self.open_period_risk_table, self.open_period_risk_adjust_return_table, self.open_period_information_ratio_table

    def Create_Open_Period_Max_Drawdown_Table(self) -> pd.DataFrame:
        """
        创建投资周期最大回撤表
        :return: DataFrame, 投资周期最大回撤表，index是日期序列，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            其中**代表['period_max_drawdown', 'period_max_drawdown_start_date', 'period_max_drawdown_end_date',
                       'period_max_drawdown_fix_date']
        """
        # 如果没有读取过
        if 'open_period_max_drawdown_table' not in self.read_dict.keys():
            # 读取投资周期指标
            open_period_index = self.Calculate_Open_Period_Index()
            # 创建投资周期最大回撤表
            open_period_max_drawdown_table = Create_Table_module.Create_Open_Period_Max_Drawdown_Table(
                db_info=self, open_period_index=open_period_index)
            # 设置属性
            setattr(self, 'open_period_max_drawdown_table', open_period_max_drawdown_table)
            # 添加解释
            self.data_dict['open_period_max_drawdown_table'] = '投资周期最大回撤表，一共{}条数据'.format(
                0 if open_period_max_drawdown_table is None else len(open_period_max_drawdown_table))
            # 添加确认信息
            self.read_dict.update({'open_period_max_drawdown_table': True})
            # 显示结果
            if self.show:
                print('已计算：投资周期最大回撤表')
        return self.open_period_max_drawdown_table

    def Create_Accumulated_Return_Table2(self) -> pd.DataFrame:
        """
        创建累计收益率表2，作为累计收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        :return: DataFrame, 累计收益率表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['accumulated_return_benchmark_middle',
                    'accumulated_return_below_benchmark_upper',
                    'accumulated_return_below_benchmark_middle',
                    'accumulated_return_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'accumulated_return_table2' not in self.read_dict.keys():
            # 读取累计收益率
            accumulated_return = self.Calculate_Accumulated_Return()
            # 读取业绩比较基准的累计收益率
            accumulated_return_benchmark = self.Calculate_Accumulated_Return_Benchmark()
            # 创建累计收益率表2
            accumulated_return_table2 = Create_Table_module.Create_Accumulated_Return_Table2(
                db_info=self, accumulated_return=accumulated_return,
                accumulated_return_benchmark=accumulated_return_benchmark)
            # 设置属性
            setattr(self, 'accumulated_return_table2', accumulated_return_table2)
            # 添加解释
            self.data_dict['accumulated_return_table2'] = '累计收益率表2，一共{}条数据'.format(
                0 if accumulated_return_table2 is None else len(accumulated_return_table2))
            # 添加确认信息
            self.read_dict.update({'accumulated_return_table2': True})
            # 显示结果
            if self.show:
                print('已计算：累计收益率表2')
        return self.accumulated_return_table2

    def Create_Annualized_Simple_Return_Table2(self) -> pd.DataFrame:
        """
        创建年化单利收益率表2，作为年化单利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        :return: DataFrame, 年化单利收益率表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_simple_return_benchmark_middle',
                    'annualized_simple_return_below_benchmark_upper',
                    'annualized_simple_return_below_benchmark_middle',
                    'annualized_simple_return_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'annualized_simple_return_table2' not in self.read_dict.keys():
            # 读取年化单利收益率
            annualized_simple_return = self.Calculate_Annualized_Simple_Return()
            # 读取业绩比较基准的年化单利收益率
            annualized_simple_return_benchmark = self.Calculate_Annualized_Simple_Return_Benchmark()
            # 创建年化单利收益率表2
            annualized_simple_return_table2 = Create_Table_module.Create_Annualized_Simple_Return_Table2(
                db_info=self, annualized_simple_return=annualized_simple_return,
                annualized_simple_return_benchmark=annualized_simple_return_benchmark)
            # 设置属性
            setattr(self, 'annualized_simple_return_table2', annualized_simple_return_table2)
            # 添加解释
            self.data_dict['annualized_simple_return_table2'] = '年化单利收益率表2，一共{}条数据'.format(
                0 if annualized_simple_return_table2 is None else len(annualized_simple_return_table2))
            # 添加确认信息
            self.read_dict.update({'annualized_simple_return_table2': True})
            # 显示结果
            if self.show:
                print('已计算：年化单利收益率表2')
        return self.annualized_simple_return_table2

    def Create_Annualized_Compound_Return_Table2(self) -> pd.DataFrame:
        """
        创建年化复利收益率表2，作为年化复利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        :return: DataFrame, 年化复利收益率表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_compound_return_benchmark_middle',
                    'annualized_compound_return_below_benchmark_upper',
                    'annualized_compound_return_below_benchmark_middle',
                    'annualized_compound_return_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'annualized_compound_return_table2' not in self.read_dict.keys():
            # 读取年化复利收益率
            annualized_compound_return = self.Calculate_Annualized_Compound_Return()
            # 读取业绩比较基准的年化复利收益率
            annualized_compound_return_benchmark = self.Calculate_Annualized_Compound_Return_Benchmark()
            # 创建年化复利收益率表2
            annualized_compound_return_table2 = Create_Table_module.Create_Annualized_Compound_Return_Table2(
                db_info=self, annualized_compound_return=annualized_compound_return,
                annualized_compound_return_benchmark=annualized_compound_return_benchmark)
            # 设置属性
            setattr(self, 'annualized_compound_return_table2', annualized_compound_return_table2)
            # 添加解释
            self.data_dict['annualized_compound_return_table2'] = '年化复利收益率表2，一共{}条数据'.format(
                0 if annualized_compound_return_table2 is None else len(annualized_compound_return_table2))
            # 添加确认信息
            self.read_dict.update({'annualized_compound_return_table2': True})
            # 显示结果
            if self.show:
                print('已计算：年化复利收益率表2')
        return self.annualized_compound_return_table2

    def Create_Before_Fixed_Fee_Accumulated_Return_Table2(self) -> pd.DataFrame:
        """
        创建固定费前累计收益率表2，作为固定费前累计收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        :return: DataFrame, 累计收益率表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['accumulated_return_benchmark_middle',
                    'accumulated_return_below_benchmark_upper',
                    'accumulated_return_below_benchmark_middle',
                    'accumulated_return_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'before_fixed_fee_accumulated_return_table2' not in self.read_dict.keys():
            # 读取固定费前累计收益率
            before_fixed_fee_accumulated_return = self.Calculate_Before_Fixed_Fee_Accumulated_Return()
            # 读取业绩比较基准的累计收益率
            accumulated_return_benchmark = self.Calculate_Accumulated_Return_Benchmark()
            # 创建固定费前累计收益率表2
            before_fixed_fee_accumulated_return_table2 = Create_Table_module.Create_Before_Fixed_Fee_Accumulated_Return_Table2(
                db_info=self, before_fixed_fee_accumulated_return=before_fixed_fee_accumulated_return,
                accumulated_return_benchmark=accumulated_return_benchmark)
            # 设置属性
            setattr(self, 'before_fixed_fee_accumulated_return_table2', before_fixed_fee_accumulated_return_table2)
            # 添加解释
            self.data_dict[
                'before_fixed_fee_accumulated_return_table2'] = '固定费前累计收益率表2，一共{}条数据'.format(
                0 if before_fixed_fee_accumulated_return_table2 is None else len(
                    before_fixed_fee_accumulated_return_table2))
            # 添加确认信息
            self.read_dict.update({'before_fixed_fee_accumulated_return_table2': True})
            # 显示结果
            if self.show:
                print('已计算：固定费前累计收益率表2')
        return self.before_fixed_fee_accumulated_return_table2

    def Create_Before_Fixed_Fee_Annualized_Simple_Return_Table2(self) -> pd.DataFrame:
        """
        创建固定费前年化单利收益率表2，作为固定费前年化单利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        :return: DataFrame, 年化单利收益率表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_simple_return_benchmark_middle',
                    'annualized_simple_return_below_benchmark_upper',
                    'annualized_simple_return_below_benchmark_middle',
                    'annualized_simple_return_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'before_fixed_fee_annualized_simple_return_table2' not in self.read_dict.keys():
            # 读取固定费前年化单利收益率
            before_fixed_fee_annualized_simple_return = self.Calculate_Before_Fixed_Fee_Annualized_Simple_Return()
            # 读取业绩比较基准的年化单利收益率
            annualized_simple_return_benchmark = self.Calculate_Annualized_Simple_Return_Benchmark()
            # 创建固定费前年化单利收益率表2
            before_fixed_fee_annualized_simple_return_table2 = Create_Table_module.Create_Before_Fixed_Fee_Annualized_Simple_Return_Table2(
                db_info=self, before_fixed_fee_annualized_simple_return=before_fixed_fee_annualized_simple_return,
                annualized_simple_return_benchmark=annualized_simple_return_benchmark)
            # 设置属性
            setattr(self, 'before_fixed_fee_annualized_simple_return_table2',
                    before_fixed_fee_annualized_simple_return_table2)
            # 添加解释
            self.data_dict[
                'before_fixed_fee_annualized_simple_return_table2'] = '固定费前年化单利收益率表2，一共{}条数据'.format(
                0 if before_fixed_fee_annualized_simple_return_table2 is None else len(
                    before_fixed_fee_annualized_simple_return_table2))
            # 添加确认信息
            self.read_dict.update({'before_fixed_fee_annualized_simple_return_table2': True})
            # 显示结果
            if self.show:
                print('已计算：固定费前年化单利收益率表2')
        return self.before_fixed_fee_annualized_simple_return_table2

    def Create_Before_Fixed_Fee_Annualized_Compound_Return_Table2(self) -> pd.DataFrame:
        """
        创建固定费前年化复利收益率表2，作为固定费前年化复利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        :return: DataFrame, 年化复利收益率表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['annualized_compound_return_benchmark_middle',
                    'annualized_compound_return_below_benchmark_upper',
                    'annualized_compound_return_below_benchmark_middle',
                    'annualized_compound_return_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'before_fixed_fee_annualized_compound_return_table2' not in self.read_dict.keys():
            # 读取固定费前年化复利收益率
            before_fixed_fee_annualized_compound_return = self.Calculate_Before_Fixed_Fee_Annualized_Compound_Return()
            # 读取业绩比较基准的年化复利收益率
            annualized_compound_return_benchmark = self.Calculate_Annualized_Compound_Return_Benchmark()
            # 创建固定费前年化复利收益率表2
            before_fixed_fee_annualized_compound_return_table2 = Create_Table_module.Create_Before_Fixed_Fee_Annualized_Compound_Return_Table2(
                db_info=self,
                before_fixed_fee_annualized_compound_return=before_fixed_fee_annualized_compound_return,
                annualized_compound_return_benchmark=annualized_compound_return_benchmark)
            # 设置属性
            setattr(self, 'before_fixed_fee_annualized_compound_return_table2',
                    before_fixed_fee_annualized_compound_return_table2)
            # 添加解释
            self.data_dict[
                'before_fixed_fee_annualized_compound_return_table2'] = '固定费前年化复利收益率表2，一共{}条数据'.format(
                0 if before_fixed_fee_annualized_compound_return_table2 is None else len(
                    before_fixed_fee_annualized_compound_return_table2))
            # 添加确认信息
            self.read_dict.update({'before_fixed_fee_annualized_compound_return_table2': True})
            # 显示结果
            if self.show:
                print('已计算：固定费前年化复利收益率表2')
        return self.before_fixed_fee_annualized_compound_return_table2

    def Create_Max_Drawdown_Table2(self) -> pd.DataFrame:
        """
        创建最大回撤表2，作为最大回撤表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        :return: DataFrame, 最大回撤表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['max_drawdown_benchmark_middle',
                    'max_drawdown_below_benchmark_upper',
                    'max_drawdown_below_benchmark_middle',
                    'max_drawdown_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'max_drawdown_table2' not in self.read_dict.keys():
            # 读取最大回撤
            max_drawdown = self.Calculate_Max_Drawdown()
            # 读取业绩比较基准以及中枢的最大回撤
            max_drawdown_benchmark = self.Calculate_Max_Drawdown_Benchmark()
            max_drawdown_benchmark_middle = self.Calculate_Max_Drawdown_Benchmark_Middle()
            # 创建最大回撤表2
            max_drawdown_table2 = Create_Table_module.Create_Max_Drawdown_Table2(
                db_info=self, max_drawdown=max_drawdown, max_drawdown_benchmark=max_drawdown_benchmark,
                max_drawdown_benchmark_middle=max_drawdown_benchmark_middle)
            # 设置属性
            setattr(self, 'max_drawdown_table2', max_drawdown_table2)
            # 添加解释
            self.data_dict['max_drawdown_table2'] = '最大回撤表2，一共{}条数据'.format(
                0 if max_drawdown_table2 is None else len(max_drawdown_table2))
            # 添加确认信息
            self.read_dict.update({'max_drawdown_table2': True})
            # 显示结果
            if self.show:
                print('已计算：最大回撤表2')
        return self.max_drawdown_table2

    def Create_Volatility_Seven_Day_Basis_Table2(self) -> pd.DataFrame:
        """
        创建波动率表2，作为波动率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        :return: DataFrame, 最大回撤表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['volatility_benchmark_middle',
                    'volatility_below_benchmark_upper',
                    'volatility_below_benchmark_middle',
                    'volatility_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'volatility_seven_day_basis_table2' not in self.read_dict.keys():
            # 读取波动率
            volatility_seven_day_basis = self.Calculate_Volatility_Seven_Day_Basis()
            # 读取业绩比较基准的波动率
            volatility_benchmark_seven_day_basis = self.Calculate_Volatility_Benchmark_Seven_Day_Basis()
            volatility_benchmark_middle_seven_day_basis = self.Calculate_Volatility_Benchmark_Middle_Seven_Day_Basis()
            # 创建波动率表2
            volatility_seven_day_basis_table2 = Create_Table_module.Create_Volatility_Seven_Day_Basis_Table2(
                db_info=self, volatility_seven_day_basis=volatility_seven_day_basis,
                volatility_benchmark_seven_day_basis=volatility_benchmark_seven_day_basis,
                volatility_benchmark_middle_seven_day_basis=volatility_benchmark_middle_seven_day_basis)
            # 设置属性
            setattr(self, 'volatility_seven_day_basis_table2', volatility_seven_day_basis_table2)
            # 添加解释
            self.data_dict['volatility_seven_day_basis_table2'] = '波动率表2，一共{}条数据'.format(
                0 if volatility_seven_day_basis_table2 is None else len(volatility_seven_day_basis_table2))
            # 添加确认信息
            self.read_dict.update({'volatility_seven_day_basis_table2': True})
            # 显示结果
            if self.show:
                print('已计算：波动率表2')
        return self.volatility_seven_day_basis_table2

    def Create_Downward_Volatility_Seven_Day_Basis_Table2(self) -> pd.DataFrame:
        """
        创建下行波动率表2，作为下行波动率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        :return: DataFrame, 最大回撤表2，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['volatility_benchmark_middle',
                    'volatility_below_benchmark_upper',
                    'volatility_below_benchmark_middle',
                    'volatility_benchmark_middle_deviation']
            分别对应的是近7日、近一个月、近三个月、近半年、近一年、近两年、近三年、本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'downward_volatility_seven_day_basis_table2' not in self.read_dict.keys():
            # 读取波动率
            downward_volatility_seven_day_basis = self.Calculate_Downward_Volatility_Seven_Day_Basis()
            # 读取业绩比较基准的波动率
            downward_volatility_seven_day_basis_benchmark = self.Calculate_Downward_Volatility_Benchmark_Seven_Day_Basis()
            downward_volatility_benchmark_middle_seven_day_basis = self.Calculate_Downward_Volatility_Benchmark_Middle_Seven_Day_Basis()
            # 创建波动率表2
            downward_volatility_seven_day_basis_table2 = Create_Table_module.Create_Downward_Volatility_Seven_Day_Basis_Table2(
                db_info=self, downward_volatility_seven_day_basis=downward_volatility_seven_day_basis,
                downward_volatility_benchmark_seven_day_basis=downward_volatility_seven_day_basis_benchmark,
                downward_volatility_benchmark_middle_seven_day_basis=downward_volatility_benchmark_middle_seven_day_basis)
            # 设置属性
            setattr(self, 'downward_volatility_seven_day_basis_table2', downward_volatility_seven_day_basis_table2)
            # 添加解释
            self.data_dict['downward_volatility_seven_day_basis_table2'] = '下行波动率表2，一共{}条数据'.format(
                0 if downward_volatility_seven_day_basis_table2 is None else len(
                    downward_volatility_seven_day_basis_table2))
            # 添加确认信息
            self.read_dict.update({'downward_volatility_seven_day_basis_table2': True})
            # 显示结果
            if self.show:
                print('已计算：下行波动率表2')
        return self.downward_volatility_seven_day_basis_table2

    def Create_Before_Fixed_Fee_Annualized_Daily_Return_Table(self) -> pd.DataFrame:
        """
        创建每日固定费前年化收益率表
        :return: DataFrame, 每日年化收益率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            ** 包含['before_fixed_fee_annualized_simple_daily_return',
                    'annualized_simple_daily_return_benchmark_lower',
                    'annualized_simple_daily_return_benchmark_upper',
                    'annualized_simple_daily_return_benchmark_middle',
                    'annualized_simple_daily_return_below_benchmark_lower',
                    'annualized_simple_daily_return_below_benchmark_upper',
                    'annualized_simple_daily_return_below_benchmark_middle',
                    'annualized_simple_daily_return_benchmark_lower_deviation',
                    'annualized_simple_daily_return_benchmark_upper_deviation',
                    'annualized_simple_daily_return_benchmark_middle_deviation',
                    'before_fixed_fee_annualized_compound_daily_return',
                    'annualized_compound_daily_return_benchmark_lower',
                    'annualized_compound_daily_return_benchmark_upper',
                    'annualized_compound_daily_return_benchmark_middle',
                    'annualized_compound_daily_return_below_benchmark_lower',
                    'annualized_compound_daily_return_below_benchmark_upper',
                    'annualized_compound_daily_return_below_benchmark_middle',
                    'annualized_compound_daily_return_benchmark_lower_deviation',
                    'annualized_compound_daily_return_benchmark_upper_deviation',
                    'annualized_compound_daily_return_benchmark_middle_deviation',]
            分别对应的是按照年化单利和复利计算的固定费前收益率，并且和业绩比较基准下限、上限、中枢对比
        """
        # 如果没有读取过
        if 'before_fixed_fee_annualized_daily_return_table' not in self.read_dict.keys():
            # 读取每日增长率
            interpolate_net_value, daily_growth = self.Calculate_Interpolate_Net_Value_Daily_Growth()
            # 读取业绩比较基准的每日增长率
            daily_growth_benchmark = self.Calculate_Daily_Growth_Benchmark()
            # 读取每日固定费率之和
            daily_sum_fixed_fee = self.Calculate_Daily_Sum_Fixed_Fee()
            # 创建每日固定费前年化收益率表
            before_fixed_fee_annualized_daily_return_table = Create_Table_module.Create_Before_Fixed_Fee_Annualized_Daily_Return_Table(
                db_info=self, daily_sum_fixed_fee=daily_sum_fixed_fee,
                daily_growth=daily_growth, daily_growth_benchmark=daily_growth_benchmark)
            # 设置属性
            setattr(self, 'before_fixed_fee_annualized_daily_return_table',
                    before_fixed_fee_annualized_daily_return_table)
            # 添加解释
            self.data_dict[
                'before_fixed_fee_annualized_daily_return_table'] = '每日固定费前年化收益率表，一共{}条数据'.format(
                0 if before_fixed_fee_annualized_daily_return_table is None else len(
                    before_fixed_fee_annualized_daily_return_table))
            # 添加确认信息
            self.read_dict.update({'before_fixed_fee_annualized_daily_return_table': True})
            # 显示结果
            if self.show:
                print('已计算：每日固定费前年化收益率表')
        return self.before_fixed_fee_annualized_daily_return_table

    def Create_Overcome_Benchmark_Ratio_Table(self) -> pd.DataFrame:
        """
        创建业绩比较基准胜率表
        :return: DataFrame, 产品战胜业绩比较基准下限、上限和中枢的比率，index是日期，
                columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
                分别对应的是表1：近7日，近一个月、近三个月、近半年、
                            表2：近一年、近两年、近三年、
                            表3：本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'overcome_benchmark_ratio_table1' not in self.read_dict.keys() \
                or 'overcome_benchmark_ratio_table2' not in self.read_dict.keys() \
                or 'overcome_benchmark_ratio_table3' not in self.read_dict.keys():
            # 读取胜率数据
            overcome_benchmark_ratio = self.Calculate_Overcome_Benchmark_Ratio()
            # 创建业绩比较基准胜率表
            overcome_benchmark_ratio_table1, overcome_benchmark_ratio_table2, overcome_benchmark_ratio_table3 = \
                Create_Table_module.Create_Overcome_Benchmark_Ratio_Table(
                    db_info=self, overcome_benchmark_ratio=overcome_benchmark_ratio)
            # 设置属性
            setattr(self, 'overcome_benchmark_ratio_table1', overcome_benchmark_ratio_table1)
            setattr(self, 'overcome_benchmark_ratio_table2', overcome_benchmark_ratio_table2)
            setattr(self, 'overcome_benchmark_ratio_table3', overcome_benchmark_ratio_table3)
            # 添加解释
            self.data_dict['overcome_benchmark_ratio_table1'] = '业绩比较基准胜率表1，一共{}条数据'.format(
                0 if overcome_benchmark_ratio_table1 is None else len(overcome_benchmark_ratio_table1))
            self.data_dict['overcome_benchmark_ratio_table2'] = '业绩比较基准胜率表2，一共{}条数据'.format(
                0 if overcome_benchmark_ratio_table2 is None else len(overcome_benchmark_ratio_table2))
            self.data_dict['overcome_benchmark_ratio_table3'] = '业绩比较基准胜率表3，一共{}条数据'.format(
                0 if overcome_benchmark_ratio_table3 is None else len(overcome_benchmark_ratio_table3))
            # 添加确认信息
            self.read_dict.update({'overcome_benchmark_ratio_table1': True})
            self.read_dict.update({'overcome_benchmark_ratio_table2': True})
            self.read_dict.update({'overcome_benchmark_ratio_table3': True})
            # 显示结果
            if self.show:
                print('已计算：业绩比较基准胜率表1-3')
        return self.overcome_benchmark_ratio_table1, self.overcome_benchmark_ratio_table2, self.overcome_benchmark_ratio_table3

    def Create_Open_Period_Overcome_Benchmark_Ratio_Table(self) -> pd.DataFrame:
        """
        创建投资周期业绩比较基准胜率表
        :return: DataFrame, 产品战胜业绩比较基准下限、上限和中枢的比率，index是日期，
                columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
        """
        # 如果没有读取过
        if 'open_period_overcome_benchmark_ratio_table' not in self.read_dict.keys():
            # 读取胜率数据
            open_period_overcome_benchmark_ratio = self.Calculate_Open_Period_Overcome_Benchmark_Ratio()
            # 创建投资周期业绩比较基准胜率表
            open_period_overcome_benchmark_ratio_table = \
                Create_Table_module.Create_Open_Period_Overcome_Benchmark_Ratio_Table(
                    db_info=self, open_period_overcome_benchmark_ratio=open_period_overcome_benchmark_ratio)
            # 设置属性
            setattr(self, 'open_period_overcome_benchmark_ratio_table', open_period_overcome_benchmark_ratio_table)
            # 添加解释
            self.data_dict[
                'open_period_overcome_benchmark_ratio_table'] = '业绩比较基准胜率表1，一共{}条数据'.format(
                0 if open_period_overcome_benchmark_ratio_table is None else len(
                    open_period_overcome_benchmark_ratio_table))
            # 添加确认信息
            self.read_dict.update({'open_period_overcome_benchmark_ratio_table': True})
            # 显示结果
            if self.show:
                print('已计算：投资周期业绩比较基准胜率表')
        return self.open_period_overcome_benchmark_ratio_table

    def Create_Net_Value_Under_One_Ratio_Table(self) -> pd.DataFrame:
        """
        创建破净率表
        :return: DataFrame, 产品破净率表，index是日期，
            columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
            分别对应的是表1：近7日，近一个月、近三个月、近半年、
                        表2：近一年、近两年、近三年、
                        表3：本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'net_value_under_one_ratio_table1' not in self.read_dict.keys() \
                or 'net_value_under_one_ratio_table2' not in self.read_dict.keys() \
                or 'net_value_under_one_ratio_table3' not in self.read_dict.keys():
            # 读取胜率数据
            net_value_under_one_ratio = self.Calculate_Net_Value_Under_One_Ratio()
            # 创建业绩比较基准胜率表
            net_value_under_one_ratio_table1, net_value_under_one_ratio_table2, net_value_under_one_ratio_table3 = \
                Create_Table_module.Create_Net_Value_Under_One_Ratio_Table(
                    db_info=self, net_value_under_one_ratio=net_value_under_one_ratio)
            # 设置属性
            setattr(self, 'net_value_under_one_ratio_table1', net_value_under_one_ratio_table1)
            setattr(self, 'net_value_under_one_ratio_table2', net_value_under_one_ratio_table2)
            setattr(self, 'net_value_under_one_ratio_table3', net_value_under_one_ratio_table3)
            # 添加解释
            self.data_dict['net_value_under_one_ratio_table1'] = '破净率表1，一共{}条数据'.format(
                0 if net_value_under_one_ratio_table1 is None else len(net_value_under_one_ratio_table1))
            self.data_dict['net_value_under_one_ratio_table2'] = '破净率表2，一共{}条数据'.format(
                0 if net_value_under_one_ratio_table2 is None else len(net_value_under_one_ratio_table2))
            self.data_dict['net_value_under_one_ratio_table3'] = '破净率表3，一共{}条数据'.format(
                0 if net_value_under_one_ratio_table3 is None else len(net_value_under_one_ratio_table3))
            # 添加确认信息
            self.read_dict.update({'net_value_under_one_ratio_table1': True})
            self.read_dict.update({'net_value_under_one_ratio_table2': True})
            self.read_dict.update({'net_value_under_one_ratio_table3': True})
            # 显示结果
            if self.show:
                print('已计算：破净率表1-3')
        return self.net_value_under_one_ratio_table1, self.net_value_under_one_ratio_table2, self.net_value_under_one_ratio_table3

    def Create_Open_Period_Net_Value_Under_One_Ratio_Table(self) -> pd.DataFrame:
        """
        创建投资周期业绩的破净率表
        :return: DataFrame, 产品战胜业绩比较基准下限、上限和中枢的比率，index是日期，
                columns包含['product_id', 'calculate_date', **, 'valid', 'create_time', 'update_time']
                分别对应的是表1：近7日，近一个月、近三个月、近半年、
                            表2：近一年、近两年、近三年、
                            表3：本月以来、本季以来、今年以来、成立以来。
        """
        # 如果没有读取过
        if 'open_period_net_value_under_one_ratio_table' not in self.read_dict.keys():
            # 读取胜率数据
            open_period_net_value_under_one_ratio = self.Calculate_Open_Period_Net_Value_Under_One_Ratio()
            # 创建投资周期业绩比较基准胜率表
            open_period_net_value_under_one_ratio_table = \
                Create_Table_module.Create_Open_Period_Net_Value_Under_One_Ratio_Table(
                    db_info=self, open_period_net_value_under_one_ratio=open_period_net_value_under_one_ratio)
            # 设置属性
            setattr(self, 'open_period_net_value_under_one_ratio_table',
                    open_period_net_value_under_one_ratio_table)
            # 添加解释
            self.data_dict['open_period_net_value_under_one_ratio_table'] = \
                '投资周期业绩的破净率表，一共{}条数据'.format(
                    0 if open_period_net_value_under_one_ratio_table is None else len(
                        open_period_net_value_under_one_ratio_table))
            # 添加确认信息
            self.read_dict.update({'open_period_net_value_under_one_ratio_table': True})
            # 显示结果
            if self.show:
                print('已计算：投资周期业绩的破净率表')
        return self.open_period_net_value_under_one_ratio_table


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
        use_text = 'index_calculator'
        index_calculator = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(IndexCalculator)(
            product_id=product_id)
        # 第二步，获取合并后的净值数据
        use_text = 'combined_net_value'
        combined_net_value = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Combined_Net_Value)()
        # 第三步，获取每日增长率数据
        use_text = 'interpolate_net_value\ndaily_growth'
        interpolate_net_value, daily_growth = mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=2)(
            index_calculator.Calculate_Interpolate_Net_Value_Daily_Growth)()
        # 第四步，计算业绩比较基准的每日增长率
        use_text = 'daily_growth_benchmark'
        daily_growth_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Daily_Growth_Benchmark)()
        # 第五步，创建每日增长率表
        use_text = 'daily_growth_table'
        daily_growth_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Daily_Growth_Table)()
        # 第六步，计算累计净值与单位净值的比例
        use_text = 'accumulated_net_ratio'
        accumulated_net_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Accumulated_Net_Ratio)()
        # 第七步，计算累计收益率
        use_text = 'accumulated_return'
        accumulated_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Accumulated_Return)()
        # 第八步，计算业绩比较基准的累计收益率
        use_text = 'accumuluated_return_benchmmark'
        accumulated_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Accumulated_Return_Benchmark)()
        # 第九步，计算累计收益率表
        use_text = 'accumulated_return_table'
        accumulated_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Accumulated_Return_Table)()
        # 第十步，获取业绩比较基准插值后结果
        use_text = 'interpolate_net_value_benchmark'
        interpolate_net_value_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Interpolate_Net_Value_Benchmark)()
        # 第十一步，创建插值净值表
        use_text = 'interpolate_net_value_table'
        interpolate_net_value_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Interpolate_Net_Value_Table)()
        # 第十二步，计算年化单利收益率
        use_text = 'annualized_simple_return'
        annualized_simple_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Annualized_Simple_Return)()
        # 第十三步，计算业绩比较基准的年化单利收益率
        use_text = 'annualized_simple_return_benchmark'
        annualized_simple_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Annualized_Simple_Return_Benchmark)()
        # 第十四步，计算年化单利收益率表
        use_text = 'annualized_simple_return_table'
        annualized_simple_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Create_Annualized_Simple_Return_Table)()
        # 第十五步，计算年化复利收益率
        use_text = 'annualized_compound_return'
        annualized_compound_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Annualized_Compound_Return)()
        # 第十六步，计算业绩比较基准的年化复利收益率
        use_text = 'annualized_compound_return_benchmark'
        annualized_compound_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Annualized_Compound_Return_Benchmark)()
        # 第十七步，计算年化复利收益率表
        use_text = 'annualized_compound_return_table'
        annualized_compound_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Create_Annualized_Compound_Return_Table)()
        # 第十八步，计算每日年化收益率表
        use_text = 'annualized_daily_return_table'
        annualized_daily_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Create_Annualized_Daily_Return_Table)()
        # 第十九步，计算最大回撤
        use_text = 'max_drawdown'
        max_drawdown = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Max_Drawdown)()
        # 第二十步，计算最大回撤时间表
        use_text = 'max_drawdown_time_table'
        max_drawdown_time_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Create_Max_Drawdown_Time_Table)()
        # 第二十一步，计算业绩比较基准的最大回撤
        use_text = 'max_drawdown_benchmark'
        max_drawdown_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Max_Drawdown_Benchmark)()
        # 第二十二步，计算最大回撤表
        use_text = 'max_drawdown_table'
        max_drawdown_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Create_Max_Drawdown_Table)()
        # 第二十三步，计算波动率
        use_text = 'volatility_seven_day_basis'
        volatility_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Volatility_Seven_Day_Basis)()
        # 第二十四步，计算业绩比较基准的波动率
        use_text = 'volatility_benchmark_seven_day_basis'
        volatility_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Volatility_Benchmark_Seven_Day_Basis)()
        # 第二十五步，计算波动率表
        use_text = 'volatility_seven_day_basis_table'
        volatility_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Create_Volatility_Seven_Day_Basis_Table)()
        # 第二十六步，计算7日年化收益率的超额收益率
        use_text = 'seven_day_annualized_excess_return'
        seven_day_annualized_excess_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Seven_Day_Annualized_Excess_Return)()
        # 第二十七步，计算下行波动率
        use_text = 'downward_volatility_seven_day_basis'
        downward_volatility_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Downward_Volatility_Seven_Day_Basis)()
        # 第二十八步，计算业绩比较基准的7日年化收益率的超额收益率
        use_text = 'seven_day_annualized_simple_excess_return_benchmark'
        seven_day_annualized_simple_excess_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict,text=use_text)(index_calculator.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Benchmark)()
        # 第二十九步，计算业绩比较基准的下行波动率
        use_text = 'downward_volatility_benchmark_seven_day_basis'
        downward_volatility_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Downward_Volatility_Benchmark_Seven_Day_Basis)()
        # 第三十步，计算下行波动率表
        use_text = 'downward_volatility_seven_day_basis_table'
        downward_volatility_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Create_Downward_Volatility_Seven_Day_Basis_Table)()
        # 第三十一步，计算偏度
        use_text = 'skewness_seven_day_basis'
        skewness_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Skewness_Seven_Day_Basis)()
        # 第三十二步，计算业绩比较基准的偏度
        use_text = 'skewness_benchmark_seven_day_basis'
        skewness_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Skewness_Benchmark_Seven_Day_Basis)()
        # 第三十三步，计算偏度表
        use_text = 'skewness_seven_day_basis_table1-3'
        skewness_seven_day_basis_table1, skewness_seven_day_basis_table2, skewness_seven_day_basis_table3 = mydb_module.Try_Except2(
            use_dict=use_dict, text=use_text, num=3)(index_calculator.Create_Skewness_Seven_Day_Basis_Table)()
        # 第三十四步，计算峰度
        use_text = 'kurtosis_seven_day_basis'
        kurtosis_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Kurtosis_Seven_Day_Basis)()
        # 第三十五步，计算业绩比较基准的峰度
        use_text = 'kurtosis_benchmark_seven_day_basis'
        kurtosis_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Kurtosis_Benchmark_Seven_Day_Basis)()
        # 第三十六步，计算峰度表
        use_text = 'kurtosis_seven_day_basis_table1-3'
        kurtosis_seven_day_basis_table1, kurtosis_seven_day_basis_table2, kurtosis_seven_day_basis_table3 = mydb_module.Try_Except2(
            use_dict=use_dict, text=use_text, num=3)(index_calculator.Create_Kurtosis_Seven_Day_Basis_Table)()
        # 第三十七步，计算7日年化收益率不同统计周期的均值
        use_text = 'annualized_mean_excess_return'
        annualized_mean_excess_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Annualized_Mean_Excess_Return)()
        # 第三十八步，计算夏普比率
        use_text = 'sharpe_seven_day_basis'
        sharpe_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Sharpe_Seven_Day_Basis)()
        # 第三十九步，计算业绩比较基准的7日年化收益率不同统计周期的均值
        use_text = 'annualized_simple_mean_excess_return_benchmark'
        annualized_simple_mean_excess_return_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Annualized_Simple_Mean_Excess_Return_Benchmark)()
        # 第四十步，计算业绩比较基准的夏普比率
        use_text = 'sharpe_benchmark_seven_day_basis'
        sharpe_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Sharpe_Benchmark_Seven_Day_Basis)()
        # 第四十一步，计算夏普比率表
        use_text = 'sharpe_seven_day_basis_table'
        sharpe_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Sharpe_Seven_Day_Basis_Table)()
        # 第四十二步，计算索提诺比率
        use_text = 'sortino_seven_day_basis'
        sortino_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Sortino_Seven_Day_Basis)()
        # 第四十三步，计算业绩比较基准的索提诺比率
        use_text = 'sortino_benchmark_seven_day_basis'
        sortino_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Sortino_Benchmark_Seven_Day_Basis)()
        # 第四十四步，计算索提诺比率表
        use_text = 'sortino_seven_day_basis_table'
        sortino_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Create_Sortino_Seven_Day_Basis_Table)()
        # 第四十五步，计算卡玛比率
        use_text = 'calmar_seven_day_basis'
        calmar_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Calmar_Seven_Day_Basis)()
        # 第四十六步，计算业绩比较基准的卡玛比率
        use_text = 'calmar_benchmark_seven_day_basis'
        calmar_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Calmar_Benchmark_Seven_Day_Basis)()
        # 第四十七步，计算卡码比率表
        use_text = 'calmar_seven_day_basis_table1-3'
        calmar_seven_day_basis_table1, calmar_seven_day_basis_table2, calmar_seven_day_basis_table3 = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(
                index_calculator.Create_Calmar_Seven_Day_Basis_Table)()
        # 第四十八步，计算每日固定费率
        use_text = 'daily_sum_fixed_fee'
        daily_sum_fixed_fee = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Daily_Sum_Fixed_Fee)()
        # 第四十九步，计算固定费前累计收益率
        use_text = 'before_fixed_fee_accumulated_return'
        before_fixed_fee_accumulated_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Before_Fixed_Fee_Accumulated_Return)()
        # 第五十步，计算固定费前累计收益率表
        use_text = 'before_fixed_fee_accumulated_return_table'
        before_fixed_fee_accumulated_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Create_Before_Fixed_Fee_Accumulated_Return_Table)()
        # 第五十一步，计算固定费前年化单利收益率
        use_text = 'before_fixed_fee_annualized_simple_return'
        before_fixed_fee_annualized_simple_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Before_Fixed_Fee_Annualized_Simple_Return)()
        # 第五十二步，计算固定费前年化单利收益率表
        use_text = 'before_fixed_fee_annualized_simple_return_table'
        before_fixed_fee_annualized_simple_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Create_Before_Fixed_Fee_Annualized_Simple_Return_Table)()
        # 第五十三步，计算固定费前年化复利收益率
        use_text = 'before_fixed_fee_annualized_compound_return'
        before_fixed_fee_annualized_compound_return = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Before_Fixed_Fee_Annualized_Compound_Return)()
        # 第五十四步，计算固定费前年化复利收益率表
        use_text = 'before_fixed_fee_annualized_compound_return'
        before_fixed_fee_annualized_compound_return_table = mydb_module.Try_Except2(
            use_dict=use_dict, text=use_text)(index_calculator.Create_Before_Fixed_Fee_Annualized_Compound_Return_Table)()
        # 第五十五步，计算7日年化收益率的市场超额收益率
        use_text = 'seven_day_annualized_simple_excess_return_market'
        seven_day_annualized_simple_excess_return_market = mydb_module.Try_Except2(
            use_dict=use_dict, text=use_text)(index_calculator.Calculate_Seven_Day_Annualized_Simple_Excess_Return_Market)()
        # 第五十六步，计算7日年化收益率的超额收益率表
        use_text = 'excess_return_seven_day_basis_table'
        excess_return_seven_day_basis_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Create_Excess_Return_Seven_Day_Basis_Table)()
        # 第五十七步，计算beta值
        use_text = 'beta_seven_day_basis'
        beta_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Beta_Seven_Day_Basis)()
        # 第五十八步，计算业绩比较基准beta值
        use_text = 'beta_benchmark_seven_day_basis'
        beta_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Beta_Benchmark_Seven_Day_Basis)()
        # 第五十九步，计算beta值表
        use_text = 'beta_seven_day_basis_table1-3'
        beta_seven_day_basis_table1, beta_seven_day_basis_table2, beta_seven_day_basis_table3 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(index_calculator.Create_Beta_Seven_Day_Basis_Table)()
        # 第六十步，计算市场超额收益率的均值
        use_text = 'annualized_simple_mean_excess_return_market'
        annualized_simple_mean_excess_return_market = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(index_calculator.Calculate_Annualized_Simple_Mean_Excess_Return_Market)()
        # 第六十一步，计算jensen值
        use_text = 'jensen_seven_day_basis'
        jensen_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Jensen_Seven_Day_Basis)()
        # 第六十二步，计算业绩比较基准jensen值
        use_text = 'jensen_benchmark_seven_day_basis'
        jensen_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Jensen_Benchmark_Seven_Day_Basis)()
        # 第六十三步，计算jensen值表
        use_text = 'jensen_seven_day_basis_table1-3'
        jensen_seven_day_basis_table1, jensen_seven_day_basis_table2, jensen_seven_day_basis_table3 = mydb_module.Try_Except2(
            use_dict=use_dict, text=use_text, num=3)(
            index_calculator.Create_Jensen_Seven_Day_Basis_Table)()
        # 第六十四步，计算跟踪误差
        use_text = 'tracking_error_seven_day_basis'
        tracking_error_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Tracking_Error_Seven_Day_Basis)()
        # 第六十五步，计算业绩比较基准跟踪误差
        use_text = 'tracking_error_benchmark_seven_day_basis'
        tracking_error_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Tracking_Error_Benchmark_Seven_Day_Basis)()
        # 第六十六步，计算跟踪误差表
        use_text = 'tracking_error_seven_day_basis_table1-3'
        tracking_error_seven_day_basis_table1, tracking_error_seven_day_basis_table2, tracking_error_seven_day_basis_table3 = mydb_module.Try_Except2(
            use_dict=use_dict, text=use_text, num=3)(
            index_calculator.Create_Tracking_Error_Seven_Day_Basis_Table)()
        # 第六十七步，计算信息比率
        use_text = 'information_ratio_seven_day_basis'
        information_ratio_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Information_Ratio_Seven_Day_Basis)()
        # 第六十八步，计算业绩比较基准信息比率
        use_text = 'information_ratio_benchmark_seven_day_basis'
        information_ratio_benchmark_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Information_Ratio_Benchmark_Seven_Day_Basis)()
        # 第六十九步，计算信息比率表
        use_text = 'information_ratio_seven_day_basis_table1-3'
        information_ratio_seven_day_basis_table1, information_ratio_seven_day_basis_table2, information_ratio_seven_day_basis_table3 = mydb_module.Try_Except2(
            use_dict=use_dict, text=use_text, num=3)(
            index_calculator.Create_Information_Ratio_Seven_Day_Basis_Table)()
        # 第七十步，计算近7日指标的补充表
        use_text = 'seven_day_supplement_table'
        seven_day_supplement_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Seven_Day_Supplement_Table)()
        # 第七十一步，计算本月以来的指标补充表
        use_text = 'this_month_supplement_table1-4'
        (this_month_supplement_return_table, this_month_supplement_before_fixed_fee_return_table,
         this_month_supplement_risk_table, this_month_supplement_risk_adjust_return_table) = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=4)(
                index_calculator.Create_This_Month_Supplement_Table)()
        # 第七十二步，计算近9个月指标
        use_text = 'nine_month_index'
        nine_month_index = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Nine_Month_Index)()
        # 第七十三步，计算兴银理财定制表
        use_text = 'xinyin_customise_index_table'
        xinyin_customise_index_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Xingyin_Customise_Index_Table)()
        # 第七十四步，计算投资周期指标
        use_text = 'open_period_index'
        open_period_index = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Open_Period_Index)()
        # 第七十五步，计算业绩比较基准的投资周期指标
        use_text = 'open_period_index_benchmark'
        open_period_index_benchmark = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Open_Period_Index_Benchmark)()
        # 第七十六步，计算投资周期指标表
        use_text = 'open_period_index_table1-5'
        (open_period_return_table, open_period_before_fixed_fee_return_table,
         open_period_risk_table, open_period_risk_adjust_return_table,
         open_period_information_ratio_table) = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=5)(
                index_calculator.Create_Open_Period_Index_Table)()
        # 第七十七步，计算投资周期最大回撤表
        use_text = 'open_period_max_drawdown_table'
        open_period_max_drawdown_table = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
                index_calculator.Create_Open_Period_Max_Drawdown_Table)()
        # 第七十八步，计算累计收益率表2，作为累计收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'accumulated_return_table2'
        accumulated_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Accumulated_Return_Table2)()
        # 第七十九步，计算年化单利收益率表2，作为年化单利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'annualized_simple_return_table2'
        annualized_simple_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Annualized_Simple_Return_Table2)()
        # 第八十步，计算年化复利收益率表2，作为年化复利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'annualized_compound_return_table2'
        annualized_compound_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Annualized_Compound_Return_Table2)()
        # 第八十一步，计算固定费前累计收益率表2，作为固定费前累计收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'before_fixed_fee_accumulated_return_table2'
        before_fixed_fee_accumulated_return_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Before_Fixed_Fee_Accumulated_Return_Table2)()
        # 第八十二步，计算固定费前年化单利收益率表2，作为固定费前年化单利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'before_fixed_fee_annualized_simple_return_table2'
        before_fixed_fee_annualized_simple_return_table2 = mydb_module.Try_Except2(use_dict=use_dict,
                                                                                   text=use_text)(
            index_calculator.Create_Before_Fixed_Fee_Annualized_Simple_Return_Table2)()
        # 第八十三步，计算固定费前年化复利收益率表2，作为固定费前年化复利收益率表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'before_fixed_fee_annualized_compound_return_table2'
        before_fixed_fee_annualized_compound_return_table2 = mydb_module.Try_Except2(use_dict=use_dict,
                                                                                     text=use_text)(
            index_calculator.Create_Before_Fixed_Fee_Annualized_Compound_Return_Table2)()
        # 第八十四步，计算业绩比较基准中枢的最大回撤
        use_text = 'max_drawdown_benchmark_middle'
        max_drawdown_benchmark_middle = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Max_Drawdown_Benchmark_Middle)()
        # 第八十五步，计算最大回撤表2，作为最大回撤表的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'max_drawdown_table2'
        max_drawdown_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Max_Drawdown_Table2)()
        # 第八十六步，计算业绩比较基准中枢的近7日年化收益率
        use_text = 'seven_day_annualized_simple_return_benchmark_middle'
        seven_day_annualized_simple_return_benchmark_middle = mydb_module.Try_Except2(
            use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Seven_Day_Annualized_Simple_Return_Benchmark_Middle)()
        # 第八十七步，计算业绩比较基准中枢的波动率
        use_text = 'volatility_benchmark_middle_seven_day_basis'
        volatility_benchmark_middle_seven_day_basis = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Volatility_Benchmark_Middle_Seven_Day_Basis)()
        # 第八十八步，计算波动率2，作为波动率的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'volatility_seven_day_basis_table2'
        volatility_seven_day_basis_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Volatility_Seven_Day_Basis_Table2)()
        # 第八十九步，计算业绩比较基准中枢的下行波动率
        use_text = 'downward_volatility_benchmark_middle_seven_day_basis'
        downward_volatility_benchmark_middle_seven_day_basis = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
                index_calculator.Calculate_Downward_Volatility_Benchmark_Middle_Seven_Day_Basis)()
        # 第九十步，计算下行波动率2，作为下行波动率的补充，需要新增业绩比较基准中枢和是否低于、偏离度等
        use_text = 'downward_volatility_seven_day_basis_table2'
        downward_volatility_seven_day_basis_table2 = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Downward_Volatility_Seven_Day_Basis_Table2)()
        # 第九十一步，计算固定费前的每日年化收益率表
        use_text = 'before_fixed_fee_annualized_daily_return_table'
        before_fixed_fee_annualized_daily_return_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Before_Fixed_Fee_Annualized_Daily_Return_Table)()
        # 第九十二步，计算产品战胜业绩比较基准的胜率
        use_text = 'overcome_benchmark_ratio'
        overcome_benchmark_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Overcome_Benchmark_Ratio)()
        # 第九十三步，计算产品战胜业绩比较基准的胜率表
        use_text = 'overcome_benchmark_ratio_table1-3'
        overcome_benchmark_ratio_table1, overcome_benchmark_ratio_table2, overcome_benchmark_ratio_table3 = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(
                index_calculator.Create_Overcome_Benchmark_Ratio_Table)()
        # 第九十四步，计算投资周期的产品战胜业绩比较基准的胜率
        use_text = 'open_period_overcome_benchmark_ratio'
        open_period_overcome_benchmark_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Open_Period_Overcome_Benchmark_Ratio)()
        # 第九十五步，计算投资周期的产品战胜业绩比较基准的胜率表
        use_text = 'open_period_overcome_benchmark_ratio_table'
        open_period_overcome_benchmark_ratio_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Open_Period_Overcome_Benchmark_Ratio_Table)()
        # 第九十六步，计算产品的破净率
        use_text = 'net_value_under_one_ratio'
        net_value_under_one_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Net_Value_Under_One_Ratio)()
        # 第九十七步，计算产品的破净率表
        use_text = 'net_value_under_one_ratio_table1-3'
        net_value_under_one_ratio_table1, net_value_under_one_ratio_table2, net_value_under_one_ratio_table3 = \
            mydb_module.Try_Except2(use_dict=use_dict, text=use_text, num=3)(
                index_calculator.Create_Net_Value_Under_One_Ratio_Table)()
        # 第九十八步，计算投资周期的产品破净率表
        use_text = 'open_period_net_value_under_one_ratio'
        open_period_net_value_under_one_ratio = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Calculate_Open_Period_Net_Value_Under_One_Ratio)()
        # 第九十九步，计算投资周期的产品破净率表
        use_text = 'open_period_net_value_under_one_ratio_table'
        open_period_net_value_under_one_ratio_table = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(
            index_calculator.Create_Open_Period_Net_Value_Under_One_Ratio_Table)()
        # 保存结果
        result[name] = {
            'db_index_calculator': index_calculator,
            'combined_net_value': combined_net_value,
            'interpolate_net_value': interpolate_net_value,
            'daily_growth': daily_growth,
            'daily_growth_benchmark': daily_growth_benchmark,
            'daily_growth_table': daily_growth_table,
            'accumulated_return_benchmark': accumulated_return_benchmark,
            'interpolate_net_value_benchmark': interpolate_net_value_benchmark,
            'interpolate_net_value_table': interpolate_net_value_table,
            'accumulated_net_ratio': accumulated_net_ratio,
            'accumulated_return': accumulated_return,
            'accumulated_return_table': accumulated_return_table,
            'annualized_simple_return': annualized_simple_return,
            'annualized_simple_return_benchmark': annualized_simple_return_benchmark,
            'annualized_simple_return_table': annualized_simple_return_table,
            'annualized_compound_return': annualized_compound_return,
            'annualized_compound_return_benchmark': annualized_compound_return_benchmark,
            'annualized_compound_return_table': annualized_compound_return_table,
            'annualized_daily_return_table': annualized_daily_return_table,
            'max_drawdown': max_drawdown,
            'max_drawdown_time_table': max_drawdown_time_table,
            'max_drawdown_benchmark': max_drawdown_benchmark,
            'max_drawdown_table': max_drawdown_table,
            'volatility_seven_day_basis': volatility_seven_day_basis,
            'volatility_benchmark_seven_day_basis': volatility_benchmark_seven_day_basis,
            'volatility_seven_day_basis_table': volatility_seven_day_basis_table,
            'seven_day_annualized_excess_return': seven_day_annualized_excess_return,
            'downward_volatility_seven_day_basis': downward_volatility_seven_day_basis,
            'downward_volatility_benchmark_seven_day_basis': downward_volatility_benchmark_seven_day_basis,
            'downward_volatility_seven_day_basis_table': downward_volatility_seven_day_basis_table,
            'skewness_seven_day_basis': skewness_seven_day_basis,
            'skewness_benchmark_seven_day_basis': skewness_benchmark_seven_day_basis,
            'skewness_seven_day_basis_table1': skewness_seven_day_basis_table1,
            'skewness_seven_day_basis_table2': skewness_seven_day_basis_table2,
            'skewness_seven_day_basis_table3': skewness_seven_day_basis_table3,
            'kurtosis_seven_day_basis': kurtosis_seven_day_basis,
            'kurtosis_benchmark_seven_day_basis': kurtosis_benchmark_seven_day_basis,
            'kurtosis_seven_day_basis_table1': kurtosis_seven_day_basis_table1,
            'kurtosis_seven_day_basis_table2': kurtosis_seven_day_basis_table2,
            'kurtosis_seven_day_basis_table3': kurtosis_seven_day_basis_table3,
            'sharpe_seven_day_basis': sharpe_seven_day_basis,
            'sharpe_benchmark_seven_day_basis': sharpe_benchmark_seven_day_basis,
            'sortino_seven_day_basis': sortino_seven_day_basis,
            'sortino_benchmark_seven_day_basis': sortino_benchmark_seven_day_basis,
            'calmar_seven_day_basis': calmar_seven_day_basis,
            'calmar_benchmark_seven_day_basis': calmar_benchmark_seven_day_basis,
            'calmar_seven_day_basis_table1': calmar_seven_day_basis_table1,
            'calmar_seven_day_basis_table2': calmar_seven_day_basis_table2,
            'calmar_seven_day_basis_table3': calmar_seven_day_basis_table3,
            'before_fixed_fee_accumulated_return': before_fixed_fee_accumulated_return,
            'before_fixed_fee_accumulated_return_table': before_fixed_fee_accumulated_return_table,
            'before_fixed_fee_annualized_simple_return': before_fixed_fee_annualized_simple_return,
            'before_fixed_fee_annualized_simple_return_table': before_fixed_fee_annualized_simple_return_table,
            'before_fixed_fee_annualized_compound_return': before_fixed_fee_annualized_compound_return,
            'before_fixed_fee_annualized_compound_return_table': before_fixed_fee_annualized_compound_return_table,
            'excess_return_seven_day_basis_table': excess_return_seven_day_basis_table,
            'beta_seven_day_basis': beta_seven_day_basis,
            'beta_benchmark_seven_day_basis': beta_benchmark_seven_day_basis,
            'beta_seven_day_basis_table1': beta_seven_day_basis_table1,
            'beta_seven_day_basis_table2': beta_seven_day_basis_table2,
            'beta_seven_day_basis_table3': beta_seven_day_basis_table3,
            'jensen_seven_day_basis': jensen_seven_day_basis,
            'jensen_benchmark_seven_day_basis': jensen_benchmark_seven_day_basis,
            'jensen_seven_day_basis_table1': jensen_seven_day_basis_table1,
            'jensen_seven_day_basis_table2': jensen_seven_day_basis_table2,
            'jensen_seven_day_basis_table3': jensen_seven_day_basis_table3,
            'tracking_error_seven_day_basis': tracking_error_seven_day_basis,
            'tracking_error_benchmark_seven_day_basis': tracking_error_benchmark_seven_day_basis,
            'tracking_error_seven_day_basis_table1': tracking_error_seven_day_basis_table1,
            'tracking_error_seven_day_basis_table2': tracking_error_seven_day_basis_table2,
            'tracking_error_seven_day_basis_table3': tracking_error_seven_day_basis_table3,
            'information_ratio_seven_day_basis': information_ratio_seven_day_basis,
            'information_ratio_benchmark_seven_day_basis': information_ratio_benchmark_seven_day_basis,
            'information_ratio_seven_day_basis_table1': information_ratio_seven_day_basis_table1,
            'information_ratio_seven_day_basis_table2': information_ratio_seven_day_basis_table2,
            'information_ratio_seven_day_basis_table3': information_ratio_seven_day_basis_table3,
            'seven_day_supplement_table': seven_day_supplement_table,
            'this_month_supplement_return_table': this_month_supplement_return_table,
            'this_month_supplement_before_fixed_fee_return_table': this_month_supplement_before_fixed_fee_return_table,
            'this_month_supplement_risk_table': this_month_supplement_risk_table,
            'this_month_supplement_risk_adjust_return_table': this_month_supplement_risk_adjust_return_table,
            'nine_month_index': nine_month_index,
            'xinyin_customise_index_table': xinyin_customise_index_table,
            'open_period_index': open_period_index,
            'open_period_index_benchmark': open_period_index_benchmark,
            'open_period_return_table': open_period_return_table,
            'open_period_before_fixed_fee_return_table': open_period_before_fixed_fee_return_table,
            'open_period_risk_table': open_period_risk_table,
            'open_period_risk_adjust_return_table': open_period_risk_adjust_return_table,
            'open_period_information_ratio_table': open_period_information_ratio_table,
            'open_period_max_drawdown_table': open_period_max_drawdown_table,
            'accumulated_return_table2': accumulated_return_table2,
            'annualized_simple_return_table2': annualized_simple_return_table2,
            'annualized_compound_return_table2': annualized_compound_return_table2,
            'before_fixed_fee_accumulated_return_table2': before_fixed_fee_accumulated_return_table2,
            'before_fixed_fee_annualized_simple_return_table2': before_fixed_fee_annualized_simple_return_table2,
            'before_fixed_fee_annualized_compound_return_table2': before_fixed_fee_annualized_compound_return_table2,
            'max_drawdown_benchmark_middle': max_drawdown_benchmark_middle,
            'max_drawdown_table2': max_drawdown_table2,
            'seven_day_annualized_simple_return_benchmark_middle': seven_day_annualized_simple_return_benchmark_middle,
            'volatility_benchmark_middle_seven_day_basis': volatility_benchmark_middle_seven_day_basis,
            'volatility_seven_day_basis_table2': volatility_seven_day_basis_table2,
            'downward_volatility_benchmark_middle_seven_day_basis': downward_volatility_benchmark_middle_seven_day_basis,
            'downward_volatility_seven_day_basis_table2': downward_volatility_seven_day_basis_table2,
            'before_fixed_fee_annualized_daily_return_table': before_fixed_fee_annualized_daily_return_table,
            'overcome_benchmark_ratio': overcome_benchmark_ratio,
            'open_period_overcome_benchmark_ratio': open_period_overcome_benchmark_ratio,
            'open_period_overcome_benchmark_ratio_table': open_period_overcome_benchmark_ratio_table,
            'net_value_under_one_ratio': net_value_under_one_ratio,
            'open_period_net_value_under_one_ratio': open_period_net_value_under_one_ratio,
            'net_value_under_one_ratio_table1': net_value_under_one_ratio_table1,
            'net_value_under_one_ratio_table2': net_value_under_one_ratio_table2,
            'net_value_under_one_ratio_table3': net_value_under_one_ratio_table3,
            'open_period_net_value_under_one_ratio_table': open_period_net_value_under_one_ratio_table,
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
    file_name = '指标计算类测试'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        product_ids = Read_Csv(r'./{}.csv'.format(file_name))
    # 如果不读取cvs
    else:
        # 设置测试的product_id
        product_ids = {
            '业绩比较基准收益率计算1': '01588ec255b84a09a6ed4aaab7964d18',
            '业绩比较基准收益率计算2': '8fb34ea1d1424d9b94c98c2c85cdadd2',
            # '测试是否有问题': '2e8d3e0524a3460a91cf4ea95643e464',
            # '收益率是负的': 'b2c1d391889246e8889e86984e2f69e0',
            # '测试插值净值新增披露净值': '9f29a63cba784ea09592b44bcfb95acb',
            # '成立以来波动率为空': '0accc916a37f45d2a319682e0c281b96',
            # '成立以来波动率为空': 'caeb013cb6564ba9a9fcf6637fe87420',
            # '收益率日期和最大回撤日期不一致':'d8fd23f359664b50a25510e69578bfa7',
            # '本季以来第一天未计算/有万分收益但没有计算': '30b943a4fef940eb8d56171fc3c9d71f',
            # "Timestamp not in index1": 'd3312ce265af4a2bbe7630b11eb0ffcd',
            # "Timestamp not in index2": '11a6fb8d56bd4be7a9e519d6899d53ed',
            # "Timestamp not in index3": '6651546e679c4fc6a5884849f6e53615',
            # "cannot set using a slice indexer with a different length than the value1": 'e90bff393d60472696bd88e234278f4c',
            # "cannot set using a slice indexer with a different length than the value2": '42a0783d7eaa45aaa265aa165e8914f8',
            # "cannot set using a slice indexer with a different length than the value3": '6ca0c70d8a4a4cfcbd736a1dabc9482e',
            # "unsupported operand type(s) for *: 'decimal.Decimal' and 'float'1": '8a9e2221b06b4f04a986ecb7c2107c6f',
            # "unsupported operand type(s) for *: 'decimal.Decimal' and 'float'2": '9a18a25aa0274c24bbb356e14995e37f',
            # '业绩比较基准调整1': '28f4a7e956da41dcb26664a24d3bd088',
            # '业绩比较基准调整2': 'd90829eef92a4c78ac42ba248594bab5',
            # '利率型业绩比较基准2': '4fb2adbba89341108338ad1ecb92d4cb',
            # '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            # '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            # '本季以来收益率异常': 'e9fb3794cd41431bb6c13f4a2e9c925d',
            # '计算结果不为0，但是数据库为0': '0030a5c98fc843839833f59d498aad34',
            # "'NoneType' object has no attribute 'Get_Original_Net_Value'": '00743cd9a8ea4a41af88afba2047b31f',
            # "Neither `start` nor `end` can be NaT": 'ed167081645d4217b94909950903c709',
            # "object of type 'NoneType' has no len()1": '0d3d0e1d57074e31b0d687ca1d738994',
            # "object of type 'NoneType' has no len()2": '34ac71ac79454da590f20532a3252962',
            # "object of type 'NoneType' has no len()3": '32cd1dc48ba24f1d8d30f3114abb4faf',
            # "object of type 'NoneType' has no len()4": '7841a5efe6bf46a4b9b67e1ae64fcf9b',
            # "object of type 'NoneType' has no len()5": '0153e04611834ba58f661ce766d1c3e9',
            # "object of type 'NoneType' has no len()6": '58c19921b49141429cd3e67d6d8cd116',
            # "object of type 'NoneType' has no len()7": 'a3851ff35c98477d825ee7fef82a3339',
            # '数值型和范围型': '02a18ad4873144eabd0a6ed848ee76f5',
            # '开放式单一利率型': '00372b3c24b14c0ebad33b0b1083b2cf',
            # '开放式债券指数型': '000e0987072d40dc886556784254f9b3',
            # '开放式股票指数型': '000a9e4bf7b849caa3324e3037ccfa49',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
