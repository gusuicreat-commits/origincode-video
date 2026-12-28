# 作品名、作者和场次

本次答复优先。项目名只作候选，署名不能从用户名、账号、提交人或旧片推断。用户明确说沿用上次时核对对应记录，清除旧数据的不可见字符。作者合计最多 22 字（含分隔），作品名最多 10 字，过长请协商展示名。缺项只问一次，未答复先停在确认阶段。

| 用户答复 | 署名参数 |
| --- | --- |
| 给出个人、团队或多人 | `--author "$FIRST"`，多人照顺序追加 `--author "$SECOND"` |
| 明确要求照写「未知」等占位词 | `--author "未知" --literal-author`，记录原字显示选择 |
| 仅答「未知」「待定」等，意图不清 | 只问这一项，照原字显示、换个署名还是不署名？ |
| 明确不要署名 | `--anonymous`，不要传作者 |

不要附加零宽空格来绕过检查。片头片尾共用本次记录，film.json 只保留一致的 name，不填 author、award、awardSource。

## 按入口选好的模式执行一行

下面以单个作者为例，替换为对应署名参数。OLD 指向原 film.json。不要预建重拍或改稿目录。
```sh
# 离线重拍
python3 "$P/retake.py" "$OLD" "$JOB" --name "$TITLE" --author "$FIRST"
# 改稿
python3 "$P/retake.py" "$OLD" "$JOB" --revise --name "$TITLE" --author "$FIRST"
# 首次制作
python3 "$P/credits.py" "$JOB" --name "$TITLE" --author "$FIRST"
```

新片取[默认场次](../assets/event.json)，重拍或改稿复制原场次。以上命令在任务内保存 event.json 与 credits.json。获奖作品另加 `--award-source "$SOURCE"` 并核实依据。程序只校验记录一致性，操作者负责核实用户答复。

## 更换场次、标志或类别

场次需要变化时分两步。重拍或改稿先运行上面相应的 retake.py 命令，去掉作品名与署名参数，仅建副本。新片则先把默认场次复制到新 JOB/event.json。核对修改任务内的配置后，再用上面的 credits.py 写入本次答复，重新预览。

event.json 保留五项。event 为赛事全名，year 为四位数字，category 为参赛作品、展示作品或获奖作品。organizer 是主办方名称，logo 为任务内 PNG 相对路径（正斜杠、最长边 4096、上限 8 MB）。后两项没有就填空字符串。不要将参与方写成主办方。系列片头与中源标志始终保留。
