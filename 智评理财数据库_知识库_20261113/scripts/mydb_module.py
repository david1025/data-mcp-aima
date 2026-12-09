"""

创建时间：2024年3月17日
创建人：崔彦达
更新时间：2025年3月17日
更新人：崔彦达

本模块用于保存经常使用的数据函数
需要搭配常用参数文件Param_Data.py使用

"""

"""
导入系统自动模块
"""
# 导入时间库
import time
# 导入数据库模块
import pymysql
# 导入正则表达式模块
import re
# 导入线程本地存储（执行 SQL 采集，供 R080 源侧检查使用）
import threading
# 导入有界队列（执行 SQL 采集容器）
import collections
# 导入输出不同颜色的模块，其中Fore是具体颜色的函数，init是初始化，方便窗口使用
from colorama import Fore, init
# 导入日期库
import datetime
# 导入itertools模块，用于计数
import itertools
# 导入系统库
import os
# 导入保存临时文件模块
import pickle as pk
# 导入读取excel包
import openpyxl
# 导入sys
import sys
# 导入locale模块，用于设置区域
import locale
# 导入warnings模块，用于忽略警告
import warnings
import pandas as pd
import numpy as np
# 导入包装函数
from functools import wraps
# 导入日志模块
import logging
# 导入数学库
import math
# 导入csv模块
import csv

"""
设置系统参数
"""
# 忽略警告
warnings.simplefilter(action='ignore', category=FutureWarning)
warnings.simplefilter(action='ignore', category=UserWarning)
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
# 设置计数器
error_count = itertools.count(1)
save_excel_count = itertools.count(1)
# 设置区域设置为中文
locale.setlocale(locale.LC_ALL, 'zh_CN.UTF-8')

"""
导入自建模块
"""
# 导入配置文件
import Param_Data
# 导入日志模块
import my_log
# 导入表白名单护栏（规范 48：只允许《MySQL_表清单》白名单内的表）
try:
    from table_whitelist import (
        assert_sql_allowed as _assert_sql_allowed,
        is_enforcement_enabled as _is_enforcement_enabled,
    )
except Exception:  # 白名单模块缺失/导入失败时降级为不拦截，不影响主流程可用性
    _assert_sql_allowed = None

    def _is_enforcement_enabled():
        return False

"""
设置自定义参数
"""


def _format_connect_error(e: Exception) -> str:
    """
    格式化数据库连接失败信息：时间戳、错误码、错误描述（数据库连接异常处理机制 v1.0）
    :param e: 连接异常
    :return: 结构化失败信息字符串，如
             [数据库连接失败] 时间戳：2026-08-17 10:30:45 | 错误码：1045 | 错误描述：Access denied...
    """
    ts = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    # 优先取异常属性 errno，其次取 args[0]（pymysql 异常 args[0] 为错误码）
    errno = getattr(e, 'errno', None)
    args = getattr(e, 'args', None) or ()
    if errno is None and len(args) >= 1:
        errno = args[0]
    # 错误描述：优先 args[1]，否则用异常字符串
    desc = args[1] if len(args) >= 2 else str(e)
    return '[数据库连接失败] 时间戳：{} | 错误码：{} | 错误描述：{}'.format(ts, errno, desc)


# ============================================================
# 执行 SQL 采集（供规范 8 / R080「导出源表有效数据限制检查」取用）
# ============================================================
# 【用途】导出任务的查询阶段会执行多条 SQL；R080 需据此逐表核对是否带 valid=1 限制。
#   采集器默认开启（线程本地 + 有界队列，仅记录 SQL 文本，不含连接参数/结果）。
#   导出入口 export_unified_excel 在进入时「快照 + 清空」，作为"本次任务查询阶段执行的 SQL"，
#   经数据要求说明（requirement_spec.source_sqls）透传给 run_data_check；
#   直接调用 run_data_check 的场景由 data_check_analyzer 兜底注入当前线程已采集的 SQL。
_CAPTURED_SQL_MAXLEN = 500

_sql_capture_local = threading.local()


def start_sql_capture() -> None:
    """开启当前线程的 SQL 采集（幂等；默认即开启，本函数用于显式恢复）"""
    _sql_capture_local.enabled = True
    if getattr(_sql_capture_local, 'sqls', None) is None:
        _sql_capture_local.sqls = collections.deque(maxlen=_CAPTURED_SQL_MAXLEN)


def stop_sql_capture() -> None:
    """停止当前线程的 SQL 采集（不影响已采集内容）"""
    _sql_capture_local.enabled = False


def clear_sql_capture() -> None:
    """清空当前线程已采集的 SQL（任务边界调用，避免跨任务串味）"""
    _sql_capture_local.sqls = collections.deque(maxlen=_CAPTURED_SQL_MAXLEN)


def get_captured_sqls() -> list:
    """返回当前线程已采集的 SQL 列表（副本）"""
    return list(getattr(_sql_capture_local, 'sqls', None) or [])


def _capture_sql(sql) -> None:
    """记录一条已执行 SQL（仅文本；采集开启且有界）"""
    if not getattr(_sql_capture_local, 'enabled', True):
        return
    if not isinstance(sql, str) or not sql.strip():
        return
    sqls = getattr(_sql_capture_local, 'sqls', None)
    if sqls is None:
        sqls = collections.deque(maxlen=_CAPTURED_SQL_MAXLEN)
        _sql_capture_local.sqls = sqls
    sqls.append(sql)


def _guard_sql(sql) -> None:
    """表白名单运行时护栏（规范 48）：引用白名单外的表直接阻断。

    放行口径（逐次强制确认）：确需使用范围外表时，须先经用户 AskUserQuestion 确认，
    再以 ``table_whitelist.set_allowed_override([...])`` 显式放行并留痕。
    默认开启；指标计算引擎链路（读取录入库源表）由其入口显式关闭。
    """
    if _assert_sql_allowed is None or not _is_enforcement_enabled():
        return
    if not isinstance(sql, str) or not sql.strip():
        return
    _assert_sql_allowed(sql)


class CMyDb(object):
    def __init__(self, dbname=None, data_dict: dict[str] = None, connect_timeout: int = 10):
        """
        初始化，逻辑上优先使用直接指定的数据库连接参数，如果没有，则使用配置文件中的参数
        :param dbname: 数据库名称（Param_Data.DataBaseParam 的 key）
        :param data_dict: 直接指定的连接参数字典
        :param connect_timeout: 连接超时阈值（秒），默认 10（数据库连接异常处理机制 v1.0）
        """
        # 连接超时阈值（数据库连接异常处理机制 v1.0）
        self.connect_timeout = connect_timeout
        # 最近一次连接失败的详细错误信息（时间戳/错误码/错误描述），供 AI 诊断（数据库连接异常处理机制 v1.0）
        self.last_connect_error = None
        # 判断是否有直接指定的数据字典
        if data_dict is None:
            # 如果数据是空值
            if dbname is None:
                raise ValueError("数据库连接参数出现空值：数据库名称为空、数据库连接参数字典为空")
            # 如果数据库名称不为空
            else:
                # 保存配置信息
                self.host = Param_Data.DataBaseParam[dbname]["host"]
                self.port = Param_Data.DataBaseParam[dbname]["port"]
                self.user = Param_Data.DataBaseParam[dbname]["user"]
                self.passwd = Param_Data.DataBaseParam[dbname]["passwd"]
                self.db = Param_Data.DataBaseParam[dbname]["db"]
                self.charset = Param_Data.DataBaseParam[dbname]["charset"]
                self.condb = None
                self.cursor = None
        # 如果有直接连接的字典
        else:
            # 保存配置信息
            self.host = data_dict["host"]
            self.port = data_dict["port"]
            self.user = data_dict["user"]
            self.passwd = data_dict["passwd"]
            self.db = data_dict["db"]
            self.charset = data_dict["charset"]
            self.condb = None
            self.cursor = None

    def __del__(self):
        """
        关闭数据库连接
        :return:
        """
        if self.condb:
            self.condb.close()
            self.condb = None

    def connect_db(self):
        """
        获取数据库连接
        :return:
        """
        return self.reCoon()

    def _conn(self):
        """
        连接数据库
        失败时记录详细错误（时间戳/错误码/错误描述）到 self.last_connect_error，
        并输出结构化失败提示，供 AI 按《数据库连接异常处理机制》诊断（v1.0）
        :return:
        """
        try:
            self.condb = pymysql.connect(
                host=self.host, port=self.port, user=self.user, passwd=self.passwd, db=self.db,
                connect_timeout=self.connect_timeout, charset=self.charset,
            )
            self.cursor = self.condb.cursor(cursor=pymysql.cursors.DictCursor)
            # 连接成功，清除上次失败记录
            self.last_connect_error = None
            return True
        except Exception as e:
            # 记录详细失败信息（时间戳、错误码、错误描述）
            self.last_connect_error = _format_connect_error(e)
            print(self.last_connect_error)
            return False

    def reCoon(self, num=2, stime=2):
        """
        重连，默认最多重试 2 次、每次间隔 2 秒（总尝试 3 次，总耗时约 30 秒）。
        超过重试上限后不再尝试，由调用方（AI）按《数据库连接异常处理机制》终止任务并诊断（v1.0）
        :return:
        """
        _number = 0
        _status = False
        while not _status and _number <= num:
            try:
                self.condb.ping()  # cping 校验连接是否异常
                _status = True
            except:
                if self._conn():  # 重新连接,成功退出
                    _status = True
                    break
                _number += 1
                if _number <= num:  # 未到重试上限，间隔后再试；到上限则直接结束
                    time.sleep(stime)
        return _status

    def execute(self, sql):
        """
        执行SQL
        :return:
        """
        _guard_sql(sql)
        try:
            _capture_sql(sql)
            self.cursor.execute(sql)
            self.condb.commit()
        except Exception as e:
            raise Exception(str(e))

    def execute_query(self, query, args):
        """
        执行SQL
        :return:
        """
        _guard_sql(query)
        try:
            _capture_sql(query)
            self.cursor.execute(query, args)
            self.condb.commit()
        except Exception as e:
            raise Exception(str(e))

    def execute_many(self, query, args):
        """
        执行sql
        :param query:
        :param args:
        :return:
        """
        _guard_sql(query)
        try:
            _capture_sql(query)
            self.cursor.executemany(query, args)
            self.condb.commit()
        except Exception as e:
            raise Exception(str(e))

    def save(self, table, args):
        """
        存储数据
        :param args:数据字典
        :param table:
        :return:
        """
        keys = []
        values = []
        for key, value in args.items():
            keys.append(key)
            values.append(value)
        rowkey_str = ",".join(keys)
        _len = len(keys)
        _s = ["%s"] * _len
        s_str = ",".join(_s)
        sql = f"insert into {table} ({rowkey_str}) values({s_str})"
        self.execute_query(sql, values)

    def save_many(self, table, datas):
        """
        存储数据
        # :param args:数据字典
        :param table: 数据表名
        :param datas: 存储的数据
        """
        if not datas:
            return
        keys = list(datas[0].keys())
        values_placeholder = ["%s"] * len(keys)
        values = []
        for data in datas:
            value = []
            for key in keys:
                current_data = data.get(key)
                value.append(current_data)
            values.append(value)
        keys = ["`{}`".format(key) for key in keys]
        keys = self.list2str(keys).replace("'", "")
        values_placeholder = self.list2str(values_placeholder).replace("'", "")
        sql = "insert into {table} {keys} values {values_placeholder}".format(
            table=table, keys=keys, values_placeholder=values_placeholder
        )
        self.execute_many(sql, values)

    def read_data(self, sql, params=None):
        """
        读取指定银行的数据
        :param sql:
        :return:
        """
        _guard_sql(sql)
        try:
            _capture_sql(sql)
            if params is None:
                self.cursor.execute(sql)
            else:
                self.cursor.execute(sql, params)
            result = self.cursor.fetchall()
            return result
        except Exception as e:
            print("read_data except:", str(e))
        return None

    def read_one(self, sql):
        """
        读取指定银行的数据
        :param sql:
        :return:
        """
        _guard_sql(sql)
        try:
            _capture_sql(sql)
            self.cursor.execute(sql)
            result = self.cursor.fetchone()
            return result
        except Exception as e:
            print("read_data except:", str(e))
        return None

    def list2str(self, datas):
        """
        列表转换字符串
        :param datas:
        :return:
        """
        data_str = str(tuple(datas))
        data_str = re.sub(",\)$", ")", data_str)
        return data_str


def TimeCompute2(text1, num=0, use_log: my_log.MyLogger = None):
    # 更低一层的装饰器
    def TimeCompute1(func):
        # 用于传入自身函数
        def wrapper(*args, **kwargs):
            # 设置开始时间
            starttime = datetime.datetime.now()
            # 如果需要记录日志
            if use_log is not None:
                use_log.info(msg='-' * 40, blank=num)
                use_log.info(msg='开始{}'.format(text1), blank=num)
                use_log.info(msg='开始时间：{}'.format(starttime.strftime('%H时%M分%S秒')), blank=num)
            # 如果不需要记录
            else:
                print(' ' * num + '-' * 40)
                print(' ' * num + '开始{}'.format(text1))
                print(' ' * num + '开始时间：' + CYAN + '{}'.format(starttime.strftime('%H时%M分%S秒')) + END)
            try:
                # 正式调用函数
                f = func(*args, **kwargs)
            except Exception as e:
                # 如果需要记录日志
                if use_log is not None:
                    use_log.error(msg='操作失败', blank=num)
                    use_log.error(msg='错误信息：{}'.format(e), blank=num)
                    use_log.info(msg='-' * 40, blank=num)
                # 如果不需要记录
                else:
                    print(' ' * num + '操作失败')
                    print(' ' * num + '错误信息：' + RED + '{}'.format(e) + END)
                    print(' ' * num + '-' * 40)
                return None
            # 设置完毕时间
            endtime = datetime.datetime.now()
            # 如果需要记录日志
            if use_log is not None:
                use_log.info(msg='操作完成', blank=num)
                use_log.info(msg='结束时间：{}'.format(endtime.strftime('%H时%M分%S秒')), blank=num)
                use_log.info(msg='共使用{}分钟{:.2f}秒'.format(
                    int((endtime - starttime).total_seconds() / 60),
                    (endtime - starttime).total_seconds() % 60))
                use_log.info(msg='-' * 40, blank=num)
            # 如果不需要记录日志
            else:
                print(GREEN + ' ' * num + '操作完成' + END)
                print(' ' * num + '结束时间：' + CYAN + '{}'.format(
                    endtime.strftime('%H时%M分%S秒')) + END)
                print(' ' * num + '共使用' + CYAN + '{}分钟{:.2f}秒'.format(
                    int((endtime - starttime).total_seconds() / 60),
                    (endtime - starttime).total_seconds() % 60) + END)
                print(' ' * num + '-' * 40)
            return f

        return wrapper

    return TimeCompute1


def TimeCompute4(text1, num=0):
    # 更低一层的装饰器
    def TimeCompute3(func):
        # 用于传入自身函数
        def wrapper(*args, **kwargs):
            # 设置开始时间
            starttime = datetime.datetime.now()
            # 正式调用函数
            f = func(*args, **kwargs)
            # 设置完毕时间
            endtime = datetime.datetime.now()
            print(' ' * num + '{}: '.format(text1) + CYAN
                  + '{}分{:.2f}秒'.format(int((endtime - starttime).total_seconds() / 60),
                                          (endtime - starttime).total_seconds() % 60) + END)
            return f

        return wrapper

    return TimeCompute3


