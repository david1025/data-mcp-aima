# -*- coding: utf-8 -*-
# @Time    : 2023/8/16 19:15
# @Author  : shm
# @File    : SaveData.py
import datetime
from FunTools import sql_value
import math
import pandas as pd
import numpy as np
from decimal import Decimal, ROUND_HALF_UP
from tqdm import tqdm
from FunTools import remind_info
import numbers
from ProductIdMonitor import SaveRedis
from mydb_module import CMyDb

apidata2 = CMyDb()

PRINT_FLAG = False


def log_module(msg):
    if PRINT_FLAG:
        print(msg)


YEARSLIST = [str(year) for year in range(2019, datetime.datetime.now().year + 1)]


def GetTables(base_name, database):
    '''
    生成表返回分表表名list
    :param base_name:
    :return:
    '''
    # 后期需要新增表时增加分表
    # years = ["2019",'2020',"2021","2022","2023","2024"]
    if database.connect_db():
        sql = f''' 
            select TABLE_NAME from information_schema.TABLES 
            where TABLE_SCHEMA = 'lh_dc_wealth_investment'
            and TABLE_NAME like '{base_name}_2%'
        '''

        table_dicts = database.read_data(sql)
        tables = [x['TABLE_NAME'] for x in table_dicts]
        return tables


def GetChildTable(base_name, net_date, tableNames):
    '''
    获取子表表名
    :param base_name:
    :param net_date:
    :return:
    '''
    if tableNames == []:
        return base_name
    else:
        year = str(net_date)[0:4]
        if year in YEARSLIST:
            return base_name + "_" + year
        return base_name + "_2019"


def SaveNewData(tableName, unsaved_data_list, database, tableNames):
    '''
    保存新增数据
    :param tableName:
    :param unsaved_data_list:
    :return:
    '''
    unsaved_data_dict = {}
    for tdata in unsaved_data_list:
        calculate_date = tdata["calculate_date"]
        # todo 临时方案
        # if '2022' in calculate_date or '2023' in calculate_date or '2024' in calculate_date or '2025' in calculate_date:
        # if '2024' in calculate_date or '2025' in calculate_date:
        if '2025' in calculate_date or '2026' in calculate_date:
            tablename = GetChildTable(tableName, calculate_date, tableNames)
            # tablename = tableName+"_"+calculate_date[0:4]
            if tablename in unsaved_data_dict:
                unsaved_data_dict[tablename].append(tdata)
            else:
                unsaved_data_dict[tablename] = [tdata]
    for tablename, value_list in unsaved_data_dict.items():
        try:
            df = pd.DataFrame(value_list)
            df_unique = df.drop_duplicates(subset=['sub_id','calculate_date'], keep='first')
            df_unique = df_unique.replace({np.nan: None, np.inf:None, -np.inf:None})
            value = df_unique.to_dict('records')
            database.save_many(tablename, value)
        except Exception as e:
            msg = f'保存数据异常：{str(e)}\n表名：{tablename}\n数据：{str(value_list)}'
            remind_info(msg, 'ERROR_MSG')


def CreateUpdateSql(table_name, my_dict, id, tableNames):
    '''
    构造更新sql
    :param data_dict:
    :return:
    '''
    # 初始化一个空的字符串用于存储UPDATE语句
    update_sql = ""
    # 遍历字典的值
    for key, value in my_dict.items():
        if isinstance(value, str):
            # 将字符串值插入到UPDATE语句的对应列中
            update_sql += f"{key} = '{value}', "
        else:
            # 将数字值插入到UPDATE语句的对应列中
            if value is None:
                update_sql += f"{key} = null, "
            else:
                update_sql += f"{key} = {value}, "
        # # 将每个值插入到UPDATE语句的对应列中
        # update_sql += f"{list(my_dict.keys())[list(my_dict.values()).index(value)]} = {value}, "
        # 去掉末尾的逗号和空格
    net_date = my_dict["calculate_date"]
    _tablename = GetChildTable(table_name, net_date, tableNames)
    update_time = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
    update_sql = f"update {_tablename} set " + update_sql[:-2] + f",update_time='{update_time}'" + f" where id={id};"
    update_sql = update_sql.replace("'None'", "NULL").replace("None", "NULL").replace("nan", "NULL").replace("NaN",
                                                                                                             "NULL")
    return update_sql


def CreateUpdateSqlV1(table_name, my_dict, id):
    '''
        构造更新sql，不分表
        :param data_dict:
        :return:
        '''
    # 初始化一个空的字符串用于存储UPDATE语句
    update_sql = ""
    # 遍历字典的值
    for key, value in my_dict.items():
        if isinstance(value, str):
            # 将字符串值插入到UPDATE语句的对应列中
            update_sql += f"{key} = '{value}', "
        else:
            # 将数字值插入到UPDATE语句的对应列中
            if value is None:
                update_sql += f"{key} = null, "
            else:
                update_sql += f"{key} = {value}, "
        # # 将每个值插入到UPDATE语句的对应列中
        # update_sql += f"{list(my_dict.keys())[list(my_dict.values()).index(value)]} = {value}, "
        # 去掉末尾的逗号和空格
    update_time = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
    update_sql = f"update {table_name} set " + update_sql[:-2] + f",update_time='{update_time}'" + f" where id={id};"
    update_sql = update_sql.replace("'None'", "NULL").replace("None", "NULL").replace("nan", "NULL").replace("NaN",
                                                                                                             "NULL")
    return update_sql


def format_item(item):
    '''
    格式化数据
    :param item:
    :return:
    '''
    try:
        item_dict = item.to_dict()
        net_date = item_dict["calculate_date"]
        if pd.isna(net_date):
            return None
        new_dict = {k: v if v != "NULL" else None for k, v in item_dict.items()}
        n_dict = {k: round(v, 16) if (type(v) == float or type(v) == int) else v for k, v in new_dict.items()}
        if type(net_date) != str:
            n_dict["calculate_date"] = datetime.datetime.strftime(net_date, "%Y-%m-%d")
        return n_dict
    except Exception as e:
        print("format_item except:", e)
    return None


def data_comparison_fun(history_data, new_data):
    '''
    新旧数据比较函数
    :param history_data:
    :param new_data:
    :return:
    '''
    try:
        del new_data["update_time"]
        del new_data["create_time"]
        del history_data["id"]
        # 转换历史数据
        h_dict = {k: float(v) if type(v) == Decimal else v for k, v in history_data.items()}
        n_dict = {k: round(float(v), 16) if (type(v) == float or type(v) == Decimal) else v for k, v in
                  new_data.items()}
        if h_dict == n_dict:
            return True
        else:
            return False
    except Exception as e:
        print("data_comparison_fun except:", e)
    return True


def data_comparison_fun_precision(history_data, new_data, cols, tableName):
    '''
    新旧数据精度比较函数 
    :param history_data:
    :param new_data:
    :return:
    '''
    try:
        result_dicts = {}
        valid = history_data["valid"]
        for col in cols:
            if isinstance(history_data[col], numbers.Number):
                # 区分 None 和 0 的处理方式
                if history_data[col] is None and new_data[col] is None:
                    result = True  # 都是 None，认为相同
                elif history_data[col] is None or new_data[col] is None:
                    result = False  # 一个是 None，一个不是，认为不同
                else:
                    # 都不是 None 的情况下进行数值比较
                    history_value = history_data[col] if history_data[col] is not None else 0
                    new_value = new_data[col] if new_data[col] is not None else 0
                    history_value_foo = Decimal(float(history_value)).quantize(Decimal('0.0001'),
                                                                               rounding=ROUND_HALF_UP)
                    new_value_foo = Decimal(new_value).quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
                    result = math.isclose(history_value_foo, new_value_foo, abs_tol=1e-20)
            else:
                if '_date' in col:
                    history_value = pd.to_datetime(history_data[col]) if history_data[col] is not None else None
                    new_value = pd.to_datetime(new_data[col]) if new_data[col] is not None else None
                else:
                    history_value = history_data[col] if history_data[col] is not None else None
                    new_value = new_data[col] if new_data[col] is not None else None
                result = history_value == new_value
            result_dicts[col] = result
        if all(result_dicts.values()) and valid == 1:
            return []
        else:
            # print(tableName,'数据不一致valid：',valid)
            keys_with_false_values = [key for key, value in result_dicts.items() if not value]
            keys_with_false_values.append('valid')
            # print(tableName,'数据不一致result_dicts：',keys_with_false_values)
            return keys_with_false_values
    except Exception as e:
        print("data_comparison_fun_precision except:", tableName + ': ', e)
    return False


def format_item_new(item):
    '''
    格式化数据
    :param item:
    :return:
    '''
    try:
        result = {}
        net_date = item["calculate_date"]
        if pd.isna(net_date):
            return None
        result = item
        result["calculate_date"] = datetime.datetime.strftime(net_date, "%Y-%m-%d")
        result["create_time"] = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
        result["update_time"] = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
        result["valid"] = 1
        return result
    except Exception as e:
        print("format_item_new except:", e)
    return None


def get_history_data(database, tableNames, product_id, cols, tableName):
    '''
    读取历史数据
    :return:
    '''
    merged_data = []
    tableNames_list = []
    cols_str = ",".join(cols)
    if database.connect_db():
        if tableNames == []:
            tableNames_list.append(tableName)
        else:
            tableNames_list = tableNames
        for tablename in tableNames_list:
            sql = f"""
            select 
            id
            ,sub_id
            ,IF(DATE_FORMAT(calculate_date,'%Y-%m-%d') IS NOT NULL, 
            DATE_FORMAT(calculate_date,'%Y-%m-%d'),
            calculate_date) AS calculate_date
            ,{cols_str}
            ,valid 
            FROM {tablename} 
            WHERE sub_id='{product_id}'
            """
            if tableNames != []:
                sql_tab = f""" and substring(calculate_date,1,4) <= '{tablename[-4:]}'"""
                sql = sql + sql_tab
            his_data = database.read_data(sql)
            if his_data:
                his_data_df = pd.DataFrame(his_data)
                for col in cols:
                    his_data_df[col] = his_data_df[col]
                    # if '_date' in col:
                    #     his_data_df[col] = his_data_df[col]
                    # else:
                    #     his_data_df[col] = his_data_df[col].astype('float').round(10)
                his_data_df = his_data_df.replace({np.nan: None})
                his_data_round10 = his_data_df.to_dict('records')
                merged_data.extend(his_data_round10)
    return merged_data


def get_update_sql(id, new_data, cols, tableName, net_date, tableNames):
    values = {}
    update_time = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
    for col in cols:
        if col in new_data:
            values[col] = new_data[col]

    # 更新数据时valid字段值也必须更新为有效
    # -----------------------------------------------------
    _tableName = GetChildTable(tableName, net_date, tableNames)
    new_values = []
    for key in values:
        value = values[key]
        if value is None or (not isinstance(value, str) and pd.isna(value)):
            set_str = f"{key} = NULL"
        elif isinstance(value, (np.datetime64, pd.Timestamp, datetime.datetime, datetime.date)):
            date_str = pd.Timestamp(value).strftime('%Y-%m-%d %H:%M:%S')
            set_str = f"{key} = '{date_str}'"
        elif isinstance(value, str):
            escaped_value = value.replace("'", "''")
            set_str = f"{key} = '{escaped_value}'"
        else:
            set_str = f"{key} = {value}"
        new_values.append(set_str)
    new_sets = ",".join(new_values)
    update_sql = f"update {_tableName} set {new_sets},update_time='{update_time}',valid=1 where id={id};"
    return update_sql


def get_history_maps(history_datas, datas, cols, tableName, update_sql_list, unsaved_data_list, tableNames):
    # 历史数据转换为map格式
    history_maps = {his["calculate_date"]: his for his in history_datas}
    for _, item in datas.iterrows():
        try:
            # 新计算出来的日期
            new_net_date = item["calculate_date"]
            if pd.isna(new_net_date):
                continue
            net_date = new_net_date
            if type(net_date) != str:
                net_date = datetime.datetime.strftime(new_net_date, "%Y-%m-%d")
            # 使用日期读取历史数据
            history_data = history_maps.get(net_date, {})
            if history_data:
                # 历史数据和新数据比较
                flag = data_comparison_fun_precision(history_data, item, cols, tableName)
                # 如果不相等则更新数据
                if flag != []:
                    id = history_data["id"]
                    # if '2022' in net_date or '2023' in net_date or '2024' in net_date or '2025' in net_date:
                    # if '2024' in net_date or '2025' in net_date:
                    if '2025' in net_date or '2026' in net_date:
                        update_sql = get_update_sql(id, item, flag, tableName, net_date, tableNames)
                        update_sql_list.append(update_sql)
                    del history_maps[net_date]
                # 如果相等则不处理，删除历史数据中对应的key数据，留下的数据需要更新valid=0,多出来的数据，如果数据的有效位已经是0，则不处理，如果为1，则更新成0，且更新ut值
                else:
                    del history_maps[net_date]
            else:
                # 历史数据为空，则直接入库
                item_new = format_item(item)
                unsaved_data_list.append(item_new)
                # database.save(tableName, result)
        except Exception as e:
            print("get_history_maps", e)
    if history_maps:
        get_update_valid(history_maps, tableName, update_sql_list, tableNames)


def get_update_valid(history_maps, tableName, update_sql_list, tableNames):
    for net_date, vaule_item in history_maps.items():
        id = vaule_item["id"]
        valid = vaule_item["valid"]
        # 如果数据有效，则更新数据
        _tableName = GetChildTable(tableName, net_date, tableNames)
        if valid == 1:
            update_time = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
            update_sql = f"update {_tableName} set valid=0,update_time='{update_time}' where id={id};"
            update_sql_list.append(update_sql)


# 检查字段是否超长      
def check_out_of_range(cols, datas, product_id, tableName, tags):
    df_modified = datas.copy()
    for col in cols:
        # 结果表可能因为上游某个子表为空而缺少部分列，缺列时跳过检查，避免异常值校验直接报 KeyError
        if col not in df_modified.columns:
            continue
        if '_date' not in col:
            df_modified.loc[(df_modified[col] > 100000) | (df_modified[col] < -100000), col] = None

    is_equal = datas.equals(df_modified)
    if not is_equal:
        diff = datas.compare(df_modified)
        if not diff.empty:
            msg = '数值异常，请检查\n 产品id:   {}\n 表名：    {}\n 模块名：  {}'.format(
                product_id,
                tableName,
                tags)
            remind_info(msg, 'EXCEPTION')
    # 遍历DataFrame中的每一行
    # for index, row in datas.iterrows():
    #     # 遍历指定的列
    #     for col in cols:
    #         if isinstance(row[col], float):
    #             if row[col] is not None: 
    #                 str_value = str(int(abs(row[col])))
    #                 # 检查小数点前的数字是否超过6
    #                 if len(str_value) > 6:
    #                     msg = '数值异常，请检查\n 产品id:   {}\n 表名：    {}\n 模块名：  {}\n 计算日期：{}\n 超长字段：{}\n 字段值：  {}\n'.format(
    #                                     product_id,
    #                                     tableName,
    #                                     tags,
    #                                     datas.loc[index,'calculate_date'],
    #                                     col,
    #                                     datas.loc[index,col])
    #                     remind_info(msg,'EXCEPTION')
    #                     datas.at[index, col] = None
    return df_modified


def insert_redis(product_id):
    if apidata2.connect_db():
        sql = f'''select product_code from app_lc_product where product_id = '{product_id}'; '''
        product_code = apidata2.read_one(sql)['product_code']
        if product_code[:1] == 'Z':
            set_key = 'product'
            SaveRedis(product_id, set_key)
        if product_code[:1] == 'C':
            set_key = 'product1'
            SaveRedis(product_id, set_key)


