#!/usr/bin/env python3
"""Regression suite template.

Copy this next to your project, rename it, and fill CASES with problems users
actually reported. Each case states the complaint, not the implementation detail,
so the file stays readable a year later.

Rules:
  * never delete a case — deleting one means re-shipping a bug someone lived through
  * a new case starts red: confirm it fails before you fix anything
  * a case name should be understandable without opening the code
"""
from __future__ import annotations

import sys

PASS = 0
FAIL = 0
FAILURES: list[str] = []


def check(name: str, condition: bool, detail: str = '') -> None:
    """Record one assertion. `name` should read like the user's complaint."""
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f'  [OK]   {name}')
    else:
        FAIL += 1
        FAILURES.append(name)
        print(f'  [FAIL] {name}   {detail}')


def section(title: str) -> None:
    print()
    print(f'=== {title} ===')


# --------------------------------------------------------------------------
# 把这里换成你的项目
# --------------------------------------------------------------------------
def run(your_module):
    section('1. 用户报过的问题')
    check('示例：字幕里不能出现语气词标记',
          your_module.clean('你好（sighs）啊') == '你好啊',
          f'得到 {your_module.clean("你好（sighs）啊")!r}')

    section('2. 不许崩的路径')
    # check('任意空输入不抛异常', your_module.handle('') is not None)


def main() -> int:
    try:
        import your_module  # noqa: F401  ← 换成你的模块
    except ImportError:
        print('先修改本文件：把 your_module 换成你的模块名，并在 run() 里写断言')
        print('（模板本身不执行任何断言，避免误报通过）')
        return 0

    run(your_module)

    print()
    print(f'结果：{PASS} 通过，{FAIL} 失败')
    if FAILURES:
        print()
        print('失败项（这些是用户已经抱怨过的问题）：')
        for name in FAILURES:
            print(f'  - {name}')
    return 0 if FAIL == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