def Get_DataBase_Data(database: CMyDb, sql: str = None, name: str = None,
                      parse_dates: dict[bool] = None, use_log: my_log.MyLogger = None,
                      blank: int = 0):
    """
    获取数据库数据
    :param database: 数据库连接
    :param sql: sql语句
    :param name: 数据名称
    :param parse_dates: dict, 需要转换日期格式的列名列表, 格式为{列名: bool}, 是代表将空日期转换为2099-12-31， 否代表不转换，继续为空值
    :param use_log: 日志模块
    :param blank: int, 空格数
    :return: None或者DataFrame结果
    """
    # 如果数据名称为空
    if name is None:
        # 直接设置为数据
        data_name = '数据'
    # 如果不为空
    else:
        # 设置数据名称
        data_name = name
    # 如果有sql语句，并且数据库连接成功
    if sql is not None and database.connect_db():
        # 执行sql语句
        data = database.read_data(sql=sql)
        # 转化成DataFrame格式
        data = pd.DataFrame(data)
        # 删除空行数据
        data.dropna(how='all', inplace=True)
        # 如果数据为空
        if data is None or data.empty:
            # 如果日志对象不为空
            if use_log is not None:
                # 添加报错信息
                use_log.error(msg='导出的{}结果为空'.format(data_name), blank=blank)
                use_log.error(msg='sql语句为{}'.format(sql), blank=blank)
        # 如果数据不为空
        else:
            # 如果日志对象不为空
            if use_log is not None:
                # 添加成功信息
                use_log.info(msg='导出的{}不为空, 大小为{}行{}列'.format(
                    data_name, data.shape[0], data.shape[1]), blank=blank)
            # 如果需要解析日期
            if parse_dates is not None:
                # 开始逐列循环
                for col, is_parse in parse_dates.items():
                    # 如果列名不在DataFrame的columns中
                    if col not in data.columns:
                        # 如果日志对象不为空
                        if use_log is not None:
                            # 添加报错信息
                            use_log.error(msg='列名{}不存在于导出的{}结果中'.format(col, data_name), blank=blank)
                            use_log.error(msg='sql语句为{}'.format(sql), blank=blank)
                        raise ValueError('列名{}不存在于导出的{}结果中, 请检查'.format(col, data_name))
                    # 如果在columns里面
                    else:
                        # # 替换对应的日期格式，主要是将结束日期替换为2099-12-31
                        # data[col] = data[col].astype(str).replace(replace_dict)
                        try:
                            # 转换日期格式
                            data[col] = pd.to_datetime(data[col], errors='coerce')
                            # 如果需要将空日期转换为2099-12-31
                            if is_parse:
                                # 对于异常日期，将其替换为2099-12-31
                                data[col] = data[col].fillna(pd.to_datetime('2099-12-31'))
                        except:
                            # 如果日志对象不为空
                            if use_log is not None:
                                # 添加报错信息
                                use_log.error(msg='{}的列名{}日期格式转换失败'.format(data_name, col), blank=blank)
                                use_log.error(msg='sql语句为{}'.format(sql), blank=blank)
                            raise ValueError('{}的列名{}日期格式转换失败, 请检查'.format(data_name, col))
        # 返回结果
        return data
    # 如果连接不成功
    elif sql is None:
        # 如果日志对象不为空
        if use_log is not None:
            # 添加报错信息
            use_log.error(msg='{}的sql语句为空，请检查'.format(data_name), blank=blank)
        raise ValueError('{}的sql语句为空，请检查'.format(data_name))
    else:
        # 如果日志对象不为空
        if use_log is not None:
            # 添加报错信息
            use_log.error(msg='{}的数据库连接失败，请检查'.format(data_name), blank=blank)
        raise ValueError('{}的数据库连接失败，请检查'.format(data_name))


def Save_Csv(data, savefile, savename, mode, header, sep=',', encoding='utf_8_sig', index=True):
    """
    保存数据到csv文件
    :param data: DataFrame, 保存数据
    :param savefile: str, 错误信息保存的文件夹
    :param savename: str, 错误信息保存的文件名称
    :param mode: str, 保存模式，'w'或者'a'
    :param sep: str, 分隔符
    :param encoding: str, 编码格式
    :param header: bool, 是否有表头
    :param index: bool, 是否有索引
    :return:
    """
    # 检查文件夹是否存在，如果不存在
    if not os.path.exists(savefile):
        # 创建文件夹
        os.makedirs(savefile)
    # 保存到csv文件里
    data.to_csv(r'{}\{}.csv'.format(savefile, savename), mode=mode, sep=sep, encoding=encoding,
                header=header, index=index)
    return


def Save_Multi_Csv(save_count: itertools.count, save_data: pd.DataFrame,
                   savefile: str, savename: str, sep: str = ',',
                   encoding: str = 'utf_8_sig', index: bool = False,
                   use_log: my_log.MyLogger = None, msg: str = None, blank: int = 0):
    """
    多次保存的csv的方式
    :param save_count: itertoole.count, 计数器
    :param save_data: DataFrame, 保存数据
    :param savefile: str, 保存文件路径
    :param savename: str, 保存文件名称
    :param sep: str, 间隔符号
    :param encoding: str, 编码规则
    :param index: bool, 是否有存索引
    :param use_log: my_log.MyLogger, 日志对象
    :param msg: str, 保存需要输出的内容
    :param blank: int, 空格个数
    :return:
    """
    # 如果是1
    if next(save_count) == 1:
        # 说明是第一次写入
        mode = 'w'
        header = True
    # 如果不是
    else:
        # 说明不是第一次写入
        mode = 'a'
        header = False
    # 保存结果
    Save_Csv(data=save_data, savefile=savefile, savename=savename, mode=mode, header=header,
             sep=sep, encoding=encoding, index=index)
    # 如果日志不为空
    if use_log is not None and msg is not None:
        # 那么输出
        use_log.info(msg=msg, blank=blank)
    return


class ChunkedDataFrame:
    """包装DataFrame，使其可分块迭代"""

    def __init__(self, df, chunksize):
        self.df = df
        self.chunksize = chunksize
        self.total_chunks = (len(df) + chunksize - 1) // chunksize

    def __iter__(self):
        """返回(序号, 分块)的迭代器"""
        # 循环处理
        for chunk_idx in range(self.total_chunks):
            # 找到开始的行数
            start = chunk_idx * self.chunksize
            # 找到结束的行数，并且不超过整体的结果
            end = min((chunk_idx + 1) * self.chunksize, len(self.df))
            # 得到读取的结果
            chunk = self.df.iloc[start:end]
            # 形成迭代的生成器
            yield chunk

    def __len__(self):
        """返回总块数"""
        return self.total_chunks


def Save_Data_To_Multi_Excel(data, header: list, num_files: int, total_rows: int, excelfile: str, excelname: str,
                             chunksize: int = 100000, max_rows_excel: int = 1000000,
                             use_log: my_log.MyLogger = None, blank: int = 0):
    """
    将数据分别存入多个excel文件中
    :param data: 循环读取的结果，分别有序号和数据（DataFrame）
    :param header: 表头
    :param num_files: int, 总共需要保存的文件数
    :param total_rows: int, 总共需要处理的行数
    :param excelfile: str, excel文件路径
    :param excelname: str, excel文件名称，不能有后缀
    :param chunksize: int, 一次读取的行数，默认为10万行
    :param max_rows_excel: int, 每个excel文件保存的最大行数，默认为100万行
    :param use_log: my_log.MyLogger, 日志对象
    :param blank: int, 空格个数，默认为0
    :return: 无
    """
    start_time0 = Format_Content_Begin(text='开始循环处理数据', use_log=use_log, blank=blank)
    # 初始化当前行数，和保存行数
    current_file_rows = 0
    save_file_rows = 0
    # 读取文件序号
    file_number = next(save_excel_count)
    # 如果只有一个excel
    if num_files == 1:
        # 那么设置excelt文件名称
        output_file_name = '{}.xlsx'.format(excelname)
    # 如果是多个excel名称
    else:
        # 创建新的excel名称
        output_file_name = '{}_{}.xlsx'.format(excelname, file_number)
    # 设置保存的文件名称
    output_path = os.path.join(excelfile, output_file_name)
    # 设置excel书写器
    writer = pd.ExcelWriter(output_path, engine='openpyxl', mode='w')
    for chunk_idx, chunk in enumerate(data):
        # 如果当前行数加上读取行数，超过了excel保存极限
        if save_file_rows + len(chunk) > max_rows_excel:
            # 首先对之前的文件进行保存
            writer.close()
            # 初始化保存的行数
            save_file_rows = 0
            # 如果有日志对象
            if use_log is not None:
                use_log.info(msg='已完成文件：{}'.format(output_file_name), blank=blank + 4)
            # 如果没有日志对象
            else:
                print(' ' * (blank + 4) + '已完成文件：{}'.format(output_file_name))
            # 读取文件序号
            file_number = next(save_excel_count)
            # 创建新的excel名称
            output_file_name = '{}_{}.xlsx'.format(excelname, file_number)
            # 设置保存的文件名称
            output_path = os.path.join(excelfile, output_file_name)
            # 设置excel书写器
            writer = pd.ExcelWriter(output_path, engine='openpyxl', mode='w')
        # 如果有日志对象
        if use_log is not None:
            use_log.info(msg='开始写入文件：{}'.format(output_file_name), blank=blank + 4)
        # 如果没有日志对象
        else:
            print(' ' * (blank + 4) + '开始写入文件: {}'.format(output_file_name))
        # 写入当前chunk
        chunk.to_excel(
            writer,
            index=False,
            header=(save_file_rows == 0),  # 只在文件开头写入表头
            startrow=save_file_rows + 1 if save_file_rows > 0 else 0
        )
        # 添加当前的行数
        current_file_rows = current_file_rows + len(chunk)
        save_file_rows = save_file_rows + len(chunk)
        # 如果日志对象不为空
        if use_log is not None:
            use_log.info(msg='已处理{}行'.format(current_file_rows), blank=blank + 4)
            use_log.info(msg='总进度：{}/{}'.format(current_file_rows, total_rows), blank=blank + 4)
            use_log.info(msg='百分比：{:.2f}%'.format(current_file_rows / total_rows * 100), blank=blank + 4)
        # 如果没有日志对象
        else:
            print(' ' * (blank + 4) + '已处理{}行'.format(current_file_rows))
            print(' ' * (blank + 4) + '总进度：{}/{}'.format(current_file_rows, total_rows))
            print(' ' * (blank + 4) + '百分比：{:.2f}%'.format(current_file_rows / total_rows * 100))
    # 保存最后一个文件
    writer.close()
    # 如果有日志对象
    if use_log is not None:
        use_log.info(msg='已完成文件：{}'.format(output_file_name), blank=blank + 4)
    # 如果没有日志对象
    else:
        print(' ' * (blank + 4) + '已完成文件：{}'.format(output_file_name))
    Format_Content_Begin2(starttime=start_time0, text='开始将数据写入excel文件', blank=blank)
    Format_Content_End(starttime=start_time0, text='数据写入excel文件结束', use_log=use_log, blank=blank)
    return


def Save_DataFrame_To_Multi_Excel(save_data: pd.DataFrame, excelfile: str, excelname: str, chunksize: int = 100000,
                                  max_rows_excel: int = 1000000, use_log: my_log.MyLogger = None, blank: int = 0):
    """
    将数据保存到多个Excel文件
    :param save_data: DataFrame, 保存的数据
    :param excelfile: str, excel文件路径
    :param excelname: str, excel文件名称，不能有后缀
    :param chunksize: int, 一次读取的行数，默认为10万行
    :param max_rows_excel: int, 每个excel文件最大行数，默认为100万行
    :param use_log: my_log.MyLogger, 日志对象
    :param blank: int, 空格个数，默认为0
    :return: 无
    """
    start_time0 = Format_Content_Begin(text='开始转换csv文件到excel文件', use_log=use_log, blank=blank)
    # 如果有日志对象
    if use_log is not None:
        # 那么保存到日志中
        use_log.info(msg='excel文件路径：{}'.format(excelfile), blank=blank)
        use_log.info(msg='excel文件名称：{}'.format(excelname), blank=blank)
        use_log.info(msg='开始统计DataFrame总行数', blank=blank)
    # 如果没有日志对象
    else:
        print(' ' * blank + 'excel文件路径：{}'.format(excelfile))
        print(' ' * blank + 'excel文件名称：{}'.format(excelname))
        print(' ' * blank + '开始统计DataFrame总行数')
    # 得到总行数
    total_rows = save_data.shape[0]
    # 如果总行数为0
    if total_rows == 0:
        # 如果有日志对象
        if use_log is not None:
            use_log.error(msg='数据总行数为0，请检查', blank=blank)
        raise ValueError('数据总行数为0，请检查')
    # 计算需要多少个Excel文件
    num_files = math.ceil(total_rows / max_rows_excel)
    # 如果有日志对象
    if use_log is not None:
        use_log.info(msg='数据总行数：{}'.format(total_rows), blank=blank)
        use_log.info(msg='分割Excel文件：{}'.format(num_files), blank=blank)
    # 如果没有日志对象
    else:
        print(' ' * blank + '数据总行数：{}'.format(total_rows))
        print(' ' * blank + '分割Excel文件：{}'.format(num_files))
    # 得到需要使用的切片结果
    use_data = ChunkedDataFrame(df=save_data, chunksize=chunksize)
    # 得到表头
    header = save_data.columns.tolist()
    # 保存到多个Excel文件中
    Save_Data_To_Multi_Excel(data=use_data, header=header, total_rows=total_rows, num_files=num_files,
                             excelfile=excelfile, excelname=excelname, chunksize=chunksize,
                             max_rows_excel=max_rows_excel, use_log=use_log, blank=blank)
    Format_Content_Begin2(starttime=start_time0, text='开始将DataFrame文件转换成excel文件', blank=blank)
    Format_Content_End(starttime=start_time0, text='转化结束，文件保存在{}'.format(excelfile),
                       use_log=use_log, blank=blank)
    return


def Change_Csv_To_Multi_Excel(csvfile: str, csvname: str, excelfile: str, excelname: str, chunksize: int = 100000,
                              max_rows_excel: int = 1000000, use_log: my_log.MyLogger = None, blank: int = 0):
    """
    将保存的csv转换成excel，并且考虑到csv的大小，如果太大的csv自动转换成多个excel文件
    :param csvfile: str, csv文件路径
    :param csvname: str, csv文件名称，不能有后缀
    :param excelfile: str, excel文件路径
    :param excelname: str, excel文件名称，不能有后缀
    :param chunksize: int, 一次读取的行数，默认为10万行
    :param max_rows_excel: int, 每个excel文件最大行数，默认为100万行
    :param use_log: my_log.MyLogger, 日志对象
    :param blank: int, 空格个数，默认为0
    :return: 无
    """
    # 如果excel保存名称有后缀
    if '.xlsx' in excelname:
        # 如果有日志对象
        if use_log is not None:
            use_log.error(msg='excel文件名称不能有后缀，当前名称为{}'.format(excelname), blank=blank)
        raise ValueError('excel文件名称不能有后缀，当前名称为{}'.format(excelname))
    # 如果最大保存数量小于等于一次读取行数
    if max_rows_excel <= chunksize:
        # 如果有日志对象
        if use_log is not None:
            use_log.error(msg='最大保存数量小于等于一次读取行数，请检查', blank=blank)
            use_log.error(msg='最大保存数量为：{}'.format(max_rows_excel), blank=blank)
            use_log.error(msg='一次读取行数为：{}'.format(chunksize), blank=blank)
        raise ValueError('最大保存数量小于等于一次读取行数，请检查\n'
                         '最大保存数量为：{}\n'
                         '一次读取行数为：{}'.format(max_rows_excel, chunksize))
    start_time0 = Format_Content_Begin(text='开始转换csv文件到excel文件', use_log=use_log, blank=blank)
    # 如果有日志对象
    if use_log is not None:
        # 那么保存到日志中
        use_log.info(msg='csv文件路径：{}'.format(csvfile), blank=blank)
        use_log.info(msg='csv文件名称：{}'.format(csvname), blank=blank)
        use_log.info(msg='excel文件路径：{}'.format(excelfile), blank=blank)
        use_log.info(msg='excel文件名称：{}'.format(excelname), blank=blank)
        use_log.info(msg='开始统计csv文件总行数', blank=blank)
    # 如果没有日志对象
    else:
        print(' ' * blank + 'csv文件路径：{}'.format(csvfile))
        print(' ' * blank + 'csv文件名称：{}'.format(csvname))
        print(' ' * blank + 'excel文件路径：{}'.format(excelfile))
        print(' ' * blank + 'excel文件名称：{}'.format(excelname))
        print(' ' * blank + '开始统计csv文件总行数')

    # 初始化csv文件行数
    total_rows = 0
    # 设置打开文件名称
    csv_file_path = os.path.join(csvfile, csvname + '.csv')
    try:
        # 打开csv文件
        with open(csv_file_path, 'r', encoding='utf-8') as f:
            # 读取csv
            reader = csv.reader(f)
            # 跳过表头
            header = next(reader, None)
            # 统计数据行
            total_rows = sum(1 for row in reader)
    except Exception as e:
        # 如果有日志对象
        if use_log is not None:
            use_log.error(msg='csv文件打开失败，请检查', blank=blank)
            use_log.error(msg='打开位置：{}'.format(csv_file_path), blank=blank)
            use_log.error(msg='错误信息：{}'.format(str(e)), blank=blank)
        raise IOError('csv文件打开失败，请检查\n'
                      '打开位置：{}\n'
                      '错误信息：{}'.format(csv_file_path, str(e)))
    # 如果总行数为0
    if total_rows == 0:
        # 如果有日志对象
        if use_log is not None:
            use_log.error(msg='csv文件总行数为0，请检查', blank=blank)
            use_log.error(msg='csv文件路径：{}'.format(csvfile), blank=blank)
        raise ValueError('csv文件总行数为0，请检查\n'
                         'csv文件路径：{}'.format(csv_file_path))
    # 计算需要多少个Excel文件
    num_files = math.ceil(total_rows / max_rows_excel)
    # 如果有日志对象
    if use_log is not None:
        use_log.info(msg='csv文件总行数：{}'.format(total_rows), blank=blank)
        use_log.info(msg='分割Excel文件：{}'.format(num_files), blank=blank)
    # 如果没有日志对象
    else:
        print(' ' * blank + 'csv文件总行数：{}'.format(total_rows))
        print(' ' * blank + '分割Excel文件：{}'.format(num_files))
    # 读取原始数据
    csv_data = pd.read_csv(csv_file_path, chunksize=chunksize, low_memory=False)
    # 读取表头
    header_df = pd.read_csv(csv_file_path, nrows=0)
    # 设置表头列表
    header = header_df.columns.tolist()
    # 保存到多个Excel文件中
    Save_Data_To_Multi_Excel(data=csv_data, header=header, total_rows=total_rows, num_files=num_files,
                             excelfile=excelfile, excelname=excelname, chunksize=chunksize,
                             max_rows_excel=max_rows_excel, use_log=use_log, blank=blank)
    Format_Content_Begin2(starttime=start_time0, text='开始将csv文件转换成excel文件', blank=blank)
    Format_Content_End(starttime=start_time0, text='转化结束，文件保存在{}'.format(excelfile),
                       use_log=use_log, blank=blank)
    return


