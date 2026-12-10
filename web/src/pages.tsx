import { PageContainer, ProTable, StatisticCard } from '@ant-design/pro-components';
import {
  Alert, App, Button, Card, Col, Descriptions, Drawer, Form, Input, Modal, Pagination, Row, Select, Space, Tag, Typography,
} from 'antd';
import { useEffect, useMemo, useRef, useState } from 'react';
import { api } from './api';

type Draft = {
  tables: Array<{
    name: string; role: string; business_name: string; database_name?: string; description: string; comment?: string; grain: string;
    keys?: string[];
    partition?: { series: string; start: string; end: string } | null;
    fields: Array<{ name: string; data_type: string; comment: string; label: string; description: string; entity_key?: string; key_flag?: string; remark?: string; queryable: boolean; filterable?: boolean; groupable?: boolean; aggregations?: string[]; missing: boolean }>;
  }>;
  rules: Array<{ id: string; name: string; kind: string; version: number; enabled: boolean; summary: string }>;
  bindings: Record<string, { table: string; columns: Record<string, string> }>;
  formulas: Record<string, { status: string; version: number; definition: string }>;
  unauthorized_tables: string[];
};

type DictionaryDiff = {
  changes: Array<{ table: string; column: string; before: string; after: string; kind?: string }>;
  unknown: Array<{ table: string; column: string; reason?: string }>;
  added_tables: string[];
  outside_license?: string[];
  rows: number;
  change_count?: number;
};

type Coverage = {
  dictionary_tables: number;
  dictionary_fields: number;
  purchased_fields: number;
  matched_fields: number;
  queryable_fields: number;
  verified_fields: number;
  field_coverage: { numerator: number; denominator: number };
  analysis_coverage: { numerator: number; denominator: number };
  gaps: { unauthorized: number; unsynced: number; missing: number };
  by_library: Array<{ library: string; dictionary_fields: number; queryable_fields: number }>;
  deep_themes: string[];
  fields: Array<{ table: string; field: string; status: string; filterable: boolean; groupable: boolean; aggregations: string[] }>;
};

const coverageColor: Record<string, string> = {
  可查明细: 'success', 已验证分析: 'processing', 未授权: 'default', 未同步: 'warning', 字段缺失: 'error', 已登记: 'default',
};

function useData<T>(path: string) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const reload = () => {
    setLoading(true);
    api<T>(path).then(setData).catch((reason: Error) => setError(reason.message)).finally(() => setLoading(false));
  };
  useEffect(reload, [path]);
  return { data, error, loading, reload };
}

