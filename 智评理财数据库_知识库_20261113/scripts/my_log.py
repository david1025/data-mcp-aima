"""
创建时间：2025年7月3日 21:44
创建人：崔彦达

本模块用于获取计算剩余额度的产品ID

"""

"""
设置系统数据库
"""
import pandas as pd
import numpy as np
# 导入进度条库
import tqdm
# 导入警告库
import warnings
# 导入输出不同颜色的模块，其中Fore是具体颜色的函数，init是初始化，方便窗口使用
from colorama import Fore, init
# 导入日期库
import datetime
# 导入日志库
import logging
# 导入系统库
import os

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

"""
导入自建模块
"""
pass

"""
设置自建参数
"""


class ChineseLevelFormatter(logging.Formatter):
    """中英文级别格式化器"""

    LEVEL_MAPPING = {
        'DEBUG': '调试',
        'INFO': '信息',
        'WARNING': '警告',
        'ERROR': '错误',
        'CRITICAL': '严重'
    }

    def format(self, record):
        # 保存原始级别名称
        original_levelname = record.levelname

        # 如果内容在级别映射中
        if record.levelname in self.LEVEL_MAPPING:
            # 转换为中文名称
            record.levelname = self.LEVEL_MAPPING[record.levelname]

        # 格式化消息
        result = super().format(record)
        # 恢复原始级别名称
        record.levelname = original_levelname
        return result


class MyLogger:
    """
    自定义日志类
    """

    def __init__(self, name: str, log_dir: str = None):
        """
        初始化日志类
        :param name: str, 日志类的名称
        :param log_dir: str, 日志输出目录（None 时使用默认 ./日志/）
                        规范 37：支持传入任务导出目录，使日志随任务产物落盘
        """
        # 设置名称
        self.name = name
        # 设置日志
        self.logger = logging.getLogger(name)
        # 规范 37：日志目录支持动态指定（默认 ./日志/ 保持向后兼容）
        _log_dir = log_dir if log_dir else './日志/'
        if not os.path.exists(_log_dir):
            # 如果不存在，则创建文件夹
            os.makedirs(_log_dir)
        # 设置当前日期+时间作为日志文件名
        log_name = datetime.datetime.now().strftime('%Y%m%d_%H%M%S') + '.txt'
        # 创建日志的文件对象
        file_handler = logging.FileHandler(os.path.join(_log_dir, log_name), encoding='utf-8', mode='w')
        # 设置展示格式
        file_format = '| 时间：%(asctime)s.%(msecs)03d ' \
                      '| 函数：%(funcName)-30s' \
                      '| 行号：%(lineno)4d | 级别：%(levelname)-5s | %(message)s'  # 设置日志格式
        # '| 模块：%(module)-20s | 函数：%(funcName)-30s' \
        # '| 进程：%(process)5d | 线程：%(thread)5d' \

        # 设置展示对象
        file_formatter = ChineseLevelFormatter(fmt=file_format, datefmt='%Y-%m-%d %H:%M:%S')
        # 设置文件对象的格式
        file_handler.setFormatter(file_formatter)
        # 设置文件对象到日志对象中
        self.logger.addHandler(hdlr=file_handler)
        # 设置日志的级别
        self.logger.setLevel(level=logging.DEBUG)
        # 保存 handler 引用便于 close 时清理
        self._file_handler = file_handler

    def close(self):
        """关闭日志文件 handler，释放资源（规范 37：任务结束后调用）"""
        if hasattr(self, '_file_handler') and self._file_handler:
            self._file_handler.close()
            self.logger.removeHandler(self._file_handler)
            self._file_handler = None

    def print_log(self, msg: str, blank: int = 0):
        """
        输出print的信息和log的信息
        :param msg: str, 信息内容
        :param blank: int, 空格数
        :return: msg1, print的对象
                 msg2, list, log的对象
        """
        # 如果缩进数量小于0
        if blank < 0:
            raise ValueError('缩进数量不能小于0')
        # 如果有换行符
        if '\n' in msg:
            # 考虑到里面换行符，则需要分行
            lines = msg.splitlines()
            # 如果需要有缩进
            if blank > 0:
                # 添加缩进
                indentlines = [' ' * blank + line for line in lines]
                # 合并成结果
                msg1 = '\n'.join(indentlines)
                msg2 = indentlines
            # 如果不需要缩进
            else:
                msg1 = msg
                msg2 = lines
        # 如果没有换行符
        else:
            # 如果需要有缩进
            if blank > 0:
                msg1 = ' ' * blank + msg
                msg2 = [msg1]
            # 如果不需要缩进
            else:
                msg1 = msg
                msg2 = [msg]
        return msg1, msg2

    def debug(self, msg: str = None, blank: int = 0):
        """
        日志写入debug级别
        :param msg: str, 日志内容
        :param blank: int, 空格数
        :return:
        """
        # 如果msg为None，则打印默认信息
        if msg is None:
            # 设置打印信息
            msg = '[调试] 内容未设置'
        # 得到结果
        msg1, msg2 = self.print_log(msg, blank)
        print(MEGATA + msg1 + END)
        # 循环写入日志
        for line in msg2:
            self.logger.debug(line)
        return None

    def info(self, msg: str = None, blank: int = 0):
        """
        日志写入info级别
        :param msg: str, 日志内容
        :param blank: int, 空格数
        :return:
        """
        # 如果msg为None，则打印默认信息
        if msg is None:
            # 设置打印信息
            msg = '[信息] 内容未设置'
        # 得到结果
        msg1, msg2 = self.print_log(msg, blank)
        print(msg1)
        # 循环写入日志
        for line in msg2:
            self.logger.info(line)
        return None

    def warn(self, msg: str = None, blank: int = 0):
        """
        日志写入warn级别
        :param msg: str, 日志内容
        :param blank: int, 空格数
        :return:
        """
        # 如果msg为None，则打印默认信息
        if msg is None:
            # 设置打印信息
            msg = '[警告] 内容未设置'
        # 得到结果
        msg1, msg2 = self.print_log(msg, blank)
        print(YELLOW + msg1 + END)
        # 循环写入日志
        for line in msg2:
            self.logger.warning(line)
        return None

    def error(self, msg: str = None, blank: int = 0):
        """
        日志写入error级别
        :param msg: str, 日志内容
        :param blank: int, 空格数
        :return:
        """
        # 如果msg为None，则打印默认信息
        if msg is None:
            # 设置打印信息
            msg = '[报错] 内容未设置'
        # 得到结果
        msg1, msg2 = self.print_log(msg, blank)
        print(RED + msg1 + END)
        # 循环写入日志
        for line in msg2:
            self.logger.error(line)
        return None


