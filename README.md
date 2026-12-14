# Screen Beauty Pyramid · 影视角色颜值金字塔

给出电视剧／电影的名称和年份，制作一张以**剧中扮相**为依据的女性角色颜值排行榜：核对角色与剧照 → 网页确认与评分 → 自动分档排序 → 3:4金字塔海报。

这是面向支持本地 Skill 的 AI 助手的创作技能。联网查资料、核对图片与初评由助手完成；Python 脚本负责数据导入、可编辑页面和确定性图片排版，并非输入剧名就能独立采集的爬虫程序。

## 能做什么

- 根据作品名称、年份核对角色名、演员名和剧照，同名版本有歧义时先确认。
- `confirm.html` 编辑入选名单与照片，`rank.html` 修改总分和理由。
- 两页支持换图、点击照片后 Ctrl+V 替换、空白处 Ctrl+V 新增人物、保存自包含网页与导出 JSON。
- 100分制自动分档，档内按分数从高到低排列，同分保持原顺序。
- 默认四档，“拉完了”仅在用户要求时启用。
- 生成2400×3200的3:4海报，显示角色名、演员名及分数。
- 支持从已有确认页、排名页或其他助手的兼容JSON接续。

## 安装

需要 Python 3.10+、Pillow，以及可读取 Skill 的 AI 助手。联网采集还需要助手具备搜索和图片获取能力；真人剧照排版不依赖生图API。

```bash
git clone https://github.com/pig3three/screen-beauty-pyramid.git
cd screen-beauty-pyramid
python -m pip install -r requirements.txt
```

将仓库放入助手的技能目录，例如：

- Codex：`~/.agents/skills/screen-beauty-pyramid/`
- 其他支持本地技能的助手：按其安装规范放入包含 `SKILL.md` 的完整文件夹。

也可直接把 [SKILL.md](SKILL.md) 的路径交给助手读取。重启或刷新助手的技能列表后使用。

## 对话用法

### 从作品开始

> 使用 screen-beauty-pyramid，做《甄嬛传》2011年的女性角色颜值榜。只考虑剧中扮相，默认四档，先给我确认名单和排名，确认后再出图。

### 减少人工操作

> 使用 screen-beauty-pyramid，制作《某剧》某年的女性角色颜值金字塔。自动找剧照并初评，自动推荐标题，只在作品版本不明或排名需要确认时询问我。

### 从已有材料接着做

> 基于这个 confirm.html 继续。名单和照片已确认，先按100分制评分并生成排名页，暂不出图。

> 这个 ranking-confirmed.json 的分数已确认。按分数排序出3:4海报，用真人剧照，每格显示角色名、演员名和分数。

### 开启第五档

> 这次增加“拉完了”，低于60分归这一档。其他分档标准保持不变。

### 修改

> 把某角色改成92分，另一位改成78分，重新计算分档并更新排名页。

## 评分规则

只看演员出演时**该作品**的造型、妆发服饰及所给剧照状态，不参考剧外形象、其他作品、演技、人气、个人成就或角色善恶。五官协调、骨相脸型、妆发服饰、镜头状态、造型气质与辨识度，五项各1—20分。

| 档位 | 默认四档 | 启用第五档后 |
|---|---:|---:|
| 夯 | 91—100 | 91—100 |
| 顶级 | 81—90 | 81—90 |
| 人上人 | 71—80 | 71—80 |
| NPC | 1—70 | 60—70 |
| 拉完了 | 不启用 | 1—59 |

总分为1—100整数，用户直接修改总分时以总分为准。分项为观察记录，不反向覆盖用户总分。此榜仅代表个人审美，不是客观测量；不设人数配额，不为凑金字塔形状压低分数。

## 网页编辑

1. 在 `confirm.html` 勾选人物、编辑角色／演员名；点击照片后 Ctrl+V 可替换，Esc取消，也可选择图片文件。
2. 在 `rank.html` 修改总分，自动更新档位、档内降序和人数。未评分新人物保留待评分。
3. 名单确认导出 `roster-confirmed.json`；排名确认导出 `ranking-confirmed.json`。
4. 将导出文件交回助手即可接续，也可以交回保存后的HTML。

“保存网页”下载一份包含最新数据的HTML，请打开下载的新文件继续。浏览器不会直接覆盖原网页；原网页未保存的修改不会因刷新自动持久化。名单页与排名页是独立快照，通过导入导出交接，不是实时互相同步。

## 命令行用法

以下命令处理已有素材，**不会自动联网找剧照或替未评分人物打分**。

```bash
# 导入已有HTML或JSON，自动生成对应编辑页面
python scripts/prepare.py /path/to/confirm.html --out /path/to/task

# 排名已确认，生成海报与最终数据
python scripts/prepare.py /path/to/ranking-confirmed.json --out /path/to/task --render --title "某剧群芳谱，你认可吗？"

# 按需增加第五档
python scripts/prepare.py /path/to/ranking-confirmed.json --out /path/to/task --lowest-tier --render
```

Windows路径含空格时加双引号。总分缺失的人物需要先评测才能出图。远程图片URL应先下载到本地；支持相对路径、绝对路径、file URL及内嵌data图片。

分步脚本：

```bash
python scripts/import_data.py input.html task/roster-confirmed.json
python scripts/build_pages.py task/ranking-confirmed.json
python scripts/render_poster.py task/final.json task/pyramid-vertical.png
```

建议优先使用 `prepare.py`，它负责旧分数转换、自动分档和排序。旧25分制数据首次按总分×4转换，写入 `score_scale: 100` 防止重复转换；这只是量纲迁移，不代表重新评测。

## 数据格式

参见 [examples/sample.json](examples/sample.json)。示例仅展示结构，请自行准备有权使用的真实剧照。

```json
{
  "title": "作品名称",
  "year": "2011",
  "score_scale": 100,
  "enable_lowest_tier": false,
  "poster_title": "作品群芳谱，你认可吗？",
  "portrait_mode": "photo",
  "characters": [
    {
      "role": "角色名称",
      "actor": "演员名称",
      "still": "stills/character.jpg",
      "selected": true,
      "total": 92,
      "note": "结合所给剧照描述造型与镜头状态。"
    }
  ]
}
```

`scores` 可记录五维分项，`tier` 由总分计算。可选 `row_counts` 指定各档分行人数，如 `{"顶级":[3,4]}`；人数变化导致配置失效时自动重算。

## 排版与交付

象牙白底、普鲁士蓝标题、赭金细框，档位标签同宽且左侧上下对齐。每档≤6人一行；>6人分两行，默认上少下多，用户明确指定的5＋5等布局优先。人物保持比例，按分数顺序从左到右阅读。

最终交付：`pyramid-vertical.png`、可编辑 `rank.html`、`final.json`。排名名单、输入JSON和剧照保存在任务目录。人数过多导致文字与脸部难以阅读时应拆图，而不是漏人。

默认使用真实剧照拼版；只有明确要求手绘时才由助手调用可用生图工具，并核对角色相似度。仓库不附影视剧照、私人任务数据、账号密钥或公众号配置，也不自动发布到公众号。

## 目录

```text
SKILL.md
scripts/
  prepare.py          统一入口
  import_data.py      导入保存的HTML或JSON、还原图片
  build_pages.py      自包含名单页与排名页
  render_poster.py    3:4海报
  render_pyramid.py   旧版渲染兼容与公共图片/字体函数
references/
  rating-criteria.md
  handdraw-prompt.md
examples/sample.json
```

中文字体默认查找Windows微软雅黑、macOS PingFang或Linux Noto CJK。无中文字体时请先安装对应字体。