export function DictionaryPage() {
  const { message } = App.useApp();
  const [draft, setDraft] = useState<Draft>();
  const [revision, setRevision] = useState(0);
  const [current, setCurrent] = useState('');
  const [editing, setEditing] = useState<{ name: string; description: string; remark: string }>();
  const [importOpen, setImportOpen] = useState(false);
  const [importFile, setImportFile] = useState<File>();
  const [imported, setImported] = useState<DictionaryDiff>();
  const [tableQuery, setTableQuery] = useState('');
  const [fieldQuery, setFieldQuery] = useState('');
  const [tablePage, setTablePage] = useState(1);
  const [tableNote, setTableNote] = useState('');
  const [coverage, setCoverage] = useState<Coverage>();
  const fileRef = useRef<HTMLInputElement>(null);
  const load = () => Promise.all([
    api<{ revision: number; draft: Draft }>('/api/v1/catalog'),
    api<Coverage>('/api/v1/catalog/coverage').catch(() => undefined),
  ]).then(([payload, covered]) => {
    setDraft(payload.draft); setRevision(payload.revision); setCoverage(covered);
    setCurrent((name) => name || payload.draft.tables[0]?.name || '');
  });
  useEffect(() => { load().catch((reason: Error) => message.error(reason.message)); }, []);
  const matchedTables = useMemo(() => {
    const query = tableQuery.trim().toLowerCase();
    return (draft?.tables ?? []).filter((item) => {
      if (!query) return true;
      const text = [item.name, item.business_name, item.database_name || '', item.description, ...(item.keys ?? []), ...item.fields.flatMap((field) => [field.name, field.label, field.description, field.data_type, field.remark || '', field.key_flag || ''])].join('\n').toLowerCase();
      return text.includes(query);
    });
  }, [draft, tableQuery]);
  useEffect(() => {
    if (matchedTables.length > 0 && !matchedTables.some((item) => item.name === current)) setCurrent(matchedTables[0].name);
  }, [matchedTables, current]);
  const table = draft?.tables.find((item) => item.name === current);
  useEffect(() => { setTableNote(table?.description ?? ''); }, [table?.name, table?.description]);
  const visibleFields = table?.fields.filter((field) => {
    const query = fieldQuery.trim().toLowerCase();
    if (!query) return true;
    return [field.name, field.label, field.description, field.remark || '', field.key_flag || '', field.data_type].join('\n').toLowerCase().includes(query);
  }) ?? [];
  const tablePageItems = matchedTables.slice((tablePage - 1) * 12, tablePage * 12);
  return (
    <PageContainer title="数据字典" subTitle={`已发布版本 ${revision}`} extra={<Space>
      <Button onClick={() => { setImportFile(undefined); setImported(undefined); setImportOpen(true); }}>导入字典</Button>
      <input ref={fileRef} hidden type="file" accept=".csv,.xlsx,text/csv" onChange={async (event) => {
        const file = event.target.files?.[0];
        event.target.value = '';
        if (!file) return;
        setImportFile(file);
        const body = new FormData();
        body.append('file', file);
        try {
          setImported(await api<DictionaryDiff>('/api/v1/catalog/import/preview', { method: 'POST', body }));
        } catch (reason) {
          setImported(undefined);
          message.error(reason instanceof Error ? reason.message : '字典无法读取');
        }
      }} />
      <Button onClick={async () => { await api('/api/v1/source/sync', { method: 'POST' }); await load(); message.success('已同步表结构到草稿'); }}>同步表结构</Button>
      <Button onClick={async () => { await api('/api/v1/catalog/publish', { method: 'POST' }); await load(); message.success('字典已发布'); }}>发布</Button>
    </Space>}>
      {coverage && <Card style={{ marginBottom: 16 }} title="覆盖清单">
        <Row gutter={[16, 16]}>
          <Col xs={12} lg={4}><StatisticCard statistic={{ title: '字典字段', value: coverage.dictionary_fields }} /></Col>
          <Col xs={12} lg={4}><StatisticCard statistic={{ title: '已授权', value: coverage.purchased_fields }} /></Col>
          <Col xs={12} lg={4}><StatisticCard statistic={{ title: '实库匹配', value: coverage.matched_fields }} /></Col>
          <Col xs={12} lg={4}><StatisticCard statistic={{ title: '可查明细', value: coverage.queryable_fields }} /></Col>
          <Col xs={12} lg={4}><StatisticCard statistic={{ title: '已验证分析', value: coverage.verified_fields }} /></Col>
          <Col xs={12} lg={4}><StatisticCard statistic={{ title: '字典表条目', value: coverage.dictionary_tables }} /></Col>
        </Row>
        <Typography.Paragraph style={{ marginTop: 12, marginBottom: 8 }}>
          字段覆盖率 {coverage.field_coverage.numerator}/{coverage.field_coverage.denominator || 0}，分子是实际可查，分母是已授权字段。实库匹配、可查明细和已验证分析分开计数。
          爱玛周报口径验证率 {coverage.analysis_coverage.numerator}/{coverage.analysis_coverage.denominator || 0}，目前只计入{coverage.deep_themes.join('、')}。
        </Typography.Paragraph>
        <Space wrap>
          <Tag>未授权 {coverage.gaps.unauthorized}</Tag>
          <Tag color="warning">未同步 {coverage.gaps.unsynced}</Tag>
          <Tag color="error">字段缺失 {coverage.gaps.missing}</Tag>
          {coverage.by_library.map((item) => <Tag key={item.library}>{item.library} {item.queryable_fields}/{item.dictionary_fields}</Tag>)}
        </Space>
      </Card>}
      <Row gutter={16}>
        <Col xs={24} md={8}>
          <Card title={`表 ${matchedTables.length}/${draft?.tables.length ?? 0}`}>
            <Input.Search allowClear placeholder="表名或字段" value={tableQuery} onChange={(event) => { setTableQuery(event.target.value); setTablePage(1); }} />
            <div style={{ marginTop: 12 }}>
              {tablePageItems.map((item) => (
                  <button key={item.name} type="button" onClick={() => { setCurrent(item.name); setFieldQuery(''); }} style={{
                    display: 'block', width: '100%', textAlign: 'left', border: 0, font: 'inherit', color: 'inherit',
                    background: item.name === current ? '#e6f4ff' : 'transparent', borderRadius: 6, padding: '8px 10px', cursor: 'pointer',
                  }}>
                    <Typography.Text ellipsis style={{ display: 'block', maxWidth: '100%' }}>{item.business_name || item.name}</Typography.Text>
                    <Typography.Text type="secondary" ellipsis style={{ display: 'block', maxWidth: '100%' }}>{item.business_name ? item.name : (item.description || item.comment || '暂无说明')}</Typography.Text>
                  </button>
              ))}
              {matchedTables.length === 0 && <Typography.Text type="secondary">没有匹配的表</Typography.Text>}
            </div>
            {matchedTables.length > 12 && <Pagination size="small" style={{ marginTop: 12 }} current={tablePage} pageSize={12} total={matchedTables.length} onChange={setTablePage} showSizeChanger={false} />}
          </Card>
        </Col>
        <Col xs={24} md={16}>
          {table && <Card title={table.business_name || table.name} extra={table.database_name || undefined} style={{ marginBottom: 16 }}>
            <Descriptions size="small" column={1} style={{ marginBottom: 12 }}>
              <Descriptions.Item label="表名">{table.name}</Descriptions.Item>
              {!!table.keys?.length && <Descriptions.Item label="业务主键">{table.keys.join(', ')}</Descriptions.Item>}
            </Descriptions>
            <Form layout="vertical" onFinish={async () => {
              if (!draft) return;
              const next: Draft = {
                ...draft,
                tables: draft.tables.map((item) => item.name === table.name ? { ...item, description: tableNote } : item),
              };
              await api('/api/v1/catalog/draft', { method: 'PUT', body: JSON.stringify(next) });
              setDraft(next);
              message.success('表说明已写入草稿');
            }}>
              <Form.Item label="表说明" style={{ marginBottom: 12 }}>
                <Input.TextArea rows={2} value={tableNote} placeholder={table.comment || '这张表是做什么的'} onChange={(event) => setTableNote(event.target.value)} />
              </Form.Item>
              <Button htmlType="submit" disabled={tableNote === table.description}>保存表说明</Button>
            </Form>
          </Card>}
          {table && <ProTable
            rowKey="name" search={false} options={false} dataSource={visibleFields} pagination={{ pageSize: 12 }}
            headerTitle="字段"
            toolBarRender={() => [
              <Input.Search key="field" allowClear placeholder="筛选当前表的字段" style={{ width: 220 }} value={fieldQuery} onChange={(event) => setFieldQuery(event.target.value)} />,
            ]}
            columns={[
              { title: '字段', dataIndex: 'name' },
              { title: '类型', dataIndex: 'data_type' },
              { title: '中文注释', dataIndex: 'description' },
              { title: '主键', dataIndex: 'key_flag', render: (_, field) => field.key_flag || '-' },
              { title: '字段备注', dataIndex: 'remark', ellipsis: true, render: (_, field) => field.remark || '-' },
              { title: '状态', render: (_, field) => {
                const status = coverage?.fields.find((item) => item.table === table.name && item.field === field.name)?.status
                  || (field.missing ? '字段缺失' : field.queryable ? '可查明细' : '未同步');
                return <Tag color={coverageColor[status]}>{status}</Tag>;
              } },
              { title: '能力', render: (_, field) => <Space size={4} wrap>
                {field.queryable && <Tag>可查询</Tag>}
                {field.queryable && field.filterable !== false && <Tag>可筛选</Tag>}
                {field.groupable && <Tag>可分组</Tag>}
                {(field.aggregations || []).map((item) => <Tag key={item}>{item}</Tag>)}
              </Space> },
              { title: '操作', render: (_, field) => <Button type="link" onClick={() => setEditing({ name: field.name, description: field.description, remark: field.remark || '' })}>编辑</Button> },
            ]}
          />}
          <Modal title="编辑字段说明" open={!!editing} onCancel={() => setEditing(undefined)} onOk={async () => {
            if (!draft || !editing || !table) return;
            const next: Draft = {
              ...draft,
              tables: draft.tables.map((item) => item.name === table.name ? {
                ...item,
                fields: item.fields.map((field) => field.name === editing.name ? { ...field, description: editing.description, remark: editing.remark } : field),
              } : item),
            };
            await api('/api/v1/catalog/draft', { method: 'PUT', body: JSON.stringify(next) });
            setDraft(next);
            setEditing(undefined);
            message.success('已写入草稿');
          }}>
            <Form layout="vertical">
              <Form.Item label="中文注释"><Input.TextArea value={editing?.description} onChange={(event) => setEditing((value) => value && { ...value, description: event.target.value })} /></Form.Item>
              <Form.Item label="字段备注"><Input.TextArea value={editing?.remark} onChange={(event) => setEditing((value) => value && { ...value, remark: event.target.value })} /></Form.Item>
            </Form>
          </Modal>
          <Modal
            title="导入字典"
            open={importOpen}
            width={640}
            okText="确认导入"
            okButtonProps={{ disabled: !imported || !importFile }}
            onCancel={() => setImportOpen(false)}
            onOk={async () => {
              if (!importFile) return;
              const body = new FormData();
              body.append('file', importFile);
              try {
                const diff = await api<DictionaryDiff>('/api/v1/catalog/import', { method: 'POST', body });
                setImported(diff);
                await load();
                setImportOpen(false);
                message.success(`已导入 ${diff.rows} 行到草稿，发布后才会被查询使用`);
              } catch (reason) {
                message.error(reason instanceof Error ? reason.message : '导入失败');
              }
            }}
          >
            <Typography.Paragraph type="secondary">可以上传外发字典 xlsx，程序读取其中的「汇总表」。也可以上传原来的 CSV，表头为表名、字段名、字段说明。未购买的表会写入字典，发布后只有已购买的表能被查询。确认前不会写入草稿。</Typography.Paragraph>
            <Button onClick={() => fileRef.current?.click()}>{importFile ? importFile.name : '选择文件'}</Button>
            {imported && <>
              <Typography.Paragraph style={{ marginTop: 16 }}>读取 {imported.rows} 行，将修改 {imported.change_count ?? imported.changes.length} 处。</Typography.Paragraph>
              {imported.added_tables.length > 0 && <Alert type="info" showIcon style={{ marginBottom: 12 }} message={`${imported.added_tables.length} 张表按字典登记，字段在同步到库结构前不可查询`} />}
              {(imported.outside_license?.length ?? 0) > 0 && <Alert type="info" showIcon style={{ marginBottom: 12 }} message={`${imported.outside_license?.length} 张表不在当前购买范围内，会保留在字典里，不会进入可查询目录`} />}
              {imported.changes.slice(0, 20).map((item) => (
                <Typography.Paragraph key={`${item.kind || 'field'}.${item.table}.${item.column}`}>
                  {item.column ? `${item.table}.${item.column}` : item.table}：{item.before || '（空）'} → {item.after || '（空）'}
                </Typography.Paragraph>
              ))}
              {imported.unknown.length > 0 && <Alert type="warning" showIcon message={`${imported.unknown.length} 个字段不在已同步的表结构中，确认后会按字典登记并标为尚未同步`} />}
            </>}
          </Modal>
        </Col>
      </Row>
    </PageContainer>
  );
}

