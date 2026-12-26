# 中源黑客松 · 项目宣传片

给团队成员使用的 Codex Skill。在项目目录打开 Codex，完成下方安装和本机配置后，发送这一句。

> 用 $origincode-video 把当前项目做成中源黑客松系列宣传片。

成片为 **70–80 秒的竖屏 MP4**，1080 × 1920，30 fps。赛事片头、真人开场要求、字体、版式、灯光、材质风格、配音和音乐沿用系列母版。AI 根据项目设计三维造型、空间布局、物体动画和摄像机运动。

## 1. 安装

目前在 Apple Silicon Mac 的图形登录会话中验证过。渲染依赖 macOS 的 WebKit、WebGL 2 和 Swift，需要 Git、Xcode 命令行工具、Python 3.10+、Node.js 22.15+、FFmpeg 和 ffprobe。建议在工作盘至少留出 2 GB 空间。

在终端安装到本机的 Codex 技能目录。

```sh
mkdir -p "$HOME/.codex/skills"
git clone https://github.com/gusuicreat-commits/origincode-video.git "$HOME/.codex/skills/origincode-video"
```

如果已经通过 Git 安装，更新时用 `git -C "$HOME/.codex/skills/origincode-video" pull --ff-only`。如果之前手动装过同名文件夹，先备份到技能目录之外。

## 2. 配置声音和开场

| 场景 | 需要准备 |
| --- | --- |
| 首次出片、补录或改词 | 有权限使用系列专属音色的账户。在 Codex 能读取的本机环境中设置 `ORIGINCODE_VOICE_ID` 和 `OPENAI_API_KEY`，也可按[配音配置说明](references/generate.md#原工程的声音)使用本机配置文件。录制新旁白会产生 API 用量。 |
| 首次生成真人情境 | 已登录即梦的浏览器。AI 先写提示词、核对已有素材和当前报价。只有本次明确授权后才提交一条，不充值、不自动重抽。 |
| 同项目离线重拍 | 保留原任务目录、`.live` 录音缓存、开场及校验记录、素材和成片目录。仍需配置对应音色 ID。文件齐备且项目内容未变时，复用原声与开场，无需重新生成。 |

仓库不含密钥、专属音色编号、私人录音和登录信息。向团队负责人确认音色授权，真实配置只放在本机，勿粘贴到聊天、仓库或 Issue。

以下命令只检查本地配音配置，不联网、不录音。

```sh
python3 "$HOME/.codex/skills/origincode-video/scripts/voice.py"
```

## 3. 在自己的项目中出片

安装后新开一个 Codex 对话，选中要介绍的项目，发送开头那句话。尽量保证项目可以运行，或在项目里准备清晰的真实演示录屏。AI 会核对项目功能、选材、写分镜、建模、预览并导出到新的本地目录。

检查器分开比较三维和界面镜头，识别反复推拉、相似运动路径与停顿。它会指出具体镜号，改法由 AI 根据内容决定。固定机位可以保留，有意的对照或呼应见[运镜检查说明](references/design.md#运镜重复时)。

交付时看 `成片.mp4`，用 `运镜.jpg` 复查动作和遮挡，用 `试听.m4a` 核对旁白。保留任务目录和 `时间轴.json`，方便后续重拍。

## 参考

- [执行入口](SKILL.md) · [系列母版与环境](references/series.md) · [生成流程](references/generate.md)
- [美术与造型](references/art-direction.md) · [摄影与运镜](references/cinematography.md) · [动画与节奏](references/animation.md)
- 内附 Three.js r170 及部分扩展，保留其 [MIT 许可和署名](assets/库/three/LICENSE)。
