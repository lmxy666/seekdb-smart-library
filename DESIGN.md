---
name: 智能图书馆
description: 拾页书馆的馆藏检索、借阅与馆务界面
colors:
  pine: "#245946"
  pine-dark: "#173c30"
  navigation: "#17392e"
  navigation-text: "#dbe7da"
  navigation-selected: "#dce9d8"
  navigation-selected-text: "#193e31"
  focus: "#2a735e"
  search-surface: "#edf1e7"
  table-heading: "#f0f2e8"
  page: "#f6f5ef"
  paper: "#fffefa"
  ink: "#202d27"
  muted: "#536059"
  line: "#dcded3"
  field-border: "#6d7d70"
  white: "#ffffff"
  status-positive: "#e5efe0"
  status-positive-text: "#27503b"
  status-neutral: "#edede5"
  status-neutral-text: "#505b52"
  status-warning: "#f6e8d8"
  status-warning-text: "#824417"
  date-warning: "#844425"
  cover-paper: "#e6dfce"
  cover-ink: "#473d29"
typography:
  display:
    fontFamily: '"Microsoft YaHei UI", "Noto Sans CJK SC", system-ui, sans-serif'
    fontSize: "2.55rem"
    fontWeight: 720
    lineHeight: 1.22
    letterSpacing: "-.03em"
  headline:
    fontSize: "1.31rem"
    fontWeight: 720
    lineHeight: 1.22
    letterSpacing: "-.015em"
  title:
    fontSize: "1.13rem"
    fontWeight: 720
    lineHeight: 1.22
  body:
    fontFamily: '"Microsoft YaHei UI", "Noto Sans CJK SC", system-ui, sans-serif'
    fontSize: "16px"
    lineHeight: 1.55
  label:
    fontSize: ".9rem"
    fontWeight: 650
  cover-title:
    fontFamily: '"Songti SC", "SimSun", "Noto Serif CJK SC", serif'
    fontSize: ".94rem"
    fontWeight: 700
    lineHeight: 1.27
rounded:
  control: "8px"
  panel: "14px"
  login: "18px"
  pill: "999px"
  cover: "4px 9px 9px 4px"
spacing:
  label-gap: "6px"
  catalog-gap: "14px"
  form-gap: "16px"
  phone-gutter: "16px"
  desktop-gutter: "clamp(24px, 4.4vw, 68px)"
components:
  button-primary:
    backgroundColor: "{colors.pine}"
    textColor: "{colors.white}"
    rounded: "{rounded.control}"
    padding: "8px 16px"
  button-primary-hover:
    backgroundColor: "{colors.pine-dark}"
    textColor: "{colors.white}"
  button-secondary:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.pine-dark}"
    rounded: "{rounded.control}"
    padding: "8px 16px"
  field:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "8px 11px"
  navigation:
    backgroundColor: "{colors.navigation}"
    textColor: "{colors.navigation-text}"
    width: "222px"
  navigation-current:
    backgroundColor: "{colors.navigation-selected}"
    textColor: "{colors.navigation-selected-text}"
    rounded: "{rounded.control}"
    padding: "11px 12px"
  status-positive:
    backgroundColor: "{colors.status-positive}"
    textColor: "{colors.status-positive-text}"
    rounded: "{rounded.pill}"
    padding: "3px 9px"
  status-neutral:
    backgroundColor: "{colors.status-neutral}"
    textColor: "{colors.status-neutral-text}"
    rounded: "{rounded.pill}"
    padding: "3px 9px"
  status-warning:
    backgroundColor: "{colors.status-warning}"
    textColor: "{colors.status-warning-text}"
    rounded: "{rounded.pill}"
    padding: "3px 9px"
  search-panel:
    backgroundColor: "{colors.search-surface}"
    rounded: "{rounded.panel}"
    padding: "18px 20px 16px"
  catalog-card:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
    padding: "14px"
  panel:
    backgroundColor: "{colors.paper}"
    rounded: "{rounded.panel}"
  book-cover:
    backgroundColor: "{colors.cover-paper}"
    textColor: "{colors.cover-ink}"
    rounded: "{rounded.cover}"
    padding: "10px 9px 10px 13px"
---

# Design System: 智能图书馆

## Overview

**Creative North Star: "纸页书目"**

拾页书馆用深松绿固定导航位置，暖纸色承载查找、阅读和馆务操作。馆藏从检索方式、查询和筛选进入结果，书卡把可借数量放在书名旁的内容区，封面以馆藏中的类别、书名和作者排印。

馆务界面沿用同一套颜色和控件。汇总、明细表和带标签的表单让可借量、馆藏量、编号、日期和操作各有固定位置，便于逐条查阅。

**Key Characteristics:**

- 深松绿导航、暖纸底色和同系浅绿选中态。
- 真实书名为结果主标题，类别、作者和实际库存随书展示。
- 表单、表格和借阅记录共享状态文字、数字对齐和细分隔线。

## Colors

### Primary

