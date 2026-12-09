from pathlib import Path
root=Path(__file__).resolve().parents[1]
base=root/'MCP介绍/1、云端MCP'
for version in ('v2.0','v3.0'):
    for suffix in ('md','html'):
        p=base/f'智评MCP介绍_{version}.{suffix}'
        t=p.read_text(encoding='utf-8-sig')
        assert t.count('16 类业务大类 / 38 个业务小类')==2
        t=t.replace('16 类业务大类 / 38 个业务小类','按最新人工字段清单设置的业务大类 / 业务小类（分类清单以现行 ES 字典为准）')
        p.write_text(t,encoding='utf-8')
    p=base/f'智评MCP介绍_{version}_历史变更.md'
    lines=p.read_text(encoding='utf-8-sig').splitlines()
    at=next(i for i,l in enumerate(lines) if l.startswith('|---'))+1
    lines.insert(at,'| 2026-10-10 | 分类引用同步 | 每日评价结果介绍的旧 16 大类 / 38 小类改为最新人工字段清单与现行 ES 字典指针；同步同源 HTML 两处文本；保留介绍稿历史定位及既有历史登记。PDF 保留发布快照，未重新发布 | 用户已完成业务分类 Excel；本轮 ES 分类知识库同步 |')
    p.write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('Updated 2 MCP markdowns, 2 same-source HTMLs, and 2 histories.')
