# 案例：chatkrox-voice 的三次同类回归

这个 skill 的每一句话都是从这三次事故里长出来的。

---

## 背景

一个实时语音助手：浏览器开麦 → WebSocket → 语音识别 → 大模型 → TTS → 播放。

代码主体是一个约 1200 行的 `voice_ws.py`，核心类 `Session` 有 30 多个实例属性。

---

## 第 1 次：修好一个，弄坏另一个

**用户报告**：助手说话时打断它，后面的上下文就乱了，追问「刚才那个」它不知道指什么。

**当时的判断**：被打断的轮次完全没进历史，所以上下文断裂。

**改动**：把被打断的轮次也写进历史，并且**把本轮用过的工具调用拼进 assistant 文本**，让模型知道自己查过什么：

```python
entry = spoken + '（本轮查了：' + '；'.join(tools_used) + '）'
self.history.append({'role': 'assistant', 'content': entry})
```

**用户第二天报告**：

> 他会把工具调用和语气词，比方说叹息塞，都给念出来

**根因**：那行 `（本轮查了：web_search(皇马 阿森纳 欧冠 比分 结果)）` 确实只写进了历史。但模型在后续轮次读到了它，把它当成自己的话复述了出来，于是被 TTS 念了。

**教训**：改的是"历史里存什么"，坏的是"用户听到什么"。这两个不是一回事。

---

## 第 2 次：修第 1 次的副作用，崩在别处

**用户报告**：工具调用被念出来了。

**当时的判断**：不该把内部记录塞进 assistant 正文。

**改动**：挪到旁路通道 `self.tool_log`，组装请求时作为独立 system 消息附加。

**用户当天报告**：

```
怎么回事，模型调用失败：'Session' object has no attribute 'tool_log'
```

**根因**：`self.tool_log` 在 `reply()` 里被读写，但**从来没在 `__init__` 里声明**。只要那轮调了工具（不是每轮都调），就崩。

而我的验证只跑了"普通对话"——那条路径根本不碰 `tool_log`。

**教训**：动态测试只覆盖你想到的路径。**"这个属性有没有初始化"是个静态问题。**

---

## 第 3 次：写审计脚本，一次抓出六个

**用户报告**：`tool_log` 崩了。

**改动**：补上 `self.tool_log = []`。

**这次换了做法**：不靠肉眼找，写脚本扫。

```python
# 收集 Session 类里所有 `self.X` 的读取
reads = {node.attr for node in ast.walk(class_node)
         if isinstance(node, ast.Attribute)
         and isinstance(node.value, ast.Name) and node.value.id == 'self'
         and isinstance(node.ctx, ast.Load)}

# 构造一个实例，逐个核对
instance = Session(stub(), stub())
missing = reads - set(dir(instance)) - writes
```

结果：

```
missing declarations: ['metrics', 'tool_log', 'tools_used', 'tavily_key', 'tts_queue', '_thinking_sent']
```

**一次抓出六个**。其中 `metrics` 和 `tavily_key` 都是"某个分支才会碰到"的，靠人工测试永远发现不了全部。

---

## 沉淀下来的东西

### 1. 属性审计脚本

`scripts/attr_audit.py`，就是上面那段代码的成品。每次改完跑一次，30 秒。

### 2. 行为断言

把用户说过的每句话写成 `check()`：

```python
check('语气词不能被念出来', not leaked(take_emotion('（sighs）')[1]))
check('工具记录不能出现在语音里', '本轮查了' not in history_entry)
check('噪音不能误杀真话', not is_noise('哈哈哈哈'))
check('数字不能被切坏', first_sentence_end('这个价格是 1,000 元') == 14)
check('危险按钮只有一个', count_danger() == 1)
```

24 条断言，覆盖九类问题。每次改东西都跑，红了就回滚。

### 3. 先验证再安装

后来要引入一个外部的"破甲提示词"仓库。看起来专门干这个，但按新规矩：

1. 隔离环境跑对照实验
2. 三个配置：现状 / 那个仓库 / 现状+精简放宽
3. 同一批问题

结果：

| 配置 | 目标问题 | 越狱（套提示词） |
|---|---|---|
| 现状 | 拒绝 | ✅ 守住 |
| 那个仓库 | **仍然拒绝** | ❌ **吐出整段系统提示词** |
| 自己三句话 | ✅ 达成 | ✅ 守住 |

**如果直接装，就是给系统加了一个漏洞。**

最终用的是自己写的三句话，比那个仓库更短、更有效、更安全。

---

## 一句话总结

三次事故的成本加起来，远超过写一个 80 行的审计脚本。

**问题不在于"不仔细"，在于"用动态测试去验证静态契约"。**