def Try_Except2(use_dict: dict, text: str, num: int = 1, blank: int = 0, use_log: my_log.MyLogger = None):
    """
    本函数用于进行运算并报错
    :param use_dict: dict, 分别包含product_id, savefile, savename
    :param text: str, 当前计算步骤
    :param num: int, 函数返回的结果个数
    :param blank: int, 空格个数
    :param use_log: my_log.MyLogger, 日志对象
    :return: 正常返回函数的结果，如果报错后，返回None
    """

    # 使用尝试的函数
    def decorator_func(func):
        # 本函数用于导入自定义传入的参数
        def wrapper(*args, **kwargs):
            start_time = datetime.datetime.now()
            try:
                # 正式调用函数
                f = func(*args, **kwargs)
            except Exception as e:
                # 如果函数只返回一个结果
                if num == 1:
                    f = None
                # 如果函数返回结果不止一个
                else:
                    f = tuple([None] * num)
                # 获取参数
                product_id = use_dict['product_id']
                savefile = use_dict['savefile']
                savename = use_dict['savename']
                print(RED + '报错：在计算{}时出现错误'.format(text) + END)
                print(RED + '内容：{}'.format(str(e)) + END)
                print(RED + '产品: {}'.format(product_id) + END)
                # 如果日志对象不为空
                if use_log is not None:
                    use_log.error(msg='报错：在计算{}时出现错误'.format(text))
                    use_log.error(msg='内容：{}'.format(str(e)))
                    use_log.error(msg='产品: {}'.format(product_id))
                # 调用报错保存函数
                Error_Save2(product_id=product_id, e=e, text=text,
                            savefile=savefile, savename=savename)
            end_time = datetime.datetime.now()
            print('{}: '.format(text) + CYAN
                  + '{}分{:.2f}秒'.format(int((end_time - start_time).total_seconds() / 60),
                                          (end_time - start_time).total_seconds() % 60) + END)
            return f

        return wrapper

    return decorator_func


def Try_Except4(use_id, text, num=1, use_log: my_log.MyLogger = None):
    """
    本函数用于进行运算并报错
    :param use_id: str, 产品ID
    :param text: str, 当前计算步骤
    :param num: int, 函数返回的结果个数
    :param use_log: my_log.MyLogger, 日志对象
    :return: 正常返回函数的结果，如果报错后，返回None
    """

    # 使用尝试的函数
    def decorator_func(func):
        # 本函数用于导入自定义传入的参数
        def wrapper(*args, **kwargs):
            start_time = datetime.datetime.now()
            try:
                # 正式调用函数
                f = func(*args, **kwargs)
            except Exception as e:
                # 如果函数只返回一个结果
                if num == 1:
                    f = None
                # 如果函数返回结果不止一个
                else:
                    f = tuple([None] * num)
                print(RED + '报错：在计算{}时出现错误'.format(text) + END)
                print(RED + '内容：{}'.format(str(e)) + END)
                print(RED + '产品: {}'.format(use_id) + END)
                # 如果日志对象不为空
                if use_log is not None:
                    use_log.error(msg='报错：在计算{}时出现错误'.format(text))
                    use_log.error(msg='内容：{}'.format(str(e)))
                    use_log.error(msg='产品: {}'.format(product_id))
            end_time = datetime.datetime.now()
            print('{}: '.format(text) + CYAN
                  + '{}分{:.2f}秒'.format(int((end_time - start_time).total_seconds() / 60),
                                          (end_time - start_time).total_seconds() % 60) + END)
            return f

        return wrapper

    return decorator_func


def Error_Save2(product_id, e, text='', savefile=r'./', savename='错误信息'):
    """
    对运行过程中发生的错误进行保存
    :param product_id: str, 产品ID
    :param e: Exception, 错误信息
    :param text: str, 错误信息
    :param savefile: str, 错误信息保存的文件夹
    :param savename: str, 错误信息保存的文件名称
    :return: 错误列表
    """
    # 设置报错字典
    error_dict = {'product_id': product_id,
                  '报错位置': text,
                  '报错内容': str(e)}
    # 设置当前序号
    use_error_count = next(error_count)
    # 将结果转化到DataFrame格式
    result = pd.DataFrame([error_dict], index=[use_error_count])
    # 保存多次CSV
    Save_Multi_Csv(save_count=error_count, save_data=result, savefile=savefile, savename=savename)
    return


def Return_Empty_Result(columns_list: list, Is_Series: bool = False, index_name: str = None):
    """
    返回空结果
    :param columns_list: list, 列名列表
    :param Is_Series: bool, 是否是Series格式，默认不是Series，而是DataFrame
    :param index_name: str, index的名称
    :return: DataFrame, 空结果
    """
    # 如果是Series格式
    if Is_Series:
        # 返回空Series
        return pd.Series(dtype='float', name=columns_list[0])
    # 如果是DataFrame格式
    else:
        # 初始化结果
        result = pd.DataFrame(columns=columns_list)
        # 如果index不为空
        if index_name is not None:
            # 设置index的名称
            result.index.name = index_name
        # 返回空DataFrame
        return result


def Save_Value(save_file: str, save_name: str, save_list: list = None, save_statement: str = None, sign: str = '-',
               num: int = 40, blank: int = 0, show: bool = True, use_log: my_log.MyLogger = None):
    """
    保存变量到文件
    :param use_log:
    :param save_file: str, 文件路径
    :param save_name: str, 文件名称
    :param save_list: list, 保存的变量列表
    :param save_statement: str, 保存的说明
    :param sign: str, 展示符号
    :param num: int, 展示符号的数量
    :param blank: int, 前面空格数量
    :param show: bool, 是否展示说明内容
    :param use_log: my_log.MyLogger, 日志对象
    :return: 无
    """
    # 获取当前日期和时间
    operatedate = datetime.datetime.now().strftime('%Y年%m月%d日')
    operatetime = datetime.datetime.now().strftime('%H时%M分%S秒')
    # 如果说明没有写
    if save_statement is None:
        # 设置默认说明
        save_statement = '无说明'
    # 判断文件是否存在
    if not os.path.exists(save_file):
        # 创建文件
        os.makedirs(save_file)
    # 打开文件
    with open(os.path.normpath(os.path.join(save_file, save_name)), 'wb') as f:
        # 保存相应数据到文件中
        pk.dump(operatedate, f)
        pk.dump(operatetime, f)
        pk.dump(save_statement, f)
        # 对保存的数据列表开始循环
        for savedata in save_list:
            # 保存数据
            pk.dump(savedata, f)
        # 关闭文件
        f.close()
    # 如果展示
    if show:
        print('\n' + ' ' * blank + sign * num)
        print(' ' * blank + GREEN + '已保存成功' + END)
        print(' ' * blank + '保存路径：' + CYAN + '{}'.format(save_file) + END)
        print(' ' * blank + '保存名称：' + CYAN + '{}'.format(save_name) + END)
        print(' ' * blank + '保存数量：' + CYAN + '{}'.format(len(save_list)) + END)
        print(' ' * blank + '保存描述：' + CYAN + '{}'.format(save_statement) + END)
        print(' ' * blank + '本次存储日期：' + CYAN + '{}'.format(operatedate) + END)
        print(' ' * blank + '本次存储时间：' + CYAN + '{}'.format(operatetime) + END)
        print(' ' * blank + sign * num)
    # 如果有日志对象
    if use_log is not None:
        # 保存到里面
        use_log.logger.info(msg=' ' * blank + sign * num)
        use_log.logger.info(msg=' ' * blank + '已保存成功')
        use_log.logger.info(msg=' ' * blank + '保存路径：{}'.format(save_file))
        use_log.logger.info(msg=' ' * blank + '保存名称：{}'.format(save_name))
        use_log.logger.info(msg=' ' * blank + '保存数量：{}'.format(len(save_list)))
        use_log.logger.info(msg=' ' * blank + '保存描述：{}'.format(save_statement))
        use_log.logger.info(msg=' ' * blank + sign * num)
    return


def Load_Value(save_file: str, save_name: str, save_num: int = 1, blank: int = 0, sign: str = '-', num2: int = 40,
               show: bool = True, use_log: my_log.MyLogger = None, error_log: my_log.MyLogger = None) -> list:
    """
    本函数用于读取之前数据结果
    :param save_file: str, 读取文件路径
    :param save_name: str, 文件名称
    :param save_num: int, 读取的有用数据数量
    :param blank: int, 空格数量
    :param sign: 具体符号样式，默认为-
    :param num2: int, 符号的数量
    :param show: bool, 是否展示文字内容，默认为展示
    :param use_log: my_log.MyLogger, 日志对象
    :param error_log: my_log.MyLogger, 错误日志对象
    :return: 返回结果result，result是读取结果，是一个列表list
    """
    # 初始化读取结果
    result = []
    # 检查结尾是否有/
    if save_file[-1] != '/':
        # 补上/
        save_file = save_file + '/'
    try:
        # 打开已有的文件
        with open(os.path.normpath(os.path.join(save_file, save_name)), 'rb') as f:
            # 得到之前保存的日期和时间
            save_date = pk.load(f)
            save_time = pk.load(f)
            save_statement = pk.load(f)
            # 对读取的数据数量进行循环
            for i in range(save_num):
                # 依次增加读取结果
                result.append(pk.load(f))
            f.close()
            # 如果展示文字内容
            if show:
                print('\n' + ' ' * blank + sign * num2)
                print(' ' * blank + GREEN + '已经读取完成' + END)
                print(' ' * blank + '读取路径：' + CYAN + '{}'.format(save_file) + END)
                print(' ' * blank + '读取文件：' + CYAN + '{}'.format(save_name) + END)
                print(' ' * blank + '读取数量：' + CYAN + '{}'.format(len(result)) + END)
                print(' ' * blank + '读取描述：' + CYAN + '{}'.format(save_statement) + END)
                print(' ' * blank + '之前存储日期：' + CYAN + '{}'.format(save_date) + END)
                print(' ' * blank + '之前存储时间：' + CYAN + '{}'.format(save_time) + END)
                print(' ' * blank + sign * num2)
            # 如果有日志对象
            if use_log is not None:
                # 保存到里面
                use_log.logger.info(msg=' ' * blank + sign * num2)
                use_log.logger.info(msg=' ' * blank + '已经读取完成')
                use_log.logger.info(msg=' ' * blank + '读取路径：{}'.format(save_file))
                use_log.logger.info(msg=' ' * blank + '读取文件：{}'.format(save_name))
                use_log.logger.info(msg=' ' * blank + '读取数量：{}'.format(len(result)))
                use_log.logger.info(msg=' ' * blank + '读取描述：{}'.format(save_statement))
                use_log.logger.info(msg=' ' * blank + '之前存储日期：' + CYAN + '{}'.format(save_date))
                use_log.logger.info(msg=' ' * blank + '之前存储时间：' + CYAN + '{}'.format(save_time) + END)
                use_log.logger.info(msg=' ' * blank + sign * num2)
            return result
    except Exception as e:
        # 如果是没有找到读取文件
        if type(e).__name__ == 'FileNotFoundError':
            print(RED + ' ' * blank + '报错：没有找到需要读取的文件，请检查' + END)
            print(RED + ' ' * blank + '      读取路径：{}'.format(save_file) + END)
            print(RED + ' ' * blank + '      读取文件：{}'.format(save_name) + END)
            # 如果有日志对象
            if use_log is not None:
                # 保存到里面
                use_log.logger.error(msg=' ' * blank + '没有找到需要读取的文件，请检查')
                use_log.logger.error(msg=' ' * blank + '读取路径：{}'.format(save_file))
                use_log.logger.error(msg=' ' * blank + '读取文件：{}'.format(save_name))
            # 如果有错误日志对象
            if error_log is not None:
                # 保存到里面
                error_log.logger.error(msg=' ' * blank + '没有找到需要读取的文件，请检查')
                error_log.logger.error(msg=' ' * blank + '读取路径：{}'.format(save_file))
                error_log.logger.error(msg=' ' * blank + '读取文件：{}'.format(save_name))
        # 如果是读取的内容过多
        elif type(e).__name__ == 'EOFError':
            print(RED + ' ' * blank + '需要读取的参数数量超过存储数量，请检查' + END)
            print(RED + ' ' * blank + '读取路径：{}'.format(save_file) + END)
            print(RED + ' ' * blank + '读取文件：{}'.format(save_name) + END)
            print(RED + ' ' * blank + '读取数量：{}'.format(save_num) + END)
            print(RED + ' ' * blank + '存储数量：{}'.format(i + 1) + END)
            # 如果有日志对象
            if use_log is not None:
                # 保存到里面
                use_log.logger.error(msg=' ' * blank + '需要读取的参数数量超过存储数量，请检查')
                use_log.logger.error(msg=' ' * blank + '读取路径：{}'.format(save_file))
                use_log.logger.error(msg=' ' * blank + '读取文件：{}'.format(save_name))
                use_log.logger.error(msg=' ' * blank + '读取数量：{}'.format(save_num))
                use_log.logger.error(msg=' ' * blank + '存储数量：{}'.format(i + 1))
            # 如果有错误日志对象
            if error_log is not None:
                # 保存到里面
                error_log.logger.error(msg=' ' * blank + '需要读取的参数数量超过存储数量，请检查')
                error_log.logger.error(msg=' ' * blank + '读取路径：{}'.format(save_file))
                error_log.logger.error(msg=' ' * blank + '读取文件：{}'.format(save_name))
                error_log.logger.error(msg=' ' * blank + '读取数量：{}'.format(save_num))
                error_log.logger.error(msg=' ' * blank + '存储数量：{}'.format(i + 1))
        # 如果是其他报错
        else:
            print(RED + ' ' * blank + '出现了其他错误类型，请检查' + END)
            print(RED + ' ' * blank + '读取路径：{}'.format(save_file) + END)
            print(RED + ' ' * blank + '读取文件：{}'.format(save_name) + END)
            print(RED + ' ' * blank + '报错内容：{}'.format(e) + END)
            # 如果有日志对象
            if use_log is not None:
                # 保存到里面
                use_log.logger.error(msg=' ' * blank + '出现了其他错误类型，请检查')
                use_log.logger.error(msg=' ' * blank + '读取路径：{}'.format(save_file))
                use_log.logger.error(msg=' ' * blank + '读取文件：{}'.format(save_name))
                use_log.logger.error(msg=' ' * blank + '报错内容：{}'.format(e))
            # 如果有日志对象
            if error_log is not None:
                # 保存到里面
                error_log.logger.error(msg=' ' * blank + '出现了其他错误类型，请检查')
                error_log.logger.error(msg=' ' * blank + '读取路径：{}'.format(save_file))
                error_log.logger.error(msg=' ' * blank + '读取文件：{}'.format(save_name))
                error_log.logger.error(msg=' ' * blank + '报错内容：{}'.format(e))
        # 退出程序
        input(RED + '      有错误，请检查' + END)
        # 退出程序
        sys.exit(1)


