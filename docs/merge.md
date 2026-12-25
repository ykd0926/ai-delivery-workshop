# 两个分支都通过，为什么合并后派错了单？

[返回教程](../README.md) · 需要 Python 3.11 和 Git 2.32 以上版本。在教程根目录开始。

先看两张未归档工单。T01 在 09:00 到达，优先级 1。T02 在 09:05 到达，优先级 9。调度员想先看到最紧急的任务，派单员却要按到达时间依次处理。**先写下你的两个答案，再让 AI 看代码。**

| 动作 | 你应该看到 | 依据 |
|---|---|---|
| 打开看板 | T02 在首行 | 优先级高的先展示 |
| 请求下一单 | T01 | 未归档且最早到达 |
| 把 08:50 到达、已归档的 T00 放到 T01 前面，再派单 | T01 | 归档记录应从候选中去掉 |

## 1　把两个任务交出去

这是[交接验收实操包第三练](https://github.com/ykd0926/ai-code-handoff-acceptance-kit/blob/20374923f8189dee462ad69b240e3b0be55d5304/merge_demo.py)的独立教学版。下方指令可以让两个编程助手从同一份基线各自实现。先用预置改动复现一次，哪怕没有模型账号，也能看到真实的分支、提交和合并结果。不同助手未必会犯示例里的错误。

**给看板开发者 A**

> 从 main 开独立分支，只改 board.py。已归档任务不展示。看板按优先级从高到低，同优先级按到达时间从早到晚。不得改变派单顺序。先解释现有排序，再给出最小改动。运行 python -B check.py oldest priority，交付改动说明、完整提交号和输出。

**给派单开发者 B**

> 从同一个 main 开独立分支，只改 dispatch.py。下一单要排除已归档任务，按到达时间选最早的一张。列出你调用的函数以及依赖它的什么行为。运行 python -B check.py oldest archive，交付改动说明、完整提交号和输出。

**人的工作**是把不同分支都必须遵守的规则放进合并检查。下面的 `oldest` 会在 A、B、合并版、修复版运行四次，输入和预期始终相同。

## 2　跑一次真实合并

```sh
python labs/merge.py
```

[合并脚本](../labs/merge.py)每次都生成独立的 `runs/merge-…/`，其中 `repo/` 是无远端的练习仓库，`merge.log` 留下各阶段完整提交号和测试输出。每个分支只跑它承诺的测试。此处预置的是分工后的候选改动，不会运行真实 Agent 或改动你的项目分支。

| 分支 | 实际检查 | 预期结果 |
|---|---|---|
| main | oldest | 1/1 |
| agent-a | oldest、priority | 2/2 |
| agent-b | oldest、archive | 2/2 |
| merged | 全部三项 | 2/3，oldest 失败 |
| fixed | 同样三项 | 3/3 |

终端里找出这三行。它们分别表示合并成功、派单错误、该组测试未通过。

```text
git_merge_exit=0
  oldest expected=T01 actual=T02 FAIL
  test_exit=1
```

脚本末尾的 `REPLAY OK` 和总退出码 0 表示重现了约定的错误和修复。若未安装 Git，脚本报 `BLOCKED` 并退出 2，安装后重开终端再试。若结果与脚本约定不符，检查刚生成的日志和终端错误。

## 3　不用听 AI 解释，自己审一次 diff

在教程根目录执行脚本给出的 `cd runs/merge-…/repo`，用你自己的目录名。以下命令只在这个练习仓库执行。确认 `git branch --show-current` 显示 `fixed`，再继续。

```sh
git branch --show-current
git --no-pager log --graph --all --oneline --decorate
git --no-pager diff main agent-a -- board.py
git --no-pager diff main agent-b -- dispatch.py
git show -s --format=%P merged
```

把最后一行的两个父提交号与日志里的 A 和 B 逐个核对。再沿函数调用读两个改动。

- A 让 `visible(rows)` 把紧急任务排前面。在它的分支里，派单仍独立选择最早到达的一张。
- B 复用 `visible(rows)[0]` 去掉已归档工单。在它的基线上，看板恰好按时间排序。
- 合并后，B 调用的是 A 改过的函数。两人改了不同文件，Git 顺利合并，两个函数之间的顺序约定却变了。

## 4　亲手修一次

在这个练习仓库从出错的提交开一个新分支。第二条命令预期退出 1。

```sh
git switch -c my-fix merged
python -B check.py
```

只打开练习仓库的 `dispatch.py`，尝试复用 `board.active` 做过滤，独立选出创建时间最早的工单。保留看板排序和原有断言。保存后再运行。

```sh
python -B check.py
git --no-pager diff -- dispatch.py
git --no-pager diff merged fixed -- dispatch.py
```

第一次 diff 是自己的改动，第二次是参考修复。三项都通过后保存你的版本，记录完整提交号。

```sh
git add dispatch.py
git commit -m "Select oldest active task independently"
git rev-parse HEAD
python -B check.py
git status --short
```

把待验提交、实测提交、三项结果与退出码写进交接记录。工作树应无变更。若无需继续改动，可以回到教程根目录。

```sh
cd ../../..
```

**交接前再追问一句。** 三条输入里，每次过滤后都至少有一张工单。最后一张也归档了，`min` 还能选谁？下一步回到[教程](../README.md)，在派单实验室用全归档和空列表分别检验这条规则。
