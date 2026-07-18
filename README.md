# 图书管理系统

这是一个基于 Python Flask 和 PostgreSQL 的图书管理系统。系统根据数据库设计文档实现，支持管理员和普通用户两类角色，完成图书信息、读者信息和借阅记录的浏览与维护。

## 功能简介

管理员功能：

- 登录系统
- 查看系统首页统计数据
- 查询、添加、修改、删除图书信息
- 查询、添加、修改、删除读者信息
- 重置读者登录密码
- 新增借阅记录
- 查询借阅记录
- 归还图书并同步库存
- 删除借阅记录

普通用户功能：

- 登录系统
- 首页只查看本人的最近借阅情况
- 查看和修改个人信息
- 查询图书信息
- 借阅库存充足的图书
- 查看个人借阅记录
- 归还本人未归还图书

## 技术栈

- 后端：Python、Flask
- 数据库：PostgreSQL
- 数据库连接：psycopg2
- 前端：HTML、CSS、Jinja2 模板

## 项目结构

```text
library_system/
├── app.py                         # Flask 主程序
├── run_server.py                  # 本地启动脚本
├── requirements.txt               # Python 依赖
├── create_database.sql            # PostgreSQL 建库、建表和测试数据脚本
├── INSTALL.md                     # 依赖安装和运行说明
├── README.md                      # 项目说明
├── Database_design.docx           # 数据库设计文档
├── static/
│   └── styles.css                 # 页面样式
└── templates/
    ├── base.html                  # 页面基础布局
    ├── login.html                 # 登录页
    ├── dashboard.html             # 首页
    ├── books.html                 # 图书页面
    ├── readers.html               # 读者页面
    └── borrows.html               # 借阅页面
```

## 数据库说明

系统使用 PostgreSQL 数据库 `library_system`，主要数据表如下：

- `systemuser`：系统登录用户表
- `book`：图书信息表
- `reader`：读者信息表
- `admin`：管理员信息表
- `borrow`：借阅记录表

项目提供了数据库创建脚本 [create_database.sql](create_database.sql)，别人拿到项目后可以用它创建表结构、索引、测试数据和数据库用户授权。

如果还没有创建数据库，可以先执行：

```powershell
createdb -U postgres library_system
```

然后在项目目录执行：

```powershell
psql -U postgres -d library_system -f create_database.sql
```

默认数据库连接参数：

```text
DB_NAME=library_system
DB_USER=library_admin
DB_PASSWORD=123456
DB_HOST=localhost
DB_PORT=5432
```

如需修改连接信息，可以设置同名环境变量，或修改 `app.py` 中的 `DB_CONFIG`。

## 快速开始

安装依赖：

```powershell
pip install -r requirements.txt
```

启动系统：

```powershell
python run_server.py
```

浏览器访问：

```text
http://127.0.0.1:5000/login
```

默认账号：

```text
管理员：admin / 123456
普通用户：reader01 / 123456
```

更完整的环境准备和故障处理见 [INSTALL.md](INSTALL.md)。

## 使用说明

登录后系统会根据 `systemuser.role` 自动区分角色：

- 角色为 `管理员` 时进入管理员功能，可维护图书、读者和借阅记录。
- 角色为 `普通用户` 时进入普通用户功能，只能查询图书、借阅图书、归还自己的图书和查看个人借阅记录。
- 管理员首页显示图书总数、读者总数、借阅记录和未归还数量等全局统计。
- 普通用户首页不显示全局统计，只显示本人的最近借阅记录。
- 普通用户可以在“个人信息”页面修改姓名、性别和联系方式；系统会对必填项和字段长度进行校验并给出提示。

管理员在读者管理页面可以点击“重置密码”，将指定读者的登录密码重置为：

```text
123456
```

借阅图书时，系统会检查图书库存：

- 库存大于 0：新增借阅记录，图书库存减 1。
- 库存不足：提示无法借阅。

借阅记录中的读者信息会同时显示姓名、读者编号和登录账号，例如：

```text
张三
#2 / reader02
```

这样即使存在重名读者，也可以通过 `reader_id` 和 `username` 准确区分。管理员新增借阅时，读者下拉框也会显示“读者编号 + 姓名 + 账号”。

归还图书时，系统会更新借阅记录：

- 设置归还日期为当天
- 借阅状态改为 `已归还`
- 图书库存加 1

## 开发说明

运行语法检查：

```powershell
python -m py_compile app.py
```

使用 Flask 命令启动：

```powershell
python -m flask --app app run --host 127.0.0.1 --port 5000 --no-reload
```

## 注意事项

- 当前系统面向课程实验和本地演示，用户密码按数据库原始设计明文存储。
- 如果用于正式环境，应增加密码哈希、CSRF 防护、权限审计和更严格的输入校验。
- 删除图书或读者时，如果已有借阅记录，数据库外键会阻止删除，以保证数据一致性。