type Token = { subject: string; display_name: string; department: string; enabled: boolean; expires_at: string | null; allowed_reports: string[]; revision: number; last_used_at: string | null };

export function TokensPage() {
  const { message, modal } = App.useApp();
  const view = useData<Token[]>('/api/v1/tokens');
  const [open, setOpen] = useState(false);
  const [issued, setIssued] = useState<{ name: string; token: string }>();
  return (
    <PageContainer title="调用令牌" extra={<Button type="primary" onClick={() => setOpen(true)}>新建</Button>}>
      <ProTable<Token> rowKey="subject" search={false} options={false} loading={view.loading} dataSource={view.data || []} columns={[
        { title: '名称', dataIndex: 'display_name' },
        { title: '部门', dataIndex: 'department' },
        { title: '状态', render: (_, row) => <Tag color={row.enabled ? 'success' : 'default'}>{row.enabled ? '启用' : '停用'}</Tag> },
        { title: '报表范围', render: (_, row) => row.allowed_reports.length ? row.allowed_reports.join('、') : '全部已启用报表' },
        { title: '最近使用', dataIndex: 'last_used_at' },
        { title: '操作', render: (_, row) => <Space>
          <Button type="link" onClick={() => modal.confirm({ title: '更换令牌', content: '旧令牌和它的下载链接会立即失效。', onOk: async () => {
            const payload = await api<{ token: string; caller: Token }>(`/api/v1/tokens/${row.subject}/rotate`, { method: 'POST' });
            setIssued({ name: row.display_name, token: payload.token });
            view.reload();
          } })}>更换</Button>
          <Button type="link" disabled={!row.enabled} onClick={() => modal.confirm({ title: '停用令牌', content: `${row.display_name} 将不能再调用 MCP。`, onOk: async () => {
            await api(`/api/v1/tokens/${row.subject}/disable`, { method: 'POST' });
            message.success('已停用');
            view.reload();
          } })}>停用</Button>
        </Space> },
      ]} />
      <Drawer title="新建调用令牌" open={open} onClose={() => setOpen(false)} width={420}>
        <Form layout="vertical" onFinish={async (values: { display_name: string; department: string; allowed_reports?: string[] }) => {
          const payload = await api<{ token: string }>( '/api/v1/tokens', { method: 'POST', body: JSON.stringify({ ...values, allowed_reports: values.allowed_reports || [] }) });
          setIssued({ name: values.display_name, token: payload.token });
          setOpen(false);
          view.reload();
        }}>
          <Form.Item name="display_name" label="名称" rules={[{ required: true }]}><Input placeholder="资金部 Agent" /></Form.Item>
          <Form.Item name="department" label="部门"><Input /></Form.Item>
          <Form.Item name="allowed_reports" label="允许的报表"><Select mode="multiple" allowClear placeholder="不选则允许全部已启用报表" options={[
            ['latest_nav', '最新净值'], ['nav_history', '净值历史'], ['disclosed_return', '披露收益率'],
            ['nav_return', '区间收益'], ['max_drawdown', '最大回撤'], ['product_evaluation', '产品评价'],
          ].map(([value, label]) => ({ value, label }))} /></Form.Item>
          <Button type="primary" htmlType="submit">签发</Button>
        </Form>
      </Drawer>
      <Modal open={!!issued} title="调用令牌" onCancel={() => setIssued(undefined)} footer={<Button type="primary" onClick={() => setIssued(undefined)}>完成</Button>}>
        <Alert type="info" showIcon message="令牌只在这里显示一次。请交给对应的 Agent，不要写入业务库。" style={{ marginBottom: 12 }} />
        <Typography.Paragraph copyable>{issued?.token}</Typography.Paragraph>
      </Modal>
    </PageContainer>
  );
}

