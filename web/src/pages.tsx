import { PageContainer, ProTable, StatisticCard } from '@ant-design/pro-components';
import {
  Alert, App, Button, Card, Col, Descriptions, Drawer, Form, Input, Modal, Pagination, Row, Select, Space, Switch, Tag, Typography,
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

const statusText: Record<string, string> = {
  ready: '可用', unpublished: '未发布', missing_fields: '缺字段', not_purchased: '未购买',
};
const statusColor: Record<string, string> = {
  ready: 'success', unpublished: 'warning', missing_fields: 'error', not_purchased: 'default',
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

export function OverviewPage() {
  const view = useData<Record<string, unknown>>('/api/v1/overview');
  const data = view.data as {
    tokens_enabled: number; calls_today: number; failures_today: number; exports_today: number; catalog_revision: number;
    alerts: Array<{ level: 'error' | 'warning'; message: string }>;
    recent_calls: Array<Record<string, string>>;
    reports: Array<{ id: string; name: string; status: string; reason: string }>;
    source: { business: ConnectionCard; platform: ConnectionCard };
  } | undefined;
  return (
    <PageContainer title="工作台" loading={view.loading}>
      {view.error && <Alert type="error" message={view.error} style={{ marginBottom: 16 }} />}
      {data && <>
        <Row gutter={[16, 16]}>
          <Col xs={24} sm={12} lg={4}><StatisticCard statistic={{ title: '启用令牌', value: data.tokens_enabled }} /></Col>
          <Col xs={24} sm={12} lg={5}><StatisticCard statistic={{ title: '今日调用', value: data.calls_today }} /></Col>
          <Col xs={24} sm={12} lg={5}><StatisticCard statistic={{ title: '今日失败', value: data.failures_today }} /></Col>
          <Col xs={24} sm={12} lg={5}><StatisticCard statistic={{ title: '今日导出', value: data.exports_today }} /></Col>
          <Col xs={24} sm={12} lg={5}><StatisticCard statistic={{ title: '字典版本', value: data.catalog_revision }} /></Col>
        </Row>
        <Space direction="vertical" style={{ width: '100%', marginTop: 16 }}>
          {data.alerts.map((item) => <Alert key={item.message} type={item.level} showIcon message={item.message} />)}
        </Space>
        <Row gutter={16} style={{ marginTop: 16 }}>
          <Col xs={24} lg={14}>
            <Card title="最近调用">
              <ProTable rowKey="id" search={false} options={false} pagination={false} dataSource={data.recent_calls} columns={[
                { title: '时间', dataIndex: 'at' },
                { title: '调用方', dataIndex: 'actor' },
                { title: '结果', dataIndex: 'outcome', render: (_, row) => <Tag color={row.outcome === 'ok' ? 'success' : 'error'}>{row.outcome}</Tag> },
                { title: '报表', render: (_, row) => String((row.detail as unknown as { report_id?: string })?.report_id || '') },
              ]} />
            </Card>
          </Col>
          <Col xs={24} lg={10}>
            <Card title="报表就绪">
              {data.reports.map((item) => (
                <div key={item.id} style={{ display: 'flex', justifyContent: 'space-between', padding: '8px 0' }}>
                  <span>{item.name}</span>
                  <Tag color={statusColor[item.status]}>{statusText[item.status]}</Tag>
                </div>
              ))}
            </Card>
            <Card title="理财库 · 只读" style={{ marginTop: 16 }}>
              <ConnectionFacts connection={data.source.business} />
            </Card>
          </Col>
        </Row>
      </>}
    </PageContainer>
  );
}

type ConnectionCard = {
  dialect: string; host?: string; database?: string; username?: string; tls: boolean; access: string;
  last_probe?: { ok: boolean; latency_ms?: number } | null;
};

function ConnectionFacts({ connection }: { connection: ConnectionCard }) {
  return (
    <Descriptions column={1} size="small">
      <Descriptions.Item label="权限">{connection.access === 'read_write' ? '读写' : '只读'}</Descriptions.Item>
      <Descriptions.Item label="地址">{connection.host || '本地文件'}</Descriptions.Item>
      <Descriptions.Item label="库名">{connection.database || '—'}</Descriptions.Item>
      <Descriptions.Item label="账号">{connection.username || '—'}</Descriptions.Item>
      <Descriptions.Item label="TLS">{connection.tls ? '已启用' : '未启用'}</Descriptions.Item>
      {connection.last_probe && <Descriptions.Item label="最近探测">{connection.last_probe.ok ? '成功' : '失败'} {connection.last_probe.latency_ms ?? ''} ms</Descriptions.Item>}
    </Descriptions>
  );
}

export function SourcePage() {
  const { message } = App.useApp();
  const view = useData<{ platform: ConnectionCard; business: ConnectionCard }>('/api/v1/source');
  return (
    <PageContainer title="数据源" extra={<Button type="primary" onClick={async () => {
      const result = await api<{ ok: boolean; latency_ms: number }>('/api/v1/source/test', { method: 'POST' });
      message.info(result.ok ? `理财库连接成功，${result.latency_ms} ms` : '理财库连接失败');
      view.reload();
    }}>测试理财库</Button>}>
      {view.data && <Row gutter={16}>
        <Col xs={24} lg={12}><Card title="MCP 数据库 · 读写"><ConnectionFacts connection={view.data.platform} /></Card></Col>
        <Col xs={24} lg={12}><Card title="理财数据库 · 只读"><ConnectionFacts connection={view.data.business} /></Card></Col>
      </Row>}
      <Typography.Paragraph type="secondary" style={{ marginTop: 16 }}>两个库使用不同账号。MCP 库保存令牌、字典、口径和审计。理财库只授予已购买表的 SELECT。口令不在页面上回显。</Typography.Paragraph>
    </PageContainer>
  );
}

export function EntitlementsPage() {
  const view = useData<Record<string, unknown>>('/api/v1/entitlements');
  const data = view.data as { customer: string; expires_on: string; valid: boolean; reason: string; packages: string[]; tables: string[]; unauthorized_tables: string[] } | undefined;
  return (
    <PageContainer title="已购数据" loading={view.loading}>
      {data && <>
        <Alert type={data.valid ? 'success' : 'error'} showIcon message={data.valid ? `${data.customer} 的许可有效，至 ${data.expires_on}` : data.reason} style={{ marginBottom: 16 }} />
        <Card title="数据包">{data.packages.map((item) => <Tag key={item}>{item}</Tag>)}</Card>
        <Card title="已购买的表" style={{ marginTop: 16 }}>{data.tables.map((item) => <Tag key={item} color="blue">{item}</Tag>)}</Card>
        <Card title="同步时看到、但不在许可内的表" style={{ marginTop: 16 }}>
          {data.unauthorized_tables.length ? data.unauthorized_tables.map((item) => <Tag key={item}>{item}</Tag>) : '无'}
        </Card>
      </>}
    </PageContainer>
  );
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

export function RulesPage() {
  const { message } = App.useApp();
  const [draft, setDraft] = useState<Draft>();
  const load = () => api<{ draft: Draft }>('/api/v1/catalog').then((payload) => setDraft(payload.draft));
  useEffect(() => { load().catch((reason: Error) => message.error(reason.message)); }, []);
  async function save(next: Draft, publish = false) {
    await api('/api/v1/catalog/draft', { method: 'PUT', body: JSON.stringify(next) });
    if (publish) await api('/api/v1/catalog/publish', { method: 'POST' });
    setDraft(next);
    message.success(publish ? '口径已发布' : '草稿已保存');
  }
  return (
    <PageContainer title="业务口径" extra={<Button type="primary" disabled={!draft} onClick={() => draft && save(draft, true)}>发布</Button>}>
      {draft && <>
        <ProTable rowKey="id" search={false} options={false} pagination={false} dataSource={draft.rules} columns={[
          { title: '名称', dataIndex: 'name' },
          { title: '类型', dataIndex: 'kind', render: (_, rule) => rule.kind === 'fixed' ? '表固定条件' : '命名口径' },
          { title: '说明', dataIndex: 'summary' },
          { title: '版本', dataIndex: 'version' },
          { title: '启用', render: (_, rule) => <Switch checked={rule.enabled} onChange={(checked) => {
            const next = { ...draft, rules: draft.rules.map((item) => item.id === rule.id ? { ...item, enabled: checked } : item) };
            setDraft(next); void save(next);
          }} /> },
        ]} />
        <Card title="公式" style={{ marginTop: 16 }}>
          {Object.entries(draft.formulas).map(([id, formula]) => (
            <div key={id} style={{ marginBottom: 16 }}>
              <Space>
                <Typography.Text strong>{id}</Typography.Text>
                <Tag color={formula.status === 'published' ? 'success' : 'warning'}>{formula.status === 'published' ? '已发布' : '未发布'}</Tag>
                {formula.status !== 'published' && <Button size="small" onClick={() => {
                  const next = { ...draft, formulas: { ...draft.formulas, [id]: { ...formula, status: 'published' } } };
                  void save(next, true);
                }}>确认并发布</Button>}
              </Space>
              <Typography.Paragraph type="secondary">{formula.definition}</Typography.Paragraph>
            </div>
          ))}
        </Card>
        <Card title="绑定" style={{ marginTop: 16 }}>
          <Descriptions style={{ marginBottom: 16 }}>
            {Object.entries(draft.bindings).map(([role, binding]) => (
              <Descriptions.Item key={role} label={role}>{binding.table}</Descriptions.Item>
            ))}
          </Descriptions>
          <Form layout="vertical" onFinish={async (values: { table: string; subject_id: string; evaluated_on: string; rating: string; agency: string; valid: string }) => {
            const columns = Object.fromEntries(Object.entries({
              subject_id: values.subject_id, evaluated_on: values.evaluated_on, rating: values.rating, agency: values.agency, valid: values.valid,
            }).filter(([, value]) => value));
            const next: Draft = { ...draft, bindings: { ...draft.bindings, evaluation: { table: values.table, columns } } };
            await save(next);
          }}>
            <Typography.Text strong>评价表</Typography.Text>
            <Form.Item name="table" label="物理表" rules={[{ required: true }]}><Select options={draft.tables.map((table) => ({ value: table.name, label: table.name }))} /></Form.Item>
            <Form.Item name="subject_id" label="评价对象列" initialValue="subject_id"><Input /></Form.Item>
            <Form.Item name="evaluated_on" label="评价日列" initialValue="evaluated_on"><Input /></Form.Item>
            <Form.Item name="rating" label="等级或分数列" initialValue="rating"><Input /></Form.Item>
            <Form.Item name="agency" label="评价机构列" initialValue="agency"><Input /></Form.Item>
            <Form.Item name="valid" label="有效标志列" initialValue="valid"><Input /></Form.Item>
            <Button htmlType="submit">保存评价绑定</Button>
          </Form>
        </Card>
      </>}
    </PageContainer>
  );
}

export function ReportsPage() {
  const { message } = App.useApp();
  const view = useData<Array<{ id: string; name: string; status: string; reason: string; definition: string }>>('/api/v1/reports');
  const templates = useData<Array<{ id: string; name: string; themes: string[]; output: { note: string }; calculations: Array<{ label: string; windows: number[] }> }>>('/api/v1/reports/templates');
  const [active, setActive] = useState<string>();
  const [result, setResult] = useState<Record<string, unknown>>();
  return (
    <PageContainer title="报表目录" loading={view.loading}>
      {(templates.data || []).map((item) => (
        <Card key={item.id} title={item.name} style={{ marginBottom: 16 }} extra={<Tag color="processing">配置</Tag>}>
          <Space wrap>{item.themes.map((theme) => <Tag key={theme}>{theme}</Tag>)}</Space>
          <Typography.Paragraph style={{ marginTop: 12 }}>{item.calculations.map((calc) => `${calc.label} ${calc.windows.join('/')} 天`).join('；')}</Typography.Paragraph>
          <Typography.Paragraph type="secondary">{item.output.note} 模板外的已接入字段，改字段选择即可导出，不必新做接口。</Typography.Paragraph>
        </Card>
      ))}
      <Row gutter={[16, 16]}>
        {(view.data || []).map((item) => (
          <Col xs={24} md={12} xl={8} key={item.id}>
            <Card title={item.name} extra={<Tag color={statusColor[item.status]}>{statusText[item.status]}</Tag>} actions={[
              <Button key="run" type="link" disabled={item.status !== 'ready'} onClick={() => { setActive(item.id); setResult(undefined); }}>试跑</Button>,
            ]}>
              <Typography.Paragraph>{item.definition}</Typography.Paragraph>
              {item.reason && <Typography.Text type="secondary">{item.reason}</Typography.Text>}
            </Card>
          </Col>
        ))}
      </Row>
      <Drawer title="试跑" open={!!active} width={560} onClose={() => setActive(undefined)}>
        <Form layout="vertical" onFinish={async (values: { codes: string; start?: string; end?: string; as_of?: string }) => {
          try {
            const payload = await api<Record<string, unknown>>(`/api/v1/reports/${active}/preview`, {
              method: 'POST',
              body: JSON.stringify({
                product_codes: values.codes.split(/[\s,，]+/).filter(Boolean),
                start: values.start || null, end: values.end || null, as_of: values.as_of || null,
              }),
            });
            setResult(payload);
          } catch (error) {
            message.error(error instanceof Error ? error.message : '试跑失败');
          }
        }}>
          <Form.Item name="codes" label="登记编码" rules={[{ required: true }]}><Input.TextArea placeholder="多个编码用空格或逗号分隔" /></Form.Item>
          <Form.Item name="start" label="开始日期"><Input placeholder="YYYY-MM-DD" /></Form.Item>
          <Form.Item name="end" label="结束日期"><Input placeholder="YYYY-MM-DD" /></Form.Item>
          <Form.Item name="as_of" label="计算日"><Input placeholder="披露收益率使用" /></Form.Item>
          <Button type="primary" htmlType="submit">运行</Button>
        </Form>
        {result && <Alert style={{ marginTop: 16 }} type="info" message={String(result.summary || '')} />}
      </Drawer>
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

export function AdminsPage() {
  const { message } = App.useApp();
  const view = useData<Array<{ username: string; display_name: string; role: string; enabled: boolean }>>('/api/v1/admins');
  const [open, setOpen] = useState(false);
  return (
    <PageContainer title="后台账号" extra={<Button type="primary" onClick={() => setOpen(true)}>新建</Button>}>
      <ProTable rowKey="username" search={false} options={false} loading={view.loading} dataSource={view.data || []} columns={[
        { title: '账号', dataIndex: 'username' },
        { title: '姓名', dataIndex: 'display_name' },
        { title: '角色', dataIndex: 'role', render: (_, row) => row.role === 'administrator' ? '系统管理员' : '审计员' },
        { title: '状态', render: (_, row) => <Tag color={row.enabled ? 'success' : 'default'}>{row.enabled ? '启用' : '停用'}</Tag> },
        { title: '操作', render: (_, row) => <Button type="link" disabled={!row.enabled} onClick={async () => {
          await api(`/api/v1/admins/${row.username}/disable`, { method: 'POST' });
          message.success('已停用');
          view.reload();
        }}>停用</Button> },
      ]} />
      <Drawer title="新建账号" open={open} onClose={() => setOpen(false)}>
        <Form layout="vertical" onFinish={async (values) => {
          await api('/api/v1/admins', { method: 'POST', body: JSON.stringify(values) });
          setOpen(false);
          view.reload();
        }}>
          <Form.Item name="username" label="账号" rules={[{ required: true, min: 3 }]}><Input /></Form.Item>
          <Form.Item name="display_name" label="姓名" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="role" label="角色" rules={[{ required: true }]}><Select options={[{ value: 'administrator', label: '系统管理员' }, { value: 'auditor', label: '审计员' }]} /></Form.Item>
          <Form.Item name="password" label="临时口令" rules={[{ required: true, min: 15 }]}><Input.Password /></Form.Item>
          <Button type="primary" htmlType="submit">创建</Button>
        </Form>
      </Drawer>
    </PageContainer>
  );
}

export function SettingsPage() {
  const { message } = App.useApp();
  const view = useData<Record<string, string | number>>('/api/v1/settings');
  return (
    <PageContainer title="站点设置" loading={view.loading}>
      {view.data && <>
        <Descriptions bordered style={{ marginBottom: 16 }}>
          <Descriptions.Item label="客户">{view.data.customer || '—'}</Descriptions.Item>
          <Descriptions.Item label="MCP 地址">{view.data.mcp_url}</Descriptions.Item>
        </Descriptions>
        <Button href="/api/v1/skill" style={{ marginBottom: 16 }}>下载 Skill 说明</Button>
        <Form layout="vertical" initialValues={view.data} onFinish={async (values) => {
          await api('/api/v1/settings', { method: 'PUT', body: JSON.stringify(values) });
          message.success('已保存');
        }}>
          <Form.Item name="download_ttl_seconds" label="下载链接有效秒数"><Input /></Form.Item>
          <Form.Item name="retention_days" label="成果保留天数"><Input /></Form.Item>
          <Form.Item name="share_limit" label="单次主份额上限"><Input /></Form.Item>
          <Form.Item name="display_note" label="补充说明"><Input /></Form.Item>
          <Button type="primary" htmlType="submit">保存</Button>
        </Form>
      </>}
    </PageContainer>
  );
}
