import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import shutil
import os
import zipfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class ConnectionTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('connection_config', ROOT / 'scripts/connection_config.py')
        self.config = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.config)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_machine_defaults(self):
        for name, expected in [('世轩的电脑', 'IP'), ('世轩电脑', 'IP'), ('旧电脑', 'IP'), ('崔彦达的电脑', 'IP'), ('中电脑', 'OPENVPN'), ('服务器', 'OPENVPN')]:
            (self.root / '.pc_name').write_text(name, encoding='utf-8')
            self.assertEqual(self.config.resolve_connection(self.root, {})['mode'], expected)

    def test_priority_and_invalid_environment(self):
        (self.root / '.pc_name').write_text('中电脑', encoding='utf-8')
        self.config.save_mode(self.root, 'IP')
        self.assertEqual(self.config.resolve_connection(self.root, {})['source'], '本机配置')
        self.assertEqual(self.config.resolve_connection(self.root, {'DB_CONNECT_MODE': 'OPENVPN'})['mode'], 'OPENVPN')
        self.assertEqual(self.config.resolve_connection(self.root, {'DB_CONNECT_MODE': 'invalid'})['mode'], 'IP')

    def test_unknown_and_corrupt_fail_without_fallback(self):
        (self.root / '.pc_name').write_text('陌生用户', encoding='utf-8')
        with self.assertRaisesRegex(self.config.ConnectionConfigError, '请先选择'):
            self.config.resolve_connection(self.root, {})
        (self.root / '.pc_name').write_text('旧电脑', encoding='utf-8')
        for content in ['broken', '{"version":1,"mode":"bad"}', '{"version":2,"mode":"IP"}', '[]']:
            (self.root / '.db_connection.json').write_text(content, encoding='utf-8')
            with self.assertRaises(self.config.ConnectionConfigError):
                self.config.resolve_connection(self.root, {})

    def test_independent_instances_and_idempotent_init(self):
        other = self.root / 'other'
        other.mkdir()
        self.config.save_mode(self.root, 'IP')
        self.config.save_mode(other, 'OPENVPN')
        before = (self.root / '.db_connection.json').read_bytes()
        with patch('builtins.input', side_effect=AssertionError('must not ask again')):
            self.assertEqual(self.config.initialize(self.root, {}), 'IP')
        self.assertEqual(before, (self.root / '.db_connection.json').read_bytes())
        self.assertEqual(self.config.resolve_connection(other, {})['mode'], 'OPENVPN')

    def test_first_choice_and_eof(self):
        (self.root / '.pc_name').write_text('陌生用户', encoding='utf-8')
        with patch('builtins.input', side_effect=['bad', 'IP']):
            self.assertEqual(self.config.initialize(self.root, {}), 'IP')
        self.assertEqual(json.loads((self.root / '.db_connection.json').read_text())['mode'], 'IP')
        (self.root / '.db_connection.json').unlink()
        with patch('builtins.input', side_effect=EOFError):
            with self.assertRaises(self.config.ConnectionConfigError):
                self.config.initialize(self.root, {})
        self.assertFalse((self.root / '.db_connection.json').exists())

    def test_cli_and_runtime_share_config_without_editing_code(self):
        for folder in ['scripts', 'tools']:
            (self.root / folder).mkdir()
        for name in ['scripts/connection_config.py', 'scripts/Param_Data.py', 'scripts/field_maps.py', 'tools/setup_connection.py']:
            shutil.copy2(ROOT / name, self.root / name)
        (self.root / '.pc_name').write_text('陌生用户', encoding='utf-8')
        env = dict(os.environ, PYTHONIOENCODING='utf-8')
        env.pop('DB_CONNECT_MODE', None)
        command = [sys.executable, str(self.root / 'tools/setup_connection.py')]
        before = (self.root / 'scripts/Param_Data.py').read_bytes()
        result = subprocess.run(command + ['--show'], env=env, capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, 1)
        self.assertIn('请先选择', result.stderr)
        self.assertEqual(subprocess.run(command + ['--mode', 'IP'], env=env, capture_output=True).returncode, 0)
        saved = (self.root / '.db_connection.json').read_bytes()
        self.assertEqual(subprocess.run(command + ['--init'], env=env, stdin=subprocess.DEVNULL, capture_output=True).returncode, 0)
        self.assertEqual(saved, (self.root / '.db_connection.json').read_bytes())
        self.assertEqual(before, (self.root / 'scripts/Param_Data.py').read_bytes())
        result = subprocess.run([sys.executable, '-c', 'import Param_Data; print(Param_Data._resolve_connect_mode())'], cwd=self.root / 'scripts', env=env, capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.rstrip().endswith('IP'))
        result = subprocess.run([sys.executable, '-c', "import importlib.util; s=importlib.util.spec_from_file_location('Param_Data','scripts/Param_Data.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); print(m._resolve_connect_mode())"], cwd=self.root, env=env, capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.rstrip().endswith('IP'))
        env.pop('ES_HOST', None)
        for mode, host in [('IP', 'http://8.140.252.47:9200'), ('OPENVPN', 'http://172.17.83.197:9200')]:
            subprocess.run(command + ['--mode', mode], env=env, capture_output=True, check=True)
            result = subprocess.run([sys.executable, '-c', 'import field_maps; print(field_maps.ES_HOST)'], cwd=self.root / 'scripts', env=env, capture_output=True, encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), host)

    def test_both_packers_exclude_local_files_including_skills(self):
        skill_base = Path.home() / '.agents/skills'
        source = self.root / 'skills_source/zhiping-data-export'
        source.mkdir(parents=True)
        (source / 'SKILL.md').write_text('first choice', encoding='utf-8')
        for base in [self.root, source]:
            (base / '.pc_name').write_text('旧电脑', encoding='utf-8')
            self.config.save_mode(base, 'IP')
        (self.root / 'tools').mkdir()
        (self.root / 'tools/setup_connection.py').write_text('first choice', encoding='utf-8')
        for index, path in enumerate([ROOT / 'pack_clean.py', skill_base / 'cyd_knowledge_compress/scripts/pack_knowledge_compress.py']):
            spec = importlib.util.spec_from_file_location('packer', path)
            packer = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(packer)
            output = self.root / f'pack{index}.zip'
            if index == 0:
                packer.ROOT = self.root
                packer.OUTPUT = output
                packer.SKILLS_SRC = source.parent
                packer.main()
            else:
                with patch.object(sys, 'argv', [str(path), '--root', str(self.root), '--output', str(output), '--skills-src', str(source.parent), '--include-skill', 'zhiping-data-export']):
                    packer.main()
            with zipfile.ZipFile(output) as archive:
                names = archive.namelist()
                self.assertFalse(any(Path(name).name in ('.pc_name', '.db_connection.json') for name in names))
                self.assertIn('tools/setup_connection.py', names)
                self.assertIn('技能包/zhiping-data-export/SKILL.md', names)
                destination = self.root / f'extracted{index}'
                destination.mkdir()
                self.config.save_mode(destination, 'OPENVPN')
                archive.extractall(destination)
                self.assertEqual(self.config.resolve_connection(destination, {})['mode'], 'OPENVPN')


if __name__ == '__main__':
    unittest.main()
