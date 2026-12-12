# regression-guard

**修 A 出 B，修 B 又出 A** —— 这个 skill 专门治它。

不是靠"更认真"，而是靠机器每次都会做的三件事：

1. 把用户报过的每个问题变成一条**永不删除的断言**
2. 用静态分析抓出"别的分支会崩"的代码
3. 规定流程：先跑基线 → 改 → 跑全套 → 红了就回滚

---

## 装什么

```
regression-guard/
├── SKILL.md                      # 方法论 + 流程
├── scripts/
│   ├── attr_audit.py             # 属性审计：抓 AttributeError
│   └── regression_template.py    # 回归测试模板
└── examples/
    └── chatkrox-voice.md         # 真实案例复盘
```

`SKILL.md` 是主体，先读它。脚本是把它落地的工具。

---

## 怎么用

**第一步：跑一次属性审计**

```bash
python scripts/attr_audit.py src/voice_ws.py --class Session
```

```
Session 里被读取的属性: 32
构造后已存在: 32
缺失（会导致 AttributeError）: 无
```

有缺失就退出码 1，能直接进 CI。

**第二步：把历史问题写成断言**

复制 `scripts/regression_template.py`，把 `CASES` 换成你项目里"用户曾经报过的问题"。断言名用用户的说法，别用实现术语：

```python
check('输完邀请码不该再要求填 Key', not requires_local_key(...))
check('危险按钮不能挨着常用按钮', count_danger_buttons() == 1)
```

**第三步：进 CI**

两个都绿才允许合并。

---

## 为什么不是普通的单元测试

普通单测测的是**你写的函数**。这个 skill 测的是**用户感知到的行为**。

区别在这种情况：你把"工具调用记录"从 A 位置挪到 B 位置，函数测试全绿，但用户听到 TTS 把记录念出来了——因为测试没覆盖"这段话会不会被念"。

所以断言要写成：

```python
# ❌ 测实现
check('tool_log 已写入', session.tool_log == ['web_search(...)'])

# ✅ 测行为
check('语音里不能出现工具记录', '本轮查了' not in spoken_text)
```

---

## 适用范围

这个 skill 不限语言，但 `attr_audit.py` 只处理 Python 类。其他语言：

- **TypeScript/JS**：用 `tsc --noEmit` + `strictPropertyInitialization`，等价
- **Rust/Go**：编译器本身就强制初始化，不需要这个
- **动态语言（Ruby/Lua）**：改成"构造后调用每个公开方法一次"的冒烟测试

---

## 真实来源

不是凭空写的方法论。复盘自一个语音助手项目连续三次同类 bug：

| 第几次 | 改了什么 | 崩在哪 |
|---|---|---|
| 1 | 修"打断后上下文丢失"，把工具记录拼进 assistant 文本 | 模型复述记录，被 TTS 念出来 |
| 2 | 修"记录被念"，挪到旁路通道 | 忘了在 `__init__` 声明 `self.tool_log`，一调工具就崩 |
| 3 | 修 `tool_log` | 静态扫一遍，发现还有 5 个字段同样没声明 |

第三次之后才有了 `attr_audit.py` 和这份流程。

**结论：不要相信"我记住这个坑了"。要相信机器每次都会检查。**

---

## License

MIT
