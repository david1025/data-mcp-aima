"""
创建日期：2026年2月5日22点17分
创建人：崔彦达
目的是获取所有需要计算的product_id，
分别对净值信息、业绩比较基准、开放周期、费率，这四个表进行监控，确保所有需要发生改变的product_id都被发现
注意，这里并不包括市场基准变更，需要调整的beta、alpha、tracking_error、information_ratio
主要对产品表现和业绩比较基准、费率、开放日期进行监控，一旦发现需要更新的product_id进行汇总

模块包含函数解读：
1、 net_value_Get_Product_Id(start_time, database)
    净值信息，来自net_value_module，
    获取指定时间后更新的product_id,
    主要看单位净值、累计净值、万份收益、七日年化收益、每日收益
    分别来自表lc_product_jz_history、lc_product_jz_syl
    :param start_time: str, 更新开始时间, "2023-07-31 00:00:00"
    :param database: mydb_module.CMyDb, 数据库实例
    :return: list->dict, product_id的字典组成的列表，如[{'product_id': 'fa18d6cf28f9427b8cd873627fdd7f6f'},...]

2、 bench_mark_Get_Product_Id(start_time, database)
    获取指定时间后更新的product_id, 这里监控业绩比较基准每日增长率表，如果这个表发生变动，那么需要重新计算
    :param start_time: str, 更新判断时间，例如'2023-06-20 00:00:00'
    :param database: mydb_module.CMyDb, 数据库实例
    :return: list->dict, product_id的字典组成的列表，如[{'product_id': '00e9f4d37f634d988307b2553792999b'},...]

3、 open_date_Get_Product_Id(start_time, database)
    获取指定时间后更新的product_id,
    主要看申购开始日期、申购结束日期、收益起记日期、赎回开始日期、赎回结束日期、收益截止日期
    来自表lc_product_kfgz_jg
    :param start_time: str, 更新判断时间，例如'2023-06-20 00:00:00'
    :param database: mydb_module.CMyDb, 数据库实例
    :return: list->dict, product_id的字典组成的列表，如[{'product_id': '00e9f4d37f634d988307b2553792999b'},...]

4、 fy_Get_Product_Id(start_time, database)
    获取指定时间后更新的product_id,
    主要看说明书费用和历史费用是否有变动
    来自表lc_product_fy和lc_product_cpfy
    :param start_time: str, 更新判断时间，例如'2023-06-20 00:00:00'
    :param database: mydb_module.CMyDb, 数据库实例
    :return: list->dict, product_id的字典组成的列表，如[{'product_id': '00e9f4d37f634d988307b2553792999b'},...]

5、 Combine_Product_id(start_time, database)
    将各种获取的product_id进行合并，并且存储到指定位置
    :param start_time: str, 更新判断时间，例如'2023-06-20 00:00:00'
    :param database: mydb_module.CMyDb, 数据库实例
    :return: ndarray, 所有product_id去重后的结果
            参考结果
            array(['5c8e0847faf04972a8be4c431d179427',
                   'cbd9b5cd20c44f74a5a70de3d792c78d',
                   'b6f7ece8a28f411ebd0a7859038e82e1', ...,
"""

# 导入python模块
import datetime
import pandas as pd
# 导入输出不同颜色的模块，其中Fore是具体颜色的函数，init是初始化，方便窗口使用
from colorama import Fore, init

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

# 导入自行搭建模块
# 导入数据库计算模块
import mydb_module


