# 依赖安装说明

本文档用于说明图书管理系统的运行环境、Python 依赖安装和数据库连接配置。

## 1. 环境要求

- Python 3.8 及以上版本
- PostgreSQL 数据库服务
- 已创建并导入数据的 `library_system` 数据库
- Windows、macOS 或 Linux 均可运行

## 2. 创建虚拟环境

在项目目录中执行：

```powershell
python -m venv .venv
```

Windows PowerShell 激活虚拟环境：

```powershell
.\.venv\Scripts\Activate.ps1
```

如果 PowerShell 提示脚本执行策略限制，可以使用：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 3. 安装 Python 依赖

项目依赖已写入 `requirements.txt`，执行：

```powershell
pip install -r requirements.txt
```

主要依赖说明：

- `Flask`：用于搭建 Web 后端和页面路由
- `psycopg2-binary`：用于连接 PostgreSQL 数据库

## 4. 数据库配置

如果本机还没有 `library_system` 数据库，可以先创建数据库：

```powershell
createdb -U postgres library_system
```

然后在项目目录执行建库脚本：

```powershell
psql -U postgres -d library_system -f create_database.sql
```

`create_database.sql` 会创建系统所需的数据表、约束、索引、测试数据和数据库用户授权。

如果已经有可用数据库和数据，可以跳过本步骤，只检查下面的连接参数。

程序默认连接参数如下：

```text
数据库名：library_system
用户名：library_admin
密码：123456
主机：localhost
端口：5432
```

对应代码位于 `app.py` 中的 `DB_CONFIG`。如果本机数据库配置不同，可以通过环境变量覆盖：

```powershell
$env:DB_NAME="library_system"
$env:DB_USER="library_admin"
$env:DB_PASSWORD="123456"
$env:DB_HOST="localhost"
$env:DB_PORT="5432"
```

可选配置：

```powershell
$env:SECRET_KEY="your-secret-key"
```

## 5. 启动系统

方式一：直接运行启动脚本：

```powershell
python run_server.py
```

方式二：使用 Flask 命令：

```powershell
python -m flask --app app run --host 127.0.0.1 --port 5000 --no-reload
```

启动成功后，在浏览器访问：

```text
http://127.0.0.1:5000/login
```

## 6. 默认测试账号

管理员账号：

```text
用户名：admin
密码：123456
```

普通用户账号：

```text
用户名：reader01
密码：123456
```

管理员可以在“读者管理”页面将普通用户密码重置为默认密码 `123456`。

## 7. 常见问题

### 无法连接数据库

请确认：

- PostgreSQL 服务已经启动
- 数据库 `library_system` 已存在
- 用户名、密码、端口与 `app.py` 或环境变量配置一致
- 当前数据库用户具有 `book`、`reader`、`borrow`、`systemuser`、`admin` 表的访问权限

### 页面中文显示异常

模板文件使用 UTF-8 编码保存，浏览器会按 `<meta charset="utf-8">` 正常显示。如果是在 PowerShell 中查看文件出现乱码，通常是终端编码问题，不影响程序运行。

### 端口 5000 被占用

可以改用其他端口启动：

```powershell
python -m flask --app app run --host 127.0.0.1 --port 5001 --no-reload
```