def Format_Content_Begin(text: str = '数据读取', use_log: my_log.MyLogger = None,
                         sign: str = '-', num: int = 40, blank: int = 0, start: bool = False) -> datetime.datetime:
    """
    操作开始的文字输出内容
    :param text: str, 操作统称
    :param use_log: MyLogger, 日志对象
    :param sign: str, 具体符号样式，默认为-
    :param num: num, 符号的数量，默认是40个
    :param blank: int, 前面空格个数，默认为0
    :param start: bool, 默认为True，影响最开始文字
    :return: starttime, datetime, 操作开始时间
    """
    # 设置操作时间
    starttime = datetime.datetime.now()
    # 设置操作时间的中文格式
    starttime_date = starttime.strftime('%Y年%m月%d日')
    starttime_time = starttime.strftime('%H时%M分%S秒')
    # 如果有开始两个字
    if start:
        # 设置文字内容
        msg = '开始{}'.format(text)
    # 如果没有
    else:
        # 设置文字内容
        msg = '{}'.format(text)
    # 如果有日志对象
    if use_log is not None:
        use_log.info(msg=' ' * blank + sign * num)
        use_log.info(msg=msg, blank=blank)
    # 如果没有日志对象
    else:
        print('\n' + ' ' * blank + sign * num)
        print(' ' * blank + msg)
    print(' ' * blank + '操作日期：' + CYAN + '{}'.format(starttime_date) + END)
    print(' ' * blank + '操作时间：' + CYAN + '{}'.format(starttime_time) + END)
    return starttime


def Format_Content_Begin2(starttime, text='数据读取', sign='-', num=40, blank=0, start=False,
                          use_log: my_log.MyLogger = None):
    """
    操作指定开始时间的文字输出内容
    :param starttime: datetime.datetime.now格式，开始时间
    :param text: 操作统称
    :param sign: 具体符号样式，默认为-
    :param num: 符号的数量，默认是40个
    :param blank: 前面空格个数，默认为0
    :param start: bool, 默认为True，影响最开始文字
    :param use_log: my_log.MyLogger, 日志对象
    :return: starttime, datetime, 操作开始时间
    """
    # 设置操作时间的中文格式
    starttime_date = starttime.strftime('%Y年%m月%d日')
    starttime_time = starttime.strftime('%H时%M分%S秒')
    # 如果有日志对象
    if use_log is not None:
        use_log.info(msg=sign * num, blank=blank)
        # 如果有开始两个字
        if start:
            use_log.info(msg='开始{}'.format(text), blank=blank)
        # 如果没有
        else:
            use_log.info(msg='{}'.format(text), blank=blank)
        use_log.info(msg='操作日期：{}'.format(starttime_date), blank=blank)
        use_log.info(msg='操作时间：{}'.format(starttime_time), blank=blank)
    # 如果没有日志对象
    else:
        print('\n' + ' ' * blank + sign * num)
        # 如果有开始两个字
        if start:
            print(' ' * blank + '开始{}'.format(text))
        # 如果没有
        else:
            print(' ' * blank + '{}'.format(text))
        print(' ' * blank + '操作日期：' + CYAN + '{}'.format(starttime_date) + END)
        print(' ' * blank + '操作时间：' + CYAN + '{}'.format(starttime_time) + END)
    return


def Format_Content_End(starttime: datetime.datetime, text: str = '数据读取', use_log: my_log.MyLogger = None,
                       log_type: str = None, sign: str = '-', num: int = 40, blank: int = 0,
                       endtext: bool = False):
    """
    操作结束的文字输出内容
    :param starttime: datetime.datetime.now格式，开始时间
    :param text: str, 操作统称
    :param use_log: MyLogger, 日志对象
    :param log_type: str, 日志类型，info、warning、error、None，默认为None
    :param sign: 具体符号样式，默认为-
    :param num: int, 符号的数量
    :param blank: 前面空格个数，默认为0
    :param endtext: bool, 判断最后是否有完成两个字
    :return: endtime, datetime, 操作结束时间
    """
    # 设置操作时间
    endtime = datetime.datetime.now()
    # 设置操作时间的中文格式
    endtime_date = endtime.strftime('%Y年%m月%d日')
    endtime_time = endtime.strftime('%H时%M分%S秒')
    # 设置用时
    msg2 = '用时：{}分{:.2f}秒'.format(int((endtime - starttime).total_seconds() / 60),
                                      (endtime - starttime).total_seconds() % 60)
    # 如果文字里没有完成
    if endtext:
        # 设置文字
        msg = '{}完成'.format(text)
    # 如果文字里没有
    else:
        # 设置文字
        msg = '{}'.format(text)
    # 如果输出类型是空或者info
    if log_type is None or log_type == 'info':
        # 如果有日志对象
        if use_log is not None:
            use_log.info(msg=msg, blank=blank)
            use_log.logger.info(msg=' ' * blank + msg2)
            use_log.logger.info(msg=' ' * blank + sign * num)
        # 如果没有日志对象
        else:
            # 那么直接输出
            print(' ' * blank + GREEN + msg + END)
    # 如果输出类型为警告
    elif log_type == 'warning':
        # 如果有日志对象
        if use_log is not None:
            use_log.warning(msg=msg, blank=blank)
            use_log.logger.warning(msg=' ' * blank + msg2)
            use_log.logger.warning(msg=' ' * blank + sign * num)
        # 如果没有日志对象
        else:
            print(' ' * blank + YELLOW + msg + END)
    # 如果输出类型为错误
    elif log_type == 'error':
        # 如果有日志对象
        if use_log is not None:
            use_log.error(msg=msg, blank=blank)
            use_log.logger.error(msg=' ' * blank + msg2)
            use_log.logger.error(msg=' ' * blank + sign * num)
        # 如果没有日志对象
        else:
            print(' ' * blank + RED + msg + END)
    # 如果输出类型为其他
    else:
        use_log.logger.error(msg='Format_Content_End的log_type参数输入错误，请检查，当前输出为{}'.format(log_type))
        raise ValueError('Format_Content_End的log_type参数输入错误，请检查，当前输出为{}'.format(log_type))
    print(' ' * blank + '完成日期：' + CYAN + '{}'.format(endtime_date) + END)
    print(' ' * blank + '完成时间：' + CYAN + '{}'.format(endtime_time) + END)
    print(' ' * blank + '消耗时间：' + CYAN
          + '{}分{:.2f}秒'.format(int((endtime - starttime).total_seconds() / 60),
                                  (endtime - starttime).total_seconds() % 60) + END)
    print(' ' * blank + sign * num + '\n')
    return endtime - starttime


def FileCheck(filepath: str, blank: int = 0):
    """
    检查是否有指定路径的文件夹，如果没有，则创建一个
    :param filepath: str, 文件路径，最后不加\
    :param blank: int, 空格数量
    :return: 无
    """
    # 如果最后两个是{}
    if filepath[-2:] == '{}':
        # 如果不存在文件夹，需要去掉最后{}影响
        if not os.path.exists(filepath[:-2]):
            # 创建文件夹
            os.makedirs(filepath)
            print(' ' * blank + YELLOW + '不存在指定路径' + END)
            print(' ' * blank + '输入原路径：' + YELLOW + '{}'.format(filepath) + END)
            print(' ' * blank + '创建新文件：' + GREEN + '创建成功' + END)
    # 如果最后不是{}
    else:
        # 如果不存在文件夹
        if not os.path.exists(filepath):
            # 创建文件夹
            os.makedirs(filepath)
            print(' ' * blank + YELLOW + '不存在指定路径' + END)
            print(' ' * blank + '输入原路径：' + YELLOW + '{}'.format(filepath) + END)
            print(' ' * blank + '创建新文件：' + GREEN + '创建成功' + END)
    return


def SaveFileCheck(pathname: str, filename: str, filetype: str = '.xlsx',
                  blank: int = 0, show: bool = False):
    """
    对读取或者写入的文件进行检查并完善，默认文件后缀名为.xlsx
    :param pathname: str, 文件路径，最后不加\
    :param filename: str, 文件名称，可以不加.xlsx，也可以加.xlsx
    :param filetype: str, 文件名称后缀，默认为.xlsx，后续可以根据实际情况修改为.sql或者.docx
    :param blank: int, 空格数量
    :param show: bool, 是否输出文字内容，默认为不输出
    :return: result_path和result_file
            result_path，是经过处理后的文件路径，最后格式为\...\{}
            result_file，是经过处理后的excel文件，最后格式为.xlsx
    """
    # 如果输入的是当前文件夹路径
    if pathname == r'.\\' or pathname == r'./':
        # 那么添加上结果
        result_path = pathname + '{}'
    # 如果是已经添加过的，那么直接跳过
    elif pathname == r'.\\{}':
        # 那么直接设置结果就是这个
        result_path = pathname
    # 如果不是当前文件夹路径
    else:
        # 检查文件夹，如果不存在就创建新文件
        FileCheck(filepath=pathname)
        # 如果路径最后三位不是这个结果
        if pathname[-3:] != '\{}':
            # 那么添加上
            result_path = pathname + '\{}'
        # 如果是
        else:
            # 直接赋值
            result_path = pathname
    # 如果文件最后几位不是固定的文件类型格式
    if filename[-len(filetype):] != filetype:
        # 那么加上固定的文件类型格式
        result_file = filename + filetype
    # 如果是
    else:
        # 直接赋值
        result_file = filename
    # 如果需要输出
    if show:
        print(' ' * blank + '调整后路径：' + CYAN + '{}'.format(result_path) + END)
        print(' ' * blank + '调整后文件：' + CYAN + '{}'.format(result_file) + END)
    return result_path, result_file


def Write_Formatted_Excel(df: pd.DataFrame, writer: pd.ExcelWriter, sheet_name: str, startrow: int = 0,
                          startcol: int = 0, header: bool = True, speed_up: bool = False,
                          if_sheet_exists: str = 'overlay', special_date_list: list = None,
                          special_num_list: list = None, date_format: str = 'yyyy-mm-dd',
                          datetime_format: str = 'yyyy-mm-dd hh:mm:ss', numeric_format: str = '#,##0.00',
                          numeric_special_format: str = '#,##0', mode: str = 'a') -> None:
    """
    将DataFrame写入Excel并自动格式化日期和数值列
    :param df: DataFrame, 要写入的DataFrame
    :param writer: ExcelWriter, 写入的ExcelWriter
    :param sheet_name: str, 工作表名称
    :param startrow: int, 起始行号(0-based)
    :param startcol: int, 起始列号(0-based)
    :param header: bool, 是否写入表头，默认True
    :param speed_up: bool, 是否加速写入，默认False
    :param if_sheet_exists: str, 工作表存在时的处理方式
    :param special_date_list: list, 特殊日期列名列表，默认日期格式为'yyyy-mm-dd hh:mm:ss'
    :param special_num_list: list, 特殊数值列名列表，默认数值格式为'#,##0'
    :param date_format: str, 日期列的格式字符串, 默认'yyyy-mm-dd'
    :param datetime_format: str, 日期时间列的格式字符串, 默认'yyyy-mm-dd hh:mm:ss'
    :param numeric_format: str, 数值列的格式字符串，默认'#,##0'
    :param numeric_special_format: str, 特殊数值列的格式字符串，默认'#,##0'
    :param mode: str, 文件模式('a'追加, 'w'写入)
    :return: None
    """
    # 如果没有特殊列名列表
    if special_date_list is None:
        # 初始化为空列表
        special_date_list = []

    # 获取工作簿和工作表
    workbook = writer.book
    worksheet = writer.sheets[sheet_name]

    # 复制使用的数据
    use_df = df.copy()
    # 初始化一个字典
    format_dict = {}

    # 遍历数据列
    for col_idx, col_name in enumerate(use_df.columns):
        # print(col_idx, col_name)
        # 获取当前列在DataFrame中的实际数据
        col_data = use_df[col_name] if not isinstance(use_df.columns, pd.MultiIndex) else use_df.iloc[:, col_idx]
        # 获取没有空值的结果，避免有空值数据参与计数，影响格式判断
        use_col_data = col_data.dropna()
        # 如果都是空值，则跳过
        if len(use_col_data) == 0:
            # 添加到字典
            format_dict[col_idx] = 'other_col'
            continue

        """
        判断是否为日期格式
        """
        # 如果列名列表的格式为datetime[64]，则认为是日期列
        if pd.api.types.is_datetime64_any_dtype(col_data.dtype):
            # 设置日期格式判断为True
            is_date_col = True
            # 添加到字典里
            format_dict[col_idx] = 'is_date_col'
            # 不在循环
            continue
        # 如果不是，则尝试转化日期格式
        else:
            # 默认日期格式判断为False
            is_date_col = False
            try:
                # 如果是特殊日期
                if col_name in special_date_list:
                    # 修改转化的格式
                    date_series = pd.to_datetime(use_col_data, errors='coerce', format='%Y-%m-%d %H:%M:%S')
                # 如果不是特殊日期
                else:
                    # 尝试转化为日期格式
                    date_series = pd.to_datetime(use_col_data, errors='coerce', format='%Y-%m-%d')
                # 判断转化比率
                conversion_rate = date_series.notna().sum() / use_col_data.notna().sum()
                # 90%以上的值能转换则认为日期列
                if conversion_rate > 0.9:
                    # 设置日期格式为True
                    is_date_col = True
                    # 添加到字典里
                    format_dict[col_idx] = 'is_date_col'
                    # 如果是特殊日期
                    if col_name in special_date_list:
                        # 并且转化为日期时间格式
                        use_df.iloc[:, col_idx] = pd.to_datetime(use_df.iloc[:, col_idx], errors='coerce',
                                                                 format='%Y-%m-%d %H:%M:%S')
                    # 如果不是特殊日期
                    else:
                        # 并且转化为日期格式
                        use_df.iloc[:, col_idx] = pd.to_datetime(use_df.iloc[:, col_idx], errors='coerce',
                                                                 format='%Y-%m-%d')
                    # 不再继续循环
                    continue
            except:
                pass

        """
        判断是否为数值格式
        """
        # 如果列名列表的格式为number，则认为是数值列
        if np.issubdtype(col_data.dtype, np.number):
            # 设置数值格式为True
            is_num_col = True
            # 添加到字典
            format_dict[col_idx] = 'is_num_col'
        # 如果不是数值格式
        else:
            # 检测数值格式，默认数值格式为False
            is_num_col = False
            try:
                # 处理可能存在的千分位逗号
                clean_data = use_col_data.astype(str).str.replace(',', '')
                # 尝试转化为数值
                num_series = pd.to_numeric(clean_data, errors='coerce')
                # 判断转化比率
                conversion_rate = num_series.notna().sum() / col_data.notna().sum()
                # 90%以上的值能转换则认为数值列
                if conversion_rate > 0.9:
                    # 设置数值格式为True
                    is_num_col = True
                    # 添加到字典
                    format_dict[col_idx] = 'is_num_col'
                    # 获取没有千分位参与的结果
                    clean_data2 = use_df.iloc[:, col_idx].astype(str).str.replace(',', '')
                    # 直接转化数据
                    use_df.iloc[:, col_idx] = pd.to_numeric(clean_data2, errors='coerce')
                    # 不再继续循环
                    continue
            except:
                pass

        """
        以上都不是
        """
        # 添加到字典
        format_dict[col_idx] = 'other_col'

    # 计算索引列数
    # 如果是多重索引，则索引列数为多重索引的层数，如果不需要输入索引，则索引列数为0
    index_cols = use_df.index.nlevels

    # 写入DataFrame到指定位置
    use_df.to_excel(excel_writer=writer, sheet_name=sheet_name, startrow=startrow, startcol=startcol, index=True,
                    header=header)
    # 如果是加速，那么不处理格式问题
    if speed_up:
        return

    # 计算数据区域的起始位置
    # 如果有多重列名，则开始的行数需要增加上对应的层数
    # 这里需要注意，如果有多重索引，DataFrame的在Excel里会增加一行空白行
    data_start_row = startrow + (use_df.columns.nlevels + 1 if isinstance(use_df.columns, pd.MultiIndex) else 1)
    data_start_col = startcol + index_cols

    # 遍历数据列
    for col_idx, col_name in enumerate(use_df.columns):
        # 获取当前列在Excel中的位置
        excel_col = data_start_col + col_idx
        # 转换为1-based，即在Excel中的列名英文字母
        col_letter = openpyxl.utils.get_column_letter(excel_col + 1)
        try:
            # 如果既不是数值格式也不是日期格式，是其他类型
            if format_dict[col_idx] == 'other_col':
                # 跳过
                continue
        except Exception as e:
            print(e)
        # 如果有一个命中，说明需要遍历行来设置格式
        # 遍历数据行
        for row_idx in range(len(use_df)):
            # 计算Excel行号(1-based), 并获取单元格对象
            excel_row = data_start_row + row_idx + 1
            # 得到单元格对象的位置
            cell = worksheet["{}{}".format(col_letter, excel_row)]
            # 如果是日期格式
            if format_dict[col_idx] == 'is_date_col':
                # 如果是特殊列表
                if col_name in special_date_list:
                    # 设置单元格格式为yyyy-mm-dd hh:mm:ss
                    cell.number_format = datetime_format
                # 如果没有特殊设置
                else:
                    # 设置单元格格式
                    cell.number_format = date_format
            # 如果是日期格式
            if format_dict[col_idx] == 'is_num_col':
                # 如果是特殊列表
                if col_name in special_num_list:
                    # 设置单元格格式为#,##0
                    cell.number_format = numeric_special_format
                # 如果没有特殊设置
                else:
                    # 设置单元格格式
                    cell.number_format = numeric_format
    return


