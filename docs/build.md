# 和 AI 写第一版

这一章只做两个函数所在的模块。界面先放一边。以下命令都在教程根目录执行。根目录中有完成的参考实现，`work/` 是你要交付的版本。

```sh
python lab.py start
python lab.py three
```

第一条只运行一次。若已存在 `work/`，脚本会退出并保留文件。第二条会报 `NotImplementedError`，因为程序还没有实现。先找到堆栈里的函数名。能看见三条测试各自失败，说明你已经在检查学员副本了。

## 给 AI 明确的编辑范围

> 只读 work/board.py、work/dispatch.py 和 tests/test_contract.py。先列出要改的函数，不要打开参考实现。只编辑前两个文件，保持 Task 字段不变。看板丢弃已归档单，按优先级降序、创建时间升序展示。派单只看未归档单的创建时间，同分钟沿用输入顺序，无候选时返回 None。不要复用看板的显示顺序，不改断言。跑 python lab.py three，交回改动、实际输出和仍没检查的输入。

**先检查返回值的类型。** 页面还要展示创建时间，`next_task` 应返回工单对象或 `None`。如果 AI 只返回字符串 `"T01"`，测试应当拒绝它。如果它一开始就处理了空队列，保留正确实现。后面的固定样本可以单独复现旧错误。

## 手写路径

打开 `work/board.py`，保留文件上半部的 `Task` 定义，把下面两个函数放到原来的位置。列表推导式会产生新列表，避免把已归档记录从源数据中删掉。

```python
def active(rows):
    return [row for row in rows if not row.archived]


def visible(rows):
    return sorted(active(rows), key=lambda row: (-row.priority, row.created))
```

优先级取负值，高数值就能排在前面。时间固定为两位小时和两位分钟，因此同一天可以直接按字符串比较。Python 的稳定排序会保留键相同的录入顺序。

把 `work/dispatch.py` 写成下面这份**有意只覆盖前三个例子的候选版**。先观察漏掉边界时发生什么。此时不要进行交付。

```python
from board import active


def next_task(rows):
    return min(active(rows), key=lambda row: row.created)
```

```sh
python lab.py three
```

预期看到 `Ran 3 tests` 和 `OK`。打开命令末尾给出的目录，检查 `tests.log`。每次运行都会复制当前两个文件及根目录里的测试到一处新目录，不会把上轮结果混进来。

## 审一次 AI 的改动

假设候选写成 `return visible(rows)[0]`。在纸上列出 T01、T02 的显示顺序，圈出第一项。把这个结果和第一条断言比较。你已经找到了一个无需启动服务器就能驳回改动的理由。

想对照参考成品，可以查看[看板函数](../board.py)和[派单函数](../dispatch.py)。前者负责展示顺序，后者只关心派单规则。

下一章在[独立的 Git 仓库](merge.md)里看这个改动是怎样通过分支检查的。保留你的 `work/`，第 04 章会回到这里。
