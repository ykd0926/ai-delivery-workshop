# AI 编程工程实战：从一句需求到可交付的软件

**杨凯迪（Cody）** · 深圳市千帆共创科技有限公司 CTO、TEAM AGENT 项目负责人

[下载完整源码和离线教程](https://github.com/ykd0926/ai-delivery-workshop/archive/refs/heads/main.zip) · [三平台自动检查](https://github.com/ykd0926/ai-delivery-workshop/actions/workflows/verify.yml) · [代码采用 MIT 许可](LICENSE)

> 给值班同事做个派单台。急单放在最上面，谁先来就先派给谁，处理完的单子别再派了。

09:00，T01 到了。09:05，来了一张更紧急的 T02。你打开看板，第一行是 T02。现在点「派出下一单」，你觉得哪张单会消失？

![派单台实机截图，T02 在看板第一行，下一单显示 T01](docs/desk.png)

我把三个项目里的问题放进了同一次交付。你会先给两名开发者分工，再把他们的代码合起来，找到一类三条测试全过也会漏掉的错误，最后把程序交给另一个人独立验收。一个人也可以完成。每次判断都能拿输入、输出和代码版本来核对。

八章教程从这里开始，由 [AI 代码验收实操包](https://github.com/ykd0926/ai-code-handoff-acceptance-kit)的合并练习、[派单实验室](https://github.com/ykd0926/dispatch-lab)的边界案例和 [TEAM AGENT 的真实交接记录](docs/field-note.md)串在一起。

第一次跟做可以离线双击 `guide.html`。每一章都有步骤、预期结果和异常时该检查的文件。如果只想先判断课程是否适合你，读完第 04 章，再打开第 08 章的三份回执。

## 先把成品跑起来

解压到可写目录，在包含 `server.py` 的文件夹打开终端。示范环境用 Python 3.11 和 Git 2.32 以上版本。八章基础练习只用 Python 标准库，配合现代浏览器即可。若本机命令叫 `py -3.11` 或 `python3`，请相应替换下文的 `python`。

```sh
python --version
git --version
python server.py
```

打开终端显示的地址，默认是 `http://127.0.0.1:8765/`。点一次「派出下一单」，去归档表找 T01。再点「全部归档」，页面应显示「暂无可派任务」。按 Ctrl+C 退出。端口被占用可以运行 `python server.py --port 0`，使用这次显示的端口。直接双击网页文件无法连接后端。

**交付物**是一套单机派单台、独立 Git 交付包、交接卡和可复查的验收回执。本地单日队列保存在内存，重启重置。不要录入真实客户资料。

## 跟做路线

| 顺序 | 留给自己的问题 | 本步产物 |
|---|---|---|
| 01 · [把一句需求写成验收条件](docs/brief.md) | 先看谁，先派谁，没人时怎么办？ | 五条可以判对错的预期 |
| 02 · [和 AI 写第一版](docs/build.md) | 怎样让 AI 只改它负责的文件？ | 自己的 `work/` 目录与首轮三测 |
| 03 · [合并两个分支](docs/merge.md) | 没有 Git 冲突，为什么还会派错？ | 四次检查与合并提交号 |
| 04 · [追到最后一张工单](docs/boundary.md) | 哪两种输入都让候选变空？ | 两条失败记录和同输入回归 |
| 05 · [用 79 组输入审查修复](docs/matrix.md) | 没抛异常就一定派对了吗？ | 可逐行查的 CSV |
| 06 · [接上页面和服务](docs/app.md) | 哪一个按钮会改变真实队列？ | 能用的派单台与双窗口验收 |
| 07 · [TEAM AGENT 交接手记](docs/field-note.md) | 那台 Windows 电脑究竟证明了什么？ | 真实跨机记录与边界 |
| 08 · [交付、复核与回退](docs/delivery.md) | 接手人验的是哪一版？ | 三种回执、独立副本和签收单 |

跟做时只改 `work/`。根目录保留参考成品，`runs/` 每次新建一份记录。第 03 章的临时 Git 仓库单独存放，它不会自动改动你的练习。**没有模型账号也可以全程跟做**，每个关键实现都有手写路径。想用 AI 时，先把本章的任务和验收输入交给它，再由自己复核。

## 一条命令复核参考版

```sh
python verify.py
```

看到 `WORKSHOP OK` 表示 18 项检查、分支合并、边界回放、79 组对照和独立交接都符合教学预期。第二阶段的异常和错版受阻都要真的发生，演练才算成功。脚本不会检查你的 `work/` 或实际点击页面。只装了 Python 时，可以先做第 01、02、04、05、06 章。

## 第 06 章选做 · 18 项检查全过，按钮真能派单吗？

```sh
python browser_lab.py
```

Playwright 会在两个版本中分别点击「派出下一单」，再让旧标签页尝试派单。打开本次输出的 `report.html`，对照截图、请求和归档表，看看 T01 什么时候消失、T02 为什么还在。

首次运行可能联网下载 Chromium 和项目专用的 Playwright。已备好环境时可加 `--offline`。八章教程和 `python verify.py` 均无需这些依赖。[看实验步骤、验收标准和回执](docs/browser-lab.md)

**配套技术文章** · [AI 编程实战：18 项测试全部通过，为什么软件还是不能用？](https://www.cnblogs.com/team-agent/p/24083160)

## 遇到异常时先排除这三件事

| 现象 | 先做什么 |
|---|---|
| 找不到脚本，或脚本说目录不可写 | 完整解压项目，打开能看到 `README.md`、`lab.py` 和 `web/` 的目录，确认有写入权限 |
| 改了代码却看不到变化 | 核对用的是 `python work/server.py` 还是 `python server.py`。停止旧进程，重新启动并打开新地址 |
| 交接时显示受阻 | 先比完整提交号，再核对 Git 是否安装、bundle 路径有无空格、引号是否成对。保留原回执，确认后另跑一轮 |

GitHub Actions 使用 Python 3.11，在 Windows、macOS 和 Linux 上分别执行同一条 `python verify.py` 命令。每个平台都要完成五个阶段，具体结果可在[运行记录](https://github.com/ykd0926/ai-delivery-workshop/actions/workflows/verify.yml)查看。浏览器交互既可按第 06 章手动检查，也可用独立的 [Chromium 工作流](.github/workflows/browser.yml)验收。

[本地实测记录](evidence/README.md) · [可复制的交接卡](examples/receipt.md) · [来源与许可说明](docs/credits.md)

虚构派单练习与真实交接经历分开记录。教学分支采用预先编写的变更，不请求在线模型。文字和示例代码含 AI 辅助创作内容。
