# 中源黑客松 · 项目宣传片

[下载最新版安装包](https://github.com/gusuicreat-commits/origincode-video/releases/latest/download/origincode-video.zip) · [查看发布记录](https://github.com/gusuicreat-commits/origincode-video/releases) · [固定使用 v1.3.0](https://github.com/gusuicreat-commits/origincode-video/releases/tag/v1.3.0)

**Codex、Claude Code、Gemini CLI 和 VS Code 中的 GitHub Copilot 都可以按下表配置。** Windows 和 macOS 共用一个安装包。其他 AI Agent 只要能读取 [SKILL.md](SKILL.md)、读写项目文件并运行本地命令，也能按步骤制作。纯聊天助手可以协助写分镜，无法直接在你的电脑上导出视频。

### v1.3.0 默认用纯代码 2D 开场，后续画法由 AI 选择

赛事片头保持不变。正文第一镜默认用[纯代码 Canvas 2D 动画](references/canvas.md)演示使用产品前遇到的困难，无需视频生成账号或积分。如果观众需要看懂空间关系，且当前 Agent 能稳定呈现关键动作，就可以选 3D。用户指定的画法优先。

后续镜头可自由组合二维、三维、实拍和真实项目界面，至少保留一镜真实演示。没有三维镜头数量要求，建模、布局、动作和运镜由 AI 自行设计。系列标志、字体、声音与版式沿用原规范。

- **动作联动**　可用 [`follow`](references/design.md#动作联动) 让笔尖沿线移动，或让探头贴住运动中的部件。其他物体和相机仍可独立运动。
- **断点续传**　[远程渲染](references/series.md#可选的远程渲染节点)时，上传素材、回传区段和检查图都能在校验后续传。请把制作电脑和渲染电脑更新到同一版。

### 画面检查

- **动作表达**　确认观众有机会看见动作和结果。明确标记了接触动作时，会提示笔尖、探头等部位在画面上是否对得上。
- **物体遮挡**　检查重要物件和字迹是否被其他物体、标题或标签挡住，指出可疑时段和遮挡来源。
- **画面裁切**　检查印字、界面边缘和重点框。对指定的界面重点框，在阅读时段逐帧计算出画比例，合并多边裁切。

快检区分「必须修复」和「仅供复核」。保留有意的特写、遮挡和揭示。程序只能辅助判断可见性，文字含义、动作是否自然和整片效果仍需独立审片。详见[检查范围](references/review.md#可读性指标)。

### v1.1.1 修复了中源黑客松标志底部缺横线的问题

原图的底边一直是完整的。旧版取图时裁掉了最下方一横，正文顶部和片尾都会受影响。新版按完整图形范围绘制，保留原来的位置和尺寸。在 RTX 5070 上抽查了编码后的正文顶部 63 帧、片尾 57 帧，两处底边都已闭合。

**已经装过旧版的同学**请更新本地 Skill，使用远程渲染时两台电脑都要更新。已导出的 MP4 不会自动变化。需要修复旧片时，用新版从原工程重新渲染并复审即可，无需重录旁白。

### 复制给 AI 安装

> 请从 https://github.com/gusuicreat-commits/origincode-video/releases/latest/download/origincode-video.zip 下载最新版，把完整的 origincode-video 文件夹安装到你支持的个人技能目录，再用 Python 运行安装目录里的 scripts/film.py doctor，告诉我还缺什么。

### 在自己的项目里调用

安装后，在要拍摄的项目目录新开对话，按使用的工具选择一句。下表的 `~` 代表用户主目录。

| 本地 AI Agent | 个人技能目录 | 发给 AI 的一句话 |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | `~/.agents/skills/` | 用 `$origincode-video` 把当前项目做成中源黑客松系列宣传片。 |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/` | `/origincode-video 把当前项目做成中源黑客松系列宣传片。` |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | `~/.gemini/skills/` 或 `~/.agents/skills/` | 请使用 origincode-video 技能，把当前项目做成中源黑客松系列宣传片。 |
| [VS Code 中的 GitHub Copilot](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference) | `~/.copilot/skills/` | 在聊天框输入 `/` 选择 `origincode-video`，再输入“把当前项目做成中源黑客松系列宣传片”。 |

已在 `~/.codex/skills/` 安装的用户可在原目录更新，无需迁移。Codex 与 Gemini CLI 共用 `~/.agents/skills/` 时只需安装一份。

**如果 Agent 没有技能菜单**，可以把完整文件夹解压到项目根目录，再发送下面这句。

> 请先读取 ./origincode-video/SKILL.md，把它所在的目录作为技能目录，按里面的步骤把当前项目做成中源黑客松系列宣传片。

### 制作前准备

- 准备可运行的项目或真实演示录屏。AI 会先确认作品全名、作者顺序、赛事名称、年份和作品类别，已给出的信息不重复问。支持多人、团队名或不署名。
- 默认用项目里的物件、流程或数据做本地场景动画，无需即梦账号、积分或预先拍摄。可指定使用自己的实拍。选用即梦真人开场时，需要 Agent 能操作已登录即梦的浏览器，并由你确认积分用量。也可以按 AI 给的提示词自行生成并提供原片。
- 首次配音或补录先确认本片允许的段数，再按需[配置原音色和 API](#3-准备声音和开场)。独立审片需要能看图、听音的另一位 AI 或人工审片者。

输出 **70–80 秒的竖屏 MP4**，1080 × 1920，30 fps。赛事片头、开场大字与转场、字体、版式、灯光、材质、旁白与音乐保持统一。AI 从项目取材，设计二维或三维造型、空间布局、物体动画和运镜。

**实测范围**　Windows 和 macOS 均已验证渲染。Codex 内的 DeepSeek Max 已实测到独立审片、返工和待审样片导出。Claude Code 已通过技能目录格式校验。其他 Agent 的安装和调用方式按官方文档列出，尚未逐一完成全流程出片测试。

## 1. 准备环境

- 建议使用 Python 3.11 或更新版、Node.js 22.15 或更新版、含 libx264 的 FFmpeg 和 ffprobe。建议预留至少 2 GB 空间。
- 电脑上安装 Chrome 或 Edge，显卡需支持硬件加速的 WebGL 2。出图时使用临时浏览器配置，关闭后自动清理。两端默认用同一套内置字体，包含画面字幕和三维模型上的文字。
- Windows 的 [FFmpeg 便携包](https://www.gyan.dev/ffmpeg/builds/) 可将 `bin` 加入 PATH。也可将 `ffmpeg.exe` 和 `ffprobe.exe` 放到 `%LOCALAPPDATA%\origincode-video\bin` 供制作和切片程序使用。
- Mac 也可在有图形界面和 Swift 命令行工具时使用 WebKit。要复现旧版苹果字体，预览和出片都使用 `--engine classic`。两端比较时均使用默认 Chromium 方案。

## 2. 安装与自检

手动安装时，下载[最新版安装包](https://github.com/gusuicreat-commits/origincode-video/releases/latest/download/origincode-video.zip)，将完整的 `origincode-video` 文件夹放入上表对应的个人技能目录。确认目录结构为 `个人技能目录/origincode-video/SKILL.md`，同级保留 `scripts`、`assets`、`references` 和 `series.json`。已有同名手动安装目录时请先将它备份到技能目录外。

下方命令以 Codex 和 Gemini CLI 共用的 `.agents/skills` 为例。**其他 Agent 按上表修改第一行的安装路径。** 已解压 ZIP 的用户跳过 `git clone` 一行。Git 默认获取 `main` 分支，固定版本可下载 [v1.3.0 安装包](https://github.com/gusuicreat-commits/origincode-video/releases/download/v1.3.0/origincode-video.zip)。

### Windows · PowerShell

```powershell
$S = Join-Path $HOME ".agents\skills\origincode-video"
git clone https://github.com/gusuicreat-commits/origincode-video.git "$S"
python -X utf8 "$S\scripts\film.py" doctor
```

### macOS · 终端

```sh
S="$HOME/.agents/skills/origincode-video"
git clone https://github.com/gusuicreat-commits/origincode-video.git "$S"
python3 "$S/scripts/film.py" doctor
```

`doctor` 检查母版、依赖和出图设备，不生成录音、不使用即梦积分。Windows 输出中看 `WebGL 2` 一行确认实际显卡。需要指定显卡时，可先在当前 PowerShell 中运行 `$env:ORIGINCODE_GPU = "5070"`，把示例数字换成自己显卡的型号。实际设备不符时会停下。浏览器装在自定义位置时，将 `ORIGINCODE_BROWSER` 设为可执行文件绝对路径。

已安装的副本不会随 GitHub 发布自动升级。跟随 `main` 的 Git 安装可先按上面的第一行把 `S` 设为实际安装路径，再运行 `git -C "$S" pull --ff-only` 更新。使用 ZIP 安装时重新下载并替换旧目录。安装或更新后新开对话。

## 3. 准备声音和开场

| 场景 | 需要准备 |
| --- | --- |
| 首次录音、补录或改词 | 使用有权限调用系列专属音色的账户，在本机设置 `ORIGINCODE_VOICE_ID` 和 `OPENAI_API_KEY`，或按[配音配置说明](references/generate.md#原工程的声音)准备本地配置。新录音会产生 API 用量。 |
| 默认纯代码二维动画 | 使用支持 OffscreenCanvas 的 Chrome 或 Edge，本地逐帧绘制，无需视频账号。选择远端渲染时，绘制源码随画面任务发送到指定的电脑。 |
| 指定实拍 | 提供已有实拍文件，建议能看清一段约 5 至 8 秒的动作。 |
| 指定即梦真人 | 登录即梦。AI 核对已有素材和报价，只有在本次明确授权后才提交一条，不充值、不自动重抽。 |
| 同项目重拍或换电脑出片 | 保留完整可信的任务目录，包含隐藏的 `.live`、指定的视频原件与相应记录、项目素材、原混音、时间轴。录音和校验索引齐备时可离线使用。旧工程迁移请看[跨电脑复用已有原声](references/generate.md#跨电脑复用已有原声)。 |

运行 `scripts/voice.py` 只核对本机配音配置，不联网、不录音。仓库不含密钥、音色编号、私人录音或登录信息。真实配置只保留在录音电脑上，不要粘贴到聊天、仓库或 Issue。

## 4. 在自己的项目中制作

使用[对应 Agent 的调用方式](#在自己的项目里调用)启动制作。AI 会核对功能、选材、写分镜、绘图或建模、预览并导出到新的本地目录。已有内容有效的同项目成片时，默认复用原声，连同开场重新设计画面。明确要求保留旧开场时才沿用原镜。

### 确认署名和场次

先口头确认，再选择新片、离线重拍或改稿。已有待审工程可以复用已核验素材，仍须独立审片。按[署名与场次说明](references/credits.md)生成任务内的 `event.json` 和 `credits.json`。换场次只需调整任务内的配置，系列片头、字体和版式保持一致。[默认配置](assets/event.json)提供场次名称、年份、类别、可选主办方及单独的活动标志。获奖作品必须有明确依据。旧工程先复制或重拍到新目录，按本次答复保存确认，再制作。不要把个人署名和专场素材提交到公共仓库。

### 快检与渲染

先用 `proof` 看取景与排版。程序会按镜号和时间提示动作不清、物体挡字、关键区域出画和界面可能切字的位置。用 [focus](references/design.md#重点检查) 指明要看的对象或区域，造型、动画和镜头由创作者决定。10 镜快检生成 64 张画面样本。界面重点框出画检查按每秒 30 帧复算投影，无需多渲染图像。同任务修改一镜后，程序按画面依赖重算，普通单镜改动只需重画 6 张，跨镜转场会自动更新。准备独审时再用 `preview`，同一任务的后续完整预览复用未变区段。最终交付直接复制独审通过的文件。

默认使用本机。已拥有 Windows 渲染机的 Mac 用户可按[渲染节点说明](references/series.md#可选的远程渲染节点)通过私有 SSH 配置绑定单个项目，指定 GPU。仅向用户选定的节点发送画面所需的数据。配置、账户凭据和素材均不包含在公共包内。

### 独立审片

程序预检可见性、遮挡、字高和界面露边。预览会生成一份不含工程和账号配置的本地审片包，包含带声音的待审样片、试听、四张按镜号排列的图和预填时间的审片表。支持独立任务的 AI 会调用未参与创作的审片者，核对实际画面与声音、三维造型和操作证据。收到返工意见后修改并重新送审，最多自动返工两轮。使用者可查看[审片流程](references/review.md)。

听审、原速连续播放和逐镜画面分开判定。只有可定位的缺陷才返工。缺少核验能力时交付 `待审样片.mp4` 和审片包，可交另一位独立审片者核验同一版本。全部通过后程序核对工程与审片版本，原样导出已审视频。程序不能证明填写者身份。

二维快检查空画面、重复取帧一致性、文字大小、边界与包装重叠，逐镜查看动作与可读性。运镜检查器将三维镜头和界面镜头分开比较，识别反复推拉、相似运动路径与停顿。程序指出具体镜号，改法由 AI 自行设计。固定机位可以保留，刻意呼应的处理见[运镜说明](references/design.md#运镜重复时)。

**发布前请再看一次状态变化。** 静帧审片可能漏掉逻辑矛盾。重点看每镜最后一秒，确认条件、按钮和结果对应同一对象。例如，仍显示「缺项」时，画面不应同时提示「全部完成」。再原速播放带声视频，核对旁白和动作。保留任务目录和 `时间轴.json`，方便重拍。

## 参考与许可

- [执行入口](SKILL.md) · [系列母版与环境](references/series.md) · [生成流程](references/generate.md)
- [美术与造型](references/art-direction.md) · [摄影与运镜](references/cinematography.md) · [动画与节奏](references/animation.md)
- 内附 Three.js r170 和部分扩展，保留其 [MIT 许可和署名](assets/库/three/LICENSE)。
- 统一版使用 Google Fonts 的 [Noto Sans SC](https://github.com/google/fonts/tree/main/ofl/notosanssc) 与 [Roboto Mono](https://github.com/google/fonts/tree/main/ofl/robotomono)，包内附带 [Noto Sans SC 许可](assets/fonts/NotoSansSC-OFL.txt)和 [Roboto Mono 许可](assets/fonts/RobotoMono-OFL.txt)。
