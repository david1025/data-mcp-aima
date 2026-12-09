"""

本模块为指标计算的基类，目的是读取所有数据库相关内容
适用场景：
1、适用于银行理财、公募基金等需要依赖单位净值、累计净值、分红金额、万份收益、每日收益进行计算的产品
2、本模块用于读取数据库的相关属性

"""

"""
导入系统模块
"""
import pandas as pd
import numpy as np
# 导入输出不同颜色的模块，其中Fore是具体颜色的函数，init是初始化，方便窗口使用
from colorama import Fore, init
# 导入时间库
import datetime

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
# 导入参数模块
import Param_Data
# 导入理财的sql语句库
import Wealth_Sql


"""
数据源标识与按数据源切换（供 DataBase_Info_Lh_module 等使用）
- DATA_SOURCE_APIDATA2：录入库 apidata2（默认，连接 key apidata2_IP）
- DATA_SOURCE_BASE：基础库 lh_dc_wealth_investment（连接 key lh_dc_wealth_investment_IP + SQL 模块 Wealth_Sql_Lh）

说明：连接 key 仅用于选择「库」，实际主机由 scripts/Param_Data._pick_host 按本机连接模式
（.pc_name → OPENVPN / IP）自动路由；本机制**不改变默认连接方式**。
"""
DATA_SOURCE_APIDATA2 = 'apidata2'
DATA_SOURCE_BASE = 'lh_dc_wealth_investment'


def _is_base_source(data_source: str) -> bool:
    """判断是否为「基础库」数据源（兼容 _IP 后缀写法）"""
    return data_source in (DATA_SOURCE_BASE, 'lh_dc_wealth_investment_IP')


def _resolve_db_key(data_source: str) -> str:
    """按数据源返回连接 key（host 仍由 Param_Data 按连接模式自动选择）"""
    return 'lh_dc_wealth_investment_IP' if _is_base_source(data_source) else 'apidata2_IP'


def _resolve_sql_module(data_source: str):
    """按数据源返回 SQL 语句模块；基础库需配套 Wealth_Sql_Lh（缺失时给出明确提示）"""
    if _is_base_source(data_source):
        try:
            import Wealth_Sql_Lh
            return Wealth_Sql_Lh
        except ImportError as exc:
            raise ImportError(
                '数据源 {} 需要配套 SQL 模块 Wealth_Sql_Lh.py，但未找到：{}'.format(data_source, exc))
    return Wealth_Sql


