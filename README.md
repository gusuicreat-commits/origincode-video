# 中源黑客松 · 项目宣传片

[下载最新版安装包](https://github.com/gusuicreat-commits/origincode-video/releases/latest/download/origincode-video.zip) · [查看发布记录](https://github.com/gusuicreat-commits/origincode-video/releases) · [固定使用 v1.0.0](https://github.com/gusuicreat-commits/origincode-video/releases/tag/v1.0.0)

Windows 和 Mac 使用同一个 Codex Skill。安装并完成首次配置后，在自己的项目中打开新对话，发这一句话。

> 用 $origincode-video 把当前项目做成中源黑客松系列宣传片。

启动后，AI 会先问作品全名、片头片尾作者和顺序，同时请你核对赛事名称、年份与作品类别。支持多人、团队名和明确不署名。已在本次对话给出答案时只补问缺项。可以同时提供一句话简介、主办方名称和专场标志。新开场的积分授权另行核实。

输出 **70–80 秒的竖屏 MP4**，1080 × 1920，30 fps。赛事片头、真人开场规范、字体、版式、灯光、材质、旁白与音乐保持统一。AI 从项目取材，设计三维造型、空间布局、物体动画和运镜。

## 1. 准备环境

- 建议使用 Python 3.11 或更新版、Node.js 22.15 或更新版、含 libx264 的 FFmpeg 和 ffprobe。建议预留至少 2 GB 空间。
- 电脑上安装 Chrome 或 Edge，显卡需支持硬件加速的 WebGL 2。出图时使用临时浏览器配置，关闭后自动清理。两端默认用同一套内置字体，包含画面字幕和三维模型上的文字。
- Windows 的 [FFmpeg 便携包](https://www.gyan.dev/ffmpeg/builds/) 可将 `bin` 加入 PATH。也可将 `ffmpeg.exe` 和 `ffprobe.exe` 放到 `%LOCALAPPDATA%\origincode-video\bin` 供制作和切片程序使用。
- Mac 也可在有图形界面和 Swift 命令行工具时使用 WebKit。要复现旧版苹果字体，预览和出片都使用 `--engine classic`。两端比较时均使用默认 Chromium 方案。

## 2. 安装与自检

向团队分享时，推荐使用[最新版安装包](https://github.com/gusuicreat-commits/origincode-video/releases/latest/download/origincode-video.zip)。解压后将包含 `SKILL.md` 的 `origincode-video` 文件夹放入用户目录下的 `.codex/skills`，随后只执行对应平台的环境检查命令。已有同名手动安装目录时请先将它备份到技能目录外。

使用 Git 安装时，以下命令从默认分支 `main` 获取当前版本。需要和本次发布保持一致的团队，可以直接下载 [v1.0.0 固定版安装包](https://github.com/gusuicreat-commits/origincode-video/releases/download/v1.0.0/origincode-video.zip)，也可以在下方的 `git clone` 后加上 `--branch v1.0.0`。

### Windows · PowerShell

```powershell
$S = Join-Path $HOME ".codex\skills\origincode-video"
git clone https://github.com/gusuicreat-commits/origincode-video.git "$S"
python -X utf8 "$S\scripts\film.py" doctor
```

### macOS · 终端

```sh
S="$HOME/.codex/skills/origincode-video"
git clone https://github.com/gusuicreat-commits/origincode-video.git "$S"
python3 "$S/scripts/film.py" doctor
```

`doctor` 检查母版、依赖和出图设备，不生成录音、不使用即梦积分。Windows 输出中看 `WebGL 2` 一行确认实际显卡。需要指定显卡时，可先在当前 PowerShell 中运行 `$env:ORIGINCODE_GPU = "5070"`，把示例数字换成自己显卡的型号。实际设备不符时会停下。浏览器装在自定义位置时，将 `ORIGINCODE_BROWSER` 设为可执行文件绝对路径。

已安装的副本不会随 GitHub 发布自动升级。跟随 `main` 的 Git 安装可运行 `git -C "$HOME/.codex/skills/origincode-video" pull --ff-only` 更新。使用 ZIP 安装时重新下载并替换旧目录。固定在标签上的安装会保留所选版本。安装或更新后新开对话。

## 3. 准备声音和开场

| 场景 | 需要准备 |
| --- | --- |
| 首次录音、补录或改词 | 使用有权限调用系列专属音色的账户，在本机设置 `ORIGINCODE_VOICE_ID` 和 `OPENAI_API_KEY`，或按[配音配置说明](references/generate.md#原工程的声音)准备本地配置。新录音会产生 API 用量。 |
| 新项目的真人情境 | 登录即梦。AI 先准备场景提示词、核对已有素材和报价，只有在本次明确授权后才提交一条，不充值、不自动重抽。 |
| 同项目重拍或换电脑出片 | 保留完整可信的任务目录，包含隐藏的 `.live`、开场原片和记录、项目素材、原混音、时间轴。录音和校验索引齐备时可离线使用。旧工程迁移请看[跨电脑复用已有原声](references/generate.md#跨电脑复用已有原声)。 |

运行 `scripts/voice.py` 只核对本机配音配置，不联网、不录音。仓库不含密钥、音色编号、私人录音或登录信息。真实配置只保留在录音电脑上，不要粘贴到聊天、仓库或 Issue。

## 4. 在自己的项目中制作

尽量保证项目可以运行，或准备清晰的真实演示录屏。发开头那句话，AI 会核对功能、选材、写分镜、建模、预览并导出到新的本地目录。已有内容有效的同项目成片时，默认复用真人开场和原声，重新设计画面。

### 确认署名和场次

第一次制片和新重拍按[署名与场次说明](references/credits.md)生成任务内的 `event.json` 和 `credits.json`。换场次只需调整任务内的配置，系列片头、字体和版式保持一致。[默认配置](assets/event.json)提供场次名称、年份、类别、可选主办方及单独的活动标志。获奖作品必须有明确依据。旧工程先复制或重拍到新目录，按本次答复保存确认，再制作。不要把个人署名和专场素材提交到公共仓库。

### 独立审片

程序预检可见性、遮挡、字高和界面露边。预览会生成一份不含工程和账号配置的本地审片包，包含画面、试听、时间点和逐镜空表。支持独立任务的 AI 会调用未参与创作的审片者，核对实际画面与声音、三维造型和操作证据。收到返工意见后修改并重新送审，最多自动返工两轮。使用者可查看[审片流程](references/review.md)。

独立审片需要能看图、听音的独立 AI 任务或独立人工。无法独审时，可用 `render --draft` 输出 `待审样片.mp4` 交另一人复核。正式渲染会检查每镜意见和版本匹配，程序不能证明填写者身份。出片后仍需原速复查抽样之间的动作与切点。

检查器将三维镜头和界面镜头分开比较，识别反复推拉、相似运动路径与停顿。程序指出具体镜号，改法由 AI 自行设计。固定机位可以保留，刻意呼应的处理见[运镜说明](references/design.md#运镜重复时)。

收到 `成片.mp4` 后，用 `运镜.jpg` 复查动作和遮挡，用 `试听.m4a` 核对旁白。保留任务目录和 `时间轴.json`，方便重拍。

## 参考与许可

- [执行入口](SKILL.md) · [系列母版与环境](references/series.md) · [生成流程](references/generate.md)
- [美术与造型](references/art-direction.md) · [摄影与运镜](references/cinematography.md) · [动画与节奏](references/animation.md)
- 内附 Three.js r170 和部分扩展，保留其 [MIT 许可和署名](assets/库/three/LICENSE)。
- 统一版使用 Google Fonts 的 [Noto Sans SC](https://github.com/google/fonts/tree/main/ofl/notosanssc) 与 [Roboto Mono](https://github.com/google/fonts/tree/main/ofl/robotomono)，包内附带 [Noto Sans SC 许可](assets/fonts/NotoSansSC-OFL.txt)和 [Roboto Mono 许可](assets/fonts/RobotoMono-OFL.txt)。