def net_value_Get_Product_Id(start_time, database):
    """
    获取指定时间后更新的product_id,
    主要看单位净值、累计净值、万份收益、七日年化收益、每日收益
    分别来自表lc_product_jz_history、lc_product_jz_syl
    :param start_time: str, 更新开始时间, "2023-07-31 00:00:00"
    :param database: mydb_module.CMyDb, 数据库实例
    :return: list->dict, product_id的字典组成的列表，如[{'product_id': 'fa18d6cf28f9427b8cd873627fdd7f6f'},...]
    """
    # 测试使用
    # return [{"product_id":"3f2694d4540d4f8096c32923b7e795f4,fa18d6cf28f9427b8cd873627fdd7f6f"}]
    # 读取的sql语句
    sql = f"""
    SELECT DISTINCT p.product_id, p.product_code, lp.yhnbsbm
    FROM app_lc_product p
             JOIN bs_task b ON p.product_id = b.product_id
             JOIN lc_product_jz_history j ON b.product_id = j.product_id
             JOIN lc_product lp ON p.product_id = lp.product_id 
    WHERE p.del_flag = '0'
      AND p.status='0'
      AND b.task_id IS NOT NULL
      AND b.task_status IN (4, 9)
      AND b.status = '0'
      AND b.del_flag='0'
      AND lp.status = '0'
      AND lp.del_flag='0'
      AND j.del_flag = '0'
      AND j.status = '0'
      AND j.update_time >= '{start_time}'
      AND NOT EXISTS (SELECT 1
                      FROM lc_product_cprq_upgrade qu
                      WHERE qu.zp_sale_code = p.zp_sale_code
                        AND qu.sjmjqkplsm = 5)
    UNION 
    SELECT DISTINCT p.product_id ,p.product_code ,lp.yhnbsbm
    FROM app_lc_product p
             JOIN bs_task b ON p.product_id = b.product_id
             JOIN lc_product_jz_syl j ON b.product_id = j.product_id
             JOIN lc_product lp ON p.product_id = lp.product_id 
    WHERE p.del_flag = '0'
      AND p.status='0'
      AND b.task_id IS NOT NULL 
      AND b.task_status IN (4, 9)
      AND b.status = '0'
      AND b.del_flag='0'
      AND lp.status = '0'
      AND lp.del_flag='0'
      AND j.del_flag = '0'
      AND j.status = '0'
      AND j.update_time >= '{start_time}'
      AND NOT EXISTS (SELECT 1
                      FROM lc_product_cprq_upgrade qu
                      WHERE qu.zp_sale_code = p.zp_sale_code
                        AND qu.sjmjqkplsm = 5)
    UNION 
    SELECT DISTINCT p.product_id ,p.product_code ,lp.yhnbsbm
    FROM app_lc_product p
             JOIN bs_task b ON p.product_id = b.product_id
             JOIN lc_product_jz jz ON b.product_id = jz.product_id
             JOIN lc_product lp ON p.product_id = lp.product_id 
    WHERE p.del_flag = '0'
      AND p.status='0'
      AND b.task_id IS NOT NULL 
      AND b.task_status IN (4, 9)
      AND b.status = '0'
      AND b.del_flag='0'
      AND lp.status = '0'
      AND lp.del_flag='0'
      AND jz.del_flag = '0'
      AND jz.status = '0'
      AND jz.update_time >= '{start_time}'
      AND NOT EXISTS (SELECT 1
                      FROM lc_product_cprq_upgrade qu
                      WHERE qu.zp_sale_code = p.zp_sale_code
                        AND qu.sjmjqkplsm = 5)
    """
    # 这个SQL需要依据实际关联的表确定那些产品数据变化product_id
    if database.connect_db():
        # product_id的字典组成的列表，如[{'product_id': 'fa18d6cf28f9427b8cd873627fdd7f6f'}, ...]
        data = database.read_data(sql)
        return data