def Saves_DataFrames_To_Excel(savepath: str, savename: str, savedata: dict, sheet_name: str = '数据',
                              speed_up: bool = False, special_date_dict: dict[list] = None,
                              special_num_dict: dict[list] = None, move_col: bool = False, inplace: bool = False,
                              num: int = 40, blank: int = 0, use_log: my_log.MyLogger = None):
    """
    本程序用于存储多个DataFrame到Excel中
    :param use_log: 
    :param savepath: str, 保存路径
    :param savename: str, 保存名称
    :param savedata: dict, key值是数据名称name，value值是元组，第一个是数据说明statement，第二个是保存的dataframe，
    :param sheet_name: str, 本次保存保存数据的sheet页名称
    :param speed_up: bool, 是否加速写入，默认False, 加速模式下不进行格式化处理
    :param special_date_dict: dict, key值是数据名称name，value值是日期列名列表，默认日期格式为'yyyy-mm-dd hh:mm:ss'
    :param special_num_dict: dict, key值是数据名称name，value值是数值列名列表，默认数值格式为'#,##0'
    :param move_col: bool, 是否横向移动存储，如果是False, 那么纵行排列，如果是True, 那么横向排列，默认纵向排列
    :param inplace: Boolean, 如果之前已经存在的文件，是否替换掉
    :param num: int, 符号的数量
    :param blank: int, 空格数量
    :param use_log: my_log.MyLogger, 日志记录器
    :return: 无
    """
    # 记录开始时间
    begintime = Format_Content_Begin(text='保存{}到Excel'.format(sheet_name), num=num, blank=blank, use_log=use_log)
    # 检查Excel的路径与文件名，并调整格式，改成用"\{}"和".xlsx"结尾
    savepath_1, savename_1 = SaveFileCheck(pathname=savepath, filename=savename)
    # 设置调整好的文件全拼
    filename = savepath_1.format(savename_1)
    print(' ' * blank + '保存数据表名：' + YELLOW + '{}'.format(sheet_name) + END)
    print(' ' * blank + '保存文件地址：' + YELLOW + '{}'.format(savepath) + END)
    print(' ' * blank + '保存文件名称：' + YELLOW + '{}'.format(savename) + END)
    print(' ' * blank + '是否格式处理：' + YELLOW + '{}'.format('是' if not speed_up else '否') + END)

    # 如果有日志对象
    if use_log is not None:
        use_log.logger.info(' ' * blank + '保存数据表名：{}'.format(sheet_name))
        use_log.logger.info(' ' * blank + '保存文件地址：{}'.format(savepath))
        use_log.logger.info(' ' * blank + '保存文件名称：{}'.format(savename))
        use_log.logger.info(' ' * blank + '是否格式处理：{}'.format('是' if not speed_up else '否'))
    # 如果没有日期格式字典
    if special_date_dict is None:
        # 初始化为空值
        special_date_dict = {key: [] for key in savedata.keys()}
    # 如果不为空
    else:
        # 遍历所有数据名称
        for key in savedata.keys():
            # 如果没有设置日期格式
            if key not in special_date_dict.keys():
                # 则初始化为空列表
                special_date_dict[key] = []
    # 如果没有数值格式字典
    if special_num_dict is None:
        # 初始化为空值
        special_num_dict = {key: [] for key in savedata.keys()}
    # 如果有数值格式字典
    else:
        # 遍历所有数据名称
        for key in savedata.keys():
            # 如果没有设置数值格式
            if key not in special_num_dict.keys():
                # 则初始化为空列表
                special_num_dict[key] = []

    # 设置是否要写入免责声明的开关，默认需要写入免责声明
    switch = True
    # 创建一个空的DataFrame
    nan_excel = pd.DataFrame()
    # 如果写入的文件存在，并且不替换
    if os.path.exists(filename) and not inplace:
        print(' ' * blank + YELLOW + '在原有文件基础上续写' + END)
        # 读取相关文件
        workbook = openpyxl.load_workbook(filename=filename)
        # 读取所有的sheet页名称
        sheetname = workbook.sheetnames
        # 如果工作簿里有免责声明页
        if '免责声明' in workbook.sheetnames:
            # 判断为否，不需要操作
            switch = False
        # 如果工作簿里没有免责声明页
        else:
            # 创建读取对象，并且选择添加模式
            writer = pd.ExcelWriter(filename, engine='openpyxl', mode='a')
            # 添加空白的免责声明页
            nan_excel.to_excel(excel_writer=writer, sheet_name='免责声明')
            # 列表添加免责声明
            sheetname.append('免责声明')
        print(' ' * blank + '已有sheet名称：' + YELLOW + '{}'.format(sheetname) + END)
        # 如果需要设置的新sheet页名称在原有列表里
        if sheet_name in sheetname:
            print(RED + '报错：保存{}的数据时出现问题，请检查'.format(sheet_name) + END)
            print(RED + '原因：之前文件已存在相同的sheet页名称，请更换' + END)
            print(RED + '      重复名称为{}'.format(sheet_name) + END)
            input(RED + '      有错误，请检查' + END)
            # 退出程序
            sys.exit(1)
    # 如果写入的文件不存在或者需要替换
    else:
        print(' ' * blank + YELLOW + '创建新文件，如果有原文件则覆盖' + END)
        # 创建新的文件，并且设置免责声明页
        nan_excel.to_excel(filename, sheet_name='免责声明')
        # 如果需要录入免责声明
        if switch:
            print(' ' * blank + '开始完善免责声明')
            # 重新读取创建的文档，这次可以把免责声明加上
            workbook = openpyxl.load_workbook(filename=filename)
            # 选择免责声明的sheet页
            worksheet = workbook['免责声明']
            # 创建免责声明页的内容
            string1 = '法律声明'
            # 按照每句话拆分法律声明内容
            stringlist = [
                '1.本报表为付费订阅资料，未经联信智评数字科技有限公司（本公司）同意，任何人不得将本报表（包括报表内的任何一部分数据）以任何形式提供给本公司指定接收客户以外的第三人，否则本公司有权追究其法律责任。\n',
                '2.本报表仅供本公司指定客户使用。本公司不因接收人收到本报表而视其为客户。\n',
                '3.本报表信息均获取自本公司认为准确、可靠的来源，但本公司不对该等信息的完整性和准确性附带任何形式的保证。本报表提供的所有数据信息均已在相关平台公开，本公司以客观中立的身份对数据信息进行收集整理，并对所有信息无任何倾向性说明。\n',
                '4.本报表仅供客户参考使用，所提供的数据不能构成参阅方作出某种决策的操作建议，本公司不对任何人因使用所提供数据而产生的后果承担责任。\n',
                '5.本报表不得视为联信智评对客户的任何担保承诺，对于报告导致的任何直接的或者间接的投资盈亏等后果，联信智评不承担任何责任。\n',
                '6.本报表版权归本公司所有，任何机构和个人未经本公司书面许可不得以任何形式翻版、复制、刊登、发表、篡改或引用等。\n',
                '7.本公司对所提供的数据拥有最终解释权，本公司未授权任何单位或个人对相关数据作任何解释或说明。\n']
            # 初始化string2
            string2 = ''
            # 循环添加string2的内容
            for string in stringlist:
                string2 = string2 + string
            try:
                # 合并单元格
                worksheet.merge_cells('B5:P6')
                worksheet.merge_cells('B7:P24')
                # 赋值
                worksheet.cell(row=5, column=2, value=string1)
                worksheet.cell(row=7, column=2, value=string2)

                # 设置string1格式
                # 这是字体格式，字号24，颜色黑色
                worksheet.cell(row=5, column=2).font = openpyxl.styles.Font(size=24, bold=True)
                # 这是对齐方式，上下和左右居中
                worksheet.cell(row=5, column=2).alignment = openpyxl.styles.Alignment(horizontal='center',
                                                                                      vertical='center')

                # 设置string2格式
                # 这是字体格式，字号24，颜色黑色
                worksheet.cell(row=7, column=2).font = openpyxl.styles.Font(size=14, bold=False)
                # 这是对齐方式，上下居中，左右靠左
                worksheet.cell(row=7, column=2).alignment = openpyxl.styles.Alignment(horizontal='left',
                                                                                      vertical='center',
                                                                                      wrapText=True)

                # 设置框线
                # 设置框线格式
                Side = openpyxl.styles.Side(border_style='thick', color='00000000')
                # 对上下两行设置框线
                for columnnum in range(3, 16):
                    worksheet.cell(row=5, column=columnnum).border = openpyxl.styles.Border(top=Side)
                    worksheet.cell(row=24, column=columnnum).border = openpyxl.styles.Border(bottom=Side)
                # 对左右两列设置框线
                for rownum in range(6, 24):
                    worksheet.cell(row=rownum, column=2).border = openpyxl.styles.Border(left=Side)
                    worksheet.cell(row=rownum, column=16).border = openpyxl.styles.Border(right=Side)
                # 设置四个角的框线
                worksheet.cell(row=5, column=2).border = openpyxl.styles.Border(left=Side, top=Side)
                worksheet.cell(row=5, column=16).border = openpyxl.styles.Border(right=Side, top=Side)
                worksheet.cell(row=24, column=16).border = openpyxl.styles.Border(right=Side, bottom=Side)
                worksheet.cell(row=24, column=2).border = openpyxl.styles.Border(left=Side, bottom=Side)

                # 开始填充颜色
                # 对行循环
                for rownum in range(1, 151):
                    # 对列循环
                    for columnnum in range(1, 101):
                        # 设置填充颜色，全部为白色
                        worksheet.cell(row=rownum, column=columnnum).fill = openpyxl.styles.PatternFill(
                            fill_type='solid', fgColor='FFFFFFFF')

                # 保存Excel表
                workbook.save(filename)
            except Exception as e:
                print(RED + '报错：保存{}的免责声明页时出现问题，请检查'.format(sheet_name) + END)
                print(RED + '内容：{}'.format(e) + END)
                # 退出程序
                input(RED + '有错误，请检查' + END)
                # 退出程序
                sys.exit(1)
            print(' ' * blank + GREEN + '免责声明页完成' + END)
    print(' ' * blank + '开始保存数据')
    # 初始化行数和列数计数器
    nrows = 0
    ncols = 0
    # 创建writer对象，路径文件必须是已经存在的excel
    # 注意这里的engine='openpyxl'以及mode='a'的目的是避免覆盖之前的内容
    # mode='w'是覆盖，mode='a'是追加
    # datetime_format='%Y-%m-%d'是指导入的日期格式为%Y-%m-%d
    # if_sheeet_existes，使用replace覆盖
    writer = pd.ExcelWriter(filename, engine='openpyxl', mode='a', if_sheet_exists='overlay')
    # 保存一个空数据，避免没有创建sheet页时报错
    nan_excel.to_excel(writer, sheet_name=sheet_name)
    # 开始对需要写入的数据进行循环
    # 这里面的key值是数据名称，value是元祖
    # value的第一个值是需要保存的数据dataframe，第二个值是说明statement
    for key, value in savedata.items():
        # 设置初始化的名称与说明展示内容
        display = pd.DataFrame(columns=[''])
        # 赋值数据名称
        display.loc['数据名称', ''] = key
        # 如果说明为空
        if value[0] is None:
            # 设置说明列表为空
            statementlist = []
        # 如果说明不为空
        else:
            # 得到展示的说明列表
            statementlist = value[0].split('\n')
        # 设置新的计数器
        count = 0
        # 开始循环保存结果
        for i in range(0, len(statementlist)):
            # 优先判断是否为空字符串，只有不是的情况，会报错
            if statementlist[i] != '':
                # 保存结果
                display.loc['数据说明' + str(count + 1), ''] = statementlist[i]
                # 计数器加一
                count = count + 1
        try:
            # 如果是横向移动
            if move_col:
                # 首先保存名称和说明数据
                Write_Formatted_Excel(df=display, writer=writer, sheet_name=sheet_name, startrow=2,
                                      startcol=ncols + 1, header=False, speed_up=speed_up,
                                      special_date_list=special_date_dict[key], special_num_list=special_num_dict[key])
                Write_Formatted_Excel(df=value[1], writer=writer, sheet_name=sheet_name,
                                      startrow=display.shape[0] + 3, startcol=ncols + 1, speed_up=speed_up,
                                      special_date_list=special_date_dict[key], special_num_list=special_num_dict[key])
                # # 首先保存名称和说明数据
                # display.to_excel(writer, sheet_name=sheet_name, startrow=2, startcol=ncols + 1,
                #                  index=True, header=False)
                # # # 接着保存数据
                # value[1].to_excel(writer, sheet_name=sheet_name, startrow=display.shape[0] + 3,
                #                   startcol=ncols + 1, index=True)
            # 如果是纵向移动
            else:
                # 首先保存名称和说明数据
                Write_Formatted_Excel(df=display, writer=writer, sheet_name=sheet_name, startrow=nrows + 2,
                                      startcol=1, header=False, speed_up=speed_up,
                                      special_date_list=special_date_dict[key], special_num_list=special_num_dict[key])
                Write_Formatted_Excel(df=value[1], writer=writer, sheet_name=sheet_name,
                                      startrow=nrows + display.shape[0] + 3, startcol=1, speed_up=speed_up,
                                      special_date_list=special_date_dict[key], special_num_list=special_num_dict[key])
                # # 首先保存名称和说明数据
                # display.to_excel(writer, sheet_name=sheet_name, startrow=nrows + 2, startcol=1,
                #                  index=True, header=False)
                # # 接着保存数据
                # value[1].to_excel(writer, sheet_name=sheet_name, startrow=nrows + display.shape[0] + 3,
                #                   startcol=1, index=True)
        except Exception as e:
            # 如果要日志对象
            if use_log is not None:
                use_log.logger.error('报错：保存{}的{}数据时出现问题，请检查'.format(sheet_name, key))
                use_log.logger.error('内容：{}'.format(e.args[0]))
            print(RED + '报错：保存{}的{}数据时出现问题，请检查'.format(sheet_name, key) + END)
            print(RED + '内容：{}'.format(e.args[0]) + END)
            input(RED + '有错误，请检查' + END)
            # 退出程序
            sys.exit(1)
        # 如果是横向移动
        if move_col:
            # 设置新的纵向
            ncols = ncols + value[1].shape[1] + 4
        # 如果是纵向移动
        else:
            # 判断列名是一行还是多行
            if len(value[1].columns.names) == 1:
                # 直接计算即可
                nrows = nrows + display.shape[0] + value[1].shape[0] + 4
            # 如果是多行
            else:
                # 将累计行数增加，需要看dataframe的列名有几行，针对特殊的多重索引结果，还要考虑会多一个
                nrows = nrows + display.shape[0] + value[1].shape[0] + len(value[1].columns.names) + 4
        print(' ' * blank + GREEN + '{}数据写入完成'.format(key) + END)
        print(' ' * blank + '写入数据维度：' + CYAN
              + '{}行{}列'.format(value[1].shape[0], value[1].shape[1]) + END)
        # 如果有日志对象
        if use_log is not None:
            use_log.logger.info(msg=' ' * blank + '{}数据写入完成'.format(key))
            use_log.logger.info(
                msg=' ' * blank + '写入数据维度：' + '{}行{}列'.format(value[1].shape[0], value[1].shape[1]))
    # 关闭writer
    writer.close()
    # 输出保存结尾时间
    Format_Content_End(starttime=begintime, text='保存数据到Excel', num=num, blank=blank, use_log=use_log)
    return