export function ExportsPage() {
  const view = useData<Array<Record<string, string | number>>>('/api/v1/exports');
  return (
    <PageContainer title="导出记录" loading={view.loading}>
      <ProTable rowKey="id" search={false} options={false} dataSource={view.data || []} columns={[
        { title: '时间', dataIndex: 'created_at' },
        { title: '调用方', dataIndex: 'caller_subject' },
        { title: '报表', dataIndex: 'report_id' },
        { title: '格式', dataIndex: 'format' },
        { title: '行数', dataIndex: 'row_count' },
        { title: '大小', dataIndex: 'size_bytes' },
        { title: '状态', dataIndex: 'status' },
        { title: '到期', dataIndex: 'expires_at' },
      ]} />
    </PageContainer>
  );
}

export function AuditPage() {
  const view = useData<Array<Record<string, unknown>>>('/api/v1/audit');
  return (
    <PageContainer title="调用审计" loading={view.loading}>
      <ProTable rowKey="id" search={false} options={false} dataSource={view.data || []} columns={[
        { title: '时间', dataIndex: 'at' },
        { title: '主体', dataIndex: 'actor' },
        { title: '动作', dataIndex: 'action' },
        { title: '结果', dataIndex: 'outcome' },
        { title: '详情', render: (_, row) => <Typography.Text ellipsis style={{ maxWidth: 360 }}>{JSON.stringify(row.detail)}</Typography.Text> },
      ]} />
    </PageContainer>
  );
}
