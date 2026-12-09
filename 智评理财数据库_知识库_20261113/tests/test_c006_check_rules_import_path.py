import importlib
import sys
from pathlib import Path


def _clear_check_rules_modules():
    for name in list(sys.modules.keys()):
        if name == 'check_rules' or name.startswith('check_rules.'):
            sys.modules.pop(name, None)
        if name == 'scripts.check_rules' or name.startswith('scripts.check_rules.'):
            sys.modules.pop(name, None)


def _ensure_scripts_dir_on_path():
    repo_root = Path(__file__).resolve().parents[1]
    scripts_dir = str(repo_root / 'scripts')
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)


def test_scripts_check_rules_loads_rules_as_canonical_package():
    _clear_check_rules_modules()
    module = importlib.import_module('scripts.check_rules')
    assert len(module.list_rules()) > 0


def test_compat_check_rules_shares_same_registry_object():
    _clear_check_rules_modules()
    canonical = importlib.import_module('scripts.check_rules')
    compat = importlib.import_module('check_rules')
    assert canonical.RULE_REGISTRY is compat.RULE_REGISTRY


def test_force_reload_does_not_duplicate_rule_ids():
    _clear_check_rules_modules()
    canonical = importlib.import_module('scripts.check_rules')
    before = [rule['rule_id'] for rule in canonical.list_rules()]
    canonical.load_all_rules(force=True)
    after = [rule['rule_id'] for rule in canonical.list_rules()]
    assert len(after) == len(set(after))
    assert after == before


def test_bootstrapped_top_level_import_still_resolves_to_same_registry():
    _clear_check_rules_modules()
    _ensure_scripts_dir_on_path()
    compat = importlib.import_module('check_rules')
    canonical = importlib.import_module('scripts.check_rules')
    assert len(compat.list_rules()) > 0
    assert compat.RULE_REGISTRY is canonical.RULE_REGISTRY