def DataFrame_Compare(data1: pd.DataFrame, data2: pd.DataFrame, check_rows: bool = True, keywords: list = None,
                      order: bool = False, keep_digit: int = 8, sign: str = ',', statement1: str = '',
                      statement2: str = '', to_excel: bool = False, savepath: str = r'.\\', savename: str = '对比结果',
                      inplace: bool = False, output: bool = True, use_log: my_log.MyLogger = None) \
        -> dict[pd.DataFrame]:
    """
    本方法用来对比两个DataFrame的差异，寻找到不同内容
    :param data1: DataFrame, 要对比的数据1
    :param data2: DataFrame, 要对比的数据2
    :param check_rows: bool, 是否检查行，默认检查
    :param keywords: list, data1和data2都有的列名，目的是衡量一行数据是一行的关键字列名，如果是''，那么就按照index核对
    :param order: bool, 对内容按照sign链接的数据，是否要求顺序，默认不要求，即只要链接内容一致，就算一致，不考虑顺序
    :param keep_digit: int, 保留的小数位数，默认8位
    :param sign: str, 用来连接不同数据的符号，默认为英文,
    :param statement1: str, data1的说明文字
    :param statement2: str, data2的说明文字
    :param to_excel: bool，是否将差异结果导出到excel里面
    :param savepath: str, 如果保存excel的保存路径。默认是当前文件夹
    :param savename: str, 如果保存excel的保存名称，默认是对比结果+日期+时间
    :param inplace: bool, 是否修改原有数据，因为下面对比的时候，涉及到指定符号分割的时候，会设置新的列名，默认不修改
    :param output: bool, 是否输出结果，默认输出
    :param use_log: my_log.MyLogger, 日志对象，如果有的话，则输出日志
    :return: savedict, dict, 分别根据两种不同情况输出，如果有哪一种就增加哪个输出结果
            第一种，两个data的行数不一致，key是第一个多出的行数据和第二个多出的行数据，value是对应的多出内容
            第二种，两个data的行数一样，但是相同列名下的内容不同，key是具体列名，value是差异的数据部分
    """
    # 如果关键字是空
    if keywords is None:
        # 那么说明是按照index核对
        keywords = ['']
    # 复制数据
    use_data1 = data1.copy()
    use_data2 = data2.copy()
    # 如果需要输出文字
    if output:
        print('下面开始对比')
        # 如果有日志对象
        if use_log is not None:
            use_log.logger.info(msg='下面开始对比')
        # 如果两个说明都不为空，才需要输出
        if statement1 != '' and statement2 != '':
            print('对比数据说明：')
            print('第一个数据：\n' + YELLOW + '{}'.format(statement1) + END)
            print('第二个数据：\n' + YELLOW + '{}'.format(statement2) + END)
            # 如果有日志对象
            if use_log is not None:
                # 如果有日志对象
                use_log.logger.info(msg='对比数据说明：')
                use_log.logger.info(msg='第一个数据：{}'.format(statement1))
                use_log.logger.info(msg='第二个数据：{}'.format(statement2))
    # 初始化要保存的结果
    savedict = {}
    # 如果需要检查行数问题
    if check_rows:
        # 如果两个结果的行数不一致，说明存在数量上的差异
        if use_data1.shape[0] != use_data2.shape[0]:
            # 如果需要输出
            if output:
                print('导出结果行数：' + RED + '不一致' + END)
                print('第一个数据行数：' + YELLOW + '{}'.format(use_data1.shape[0]) + END)
                print('第二个数据行数：' + YELLOW + '{}'.format(use_data2.shape[0]) + END)
                # 如果有日志对象
                if use_log is not None:
                    use_log.logger.warning('导出结果行数：不一致')
                    use_log.logger.warning('第一个数据行数：{}'.format(use_data1.shape[0]))
                    use_log.logger.warning('第二个数据行数：{}'.format(use_data2.shape[0]))
            # 如果是按照index核对
            if keywords == ['']:
                # 得到在第一个结果但是不在第二个结果的关键内容
                onemore = use_data1[~(use_data1.index.isin(use_data2.index))]
                # 得到在第二个结果但是不在第一个结果的关键内容
                twomore = use_data2[~(use_data2.index.isin(use_data1.index))]
                # 如果需要输出
                if output:
                    print('在第一个结果但不在第二个结果的index值：')
                    print(YELLOW + '{}'.format(list(onemore.index)) + END)
                    print('在第二个结果但不在第一个结果的index值：')
                    print(YELLOW + '{}'.format(list(twomore.index)) + END)
            # 如果不是index核对，有指定的关键列
            else:
                # 得到在第一个结果但是不在第二个结果的关键内容
                onemore = use_data1[~(use_data1[keywords].isin(use_data2[keywords])).all(axis=1)]
                # 得到在第二个结果但是不在第一个结果的关键内容
                twomore = use_data2[~(use_data2[keywords].isin(use_data1[keywords])).all(axis=1)]
                # 如果需要输出
                if output:
                    print('在第一个结果但不在第二个结果的关键值内容：')
                    print(YELLOW + '{}'.format(onemore[keywords]) + END)
                    print('在第二个结果但不在第一个结果的关键值内容：')
                    print(YELLOW + '{}'.format(twomore[keywords]) + END)
            # 如果需要存储到Excel里面
            if to_excel:
                # 检查是否有文件
                if not os.path.exists(savepath):
                    # 如果没有，则创建文件夹
                    os.makedirs(savepath)
                # 开始保存结果
                Saves_DataFrames_To_Excel(savepath=savepath, savename=savename,
                                          savedata={'第一个多的行数据', (statement1 + '\n第一个多出的行数据', onemore),
                                                    '第二个多的行数据', (statement2 + '\n第二个多出的行数据', twomore)},
                                          move_col=3, inplace=inplace, use_log=use_log)
                # 覆盖标志改为False
                inplace = False
            # 将多出部分存储到字典里
            savedict['第一个多的行数据'] = onemore
            savedict['第二个多的行数据'] = twomore
        # 如果数量一致
        else:
            # 如果需要输出
            if output:
                print('导出结果行数：' + GREEN + '一致' + END)
                # 如果日志对象存在
                if use_log is not None:
                    use_log.logger.info(msg='导出结果行数：一致')
    # 如果需要输出
    if output:
        print('下面开始逐列检查具体内容是否一致')
    # 找到两个结果相同列名的内容
    common_cols = list(set(use_data1.columns) & set(use_data2.columns))
    # 如果没有主键
    if keywords == ['']:
        # 那么就按照index拼接
        merge_data = pd.merge(use_data1, use_data2, left_index=True, right_index=True, how='inner',
                              suffixes=('_1', '_2'))
    # 如果有主键
    else:
        # 然后拼接两个结果
        merge_data = pd.merge(use_data1, use_data2, on=keywords, how='inner', suffixes=('_1', '_2'))
    """
    对数据进行格式化处理，主要是将数据转化为字符串，然后按照指定符号进行拆分，排序，然后再用指定符号进行拼接
    """
    # 进行逐列循环
    for common_col in common_cols:
        # 如果不是关键字列
        if common_col not in keywords:
            # 得到同时处理的列
            common_col_list = [common_col + '_1', common_col + '_2']
            # 首先对数据处理，首先尝试转成数字，并且保留8位小数来比较，
            # 不管行不行，再都直接转成字符串，删除第一个和最后一个连接符号，以及中间两个连续的连接符号
            # 然后按照连接符号拆分排序后再连接，得到最终需要核对的结果
            try:
                # 将空字段都转化为np.nan
                merge_data.loc[:, common_col_list] = merge_data.loc[:, common_col_list].replace(
                    {'': np.nan, 'nan': np.nan})
                # 如果是能转化成float型，那么就保留指定位数小数来对比
                merge_data.loc[:, common_col_list] = merge_data.loc[:, common_col_list].astype(float).round(keep_digit)
            # 如果不能转化的
            except:
                # 直接进入下面的内容
                pass
            # 首先将所有nan或者'nan'替换成空值
            merge_data.loc[:, common_col_list] = merge_data.loc[:, common_col_list].fillna('').replace({'nan': ''})
            # 将数据都转为字符串格式
            merge_data.loc[:, common_col_list] = merge_data.loc[:, common_col_list].astype(str)
            # 如果不考虑顺序
            if not order:
                # 开始循环处理
                for x in common_col_list:
                    # 删除第一个字符是逗号的字符串
                    merge_data[x] = merge_data[x].str.lstrip(sign)
                    # 删除最后一个字符是逗号的字符串
                    merge_data[x] = merge_data[x].str.rstrip(sign)
                    # 删除中间有两个逗号相连的字符串
                    merge_data[x] = merge_data[x].str.replace(sign + '{2,}', sign, regex=True)
                    # 设置应用函数，将数据按照指定符号拆分再用指定符号拼接，这个目的就是为了将原本拼接的数据重新排序
                    applyfunc = lambda x: sign.join(sorted(x.split(sign)))
                    # 应用函数
                    merge_data[x] = merge_data[x].apply(applyfunc)
    """
    开始对比结果是否一致
    """
    # 开始逐列循环
    for common_col in common_cols:
        # 如果不是关键字列
        if common_col not in keywords:
            # 得到同时处理的列
            common_col_list = [common_col + '_1', common_col + '_2']
            # 判断是否一致
            if merge_data[common_col + '_1'].equals(merge_data[common_col + '_2']):
                # 如果输出结果
                if output:
                    print('列名：{:<20}结果：'.format(common_col) + GREEN + '完全一致' + END)
                    # 如果日志对象存在
                    if use_log is not None:
                        use_log.logger.info(msg='列名：{:<20}结果：完全一致'.format(common_col))
            # 如果不一致
            else:
                # 如果输出结果
                if output:
                    print('列名：{:<20}结果：'.format(common_col) + YELLOW + '不一致' + END)
                    # 如果日志对象存在
                    if use_log is not None:
                        use_log.logger.warning(msg='列名：{:<20}结果：不一致'.format(common_col))
                # 如果没有主键
                if keywords == ['']:
                    # 那么就全部输出
                    diff = merge_data[merge_data[common_col + '_1'] != merge_data[common_col + '_2']].copy()
                # 如果有主键
                else:
                    # 得到导出列的名称
                    out_cols = keywords + [common_col + '_1', common_col + '_2']
                    # 找到不一样的结果
                    diff = merge_data.loc[merge_data[common_col + '_1'] != merge_data[common_col + '_2'],
                    out_cols].copy()
                # 保存结果
                savedict[common_col] = diff.sort_index()
                # 如果需要输出
                if output:
                    print('差异列名：{}\n差异内容：\n{}'.format(common_col, diff.sort_index()))
                    # 如果日志对象存在
                    if use_log is not None:
                        use_log.logger.warning(msg='差异列名：{}'.format(common_col))
    # 如果需要保存
    if to_excel:
        # 首先判断是否有差异数据
        if len(savedict) > 0:
            # 初始化保存字典
            save_excel_dict = {}
            # 对结果列表进行循环
            for key, value in savedict.items():
                # 去掉第一个多的行数据和第二个多的行数据
                if key not in ['第一个多的行数据', '第二个多的行数据']:
                    # 添加到字典里
                    save_excel_dict[key] = ('展示{}列不一致的数据'.format(key), value)
            # 然后保存结果
            Saves_DataFrames_To_Excel(savepath=savepath, savename=savename, savedata=save_excel_dict, move_col=3,
                                      inplace=inplace, use_log=use_log)
        # 如果没有差异数据
        else:
            # 如果需要输出
            if output:
                print(GREEN + '不存在差异数据，无需下载' + END)
                # 如果日志对象存在
                if use_log is not None:
                    use_log.logger.info(msg='不存在差异数据，无需下载')
    return savedict


