# TiviMate 单列表｜墨尔本 + 中文电视
本项目只整理直播地址和元数据，不代理、缓存或重新分发电视视频。不需要付费 IPTV 服务，也不绕过登录、DRM 或地域限制。公开可访问不等于获得第三方再发布或境外观看授权，请仅使用电视台允许的观看方式。

## 安装
1. 在 GitHub 新建 Public repository，建议名称 `tivimate-tv`，默认分支 main。
2. 将解压后的**目录内文件**全部上传到仓库根目录：merge.py、test_merge.py、README.md、output/、.github/workflows/update.yml。
   注意：.github 是隐藏目录；若用网页上传，务必核实工作流路径正确。也可以用 Git 命令直接提交全部文件。
3. GitHub → Actions → Update TiviMate playlist → Run workflow → Run workflow。
   若无推送权限，在 Settings → Actions → General 检查 Workflow permissions，以及分支保护规则。
4. 第一次成功后，把下列地址中的 USERNAME 换成自己的 GitHub 用户名，在浏览器确认能看到 M3U 文本：
   https://raw.githubusercontent.com/USERNAME/tivimate-tv/main/output/combined.m3u
   可选：将末尾的 combined.m3u 换成 manifest-ok.m3u，只保留最近一次成功通过 HLS manifest 检测的频道；云端地域限制可能使某个地区整组消失。两者只选一个 URL。
5. TiviMate 免费版已存在一个 playlist 时，进入 Settings → Playlists，编辑当前 playlist 地址；若不能编辑，请先保存旧地址再删除旧列表，随后添加新地址。旧收藏可能丢失。
6. EPG 使用 https://i.mjh.nz/au/Melbourne/epg.xml.gz （只包含澳洲节目表），本文件已随 M3U header 声明；是否自动载入取决于 TiviMate 版本与权限。

## 更新规则
- 遵循 GitHub Actions 的 UTC 定时，每天 17:17 UTC，即墨尔本次日 03:17 AEST / 04:17 AEDT（并非准点保证）。
- 下载四地区列表，以地区、精确频道 ID 和允许的来源域名过滤。保留 tvg-id、logo、频道名等元数据；不复制 Kodi 特有头部指令。
- 仅测试 HLS manifest，不下载音视频分片。状态写入 output/check-report.json。
- 国内频道和香港地区直播可能对 GitHub runner 或澳洲 IP 不开放；保留候选而不是误删，并在报告中记录，不代表能够播放。不提供任何解锁方法。
- 任意来源无法读取或无匹配频道时，本次脚本失败，不覆盖上一份列表。
- 每次成功运行更新带有 UTC 时间的报告，即使节目源不变也会产生提交。公共仓库若长期无活动，GitHub 可能禁用计划任务，可手动重新启用。
- TiviMate 仍需重新刷新播放列表，具体取决于免费版的更新功能。

## 来源及边界
- 澳洲：Matt Huisman 的墨尔本 RAW TV 列表（非 Kodi 版）；只选本地主要免费电视台和公开服务。其地址经第三方重定向或提供清单，不能视为每条都获得明确授权；本项目不复制额外请求头。9Now 要登录，Channel 9、9Gem、9Go!、9Life、9Rush 不纳入。
- 中国大陆、香港、台湾：IPTV-org 仅作候选索引，白名单限电视台自有域名或具名 CDN；不使用裸 IP、来历不明代理、付费频道或破解源。白名单不是法律授权证明。香港 RTHK/HOY 的条目被上游标记为地域限制。
- 公开来源参考：
  - https://www.matthuisman.nz/2017/07/australia-iptv-epg-files.html
  - https://github.com/matthuisman/i.mjh.nz/issues/213
  - https://github.com/iptv-org/iptv
  - https://www.rthk.hk/
  - https://www.ipcf.org.tw/
  - https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax

## 本机运行
Python 3.10+，无需安装第三方依赖。
```sh
python3 -m unittest discover -v
python3 merge.py
```
仅重新合并而不检查 HLS：`python3 merge.py --no-probe`。
离线测试可使用 `python3 merge.py --input-dir /path/to/downloads --no-probe`（目录包含 au.m3u、cn.m3u、hk.m3u、tw.m3u）。

## 检查报告
- manifest_ok：HTTP 成功、内容符合 HLS manifest 特征；未验证视频分片、解码、播放时长或墨尔本家庭网络。
- restricted_or_http_error：服务器拒绝或其他 HTTP 错误。
- not_hls_manifest：响应并非有效 HLS manifest。
- network_error：超时、DNS、TLS 等错误。
- not_checked：跳过检查。

## 扩容说明
- 新增 `01b Australia - FAST`，保留原有本地电视频道的独立分组。采用现有 MJH 列表中的具名七台、10/Pluto 免费网络视频频道及 SBS 免费 FAST 项目；排除音频频道、9Now 登录频道及来源不明的 IPTV 中转。部分免费服务需要登录，不尝试绕过。
- 扩大中国大陆省市电视台自有域名与公开服务白名单，台湾增加具名公开服务候选；香港补充 Pet Club TV（澳洲 Samsung 免费网络频道版本，不保证中文）。
- 免费服务本身的公开说明不等于授权任何第三方播放器或地区；保留上游地理限制，不使用解锁服务。通过检测仅指 HLS manifest，不代表播放成功。
- 官方 FAST 说明：https://support.7plus.com.au/hc/en-au/articles/360060642091-What-is-7plus 、https://helpdesk.tenplay.com.au/support/solutions/articles/16000165013-live-tv-with-pluto-tv 、https://help.sbs.com.au/hc/en-au/articles/9155349929615-What-is-a-FAST-channel-and-how-can-I-access-it-on-my-device

## 体育分组
- `05 Sports - 体育` 独立整理澳洲免费体育频道及现有山东体育候选，原频道不重复添加；检查报告保留原始地区。
- 新增 7AFL、Cricket Gold、LIV Golf Replays、Red Bull TV 候选，并将 Racing.com、Racing WA、FIFA+、山东体育移入本分组。内容可能包含集锦或重播，不保证赛事直播。仅限公开可访问清单，不绕过登录、付费或地域限制；第三方播放器授权不保证。
