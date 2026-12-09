-- 两个库、两个账号。请替换口令，并按客户网段收紧主机。
-- MCP 库由本服务建表。理财库只读，不要把令牌或审计表放进去。

CREATE DATABASE IF NOT EXISTS wealth_mcp CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'wealth_mcp'@'%' IDENTIFIED BY 'replace-with-platform-password';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX ON wealth_mcp.* TO 'wealth_mcp'@'%';

-- 理财库 wealth 假定已经存在。只读账号不能建表、不能改数据。
CREATE USER IF NOT EXISTS 'wealth_ro'@'%' IDENTIFIED BY 'replace-with-business-password';
GRANT SELECT ON wealth.* TO 'wealth_ro'@'%';

FLUSH PRIVILEGES;
