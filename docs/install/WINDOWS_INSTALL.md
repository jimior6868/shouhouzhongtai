# 在这台 Windows 电脑上安装中台（P1 第一批）

- 适用：负责人现用的 Windows 11 电脑（i5-7500、32 GB）。全程约 1 小时，大部分时间在等下载。
- 你需要做的只有：按步骤点“下一步/允许”、复制粘贴几行命令、设一个数据库密码。
- **任何时候都不要**把密码、appkey、店铺账号发到聊天里或写进仓库。
- 遇到卡住的地方，截图（遮住密码）发给我就行。

## 第 1 步　确认电脑支持虚拟化（2 分钟）

1. 按 `Ctrl + Shift + Esc` 打开任务管理器 → “性能” → “CPU”。
2. 右下角看“虚拟化”：显示“已启用”就继续；显示“已禁用”需要进 BIOS 打开（找装机/IT，说“打开 Intel VT-x”）。

## 第 2 步　安装 WSL（Windows 自带的 Linux 子系统，10 分钟）

1. 开始菜单搜索 “PowerShell” → 右键“以管理员身份运行”。
2. 粘贴下面这行，回车：
   ```
   wsl --install --no-distribution
   ```
3. 提示完成后**重启电脑**。

## 第 3 步　限制 WSL 占用的资源（2 分钟）

这台电脑 CPU 偏弱，要给店铺浏览器留出空间。

1. 按 `Win + R`，输入 `notepad %UserProfile%\.wslconfig`，回车；提示新建就点“是”。
2. 粘贴下面内容，保存关闭：
   ```
   [wsl2]
   memory=8GB
   processors=2
   ```

## 第 4 步　安装 Docker Desktop（15 分钟）

1. 浏览器打开 https://www.docker.com/products/docker-desktop/ ，下载 Windows 版（AMD64）。公司 30 人以内可免费使用（ADR-002）。
2. 双击安装，勾选 “Use WSL 2 instead of Hyper-V”，其余默认。装完按提示重启或注销。
3. 打开 Docker Desktop，可以跳过注册登录。
4. 设置（右上角齿轮）：
   - General：勾选 “Start Docker Desktop when you sign in”（开机自动启动）。
   - **Docker Engine（国内必做）**：Docker 官方镜像站在国内经常拉不下来，需要加“镜像加速地址”。公开加速地址经常失效，**到这一步时告诉我，我给你当时能用的地址**，你粘贴进去点 “Apply & restart”。

## 第 5 步　安装 Git 并下载代码（10 分钟）

1. 打开 https://git-scm.com/download/win 下载安装，全部默认“下一步”。
2. 开始菜单打开 “Git Bash”，粘贴：
   ```
   git clone https://github.com/jimior6868/shouhouzhongtai.git /c/zhongtai
   ```
   第一次会弹出 GitHub 登录窗口，用你的 GitHub 账号登录授权即可。

## 第 6 步　建数据目录、填配置（5 分钟）

1. 在 D 盘新建文件夹 `D:\zhongtai-data`（没有 D 盘就用 `C:\zhongtai-data`，并告诉我）。
2. 打开 `C:\zhongtai`，把 `.env.example` 复制一份，改名为 `.env`（看不到扩展名的话：资源管理器“查看 > 显示 > 文件扩展名”）。
3. 用记事本打开 `.env`，在 `ZT_DB_PASSWORD=` 后面写一串你自己设的长密码（20 位以上，字母数字混合），保存。这个密码只在这台电脑内部用，**不用告诉我**。

## 第 7 步　启动中台（第一次约 10 分钟）

1. 开始菜单打开 “PowerShell”（普通的就行），粘贴：
   ```
   cd C:\zhongtai
   docker compose up -d --build
   ```
2. 等它跑完，浏览器打开 http://127.0.0.1:8000/api/health ，看到 `"status":"ok"` 就成功了。

## 第 8 步　建你的管理员账号（2 分钟）

在同一个 PowerShell 里粘贴（`nanmu` 是登录名，可以改）：
```
docker compose exec api python -m app.cli create-user --username nanmu --name 楠木 --role admin
```
按提示输两次密码（输入时不显示，正常）。周毅君、刘阳的账号以后在系统里由你建，角色选“售后”。

## 第 9 步　试一次拼多多导出导入（可选，5 分钟）

网页工作台在下一批做。现在可以先用接口测试页面试：

1. 打开 http://127.0.0.1:8000/docs 。
2. 找到 `POST /api/auth/login` → “Try it out” → 填登录名和密码 → Execute，复制返回里的 `token`。
3. 点页面右上角 “Authorize”，粘贴 token。
4. 找到 `GET /api/shops` 执行一次，记下烨成店的 `id`。
5. 找到 `POST /api/imports/pdd-aftersale`，填 `shop_id`，选拼多多“售后工作台 > 批量导出”下载的文件，Execute。返回里能看到：总行数、收进来的退货退款条数、跳过的其他类型条数、失败条数和原因。
6. `GET /api/cases` 能看到导进来的售后单，按超时时间排序。

导入时：“买家”列直接丢掉不存；备注里如果有手机号会被打码；同一个文件导两次不会重复；如果文件里大部分售后单已经属于另一家店，会整批拒绝（防止选错店）。

## 电脑要保持的设置

- 设置 > 系统 > 电源：屏幕可以关，**“睡眠”设为“从不”**。
- 设置 > Windows 更新 > 高级选项：设置“活动时间”，避免白天/半夜自动重启。
- 停止中台：`cd C:\zhongtai` 后 `docker compose stop`；再启动：`docker compose start`。

## 以后更新版本

```
cd C:\zhongtai
git pull
docker compose up -d --build
```
数据库结构会在启动时自动升级，数据不丢。

## 如果 Docker 实在装不上

备选方案是不用 Docker，直接在 Windows 上装 Python 和 PostgreSQL 运行（DECISIONS.md ADR-002 备选 A）。代码两种方式都能跑，告诉我后我给你那一套步骤。