def operationData2DB(datas, product_ids, database, tableName, tableNames, cols, tags):
    try:
        datas = check_out_of_range(cols, datas, product_ids, tableName, tags)
        for product_id in product_ids:
            try:
                datas['product_id'] = product_id
                msg = '共{}个产品，正在运行的是第{}个，{}'.format(len(product_ids), product_ids.index(product_id) + 1,
                                                                product_id)
                log_module(msg)
                unsaved_data_list = []
                update_sql_list = []
                # 读取历史数据
                history_datas = get_history_data(database, tableNames, product_id, cols, tableName)

                if history_datas:
                    get_history_maps(history_datas, datas, cols, tableName, update_sql_list, unsaved_data_list,
                                     tableNames)
                else:
                    # 如果历史数据为空则可以直接入库
                    for _, item in datas.iterrows():
                        result = format_item(item)
                        if result:
                            unsaved_data_list.append(result)
                if update_sql_list:
                    # 批量执行更新sql
                    msg = '开始更新'
                    log_module(msg)
                    update_sql_str = "".join(update_sql_list)
                    database.execute(update_sql_str)
                    msg = '更新结束'
                    log_module(msg)
                # 批量保存数据
                if unsaved_data_list:
                    msg = '开始新增'
                    log_module(msg)
                    unsaved_list = [
                        {k: None if (isinstance(v, float) and np.isnan(v)) else v for k, v in d.items()}
                        for d in unsaved_data_list
                    ]
                    # 按 calculate_date 去重，保留第一条
                    seen_dates = set()
                    filtered_unsaved_data_list = []
                    for d in unsaved_list:
                        cdate = d.get("calculate_date")
                        if cdate in seen_dates:
                            msg = f'[指标计算]发现重复数据，产品：{product_id}，表：{tableName}，计算日期：{cdate},模块：{tags}, unsave_data_list: {str(unsaved_data_list)}'
                            remind_info(msg, 'MSG_ERROR')
                            continue
                        seen_dates.add(cdate)
                        filtered_unsaved_data_list.append(d)
                    unsaved_list = [
                        {'sub_id': d['product_id'], **{k: v for k, v in d.items() if k != 'product_id'}}
                        for d in filtered_unsaved_data_list
                    ]
                    SaveNewData(tableName, unsaved_list, database, tableNames)
                    msg = '新增结束'
                    log_module(msg)
            except Exception as e:
                insert_redis(product_id)
                msg = '报错：{}\n产品：{}\n表：{}\n模块：{},产品已重新加入队列'.format(str(e), str(product_id), tableName,
                                                                                   tags)
                remind_info(msg, 'ERROR')
    except Exception as e:
        msg = '报错：{}\n产品：{}\n表：{}\n模块：{}'.format(str(e), str(product_ids), tableName, tags)
        remind_info(msg, 'ERROR')


def UpdateValidData(product_id, database):
    '''
    将计算为空且有效的数据置为无效
    :param data:
    :return:
    '''
    tableName_list = ['lh_dc_wealth_daily_growth',
                      'lh_dc_wealth_interpolate_value',
                      'lh_dc_wealth_accumulated_return',
                      'lh_dc_wealth_annualized_simple_return',
                      'lh_dc_wealth_annualized_compound_return',
                      'lh_dc_wealth_annualized_daily_return',
                      'lh_dc_wealth_max_drawdown',
                      'lh_dc_wealth_volatility_seven_day_basis',
                      'lh_dc_wealth_downward_volatility_seven_day_basis',
                      'lh_dc_wealth_skewness1',
                      'lh_dc_wealth_skewness2',
                      'lh_dc_wealth_skewness3',
                      'lh_dc_wealth_kurtosis1',
                      'lh_dc_wealth_kurtosis2',
                      'lh_dc_wealth_kurtosis3',
                      'lh_dc_wealth_sharpe_seven_day_basis',
                      'lh_dc_wealth_sortino_seven_day_basis',
                      'lh_dc_wealth_calmar1',
                      'lh_dc_wealth_calmar2',
                      'lh_dc_wealth_calmar3',
                      'lh_dc_wealth_bff_accumulated_return',
                      'lh_dc_wealth_bff_annualized_simple_return',
                      'lh_dc_wealth_bff_annualized_compound_return',
                      'lh_dc_wealth_excess_return',
                      'lh_dc_wealth_beta_seven_day_basis1',
                      'lh_dc_wealth_beta_seven_day_basis2',
                      'lh_dc_wealth_beta_seven_day_basis3',
                      'lh_dc_wealth_jensen_seven_day_basis1',
                      'lh_dc_wealth_jensen_seven_day_basis2',
                      'lh_dc_wealth_jensen_seven_day_basis3',
                      'lh_dc_wealth_tracking_error_seven_day_basis1',
                      'lh_dc_wealth_tracking_error_seven_day_basis2',
                      'lh_dc_wealth_tracking_error_seven_day_basis3',
                      'lh_dc_wealth_information_ratio_seven_day_basis1',
                      'lh_dc_wealth_information_ratio_seven_day_basis2',
                      'lh_dc_wealth_information_ratio_seven_day_basis3',
                      'lh_dc_wealth_seven_day_supplement',
                      'lh_dc_wealth_this_month_supplement_return',
                      'lh_dc_wealth_this_month_supplement_before_fixed_fee_return',
                      'lh_dc_wealth_this_month_supplement_risk',
                      'lh_dc_wealth_this_month_supplement_risk_adjust_return',
                      'lh_dc_wealth_xingyin_customize_index',
                      'lh_dc_wealth_open_period_return',
                      'lh_dc_wealth_open_period_before_fixed_fee_return',
                      'lh_dc_wealth_open_period_risk',
                      'lh_dc_wealth_open_period_risk_adjust_return',
                      'lh_dc_wealth_open_period_information_ratio',
                      'lh_dc_wealth_accumulated_return2',
                      'lh_dc_wealth_annualized_simple_return2',
                      'lh_dc_wealth_annualized_compound_return2',
                      'lh_dc_wealth_bff_accumulated_return2',
                      'lh_dc_wealth_bff_annualized_simple_return2',
                      'lh_dc_wealth_bff_annualized_compound_return2',
                      'lh_dc_wealth_positive_return',
                      'lh_dc_wealth_positive_return_benchmark',
                      'lh_dc_wealth_positive_open_period_return',
                      'lh_dc_wealth_max_drawdown2',
                      'lh_dc_wealth_volatility_seven_day_basis2',
                      'lh_dc_wealth_downward_volatility_seven_day_basis2',
                      'lh_dc_wealth_bff_annualized_daily_return']
    update_sql_list = []
    for tableName in tableName_list:
        tableNames = GetTables(tableName, database)
        for _tableName in tableNames:
            update_time = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
            update_sql = f"update {_tableName} set valid=0,update_time='{update_time}' where product_id='{product_id}' and valid = 1;"
            update_sql_list.append(update_sql)

    # tableName_single_list = [
    #             'lh_dc_wealth_open_period_index',
    #             'lh_dc_wealth_open_period_index2',
    #         ]
    # for tableName in tableName_single_list:
    #     update_time = datetime.datetime.strftime(datetime.datetime.now(), "%Y-%m-%d %H:%M:%S")
    #     update_sql = f"update {_tableName} set valid=0,update_time='{update_time}' where product_id='{product_id}' and valid = 1;"
    #     update_sql_list.append(update_sql)
    if update_sql_list:
        # 批量执行更新sql
        if database.connect_db():
            database.execute("".join(update_sql_list))
        # database.execute("".join(update_sql_list))