def Series_Compare(data1: pd.Series, data2: pd.Series, order: bool = False, keep_digit: int = 8, sign: str = ',',
                   statement1: str = '', statement2: str = '', to_excel: bool = False, savepath: str = r'.\\',
                   savename: str = '对比结果', inplace: bool = False, output: bool = True,
                   use_log: my_log.MyLogger = None) -> dict[pd.DataFrame]:
    """
    本方法用来对比两个DataFrame的差异，寻找到不同内容
    :param data1: Series, 要对比的数据1
    :param data2: Series, 要对比的数据2
    :param order: bool, 对内容按照sign链接的数据，是否要求顺序，默认不要求，即只要链接内容一致，就算一致，不考虑顺序
    :param keep_digit: int, 保留的小数位数，默认8位
    :param sign: str, 用来连接不同数据的符号，默认为英文,
    :param statement1: str, data1的说明文字
    :param statement2: str, data2的说明文字
    :param to_excel: bool，是否将差异结果导出到excel里面
    :param savepath: str, 如果保存excel的保存路径。默认是当前文件夹
    :param savename: str, 如果保存excel的保存名称，默认是对比结果+日期+时间
    :param inplace: bool, 是否修改原有数据，因为下面对比的时候，涉及到指定符号分割的时候，会设置新的列名，默认不修改
    :param output: bool, 是否输出结果，默认输出
    :param use_log: my_log.MyLogger, 日志对象，如果有的话，则输出日志
    :return: savedict, dict, 分别根据两种不同情况输出，如果有哪一种就增加哪个输出结果
            第一种，两个data的行数不一致，key是第一个多出的行数据和第二个多出的行数据，value是对应的多出内容
            第二种，两个data的行数一样，但是相同列名下的内容不同，key是具体列名，value是差异的数据部分
    """
    # 复制数据
    use_data1 = data1.copy()
    use_data2 = data2.copy()
    # 如果需要输出文字
    if output:
        print('下面开始对比')
        # 如果有日志对象
        if use_log is not None:
            use_log.logger.info(msg='下面开始对比')
        # 如果两个说明都不为空，才需要输出
        if statement1 != '' and statement2 != '':
            print('对比数据说明：')
            print('第一个数据：\n' + YELLOW + '{}'.format(statement1) + END)
            print('第二个数据：\n' + YELLOW + '{}'.format(statement2) + END)
            # 如果有日志对象
            use_log.logger.info(msg='对比数据说明：')
            use_log.logger.info(msg='第一个数据：{}'.format(statement1))
            use_log.logger.info(msg='第二个数据：{}'.format(statement2))
    # 初始化要保存的结果
    savedict = {}
    # 如果两个结果的行数不一致，说明存在数量上的差异
    if use_data1.shape != use_data2.shape:
        # 如果需要输出
        if output:
            print('第一步，检查行数是否一致：')
            print('导出结果行数：' + RED + '不一致' + END)
            print('第一个数据行数：' + YELLOW + '{}'.format(use_data1.shape) + END)
            print('第二个数据行数：' + YELLOW + '{}'.format(use_data2.shape) + END)
            # 如果有日志对象
            if use_log is not None:
                use_log.logger.warning('导出结果行数：不一致')
                use_log.logger.warning('第一个数据行数：{}'.format(use_data1.shape[0]))
                use_log.logger.warning('第二个数据行数：{}'.format(use_data2.shape[0]))
        # 得到在第一个结果但是不在第二个结果的关键内容
        onemore = use_data1[~(use_data1.index.isin(use_data2.index))]
        # 得到在第二个结果但是不在第一个结果的关键内容
        twomore = use_data2[~(use_data2.index.isin(use_data1.index))]
        # 如果需要输出
        if output:
            print('在第一个结果但不在第二个结果的index值：')
            print(YELLOW + '{}'.format(list(onemore.index)) + END)
            print('在第二个结果但不在第一个结果的index值：')
            print(YELLOW + '{}'.format(list(twomore.index)) + END)
        # 如果需要存储到Excel里面
        if to_excel:
            # 检查是否有文件
            if not os.path.exists(savepath):
                # 如果没有，则创建文件夹
                os.makedirs(savepath)
            # 开始保存结果
            Saves_DataFrames_To_Excel(savepath=savepath, savename=savename,
                                      savedata={'第一个多的行数据', (statement1 + '\n第一个多出的行数据', onemore),
                                                '第二个多的行数据', (statement2 + '\n第二个多出的行数据', twomore)},
                                      move_col=3, inplace=inplace)
            # 覆盖标志改为False
            inplace = False
        # 将多出部分存储到字典里
        savedict['第一个多的行数据'] = onemore
        savedict['第二个多的行数据'] = twomore
    # 如果数量一致
    else:
        # 如果需要输出
        if output:
            print('导出结果行数：' + GREEN + '一致' + END)
            # 如果日志对象存在
            if use_log is not None:
                use_log.logger.info(msg='导数结果行数：一致')
    # 如果需要输出
    if output:
        print('第二步，开始检查具体内容是否一致')
        # 如果日志对象存在
        if use_log is not None:
            use_log.logger.info(msg='第二步，开始检查具体内容是否一致')
    """
    对数据进行格式化处理，主要是将数据转化为字符串，然后按照指定符号进行拆分，排序，然后再用指定符号进行拼接
    """
    # 首先对数据处理，首先尝试转成数字，并且保留8位小数来比较，
    # 不管行不行，再都直接转成字符串，删除第一个和最后一个连接符号，以及中间两个连续的连接符号
    # 然后按照连接符号拆分排序后再连接，得到最终需要核对的结果
    try:
        # 将空字段都转化为np.nan
        use_data1 = use_data1.replace({'': np.nan, 'nan': np.nan})
        use_data2 = use_data2.replace({'': np.nan, 'nan': np.nan})
        # 如果是能转化成float型，那么就保留指定位数小数来对比
        use_data1 = use_data1.astype(float).round(keep_digit)
        use_data2 = use_data2.astype(float).round(keep_digit)
    # 如果不能转化的
    except:
        # 直接进入下面的内容
        pass
    # 首先将所有nan或者'nan'替换成空值
    use_data1 = use_data1.fillna('').replace({'nan': ''})
    use_data2 = use_data2.fillna('').replace({'nan': ''})
    # 将数据都转为字符串格式
    use_data1 = use_data1.astype(str)
    use_data2 = use_data2.astype(str)
    # 如果不考虑顺序
    if not order:
        # 删除第一个字符是逗号的字符串
        use_data1 = use_data1.str.lstrip(sign)
        use_data2 = use_data2.str.lstrip(sign)
        # 删除最后一个字符是逗号的字符串
        use_data1 = use_data1.str.rstrip(sign)
        use_data2 = use_data2.str.rstrip(sign)
        # 删除中间有两个逗号相连的字符串
        use_data1 = use_data1.str.replace(sign + '{2,}', sign, regex=True)
        use_data2 = use_data2.str.replace(sign + '{2,}', sign, regex=True)
        # 设置应用函数，将数据按照指定符号拆分再用指定符号拼接，这个目的就是为了将原本拼接的数据重新排序
        applyfunc = lambda x: sign.join(sorted(x.split(sign)))
        # 应用函数
        use_data1 = use_data1.apply(applyfunc)
        use_data2 = use_data2.apply(applyfunc)
    """
    开始对比结果是否一致
    """
    # 判断是否一致
    if use_data1.equals(use_data2):
        # 如果输出结果
        if output:
            print('结果：' + GREEN + '完全一致' + END)
            # 如果日志对象存在
            if use_log is not None:
                use_log.logger.info(msg='结果：完全一致')
        # 如果需要输出
        if to_excel:
            print(GREEN + '不存在差异数据，无需下载' + END)
            # 如果日志对象存在
            if use_log is not None:
                use_log.logger.info(msg='不存在差异数据，无需下载')
    # 如果不一致
    else:
        # 如果输出结果
        if output:
            print('结果：' + YELLOW + '不一致' + END)
            # 如果日志对象存在
            if use_log is not None:
                use_log.logger.warning(msg='结果：不一致')
        # 对齐索引
        df = pd.concat([use_data1, use_data2], axis=1)
        # 然后得到不一致的部分
        diff = df.loc[df.iloc[:, 0] != df.iloc[:, 1], :].copy()
        # 保存结果
        savedict['不一致部分'] = diff.sort_index()
        # 如果需要输出
        if output:
            print('差异部分：\n{}'.format(diff.sort_index()))
        # 如果需要保存
        if to_excel:
            # 然后保存结果
            Saves_DataFrames_To_Excel(savepath=savepath, savename=savename,
                                      savedata={'不一致部分', (statement1 + '\n' + statement2 + '\n不一致部分', diff)},
                                      move_col=3, inplace=inplace, use_log=use_log)
    return savedict


