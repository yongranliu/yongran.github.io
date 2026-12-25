# 帧间 · 豪然的番剧手账

个人番剧手账网站，数据来自我的 [Bangumi 收藏](https://bangumi.tv/user/1152693)。纯静态网站，用 GitHub Pages 托管。

- `index.html` 页面结构，`style.css` 样式，`app.js` 交互，`music.js` 配乐控制
- `data.json`、`metadata.json`：收藏快照与条目信息；页面里的「更新收藏」会实时读取 Bangumi
- `assets/`：封面、首页横图、字体、配乐；`assets/art/` 是点开「看大图」时用的高清海报（其中 20 张小图用 Real-ESRGAN / Real-CUGAN 在本机放大修复过）
- `assets/scene/`：169 部作品详情页的横版画面，逐部挑选（人物要完整，不拿竖版海报放大裁切），主要来自 AniList 与 Kitsu，少数来自正版播放站、电视台和作品官网；高度不足 700 像素的在本机修复过。焦点位置写在 `app.js` 的 `SCENES` 里：`编号:[左右%, 上下%, 手机上的左右%, 宽度%, 高度%]`，后两项可省。新作品还没配横图时，详情页用封面的颜色做底、旁边放完整海报
- `tools/subset_fonts.py`：把站内用到的字单独打包到 `assets/fonts/core/`，减小首次加载；改了大段界面文字后重跑一次，不跑也不会缺字
- `tools/build_views.py`：给首页“回忆”（`memory.html`）、“放映”（`room.html`）、“片架”（`shelf.html`）准备素材，写到 `assets/views/`；每日同步后自动运行，只重做变过的图。原来的手账仍是 `index.html`，直接打开网址会先到“回忆”，带 `#` 的链接照旧直达
- `tools/sync_bangumi.py`：把 Bangumi 收藏同步到上面两个 JSON，新作品会自动补封面。`.github/workflows/sync-bangumi.yml` 每天运行一次，有变化才提交

每部作品有自己的地址，例如 `#anime/2784`，可以直接分享。

本地预览：`python3 -m http.server 8000`，然后打开 http://localhost:8000 。

图片、动画、音乐版权归各自权利人，来源见网站页脚。
