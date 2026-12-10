# 客户内网部署

在客户服务器解包，从包含 `compose.yaml` 的目录执行以下命令。部署需要 Docker Compose、客户授权的 Doris 连接，以及由供应方签发的客户许可。没有正式日终持仓时，可以验收申购台账查询；正式持仓数据由客户在内网补充并自行核对。

## 配置

1. 运行 `bash deploy/configure-database.sh` 配置 Doris。脚本默认使用 `192.168.16.53:9033`、账号 `funds_user` 和默认库 `ods_lhzp`，会提示输入口令并自动处理 URL 特殊字符。首次运行会从模板创建 `.env`，后续运行保留平台库等其他配置。
2. 在 `.env` 填写独立的 MySQL root 和平台账号口令。首次部署的平台账号口令可用 `openssl rand -hex 32` 生成。Linux 上对部署凭据文件执行 `chmod 600 .env`。
3. 将客户签名许可 `license.json` 和对应公钥 `license-public.pem` 放到 `WEALTH_LICENSE_DIR` 指定目录。由供应方保管签名私钥。需要使用爱玛概况时，许可应包含 `customer` 数据包及获准使用的正式持仓表和申购登记表。
4. 将 `PUBLIC_BASE_URL` 配成客户访问的 HTTPS 根地址，用于导出链接。默认端口只绑定在宿主机环回地址，可由主机上的反向代理转发。

## 首次部署

```sh
bash deploy/deploy.sh
```

初始化会检查业务库连接、提示设置首个管理员口令并发布初始字典。用后台签发调用令牌，在 WorkBuddy 中配置 `<PUBLIC_BASE_URL>/mcp` 和 `Authorization: Bearer <调用令牌>`，再导入配套的 `wealth-report.zip`。

## 从旧包升级

升级前备份平台 MySQL 数据和旧容器 `/app/var` 中需要保留的签名密钥、许可证及导出。继续使用原 Compose 项目名和平台库卷。新解压目录可能改变默认项目名，运行脚本前可通过 `export COMPOSE_PROJECT_NAME=原项目名` 固定。已有 MySQL 卷里的实际账号口令要与 `.env` 对应，修改环境变量不会改变库内口令。旧环境若使用了开发管理员或开发令牌，请先轮换。

按首次部署的命令构建和启动。初始化会保留已有管理员和已发布字典。需要新增表时，在管理后台同步并复核草稿后再发布。运行时数据在 `app-data` 卷，控制库在 `platform-data` 卷。

## 更换 Doris 连接

修改口令时，运行 `bash deploy/configure-database.sh --apply`。地址、端口、账号或默认库也变化时，可分别设置 `DORIS_HOST`、`DORIS_PORT`、`DORIS_USER`、`DORIS_DATABASE` 后再执行。脚本在写入前验证新连接，只重建 MCP 容器。若新容器启动失败，会恢复原配置并尝试恢复原服务。只想写配置时，省略 `--apply`。

## 验收

从客户环境访问 `<PUBLIC_BASE_URL>/health`，再用 WorkBuddy 验证工具发现、产品净值、申购台账和文件下载。检查实际用到的地址、令牌及授权表范围。
