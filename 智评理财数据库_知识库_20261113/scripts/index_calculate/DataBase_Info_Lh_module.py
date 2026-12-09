"""

本模块为「基础库 lh_dc_wealth_investment」的指标计算读取脚本。

与 DataBase_Info_module.DataBaseInfo（录入库 apidata2）的关系：
1、DataBaseInfoLh 继承 DataBaseInfo，仅把数据源固定为基础库
   （数据库连接 lh_dc_wealth_investment_IP + sql 语句模块 Wealth_Sql_Lh）；
2、其余读取逻辑、属性、方法签名完全复用父类，保证两套数据源输出的数据结构一致；
3、基础库缺失的概念（交易日/工作日、披露的每日收益率、产品类型 pro_types、
   业绩比较基准每日增长率）按「留空/跳过」处理，不抛异常。

用法：
    from DataBase_Info_Lh_module import DataBaseInfoLh, get_data_base_info
    # 默认走录入库 apidata2（与历史行为一致）
    db_info = get_data_base_info(product_id=sub_id)
    # 显式走基础库 lh_dc_wealth_investment
    db_info = get_data_base_info(product_id=sub_id, data_source='lh_dc_wealth_investment')
    # 也可以直接实例化基础库读取类
    db_info_lh = DataBaseInfoLh(product_id=sub_id)

"""
from DataBase_Info_module import (
    DataBaseInfo,
    DATA_SOURCE_APIDATA2,
    DATA_SOURCE_BASE,
)


class DataBaseInfoLh(DataBaseInfo):
    """基础库（lh_dc_wealth_investment）指标计算数据读取类"""

    def __init__(self, product_id: str = None, show: bool = True) -> None:
        """
        初始化基础库读取类
        :param product_id: str, 产品ID（实际为子产品ID sub_id），默认为None
        :param show: bool, 是否显示计算过程，默认True
        """
        super().__init__(product_id=product_id, show=show, data_source=DATA_SOURCE_BASE)

    def Get_Workday_TradeDay(self):
        """
        获取相应数据库的交易日、工作日数据
        基础库无对应表，按「留空/跳过」处理，返回 None
        :return: None
        """
        if 'workday_tradeday' not in self.read_dict.keys():
            self.read_dict['workday_tradeday'] = True
            self.workday_tradeday = None
            self.data_dict['workday_tradeday'] = '基础库无对应表，已跳过（返回空）'
            if self.show:
                print('已跳过：交易日、工作日数据（基础库无对应表）')
        return self.workday_tradeday

    def Get_Product_Types(self):
        """
        获取产品类型（一般理财/简易理财）
        基础库产品表无对应字段，按「留空/跳过」处理，返回 None
        :return: None
        """
        if 'pro_types' not in self.read_dict.keys():
            self.read_dict['pro_types'] = True
            self.pro_types = None
            self.data_dict['pro_types'] = '基础库无对应字段，已跳过（返回空）'
            if self.show:
                print('已跳过：产品类型（基础库无对应字段）')
        return self.pro_types


def get_data_base_info(product_id, data_source=DATA_SOURCE_APIDATA2, show=True):
    """
    按数据源获取指标计算数据读取对象（默认录入库 apidata2）
    :param product_id: str, 产品ID（实际为子产品ID sub_id）
    :param data_source: str, 数据源，默认'apidata2'（录入库），可选'lh_dc_wealth_investment'（基础库）
    :param show: bool, 是否显示计算过程，默认True
    :return: DataBaseInfo or DataBaseInfoLh
    """
    if data_source in (DATA_SOURCE_BASE, 'lh_dc_wealth_investment_IP'):
        return DataBaseInfoLh(product_id=product_id, show=show)
    return DataBaseInfo(product_id=product_id, show=show, data_source=data_source)
