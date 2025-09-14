
````markdown
# 日记插件 (Diary Plugin)（何夕改）

让麦麦能够回忆和记录每一天的聊天，生成个性化的日记内容。

当前适配 MaiBot 版本：v0.10.1

相比之前添加回了debug，查看日记内容，支持多篇日记查看，所有人都可以查看日记，全局和群聊日记分开（仅命令模式下分开）

---

## ⚠️ 重要注意事项！！！！

- **Bot 触发逻辑**：在群聊生成日记只生成对应群的日记。私聊的是生成全局的日记，就是所有聊天记录一起生成一篇。定时发送逻辑不变
- **版本兼容性**：旧版本插件可从右侧 Releases 页面获取，请根据 MaiBot 版本选择对应插件版本  
- **Bot 配置要求**：确保 MaiBot 配置文件中的 `bot.qq_account` 填写正确，该 QQ 号用于 QQ 空间发布和消息查询功能  
- **Bot 昵称设置**：`bot.nickname` 可自由更换，不影响插件功能，建议设置个性化昵称  

---

## 安装依赖

在使用插件前，请先安装必要的依赖：

```bash
cd plugins/diary_plugin
pip install -r requirements.txt
````

或手动安装：

```bash
pip install httpx pytz openai
```

---

## 配置文件管理

插件不再自动生成配置文件，请手动管理。

### 配置文件丢失

如果 `config.toml` 文件意外丢失：

1. 将 `config_template.toml` 复制一份，重命名为 `config.toml`
2. 重新配置相关参数

### 文件说明

* `config.toml`：实际使用的配置文件
* `config_template.toml`：配置模板文件，包含完整配置和详细说明

---

## 使用方法

### 日记命令

**注意：只有管理员才能使用所有命令**

**非管理员使用指令的响应**：

* 群聊内：无响应（完全静默）
* 私聊内：回复 "❌ 您没有权限使用此命令。"

```bash
# 生成日记
/diary generate              # 生成今天的日记
/diary generate 2025-08-24   # 生成指定日期的日记

# 日记概览
/diary list                  # 显示日记概览（统计 + 最近10篇）  
/diary list 2025-08-24       # 显示指定日期的日记概况  
/diary list all              # 显示详细统计和趋势分析  

# 调试命令
/diary debug                 # Bot消息读取调试，返回最近7天消息统计和指定日期消息概况  

# 帮助信息
/diary help                  # 显示所有可用命令

#查看日记内容
/diary view                  #查看当天日记列表
/diary view [日期]            # 查看指定日期的日记列表
/diary view [日期] [编号]     #查看指定日期的第N条日记内容
```

---

### 群聊/私聊生成说明

* **群聊触发**：仅生成当前群的日记

  * 检测到 `group_info` 存在时，插件只处理该群消息
  * 生成日记数量统计仅针对当前群

* **私聊触发**：生成全局范围的日记

  * 没有 `group_info` 时，插件处理所有活跃聊天
  * 可生成跨群日记，统计所有消息

---

### Command 指令说明

**generate 命令特点**：

* 忽略黑白名单配置，处理所有活跃聊天（群聊或全局）
* 使用 50k token 强制截断，确保生成稳定
* 支持单群或全局日记生成

**debug 命令特点**：

* 返回 Bot 信息（QQ号、昵称、别名）
* 最近 7 天消息统计（前 5 条活跃用户）
* 指定日期消息统计（用户消息/Bot消息、活跃聊天数量）
* 每个活跃聊天的用户和 Bot 消息数量
* 用于排查消息读取和 Bot 识别问题

---

## 配置说明

### 插件基础配置 `[plugin]`

```toml
[plugin]
enabled = true
config_version = "2.0.0"
admin_qqs = []
```

* `enabled`：控制插件是否启用
* `config_version`：配置文件版本
* `admin_qqs`：管理员 QQ 号列表，只有列表中的 QQ 号才能使用日记命令

---

### 日记生成配置 `[diary_generation]`

```toml
[diary_generation]
min_message_count = 3
min_messages_per_chat = 3
enable_emotion_analysis = true
```

* `min_message_count`：生成日记所需的最少消息总数
* `min_messages_per_chat`：单个聊天消息不足时跳过
* `enable_emotion_analysis`：是否根据聊天情感生成天气

**消息过滤机制**：

1. 按 `min_messages_per_chat` 过滤单个聊天
2. 检查剩余消息总数是否满足 `min_message_count`
3. 满足条件才会生成日记

---

### QQ 空间发布配置 `[qzone_publishing]`

```toml
[qzone_publishing]
qzone_word_count = 300
napcat_host = "127.0.0.1"
napcat_port = "9998"
```

* `qzone_word_count`：QQ 空间说说字数限制，超出自动截断
* `napcat_host`：Napcat 服务地址
* `napcat_port`：Napcat 服务端口

**Napcat 配置要求**：

1. 在 Napcat WebUI 新建 **http 服务器**
2. host 填 **127.0.0.1**，port 填 **9998**
3. 启用 **CORS 和 Websocket**

---

### 自定义模型配置 `[custom_model]`

```toml
[custom_model]
use_custom_model = false
api_url = "https://api.siliconflow.cn/v1"
api_key = "sk-your-siliconflow-key-here"
model_name = "Pro/deepseek-ai/DeepSeek-V3"
temperature = 0.7
max_context_tokens = 256
api_timeout = 300
```

* `use_custom_model`：是否使用自定义模型
* `api_url`：API 基础 URL（不含 `/chat/completions`）
* `api_key`：API 密钥
* `model_name`：模型名称
* `temperature`：生成温度
* `max_context_tokens`：上下文长度
* `api_timeout`：API 调用超时时间

---

### 定时任务配置 `[schedule]`

```toml
[schedule]
schedule_time = "23:30"
timezone = "Asia/Shanghai"
filter_mode = "whitelist"
target_chats = []
```

* `schedule_time`：每日生成日记时间
* `timezone`：时区设置
* `filter_mode`：白名单/黑名单模式
* `target_chats`：目标聊天列表

---

### 模型和截断机制

* **默认模型**：使用系统默认首要回复模型，超过 126k token 自动截断
* **自定义模型**：按 `max_context_tokens` 截断，可处理更长上下文

---

### 日志说明

* **INFO**：插件启动、配置状态、管理员配置、过滤模式、定时任务状态、模型调用信息、日记生成结果
* **DEBUG**：配置读取详情、Token 截断、消息过滤统计、聊天 ID 映射、技术细节

---

### 故障排除

* **权限不足**：QQ 号未在 `admin_qqs` 配置中
* **消息数量不足**：检查 `min_message_count` 和 `min_messages_per_chat`
* **QQ 空间发布失败**：检查 Napcat 服务是否运行、端口是否正确
* **自定义模型返回 400**：上下文长度超限，降低 `max_context_tokens`
* **API 调用超时**：聊天记录过多，可启用自定义模型并增加 `api_timeout`

---

```