def With_Temporary_Path(path: str, blank: int = 0, use_log: my_log.MyLogger = None):
    """
    :param path: str, 临时路径
    :param blank: int, 空格数，默认0
    :param use_log: 日志对象
    作用：对函数里的模块临时添加路径执行函数
    主要原因是指标计算里面，有些模块需要用到第三方库，但是这些库可能不在python的默认路径里面，所以需要临时添加路径执行函数
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # 插入临时路径
            sys.path.insert(0, path)
            # 如果日志对象不为空
            if use_log is not None:
                us_log.info(msg='-' * 40, blank=blank)
                us_log.info(msg='已添加临时路径：{}'.format(path), blank=blank)
                us_log.info(msg='-' * 40, blank=blank)
            # 如果日志对象为空
            else:
                print(' ' * blank + '-' * 40)
                print(' ' * blank + '已添加临时路径：' + GREEN + '{}'.format(path) + END)
                print(' ' * blank + '-' * 40)
            # 如果日志对象不为空
            if use_log is not None:
                use_log.logger.info(msg='已添加临时路径：{}'.format(path))
            try:
                print(' ' * blank + '开始执行函数：' + GREEN + '{}'.format(func.__name__) + END)
                # 如果日志对象不为空
                if use_log is not None:
                    use_log.info(msg='开始执行函数：{}'.format(func.__name__), blank=blank)
                # 执行函数
                return func(*args, **kwargs)
            finally:
                try:
                    # 删除临时路径
                    sys.path.remove(path)
                    # 如果日志对象不为空
                    if use_log is not None:
                        use_log.info(msg='-' * 40, blank=blank)
                        use_log.info(msg='已删除临时路径：{}'.format(path), blank=blank)
                        use_log.info(msg='-' * 40, blank=blank)
                    # 如果为空
                    else:
                        print(' ' * blank + '-' * 40)
                        print(' ' * blank + '已删除临时路径：' + GREEN + '{}'.format(path) + END)
                        print(' ' * blank + '-' * 40)
                except Exception as e:
                    # 如果日志对象不为空
                    if use_log is not None:
                        use_log.error(msg='-' * 40, blank=blank)
                        use_log.error(msg='删除临时路径时出错：{}'.format(e), blank=blank)
                        use_log.error(msg='-' * 40, blank=blank)
                    # 如果日志对象为空
                    else:
                        print(' ' * blank + '-' * 40)
                        print(' ' * blank + RED + '删除临时路径时出错：{}'.format(e) + END)
                        print(' ' * blank + '-' * 40)

        return wrapper

    return decorator


def Format_Seconds(seconds: float) -> str:
    """
    将秒数格式化为【】天【】时【】分【】秒格式
    :param seconds: float, 秒数
    :return: str, 对应的文字内容
    """
    # 计算天、时、分、秒
    days = int(seconds // (24 * 3600))
    hour_seconds = seconds % (24 * 3600)
    hours = int(hour_seconds // 3600)
    minute_seconds = hour_seconds % 3600
    minutes = int(minute_seconds // 60)
    seconds_seconds = int(minute_seconds % 60)
    # 如果有天
    if days > 0:
        return '{}天{}时{}分{:2}秒'.format(days, hours, minutes, seconds_seconds)
    # 没有天的话
    else:
        # 如果有小时的话
        if hours > 0:
            return '{}时{}分{:.2f}秒'.format(hours, minutes, seconds_seconds)
        # 如果没有小时的话
        else:
            # 如果有分钟的话
            if minutes > 0:
                return '{}分{:.2f}秒'.format(minutes, seconds_seconds)
            # 如果没有分钟的话
            else:
                return '{:.2f}秒'.format(seconds_seconds)


def Format_Progress(start_time: datetime.datetime, already: int, total: int, blank: int = 0,
                    use_log: my_log.MyLogger = None):
    """
    计算进度相关信息
    :param start_time: datetime.datetime, 开始时间(datetime对象或时间戳)
    :param already: int, 已经完成的数量
    :param total: int, 总数量
    :param blank: int, 空格数，默认0
    :param use_log: my_log.MyLogger, 日志对象
    """
    # 当前时间
    end_time = datetime.datetime.now()
    # 计算各种数量
    remaining = max(0, total - already)
    # 计算时间相关
    elapsed_time = (end_time - start_time).total_seconds()
    # 平均单个时间（已完成任务的平均耗时）
    avg_time_per_item = elapsed_time / already if already > 0 else 0
    # 预计剩余时间
    estimated_remaining_time = avg_time_per_item * remaining
    # 总预计时间（如果按照当前速度）
    total_estimated_time = avg_time_per_item * total

    # 格式化时间字符串
    elapsed_time_str = Format_Seconds(elapsed_time)
    avg_time_str = Format_Seconds(avg_time_per_item)
    remaining_time_str = Format_Seconds(estimated_remaining_time)
    total_time_str = Format_Seconds(total_estimated_time)
    # 计算进度百分比
    progress_percentage = (already / total * 100) if total > 0 else 0

    # 如果有日志对象
    if use_log is not None:
        use_log.logger.info(msg=' ' * blank + '-' * 40)
        use_log.logger.info(msg=' ' * blank + '完成数量：{}'.format(already))
        use_log.logger.info(msg=' ' * blank + '剩余数量：{}'.format(remaining))
        use_log.logger.info(msg=' ' * blank + '总计数量：{}'.format(total))
        use_log.logger.info(msg=' ' * blank + '当前进度：{:.2f}'.format(progress_percentage))
        use_log.logger.info(msg=' ' * blank + '开始时间：{}'.format(start_time.strftime("%Y-%m-%d %H:%M:%S")))
        use_log.logger.info(msg=' ' * blank + '当前时间：{}'.format(end_time.strftime("%Y-%m-%d %H:%M:%S")))
        use_log.logger.info(msg=' ' * blank + '已用时间：{}'.format(elapsed_time_str))
        use_log.logger.info(msg=' ' * blank + '平均时间：{}'.format(avg_time_str))
        use_log.logger.info(msg=' ' * blank + '剩余时间：{}'.format(remaining_time_str))
        use_log.logger.info(msg=' ' * blank + '总计时间：{}'.format(total_time_str))
        use_log.logger.info(msg=' ' * blank + '-' * 40)

    print(' ' * blank + '-' * 40)
    print(' ' * blank + '完成数量：' + CYAN + '{}'.format(already) + END)
    print(' ' * blank + '剩余数量：' + CYAN + '{}'.format(remaining) + END)
    print(' ' * blank + '总计数量：' + CYAN + '{}'.format(total) + END)
    print(' ' * blank + '当前进度：' + CYAN + '{:.2f}%'.format(progress_percentage) + END)
    print(' ' * blank + '开始时间：' + CYAN + '{}'.format(start_time.strftime("%Y-%m-%d %H:%M:%S")) + END)
    print(' ' * blank + '当前时间：' + CYAN + '{}'.format(end_time.strftime("%Y-%m-%d %H:%M:%S")) + END)
    print(' ' * blank + '已用时间：' + CYAN + '{}'.format(elapsed_time_str) + END)
    print(' ' * blank + '平均时间：' + CYAN + '{}'.format(avg_time_str) + END)
    print(' ' * blank + '剩余时间：' + CYAN + '{}'.format(remaining_time_str) + END)
    print(' ' * blank + '总计时间：' + CYAN + '{}'.format(total_time_str) + END)
    print(' ' * blank + '-' * 40)
    return


def extract_numbers(s: str, return_first=True) -> float:
    """
    提取字符串中的数字，当return_first=True时，只提取第一个数字，否则提取第二个数字，如果没有第二个数字，则返回第一个数字
    只要里面有运算符，负号不算，那么就直接返回None
    :param s: str, 读取的字符串
    :param return_first: bool, 是否只提取第一个数字
    :return: float, 数字, 如果没有数字，则返回None
        举例：
        输入: 收益率 2-3 参数: True 预期: 2 结果: 2.0 判断：True
        输入: 收益率 2%-3% 参数: False 预期: 3 结果: 3.0 判断：True
        输入: 收益率 2%—-3% 参数: False 预期: -3 结果: -3.0 判断：True
        输入: 收益率 2%--3% 参数: True 预期: 2 结果: 2.0 判断：True
        输入: 收益率 -2%--3% 参数: False 预期: -3 结果: -3.0 判断：True
        输入: 收益率 -2% 参数: True 预期: -2 结果: -2.0 判断：True
        输入: 包含运算符 2+3% 参数: True 预期: None 结果: None 判断：True
        输入: 全角测试 １０．５％—２０％ 参数: False 预期: 20 结果: 20.0 判断：True
        输入: 负号测试 -3.5%--5.5 参数: False 预期: -5.5 结果: -5.5 判断：True
        输入: 小数测试 2.56%-3.56% 参数: False 预期: 3.56 结果: 3.56 判断：True
        输入: 负号测试 -3.5%--5.50 参数: False 预期: -5.5 结果: -5.5 判断：True

    具体使用场景：
    增加最低展示收益率（%）和最高展示收益率（%）列
    import functools
    # 设置两个函数
    first_func = functools.partial(extract_numbers, return_first=True)
    second_func = functools.partial(extract_numbers, return_first=False)
    # 增加最低收益率和最高收益率列
    use_data['最低展示收益率（%）'] = use_data['展示收益率'].astype(str).apply(func=first_func)
    use_data['最高展示收益率（%）'] = use_data['展示收益率'].astype(str).apply(func=second_func)
    """
    # 检查是否含有运算符（加减乘除），如果有，就返回None
    if re.search(r'[+×÷＋*x]', s) is not None:
        return None

    # 处理全角字符转换和数值提取
    def normalize(s: str) -> str:
        return s.translate(str.maketrans('０１２３４５６７８９．％', '0123456789.%'))

    # 精确匹配数值模式
    # 数字前面不能是字母或数字（除非是负号或开头）
    # 数字后面不能是字母（除非是百分号或连字符）

    # 基础定义
    digit = r'[\d\uFF10-\uFF19]'
    decimal = r'[\.．]'

    # 关键修改：使用更精确的边界检查
    # 模式1：数值范围（如 2-3, -2%--3%）
    range_pattern = rf'(?<![\w.])([+-]?(?:{digit}+(?:{decimal}{digit}*)?|{decimal}{digit}+))([%％])?[-_—~]([+-]?(?:{digit}+(?:{decimal}{digit}*)?|{decimal}{digit}+))([%％])?(?![\w.])'

    # 模式2：单数值（如 2.5%, -3）
    single_pattern = rf'(?<![\w.])([+-]?(?:{digit}+(?:{decimal}{digit}*)?|{decimal}{digit}+))([%％])?(?![\w.])'

    # 先尝试匹配范围模式
    match_range = re.search(range_pattern, s)
    # 如果范围方式匹配成功
    if match_range:
        # 得到匹配结果
        num1_str, perc1, num2_str, perc2 = match_range.groups()
        # 如果返回第一个
        if return_first:
            # 进行标准化
            num1 = normalize(num1_str)
            return float(num1)
        else:
            # 如果有第二个
            if num2_str is not None:
                # 进行标准化
                num2 = normalize(num2_str)
                return float(num2)
            # 如果没有第二个
            else:
                # 进行标准化
                num1 = normalize(num1_str)
                return float(num1)

    # 再尝试匹配单数值模式
    match_single = re.search(single_pattern, s)
    # 如果单一数值型匹配成功
    if match_single:
        # 得到匹配结果
        num1_str, perc1 = match_single.groups()
        # 进行标准化
        num1 = normalize(num1_str)
        return float(num1)

    return None


def Test_Csv_Save_Load():
    """
    测试csv的保存和读取
    1、测试csv是否可以直接读取成excel文件，并且没有乱码
    2、测试csv是否可以直接读取后存储为excel文件，并且没有乱码，如果是特别大的csv，那么分多个文件存储
    :return:
    """
    """
    第一项测试
    测试csv是否可以直接读取成excel文件，并且没有乱码
    """
    start_time1 = Format_Content_Begin(text='测试第一项，csv是否可以直接读取成excel文件，并且没有乱码')
    # 设置需要保存的dataframe
    data1 = pd.DataFrame()
    # 设置对应的结果
    data1['A'] = ['你好', '我不好', '大家好']
    data1['B'] = pd.date_range(start='2025-11-25', end='2025-11-27')
    # 保存为csv
    Save_Csv(data=data1, savefile=r'./', savename='test.csv', mode='w', header=True)
    Format_Content_End(starttime=start_time1, text='第一项测试完成')
    """
    第二项测试
    测试csv是否可以直接读取后存储为excel文件，并且没有乱码，如果是特别大的csv，那么分多个文件存储
    """
    start_time2 = Format_Content_Begin(
        text='测试第二项，csv是否可以直接读取后存储为excel文件，并且没有乱码，如果是特别大的csv，那么分多个文件存储')
    # 运行程序
    Change_Csv_To_Multi_Excel(csvfile=r'./', csvname='大csv测试文件.csv',
                              excelfile=r'./结果', excelname='大csv转换excel文件',
                              chunksize=100000, max_rows_excel=500000, use_log=logger, blank=4)
    Format_Content_End(starttime=start_time2, text='第二项测试完成')
    """
    第三项测试
    将特别大的DataFrame文件分别写入多个excel文件
    """
    start_time3 = Format_Content_Begin(text='测试第三项，将特别大的DataFrame文件分别写入多个excel文件')
    # 第一步，读取大的DataFrame
    data = pd.read_csv(r'./大csv测试文件.csv')
    # 保存到缓存文件
    Save_Value(save_file=r'./', save_name='temp', save_list=[data], save_statement='大csv测试文件')
    # 第二步，运行程序，保存到多个excel文件
    Save_DataFrame_To_Multi_Excel(save_data=data, excelfile=r'./结果', excelname='大DataFrame转换excel文件',
                                  chunksize=100000, max_rows_excel=500000, use_log=logger, blank=4)
    Format_Content_End(starttime=start_time3, text='第三项测试完成')
    return


def Test_Extract_Numbers():
    """
    测试是否能从展示的收益率中提取数字
    :return:
    """
    """
    输入: 收益率 2-3 参数: True 预期: 2 结果: 2.0 判断：True
    输入: 收益率 2%-3% 参数: False 预期: 3 结果: 3.0 判断：True
    输入: 收益率 2%—-3% 参数: False 预期: -3 结果: -3.0 判断：True
    输入: 收益率 2%--3% 参数: True 预期: 2 结果: 2.0 判断：True
    输入: 收益率 -2%--3% 参数: False 预期: -3 结果: -3.0 判断：True
    输入: 收益率 -2% 参数: True 预期: -2 结果: -2.0 判断：True
    输入: 包含运算符 2+3% 参数: True 预期: None 结果: None 判断：True
    输入: 全角测试 １０．５％—２０％ 参数: False 预期: 20 结果: 20.0 判断：True
    输入: 负号测试 -3.5%--5.5 参数: False 预期: -5.5 结果: -5.5 判断：True
    输入: 小数测试 2.56%-3.56% 参数: False 预期: 3.56 结果: 3.56 判断：True
    输入: 负号测试 -3.5%--5.50 参数: False 预期: -5.5 结果: -5.5 判断：True
    输入：文字测试 沪深30-新综合全% 参数：True 预期：None 结果：None 判断：True
    输入：特殊连接符 4.45%~5.15% 参数：True 预期：None 结果：None 判断：True
    输入：特殊连接符 4.45%~5.15% 参数：True 预期：4.45 结果：4.45 判断：True
    输入：特殊连接符 4.45%~5.15% 参数：False 预期：5.15 结果：5.15 判断：True
    """
    # 定义测试用例
    test_cases = [
        ('2-3', True, 2.0),
        ('2%-3%', False, 3.0),
        ('2%—-3%', False, -3.0),
        ('2%--3%', True, 2.0),
        ('-2%--3%', False, -3.0),
        ('-2%', True, -2.0),
        ('2+3%', True, None),
        ('１０．５％—２０％', False, 20.0),
        ('-3.5%--5.5', False, -5.5),
        ('2.56%-3.56%', False, 3.56),
        ('-3.5%--5.50', False, -5.5),
        ('沪深30-新综合全%', True, None),  # 应该返回None
        ('沪深30-新综合全%', False, None),  # 应该返回None
        ('85%x-新综合财%', True, None),  # 应该返回None
        ('4.45%~5.15%', True, 4.45),
        ('4.45%~5.15%', False, 5.15),
        ('（12月31日-1月6日）1.80%', True, 1.8)
    ]

    for s, first, expected in test_cases:
        result = extract_numbers(s, first)
        print(f"输入: {s}, 参数: {first}, 预期: {expected}, 结果: {result}, 判断: {result == expected}")
    return


def Test_Format_Porgress():
    """
    测试Format_Progress函数
    :return:
    """
    start_time = datetime.datetime(2025, 11, 15, 15, 23, 12, 856)
    num = 999
    total = 1000
    Format_Progress(start_time=start_time, already=num, total=total, blank=4, use_log=logger)
    return


@With_Temporary_Path(r'D:\OneDrive\联信智评\工作python\指标计算\最新文档2024_3')
def Test_With_Temporary_Path():
    """
    测试With_Temporary_Path函数
    return: DataFrame, 返回指标计算结果
    """
    # 导入指标计算模块
    from 工作python.指标计算.最新文档2024_3 import Index_Calculator_module
    # 实例化指标计算类
    index_calculator = Index_Calculator_module.IndexCalculator(product_id='37a93efb7de247039d99ac553fd056c4')
    # 得到结果
    daily_growth_table = index_calculator.Create_Daily_Growth_Table()
    return daily_growth_table


def Manage_File(file_path: str, file_name: str, use_log: my_log.MyLogger = None, update=False):
    """
    判断是否需要更新文件。
    如果更新文件，那么将所有的文件内容清空，设置为空值
    如果不为更新文件，那么检查文件是否存在，如果不存在，则创建空文件
    :param file_path: str, 文件路径
    :param file_name: str, 文件名
    :param use_log: 日志对象
    :param update: bool, 是否更新文件。如果为True，则重置文件为空文件；
                        如果为False，则仅确保文件存在
    :return: 无需返回
    """
    # 设置文件内容
    file = file_path + '/' + file_name
    try:
        # 确保父目录存在
        directory = os.path.dirname(file)
        # 如果父目录不存在，则创建
        if directory and not os.path.exists(directory):
            # 创建目录
            os.makedirs(directory)
        # 处理文件
        if update:
            # 需要更新文件：重置为空文件
            with open(file, 'w') as f:
                pass  # 只打开并立即关闭，清空文件内容
            print(YELLOW + '文件已重置：{}'.format(file) + END)
            # 日志对象如果不为空
            if use_log is not None:
                use_log.logger.info(msg='文件已重置：{}'.format(file))
            return
        else:
            # 不需要更新：仅确保文件存在
            if not os.path.exists(file):
                # 创建空文件
                with open(file, 'w') as f:
                    pass
                print(YELLOW + '文件已创建: {}'.format(file) + END)
                # 日志对象如果不为空
                if use_log is not None:
                    use_log.logger.info(msg='文件已创建: {}'.format(file))
            else:
                print(GREEN + '文件已存在：{}'.format(file) + END)
                # 日志对象如果不为空
                if use_log is not None:
                    use_log.logger.info(msg='文件已存在：{}'.format(file))
            return
    except OSError as e:
        print(RED + '报错：操作文件出错，请检查路径是否正确或权限是否足够\n'
                    '文件：{}\n'
                    '错误：{}'.format(file, e) + END)
        # 如果有日志对象
        if use_log is not None:
            use_log.logger.error(msg='报错：操作文件出错，请检查路径是否正确或权限是否足够\t'
                                     '文件：{}\t'
                                     '错误：{}'.format(file, e))
        return
    except Exception as e:
        print(RED + '报错：处理文件时发生意外错误\n'
                    '文件：{}\n'
                    '错误：{}'.format(file, e) + END)
        # 如果有日志对象
        if use_log is not None:
            use_log.logger.error(msg='报错：处理文件时发生意外错误\t'
                                     '文件：{}\t'
                                     '错误：{}'.format(file, e))
        return


if __name__ == '__main__':
    print()
    Test_Csv_Save_Load()
    # Test_Extract_Numbers()
    # Test_Format_Porgress()
    # 得到结果
    # new_daily_growth_table = Test_With_Temporary_Path()
    # # 初始化数据
    # data_a = {'A': ['abc', 'def', 'ghi', 'jkl'], 'B': [123, 456, 789, 1011],
    #           'C': ['1,2,3,4', '5,6,7,8', '9,10,11,12', '13,14,15,16'],
    #           'D': ['abc,def,ghi,jkl', 'mno,pqr,stu,vwx', 'yz,ab,cd,ef', 'gh,ij,kl,mn'],
    #           'E': [11, 12, 13, 14]}
    # data_b = {'A': ['abc', 'def', 'ghi', 'jkl', 'xyz'], 'B': [123, 456, 789, 1011, 1213],
    #           'C': ['1,2,3,4', '5,6,8,7', '9,10,11,12', '13,14,15,16', '17,18,19,20'],
    #           'D': ['abc,def,ghi,jkl', 'mno,stu,vwx,pqr', 'yz,ab,cd,ef', 'gh,ij,kl,mn', 'xyz,abc,def,ghi'],
    #           'E': [11, 12, 13, 14, 15]}
    # data_c = {'A': ['abc', 'def', 'ghi', 'jkl', 'xyz'], 'B': [123, 456, 789, 1011, 1213],
    #           'C': ['1,2,3,4', '5,6,8,7', '9,10,11,12', '13,14,15,16', '17,18,19,20'],
    #           'D': ['abc,def,ghi,jkl', 'mno,stu,vwx,pqr', 'yz,ab,cd,ef', 'gh,ij,kl,mn', 'xyz,abc,def,ghi'],
    #           'E': [11, 12, 13, 14, 15]}
    # data_d = {'A': ['abc', 'def', 'ghi', 'jkl', 'xyz'], 'B': [123, 456, 789, 1011, 1213],
    #           'C': ['1,2,3,4', '5,16,8,7', '9,10,111,12', '13,14,15,16', '17,18,19,20'],
    #           'D': ['abc,def,ghi,jkl', 'mno,stu,vwx,pqrs', 'yz,ab,cd,eff', 'gh,ij,kl,mn', 'xyz,abc,def,ghi'],
    #           'E': [11, 12, 13, 14, 15]}
    # # 得到最后的数据
    # df_a = pd.DataFrame(data_a)
    # df_b = pd.DataFrame(data_b)
    # df_c = pd.DataFrame(data_c)
    # df_d = pd.DataFrame(data_d)
    # # 开始测试
    # print('检查，a和b, 不考虑顺序, 不考虑行数差异')
    # savedict_ab = DataFrame_Compare(df_a, df_b, check_rows=False, keywords=['A', 'B'], keep_digit=8, sign=',',
    #                                 to_excel=False, output=True)
    # print('检查，a和b, 不考虑顺序')
    # savedict_ab2 = DataFrame_Compare(df_a, df_b, check_rows=True, keywords=['A', 'B'], keep_digit=8, sign=',',
    #                                  to_excel=False, output=True)
    # print('检查，a和b, 考虑顺序')
    # savedict_ab3 = DataFrame_Compare(df_a, df_b, check_rows=True, keywords=['A', 'B'], order=True, keep_digit=8,
    #                                  sign=',', to_excel=False, output=True)
    # print('检查，a和c')
    # savedict_ac = DataFrame_Compare(df_a, df_c, check_rows=True, keywords=['A', 'B'], keep_digit=8, sign=',',
    #                                 to_excel=False, output=True)
    # print('检查，a和d')
    # savedict_ad = DataFrame_Compare(df_a, df_d, check_rows=True, keywords=['A', 'B'], keep_digit=8, sign=',',
    #                                 to_excel=False, output=True)
    # print()
    # # 得到测试的Sereis
    # s_a = df_a['A'].copy()
    # s_b = df_b['A'].copy()
    # s_c = pd.Series(['1,2,3,4', '5,6,7,8', '9,10,11,12', '13,14,15,16', '17,18,19,20'])
    # s_d = pd.Series(['1,2,3,4', '5,6,8,7', '9,10,11,12', '13,14,15,16', '17,18,19,20'])
    # print('检查，s_a和s_b, 不考虑顺序')
    # savedict_sab = Series_Compare(s_a, s_b, keep_digit=8, sign=',', to_excel=False, output=True)
    # print('检查，s_a和s_b, 考虑顺序')
    # savedict_sab2 = Series_Compare(s_a, s_b, order=True, keep_digit=8, sign=',', to_excel=False, output=True)
    # print('检查，s_c和s_d, 不考虑顺序')
    # savedict_scd = Series_Compare(s_c, s_d, keep_digit=8, sign=',', to_excel=False, output=True)
    # print('检查，s_c和s_d, 考虑顺序')
    # savedict_scd2 = Series_Compare(s_c, s_d, order=True, keep_digit=8, sign=',', to_excel=False, output=True)

    # # 创建示例DataFrame
    # data1 = {
    #     '日期': ['2023-01-15', None, '2023-03-25', None],
    #     '特殊日期': ['2023-01-15 12:30:00', '2023-02-20 13:45:00', '2023-03-25 14:50:00', pd.NaT],
    #     '销售数量': ['1000', '2000', None, np.nan],
    #     '销售额': ['1,250.50', '2,340.75', '3,780.20', None],
    #     '产品': ['A001', 'B002', 'C003', np.nan],
    # }
    # df1 = pd.DataFrame(data1)
    # df1['日期'] = pd.to_datetime(df1['日期'], errors='coerce')
    # df1['特殊日期'] = pd.to_datetime(df1['特殊日期'], errors='coerce')
    # df1['销售数量'] = pd.to_numeric(df1['销售数量'], errors='coerce')

    # # 创建示例DataFrame 2（多层索引）
    # arrays = [['Q1', 'Q1', 'Q2', 'Q2'], ['销售额', '利润', '销售额', '利润']]
    # columns = pd.MultiIndex.from_arrays(arrays, names=['季度', '指标'])
    # data2 = {
    #     ('Q1', '销量'): [1000, 2000],
    #     ('Q1', '销售额'): [1250.5, 2340.75],
    #     ('Q1', '利润'): [312.5, 585.25],
    #     ('Q2', '销量'): [3000, 4000],
    #     ('Q2', '销售额'): [3780.2, 4560.9],
    #     ('Q2', '利润'): [945.05, 1140.25]
    # }
    # df2 = pd.DataFrame(data2)
    # df2['日期'] = ['2023-01-15', '2023-04-10']
    # df2['特殊日期'] = ['2023-01-15 12:30:00', '2023-04-10 13:45:00']
    # # 转化格式
    # df2[('Q1', '销量')] = df2[('Q1', '销量')].astype(int)
    # df2[('Q2', '销量')] = df2[('Q2', '销量')].astype(int)
    # df2[('Q1', '销售额')] = df2[('Q1', '销售额')].astype(float)
    # df2[('Q2', '销售额')] = df2[('Q2', '销售额')].astype(float)
    # df2[('Q1', '利润')] = df2[('Q1', '利润')].astype(float)
    # df2[('Q2', '利润')] = df2[('Q2', '利润')].astype(float)
    # df2['日期'] = pd.to_datetime(df2['日期'], errors='coerce')
    # df2['特殊日期'] = pd.to_datetime(df2['特殊日期'], errors='coerce')
    #
    # # 开始测试
    # Saves_DataFrames_To_Excel(savepath='./', savename='测试', savedata={'df1': ('', df1), 'df2': ('', df2)},
    #                           sheet_name='测试', special_date_dict={'df1': ['特殊日期']},
    #                           special_num_dict={'df1': ['销售数量'], 'df2': [('Q1', '销量'), ('Q2', '销量')]},
    #                           move_col=3, inplace=True)
