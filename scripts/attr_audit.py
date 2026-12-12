#!/usr/bin/env python3
"""Audit a Python class for attributes that are read but never initialised.

The failure this prevents:

    AttributeError: 'Session' object has no attribute 'tool_log'

...which only appears on the code path that touches the attribute, often days
after the change that introduced it.

How it works: parse the class, collect every `self.X` that is *read*, build an
instance, and check each name exists. Attributes assigned somewhere in the class
are reported separately, since they exist after first use.

Usage:
    python attr_audit.py src/module.py --class Session
    python attr_audit.py src/module.py --class Session --ctor-args 2
    python attr_audit.py src/module.py --class Session --ctor-stub ws

Exit code 1 when something is genuinely missing, so CI can gate on it.
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import inspect
import sys
from pathlib import Path


def collect(class_node: ast.ClassDef):
    """Return (reads, writes) for `self.X` inside a class."""
    reads: set[str] = set()
    writes: set[str] = set()

    for node in ast.walk(class_node):
        if not isinstance(node, ast.Attribute):
            continue
        owner = node.value
        if not (isinstance(owner, ast.Name) and owner.id == 'self'):
            continue
        if isinstance(node.ctx, ast.Load):
            reads.add(node.attr)
        elif isinstance(node.ctx, ast.Store):
            writes.add(node.attr)
    return reads, writes


def stub_factory(names: list[str]):
    """Build a throwaway object exposing the given attributes."""
    def make(*_args, **_kwargs):
        holder = type('Stub', (), {})()
        for name in names:
            setattr(holder, name, None)
        return holder
    return make


def load_module(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f'无法导入 {path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser(description='检查类里被读取却未初始化的属性')
    parser.add_argument('file', help='Python 文件路径')
    parser.add_argument('--class', dest='class_name', required=True, help='类名')
    parser.add_argument('--ctor-args', type=int, default=0,
                        help='构造函数除 self 外的参数个数，用占位对象填充')
    parser.add_argument('--ctor-stub', action='append', default=[],
                        help='额外要 stub 的参数名（重复指定）')
    args = parser.parse_args()

    path = Path(args.file)
    if not path.is_file():
        raise SystemExit(f'找不到文件: {path}')

    tree = ast.parse(path.read_text(encoding='utf-8'))
    class_node = next((n for n in ast.walk(tree)
                       if isinstance(n, ast.ClassDef) and n.name == args.class_name), None)
    if class_node is None:
        raise SystemExit(f'类 {args.class_name} 没有找到')

    reads, writes = collect(class_node)

    module = load_module(path)
    target = getattr(module, args.class_name, None)
    if target is None:
        raise SystemExit(f'模块里没有 {args.class_name}')

    stub = stub_factory(args.ctor_stub)
    ctor_spec = inspect.signature(target.__init__)
    needed = len(ctor_spec.parameters) - 1          # minus self
    placeholder_count = max(needed, args.ctor_args)
    try:
        instance = target(*[stub() for _ in range(placeholder_count)])
    except Exception as exc:                         # noqa: BLE001
        print(f'构造 {args.class_name} 失败: {type(exc).__name__}: {exc}')
        print('提示：用 --ctor-args 指定参数个数，或用 --ctor-stub 指定参数名')
        return 2

    existing = set(dir(instance))
    deferred = writes - existing
    missing = sorted(reads - existing - deferred)

    print(f'{args.class_name} 里被读取的属性: {len(reads)}')
    print(f'构造后已存在: {len(existing & reads)}')
    print(f'延迟赋值（首次使用前会写入）: {sorted(deferred) or "无"}')
    print(f'缺失（会导致 AttributeError）: {missing or "无"}')

    if missing:
        print()
        print('!!! 这些属性在任何地方都没有初始化，走到对应分支就会崩:')
        for name in missing:
            print(f'    self.{name}')
        return 1

    print()
    print('通过：构造后所有被读取的属性都存在')
    return 0


if __name__ == '__main__':
    sys.exit(main())
