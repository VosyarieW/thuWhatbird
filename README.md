# THUWhatBird - 校园鸟类识别问答智能体

一个基于对话的校园鸟类识别智能体。通过自然语言描述鸟的特征，智能体逐步推理并给出识别结果。

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 运行
python -m thuwhatbird

# 或直接运行
python thuwhatbird/main.py
```

## 运行示例

```
🐦 欢迎来到 THUWhatBird！

告诉我你看到了一只什么样的鸟，我帮你认出它来。
你可以描述：颜色、大小、行为，或者任何你注意到的细节。

例如："我看到了一只黑白相间的鸟，在树上叫"

你说: 我看到了一只黑白相间的鸟

🔍 这是我目前最好的推测：

  🐤 1. 灰喜鹊 — 45%
     ████████░░░░░░░░░░░░  依据: 颜色匹配: 黑色, 白色
  🐥 2. 白头鹎 — 25%
     ████░░░░░░░░░░░░░░░░  依据: 颜色匹配: 白色
...

它主要在做什么？是树栖、地上活动、还是在飞？
💡 比如：在树上叫、在地上觅食、在空中飞
```

## 项目结构

```
thuwhatbird/
├── main.py                    # 入口
├── config.py                  # 配置
├── data/
│   └── birds.json             # 30种校园鸟类知识库
├── core/
│   ├── knowledge_base.py      # 知识库管理
│   ├── feature_extractor.py   # 特征提取（规则+LLM）
│   ├── reasoner.py            # 推理引擎 & 概率计算
│   ├── conversation.py        # 对话状态机
│   └── prompter.py            # Prompt与输出格式化
├── api/
│   └── openai_client.py       # LLM调用封装
├── cli/
│   └── app.py                 # CLI交互界面
└── tests/                     # 测试
```

## 配置

编辑 `config.py` 或设置环境变量 `OPENAI_API_KEY` 来使用LLM增强特征提取。

## License

MIT