class DataBaseInfo:
    """
    指标计算的基类，用于读取数据库相关内容
    """

    def __init__(self, product_id: str = None, show: bool = True,
                 data_source: str = DATA_SOURCE_APIDATA2) -> None:
        """
        初始化基类
        :param product_id: str, 产品ID, 默认为None
        :param show: bool, 是否显示计算过程，默认True
        :param data_source: str, 数据源，默认 DATA_SOURCE_APIDATA2（录入库 apidata2）；
                            可选 DATA_SOURCE_BASE（基础库 lh_dc_wealth_investment）。
                            **仅切换「库 + SQL 模块」，不改动本机默认连接方式**
                            （连接 key 的主机仍由 Param_Data 按连接模式自动路由）
        """
        # 设置数据源（默认录入库，保持既有行为）
        self.data_source = data_source
        # 按数据源选择 SQL 语句模块（默认 Wealth_Sql；基础库走 Wealth_Sql_Lh）
        self.sql = _resolve_sql_module(data_source)
        # 设置展示属性
        self.show = show
        # 如果产品id为None
        if product_id is None:
            # 则抛出异常
            raise ValueError('在创建产品指标计算的基类，产品ID不能为空')
        # 如果不为空
        else:
            # 则将产品id赋值给属性
            self.product_id = product_id
        # 初始化数据库连接
        self.database = mydb_module.CMyDb(dbname=_resolve_db_key(data_source))
        # 设置属性目录
        self.data_dict = {
            'show': '是否显示完成步骤，True表示显示，False表示不显示',
            'product_id': '产品ID',
        }
        # 添加是否已经读取过的字典
        self.read_dict = {
            'show': True,
            'product_id': True,
        }
        # 初始化属性
        self.investment_type = self.Get_Investment_Type()
        self.net_value = self.Get_Net_Value()
        self.has_net_value = self.Get_Has_Net_Value()
        self.product_code = self.Get_Product_Code()
        self.product_start_date = self.Get_Product_Start_Date()
        self.sub_product_start_date = self.Get_Sub_Product_Start_Date()
        self.is_first_sub_product = self.Get_Is_First_Sub_Product()
        self.sub_product_end_date = self.Get_Sub_Product_End_Date()
        self.daily_yield = None
        self.benchmark_type = None
        self.benchmark_daily_growth_database = None
        self.seven_day_annualized_simple_risk_free_return = None
        self.daily_growth_risk_free_return = None
        self.pro_types = None
        self.instruction_fixed_fee = None
        self.history_fixed_fee = None
        self.seven_day_annualized_simple_market_return = None
        self.product_open_date = None
        self.workday_tradeday = None
        return

    def Show_Data(self) -> None:
        """
        展示产品的所有属性
        :return: 无
        """
        # 开始循环展示
        for key, value in self.data_dict.items():
            # 如果属性存在
            if hasattr(self, key):
                # 打印属性和值
                print('{}：{}'.format(key, getattr(self, key)))
                # 如果属性在字典中
                if key in self.data_dict.keys():
                    # 打印属性的解释
                    print('解释：{}'.format(self.data_dict[key]))
        return

    def Get_DataBase_Info(self, name: str, sql: str, is_value: bool = False, set_index: str = None,
                          parse_dates: list = None, settattr: bool = True):
        """
        如果数据库信息中有该信息，直接返回数据库信息
        如果数据库信息中没有该信息，获取数据库信息，并且保存到类变量中
        只读取一个sql语句，如果有多个sql语句，请使用Get_DataBase_Info2
        :param name: str, 获取信息的英文名字
        :param sql: str, 获取信息的sql语句
        :param is_value: bool, 是否获取具体值，默认False，获取DataFrame
        :param set_index: str, 设置DataFrame的index，默认为空
        :param parse_dates: list, 需要转换日期格式的列名列表
        :param settattr: bool, 是否设置属性，默认True
        :return: None or DataFrame or str/int/float
                如果is_value为True，返回具体值，DataFrame的第一个值
                如果is_value为False，返回DataFrame
        """
        # 如果属性里没有该信息，没有读取过该字段
        if not hasattr(self, name) or name not in self.read_dict.keys():
            # 获取相应sql结果
            result = mydb_module.Get_DataBase_Data(database=self.database, sql=sql, parse_dates=parse_dates)
            # 添加已读取结果
            self.read_dict[name] = True
            # 如果有结果
            if result is not None and not result.empty:
                # 如果是获取具体值
                if is_value:
                    # 如果需要保存到属性
                    if settattr:
                        # 保存到类变量中
                        setattr(self, name, result.iloc[0, 0])
                    return result.iloc[0, 0]
                # 如果是获取DataFrame
                else:
                    # 如果需要设置index
                    if set_index is not None:
                        # 先去掉重复的index
                        result.drop_duplicates(subset=[set_index], keep='first', inplace=True)
                        # 设置index
                        result = result.set_index(set_index)
                        # 按照index调整顺序
                        result.sort_index(inplace=True)
                    # 如果需要保存属性
                    if settattr:
                        # 保存到属性
                        setattr(self, name, result)
                    return result
            # 如果没有结果
            else:
                if settattr:
                    # 保存到属性
                    setattr(self, name, None)
            return None
        # 如果属性里有该信息
        else:
            return getattr(self, name, None)

    def Get_Investment_Type(self) -> str:
        """
        获取产品的投资性质
        :return: None or str, 值为投资性质一级
        """
        # 如果没有读取过投资性质
        if 'investment_type' not in self.read_dict.keys():
            # 获取投资性质，自动设置属性
            investment_type = self.Get_DataBase_Info(
                name='investment_type', sql=self.sql.investment_type(self.product_id), is_value=True)
            # 如果结果为空
            if pd.isnull(investment_type):
                raise ValueError('没有获取到投资性质，请检查数据\n产品：{}'.format(self.product_id))
            # 添加解释
            self.data_dict['investment_type'] = '产品的投资性质一级，值为：{}'.format(investment_type)
            # 判断已经读取
            self.read_dict.update({'investment_type': True})
            # 如果展示过程
            if self.show:
                print('已获取：投资性质')
        return self.investment_type

    def Get_Net_Value(self) -> pd.DataFrame:
        """
        获取产品的净值数据
        :return: None or DataFrame, idnex为'net_worth_date', DataFrame列名为
                ['net_worth', 'accumulated_net', 'dividend_amount', 'revenue_per_10k_share', 'yield_7d']
        """
        # 如果没有读取过
        if 'net_value' not in self.read_dict.keys():
            # 获取净值数据，自动设置属性
            net_value = self.Get_DataBase_Info(name='net_value', sql=self.sql.net_value(self.product_id),
                                               set_index='net_worth_date', parse_dates={'net_worth_date': False})
            # 添加解释
            self.data_dict['net_value'] = '产品的原始净值数据，\n' \
                                          '\tindex为：net_worth_date：净值日期，\n' \
                                          '\tDataFrame列名为：\n' \
                                          '\t\tnet_worth：单位净值，\n' \
                                          '\t\taccumulated_net：累计净值，\n' \
                                          '\t\tdividend_amount：分红金额，\n' \
                                          '\t\trevenue_per_10k_share：万份收益，\n' \
                                          '\t\tyield_7d：7日收益率\n' \
                                          '\t一共{}条数据'.format(0 if net_value is None else len(net_value))
            # 判断已经读取
            self.read_dict.update({'net_value': True})
            # 如果展示过程
            if self.show:
                print('已获取：净值数据')
        # 返回属性值
        return self.net_value

    def Get_Has_Net_Value(self) -> bool:
        """
        判断是否有净值数据
        :return: Boolean, True表示有净值数据，False表示没有净值数据
        """
        # 如果之前没有读取过
        if 'has_net_value' not in self.read_dict.keys():
            # 如果有净值数据
            if self.net_value is not None and not self.net_value.empty:
                # 设置结果
                has_net_value = True
                # 如果有净值日期为空
                if self.net_value.index.isnull().any():
                    # 则抛出异常
                    raise ValueError('净值数据中有日期为空值，请检查数据\n产品：{}'.format(self.product_id))
            # 如果没有净值数据
            else:
                # 设置结果
                has_net_value = False
                # 如果展示过程
                if self.show:
                    print('已获取：是否有净值数据')
            # 设置属性
            self.has_net_value = has_net_value
            # 添加解释
            self.data_dict['has_net_value'] = '是否有净值数据，True表示有，False表示没有，值为：{}'.format(has_net_value)
            # 添加到已读取字典
            self.read_dict.update({'has_net_value': True})
            # 如果展示过程
            if self.show:
                print('已获取：是否有净值数据')
        return self.has_net_value

    def Get_Workday_TradeDay(self) -> pd.DataFrame:
        """
        获取相应数据库的交易日、工作日数据
        :return: None or DataFrame, DataFrame列名为
                ['trade_date', 'is_workday', 'is_tradeday']
        """
        # 如果之前没有读取过交易日、工作日数据
        if 'workday_tradeday' not in self.read_dict.keys():
            # 获取交易日、工作日数据，自动设置属性
            workday_tradeday = self.Get_DataBase_Info(name='workday_tradeday', sql=self.sql.workday_tradeday_sql,
                                                      parse_dates={'date': False}, set_index='date')
            # 如果没有数据
            if workday_tradeday is None or workday_tradeday.empty:
                # 则抛出异常
                raise ValueError('没有获取到交易日、工作日数据')
            # 如果有日期为空值
            if workday_tradeday.index.isnull().any():
                # 则抛出异常
                raise ValueError('交易日、工作日数据中有日期为空值，请检查数据\n产品：{}'.format(self.product_id))
            # 添加解释
            self.data_dict['workday_tradeday'] = '相应数据库的交易日、工作日数据，\n' \
                                                 '\tindex为：date：日期，\n' \
                                                 '\tDataFrame列名为：\n' \
                                                 '\t\tis_workday：是否工作日，\n' \
                                                 '\tis_trade_day：是否交易日\n' \
                # 如果展示过程
            if self.show:
                print('已获取：交易日、工作日数据')
            # 判断已经读取
            self.read_dict.update({'workday_tradeday': True})
        return self.workday_tradeday

    def Get_Product_Code(self) -> str:
        """
        获取产品登记编码
        :return: None or str, 值为产品登记编码
        """
        # 如果之前没有读取过
        if 'product_code' not in self.read_dict.keys():
            # 获取产品登记编码，自动设置属性
            product_code = self.Get_DataBase_Info(name='product_code',
                                                  sql=self.sql.product_code_sql(self.product_id), is_value=True)
            # 添加解释
            self.data_dict['product_code'] = '产品登记编码，值为：{}'.format(product_code)
            # 如果展示过程
            if self.show:
                print('已获取：产品登记编码')
            # 判断已经读取
            self.read_dict.update({'product_code': True})
        return self.product_code

    def Get_Product_Start_Date(self) -> pd.Timestamp:
        """
        获取产品登记编码维度的开始日期
        :return: None or TimeStamp, 值为产品登记编码维度的开始日期
        """
        # 如果之前没有读取过
        if 'product_start_date' not in self.read_dict.keys():
            # 获取产品登记编码维度的开始日期，自动设置属性
            product_start_date = self.Get_DataBase_Info(
                name='product_start_date', sql=self.sql.product_start_date_sql(self.product_code),
                is_value=True, parse_dates={'actual_start_date': False})
            # 添加解释
            self.data_dict['product_start_date'] = '产品登记编码维度的开始日期，值为：{}'.format(product_start_date)
            # 如果展示过程
            if self.show:
                print('已获取：产品登记编码维度的开始日期')
            # 添加到已读取字典
            self.read_dict.update({'product_start_date': True})
        return self.product_start_date

    def Get_Sub_Product_Start_Date(self) -> pd.Timestamp:
        """
        获取子产品的开始日期
        :return: None or TimeStamp, 值为子产品的开始日期
        """
        # 如果之前没有读取过
        if 'sub_product_start_date' not in self.read_dict.keys():
            # 获取子产品的开始日期
            sub_product_start_date = self.Get_DataBase_Info(
                name='sub_product_start_date', sql=self.sql.sub_product_start_date_sql(self.product_id),
                is_value=True, parse_dates={'product_start_date': False})
            # 如果子产品的开始日期为空
            if pd.isnull(sub_product_start_date):
                # 则抛出异常
                raise ValueError('没有获取到子产品的开始日期，请检查数据\n产品：{}'.format(self.product_id))
            # 添加属性
            setattr(self, 'sub_product_start_date', sub_product_start_date)
            # 添加解释
            self.data_dict['sub_product_start_date'] = '子产品的开始日期，值为：{}'.format(sub_product_start_date)
            # 如果展示过程
            if self.show:
                print('已获取：子产品的开始日期')
            # 添加到已读取字典
            self.read_dict.update({'sub_product_start_date': True})
        return self.sub_product_start_date

    def Get_Sub_Product_End_Date(self) -> pd.Timestamp:
        """
        获取子产品的结束日期
        :return: None or TimeStamp, 值为子产品的结束日期
        """
        # 判断之前是否读取过
        if 'sub_product_end_date' not in self.read_dict.keys():
            # 获取子产品的结束日期
            sub_product_end_date = self.Get_DataBase_Info(name='sub_product_end_date',
                                                          sql=self.sql.sub_product_end_date_sql(self.product_id),
                                                          is_value=True, parse_dates={'product_end_date': True})
            # 如果子产品的结束日期为空
            if pd.isnull(sub_product_end_date):
                # 则抛出异常
                raise ValueError('没有获取到子产品的结束日期，请检查数据\n产品：{}'.format(self.product_id))
            # 设置属性
            setattr(self, 'sub_product_end_date', sub_product_end_date)
            # 添加解释
            self.data_dict['sub_product_end_date'] = '子产品的结束日期，值为：{}'.format(sub_product_end_date)
            # 如果展示过程
            if self.show:
                print('已获取：子产品的结束日期')
            # 添加到已读取字典
            self.read_dict.update({'sub_product_end_date': True})
        return self.sub_product_end_date

    def Get_Is_First_Sub_Product(self) -> bool:
        """
        获取是否最早成立的产品
        :return: None or Boolean, True表示最早成立的产品，False表示不是最早成立的产品
        """
        # 如果之前没有读取过
        if 'is_first_sub_product' not in self.read_dict.keys():
            # 添加到已读取字典
            self.read_dict.update({'is_first_sub_product': True})
            # 如果母产品没有开始日期
            if self.product_start_date is None or self.sub_product_start_date is None:
                # 设置结果
                is_first_sub_product = None
            # 如果都有数据
            else:
                # 如果是最早成立的产品
                if self.product_start_date == self.sub_product_start_date:
                    # 设置结果
                    is_first_sub_product = True
                # 如果产品成立日期早于子产品成立日期
                elif self.product_start_date < self.sub_product_start_date:
                    # 设置结果
                    is_first_sub_product = False
                # 如果产品成立日期晚于子产品成立日期
                else:
                    raise ValueError('子产品成立日期大于产品成立日期，需要检查！\n'
                                     '产品ID：{}\n'
                                     '子产品成立日期：{}\n'
                                     '产品成立日期：{}\n'.format(
                        self.product_id, self.sub_product_start_date, self.product_start_date))
            # 设置属性
            self.is_first_sub_product = is_first_sub_product
            # 添加解释
            self.data_dict['is_first_sub_product'] = '是否最早成立的产品，值为：{}'.format(is_first_sub_product)
            # 如果展示过程
            if self.show:
                print('已获取：是否最早成立的产品')
        # 返回属性值
        return self.is_first_sub_product

    def Get_Daily_Yield(self) -> pd.DataFrame:
        """
        获取每日收益率
        :return: None or Series, index是DataFrame列名为['yield_date', 'yield']
        """
        # 如果之前没有读取过
        if 'daily_yield' not in self.read_dict.keys():
            # 获取每日收益率
            daily_yield = self.Get_DataBase_Info(name='daily_yield',
                                                 sql=self.sql.daily_yield_sql(self.product_id),
                                                 set_index='yield_date', parse_dates={'yield_date': False},
                                                 settattr=False)
            # 如果返回结果为空
            if daily_yield is None or daily_yield.empty:
                # 直接设置为None
                daily_yield = None
            # 如果返回结果不为空
            else:
                # 如果日期存在空值
                if daily_yield.index.isnull().any():
                    # 则抛出异常
                    raise ValueError('每日收益率数据中有日期为空值，请检查数据\n产品：{}'.format(self.product_id))
                # 调整为Series
                daily_yield = daily_yield['growth_dy']
            # 添加属性
            self.daily_yield = daily_yield
            # 添加解释
            self.data_dict['daily_yield'] = '每日收益率，\n' \
                                            '\tindex为：yield_date：日期\n' \
                                            '\tSeries列名为：\n' \
                                            '\t\tgrowth_dy：收益率\n' \
                                            '\t一共{}条数据'.format(0 if daily_yield is None else len(daily_yield))
            # 判断已经读取
            self.read_dict.update({'daily_yield': True})
            # 如果展示过程
            if self.show:
                print('已获取：每日收益率')
        return self.daily_yield

    def Get_Benchmark_Daily_Growth_DataBase(self) -> pd.DataFrame:
        """
        获取业绩比较基准数据库里的每日增长率
        :return: None or DataFrame, index是calculate_date, 对于数值型、利率型、条件型，是每次调整日期，对于指数型是每日计算日期
                列名为['benchmark_type', 'zp_sale_code', 'daily_growth_benchmark_lower', 'daily_growth_benchmark_upper']
        """
        # 判断之前是否读取过
        if 'benchmark_daily_growth_database' not in self.read_dict.keys():
            # 获取业绩比较基准数据库里的每日增长率
            benchmark_daily_growth_database = self.Get_DataBase_Info(
                name='benchmark_daily_growth_database',
                sql=self.sql.benchmark_daily_growth_sql(product_id=self.product_id),
                set_index='calculate_date', parse_dates={'calculate_date': False}, settattr=False)
            # 如果返回结果为空
            if benchmark_daily_growth_database is None or benchmark_daily_growth_database.empty:
                # 直接设置为None
                benchmark_daily_growth_database = None
            else:
                # 添加属性
                self.benchmark_daily_growth_database = benchmark_daily_growth_database
                # 添加解释
                self.data_dict['benchmark_daily_growth_database'] = '业绩比较基准数据库里的每日增长率，\n' \
                                                                    '\tindex为：calculate_date：计算日期\n' \
                                                                    '\tDataFrame列名为：\n' \
                                                                    '\t\tbenchmark_type：业绩比较基准形式\n' \
                                                                    '\t\tzp_sale_code：智评分组代码\n' \
                                                                    '\t\tdaily_growth_benchmark_lower：业绩比较基准下限每日增长率\n' \
                                                                    '\t\tdaily_growth_benchmark_upper：业绩比较基准上限每日增长率\n' \
                                                                    '\t一共{}条数据'.format(
                    0 if benchmark_daily_growth_database is None else len(benchmark_daily_growth_database))
                # 判断已读取
                self.read_dict.update({'benchmark_daily_growth_database': True})
                if self.show:
                    print('已获取：业绩比较基准数据库里的每日增长率')
        return self.benchmark_daily_growth_database

    def Get_Index_Info(self, index_id) -> pd.DataFrame:
        """
        获取指数信息
        :param index_id: 指数id
        :return: None or DataFrame, index为index_id, DataFrame列名为['index_name', 'index_code', 'index_type']
        """
        # 判断之前是否读取过
        if 'index_info_{}'.format(index_id) not in self.read_dict.keys():
            # 获取指数信息，因为一个产品可能有多个指数，所以这里不直接赋值属性
            index_info = self.Get_DataBase_Info(
                name='index_info_{}'.format(index_id), sql=self.sql.index_info_sql(index_id=index_id),
                settattr=False)
            # 属性添加
            setattr(self, 'index_info_{}'.format(index_id), index_info)
            # 添加解释
            self.data_dict['index_info_{}'.format(index_id)] = '指数信息，index_id为{}，\n' \
                                                               '\tindex为：index_id：指数序号\n' \
                                                               '\tDataFrame列名为：\n' \
                                                               '\t\tindex_name：指数名称\n' \
                                                               '\t\tindex_code：指数代码\n' \
                                                               '\t\tindex_type：指数类型\n' \
                                                               '\t一共{}条数据'.format(
                index_id, 0 if index_info is None else len(index_info))
            # 判断已经读取
            self.read_dict.update({'index_info_{}'.format(index_id): True})
            # 如果展示过程
            if self.show:
                print('已获取：指数信息，ID为{}'.format(index_id))
        # 如果之前读取过
        else:
            # 获取属性
            index_info = getattr(self, 'index_info_{}'.format(index_id), None)
        return index_info

    def Get_Index_Data(self, index_id) -> pd.DataFrame:
        """
        获取指数数据
        :param index_id: 指数id
        :return: None or DataFrame, index为日期，即index_date, DataFrame列名为['index_value', 'index_return']
        """
        # 判断之前是否读取过
        if 'index_data_{}'.format(index_id) not in self.read_dict.keys():
            # 获取指数数据,因为一个产品可能有多个指数，所以这里不直接赋值属性
            index_data = self.Get_DataBase_Info(
                name='index_data_{}'.format(index_id), sql=self.sql.index_data_sql(index_id=index_id),
                set_index='index_date', parse_dates={'index_date': False}, settattr=False)
            # 如果结果不为空，然后日期有空值
            if index_data is not None and not index_data.empty and index_data.index.isnull().any():
                # 则抛出异常
                raise ValueError('指数数据日期有空值，请检查数据\n指数id：{}'.format(index_id))
            # 属性添加
            setattr(self, 'index_data_{}'.format(index_id), index_data)
            # 添加解释
            self.data_dict['index_data_{}'.format(index_id)] = '指数数据，index_id为{}，\n' \
                                                               '\tindex为：index_date：指数日期\n' \
                                                               '\tDataFrame列名为：\n' \
                                                               '\t\tindex_value：指数值\n' \
                                                               '\t\tindex_return：指数收益率\n' \
                                                               '\t一共{}条数据'.format(
                index_id, 0 if index_data is None else len(index_data))
            # 判断已经读取
            self.read_dict.update({'index_data_{}'.format(index_id): True})
            # 如果展示过程
            if self.show:
                print('已获取：指数数据，ID为{}'.format(index_id))
        # 如果之前读取过
        else:
            # 获取属性
            index_data = getattr(self, 'index_data_{}'.format(index_id), None)
        return index_data

    def Get_Seven_Day_Annualized_Simple_Risk_Free_Return(self) -> pd.Series:
        """
        获取七日年化无风险收益率
        :return: DataFrame, index为日期，即index_date, DataFrame列名为['seven_day_annualized_simple_risk_free_return']
        """
        # 判断之前是否读取过
        if 'seven_day_annualized_simple_risk_free_return' not in self.read_dict.keys():
            # 获取七日年化无风险收益率
            seven_day_annualized_simple_risk_free_return = self.Get_DataBase_Info(
                name='seven_day_annualized_simple_risk_free_return',
                sql=self.sql.risk_free_rate_seven_day_annualized_return_sql(self.sub_product_start_date),
                set_index='calculate_date', parse_dates={'calculate_date': False}, settattr=True)
            # 如果结果不为空，然后日期有空值
            if seven_day_annualized_simple_risk_free_return is not None and not seven_day_annualized_simple_risk_free_return.empty and seven_day_annualized_simple_risk_free_return.index.isnull().any():
                # 则抛出异常
                raise ValueError('七日年化无风险收益率日期有空值，请检查数据')
            # 添加解释
            self.data_dict['seven_day_annualized_simple_risk_free_return'] = '七日年化无风险收益率，\n' \
                                                                             '\tindex为：calculate_date：计算日期\n' \
                                                                             '\tDataFrame列名为：\n' \
                                                                             '\t\tseven_day_annualized_simple_risk_free_return：七日年化无风险收益率\n' \
                                                                             '\t一共{}条数据'.format(
                0 if seven_day_annualized_simple_risk_free_return is None else len(
                    seven_day_annualized_simple_risk_free_return))
            # 判断已经读取
            self.read_dict.update({'seven_day_annualized_simple_risk_free_return': True})
            # 如果展示过程
            if self.show:
                print('已获取：七日年化无风险收益率')
        return self.seven_day_annualized_simple_risk_free_return

    def Get_Daily_Growth_Risk_Free_Return(self) -> pd.Series:
        """
        获取无风险收益率的每日增长率
        :return: DataFrame, index为日期，即index_date, DataFrame列名为['daily_growth_risk_free_return']
        """
        # 判断之前是否读取过
        if 'daily_growth' not in self.read_dict.keys():
            # 获取无风险收益率的每日增长率
            daily_growth_risk_free_return = self.Get_DataBase_Info(
                name='daily_growth_risk_free_return',
                sql=self.sql.risk_free_rate_daily_growth_sql(self.sub_product_start_date),
                set_index='calculate_date', parse_dates={'calculate_date': False}, settattr=True)
            # 如果结果不为空，然后日期有空值
            if daily_growth_risk_free_return is not None and not daily_growth_risk_free_return.empty and daily_growth_risk_free_return.index.isnull().any():
                # 则抛出异常
                raise ValueError('无风险收益率的每日增长率日期有空值，请检查数据')
            # 添加属性
            settattr(self, 'daily_growth_risk_free_return', daily_growth_risk_free_return)
            # 添加解释
            self.data_dict['daily_growth_risk_free_return'] = '无风险收益率的每日增长率，\n' \
                                                              '\tindex为：calculate_date：计算日期\n' \
                                                              '\tDataFrame列名为：\n' \
                                                              '\t\tdaily_growth_risk_free_return：七日年化无风险收益率\n' \
                                                              '\t一共{}条数据'.format(
                0 if daily_growth_risk_free_return is None else len(daily_growth_risk_free_return))
            # 判断已经读取
            self.read_dict['daily_growth_risk_free_return'] = True
            # 如果展示过程
            if self.show:
                print('已获取：无风险收益率的每日增长率')
        return self.daily_growth_risk_free_return

    def Get_Product_Types(self) -> str:
        """
        获取产品类型
        :return: str, 是一般理财还是简易理财
        """
        # 判断之前是否读取过
        if 'pro_types' not in self.read_dict.keys():
            # 获取产品类型
            pro_types = self.Get_DataBase_Info(
                name='pro_types', sql=self.sql.pro_types_sql(self.product_id), is_value=True, settattr=True)
            # 如果结果为空值
            if pro_types is None or str(pro_types) == 'nan':
                # 则抛出异常
                raise ValueError('产品类型为空值，请检查数据')
            # 添加解释
            self.data_dict['pro_types'] = '产品类型，值为：{}'.format(pro_types)
            # 判断已经读取
            self.read_dict.update({'pro_types': True})
            # 如果展示过程
            if self.show:
                print('已获取：产品类型')
        return self.pro_types

    def Get_Instruction_Fixed_Fee(self) -> pd.DataFrame:
        """
        获取理财产品的说明书费率
        :return: None or DataFrame, DataFrame列名为['sales_fee','custody_fee','fixed_management_fee']
        """

        # 判断之前是否读取过
        if 'instruction_fixed_fee' not in self.read_dict.keys():
            # 获取理财产品的说明书费率
            intruction_fee = self.Get_DataBase_Info(
                name='instruction_fixed_fee', sql=self.sql.instruction_fixed_fee(self.product_id), settattr=True)
            # 添加解释
            self.data_dict['instruction_fixed_fee'] = '理财产品的说明书固定费率，\n' \
                                                      '\tDataFrame列名为：\n' \
                                                      '\t\tsales_fee：销售费率\n' \
                                                      '\t\tcustody_fee：托管费率\n' \
                                                      '\t\tfixed_management_fee：固定管理费率\n' \
                                                      '\t一共{}条数据'.format(
                0 if intruction_fee is None else len(intruction_fee))
            # 判断已经读取
            self.read_dict.update({'instruction_fixed_fee': True})
            # 如果展示过程
            if self.show:
                print('已获取：理财产品的说明书固定费率')
        return self.instruction_fixed_fee

    def Get_History_Fixed_Fee(self) -> pd.DataFrame:
        """
        获取历史固定费率
        :return: None or DataFrame,
                index是费率日期，即fee_date
                DataFrame列名为['sales_fee','custody_fee','fixed_management_fee']
        """
        # 判断之前是否读取过
        if 'history_fixed_fee' not in self.read_dict.keys():
            # 获取历史固定费率
            history_fixed_fee = self.Get_DataBase_Info(name='history_fixed_fee',
                                                       sql=self.sql.history_fixed_fee_sql(self.product_id),
                                                       parse_dates={'fee_date': False}, set_index='fee_date',
                                                       settattr=True)
            # 如果结果不为空，然后日期有空值
            if history_fixed_fee is not None and not history_fixed_fee.empty and history_fixed_fee.index.isnull().any():
                # 则抛出异常
                raise ValueError('历史固定费率日期有空值，请检查数据\n产品id：{}'.format(self.product_id))
            # 添加解释
            self.data_dict['history_fixed_fee'] = '历史固定费率，\n' \
                                                  '\tindex为：fee_date：费率日期\n' \
                                                  '\tDataFrame列名为：\n' \
                                                  '\t\tsales_fee：销售费率\n' \
                                                  '\t\tcustody_fee：托管费率\n' \
                                                  '\t\tfixed_management_fee：固定管理费率\n' \
                                                  '\t一共{}条数据'.format(
                0 if history_fixed_fee is None else len(history_fixed_fee))
            # 判断已经读取
            self.read_dict.update({'history_fixed_fee': True})
            # 如果展示过程
            if self.show:
                print('已获取：历史固定费率')
        return self.history_fixed_fee

    def Get_Seven_Day_Annualized_Simple_Market_Return(self) -> pd.DataFrame:
        """
        获取七日年化单利市场收益率
        :return: DataFrame, index为日期，即index_date, 列名为['seven_day_annualized_simple_return']
        """

        # 判断之前是否读取过
        if 'seven_day_annualized_simple_market_return' not in self.read_dict.keys():
            # 获取七日年化单利市场收益率
            seven_day_annualized_simple_market_return = self.Get_DataBase_Info(
                name='seven_day_annualized_simple_market_return',
                sql=self.sql.market_return_sql(self.investment_type, self.sub_product_start_date),
                set_index='calculate_date', parse_dates={'calculate_date': False}, settattr=True)
            # 如果结果不为空，然后日期有空值
            if seven_day_annualized_simple_market_return is not None and not seven_day_annualized_simple_market_return.empty and seven_day_annualized_simple_market_return.index.isnull().any():
                # 则抛出异常
                raise ValueError('七日年化单利市场收益率日期有空值，请检查数据')
            # 添加解释
            self.data_dict['seven_day_annualized_simple_market_return'] = '七日年化单利市场收益率，\n' \
                                                                          '\tindex为：calculate_date：计算日期\n' \
                                                                          '\t列名为：\n' \
                                                                          '\t\tseven_day_annualized_simple_market_return：七日年化单利市场收益率\n' \
                                                                          '\t一共{}条数据'.format(
                0 if seven_day_annualized_simple_market_return is None else len(
                    seven_day_annualized_simple_market_return))
            # 判断已经读取
            self.read_dict.update({'seven_day_annualized_simple_market_return': True})
            # 如果展示过程
            if self.show:
                print('已获取：七日年化单利市场收益率')
        return self.seven_day_annualized_simple_market_return

    def Get_Product_Open_Data(self) -> pd.DataFrame:
        """
        获取产品的开放日期
        :return: DataFrame, 列名为['period_start_date', 'period_end_date']
        """
        # 判断之前是否读取过
        if 'product_open_date' not in self.read_dict.keys():
            # 获取产品的开放日期
            product_open_date = self.Get_DataBase_Info(
                name='product_open_date', sql=self.sql.product_open_date_sql(self.product_id),
                parse_dates={'period_start_date': False, 'period_end_date': False}, settattr=True)
            # 如果结果不为空，然后日期有空值
            if product_open_date is not None and not product_open_date.empty \
                    and (product_open_date['period_start_date'].isnull().any()
                         or product_open_date['period_end_date'].isnull().any()):
                # 则抛出异常
                raise ValueError('产品开放日期日期有空值，请检查数据\n产品id：{}'.format(self.product_id))
            # 添加解释
            self.data_dict['product_open_date'] = '产品的开放日期，\n' \
                                                  '\tindex为：product_id：产品ID\n' \
                                                  '\t列名为：\n' \
                                                  '\t\tperiod_start_date：开放期开始日期\n' \
                                                  '\t\tperiod_end_date：开放期结束日期\n' \
                                                  '\t一共{}条数据'.format(
                0 if product_open_date is None else len(product_open_date))
            # 判断已经读取
            self.read_dict.update({'product_open_date': True})
            # 如果展示过程
            if self.show:
                print('已获取：产品的开放日期')
        return self.product_open_date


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
        db_info = mydb_module.Try_Except2(use_dict=use_dict, text=use_text)(DataBaseInfo)(
            product_id=product_id)
        # 保存结果
        result[name] = {
            'db_info': db_info,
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
    file_name = '所有指标计算错误信息-2024年07月15日 23时10分12秒 筛选'
    # 如果读取csv
    if read_csv:
        # 读取csv文件
        data = pd.read_csv(r'./全量产品测试结果/{}.csv'.format(file_name))
        # 读取对应的product_id
        product_ids = dict(zip(range(data.shape[0]), data['product_id'].copy()))
    # 如果不读取csv
    else:
        # 设置测试内容
        product_ids = {
            '现金管理类一般理财1': '0030a5c98fc843839833f59d498aad34',
            # '开放式产品一般理财1': 'c23fd525229042969f92bf85dac1ce80',
            # '固定收益类一般理财1': '0030a5c98fc843839833f59d498aad34',
            # '现金管理类一般理财1': '4fb2adbba89341108338ad1ecb92d4cb',
            # '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
            # '缺少参数的一般理财1': '0009db5badd145659293cf4c6aea7003',
            # '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
            # '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
            # '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
            # '净值更新的结构理财1': 'jgfbdfd18eaeb04ab59efbb148c63110c6',
            # '开放式净值结构理财1': 'jgafaec1a53040454bbfd59ea097631340',
            # '封闭式净值结构理财1': 'jg42ec84beecfb4c6ca818b9f11a385d91',
            # '7天开放式数值型业绩比较基准1': '08a8b2ef3ce24bb1a7fd6654037c3c04',
            # '7天开放式指数型业绩比较基准1': '679506371ad64761934fef3dd4d3ed49',
            # '200天开放式范围型业绩比较基准1': '683ffb8aa71a49aabe16b8440c0d2e83',
            # '200天开放式指数型业绩比较基准1': '8db47bdfa8324d4aa5bf2fc4d28f2dfa',
            # '整体报错1': '0c3b0ad811a04a938383fc21a588d755',
            # '整体报错2': '0c3bb7ea23c04cd3a9a40ced90c38133',
            # '整体报错3': '0c422fe4c0a34b64a38df6c91a851d94',
            # '统计的指标计算有误，统计指标为kurt，有误的指定开始频率为M 1': 'ba38e44cfdb045549dfab16b765d00d3',
            # '统计的指标计算有误，统计指标为kurt，有误的指定开始频率为M 2': '0f4c8932d48e40948941f68c7ce04179',
            # '统计的指标计算有误，统计指标为kurt，有误的指定开始频率为M 3': '91b7a9af42eb4ba9b260b5065800e918',
            # '统计的指标计算有误，统计指标为kurt，有误的指定开始频率为M 4': '0b53c44b1f8048949bacaa45792b96a0',
            # '统计的指标计算有误，统计指标为kurt，有误的指定开始频率为M 5': '600001fc02d44a219a70e4512968ead5',
            # "unsupported operand type(s) for /: 'decimal.Decimal' and 'float'1": 'c6459e8b7c8a43a98263c64a0c6d670a',
            # "unsupported operand type(s) for /: 'decimal.Decimal' and 'float'2": '2bc993fbb608432a8226322cd6dfce91',
            # "'NoneType' object is not subscriptable1":'e8459bd1813a43819461acd52b761481',
            # "'NoneType' object is not subscriptable2":'70dd3887ef244adcb014902cda2fb3c2',
            # "'NoneType' object is not subscriptable3":'ee10a5f4ae7d4636aa152bbb7682a7cc',
        }
    # 得到计算结果和报错信息
    result = Main_Mode(product_ids=product_ids,
                       savefile=r'.\单只产品测试结果',
                       savename='单只产品{}'.format(file_name))
    print()