def benchmark_Get_Product_Id(start_time, database):
    """
    获取指定时间后更新的product_id, 这里监控业绩比较基准每日增长率表，如果这个表发生变动，那么需要重新计算
    :param start_time: str, 更新判断时间，例如'2023-06-20 00:00:00'
    :param database: mydb_module.CMyDb, 数据库实例
    :return: list->dict, product_id的字典组成的列表，如[{'product_id': '00e9f4d37f634d988307b2553792999b'},...]
    """
    # 设置读取基础库每日收益率的sql语句，
    # 将指定时间更新之后的product_id进行导出
    sql = """
    SELECT alp.product_id, alp.product_code, lp.yhnbsbm
    FROM `app_lc_product` alp
             JOIN bs_task b on alp.product_id = b.product_id
             JOIN (SELECT * FROM `lc_product_yjbjjz_daily_growth` WHERE valid = 1) AS lpyjz
                  ON alp.zp_sale_code = lpyjz.zp_sale_code
             JOIN lc_product lp ON alp.product_id = lp.product_id
    WHERE alp.del_flag = '0'
      AND alp.status = '0'
      AND b.task_id IS NOT NULL
      AND b.task_status IN (4, 9)
      AND b.status = '0'
      AND b.del_flag = '0'
      AND lp.status = '0'
      AND lp.del_flag = '0'
      AND lpyjz.update_time >= '{}'
      AND NOT EXISTS (SELECT 1
                      FROM lc_product_cprq_upgrade qu
                      WHERE qu.zp_sale_code = alp.zp_sale_code
                        AND qu.sjmjqkplsm = 5)
    """.format(start_time)
    # 如果能够连接数据库
    if database.connect_db():
        # 读取数据，product_id的字典组成的列表，如[{'product_id': '00e9f4d37f634d988307b2553792999b'},...]
        data = database.read_data(sql=sql)
        # 返回读取结果
        return data


def open_date_Get_Product_Id(start_time, database):
    """
    获取指定时间后更新的product_id,
    主要看申购开始日期、申购结束日期、收益起记日期、赎回开始日期、赎回结束日期、收益截止日期
    来自表lc_product_kfgz_jg
    :param start_time: str, 更新判断时间，例如'2023-06-20 00:00:00'
    :param database: mydb_module.CMyDb, 数据库实例
    :return: list->dict, product_id的字典组成的列表，如[{'product_id': '00e9f4d37f634d988307b2553792999b'},...]
    2025-01-26
    将【JOIN lc_product_kfgz_jg kf ON b.task_id为JOIN = kf.task_id】
    修改为
    【JOIN lc_product_kfgz_jg kf ON p.product_id = kf.product_id】
    """
    sql = f"""
    SELECT DISTINCT
        p.product_id ,p.product_code
    FROM
        app_lc_product p
        JOIN bs_task b ON p.product_id = b.product_id
        JOIN lc_product_kfgz_jg kf ON p.product_id = kf.product_id 
    WHERE
        p.del_flag = '0'
        AND p.status = '0'
        AND b.task_id IS NOT NULL
        AND b.task_status IN (4, 9)
        AND b.status = '0'
        AND b.del_flag = '0'
        AND kf.del_flag = '0'
        AND kf.status = '0'  
        AND p.is_kf = 1
        AND kf.update_time >= '{start_time}'
      AND NOT EXISTS (SELECT 1
                      FROM lc_product_cprq_upgrade qu
                      WHERE qu.zp_sale_code = p.zp_sale_code
                        AND qu.sjmjqkplsm = 5)
    """
    # 这个SQL需要依据实际关联的表确定那些产品数据变化product_id
    if database.connect_db():
        # product_id的字典组成的列表，如[{'product_id': '00e9f4d37f634d988307b2553792999b'},...]
        data = database.read_data(sql)
        return data


