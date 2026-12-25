# 三项测试全过，最后一张单归档后却报错

回到含有 `lab.py` 的教程根目录。先想一下，给程序一张已归档的 T00，列表长度是几？过滤后还剩几张？

```sh
python lab.py check
```

如果沿用了上一章手写的候选版，预期会看到 3 条通过，`test_all_archived` 和 `test_empty` 两条报错。若 AI 已经写对了，两条会直接通过。保留你的代码，用固定样本看清原因。

## 一次只改一件事

```sh
python lab.py replay
```

| 运行目录 | 程序 | 测试 | 应该看到 |
|---|---|---|---|
| 01-original | 旧函数 | 前三项 | 3 项通过，退出 0 |
| 02-boundaries | 同一份旧函数 | 五项全跑 | 3 项通过，2 项报错，退出 1 |
| 03-fixed | 参考修复 | 同样五项 | 5 项通过，退出 0 |

打开本轮 `runs/boundary-…/02-boundaries/tests.log`，从异常最后一行往上读，找到 `dispatch.py` 里第一次求最小值的位置。熟悉终端的读者也可以进入这个子目录，单独运行 `python -m unittest -v test_contract.Rules.test_all_archived`。预期退出 1，之后回到根目录。

```text
输入 [T00]   → 列表有内容 → 去掉归档项 → [] → min([]) → ValueError
输入 []      → 列表没内容 → 去掉归档项 → [] → min([]) → ValueError
输入 [T00,T01]           → 去掉归档项 → [T01] → 返回 T01
```

原来的归档测试只走了第三行。如果只在入口加一句 `if not rows`，第二行能通过，第一行仍会报错。把这个反例留下来，它可以帮助后续维护者理解为什么要在选取候选时处理空值。

## 把失败交给 AI 定位

> 先只读这次的 02-boundaries/tests.log 和 work/dispatch.py。逐行写出 [T00] 和 [] 在过滤前后的值。指出第一个无法满足函数前置条件的调用。只改 work/dispatch.py，保留所有断言，不能用捕获所有异常的方式消掉错误。复跑 python lab.py check，列出哪两条从报错变成通过。

手写时，用下面这一行替换 `work/dispatch.py` 函数中的返回语句，保留缩进。

```python
    return min(active(rows), key=lambda row: row.created, default=None)
```

```sh
python lab.py check
```

现在要看到 `Ran 5 tests` 和 `OK`。如果你试过 `visible(rows)[0]`，即使给空列表加了保护，T01 与 T02 的顺序仍可能错误。接下来用[79 组输入](matrix.md)找出所有能区分这两种实现的教学案例。

[回放脚本](../lab.py) · [派单实验室原项目](https://github.com/ykd0926/dispatch-lab) · [原实验技术文章](https://www.cnblogs.com/team-agent/p/24059809)