def SaveDailyGrowthData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_daily_growth"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['daily_growth',
            'daily_growth_benchmark_lower',
            'daily_growth_benchmark_upper']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveInterpolateValueData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_interpolate_value"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['interpolate_net_value',
            'interpolate_accumulated_net_value',
            'interpolate_net_value_benchmark_lower',
            'interpolate_net_value_benchmark_upper']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveAccumulatedReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_accumulated_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_accumulated_return',
            'seven_day_accumulated_return_benchmark_lower',
            'seven_day_accumulated_return_benchmark_upper',
            'seven_day_accumulated_return_below_benchmark_lower',
            'seven_day_accumulated_return_benchmark_lower_deviation',
            'seven_day_accumulated_return_benchmark_upper_deviation',
            'month_accumulated_return',
            'month_accumulated_return_benchmark_lower',
            'month_accumulated_return_benchmark_upper',
            'month_accumulated_return_below_benchmark_lower',
            'month_accumulated_return_benchmark_lower_deviation',
            'month_accumulated_return_benchmark_upper_deviation',
            'quarter_accumulated_return',
            'quarter_accumulated_return_benchmark_lower',
            'quarter_accumulated_return_benchmark_upper',
            'quarter_accumulated_return_below_benchmark_lower',
            'quarter_accumulated_return_benchmark_lower_deviation',
            'quarter_accumulated_return_benchmark_upper_deviation',
            'half_accumulated_return',
            'half_accumulated_return_benchmark_lower',
            'half_accumulated_return_benchmark_upper',
            'half_accumulated_return_below_benchmark_lower',
            'half_accumulated_return_benchmark_lower_deviation',
            'half_accumulated_return_benchmark_upper_deviation',
            'one_year_accumulated_return',
            'one_year_accumulated_return_benchmark_lower',
            'one_year_accumulated_return_benchmark_upper',
            'one_year_accumulated_return_below_benchmark_lower',
            'one_year_accumulated_return_benchmark_lower_deviation',
            'one_year_accumulated_return_benchmark_upper_deviation',
            'two_year_accumulated_return',
            'two_year_accumulated_return_benchmark_lower',
            'two_year_accumulated_return_benchmark_upper',
            'two_year_accumulated_return_below_benchmark_lower',
            'two_year_accumulated_return_benchmark_lower_deviation',
            'two_year_accumulated_return_benchmark_upper_deviation',
            'three_year_accumulated_return',
            'three_year_accumulated_return_benchmark_lower',
            'three_year_accumulated_return_benchmark_upper',
            'three_year_accumulated_return_below_benchmark_lower',
            'three_year_accumulated_return_benchmark_lower_deviation',
            'three_year_accumulated_return_benchmark_upper_deviation',
            'this_quarter_accumulated_return',
            'this_quarter_accumulated_return_benchmark_lower',
            'this_quarter_accumulated_return_benchmark_upper',
            'this_quarter_accumulated_return_below_benchmark_lower',
            'this_quarter_accumulated_return_benchmark_lower_deviation',
            'this_quarter_accumulated_return_benchmark_upper_deviation',
            'this_year_accumulated_return',
            'this_year_accumulated_return_benchmark_lower',
            'this_year_accumulated_return_benchmark_upper',
            'this_year_accumulated_return_below_benchmark_lower',
            'this_year_accumulated_return_benchmark_lower_deviation',
            'this_year_accumulated_return_benchmark_upper_deviation',
            'establishment_accumulated_return',
            'establishment_accumulated_return_benchmark_lower',
            'establishment_accumulated_return_benchmark_upper',
            'establishment_accumulated_return_below_benchmark_lower',
            'establishment_accumulated_return_benchmark_lower_deviation',
            'establishment_accumulated_return_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveAnnualizedSimpleReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_annualized_simple_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_annualized_simple_return',
            'seven_day_annualized_simple_return_benchmark_lower',
            'seven_day_annualized_simple_return_benchmark_upper',
            'seven_day_annualized_simple_return_below_benchmark_lower',
            'seven_day_annualized_simple_return_benchmark_lower_deviation',
            'seven_day_annualized_simple_return_benchmark_upper_deviation',
            'month_annualized_simple_return',
            'month_annualized_simple_return_benchmark_lower',
            'month_annualized_simple_return_benchmark_upper',
            'month_annualized_simple_return_below_benchmark_lower',
            'month_annualized_simple_return_benchmark_lower_deviation',
            'month_annualized_simple_return_benchmark_upper_deviation',
            'quarter_annualized_simple_return',
            'quarter_annualized_simple_return_benchmark_lower',
            'quarter_annualized_simple_return_benchmark_upper',
            'quarter_annualized_simple_return_below_benchmark_lower',
            'quarter_annualized_simple_return_benchmark_lower_deviation',
            'quarter_annualized_simple_return_benchmark_upper_deviation',
            'half_annualized_simple_return',
            'half_annualized_simple_return_benchmark_lower',
            'half_annualized_simple_return_benchmark_upper',
            'half_annualized_simple_return_below_benchmark_lower',
            'half_annualized_simple_return_benchmark_lower_deviation',
            'half_annualized_simple_return_benchmark_upper_deviation',
            'one_year_annualized_simple_return',
            'one_year_annualized_simple_return_benchmark_lower',
            'one_year_annualized_simple_return_benchmark_upper',
            'one_year_annualized_simple_return_below_benchmark_lower',
            'one_year_annualized_simple_return_benchmark_lower_deviation',
            'one_year_annualized_simple_return_benchmark_upper_deviation',
            'two_year_annualized_simple_return',
            'two_year_annualized_simple_return_benchmark_lower',
            'two_year_annualized_simple_return_benchmark_upper',
            'two_year_annualized_simple_return_below_benchmark_lower',
            'two_year_annualized_simple_return_benchmark_lower_deviation',
            'two_year_annualized_simple_return_benchmark_upper_deviation',
            'three_year_annualized_simple_return',
            'three_year_annualized_simple_return_benchmark_lower',
            'three_year_annualized_simple_return_benchmark_upper',
            'three_year_annualized_simple_return_below_benchmark_lower',
            'three_year_annualized_simple_return_benchmark_lower_deviation',
            'three_year_annualized_simple_return_benchmark_upper_deviation',
            'this_quarter_annualized_simple_return',
            'this_quarter_annualized_simple_return_benchmark_lower',
            'this_quarter_annualized_simple_return_benchmark_upper',
            'this_quarter_annualized_simple_return_below_benchmark_lower',
            'this_quarter_annualized_simple_return_benchmark_lower_dev',
            'this_quarter_annualized_simple_return_benchmark_upper_dev',
            'this_year_annualized_simple_return',
            'this_year_annualized_simple_return_benchmark_lower',
            'this_year_annualized_simple_return_benchmark_upper',
            'this_year_annualized_simple_return_below_benchmark_lower',
            'this_year_annualized_simple_return_benchmark_lower_deviation',
            'this_year_annualized_simple_return_benchmark_upper_deviation',
            'establishment_annualized_simple_return',
            'establishment_annualized_simple_return_benchmark_lower',
            'establishment_annualized_simple_return_benchmark_upper',
            'establishment_annualized_simple_return_below_benchmark_lower',
            'establishment_annualized_simple_return_benchmark_lower_dev',
            'establishment_annualized_simple_return_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveAnnualizedCompoundReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_annualized_compound_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    datas.replace([np.inf, -np.inf], None, inplace=True)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_annualized_compound_return',
            'seven_day_annualized_compound_return_benchmark_lower',
            'seven_day_annualized_compound_return_benchmark_upper',
            'seven_day_annualized_compound_return_below_benchmark_lower',
            'seven_day_annualized_compound_return_benchmark_lower_dev',
            'seven_day_annualized_compound_return_benchmark_upper_dev',
            'month_annualized_compound_return',
            'month_annualized_compound_return_benchmark_lower',
            'month_annualized_compound_return_benchmark_upper',
            'month_annualized_compound_return_below_benchmark_lower',
            'month_annualized_compound_return_benchmark_lower_deviation',
            'month_annualized_compound_return_benchmark_upper_deviation',
            'quarter_annualized_compound_return',
            'quarter_annualized_compound_return_benchmark_lower',
            'quarter_annualized_compound_return_benchmark_upper',
            'quarter_annualized_compound_return_below_benchmark_lower',
            'quarter_annualized_compound_return_benchmark_lower_deviation',
            'quarter_annualized_compound_return_benchmark_upper_deviation',
            'half_annualized_compound_return',
            'half_annualized_compound_return_benchmark_lower',
            'half_annualized_compound_return_benchmark_upper',
            'half_annualized_compound_return_below_benchmark_lower',
            'half_annualized_compound_return_benchmark_lower_deviation',
            'half_annualized_compound_return_benchmark_upper_deviation',
            'one_year_annualized_compound_return',
            'one_year_annualized_compound_return_benchmark_lower',
            'one_year_annualized_compound_return_benchmark_upper',
            'one_year_annualized_compound_return_below_benchmark_lower',
            'one_year_annualized_compound_return_benchmark_lower_deviation',
            'one_year_annualized_compound_return_benchmark_upper_deviation',
            'two_year_annualized_compound_return',
            'two_year_annualized_compound_return_benchmark_lower',
            'two_year_annualized_compound_return_benchmark_upper',
            'two_year_annualized_compound_return_below_benchmark_lower',
            'two_year_annualized_compound_return_benchmark_lower_deviation',
            'two_year_annualized_compound_return_benchmark_upper_deviation',
            'three_year_annualized_compound_return',
            'three_year_annualized_compound_return_benchmark_lower',
            'three_year_annualized_compound_return_benchmark_upper',
            'three_year_annualized_compound_return_below_benchmark_lower',
            'three_year_annualized_compound_return_benchmark_lower_dev',
            'three_year_annualized_compound_return_benchmark_upper_dev',
            'this_quarter_annualized_compound_return',
            'this_quarter_annualized_compound_return_benchmark_lower',
            'this_quarter_annualized_compound_return_benchmark_upper',
            'this_quarter_annualized_compound_return_below_benchmark_lower',
            'this_quarter_annualized_compound_return_benchmark_lower_dev',
            'this_quarter_annualized_compound_return_benchmark_upper_dev',
            'this_year_annualized_compound_return',
            'this_year_annualized_compound_return_benchmark_lower',
            'this_year_annualized_compound_return_benchmark_upper',
            'this_year_annualized_compound_return_below_benchmark_lower',
            'this_year_annualized_compound_return_benchmark_lower_dev',
            'this_year_annualized_compound_return_benchmark_upper_dev',
            'establishment_annualized_compound_return',
            'establishment_annualized_compound_return_benchmark_lower',
            'establishment_annualized_compound_return_benchmark_upper',
            'establishment_annualized_compound_return_below_benchmark_low',
            'establishment_annualized_compound_return_benchmark_lower_dev',
            'establishment_annualized_compound_return_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveAnnualizedDailyReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_annualized_daily_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    datas.replace([np.inf, -np.inf], None, inplace=True)
    tableNames = GetTables(tableName, database)
    cols = ['ann_simple_daily_return',
            'ann_simple_daily_return_benchmark_lower',
            'ann_simple_daily_return_benchmark_upper',
            'ann_simple_daily_return_benchmark_middle',
            'ann_simple_daily_return_below_benchmark_lower',
            'ann_simple_daily_return_below_benchmark_upper',
            'ann_simple_daily_return_below_benchmark_middle',
            'ann_simple_daily_return_benchmark_lower_dev',
            'ann_simple_daily_return_benchmark_upper_dev',
            'ann_simple_daily_return_benchmark_middle_dev',
            'ann_compound_daily_return',
            'ann_compound_daily_return_benchmark_lower',
            'ann_compound_daily_return_benchmark_upper',
            'ann_compound_daily_return_benchmark_middle',
            'ann_compound_daily_return_below_benchmark_lower',
            'ann_compound_daily_return_below_benchmark_upper',
            'ann_compound_daily_return_below_benchmark_middle',
            'ann_compound_daily_return_benchmark_lower_dev',
            'ann_compound_daily_return_benchmark_upper_dev',
            'ann_compound_daily_return_benchmark_middle_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveMaxDrawdownData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_max_drawdown"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_max_drawdown',
            'seven_day_max_drawdown_benchmark_lower',
            'seven_day_max_drawdown_benchmark_upper',
            'seven_day_max_drawdown_below_benchmark_lower',
            'seven_day_max_drawdown_benchmark_lower_deviation',
            'seven_day_max_drawdown_benchmark_upper_deviation',
            'month_max_drawdown',
            'month_max_drawdown_benchmark_lower',
            'month_max_drawdown_benchmark_upper',
            'month_max_drawdown_below_benchmark_lower',
            'month_max_drawdown_benchmark_lower_deviation',
            'month_max_drawdown_benchmark_upper_deviation',
            'quarter_max_drawdown',
            'quarter_max_drawdown_benchmark_lower',
            'quarter_max_drawdown_benchmark_upper',
            'quarter_max_drawdown_below_benchmark_lower',
            'quarter_max_drawdown_benchmark_lower_deviation',
            'quarter_max_drawdown_benchmark_upper_deviation',
            'half_max_drawdown',
            'half_max_drawdown_benchmark_lower',
            'half_max_drawdown_benchmark_upper',
            'half_max_drawdown_below_benchmark_lower',
            'half_max_drawdown_benchmark_lower_deviation',
            'half_max_drawdown_benchmark_upper_deviation',
            'one_year_max_drawdown',
            'one_year_max_drawdown_benchmark_lower',
            'one_year_max_drawdown_benchmark_upper',
            'one_year_max_drawdown_below_benchmark_lower',
            'one_year_max_drawdown_benchmark_lower_deviation',
            'one_year_max_drawdown_benchmark_upper_deviation',
            'two_year_max_drawdown',
            'two_year_max_drawdown_benchmark_lower',
            'two_year_max_drawdown_benchmark_upper',
            'two_year_max_drawdown_below_benchmark_lower',
            'two_year_max_drawdown_benchmark_lower_deviation',
            'two_year_max_drawdown_benchmark_upper_deviation',
            'three_year_max_drawdown',
            'three_year_max_drawdown_benchmark_lower',
            'three_year_max_drawdown_benchmark_upper',
            'three_year_max_drawdown_below_benchmark_lower',
            'three_year_max_drawdown_benchmark_lower_deviation',
            'three_year_max_drawdown_benchmark_upper_deviation',
            'this_quarter_max_drawdown',
            'this_quarter_max_drawdown_benchmark_lower',
            'this_quarter_max_drawdown_benchmark_upper',
            'this_quarter_max_drawdown_below_benchmark_lower',
            'this_quarter_max_drawdown_benchmark_lower_deviation',
            'this_quarter_max_drawdown_benchmark_upper_deviation',
            'this_year_max_drawdown',
            'this_year_max_drawdown_benchmark_lower',
            'this_year_max_drawdown_benchmark_upper',
            'this_year_max_drawdown_below_benchmark_lower',
            'this_year_max_drawdown_benchmark_lower_deviation',
            'this_year_max_drawdown_benchmark_upper_deviation',
            'establishment_max_drawdown',
            'establishment_max_drawdown_benchmark_lower',
            'establishment_max_drawdown_benchmark_upper',
            'establishment_max_drawdown_below_benchmark_lower',
            'establishment_max_drawdown_benchmark_lower_deviation',
            'establishment_max_drawdown_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveVolatilitySevenDayBasisData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_volatility_seven_day_basis"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['month_volatility',
            'month_volatility_benchmark_lower',
            'month_volatility_benchmark_upper',
            'month_volatility_below_benchmark_lower',
            'month_volatility_benchmark_lower_deviation',
            'month_volatility_benchmark_upper_deviation',
            'quarter_volatility',
            'quarter_volatility_benchmark_lower',
            'quarter_volatility_benchmark_upper',
            'quarter_volatility_below_benchmark_lower',
            'quarter_volatility_benchmark_lower_deviation',
            'quarter_volatility_benchmark_upper_deviation',
            'half_volatility',
            'half_volatility_benchmark_lower',
            'half_volatility_benchmark_upper',
            'half_volatility_below_benchmark_lower',
            'half_volatility_benchmark_lower_deviation',
            'half_volatility_benchmark_upper_deviation',
            'one_year_volatility',
            'one_year_volatility_benchmark_lower',
            'one_year_volatility_benchmark_upper',
            'one_year_volatility_below_benchmark_lower',
            'one_year_volatility_benchmark_lower_deviation',
            'one_year_volatility_benchmark_upper_deviation',
            'two_year_volatility',
            'two_year_volatility_benchmark_lower',
            'two_year_volatility_benchmark_upper',
            'two_year_volatility_below_benchmark_lower',
            'two_year_volatility_benchmark_lower_deviation',
            'two_year_volatility_benchmark_upper_deviation',
            'three_year_volatility',
            'three_year_volatility_benchmark_lower',
            'three_year_volatility_benchmark_upper',
            'three_year_volatility_below_benchmark_lower',
            'three_year_volatility_benchmark_lower_deviation',
            'three_year_volatility_benchmark_upper_deviation',
            'this_quarter_volatility',
            'this_quarter_volatility_benchmark_lower',
            'this_quarter_volatility_benchmark_upper',
            'this_quarter_volatility_below_benchmark_lower',
            'this_quarter_volatility_benchmark_lower_deviation',
            'this_quarter_volatility_benchmark_upper_deviation',
            'this_year_volatility',
            'this_year_volatility_benchmark_lower',
            'this_year_volatility_benchmark_upper',
            'this_year_volatility_below_benchmark_lower',
            'this_year_volatility_benchmark_lower_deviation',
            'this_year_volatility_benchmark_upper_deviation',
            'establishment_volatility',
            'establishment_volatility_benchmark_lower',
            'establishment_volatility_benchmark_upper',
            'establishment_volatility_below_benchmark_lower',
            'establishment_volatility_benchmark_lower_deviation',
            'establishment_volatility_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveDownwardVolatilitySevenDayBasisData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_downward_volatility_seven_day_basis"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['month_downward_volatility',
            'month_downward_volatility_benchmark_lower',
            'month_downward_volatility_benchmark_upper',
            'month_downward_volatility_below_benchmark_lower',
            'month_downward_volatility_benchmark_lower_deviation',
            'month_downward_volatility_benchmark_upper_deviation',
            'quarter_downward_volatility',
            'quarter_downward_volatility_benchmark_lower',
            'quarter_downward_volatility_benchmark_upper',
            'quarter_downward_volatility_below_benchmark_lower',
            'quarter_downward_volatility_benchmark_lower_deviation',
            'quarter_downward_volatility_benchmark_upper_deviation',
            'half_downward_volatility',
            'half_downward_volatility_benchmark_lower',
            'half_downward_volatility_benchmark_upper',
            'half_downward_volatility_below_benchmark_lower',
            'half_downward_volatility_benchmark_lower_deviation',
            'half_downward_volatility_benchmark_upper_deviation',
            'one_year_downward_volatility',
            'one_year_downward_volatility_benchmark_lower',
            'one_year_downward_volatility_benchmark_upper',
            'one_year_downward_volatility_below_benchmark_lower',
            'one_year_downward_volatility_benchmark_lower_deviation',
            'one_year_downward_volatility_benchmark_upper_deviation',
            'two_year_downward_volatility',
            'two_year_downward_volatility_benchmark_lower',
            'two_year_downward_volatility_benchmark_upper',
            'two_year_downward_volatility_below_benchmark_lower',
            'two_year_downward_volatility_benchmark_lower_deviation',
            'two_year_downward_volatility_benchmark_upper_deviation',
            'three_year_downward_volatility',
            'three_year_downward_volatility_benchmark_lower',
            'three_year_downward_volatility_benchmark_upper',
            'three_year_downward_volatility_below_benchmark_lower',
            'three_year_downward_volatility_benchmark_lower_deviation',
            'three_year_downward_volatility_benchmark_upper_deviation',
            'this_quarter_downward_volatility',
            'this_quarter_downward_volatility_benchmark_lower',
            'this_quarter_downward_volatility_benchmark_upper',
            'this_quarter_downward_volatility_below_benchmark_lower',
            'this_quarter_downward_volatility_benchmark_lower_deviation',
            'this_quarter_downward_volatility_benchmark_upper_deviation',
            'this_year_downward_volatility',
            'this_year_downward_volatility_benchmark_lower',
            'this_year_downward_volatility_benchmark_upper',
            'this_year_downward_volatility_below_benchmark_lower',
            'this_year_downward_volatility_benchmark_lower_deviation',
            'this_year_downward_volatility_benchmark_upper_deviation',
            'establishment_downward_volatility',
            'establishment_downward_volatility_benchmark_lower',
            'establishment_downward_volatility_benchmark_upper',
            'establishment_downward_volatility_below_benchmark_lower',
            'establishment_downward_volatility_benchmark_lower_deviation',
            'establishment_downward_volatility_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveSkewnessSevenDayBasis1Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_skewness1"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_skewness',
            'seven_day_skewness_benchmark_lower',
            'seven_day_skewness_benchmark_upper',
            'seven_day_skewness_below_benchmark_lower',
            'seven_day_skewness_benchmark_lower_deviation',
            'seven_day_skewness_benchmark_upper_deviation',
            'month_skewness',
            'month_skewness_benchmark_lower',
            'month_skewness_benchmark_upper',
            'month_skewness_below_benchmark_lower',
            'month_skewness_benchmark_lower_deviation',
            'month_skewness_benchmark_upper_deviation',
            'quarter_skewness',
            'quarter_skewness_benchmark_lower',
            'quarter_skewness_benchmark_upper',
            'quarter_skewness_below_benchmark_lower',
            'quarter_skewness_benchmark_lower_deviation',
            'quarter_skewness_benchmark_upper_deviation',
            'half_skewness',
            'half_skewness_benchmark_lower',
            'half_skewness_benchmark_upper',
            'half_skewness_below_benchmark_lower',
            'half_skewness_benchmark_lower_deviation',
            'half_skewness_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveSkewnessSevenDayBasis2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_skewness2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['one_year_skewness',
            'one_year_skewness_benchmark_lower',
            'one_year_skewness_benchmark_upper',
            'one_year_skewness_below_benchmark_lower',
            'one_year_skewness_benchmark_lower_deviation',
            'one_year_skewness_benchmark_upper_deviation',
            'two_year_skewness',
            'two_year_skewness_benchmark_lower',
            'two_year_skewness_benchmark_upper',
            'two_year_skewness_below_benchmark_lower',
            'two_year_skewness_benchmark_lower_deviation',
            'two_year_skewness_benchmark_upper_deviation',
            'three_year_skewness',
            'three_year_skewness_benchmark_lower',
            'three_year_skewness_benchmark_upper',
            'three_year_skewness_below_benchmark_lower',
            'three_year_skewness_benchmark_lower_deviation',
            'three_year_skewness_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveSkewnessSevenDayBasis3Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_skewness3"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['this_quarter_skewness',
            'this_quarter_skewness_benchmark_lower',
            'this_quarter_skewness_benchmark_upper',
            'this_quarter_skewness_below_benchmark_lower',
            'this_quarter_skewness_benchmark_lower_deviation',
            'this_quarter_skewness_benchmark_upper_deviation',
            'this_year_skewness',
            'this_year_skewness_benchmark_lower',
            'this_year_skewness_benchmark_upper',
            'this_year_skewness_below_benchmark_lower',
            'this_year_skewness_benchmark_lower_deviation',
            'this_year_skewness_benchmark_upper_deviation',
            'establishment_skewness',
            'establishment_skewness_benchmark_lower',
            'establishment_skewness_benchmark_upper',
            'establishment_skewness_below_benchmark_lower',
            'establishment_skewness_benchmark_lower_deviation',
            'establishment_skewness_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveKurtosisSevenDayBasis1Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_kurtosis1"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_kurtosis',
            'seven_day_kurtosis_benchmark_lower',
            'seven_day_kurtosis_benchmark_upper',
            'seven_day_kurtosis_below_benchmark_lower',
            'seven_day_kurtosis_benchmark_lower_deviation',
            'seven_day_kurtosis_benchmark_upper_deviation',
            'month_kurtosis',
            'month_kurtosis_benchmark_lower',
            'month_kurtosis_benchmark_upper',
            'month_kurtosis_below_benchmark_lower',
            'month_kurtosis_benchmark_lower_deviation',
            'month_kurtosis_benchmark_upper_deviation',
            'quarter_kurtosis',
            'quarter_kurtosis_benchmark_lower',
            'quarter_kurtosis_benchmark_upper',
            'quarter_kurtosis_below_benchmark_lower',
            'quarter_kurtosis_benchmark_lower_deviation',
            'quarter_kurtosis_benchmark_upper_deviation',
            'half_kurtosis',
            'half_kurtosis_benchmark_lower',
            'half_kurtosis_benchmark_upper',
            'half_kurtosis_below_benchmark_lower',
            'half_kurtosis_benchmark_lower_deviation',
            'half_kurtosis_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveKurtosisSevenDayBasis2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_kurtosis2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['one_year_kurtosis',
            'one_year_kurtosis_benchmark_lower',
            'one_year_kurtosis_benchmark_upper',
            'one_year_kurtosis_below_benchmark_lower',
            'one_year_kurtosis_benchmark_lower_deviation',
            'one_year_kurtosis_benchmark_upper_deviation',
            'two_year_kurtosis',
            'two_year_kurtosis_benchmark_lower',
            'two_year_kurtosis_benchmark_upper',
            'two_year_kurtosis_below_benchmark_lower',
            'two_year_kurtosis_benchmark_lower_deviation',
            'two_year_kurtosis_benchmark_upper_deviation',
            'three_year_kurtosis',
            'three_year_kurtosis_benchmark_lower',
            'three_year_kurtosis_benchmark_upper',
            'three_year_kurtosis_below_benchmark_lower',
            'three_year_kurtosis_benchmark_lower_deviation',
            'three_year_kurtosis_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveKurtosisSevenDayBasis3Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_kurtosis3"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['this_quarter_kurtosis',
            'this_quarter_kurtosis_benchmark_lower',
            'this_quarter_kurtosis_benchmark_upper',
            'this_quarter_kurtosis_below_benchmark_lower',
            'this_quarter_kurtosis_benchmark_lower_deviation',
            'this_quarter_kurtosis_benchmark_upper_deviation',
            'this_year_kurtosis',
            'this_year_kurtosis_benchmark_lower',
            'this_year_kurtosis_benchmark_upper',
            'this_year_kurtosis_below_benchmark_lower',
            'this_year_kurtosis_benchmark_lower_deviation',
            'this_year_kurtosis_benchmark_upper_deviation',
            'establishment_kurtosis',
            'establishment_kurtosis_benchmark_lower',
            'establishment_kurtosis_benchmark_upper',
            'establishment_kurtosis_below_benchmark_lower',
            'establishment_kurtosis_benchmark_lower_deviation',
            'establishment_kurtosis_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveSharpeSevenDayBasisData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_sharpe_seven_day_basis"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['month_sharpe',
            'month_sharpe_benchmark_lower',
            'month_sharpe_benchmark_upper',
            'month_sharpe_below_benchmark_lower',
            'month_sharpe_benchmark_lower_deviation',
            'month_sharpe_benchmark_upper_deviation',
            'quarter_sharpe',
            'quarter_sharpe_benchmark_lower',
            'quarter_sharpe_benchmark_upper',
            'quarter_sharpe_below_benchmark_lower',
            'quarter_sharpe_benchmark_lower_deviation',
            'quarter_sharpe_benchmark_upper_deviation',
            'half_sharpe',
            'half_sharpe_benchmark_lower',
            'half_sharpe_benchmark_upper',
            'half_sharpe_below_benchmark_lower',
            'half_sharpe_benchmark_lower_deviation',
            'half_sharpe_benchmark_upper_deviation',
            'one_year_sharpe',
            'one_year_sharpe_benchmark_lower',
            'one_year_sharpe_benchmark_upper',
            'one_year_sharpe_below_benchmark_lower',
            'one_year_sharpe_benchmark_lower_deviation',
            'one_year_sharpe_benchmark_upper_deviation',
            'two_year_sharpe',
            'two_year_sharpe_benchmark_lower',
            'two_year_sharpe_benchmark_upper',
            'two_year_sharpe_below_benchmark_lower',
            'two_year_sharpe_benchmark_lower_deviation',
            'two_year_sharpe_benchmark_upper_deviation',
            'three_year_sharpe',
            'three_year_sharpe_benchmark_lower',
            'three_year_sharpe_benchmark_upper',
            'three_year_sharpe_below_benchmark_lower',
            'three_year_sharpe_benchmark_lower_deviation',
            'three_year_sharpe_benchmark_upper_deviation',
            'this_quarter_sharpe',
            'this_quarter_sharpe_benchmark_lower',
            'this_quarter_sharpe_benchmark_upper',
            'this_quarter_sharpe_below_benchmark_lower',
            'this_quarter_sharpe_benchmark_lower_deviation',
            'this_quarter_sharpe_benchmark_upper_deviation',
            'this_year_sharpe',
            'this_year_sharpe_benchmark_lower',
            'this_year_sharpe_benchmark_upper',
            'this_year_sharpe_below_benchmark_lower',
            'this_year_sharpe_benchmark_lower_deviation',
            'this_year_sharpe_benchmark_upper_deviation',
            'establishment_sharpe',
            'establishment_sharpe_benchmark_lower',
            'establishment_sharpe_benchmark_upper',
            'establishment_sharpe_below_benchmark_lower',
            'establishment_sharpe_benchmark_lower_deviation',
            'establishment_sharpe_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveSortinoSevenDayBasisData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_sortino_seven_day_basis"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['month_sortino',
            'month_sortino_benchmark_lower',
            'month_sortino_benchmark_upper',
            'month_sortino_below_benchmark_lower',
            'month_sortino_benchmark_lower_deviation',
            'month_sortino_benchmark_upper_deviation',
            'quarter_sortino',
            'quarter_sortino_benchmark_lower',
            'quarter_sortino_benchmark_upper',
            'quarter_sortino_below_benchmark_lower',
            'quarter_sortino_benchmark_lower_deviation',
            'quarter_sortino_benchmark_upper_deviation',
            'half_sortino',
            'half_sortino_benchmark_lower',
            'half_sortino_benchmark_upper',
            'half_sortino_below_benchmark_lower',
            'half_sortino_benchmark_lower_deviation',
            'half_sortino_benchmark_upper_deviation',
            'one_year_sortino',
            'one_year_sortino_benchmark_lower',
            'one_year_sortino_benchmark_upper',
            'one_year_sortino_below_benchmark_lower',
            'one_year_sortino_benchmark_lower_deviation',
            'one_year_sortino_benchmark_upper_deviation',
            'two_year_sortino',
            'two_year_sortino_benchmark_lower',
            'two_year_sortino_benchmark_upper',
            'two_year_sortino_below_benchmark_lower',
            'two_year_sortino_benchmark_lower_deviation',
            'two_year_sortino_benchmark_upper_deviation',
            'three_year_sortino',
            'three_year_sortino_benchmark_lower',
            'three_year_sortino_benchmark_upper',
            'three_year_sortino_below_benchmark_lower',
            'three_year_sortino_benchmark_lower_deviation',
            'three_year_sortino_benchmark_upper_deviation',
            'this_quarter_sortino',
            'this_quarter_sortino_benchmark_lower',
            'this_quarter_sortino_benchmark_upper',
            'this_quarter_sortino_below_benchmark_lower',
            'this_quarter_sortino_benchmark_lower_deviation',
            'this_quarter_sortino_benchmark_upper_deviation',
            'this_year_sortino',
            'this_year_sortino_benchmark_lower',
            'this_year_sortino_benchmark_upper',
            'this_year_sortino_below_benchmark_lower',
            'this_year_sortino_benchmark_lower_deviation',
            'this_year_sortino_benchmark_upper_deviation',
            'establishment_sortino',
            'establishment_sortino_benchmark_lower',
            'establishment_sortino_benchmark_upper',
            'establishment_sortino_below_benchmark_lower',
            'establishment_sortino_benchmark_lower_deviation',
            'establishment_sortino_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveCalmarSevenDayBasis1Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_calmar1"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['month_calmar',
            'month_calmar_benchmark_lower',
            'month_calmar_benchmark_upper',
            'month_calmar_below_benchmark_lower',
            'month_calmar_benchmark_lower_deviation',
            'month_calmar_benchmark_upper_deviation',
            'quarter_calmar',
            'quarter_calmar_benchmark_lower',
            'quarter_calmar_benchmark_upper',
            'quarter_calmar_below_benchmark_lower',
            'quarter_calmar_benchmark_lower_deviation',
            'quarter_calmar_benchmark_upper_deviation',
            'half_calmar',
            'half_calmar_benchmark_lower',
            'half_calmar_benchmark_upper',
            'half_calmar_below_benchmark_lower',
            'half_calmar_benchmark_lower_deviation',
            'half_calmar_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveCalmarSevenDayBasis2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_calmar2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['one_year_calmar',
            'one_year_calmar_benchmark_lower',
            'one_year_calmar_benchmark_upper',
            'one_year_calmar_below_benchmark_lower',
            'one_year_calmar_benchmark_lower_deviation',
            'one_year_calmar_benchmark_upper_deviation',
            'two_year_calmar',
            'two_year_calmar_benchmark_lower',
            'two_year_calmar_benchmark_upper',
            'two_year_calmar_below_benchmark_lower',
            'two_year_calmar_benchmark_lower_deviation',
            'two_year_calmar_benchmark_upper_deviation',
            'three_year_calmar',
            'three_year_calmar_benchmark_lower',
            'three_year_calmar_benchmark_upper',
            'three_year_calmar_below_benchmark_lower',
            'three_year_calmar_benchmark_lower_deviation',
            'three_year_calmar_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveCalmarSevenDayBasis3Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_calmar3"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['this_quarter_calmar',
            'this_quarter_calmar_benchmark_lower',
            'this_quarter_calmar_benchmark_upper',
            'this_quarter_calmar_below_benchmark_lower',
            'this_quarter_calmar_benchmark_lower_deviation',
            'this_quarter_calmar_benchmark_upper_deviation',
            'this_year_calmar',
            'this_year_calmar_benchmark_lower',
            'this_year_calmar_benchmark_upper',
            'this_year_calmar_below_benchmark_lower',
            'this_year_calmar_benchmark_lower_deviation',
            'this_year_calmar_benchmark_upper_deviation',
            'establishment_calmar',
            'establishment_calmar_benchmark_lower',
            'establishment_calmar_benchmark_upper',
            'establishment_calmar_below_benchmark_lower',
            'establishment_calmar_benchmark_lower_deviation',
            'establishment_calmar_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveBeforeFixedFeeAccumulatedReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_bff_accumulated_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_bffacc_return',
            'seven_day_accumulated_return_benchmark_lower',
            'seven_day_accumulated_return_benchmark_upper',
            'seven_day_bffacc_return_below_benchmark_lower',
            'seven_day_bffacc_return_benchmark_lower_deviation',
            'seven_day_bffacc_return_benchmark_upper_deviation',
            'month_bffacc_return',
            'month_accumulated_return_benchmark_lower',
            'month_accumulated_return_benchmark_upper',
            'month_bffacc_return_below_benchmark_lower',
            'month_bffacc_return_benchmark_lower_deviation',
            'month_bffacc_return_benchmark_upper_deviation',
            'quarter_bffacc_return',
            'quarter_accumulated_return_benchmark_lower',
            'quarter_accumulated_return_benchmark_upper',
            'quarter_bffacc_return_below_benchmark_lower',
            'quarter_bffacc_return_benchmark_lower_deviation',
            'quarter_bffacc_return_benchmark_upper_deviation',
            'half_bffacc_return',
            'half_accumulated_return_benchmark_lower',
            'half_accumulated_return_benchmark_upper',
            'half_bffacc_return_below_benchmark_lower',
            'half_bffacc_return_benchmark_lower_deviation',
            'half_bffacc_return_benchmark_upper_deviation',
            'one_year_bffacc_return',
            'one_year_accumulated_return_benchmark_lower',
            'one_year_accumulated_return_benchmark_upper',
            'one_year_bffacc_return_below_benchmark_lower',
            'one_year_bffacc_return_benchmark_lower_deviation',
            'one_year_bffacc_return_benchmark_upper_deviation',
            'two_year_bffacc_return',
            'two_year_accumulated_return_benchmark_lower',
            'two_year_accumulated_return_benchmark_upper',
            'two_year_bffacc_return_below_benchmark_lower',
            'two_year_bffacc_return_benchmark_lower_deviation',
            'two_year_bffacc_return_benchmark_upper_deviation',
            'three_year_bffacc_return',
            'three_year_accumulated_return_benchmark_lower',
            'three_year_accumulated_return_benchmark_upper',
            'three_year_bffacc_return_below_benchmark_lower',
            'three_year_bffacc_return_benchmark_lower_deviation',
            'three_year_bffacc_return_benchmark_upper_deviation',
            'this_quarter_bffacc_return',
            'this_quarter_accumulated_return_benchmark_lower',
            'this_quarter_accumulated_return_benchmark_upper',
            'this_quarter_bffacc_return_below_benchmark_lower',
            'this_quarter_bffacc_return_benchmark_lower_deviation',
            'this_quarter_bffacc_return_benchmark_upper_deviation',
            'this_year_bffacc_return',
            'this_year_accumulated_return_benchmark_lower',
            'this_year_accumulated_return_benchmark_upper',
            'this_year_bffacc_return_below_benchmark_lower',
            'this_year_bffacc_return_benchmark_lower_deviation',
            'this_year_bffacc_return_benchmark_upper_deviation',
            'establishment_bffacc_return',
            'establishment_accumulated_return_benchmark_lower',
            'establishment_accumulated_return_benchmark_upper',
            'establishment_bffacc_return_below_benchmark_lower',
            'establishment_bffacc_return_benchmark_lower_deviation',
            'establishment_bffacc_return_benchmark_upper_deviation']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveBeforeFixedFeeAnnualizedSimpleReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_bff_annualized_simple_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_bffann_simple_return',
            'seven_day_annualized_simple_return_benchmark_lower',
            'seven_day_annualized_simple_return_benchmark_upper',
            'seven_day_bffann_simple_return_below_benchmark_lower',
            'seven_day_bffann_simple_return_benchmark_lower_deviation',
            'seven_day_bffann_simple_return_benchmark_upper_deviation',
            'month_bffann_simple_return',
            'month_annualized_simple_return_benchmark_lower',
            'month_annualized_simple_return_benchmark_upper',
            'month_bffann_simple_return_below_benchmark_lower',
            'month_bffann_simple_return_benchmark_lower_deviation',
            'month_bffann_simple_return_benchmark_upper_deviation',
            'quarter_bffann_simple_return',
            'quarter_annualized_simple_return_benchmark_lower',
            'quarter_annualized_simple_return_benchmark_upper',
            'quarter_bffann_simple_return_below_benchmark_lower',
            'quarter_bffann_simple_return_benchmark_lower_deviation',
            'quarter_bffann_simple_return_benchmark_upper_deviation',
            'half_bffann_simple_return',
            'half_annualized_simple_return_benchmark_lower',
            'half_annualized_simple_return_benchmark_upper',
            'half_bffann_simple_return_below_benchmark_lower',
            'half_bffann_simple_return_benchmark_lower_deviation',
            'half_bffann_simple_return_benchmark_upper_deviation',
            'one_year_bffann_simple_return',
            'one_year_annualized_simple_return_benchmark_lower',
            'one_year_annualized_simple_return_benchmark_upper',
            'one_year_bffann_simple_return_below_benchmark_lower',
            'one_year_bffann_simple_return_benchmark_lower_deviation',
            'one_year_bffann_simple_return_benchmark_upper_deviation',
            'two_year_bffann_simple_return',
            'two_year_annualized_simple_return_benchmark_lower',
            'two_year_annualized_simple_return_benchmark_upper',
            'two_year_bffann_simple_return_below_benchmark_lower',
            'two_year_bffann_simple_return_benchmark_lower_deviation',
            'two_year_bffann_simple_return_benchmark_upper_deviation',
            'three_year_bffann_simple_return',
            'three_year_annualized_simple_return_benchmark_lower',
            'three_year_annualized_simple_return_benchmark_upper',
            'three_year_bffann_simple_return_below_benchmark_lower',
            'three_year_bffann_simple_return_benchmark_lower_dev',
            'three_year_bffann_simple_return_benchmark_upper_dev',
            'this_quarter_bffann_simple_return',
            'this_quarter_annualized_simple_return_benchmark_lower',
            'this_quarter_annualized_simple_return_benchmark_upper',
            'this_quarter_bffann_simple_return_below_benchmark_lower',
            'this_quarter_bffann_simple_return_benchmark_lower_dev',
            'this_quarter_bffann_simple_return_benchmark_upper_dev',
            'this_year_bffann_simple_return',
            'this_year_annualized_simple_return_benchmark_lower',
            'this_year_annualized_simple_return_benchmark_upper',
            'this_year_bffann_simple_return_below_benchmark_lower',
            'this_year_bffann_simple_return_benchmark_lower_deviation',
            'this_year_bffann_simple_return_benchmark_upper_deviation',
            'establishment_bffann_simple_return',
            'establishment_annualized_simple_return_benchmark_lower',
            'establishment_annualized_simple_return_benchmark_upper',
            'establishment_bffann_simple_return_below_benchmark_lower',
            'establishment_bffann_simple_return_benchmark_lower_dev',
            'establishment_bffann_simple_return_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveBeforeFixedFeeAnnualizedCompoundReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_bff_annualized_compound_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_before_fixed_fee_annualized_compound_return',
            'seven_day_annualized_compound_return_benchmark_lower',
            'seven_day_annualized_compound_return_benchmark_upper',
            'seven_day_bffann_compound_return_below_benchmark_lower',
            'seven_day_bffann_compound_return_benchmark_lower_dev',
            'seven_day_bffann_compound_return_benchmark_upper_dev',
            'month_bffann_compound_return',
            'month_annualized_compound_return_benchmark_lower',
            'month_annualized_compound_return_benchmark_upper',
            'month_bffann_compound_return_below_benchmark_lower',
            'month_bffann_compound_return_benchmark_lower_dev',
            'month_bffann_compound_return_benchmark_upper_dev',
            'quarter_bffann_compound_return',
            'quarter_annualized_compound_return_benchmark_lower',
            'quarter_annualized_compound_return_benchmark_upper',
            'quarter_bffann_compound_return_below_benchmark_lower',
            'quarter_bffann_compound_return_benchmark_lower_dev',
            'quarter_bffann_compound_return_benchmark_upper_dev',
            'half_bffann_compound_return',
            'half_annualized_compound_return_benchmark_lower',
            'half_annualized_compound_return_benchmark_upper',
            'half_bffann_compound_return_below_benchmark_lower',
            'half_bffann_compound_return_benchmark_lower_deviation',
            'half_bffann_compound_return_benchmark_upper_deviation',
            'one_year_bffann_compound_return',
            'one_year_annualized_compound_return_benchmark_lower',
            'one_year_annualized_compound_return_benchmark_upper',
            'one_year_bffann_compound_return_below_benchmark_lower',
            'one_year_bffann_compound_return_benchmark_lower_dev',
            'one_year_bffann_compound_return_benchmark_upper_dev',
            'two_year_bffann_compound_return',
            'two_year_annualized_compound_return_benchmark_lower',
            'two_year_annualized_compound_return_benchmark_upper',
            'two_year_bffann_compound_return_below_benchmark_lower',
            'two_year_bffann_compound_return_benchmark_lower_dev',
            'two_year_bffann_compound_return_benchmark_upper_dev',
            'three_year_bffann_compound_return',
            'three_year_annualized_compound_return_benchmark_lower',
            'three_year_annualized_compound_return_benchmark_upper',
            'three_year_bffann_compound_return_below_benchmark_lower',
            'three_year_bffann_compound_return_benchmark_lower_dev',
            'three_year_bffann_compound_return_benchmark_upper_dev',
            'this_quarter_bffann_compound_return',
            'this_quarter_annualized_compound_return_benchmark_lower',
            'this_quarter_annualized_compound_return_benchmark_upper',
            'this_quarter_bffann_compound_return_below_benchmark_lower',
            'this_quarter_bffann_compound_return_benchmark_lower_dev',
            'this_quarter_bffann_compound_return_benchmark_upper_dev',
            'this_year_bffann_compound_return',
            'this_year_annualized_compound_return_benchmark_lower',
            'this_year_annualized_compound_return_benchmark_upper',
            'this_year_bffann_compound_return_below_benchmark_lower',
            'this_year_bffann_compound_return_benchmark_lower_dev',
            'this_year_bffann_compound_return_benchmark_upper_dev',
            'establishment_bffann_compound_return',
            'establishment_annualized_compound_return_benchmark_lower',
            'establishment_annualized_compound_return_benchmark_upper',
            'establishment_bffann_compound_return_below_benchmark_lower',
            'establishment_bffann_compound_return_benchmark_lower_dev',
            'establishment_bffann_compound_return_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveExcessReturnSevenDayBasisData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_excess_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_ann_simple_risk_free_return',
            'seven_day_ann_simple_return',
            'seven_day_ann_simple_excess_return',
            'seven_day_ann_simple_return_benchmark_lower',
            'seven_day_ann_simple_return_benchmark_upper',
            'seven_day_ann_simple_excess_return_benchmark_lower',
            'seven_day_ann_simple_excess_return_benchmark_upper',
            'seven_day_ann_simple_return_market',
            'seven_day_ann_simple_excess_return_market']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveBetaSevenDayBasis1Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_beta_seven_day_basis1"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_beta',
            'seven_day_beta_benchmark_lower',
            'seven_day_beta_benchmark_upper',
            'seven_day_beta_below_benchmark_lower',
            'seven_day_beta_benchmark_lower_dev',
            'seven_day_beta_benchmark_upper_dev',
            'month_beta',
            'month_beta_benchmark_lower',
            'month_beta_benchmark_upper',
            'month_beta_below_benchmark_lower',
            'month_beta_benchmark_lower_dev',
            'month_beta_benchmark_upper_dev',
            'quarter_beta',
            'quarter_beta_benchmark_lower',
            'quarter_beta_benchmark_upper',
            'quarter_beta_below_benchmark_lower',
            'quarter_beta_benchmark_lower_dev',
            'quarter_beta_benchmark_upper_dev',
            'half_beta',
            'half_beta_benchmark_lower',
            'half_beta_benchmark_upper',
            'half_beta_below_benchmark_lower',
            'half_beta_benchmark_lower_dev',
            'half_beta_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveBetaSevenDayBasis2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_beta_seven_day_basis2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['one_year_beta',
            'one_year_beta_benchmark_lower',
            'one_year_beta_benchmark_upper',
            'one_year_beta_below_benchmark_lower',
            'one_year_beta_benchmark_lower_dev',
            'one_year_beta_benchmark_upper_dev',
            'two_year_beta',
            'two_year_beta_benchmark_lower',
            'two_year_beta_benchmark_upper',
            'two_year_beta_below_benchmark_lower',
            'two_year_beta_benchmark_lower_dev',
            'two_year_beta_benchmark_upper_dev',
            'three_year_beta',
            'three_year_beta_benchmark_lower',
            'three_year_beta_benchmark_upper',
            'three_year_beta_below_benchmark_lower',
            'three_year_beta_benchmark_lower_dev',
            'three_year_beta_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveBetaSevenDayBasis3Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_beta_seven_day_basis3"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['this_month_beta',
            'this_month_beta_benchmark_lower',
            'this_month_beta_benchmark_upper',
            'this_month_beta_below_benchmark_lower',
            'this_month_beta_benchmark_lower_dev',
            'this_month_beta_benchmark_upper_dev',
            'this_quarter_beta',
            'this_quarter_beta_benchmark_lower',
            'this_quarter_beta_benchmark_upper',
            'this_quarter_beta_below_benchmark_lower',
            'this_quarter_beta_benchmark_lower_dev',
            'this_quarter_beta_benchmark_upper_dev',
            'this_year_beta',
            'this_year_beta_benchmark_lower',
            'this_year_beta_benchmark_upper',
            'this_year_beta_below_benchmark_lower',
            'this_year_beta_benchmark_lower_dev',
            'this_year_beta_benchmark_upper_dev',
            'establishment_beta',
            'establishment_beta_benchmark_lower',
            'establishment_beta_benchmark_upper',
            'establishment_beta_below_benchmark_lower',
            'establishment_beta_benchmark_lower_dev',
            'establishment_beta_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveJensenSevenDayBasis1Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_jensen_seven_day_basis1"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_alpha',
            'seven_day_alpha_benchmark_lower',
            'seven_day_alpha_benchmark_upper',
            'seven_day_alpha_below_benchmark_lower',
            'seven_day_alpha_benchmark_lower_dev',
            'seven_day_alpha_benchmark_upper_dev',
            'month_alpha',
            'month_alpha_benchmark_lower',
            'month_alpha_benchmark_upper',
            'month_alpha_below_benchmark_lower',
            'month_alpha_benchmark_lower_dev',
            'month_alpha_benchmark_upper_dev',
            'quarter_alpha',
            'quarter_alpha_benchmark_lower',
            'quarter_alpha_benchmark_upper',
            'quarter_alpha_below_benchmark_lower',
            'quarter_alpha_benchmark_lower_dev',
            'quarter_alpha_benchmark_upper_dev',
            'half_alpha',
            'half_alpha_benchmark_lower',
            'half_alpha_benchmark_upper',
            'half_alpha_below_benchmark_lower',
            'half_alpha_benchmark_lower_dev',
            'half_alpha_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveJensenSevenDayBasis2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_jensen_seven_day_basis2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['one_year_alpha',
            'one_year_alpha_benchmark_lower',
            'one_year_alpha_benchmark_upper',
            'one_year_alpha_below_benchmark_lower',
            'one_year_alpha_benchmark_lower_dev',
            'one_year_alpha_benchmark_upper_dev',
            'two_year_alpha',
            'two_year_alpha_benchmark_lower',
            'two_year_alpha_benchmark_upper',
            'two_year_alpha_below_benchmark_lower',
            'two_year_alpha_benchmark_lower_dev',
            'two_year_alpha_benchmark_upper_dev',
            'three_year_alpha',
            'three_year_alpha_benchmark_lower',
            'three_year_alpha_benchmark_upper',
            'three_year_alpha_below_benchmark_lower',
            'three_year_alpha_benchmark_lower_dev',
            'three_year_alpha_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveJensenSevenDayBasis3Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_jensen_seven_day_basis3"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['this_month_alpha',
            'this_month_alpha_benchmark_lower',
            'this_month_alpha_benchmark_upper',
            'this_month_alpha_below_benchmark_lower',
            'this_month_alpha_benchmark_lower_dev',
            'this_month_alpha_benchmark_upper_dev',
            'this_quarter_alpha',
            'this_quarter_alpha_benchmark_lower',
            'this_quarter_alpha_benchmark_upper',
            'this_quarter_alpha_below_benchmark_lower',
            'this_quarter_alpha_benchmark_lower_dev',
            'this_quarter_alpha_benchmark_upper_dev',
            'this_year_alpha',
            'this_year_alpha_benchmark_lower',
            'this_year_alpha_benchmark_upper',
            'this_year_alpha_below_benchmark_lower',
            'this_year_alpha_benchmark_lower_dev',
            'this_year_alpha_benchmark_upper_dev',
            'establishment_alpha',
            'establishment_alpha_benchmark_lower',
            'establishment_alpha_benchmark_upper',
            'establishment_alpha_below_benchmark_lower',
            'establishment_alpha_benchmark_lower_dev',
            'establishment_alpha_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveTrackingErrorSevenDayBasis1Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_tracking_error_seven_day_basis1"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_tracking_error',
            'seven_day_tracking_error_benchmark_lower',
            'seven_day_tracking_error_benchmark_upper',
            'seven_day_tracking_error_below_benchmark_lower',
            'seven_day_tracking_error_benchmark_lower_dev',
            'seven_day_tracking_error_benchmark_upper_dev',
            'month_tracking_error',
            'month_tracking_error_benchmark_lower',
            'month_tracking_error_benchmark_upper',
            'month_tracking_error_below_benchmark_lower',
            'month_tracking_error_benchmark_lower_dev',
            'month_tracking_error_benchmark_upper_dev',
            'quarter_tracking_error',
            'quarter_tracking_error_benchmark_lower',
            'quarter_tracking_error_benchmark_upper',
            'quarter_tracking_error_below_benchmark_lower',
            'quarter_tracking_error_benchmark_lower_dev',
            'quarter_tracking_error_benchmark_upper_dev',
            'half_tracking_error',
            'half_tracking_error_benchmark_lower',
            'half_tracking_error_benchmark_upper',
            'half_tracking_error_below_benchmark_lower',
            'half_tracking_error_benchmark_lower_dev',
            'half_tracking_error_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveTrackingErrorSevenDayBasis2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_tracking_error_seven_day_basis2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['one_year_tracking_error',
            'one_year_tracking_error_benchmark_lower',
            'one_year_tracking_error_benchmark_upper',
            'one_year_tracking_error_below_benchmark_lower',
            'one_year_tracking_error_benchmark_lower_dev',
            'one_year_tracking_error_benchmark_upper_dev',
            'two_year_tracking_error',
            'two_year_tracking_error_benchmark_lower',
            'two_year_tracking_error_benchmark_upper',
            'two_year_tracking_error_below_benchmark_lower',
            'two_year_tracking_error_benchmark_lower_dev',
            'two_year_tracking_error_benchmark_upper_dev',
            'three_year_tracking_error',
            'three_year_tracking_error_benchmark_lower',
            'three_year_tracking_error_benchmark_upper',
            'three_year_tracking_error_below_benchmark_lower',
            'three_year_tracking_error_benchmark_lower_dev',
            'three_year_tracking_error_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveTrackingErrorSevenDayBasis3Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_tracking_error_seven_day_basis3"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['this_month_tracking_error',
            'this_month_tracking_error_benchmark_lower',
            'this_month_tracking_error_benchmark_upper',
            'this_month_tracking_error_below_benchmark_lower',
            'this_month_tracking_error_benchmark_lower_dev',
            'this_month_tracking_error_benchmark_upper_dev',
            'this_quarter_tracking_error',
            'this_quarter_tracking_error_benchmark_lower',
            'this_quarter_tracking_error_benchmark_upper',
            'this_quarter_tracking_error_below_benchmark_lower',
            'this_quarter_tracking_error_benchmark_lower_dev',
            'this_quarter_tracking_error_benchmark_upper_dev',
            'this_year_tracking_error',
            'this_year_tracking_error_benchmark_lower',
            'this_year_tracking_error_benchmark_upper',
            'this_year_tracking_error_below_benchmark_lower',
            'this_year_tracking_error_benchmark_lower_dev',
            'this_year_tracking_error_benchmark_upper_dev',
            'establishment_tracking_error',
            'establishment_tracking_error_benchmark_lower',
            'establishment_tracking_error_benchmark_upper',
            'establishment_tracking_error_below_benchmark_lower',
            'establishment_tracking_error_benchmark_lower_dev',
            'establishment_tracking_error_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveInformationRatioSevenDayBasis1Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_information_ratio_seven_day_basis1"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_info_ratio',
            'seven_day_info_ratio_benchmark_lower',
            'seven_day_info_ratio_benchmark_upper',
            'seven_day_info_ratio_below_benchmark_lower',
            'seven_day_info_ratio_benchmark_lower_dev',
            'seven_day_info_ratio_benchmark_upper_dev',
            'month_info_ratio',
            'month_info_ratio_benchmark_lower',
            'month_info_ratio_benchmark_upper',
            'month_info_ratio_below_benchmark_lower',
            'month_info_ratio_benchmark_lower_dev',
            'month_info_ratio_benchmark_upper_dev',
            'quarter_info_ratio',
            'quarter_info_ratio_benchmark_lower',
            'quarter_info_ratio_benchmark_upper',
            'quarter_info_ratio_below_benchmark_lower',
            'quarter_info_ratio_benchmark_lower_dev',
            'quarter_info_ratio_benchmark_upper_dev',
            'half_info_ratio',
            'half_info_ratio_benchmark_lower',
            'half_info_ratio_benchmark_upper',
            'half_info_ratio_below_benchmark_lower',
            'half_info_ratio_benchmark_lower_dev',
            'half_info_ratio_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveInformationRatioSevenDayBasis2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_information_ratio_seven_day_basis2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['one_year_info_ratio',
            'one_year_info_ratio_benchmark_lower',
            'one_year_info_ratio_benchmark_upper',
            'one_year_info_ratio_below_benchmark_lower',
            'one_year_info_ratio_benchmark_lower_dev',
            'one_year_info_ratio_benchmark_upper_dev',
            'two_year_info_ratio',
            'two_year_info_ratio_benchmark_lower',
            'two_year_info_ratio_benchmark_upper',
            'two_year_info_ratio_below_benchmark_lower',
            'two_year_info_ratio_benchmark_lower_dev',
            'two_year_info_ratio_benchmark_upper_dev',
            'three_year_info_ratio',
            'three_year_info_ratio_benchmark_lower',
            'three_year_info_ratio_benchmark_upper',
            'three_year_info_ratio_below_benchmark_lower',
            'three_year_info_ratio_benchmark_lower_dev',
            'three_year_info_ratio_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveInformationRatioSevenDayBasis3Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_information_ratio_seven_day_basis3"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['this_month_info_ratio',
            'this_month_info_ratio_benchmark_lower',
            'this_month_info_ratio_benchmark_upper',
            'this_month_info_ratio_below_benchmark_lower',
            'this_month_info_ratio_benchmark_lower_dev',
            'this_month_info_ratio_benchmark_upper_dev',
            'this_quarter_info_ratio',
            'this_quarter_info_ratio_benchmark_lower',
            'this_quarter_info_ratio_benchmark_upper',
            'this_quarter_info_ratio_below_benchmark_lower',
            'this_quarter_info_ratio_benchmark_lower_dev',
            'this_quarter_info_ratio_benchmark_upper_dev',
            'this_year_info_ratio',
            'this_year_info_ratio_benchmark_lower',
            'this_year_info_ratio_benchmark_upper',
            'this_year_info_ratio_below_benchmark_lower',
            'this_year_info_ratio_benchmark_lower_dev',
            'this_year_info_ratio_benchmark_upper_dev',
            'establishment_info_ratio',
            'establishment_info_ratio_benchmark_lower',
            'establishment_info_ratio_benchmark_upper',
            'establishment_info_ratio_below_benchmark_lower',
            'establishment_info_ratio_benchmark_lower_dev',
            'establishment_info_ratio_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveSevenDaySupplementData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_seven_day_supplement"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_volatility',
            'seven_day_volatility_benchmark_lower',
            'seven_day_volatility_benchmark_upper',
            'seven_day_volatility_below_benchmark_lower',
            'seven_day_volatility_benchmark_lower_dev',
            'seven_day_volatility_benchmark_upper_dev',
            'seven_day_down_vol',
            'seven_day_down_vol_benchmark_lower',
            'seven_day_down_vol_benchmark_upper',
            'seven_day_down_vol_below_benchmark_lower',
            'seven_day_down_vol_benchmark_lower_dev',
            'seven_day_down_vol_benchmark_upper_dev',
            'seven_day_sharpe',
            'seven_day_sharpe_benchmark_lower',
            'seven_day_sharpe_benchmark_upper',
            'seven_day_sharpe_below_benchmark_lower',
            'seven_day_sharpe_benchmark_lower_dev',
            'seven_day_sharpe_benchmark_upper_dev',
            'seven_day_sortino',
            'seven_day_sortino_benchmark_lower',
            'seven_day_sortino_benchmark_upper',
            'seven_day_sortino_below_benchmark_lower',
            'seven_day_sortino_benchmark_lower_dev',
            'seven_day_sortino_benchmark_upper_dev',
            'seven_day_calmar',
            'seven_day_calmar_benchmark_lower',
            'seven_day_calmar_benchmark_upper',
            'seven_day_calmar_below_benchmark_lower',
            'seven_day_calmar_benchmark_lower_dev',
            'seven_day_calmar_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveThisMonthSupplementReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_this_month_supplement_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['this_month_accumulated_return',
            'this_month_accumulated_return_benchmark_lower',
            'this_month_accumulated_return_benchmark_upper',
            'this_month_accumulated_return_below_benchmark_lower',
            'this_month_accumulated_return_benchmark_lower_dev',
            'this_month_accumulated_return_benchmark_upper_dev',
            'this_month_ann_simple_return',
            'this_month_ann_simple_return_benchmark_lower',
            'this_month_ann_simple_return_benchmark_upper',
            'this_month_ann_simple_return_below_benchmark_lower',
            'this_month_ann_simple_return_benchmark_lower_dev',
            'this_month_ann_simple_return_benchmark_upper_dev',
            'this_month_ann_compound_return',
            'this_month_ann_compound_return_benchmark_lower',
            'this_month_ann_compound_return_benchmark_upper',
            'this_month_ann_compound_return_below_benchmark_lower',
            'this_month_ann_compound_return_benchmark_lower_dev',
            'this_month_ann_compound_return_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveThisMonthSupplementBeforeFixedFeeReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_this_month_supplement_before_fixed_fee_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['this_month_bffacc_return',
            'this_month_accumulated_return_benchmark_lower',
            'this_month_accumulated_return_benchmark_upper',
            'this_month_accumulated_return_below_benchmark_lower',
            'this_month_accumulated_return_benchmark_lower_dev',
            'this_month_accumulated_return_benchmark_upper_dev',
            'this_month_bffann_simple_return',
            'this_month_ann_simple_return_benchmark_lower',
            'this_month_ann_simple_return_benchmark_upper',
            'this_month_ann_simple_return_below_benchmark_lower',
            'this_month_ann_simple_return_benchmark_lower_dev',
            'this_month_ann_simple_return_benchmark_upper_dev',
            'this_month_bffann_compound_return',
            'this_month_ann_compound_return_benchmark_lower',
            'this_month_ann_compound_return_benchmark_upper',
            'this_month_ann_compound_return_below_benchmark_lower',
            'this_month_ann_compound_return_benchmark_lower_dev',
            'this_month_ann_compound_return_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveThisMonthSupplementRiskData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_this_month_supplement_risk"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['this_month_max_drawdown',
            'this_month_max_drawdown_benchmark_lower',
            'this_month_max_drawdown_benchmark_upper',
            'this_month_max_drawdown_below_benchmark_lower',
            'this_month_max_drawdown_benchmark_lower_dev',
            'this_month_max_drawdown_benchmark_upper_dev',
            'this_month_volatility',
            'this_month_volatility_benchmark_lower',
            'this_month_volatility_benchmark_upper',
            'this_month_volatility_below_benchmark_lower',
            'this_month_volatility_benchmark_lower_dev',
            'this_month_volatility_benchmark_upper_dev',
            'this_month_down_vol',
            'this_month_down_vol_benchmark_lower',
            'this_month_down_vol_benchmark_upper',
            'this_month_down_vol_below_benchmark_lower',
            'this_month_down_vol_benchmark_lower_dev',
            'this_month_down_vol_benchmark_upper_dev',
            'this_month_skewness',
            'this_month_skewness_benchmark_lower',
            'this_month_skewness_benchmark_upper',
            'this_month_skewness_below_benchmark_lower',
            'this_month_skewness_benchmark_lower_dev',
            'this_month_skewness_benchmark_upper_dev',
            'this_month_kurtosis',
            'this_month_kurtosis_benchmark_lower',
            'this_month_kurtosis_benchmark_upper',
            'this_month_kurtosis_below_benchmark_lower',
            'this_month_kurtosis_benchmark_lower_dev',
            'this_month_kurtosis_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveThisMonthSupplementRiskAdjustReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_this_month_supplement_risk_adjust_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['this_month_sharpe',
            'this_month_sharpe_benchmark_lower',
            'this_month_sharpe_benchmark_upper',
            'this_month_sharpe_below_benchmark_lower',
            'this_month_sharpe_benchmark_lower_dev',
            'this_month_sharpe_benchmark_upper_dev',
            'this_month_sortino',
            'this_month_sortino_benchmark_lower',
            'this_month_sortino_benchmark_upper',
            'this_month_sortino_below_benchmark_lower',
            'this_month_sortino_benchmark_lower_dev',
            'this_month_sortino_benchmark_upper_dev',
            'this_month_calmar',
            'this_month_calmar_benchmark_lower',
            'this_month_calmar_benchmark_upper',
            'this_month_calmar_below_benchmark_lower',
            'this_month_calmar_benchmark_lower_dev',
            'this_month_calmar_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveXinyinCustomiseIndexData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_xingyin_customize_index"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['nine_month_accumulated_return',
            'nine_month_annualized_simple_return',
            'nine_month_annualized_compound_return',
            'seven_day_max_drawdown',
            'nine_month_max_drawdown',
            'seven_day_volatility',
            'seven_day_downward_volatility',
            'nine_month_volatility',
            'nine_month_downward_volatility',
            'this_month_accumulated_return',
            'this_month_annualized_simple_return',
            'this_month_annualized_compound_return']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveOpenPeriodReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_open_period_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['period_start_date',
            'period_end_date',
            'period_accumulated_return',
            'period_accumulated_return_benchmark_lower',
            'period_accumulated_return_benchmark_upper',
            'period_accumulated_return_benchmark_middle',
            'period_accumulated_return_below_benchmark_lower',
            'period_accumulated_return_below_benchmark_upper',
            'period_accumulated_return_below_benchmark_middle',
            'period_accumulated_return_benchmark_lower_dev',
            'period_accumulated_return_benchmark_upper_dev',
            'period_accumulated_return_benchmark_middle_dev',
            'period_ann_simple_return',
            'period_ann_simple_return_benchmark_lower',
            'period_ann_simple_return_benchmark_upper',
            'period_ann_simple_return_benchmark_middle',
            'period_ann_simple_return_below_benchmark_lower',
            'period_ann_simple_return_below_benchmark_upper',
            'period_ann_simple_return_below_benchmark_middle',
            'period_ann_simple_return_benchmark_lower_dev',
            'period_ann_simple_return_benchmark_upper_dev',
            'period_ann_simple_return_benchmark_middle_dev',
            'period_ann_compound_return',
            'period_ann_compound_return_benchmark_lower',
            'period_ann_compound_return_benchmark_upper',
            'period_ann_compound_return_benchmark_middle',
            'period_ann_compound_return_below_benchmark_lower',
            'period_ann_compound_return_below_benchmark_upper',
            'period_ann_compound_return_below_benchmark_middle',
            'period_ann_compound_return_benchmark_lower_dev',
            'period_ann_compound_return_benchmark_upper_dev',
            'period_ann_compound_return_benchmark_middle_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveOpenPeriodBeforeFixedFeeReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_open_period_before_fixed_fee_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['period_start_date',
            'period_end_date',
            'period_bffacc_return',
            'period_accumulated_return_benchmark_lower',
            'period_accumulated_return_benchmark_upper',
            'period_accumulated_return_benchmark_middle',
            'period_bffacc_return_below_benchmark_lower',
            'period_bffacc_return_below_benchmark_upper',
            'period_bffacc_return_below_benchmark_middle',
            'period_bffacc_return_benchmark_lower_dev',
            'period_bffacc_return_benchmark_upper_dev',
            'period_bffacc_return_benchmark_middle_dev',
            'period_bffann_simple_return',
            'period_ann_simple_return_benchmark_lower',
            'period_ann_simple_return_benchmark_upper',
            'period_ann_simple_return_benchmark_middle',
            'period_bffann_simple_return_below_benchmark_lower',
            'period_bffann_simple_return_below_benchmark_upper',
            'period_bffann_simple_return_below_benchmark_middle',
            'period_bffann_simple_return_benchmark_lower_dev',
            'period_bffann_simple_return_benchmark_upper_dev',
            'period_bffann_simple_return_benchmark_middle_dev',
            'period_bffann_compound_return',
            'period_ann_compound_return_benchmark_lower',
            'period_ann_compound_return_benchmark_upper',
            'period_ann_compound_return_benchmark_middle',
            'period_bffann_compound_return_below_benchmark_lower',
            'period_bffann_compound_return_below_benchmark_upper',
            'period_bffann_compound_return_below_benchmark_middle',
            'period_bffann_compound_return_benchmark_lower_dev',
            'period_bffann_compound_return_benchmark_upper_dev',
            'period_bffann_compound_return_benchmark_middle_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveOpenPeriodRiskData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_open_period_risk"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['period_start_date',
            'period_end_date',
            'period_max_drawdown',
            'period_max_drawdown_benchmark_lower',
            'period_max_drawdown_benchmark_upper',
            'period_max_drawdown_benchmark_middle',
            'period_max_drawdown_below_benchmark_lower',
            'period_max_drawdown_below_benchmark_upper',
            'period_max_drawdown_below_benchmark_middle',
            'period_max_drawdown_benchmark_lower_dev',
            'period_max_drawdown_benchmark_upper_dev',
            'period_max_drawdown_benchmark_middle_dev',
            'period_volatility_seven_day_basis',
            'period_volatility_benchmark_lower_seven_day_basis',
            'period_volatility_benchmark_upper_seven_day_basis',
            'period_volatility_benchmark_middle_seven_day_basis',
            'period_volatility_below_benchmark_lower_seven_day_basis',
            'period_volatility_below_benchmark_upper_seven_day_basis',
            'period_volatility_below_benchmark_middle_seven_day_basis',
            'period_volatility_benchmark_lower_dev_seven_day_basis',
            'period_volatility_benchmark_upper_dev_seven_day_basis',
            'period_volatility_benchmark_middle_dev_seven_day_basis',
            'period_down_vol_seven_day_basis',
            'period_down_vol_benchmark_lower_seven_day_basis',
            'period_down_vol_benchmark_upper_seven_day_basis',
            'period_down_vol_benchmark_middle_seven_day_basis',
            'period_down_vol_below_benchmark_lower_seven_day_basis',
            'period_down_vol_below_benchmark_upper_seven_day_basis',
            'period_down_vol_below_benchmark_middle_seven_day_basis',
            'period_down_vol_benchmark_lower_dev_seven_day_basis',
            'period_down_vol_benchmark_upper_dev_seven_day_basis',
            'period_down_vol_benchmark_middle_dev_seven_day_basis',
            'period_skewness_seven_day_basis',
            'period_skewness_benchmark_lower_seven_day_basis',
            'period_skewness_benchmark_upper_seven_day_basis',
            'period_skewness_benchmark_middle_seven_day_basis',
            'period_skewness_below_benchmark_lower_seven_day_basis',
            'period_skewness_below_benchmark_upper_seven_day_basis',
            'period_skewness_below_benchmark_middle_seven_day_basis',
            'period_skewness_benchmark_lower_dev_seven_day_basis',
            'period_skewness_benchmark_upper_dev_seven_day_basis',
            'period_skewness_benchmark_middle_dev_seven_day_basis',
            'period_kurtosis_seven_day_basis',
            'period_kurtosis_benchmark_lower_seven_day_basis',
            'period_kurtosis_benchmark_upper_seven_day_basis',
            'period_kurtosis_benchmark_middle_seven_day_basis',
            'period_kurtosis_below_benchmark_lower_seven_day_basis',
            'period_kurtosis_below_benchmark_upper_seven_day_basis',
            'period_kurtosis_below_benchmark_middle_seven_day_basis',
            'period_kurtosis_benchmark_lower_dev_seven_day_basis',
            'period_kurtosis_benchmark_upper_dev_seven_day_basis',
            'period_kurtosis_benchmark_middle_dev_seven_day_basis']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveOpenPeriodRiskAdjustReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_open_period_risk_adjust_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['period_start_date',
            'period_end_date',
            'period_sharpe_seven_day_basis',
            'period_sharpe_benchmark_lower_seven_day_basis',
            'period_sharpe_benchmark_upper_seven_day_basis',
            'period_sharpe_seven_day_basis_below_benchmark_lower',
            'period_sharpe_seven_day_basis_benchmark_lower_dev',
            'period_sharpe_seven_day_basis_benchmark_upper_dev',
            'period_sortino_seven_day_basis',
            'period_sortino_benchmark_lower_seven_day_basis',
            'period_sortino_benchmark_upper_seven_day_basis',
            'period_sortino_seven_day_basis_below_benchmark_lower',
            'period_sortino_seven_day_basis_benchmark_lower_dev',
            'period_sortino_seven_day_basis_benchmark_upper_dev',
            'period_calmar_seven_day_basis',
            'period_calmar_benchmark_lower_seven_day_basis',
            'period_calmar_benchmark_upper_seven_day_basis',
            'period_calmar_seven_day_basis_below_benchmark_lower',
            'period_calmar_seven_day_basis_benchmark_lower_dev',
            'period_calmar_seven_day_basis_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveOpenPeriodInformationRatioData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_open_period_information_ratio"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['period_start_date',
            'period_end_date',
            'period_beta_seven_day_basis',
            'period_beta_benchmark_lower_seven_day_basis',
            'period_beta_benchmark_upper_seven_day_basis',
            'period_beta_seven_day_basis_below_benchmark_lower',
            'period_beta_seven_day_basis_benchmark_lower_dev',
            'period_beta_seven_day_basis_benchmark_upper_dev',
            'period_alpha_seven_day_basis',
            'period_alpha_benchmark_lower_seven_day_basis',
            'period_alpha_benchmark_upper_seven_day_basis',
            'period_alpha_seven_day_basis_below_benchmark_lower',
            'period_alpha_seven_day_basis_benchmark_lower_dev',
            'period_alpha_seven_day_basis_benchmark_upper_dev',
            'period_tracking_error_seven_day_basis',
            'period_tracking_error_benchmark_lower_seven_day_basis',
            'period_tracking_error_benchmark_upper_seven_day_basis',
            'period_tracking_error_seven_day_basis_below_benchmark_lower',
            'period_tracking_error_seven_day_basis_benchmark_lower_dev',
            'period_tracking_error_seven_day_basis_benchmark_upper_dev',
            'period_info_ratio_seven_day_basis',
            'period_info_ratio_benchmark_lower_seven_day_basis',
            'period_info_ratio_benchmark_upper_seven_day_basis',
            'period_info_ratio_seven_day_basis_below_benchmark_lower',
            'period_info_ratio_seven_day_basis_benchmark_lower_dev',
            'period_info_ratio_seven_day_basis_benchmark_upper_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveAccumulatedReturn2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_accumulated_return2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_accumulated_return_benchmark_middle',
            'seven_day_accumulated_return_below_benchmark_upper',
            'seven_day_accumulated_return_below_benchmark_middle',
            'seven_day_accumulated_return_benchmark_middle_dev',
            'month_accumulated_return_benchmark_middle',
            'month_accumulated_return_below_benchmark_upper',
            'month_accumulated_return_below_benchmark_middle',
            'month_accumulated_return_benchmark_middle_dev',
            'quarter_accumulated_return_benchmark_middle',
            'quarter_accumulated_return_below_benchmark_upper',
            'quarter_accumulated_return_below_benchmark_middle',
            'quarter_accumulated_return_benchmark_middle_dev',
            'half_accumulated_return_benchmark_middle',
            'half_accumulated_return_below_benchmark_upper',
            'half_accumulated_return_below_benchmark_middle',
            'half_accumulated_return_benchmark_middle_dev',
            'one_year_accumulated_return_benchmark_middle',
            'one_year_accumulated_return_below_benchmark_upper',
            'one_year_accumulated_return_below_benchmark_middle',
            'one_year_accumulated_return_benchmark_middle_dev',
            'two_year_accumulated_return_benchmark_middle',
            'two_year_accumulated_return_below_benchmark_upper',
            'two_year_accumulated_return_below_benchmark_middle',
            'two_year_accumulated_return_benchmark_middle_dev',
            'three_year_accumulated_return_benchmark_middle',
            'three_year_accumulated_return_below_benchmark_upper',
            'three_year_accumulated_return_below_benchmark_middle',
            'three_year_accumulated_return_benchmark_middle_dev',
            'this_month_accumulated_return_benchmark_middle',
            'this_month_accumulated_return_below_benchmark_upper',
            'this_month_accumulated_return_below_benchmark_middle',
            'this_month_accumulated_return_benchmark_middle_dev',
            'this_quarter_accumulated_return_benchmark_middle',
            'this_quarter_accumulated_return_below_benchmark_upper',
            'this_quarter_accumulated_return_below_benchmark_middle',
            'this_quarter_accumulated_return_benchmark_middle_dev',
            'this_year_accumulated_return_benchmark_middle',
            'this_year_accumulated_return_below_benchmark_upper',
            'this_year_accumulated_return_below_benchmark_middle',
            'this_year_accumulated_return_benchmark_middle_dev',
            'establishment_accumulated_return_benchmark_middle',
            'establishment_accumulated_return_below_benchmark_upper',
            'establishment_accumulated_return_below_benchmark_middle',
            'establishment_accumulated_return_benchmark_middle_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveAnnualizedSimpleReturn2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_annualized_simple_return2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_ann_simple_return_benchmark_middle',
            'seven_day_ann_simple_return_below_benchmark_upper',
            'seven_day_ann_simple_return_below_benchmark_middle',
            'seven_day_ann_simple_return_benchmark_middle_dev',
            'month_ann_simple_return_benchmark_middle',
            'month_ann_simple_return_below_benchmark_upper',
            'month_ann_simple_return_below_benchmark_middle',
            'month_ann_simple_return_benchmark_middle_dev',
            'quarter_ann_simple_return_benchmark_middle',
            'quarter_ann_simple_return_below_benchmark_upper',
            'quarter_ann_simple_return_below_benchmark_middle',
            'quarter_ann_simple_return_benchmark_middle_dev',
            'half_ann_simple_return_benchmark_middle',
            'half_ann_simple_return_below_benchmark_upper',
            'half_ann_simple_return_below_benchmark_middle',
            'half_ann_simple_return_benchmark_middle_dev',
            'one_year_ann_simple_return_benchmark_middle',
            'one_year_ann_simple_return_below_benchmark_upper',
            'one_year_ann_simple_return_below_benchmark_middle',
            'one_year_ann_simple_return_benchmark_middle_dev',
            'two_year_ann_simple_return_benchmark_middle',
            'two_year_ann_simple_return_below_benchmark_upper',
            'two_year_ann_simple_return_below_benchmark_middle',
            'two_year_ann_simple_return_benchmark_middle_dev',
            'three_year_ann_simple_return_benchmark_middle',
            'three_year_ann_simple_return_below_benchmark_upper',
            'three_year_ann_simple_return_below_benchmark_middle',
            'three_year_ann_simple_return_benchmark_middle_dev',
            'this_month_ann_simple_return_benchmark_middle',
            'this_month_ann_simple_return_below_benchmark_upper',
            'this_month_ann_simple_return_below_benchmark_middle',
            'this_month_ann_simple_return_benchmark_middle_dev',
            'this_quarter_ann_simple_return_benchmark_middle',
            'this_quarter_ann_simple_return_below_benchmark_upper',
            'this_quarter_ann_simple_return_below_benchmark_middle',
            'this_quarter_ann_simple_return_benchmark_middle_dev',
            'this_year_ann_simple_return_benchmark_middle',
            'this_year_ann_simple_return_below_benchmark_upper',
            'this_year_ann_simple_return_below_benchmark_middle',
            'this_year_ann_simple_return_benchmark_middle_dev',
            'establishment_ann_simple_return_benchmark_middle',
            'establishment_ann_simple_return_below_benchmark_upper',
            'establishment_ann_simple_return_below_benchmark_middle',
            'establishment_ann_simple_return_benchmark_middle_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveAnnualizedCompoundReturn2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_annualized_compound_return2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_ann_compound_return_benchmark_middle',
            'seven_day_ann_compound_return_below_benchmark_upper',
            'seven_day_ann_compound_return_below_benchmark_middle',
            'seven_day_ann_compound_return_benchmark_middle_dev',
            'month_ann_compound_return_benchmark_middle',
            'month_ann_compound_return_below_benchmark_upper',
            'month_ann_compound_return_below_benchmark_middle',
            'month_ann_compound_return_benchmark_middle_dev',
            'quarter_ann_compound_return_benchmark_middle',
            'quarter_ann_compound_return_below_benchmark_upper',
            'quarter_ann_compound_return_below_benchmark_middle',
            'quarter_ann_compound_return_benchmark_middle_dev',
            'half_ann_compound_return_benchmark_middle',
            'half_ann_compound_return_below_benchmark_upper',
            'half_ann_compound_return_below_benchmark_middle',
            'half_ann_compound_return_benchmark_middle_dev',
            'one_year_ann_compound_return_benchmark_middle',
            'one_year_ann_compound_return_below_benchmark_upper',
            'one_year_ann_compound_return_below_benchmark_middle',
            'one_year_ann_compound_return_benchmark_middle_dev',
            'two_year_ann_compound_return_benchmark_middle',
            'two_year_ann_compound_return_below_benchmark_upper',
            'two_year_ann_compound_return_below_benchmark_middle',
            'two_year_ann_compound_return_benchmark_middle_dev',
            'three_year_ann_compound_return_benchmark_middle',
            'three_year_ann_compound_return_below_benchmark_upper',
            'three_year_ann_compound_return_below_benchmark_middle',
            'three_year_ann_compound_return_benchmark_middle_dev',
            'this_month_ann_compound_return_benchmark_middle',
            'this_month_ann_compound_return_below_benchmark_upper',
            'this_month_ann_compound_return_below_benchmark_middle',
            'this_month_ann_compound_return_benchmark_middle_dev',
            'this_quarter_ann_compound_return_benchmark_middle',
            'this_quarter_ann_compound_return_below_benchmark_upper',
            'this_quarter_ann_compound_return_below_benchmark_middle',
            'this_quarter_ann_compound_return_benchmark_middle_dev',
            'this_year_ann_compound_return_benchmark_middle',
            'this_year_ann_compound_return_below_benchmark_upper',
            'this_year_ann_compound_return_below_benchmark_middle',
            'this_year_ann_compound_return_benchmark_middle_dev',
            'establishment_ann_compound_return_benchmark_middle',
            'establishment_ann_compound_return_below_benchmark_upper',
            'establishment_ann_compound_return_below_benchmark_middle',
            'establishment_ann_compound_return_benchmark_middle_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveBeforeFixedFeeAccumulatedReturn2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_bff_accumulated_return2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_accumulated_return_benchmark_middle',
            'seven_day_bffacc_return_below_benchmark_upper',
            'seven_day_bffacc_return_below_benchmark_middle',
            'seven_day_bffacc_return_benchmark_middle_dev',
            'month_accumulated_return_benchmark_middle',
            'month_bffacc_return_below_benchmark_upper',
            'month_bffacc_return_below_benchmark_middle',
            'month_bffacc_return_benchmark_middle_dev',
            'quarter_accumulated_return_benchmark_middle',
            'quarter_bffacc_return_below_benchmark_upper',
            'quarter_bffacc_return_below_benchmark_middle',
            'quarter_bffacc_return_benchmark_middle_dev',
            'half_accumulated_return_benchmark_middle',
            'half_bffacc_return_below_benchmark_upper',
            'half_bffacc_return_below_benchmark_middle',
            'half_bffacc_return_benchmark_middle_dev',
            'one_year_accumulated_return_benchmark_middle',
            'one_year_bffacc_return_below_benchmark_upper',
            'one_year_bffacc_return_below_benchmark_middle',
            'one_year_bffacc_return_benchmark_middle_dev',
            'two_year_accumulated_return_benchmark_middle',
            'two_year_bffacc_return_below_benchmark_upper',
            'two_year_bffacc_return_below_benchmark_middle',
            'two_year_bffacc_return_benchmark_middle_dev',
            'three_year_accumulated_return_benchmark_middle',
            'three_year_bffacc_return_below_benchmark_upper',
            'three_year_bffacc_return_below_benchmark_middle',
            'three_year_bffacc_return_benchmark_middle_dev',
            'this_month_accumulated_return_benchmark_middle',
            'this_month_bffacc_return_below_benchmark_upper',
            'this_month_bffacc_return_below_benchmark_middle',
            'this_month_bffacc_return_benchmark_middle_dev',
            'this_quarter_accumulated_return_benchmark_middle',
            'this_quarter_bffacc_return_below_benchmark_upper',
            'this_quarter_bffacc_return_below_benchmark_middle',
            'this_quarter_bffacc_return_benchmark_middle_dev',
            'this_year_accumulated_return_benchmark_middle',
            'this_year_bffacc_return_below_benchmark_upper',
            'this_year_bffacc_return_below_benchmark_middle',
            'this_year_bffacc_return_benchmark_middle_dev',
            'establishment_accumulated_return_benchmark_middle',
            'establishment_bffacc_return_below_benchmark_upper',
            'establishment_bffacc_return_below_benchmark_middle',
            'establishment_bffacc_return_benchmark_middle_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveBeforeFixedFeeAnnualizedSimpleReturn2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_bff_annualized_simple_return2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_ann_simple_return_benchmark_middle',
            'seven_day_bffann_simple_return_below_benchmark_upper',
            'seven_day_bffann_simple_return_below_benchmark_middle',
            'seven_day_bffann_simple_return_benchmark_middle_dev',
            'month_ann_simple_return_benchmark_middle',
            'month_bffann_simple_return_below_benchmark_upper',
            'month_bffann_simple_return_below_benchmark_middle',
            'month_bffann_simple_return_benchmark_middle_dev',
            'quarter_ann_simple_return_benchmark_middle',
            'quarter_bffann_simple_return_below_benchmark_upper',
            'quarter_bffann_simple_return_below_benchmark_middle',
            'quarter_bffann_simple_return_benchmark_middle_dev',
            'half_ann_simple_return_benchmark_middle',
            'half_bffann_simple_return_below_benchmark_upper',
            'half_bffann_simple_return_below_benchmark_middle',
            'half_bffann_simple_return_benchmark_middle_dev',
            'one_year_ann_simple_return_benchmark_middle',
            'one_year_bffann_simple_return_below_benchmark_upper',
            'one_year_bffann_simple_return_below_benchmark_middle',
            'one_year_bffann_simple_return_benchmark_middle_dev',
            'two_year_ann_simple_return_benchmark_middle',
            'two_year_bffann_simple_return_below_benchmark_upper',
            'two_year_bffann_simple_return_below_benchmark_middle',
            'two_year_bffann_simple_return_benchmark_middle_dev',
            'three_year_ann_simple_return_benchmark_middle',
            'three_year_bffann_simple_return_below_benchmark_upper',
            'three_year_bffann_simple_return_below_benchmark_middle',
            'three_year_bffann_simple_return_benchmark_middle_dev',
            'this_month_ann_simple_return_benchmark_middle',
            'this_month_bffann_simple_return_below_benchmark_upper',
            'this_month_bffann_simple_return_below_benchmark_middle',
            'this_month_bffann_simple_return_benchmark_middle_dev',
            'this_quarter_ann_simple_return_benchmark_middle',
            'this_quarter_bffann_simple_return_below_benchmark_upper',
            'this_quarter_bffann_simple_return_below_benchmark_middle',
            'this_quarter_bffann_simple_return_benchmark_middle_dev',
            'this_year_ann_simple_return_benchmark_middle',
            'this_year_bffann_simple_return_below_benchmark_upper',
            'this_year_bffann_simple_return_below_benchmark_middle',
            'this_year_bffann_simple_return_benchmark_middle_dev',
            'establishment_ann_simple_return_benchmark_middle',
            'establishment_bffann_simple_return_below_benchmark_upper',
            'establishment_bffann_simple_return_below_benchmark_middle',
            'establishment_bffann_simple_return_benchmark_middle_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveBeforeFixedFeeAnnualizedCompoundReturn2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_bff_annualized_compound_return2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_ann_compound_return_benchmark_middle',
            'seven_day_bffann_compound_return_below_benchmark_upper',
            'seven_day_bffann_compound_return_below_benchmark_middle',
            'seven_day_bffann_compound_return_benchmark_middle_dev',
            'month_ann_compound_return_benchmark_middle',
            'month_bffann_compound_return_below_benchmark_upper',
            'month_bffann_compound_return_below_benchmark_middle',
            'month_bffann_compound_return_benchmark_middle_dev',
            'quarter_ann_compound_return_benchmark_middle',
            'quarter_bffann_compound_return_below_benchmark_upper',
            'quarter_bffann_compound_return_below_benchmark_middle',
            'quarter_bffann_compound_return_benchmark_middle_dev',
            'half_ann_compound_return_benchmark_middle',
            'half_bffann_compound_return_below_benchmark_upper',
            'half_bffann_compound_return_below_benchmark_middle',
            'half_bffann_compound_return_benchmark_middle_dev',
            'one_year_ann_compound_return_benchmark_middle',
            'one_year_bffann_compound_return_below_benchmark_upper',
            'one_year_bffann_compound_return_below_benchmark_middle',
            'one_year_bffann_compound_return_benchmark_middle_dev',
            'two_year_ann_compound_return_benchmark_middle',
            'two_year_bffann_compound_return_below_benchmark_upper',
            'two_year_bffann_compound_return_below_benchmark_middle',
            'two_year_bffann_compound_return_benchmark_middle_dev',
            'three_year_ann_compound_return_benchmark_middle',
            'three_year_bffann_compound_return_below_benchmark_upper',
            'three_year_bffann_compound_return_below_benchmark_middle',
            'three_year_bffann_compound_return_benchmark_middle_dev',
            'this_month_ann_compound_return_benchmark_middle',
            'this_month_bffann_compound_return_below_benchmark_upper',
            'this_month_bffann_compound_return_below_benchmark_middle',
            'this_month_bffann_compound_return_benchmark_middle_dev',
            'this_quarter_ann_compound_return_benchmark_middle',
            'this_quarter_bffann_compound_return_below_benchmark_upper',
            'this_quarter_bffann_compound_return_below_benchmark_middle',
            'this_quarter_bffann_compound_return_benchmark_middle_dev',
            'this_year_ann_compound_return_benchmark_middle',
            'this_year_bffann_compound_return_below_benchmark_upper',
            'this_year_bffann_compound_return_below_benchmark_middle',
            'this_year_bffann_compound_return_benchmark_middle_dev',
            'establishment_ann_compound_return_benchmark_middle',
            'establishment_bffann_compound_return_below_benchmark_upper',
            'establishment_bffann_compound_return_below_benchmark_middle',
            'establishment_bffann_compound_return_benchmark_middle_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SavePositiveReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_positive_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['daily_return_positive',
            'seven_day_return_positive',
            'month_return_positive',
            'quarter_return_positive',
            'half_return_positive',
            'one_year_return_positive',
            'two_year_return_positive',
            'three_year_return_positive',
            'this_month_return_positive',
            'this_quarter_return_positive',
            'this_year_return_positive',
            'establishment_return_positive']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SavePositiveReturnBenchmarkData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_positive_return_benchmark"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['daily_return_benchmark_lower_positive',
            'daily_return_benchmark_upper_positive',
            'daily_return_benchmark_middle_positive',
            'seven_day_return_benchmark_lower_positive',
            'seven_day_return_benchmark_upper_positive',
            'seven_day_return_benchmark_middle_positive',
            'month_return_benchmark_lower_positive',
            'month_return_benchmark_upper_positive',
            'month_return_benchmark_middle_positive',
            'quarter_return_benchmark_lower_positive',
            'quarter_return_benchmark_upper_positive',
            'quarter_return_benchmark_middle_positive',
            'half_return_benchmark_lower_positive',
            'half_return_benchmark_upper_positive',
            'half_return_benchmark_middle_positive',
            'one_year_return_benchmark_lower_positive',
            'one_year_return_benchmark_upper_positive',
            'one_year_return_benchmark_middle_positive',
            'two_year_return_benchmark_lower_positive',
            'two_year_return_benchmark_upper_positive',
            'two_year_return_benchmark_middle_positive',
            'three_year_return_benchmark_lower_positive',
            'three_year_return_benchmark_upper_positive',
            'three_year_return_benchmark_middle_positive',
            'this_month_return_benchmark_lower_positive',
            'this_month_return_benchmark_upper_positive',
            'this_month_return_benchmark_middle_positive',
            'this_quarter_return_benchmark_lower_positive',
            'this_quarter_return_benchmark_upper_positive',
            'this_quarter_return_benchmark_middle_positive',
            'this_year_return_benchmark_lower_positive',
            'this_year_return_benchmark_upper_positive',
            'this_year_return_benchmark_middle_positive',
            'establishment_return_benchmark_lower_positive',
            'establishment_return_benchmark_upper_positive',
            'establishment_return_benchmark_middle_positive']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SavePositiveOpenPeriodReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_positive_open_period_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['period_start_date',
            'period_end_date',
            'period_return_positive',
            'period_return_benchmark_lower_positive',
            'period_return_benchmark_upper_positive',
            'period_return_benchmark_middle_positive']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveMaxDrawdown2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_max_drawdown2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_max_drawdown_benchmark_middle',
            'seven_day_max_drawdown_below_benchmark_upper',
            'seven_day_max_drawdown_below_benchmark_middle',
            'seven_day_max_drawdown_benchmark_middle_dev',
            'month_max_drawdown_benchmark_middle',
            'month_max_drawdown_below_benchmark_upper',
            'month_max_drawdown_below_benchmark_middle',
            'month_max_drawdown_benchmark_middle_dev',
            'quarter_max_drawdown_benchmark_middle',
            'quarter_max_drawdown_below_benchmark_upper',
            'quarter_max_drawdown_below_benchmark_middle',
            'quarter_max_drawdown_benchmark_middle_dev',
            'half_max_drawdown_benchmark_middle',
            'half_max_drawdown_below_benchmark_upper',
            'half_max_drawdown_below_benchmark_middle',
            'half_max_drawdown_benchmark_middle_dev',
            'one_year_max_drawdown_benchmark_middle',
            'one_year_max_drawdown_below_benchmark_upper',
            'one_year_max_drawdown_below_benchmark_middle',
            'one_year_max_drawdown_benchmark_middle_dev',
            'two_year_max_drawdown_benchmark_middle',
            'two_year_max_drawdown_below_benchmark_upper',
            'two_year_max_drawdown_below_benchmark_middle',
            'two_year_max_drawdown_benchmark_middle_dev',
            'three_year_max_drawdown_benchmark_middle',
            'three_year_max_drawdown_below_benchmark_upper',
            'three_year_max_drawdown_below_benchmark_middle',
            'three_year_max_drawdown_benchmark_middle_dev',
            'this_month_max_drawdown_benchmark_middle',
            'this_month_max_drawdown_below_benchmark_upper',
            'this_month_max_drawdown_below_benchmark_middle',
            'this_month_max_drawdown_benchmark_middle_dev',
            'this_quarter_max_drawdown_benchmark_middle',
            'this_quarter_max_drawdown_below_benchmark_upper',
            'this_quarter_max_drawdown_below_benchmark_middle',
            'this_quarter_max_drawdown_benchmark_middle_dev',
            'this_year_max_drawdown_benchmark_middle',
            'this_year_max_drawdown_below_benchmark_upper',
            'this_year_max_drawdown_below_benchmark_middle',
            'this_year_max_drawdown_benchmark_middle_dev',
            'establishment_max_drawdown_benchmark_middle',
            'establishment_max_drawdown_below_benchmark_upper',
            'establishment_max_drawdown_below_benchmark_middle',
            'establishment_max_drawdown_benchmark_middle_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveVolatilitySevenDayBasis2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_volatility_seven_day_basis2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_volatility_benchmark_middle',
            'seven_day_volatility_below_benchmark_upper',
            'seven_day_volatility_below_benchmark_middle',
            'seven_day_volatility_benchmark_middle_dev',
            'month_volatility_benchmark_middle',
            'month_volatility_below_benchmark_upper',
            'month_volatility_below_benchmark_middle',
            'month_volatility_benchmark_middle_dev',
            'quarter_volatility_benchmark_middle',
            'quarter_volatility_below_benchmark_upper',
            'quarter_volatility_below_benchmark_middle',
            'quarter_volatility_benchmark_middle_dev',
            'half_volatility_benchmark_middle',
            'half_volatility_below_benchmark_upper',
            'half_volatility_below_benchmark_middle',
            'half_volatility_benchmark_middle_dev',
            'one_year_volatility_benchmark_middle',
            'one_year_volatility_below_benchmark_upper',
            'one_year_volatility_below_benchmark_middle',
            'one_year_volatility_benchmark_middle_dev',
            'two_year_volatility_benchmark_middle',
            'two_year_volatility_below_benchmark_upper',
            'two_year_volatility_below_benchmark_middle',
            'two_year_volatility_benchmark_middle_dev',
            'three_year_volatility_benchmark_middle',
            'three_year_volatility_below_benchmark_upper',
            'three_year_volatility_below_benchmark_middle',
            'three_year_volatility_benchmark_middle_dev',
            'this_month_volatility_benchmark_middle',
            'this_month_volatility_below_benchmark_upper',
            'this_month_volatility_below_benchmark_middle',
            'this_month_volatility_benchmark_middle_dev',
            'this_quarter_volatility_benchmark_middle',
            'this_quarter_volatility_below_benchmark_upper',
            'this_quarter_volatility_below_benchmark_middle',
            'this_quarter_volatility_benchmark_middle_dev',
            'this_year_volatility_benchmark_middle',
            'this_year_volatility_below_benchmark_upper',
            'this_year_volatility_below_benchmark_middle',
            'this_year_volatility_benchmark_middle_dev',
            'establishment_volatility_benchmark_middle',
            'establishment_volatility_below_benchmark_upper',
            'establishment_volatility_below_benchmark_middle',
            'establishment_volatility_benchmark_middle_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveDownwardVolatilitySevenDayBasis2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_downward_volatility_seven_day_basis2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_down_vol_benchmark_middle',
            'seven_day_down_vol_below_benchmark_upper',
            'seven_day_down_vol_below_benchmark_middle',
            'seven_day_down_vol_benchmark_middle_dev',
            'month_down_vol_benchmark_middle',
            'month_down_vol_below_benchmark_upper',
            'month_down_vol_below_benchmark_middle',
            'month_down_vol_benchmark_middle_dev',
            'quarter_down_vol_benchmark_middle',
            'quarter_down_vol_below_benchmark_upper',
            'quarter_down_vol_below_benchmark_middle',
            'quarter_down_vol_benchmark_middle_dev',
            'half_down_vol_benchmark_middle',
            'half_down_vol_below_benchmark_upper',
            'half_down_vol_below_benchmark_middle',
            'half_down_vol_benchmark_middle_dev',
            'one_year_down_vol_benchmark_middle',
            'one_year_down_vol_below_benchmark_upper',
            'one_year_down_vol_below_benchmark_middle',
            'one_year_down_vol_benchmark_middle_dev',
            'two_year_down_vol_benchmark_middle',
            'two_year_down_vol_below_benchmark_upper',
            'two_year_down_vol_below_benchmark_middle',
            'two_year_down_vol_benchmark_middle_dev',
            'three_year_down_vol_benchmark_middle',
            'three_year_down_vol_below_benchmark_upper',
            'three_year_down_vol_below_benchmark_middle',
            'three_year_down_vol_benchmark_middle_dev',
            'this_month_down_vol_benchmark_middle',
            'this_month_down_vol_below_benchmark_upper',
            'this_month_down_vol_below_benchmark_middle',
            'this_month_down_vol_benchmark_middle_dev',
            'this_quarter_down_vol_benchmark_middle',
            'this_quarter_down_vol_below_benchmark_upper',
            'this_quarter_down_vol_below_benchmark_middle',
            'this_quarter_down_vol_benchmark_middle_dev',
            'this_year_down_vol_benchmark_middle',
            'this_year_down_vol_below_benchmark_upper',
            'this_year_down_vol_below_benchmark_middle',
            'this_year_down_vol_benchmark_middle_dev',
            'establishment_down_vol_benchmark_middle',
            'establishment_down_vol_below_benchmark_upper',
            'establishment_down_vol_below_benchmark_middle',
            'establishment_down_vol_benchmark_middle_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveBeforeFixedFeeAnnualizedDailyReturnData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_bff_annualized_daily_return"
    msg = tags + ': ' + tableName
    log_module(msg)
    datas.replace([np.inf, -np.inf], None, inplace=True)
    tableNames = GetTables(tableName, database)
    cols = ['bffann_simple_daily_return',
            'ann_simple_daily_return_benchmark_lower',
            'ann_simple_daily_return_benchmark_upper',
            'ann_simple_daily_return_benchmark_middle',
            'ann_simple_daily_return_below_benchmark_lower',
            'ann_simple_daily_return_below_benchmark_upper',
            'ann_simple_daily_return_below_benchmark_middle',
            'ann_simple_daily_return_benchmark_lower_dev',
            'ann_simple_daily_return_benchmark_upper_dev',
            'ann_simple_daily_return_benchmark_middle_dev',
            'bffann_compound_daily_return',
            'ann_compound_daily_return_benchmark_lower',
            'ann_compound_daily_return_benchmark_upper',
            'ann_compound_daily_return_benchmark_middle',
            'ann_compound_daily_return_below_benchmark_lower',
            'ann_compound_daily_return_below_benchmark_upper',
            'ann_compound_daily_return_below_benchmark_middle',
            'ann_compound_daily_return_benchmark_lower_dev',
            'ann_compound_daily_return_benchmark_upper_dev',
            'ann_compound_daily_return_benchmark_middle_dev']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveOvercomeBenchmarkRatio1Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_overcome_benchmark_ratio1"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_overcome_benchmark_lower_ratio',
            'seven_day_overcome_benchmark_upper_ratio',
            'seven_day_overcome_benchmark_middle_ratio',
            'month_overcome_benchmark_lower_ratio',
            'month_overcome_benchmark_upper_ratio',
            'month_overcome_benchmark_middle_ratio',
            'quarter_overcome_benchmark_lower_ratio',
            'quarter_overcome_benchmark_upper_ratio',
            'quarter_overcome_benchmark_middle_ratio',
            'half_overcome_benchmark_lower_ratio',
            'half_overcome_benchmark_upper_ratio',
            'half_overcome_benchmark_middle_ratio']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveOvercomeBenchmarkRatio2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_overcome_benchmark_ratio2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['one_year_overcome_benchmark_lower_ratio',
            'one_year_overcome_benchmark_upper_ratio',
            'one_year_overcome_benchmark_middle_ratio',
            'two_year_overcome_benchmark_lower_ratio',
            'two_year_overcome_benchmark_upper_ratio',
            'two_year_overcome_benchmark_middle_ratio',
            'three_year_overcome_benchmark_lower_ratio',
            'three_year_overcome_benchmark_upper_ratio',
            'three_year_overcome_benchmark_middle_ratio']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveOvercomeBenchmarkRatio3Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_overcome_benchmark_ratio3"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['this_month_overcome_benchmark_lower_ratio',
            'this_month_overcome_benchmark_upper_ratio',
            'this_month_overcome_benchmark_middle_ratio',
            'this_quarter_overcome_benchmark_lower_ratio',
            'this_quarter_overcome_benchmark_upper_ratio',
            'this_quarter_overcome_benchmark_middle_ratio',
            'this_year_overcome_benchmark_lower_ratio',
            'this_year_overcome_benchmark_upper_ratio',
            'this_year_overcome_benchmark_middle_ratio',
            'establishment_overcome_benchmark_lower_ratio',
            'establishment_overcome_benchmark_upper_ratio',
            'establishment_overcome_benchmark_middle_ratio']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveOpenPeriodOvercomeBenchmarkRatioData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_open_period_overcome_benchmark_ratio"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['period_start_date',
            'period_end_date',
            'period_overcome_benchmark_lower_ratio',
            'period_overcome_benchmark_upper_ratio',
            'period_overcome_benchmark_middle_ratio']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveNetValueUnderOneRatio1Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_net_worth_break_rate1"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['seven_day_net_worth_break_rate',
            'seven_day_accumulated_net_break_rate',
            'month_net_worth_break_rate',
            'month_accumulated_net_break_rate',
            'quarter_net_worth_break_rate',
            'quarter_accumulated_net_break_rate',
            'half_net_worth_break_rate',
            'half_accumulated_net_break_rate']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveNetValueUnderOneRatio2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_net_worth_break_rate2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['one_year_net_worth_break_rate',
            'one_year_accumulated_net_break_rate',
            'two_year_net_worth_break_rate',
            'two_year_accumulated_net_break_rate',
            'three_year_net_worth_break_rate',
            'three_year_accumulated_net_break_rate']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveNetValueUnderOneRatio3Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_net_worth_break_rate3"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['this_month_net_worth_break_rate',
            'this_month_accumulated_net_break_rate',
            'this_quarter_net_worth_break_rate',
            'this_quarter_accumulated_net_break_rate',
            'this_year_net_worth_break_rate',
            'this_year_accumulated_net_break_rate',
            'establishment_net_worth_break_rate',
            'establishment_accumulated_net_break_rate']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveOpenPeriodNetValueUnderOneRatioData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_open_period_net_worth_break_rate"
    datas = datas.where(pd.notna(datas), None)
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['period_start_date',
            'period_end_date',
            'period_net_worth_break_rate',
            'period_accumulated_net_break_rate']
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveOpenPeriodIndexData(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_open_period_index"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['period_start_date'
        , 'period_end_date'
        , 'period_accumulated_return'
        , 'period_accumulated_return_benchmark_lower'
        , 'period_accumulated_return_benchmark_upper'
        , 'period_accumulated_return_below_benchmark_lower'
        , 'period_accumulated_return_benchmark_lower_deviation'
        , 'period_accumulated_return_benchmark_upper_deviation'
        , 'period_annualized_simple_return'
        , 'period_annualized_simple_return_benchmark_lower'
        , 'period_annualized_simple_return_benchmark_upper'
        , 'period_annualized_simple_return_below_benchmark_lower'
        , 'period_annualized_simple_return_benchmark_lower_deviation'
        , 'period_annualized_simple_return_benchmark_upper_deviation'
        , 'period_annualized_compound_return'
        , 'period_annualized_compound_return_benchmark_lower'
        , 'period_annualized_compound_return_benchmark_upper'
        , 'period_annualized_compound_return_below_benchmark_lower'
        , 'period_annualized_compound_return_benchmark_lower_deviation'
        , 'period_annualized_compound_return_benchmark_upper_deviation'
        , 'period_max_drawdown'
        , 'period_max_drawdown_benchmark_lower'
        , 'period_max_drawdown_benchmark_upper'
        , 'period_max_drawdown_below_benchmark_lower'
        , 'period_max_drawdown_benchmark_lower_deviation'
        , 'period_max_drawdown_benchmark_upper_deviation'
        , 'period_volatility_seven_day_basis'
        , 'period_volatility_seven_day_basis_benchmark_lower'
        , 'period_volatility_seven_day_basis_benchmark_upper'
        , 'period_volatility_seven_day_basis_below_benchmark_lower'
        , 'period_volatility_seven_day_basis_benchmark_lower_deviation'
        , 'period_volatility_seven_day_basis_benchmark_upper_deviation'
        , 'period_downward_volatility_seven_day_basis'
        , 'period_downward_volatility_seven_day_basis_benchmark_lower'
        , 'period_downward_volatility_seven_day_basis_benchmark_upper'
        , 'period_sharpe_seven_day_basis'
        , 'period_sharpe_seven_day_basis_benchmark_lower'
        , 'period_sharpe_seven_day_basis_benchmark_upper'
        , 'period_sharpe_seven_day_basis_below_benchmark_lower'
        , 'period_sharpe_seven_day_basis_benchmark_lower_deviation'
        , 'period_sharpe_seven_day_basis_benchmark_upper_deviation'
        , 'period_sortino_seven_day_basis'
        , 'period_sortino_seven_day_basis_benchmark_lower'
        , 'period_sortino_seven_day_basis_benchmark_upper'
        , 'period_sortino_seven_day_basis_below_benchmark_lower'
        , 'period_sortino_seven_day_basis_benchmark_lower_deviation'
        , 'period_sortino_seven_day_basis_benchmark_upper_deviation'
        , 'period_bffacc_return'
        , 'period_bffacc_return_below_benchmark_lower'
        , 'period_bffacc_return_benchmark_lower_deviation'
        , 'period_bffann_compound_return_benchmark_upper_deviation'
        , 'period_bffacc_return_benchmark_upper_deviation'
        , 'period_bffann_simple_return'
        , 'period_bffann_simple_return_below_benchmark_lower'
        , 'period_bffann_simple_return_benchmark_lower_deviation'
        , 'period_bffann_simple_return_benchmark_upper_deviation'
        , 'period_bffann_compound_return'
        , 'period_bffann_compound_return_below_benchmark_lower'
        , 'period_bffann_compound_return_benchmark_lower_deviation'
        , 'period_downward_volatility_7day_basis_below_benchmark_low'
        , 'period_downward_volatility_7day_basis_benchmark_lower_dev'
        , 'period_downward_volatility_7day_basis_benchmark_upper_dev']
    # 上游由多个子表拼接而成，若某个子表为空会导致结果缺少对应的列，
    # 这里统一按完整列名补齐（缺列补空），避免入库校验时直接报 KeyError
    datas = datas.reindex(
        columns=['product_id', 'calculate_date', 'valid', 'create_time', 'update_time'] + cols)
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