def fy_Get_Product_Id(start_time, database):
    """
    获取指定时间后更新的product_id,
    主要看说明书费用和历史费用是否有变动
    来自表lc_product_fy和lc_product_cpfy
    :param start_time: str, 更新判断时间，例如'2023-06-20 00:00:00'
    :param database: mydb_module.CMyDb, 数据库实例
    :return: list->dict, product_id的字典组成的列表，如[{'product_id': '00e9f4d37f634d988307b2553792999b'},...]
    """
    sql = f"""
    (SELECT DISTINCT p.product_id ,p.product_code ,lp.yhnbsbm
     FROM app_lc_product p
        JOIN bs_task b ON p.product_id = b.product_id
        JOIN lc_product_fy fy ON b.product_id = fy.product_id
        join lc_product lp on p.product_id = lp.product_id 
     WHERE 
        p.del_flag = '0'
        AND p.status = '0'
        AND b.task_id IS NOT NULL
        AND b.task_status IN (4, 9)
        AND b.status = '0'
        AND b.del_flag = '0'
        AND lp.status = '0'
        AND lp.del_flag = '0'
        AND fy.del_flag = '0'
        AND fy.status = '0'  
        AND fy.update_time >= '{start_time}'
      AND NOT EXISTS (SELECT 1
                      FROM lc_product_cprq_upgrade qu
                      WHERE qu.zp_sale_code = p.zp_sale_code
                        AND qu.sjmjqkplsm = 5))
    UNION
    (SELECT DISTINCT p2.product_id ,p2.product_code ,lp.yhnbsbm
     FROM app_lc_product p2
        JOIN bs_task b2 ON p2.product_id = b2.product_id
        JOIN lc_product_cpfy cpfy ON b2.product_id = cpfy.product_id
        join lc_product lp on p2.product_id = lp.product_id 
     WHERE 
        p2.del_flag = '0'
        AND p2.status = '0'
        AND b2.task_id IS NOT NULL
        AND b2.status = '0'
        AND b2.del_flag = '0'
        AND lp.status = '0'
        AND lp.del_flag = '0'
        AND cpfy.del_flag = '0'
        AND cpfy.status = '0'  
        AND cpfy.update_time >= '{start_time}'
      AND NOT EXISTS (SELECT 1
                      FROM lc_product_cprq_upgrade qu
                      WHERE qu.zp_sale_code = p2.zp_sale_code
                        AND qu.sjmjqkplsm = 5))
    """
    # 这个SQL需要依据实际关联的表确定那些产品数据变化product_id
    if database.connect_db():
        # product_id的字典组成的列表，如[{'product_id': '00e9f4d37f634d988307b2553792999b'},...]
        data = database.read_data(sql)
        return data