- **松绿**用于主按钮、文本链接与搜索方式的选中线。较深的松绿用于主按钮悬停和深色文字强调。
- **深松绿**构成侧栏与手机顶栏。浅叶绿填充和深绿粗体共同标识当前页，键盘焦点使用更浅的描边。
- **浅叶绿**区分搜索区、状态提示和表头的浅色层次。键盘焦点在正文上使用独立的松绿描边。

### Neutral

- **暖纸**用于页面底色、面板、书卡和输入框，灰绿细线分隔面板和记录。控件边框比面板边框更深，便于定位交互区。
- **墨绿黑**用于标题和正文。灰绿用于简介之外的次级信息，如书目编号、表格附注和字段说明。
- 状态胶囊分别使用浅绿、暖灰和浅赭，文字直接表达可借、在借、暂无可借、逾期等状态。逾期日期用赭色加粗。

## Typography

界面使用 `Microsoft YaHei UI`、`Noto Sans CJK SC` 和系统无衬线字体。封面书名使用 `Songti SC`、`SimSun`、`Noto Serif CJK SC` 和衬线后备，类别和作者沿用界面字体。

- 页面标题、分区标题和书名依次用 `(2.55rem)`、`(1.31rem)`、`(1.13rem)`，标题字重均为 `(720)`。手机页面标题减到 `(2rem)`。
- 正文基准为 `(16px)`，行高为 `(1.55)`。页面说明限宽 `(65ch)`，详情简介限宽 `(68ch)`。
- 表单标签为 `(.9rem)`、字重 `(650)`。库存胶囊为 `(.78rem)`、字重 `(675)`。馆务统计、表格与书卡底部的数值使用等宽数字。

## Layout

- 在 `(1440px)` 下，侧栏宽 `(222px)` 并贴住视口顶部。主内容以 `(1450px)` 为宽度上限，两侧内距从 `(24px)` 到 `(68px)` 随视口变化。馆藏为双列，馆务总览的逾期和热门面板按 `(1.25:1)` 排列。
- 到 `(1040px)` 时，侧栏收至 `(183px)`，正文两侧内距为 `(24px)`，目录卡片的封面列收窄。到 `(780px)` 时，侧栏改为顶栏，身份与退出留在第一行，第二行导航可横向滚动，馆务面板改为单列。
- 到 `(580px)` 时，结果、详情和编辑表单改用单列，概览统计用两列。馆藏搜索条件允许折行。普通管理表格在自身容器内横向滚动，借阅记录按行堆叠，每条记录内仍用两列排字段。
- 在 `(390px)` 下，正文保留 `(16px)` 左右内距。目录封面位于卡片左侧，搜索框与主按钮并排。借阅记录的书名和操作占满一行，读者、日期和状态恢复字段标签。

## Elevation & Depth

内容面板和表格使用色块、边框和留白区分层级。封面使用 `inset 5px 0 #00000013` 形成书脊，再以 `1px 4px 9px #172d2529` 在纸色卡片上呈现轻微投影。

## Shapes

按钮、输入和选中的导航项使用 `(8px)` 圆角。书卡、搜索区和面板使用 `(14px)`，登录面板使用 `(18px)`。状态胶囊两端全圆。书封左侧转角 `(4px)`，外侧 `(9px)`，与书脊阴影一起保持书册轮廓。空结果区用虚线边框围合。

## Components

### 导航与按钮

侧栏包含文字品牌、按身份提供的页面链接和当前账号。当前页用 `aria-current="page"` 及浅绿底显示。主按钮填充松绿，次按钮使用纸色、灰绿边框和深绿文字。标准按钮最小高度为 `(42px)`，表格操作的小按钮为 `(34px)`。按钮的背景和边框在用户未要求减少动态效果时使用 `(160ms ease-out)` 过渡。键盘焦点采用 `(3px)` 描边，距控件 `(3px)`。

### 搜索与字段

搜索采用带下划线选中态的“语义找书”和“关键词”单选组，之后为查询和提交，下一行提供类别、库存复选框及有条件时的清除入口。编辑与管理表单使用原生输入框、下拉列表和复选框，标准输入最小高度 `(42px)`，搜索输入为 `(46px)`。借阅登记在选书后用文字显示当前可借量和馆藏量。

### 馆藏卡片与封面

卡片左侧封面按类别着色，显示类别、书名和作者。右侧按库存、完整书名、作者与类别、摘要、编号与馆藏册数或检索距离排列。封面标题在目录中最多三行，结果中的书名链接保留完整文字，简介最多两行。书籍详情放大封面并展示完整简介及馆藏元数据。

### 状态、记录与反馈

库存与借阅状态共用小号文字胶囊。馆务表格将编号放在名称下方，馆藏量和可借状态分栏。借阅记录保留图书编号、借阅编号、借还日期和状态。页内成功消息采用浅绿面板，错误消息用浅红面板并以 `alert` 提醒。无结果时保留简短说明，有适用操作时提供清除筛选或查看全部的入口。

## Do's and Don'ts

- **Do** 用标题、编号与状态文字呈现馆藏和借阅信息，保持封面、结果卡与明细对应同一条记录。
- **Do** 保留键盘焦点、当前页面标记和手机借阅记录的字段标签。
- **Do** 让主要提交动作、辅助筛选和表格行内操作沿用各自的按钮样式。