def SaveOpenPeriodIndex2Data(tags, datas, product_id, database):
    tableName = "lh_dc_wealth_open_period_index2"
    msg = tags + ': ' + tableName
    log_module(msg)
    tableNames = GetTables(tableName, database)
    cols = ['period_start_date'
        , 'period_end_date'
        , 'period_skewness'
        , 'period_skewness_benchmark_lower'
        , 'period_skewness_benchmark_upper'
        , 'period_skewness_below_benchmark_lower'
        , 'period_skewness_benchmark_lower_deviation'
        , 'period_skewness_benchmark_upper_deviation'
        , 'period_kurtosis'
        , 'period_kurtosis_benchmark_lower'
        , 'period_kurtosis_benchmark_upper'
        , 'period_kurtosis_below_benchmark_lower'
        , 'period_kurtosis_benchmark_lower_deviation'
        , 'period_kurtosis_benchmark_upper_deviation'
        , 'period_calmar'
        , 'period_calmar_benchmark_lower'
        , 'period_calmar_benchmark_upper'
        , 'period_calmar_below_benchmark_lower'
        , 'period_calmar_benchmark_lower_deviation'
        , 'period_calmar_benchmark_upper_deviation']
    # 上游由多个子表拼接而成，若某个子表为空会导致结果缺少对应的列，
    # 这里统一按完整列名补齐（缺列补空），避免入库校验时直接报 KeyError
    datas = datas.reindex(
        columns=['product_id', 'calculate_date', 'valid', 'create_time', 'update_time'] + cols)
    operationData2DB(datas, product_id, database, tableName, tableNames, cols, tags)


if __name__ == '__main__':
    pass