if __name__ == '__main__':
    logger = MyLogger(name='test')
    debug_msg1 = '调试测试'
    debug_msg2 = '测试调试\n出现换行'
    logger.debug(debug_msg1)
    logger.debug(debug_msg2)
    info_msg1 = '信息测试'
    info_msg2 = '信息调试\n出现换行'
    logger.info(info_msg1)
    logger.info(info_msg2)
    warn_msg1 = '警告测试'
    warn_msg2 = '警告调试\n出现换行'
    logger.warn(warn_msg1)
    logger.warn(warn_msg2)
    error_msg1 = '调试测试'
    error_msg2 = '测试调试\n出现换行'
    logger.error(error_msg1)
    logger.error(error_msg2)
    print()
    blank = 4
    debug_msg1 = '调试测试'
    debug_msg2 = '测试调试\n出现换行'
    logger.debug(debug_msg1, blank=blank)
    logger.debug(debug_msg2, blank=blank)
    info_msg1 = '信息测试'
    info_msg2 = '信息调试\n出现换行'
    logger.info(info_msg1, blank=blank)
    logger.info(info_msg2, blank=blank)
    warn_msg1 = '警告测试'
    warn_msg2 = '警告调试\n出现换行'
    logger.warn(warn_msg1, blank=blank)
    logger.warn(warn_msg2, blank=blank)
    error_msg1 = '错误测试'
    error_msg2 = '错误调试\n出现换行'
    logger.error(error_msg1, blank=blank)
    logger.error(error_msg2, blank=blank)