def Combine_Product_id(start_time, database):
    """
    将各种获取的product_id进行合并，并且存储到指定位置
    :param start_time: str, 更新判断时间，例如'2023-06-20 00:00:00'
    :param database: mydb_module.CMyDb, 数据库实例
    :return: ndarray, 所有product_id去重后的结果
            参考结果
            array(['5c8e0847faf04972a8be4c431d179427',
                   'cbd9b5cd20c44f74a5a70de3d792c78d',
                   'b6f7ece8a28f411ebd0a7859038e82e1', ...,
    """
    timelist = [datetime.datetime.now()]
    # 获取净值信息关注的product_id
    # product_id的字典组成的列表，如[{'product_id': '00e9f4d37f634d988307b2553792999b'}, ...]
    net_value_product_id = net_value_Get_Product_Id(start_time=start_time,
                                                    database=database)
    # 添加当前时间
    timelist.append(datetime.datetime.now())
    print('net_value_product_id: ' + CYAN
          + '{}分{:.2f}秒'.format(int((timelist[-1] - timelist[-2]).total_seconds() / 60),
                                  (timelist[-1] - timelist[-2]).total_seconds() % 60) + END)
    # 获取业绩比较基准关注的product_id
    # product_id的字典组成的列表，如[{'product_id': '00e9f4d37f634d988307b2553792999b'}, ...]
    benchmark_product_id = benchmark_Get_Product_Id(start_time=start_time,
                                                    database=database)
    # 添加当前时间
    timelist.append(datetime.datetime.now())
    print('benchmark_product_id: ' + CYAN
          + '{}分{:.2f}秒'.format(int((timelist[-1] - timelist[-2]).total_seconds() / 60),
                                  (timelist[-1] - timelist[-2]).total_seconds() % 60) + END)
    # 获取开放周期关注的product_id
    # product_id的字典组成的列表，如[{'product_id': '00e9f4d37f634d988307b2553792999b'}, ...]
    open_date_product_id = open_date_Get_Product_Id(start_time=start_time,
                                                    database=database)
    # 添加当前时间
    timelist.append(datetime.datetime.now())
    print('open_date_product_id: ' + CYAN
          + '{}分{:.2f}秒'.format(int((timelist[-1] - timelist[-2]).total_seconds() / 60),
                                  (timelist[-1] - timelist[-2]).total_seconds() % 60) + END)
    # 获取费用调整的product_id
    # product_id的字典组成的列表，如[{'product_id': '00e9f4d37f634d988307b2553792999b'}, ...]
    fy_product_id = fy_Get_Product_Id(start_time=start_time, database=database)
    # 添加当前时间
    timelist.append(datetime.datetime.now())
    print('fy_product_id: ' + CYAN
          + '{}分{:.2f}秒'.format(int((timelist[-1] - timelist[-2]).total_seconds() / 60),
                                  (timelist[-1] - timelist[-2]).total_seconds() % 60) + END)

    # 将各自结果转化成dataframe
    net_value_product_id_df = pd.DataFrame(net_value_product_id)
    benchmark_product_id_df = pd.DataFrame(benchmark_product_id)
    open_date_product_id_df = pd.DataFrame(open_date_product_id)
    fy_product_id_df = pd.DataFrame(fy_product_id)
    # 将结果拼接起来
    product_id_df = pd.concat([net_value_product_id_df,
                               benchmark_product_id_df,
                               open_date_product_id_df,
                               fy_product_id_df])
    foo_df = product_id_df.groupby(['product_code', 'yhnbsbm'])['product_id'].agg(
        lambda x: ','.join(sorted(set(x)))).reset_index()
    # 得到最终去重后的结果
    # array(['5c8e0847faf04972a8be4c431d179427',
    #        'cbd9b5cd20c44f74a5a70de3d792c78d',
    #        'b6f7ece8a28f411ebd0a7859038e82e1', ...,

    """
    以下需要将这部分ndarray存储到指定位置
    """
    # product_ids = foo_df.loc[:, 'product_id'].unique()

    """
    20250221修改内容：按照产品等级编码首字母分成两个队列：Z码开头的是理财产品，C码开头的银行产品，返回值由[]改为[{}]
    """
    product_ids = foo_df[['product_code', 'product_id']].drop_duplicates().to_dict('records')

    return product_ids


# 如果是主程序运行
if __name__ == '__main__':
    print()
    # 设置测试内容
    product_ids = {
        '数值型业绩比较基准1': '0008703337a048ebb99ed28c46fee002',
        '指数型业绩比较基准1': '24179681ecb34d5097582866ecac919a',
        '指数型业绩比较基准2': '985cf18b07c545ddbb44fa4a0795b97d',
        '利率型业绩比较基准1': 'b24d192e12864ffea12aa95fe9b301b9',
        '净值更新的结构理财1': 'jgfbdfd18eaeb04ab59efbb148c63110c6',
        '开放式净值结构理财1': 'jg0934a6df81134cd98e1041b3dbe6189a',
        '所有表都为空': '00567a36cb41436a8673e966f656cdb3',
    }
    print('-' * 40)
    # 记录开始时间
    starttime = datetime.datetime.now()
    # 设置操作时间的中文格式
    starttime_date = starttime.strftime('%Y年%m月%d日')
    starttime_time = starttime.strftime('%H时%M分%S秒')
    print('操作日期：' + CYAN + '{}'.format(starttime_date) + END)
    print('操作时间：' + CYAN + '{}'.format(starttime_time) + END)
    # 设置开始计算的update_time时间
    start_time = "2025-02-21 09:00:00"
    result = Combine_Product_id(start_time=start_time, database=db)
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
    print()
    print('-' * 40)
    print('逐一判断需要的产品是否在结果中')
    for name, product_id in product_ids.items():
        print('当前操作名称：{}'.format(name))
        print('当前操作ID: {}'.format(product_id))
        # 如果在范围里
        if product_id in result:
            print('是否包含在结果内：' + GREEN + '是' + END)
        # 如果不在范围内
        else:
            print('是否包含在结果内：' + RED + '否' + END)
    print('-' * 40)
    print()
