import {
  AuditOutlined, BookOutlined, DashboardOutlined, DatabaseOutlined, FileExcelOutlined,
  KeyOutlined, LogoutOutlined, SettingOutlined, TeamOutlined, UserOutlined,
} from '@ant-design/icons';
import { ProLayout } from '@ant-design/pro-components';
import { App as AntApp, Button, Dropdown, Form, Input, Spin, Typography } from 'antd';
import { useEffect, useState } from 'react';
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { api, setCsrf, type Profile } from './api';
import {
  AdminsPage, AuditPage, DictionaryPage, EntitlementsPage, ExportsPage, OverviewPage, ReportsPage,
  RulesPage, SettingsPage, SourcePage, TokensPage,
} from './pages';
import './styles.css';

const items = [
  { path: '/overview', name: '工作台', icon: <DashboardOutlined />, group: '概览' },
  { path: '/source', name: '数据源', icon: <DatabaseOutlined />, group: '接入', admin: true },
  { path: '/entitlements', name: '已购数据', icon: <DatabaseOutlined />, group: '接入', admin: true },
  { path: '/dictionary', name: '数据字典', icon: <BookOutlined />, group: '治理', admin: true },
  { path: '/rules', name: '业务口径', icon: <BookOutlined />, group: '治理', admin: true },
  { path: '/reports', name: '报表目录', icon: <FileExcelOutlined />, group: '治理', admin: true },
  { path: '/tokens', name: '调用令牌', icon: <KeyOutlined />, group: '访问', admin: true },
  { path: '/exports', name: '导出记录', icon: <FileExcelOutlined />, group: '访问' },
  { path: '/audit', name: '调用审计', icon: <AuditOutlined />, group: '访问' },
  { path: '/admins', name: '后台账号', icon: <TeamOutlined />, group: '系统', admin: true },
  { path: '/settings', name: '站点设置', icon: <SettingOutlined />, group: '系统', admin: true },
];

export function App() {
  const [profile, setProfile] = useState<Profile | null | undefined>(undefined);
  useEffect(() => {
    api<Profile>('/api/v1/me').then((next) => { setCsrf(next.csrf_token); setProfile(next); }).catch(() => setProfile(null));
  }, []);
  if (profile === undefined) return <div style={{ display: 'grid', placeItems: 'center', minHeight: '100vh' }}><Spin /></div>;
  return (
    <Routes>
      <Route path="/login" element={profile ? <Navigate to="/overview" replace /> : <Login onSuccess={setProfile} />} />
      <Route path="/*" element={profile ? <Shell profile={profile} onLogout={() => setProfile(null)} /> : <Navigate to="/login" replace />} />
    </Routes>
  );
}

function Login({ onSuccess }: { onSuccess: (profile: Profile) => void }) {
  const { message } = AntApp.useApp();
  const [changing, setChanging] = useState<Profile | null>(null);
  return (
    <div className="login-shell">
      <section className="login-brand">
        <Typography.Text style={{ color: 'rgba(255,255,255,.65)' }}>理财数据 MCP</Typography.Text>
        <h1>管理后台</h1>
        <p>维护已购买的数据字典和业务口径，为每个 Agent 签发调用令牌。取数和报表计算在服务端完成。</p>
      </section>
      <section className="login-panel">
        <div className="login-card">
          {changing ? (
            <Form layout="vertical" onFinish={async (values: { password: string }) => {
              await api('/api/v1/session/password', { method: 'POST', body: JSON.stringify(values) });
              onSuccess({ ...changing, must_change_password: false });
            }}>
              <Typography.Title level={3}>设置新口令</Typography.Title>
              <Form.Item name="password" label="新口令" rules={[{ required: true, min: 15, max: 128, message: '口令长度为 15 至 128 个字符' }]}>
                <Input.Password />
              </Form.Item>
              <Button type="primary" htmlType="submit" block>保存并进入</Button>
            </Form>
          ) : (
            <Form layout="vertical" onFinish={async (values: { username: string; password: string }) => {
              try {
                const next = await api<Profile>('/api/v1/session', { method: 'POST', body: JSON.stringify(values) });
                setCsrf(next.csrf_token);
                if (next.must_change_password) setChanging(next);
                else onSuccess(next);
              } catch (error) {
                message.error(error instanceof Error ? error.message : '登录失败');
              }
            }}>
              <Typography.Title level={3}>登录</Typography.Title>
              <Form.Item name="username" label="账号" rules={[{ required: true }]}><Input autoComplete="username" /></Form.Item>
              <Form.Item name="password" label="口令" rules={[{ required: true }]}><Input.Password autoComplete="current-password" /></Form.Item>
              <Button type="primary" htmlType="submit" block>登录</Button>
            </Form>
          )}
        </div>
      </section>
    </div>
  );
}

function Shell({ profile, onLogout }: { profile: Profile; onLogout: () => void }) {
  const location = useLocation();
  const navigate = useNavigate();
  const admin = profile.role === 'administrator';
  const routes = items.filter((item) => admin || !item.admin).map(({ path, name, icon }) => ({ path, name, icon }));
  return (
    <ProLayout
      title="理财数据"
      logo={false}
      layout="mix"
      fixSiderbar
      fixedHeader
      location={{ pathname: location.pathname }}
      route={{ path: '/', routes }}
      menuItemRender={(item, dom) => <Link to={item.path || '/overview'}>{dom}</Link>}
      avatarProps={{
        icon: <UserOutlined />,
        title: profile.display_name,
        render: (_props, dom) => (
          <Dropdown menu={{ items: [{ key: 'logout', icon: <LogoutOutlined />, label: '退出登录', onClick: async () => { await api('/api/v1/session/logout', { method: 'POST' }); setCsrf(''); onLogout(); navigate('/login'); } }] }}>
            {dom}
          </Dropdown>
        ),
      }}
    >
      <Routes>
        <Route path="/overview" element={<OverviewPage />} />
        <Route path="/source" element={<SourcePage />} />
        <Route path="/entitlements" element={<EntitlementsPage />} />
        <Route path="/dictionary" element={<DictionaryPage />} />
        <Route path="/rules" element={<RulesPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/tokens" element={<TokensPage />} />
        <Route path="/exports" element={<ExportsPage />} />
        <Route path="/audit" element={<AuditPage />} />
        <Route path="/admins" element={<AdminsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/overview" replace />} />
      </Routes>
    </ProLayout>
  );
}
