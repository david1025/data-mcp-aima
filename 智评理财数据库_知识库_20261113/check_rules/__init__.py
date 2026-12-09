#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""兼容历史 `check_rules` 导入，规范入口统一为 `scripts.check_rules`。"""

from importlib import import_module
import sys

_CANONICAL_PACKAGE = 'scripts.check_rules'
_canonical = import_module(_CANONICAL_PACKAGE)

__version__ = getattr(_canonical, '__version__', '1.0.0')
__all__ = list(getattr(_canonical, '__all__', []))


def _alias_loaded_submodules() -> None:
    prefix = f'{_CANONICAL_PACKAGE}.'
    compat_prefix = f'{__name__}.'

    for module_name, module in list(sys.modules.items()):
        if not module_name.startswith(prefix):
            continue
        suffix = module_name[len(prefix):]
        sys.modules[f'{compat_prefix}{suffix}'] = module


for export_name in __all__:
    globals()[export_name] = getattr(_canonical, export_name)

if hasattr(_canonical, '__path__'):
    __path__ = _canonical.__path__

_alias_loaded_submodules()


def __getattr__(name: str):
    return getattr(_canonical, name)
