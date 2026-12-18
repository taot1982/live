// 腾云驾雾[官] - 腾讯视频官源 重制版
// 原 pagesheet 接口已被腾讯下线(404)，此版本改用与官方网页一致的 pbaccess 新接口：
//   分类列表: trpc.universal_backend_service.page_server_rpc.PageServer/GetPageData (channel_list_second_page)
//   新版频道: trpc.vector_layout.page_view.PageService/getPage (体育/宠物TV/中视频/音乐)
//   详情/剧集: GetPageData (detail_page_introduction / vsite_episode_list)
//   搜索: trpc.videosearch.mobile_search.MultiTerminalSearch/MbSearch
// 移植自可用版 腾讯视频.py
globalThis.vod1 = function(ids) {
    let html1 = request('https://pbaccess.video.qq.com/trpc.videosearch.mobile_search.MultiTerminalSearch/MbSearch?vplatform=2', {
        body: {
            "version": "25042201",
            "clientType": 1,
            "filterValue": "",
            "uuid": "B1E50847-D25F-4C4B-BBA0-36F0093487F6",
            "retry": 0,
            "query": ids,
            "pagenum": 0,
            "isPrefetch": true,
            "pagesize": 30,
            "queryFrom": 0,
            "searchDatakey": "",
            "transInfo": "",
            "isneedQc": true,
            "preQid": "",
            "adClientInfo": "",
            "extraInfo": {
                "isNewMarkLabel": "1",
                "multi_terminal_pc": "1",
                "themeType": "1",
                "sugRelatedIds": "{}",
                "appVersion": ""
            }
        },
        headers: {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/98.0.4758.139 Safari/537.36',
            'Content-Type': 'application/json',
            'origin': 'https://v.qq.com',
            'referer': 'https://v.qq.com/'
        },
        'method': 'POST'
    }, true);
    return html1;
};

// ---------- 常量 ----------
globalThis.__QQ_KEYS = ["all","anime_status","attraction","award","characteristic","child_ip","exclusive","gender","iarea","identity","ipay","iregion","item","itrailer","itype","iyear","language","pay","prefer","producer","recommend","recommend_1","recommend_2","recommend_3","sort","story","theater"];
globalThis.__QQ_H = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/109.0.5410.0 Safari/537.36',
    'Content-Type': 'application/json',
    'Origin': 'https://v.qq.com',
    'Referer': 'https://v.qq.com/'
};
globalThis.__QQ_OLD_URL = 'https://pbaccess.video.qq.com/trpc.universal_backend_service.page_server_rpc.PageServer/GetPageData?video_appid=1000005&vplatform=2&vversion_name=8.9.10&new_mark_label_enabled=1';
globalThis.__QQ_EPI_URL = 'https://pbaccess.video.qq.com/trpc.universal_backend_service.page_server_rpc.PageServer/GetPageData?video_appid=3000010&vplatform=2&vversion_name=8.2.96';
globalThis.__QQ_VEC_URL = 'https://pbaccess.video.qq.com/trpc.vector_layout.page_view.PageService/getPage?video_appid=3000010&vversion_platform=2';
globalThis.__QQ_NEW_IDS = ['100103', '100302', '110852', '100118'];
globalThis.__QQ_CTX = {};
globalThis.__QQ_NCTX = {};

globalThis.__qqReq = function(url, body) {
    return request(url, { method: 'POST', headers: __QQ_H, body: body });
};

globalThis.__qqTag = function(str) {
    try {
        if (str && typeof str === 'object') return str;
        return JSON.parse(str || '{}') || {};
    } catch (e) { return {}; }
};

globalThis.__qqIsTrailerTag = function(tag) {
    return /预告|花絮/.test(JSON.stringify(tag || {}));
};

globalThis.__qqRealEpisodeCount = function(vinfo) {
    let site = ((vinfo.episodeSites || [])[0]) || ((vinfo.playSites || [])[0]) || {};
    let eps = site.episodeInfoList || [];
    if (!eps.length) return 0;
    let max = 0;
    for (let i = 0; i < eps.length; i++) {
        let ep = eps[i] || {};
        let num = parseInt(String(ep.title || '').replace(/\s/g, ''), 10);
        if (!num || num < 1 || num > 99999) continue;
        if (__qqIsTrailerTag(__qqTag(ep.markLabel || ep.rawTags))) continue;
        if (num > max) max = num;
    }
    return max;
};

// ---------- 图片地址处理 ----------
// 腾讯封面 URL 形如 https://vcover-vt-pic.puui.qpic.cn/vcover_vt_pic/0/xxx/350 (无扩展名)
// 部分 TV 壳的图片加载器要求 URL 含图片扩展名，否则不加载 -> 显示空白方块
// 这里统一补足 "?.jpg" 查询参数（经实测服务端仍返回正常 jpeg 原图），不可直接加 ".jpg"(会返回占位图)
globalThis.__qqPic = function(url) {
    url = String(url || '');
    if (!url) return '';
    if (/\.(jpg|jpeg|png|webp|gif|avif)/i.test(url)) return url;
    return url + (url.indexOf('?') > -1 ? '&' : '?') + '.jpg';
};

// ---------- 安全日志 ----------
// 注意：部分壳没有全局 log 函数，直接调用会抛异常并中断整个 eval（已踩坑）
globalThis.__qqLog = function(s) {
    try { if (typeof log === 'function') log(s); } catch (e) { }
};

// ---------- 老频道分类 (GetPageData) ----------
globalThis.__qqCategory = function(tid, pg, flStr) {
    let d = [];
    tid = String(tid);
    let body = { page_params: { channel_id: tid, filter_params: flStr || 'sort=75', page_type: 'channel_operation', page_id: 'channel_list_second_page' } };
    if (pg > 1) {
        let ctx = __QQ_CTX[tid];
        if (!ctx) return { list: d, page: pg, pagecount: pg, end: true };
        body.page_context = ctx;
    } else {
        delete __QQ_CTX[tid];
    }
    let json = {};
    try { json = JSON.parse(__qqReq(__QQ_OLD_URL, body)); } catch (e) { __qqLog('一级请求失败: ' + e.message); return { list: d, page: pg, pagecount: pg, end: true }; }
    let ndata = json.data || {};
    let has_next = ndata.has_next_page && ndata.next_page_context;
    if (has_next) __QQ_CTX[tid] = ndata.next_page_context; else delete __QQ_CTX[tid];
    let mld = ndata.module_list_datas || [];
    if (mld.length) {
        let mods = mld[mld.length - 1].module_datas || [];
        if (mods.length) {
            let items = (mods[mods.length - 1].item_data_lists || {}).item_datas || [];
            for (let i = 0; i < items.length; i++) {
                let p = (items[i] || {}).item_params || {};
                if (!p.cid) continue;
                let tag = __qqTag(p.uni_imgtag || p.imgtag);
                d.push({
                    title: p.mz_title || p.title || '',
                    img: __qqPic(p.new_pic_vt || p.new_pic_hz || p.image_url_vertical || p.pic_496x280 || p.image_url || ''),
                    url: p.cid,
                    desc: ((tag.tag_4 || {}).text) || p.second_title || ''
                });
            }
        }
    }
    if (!d.length) {
        // 接口 has_next_page 永真：空页视为耗尽，防止无限翻页
        has_next = false;
        delete __QQ_CTX[tid];
    }
    try { rule.pagecount = rule.pagecount || {}; if (!has_next) rule.pagecount[tid] = String(pg); else delete rule.pagecount[tid]; } catch (e) { }
    return { list: d, page: pg, pagecount: has_next ? 9999 : pg, end: !has_next };
};

// ---------- 新频道分类 (vector getPage) ----------
globalThis.__qqNewCategory = function(tid, pg) {
    let d = [];
    tid = String(tid);
    let pageContext = null;
    if (pg > 1) {
        pageContext = __QQ_NCTX[tid];
        if (!pageContext) return { list: d, page: pg, pagecount: pg, end: true };
    } else {
        delete __QQ_NCTX[tid];
    }
    let body = {
        page_params: { page_type: 'channel', page_id: tid, scene: 'channel', new_mark_label_enabled: '1', vl_to_mvl: '', ad_exp_ids: '', ams_cookies: '', ad_trans_data: '{}', skip_privacy_types: '0', support_click_scan: '1' },
        page_bypass_params: {
            params: { platform_id: '2', caller_id: '3000010', data_mode: 'default', user_mode: 'default', specified_strategy: '', page_type: 'channel', page_id: tid, scene: 'channel', new_mark_label_enabled: '1' },
            scene: 'channel', app_version: '', abtest_bypass_id: ''
        },
        page_context: pageContext
    };
    let json = {};
    try { json = JSON.parse(__qqReq(__QQ_VEC_URL, body)); } catch (e) { __qqLog('新频道请求失败: ' + e.message); return { list: d, page: pg, pagecount: pg, end: true }; }
    let data = json.data || {};
    let nextCtx = data.page_context || null;
    let has_next = data.has_next_page && nextCtx;
    if (has_next) __QQ_NCTX[tid] = nextCtx; else delete __QQ_NCTX[tid];
    let cards = data.CardList || [];
    let seen = {};
    for (let m = 0; m < cards.length; m++) {
        let listCards = ((((cards[m] || {}).children_list || {}).list || {}).cards) || [];
        for (let c = 0; c < listCards.length; c++) {
            let p = (listCards[c] || {}).params || {};
            let cid = p.cid;
            if (!cid || seen[cid]) continue;
            let name = p.mz_title || p.title || p.material_video_title;
            if (!name) continue;
            seen[cid] = 1;
            d.push({
                title: name,
                img: __qqPic(p.image_url_vertical || p.pic_496x280 || p.pic496x280 || p.pic_540x304 || p.image_url || p.pic_750x422 || ''),
                url: cid,
                desc: p.episode_updated || p.material_video_subtitle || p.update_title || p.rec_normal_reason || ''
            });
        }
    }
    if (!d.length) {
        // 空页视为耗尽
        has_next = false;
        delete __QQ_NCTX[tid];
    }
    try { rule.pagecount = rule.pagecount || {}; if (!has_next) rule.pagecount[tid] = String(pg); else delete rule.pagecount[tid]; } catch (e) { }
    return { list: d, page: pg, pagecount: has_next ? 9999 : pg, end: !has_next };
};

// ---------- query 参数解析 ----------
globalThis.__qqQuery = function(qs, k) {
    if (!qs) return '';
    let parts = qs.split('&');
    for (let i = 0; i < parts.length; i++) {
        let kv = parts[i].split('=');
        if (kv[0] === k) {
            try { return decodeURIComponent(kv[1] || ''); } catch (e) { return kv[1] || ''; }
        }
    }
    return '';
};

// ---------- rule ----------
var rule = {
    title: '腾云驾雾[官]',
    host: 'https://v.qq.com',
    homeUrl: '/',
    detailUrl: 'fyid',
    url: '/channel/fyclass?listpage=fypage&all={{fl.all or -1}}&anime_status={{fl.anime_status or -1}}&attraction={{fl.attraction or -1}}&award={{fl.award or -1}}&characteristic={{fl.characteristic or -1}}&child_ip={{fl.child_ip or -1}}&exclusive={{fl.exclusive or -1}}&gender={{fl.gender or -1}}&iarea={{fl.iarea or -1}}&identity={{fl.identity or -1}}&ipay={{fl.ipay or -1}}&iregion={{fl.iregion or -1}}&item={{fl.item or -1}}&itrailer={{fl.itrailer or -1}}&itype={{fl.itype or -1}}&iyear={{fl.iyear or -1}}&language={{fl.language or -1}}&pay={{fl.pay or -1}}&prefer={{fl.prefer or -1}}&producer={{fl.producer or -1}}&recommend={{fl.recommend or -1}}&recommend_1={{fl.recommend_1 or -1}}&recommend_2={{fl.recommend_2 or -1}}&recommend_3={{fl.recommend_3 or -1}}&sort={{fl.sort or 75}}&story={{fl.story or -1}}&theater={{fl.theater or -1}}',
    filter_url: 'all={{fl.all or -1}}&anime_status={{fl.anime_status or -1}}&attraction={{fl.attraction or -1}}&award={{fl.award or -1}}&characteristic={{fl.characteristic or -1}}&child_ip={{fl.child_ip or -1}}&exclusive={{fl.exclusive or -1}}&gender={{fl.gender or -1}}&iarea={{fl.iarea or -1}}&identity={{fl.identity or -1}}&ipay={{fl.ipay or -1}}&iregion={{fl.iregion or -1}}&item={{fl.item or -1}}&itrailer={{fl.itrailer or -1}}&itype={{fl.itype or -1}}&iyear={{fl.iyear or -1}}&language={{fl.language or -1}}&pay={{fl.pay or -1}}&prefer={{fl.prefer or -1}}&producer={{fl.producer or -1}}&recommend={{fl.recommend or -1}}&recommend_1={{fl.recommend_1 or -1}}&recommend_2={{fl.recommend_2 or -1}}&recommend_3={{fl.recommend_3 or -1}}&sort={{fl.sort or 75}}&story={{fl.story or -1}}&theater={{fl.theater or -1}}',
    class_name: '4K•电视剧&4K•电影&4K•综艺&4K•动漫&4K•少儿&4K•纪录片&4K•短剧&4K•体育&4K•宠物TV&4K•中视频&4K•音乐',
    class_url: '100113&100173&100109&100119&100150&100105&110755&100103&100302&110852&100118',
    filter: {
 "100105": [
  {
   "key": "sort",
   "name": "排序",
   "value": [
    {
     "n": "最热",
     "v": "75"
    },
    {
     "n": "最新",
     "v": "74"
    },
    {
     "n": "高分好评",
     "v": "85"
    }
   ]
  },
  {
   "key": "itrailer",
   "name": "出品机构",
   "value": [
    {
     "n": "出品",
     "v": "-1"
    },
    {
     "n": "腾讯出品",
     "v": "15"
    },
    {
     "n": "央视",
     "v": "8"
    },
    {
     "n": "BBC",
     "v": "1"
    },
    {
     "n": "国家地理",
     "v": "4"
    },
    {
     "n": "探索频道",
     "v": "3174"
    },
    {
     "n": "HBO",
     "v": "3175"
    },
    {
     "n": "NHK",
     "v": "2"
    },
    {
     "n": "ITV",
     "v": "3530"
    },
    {
     "n": "历史频道",
     "v": "7"
    }
   ]
  },
  {
   "key": "itype",
   "name": "分类",
   "value": [
    {
     "n": "类型",
     "v": "-1"
    },
    {
     "n": "自然",
     "v": "4"
    },
    {
     "n": "美食",
     "v": "10"
    },
    {
     "n": "社会",
     "v": "3"
    },
    {
     "n": "人文",
     "v": "6"
    },
    {
     "n": "历史",
     "v": "1"
    },
    {
     "n": "军事",
     "v": "2"
    },
    {
     "n": "科技",
     "v": "8"
    },
    {
     "n": "财经",
     "v": "14"
    },
    {
     "n": "探险",
     "v": "15"
    },
    {
     "n": "罪案",
     "v": "7"
    },
    {
     "n": "竞技",
     "v": "12"
    },
    {
     "n": "旅游",
     "v": "11"
    }
   ]
  },
  {
   "key": "iregion",
   "name": "地区",
   "value": [
    {
     "n": "地区",
     "v": "0"
    },
    {
     "n": "国内",
     "v": "1"
    },
    {
     "n": "国外",
     "v": "2"
    }
   ]
  },
  {
   "key": "pay",
   "name": "资费",
   "value": [
    {
     "n": "资费",
     "v": "-1"
    },
    {
     "n": "免费",
     "v": "1"
    },
    {
     "n": "会员",
     "v": "2"
    },
    {
     "n": "限免",
     "v": "3"
    }
   ]
  },
  {
   "key": "iyear",
   "name": "年份",
   "value": [
    {
     "n": "年份",
     "v": "-1"
    },
    {
     "n": "2026",
     "v": "2026"
    },
    {
     "n": "2025",
     "v": "2025"
    },
    {
     "n": "2024",
     "v": "1"
    },
    {
     "n": "2023",
     "v": "2"
    },
    {
     "n": "2022",
     "v": "3"
    },
    {
     "n": "2021",
     "v": "4"
    },
    {
     "n": "2020",
     "v": "5"
    },
    {
     "n": "2019-2015",
     "v": "6"
    },
    {
     "n": "2014-2010",
     "v": "7"
    },
    {
     "n": "2009-2005",
     "v": "8"
    },
    {
     "n": "更早",
     "v": "9"
    }
   ]
  },
  {
   "key": "recommend",
   "name": "推荐",
   "value": [
    {
     "n": "为你推荐",
     "v": "-1"
    },
    {
     "n": "行业揭秘",
     "v": "poi_00004807"
    },
    {
     "n": "中国文化",
     "v": "poi_00004127"
    },
    {
     "n": "动物生存",
     "v": "poi_00004858"
    },
    {
     "n": "人物传记",
     "v": "poi_00003388"
    },
    {
     "n": "风景欣赏",
     "v": "poi_00004767"
    },
    {
     "n": "饮食文化",
     "v": "poi_00004182"
    },
    {
     "n": "地方美食",
     "v": "poi_00004868"
    },
    {
     "n": "文物",
     "v": "poi_00004328"
    },
    {
     "n": "袒露心声",
     "v": "poi_00343449"
    },
    {
     "n": "文学品读",
     "v": "poi_00004327"
    },
    {
     "n": "风土人情",
     "v": "poi_00004765"
    },
    {
     "n": "传统文化",
     "v": "poi_00004910"
    },
    {
     "n": "人文风貌",
     "v": "poi_00004462"
    },
    {
     "n": "美食制作",
     "v": "poi_00004548"
    },
    {
     "n": "口碑佳作",
     "v": "poi_00004984"
    },
    {
     "n": "冷知识",
     "v": "poi_00343602"
    },
    {
     "n": "动物科普",
     "v": "poi_00004787"
    },
    {
     "n": "科技发展",
     "v": "poi_00004648"
    },
    {
     "n": "动物行为",
     "v": "poi_00004789"
    },
    {
     "n": "历史科普",
     "v": "poi_00004561"
    },
    {
     "n": "画面精美",
     "v": "poi_00005060"
    },
    {
     "n": "动物世界",
     "v": "poi_00004857"
    },
    {
     "n": "宇宙探秘",
     "v": "poi_00004171"
    },
    {
     "n": "动物研究",
     "v": "poi_00004856"
    },
    {
     "n": "人物故事",
     "v": "poi_00003387"
    },
    {
     "n": "中国史",
     "v": "poi_00004211"
    },
    {
     "n": "未解之谜",
     "v": "poi_00004331"
    },
    {
     "n": "地域文化",
     "v": "poi_00004795"
    },
    {
     "n": "天文学",
     "v": "poi_00004351"
    },
    {
     "n": "世界史",
     "v": "poi_00004427"
    },
    {
     "n": "名人访谈",
     "v": "poi_00003505"
    },
    {
     "n": "考古发掘",
     "v": "poi_00002949"
    },
    {
     "n": "访谈节目",
     "v": "poi_00003575"
    },
    {
     "n": "战争史",
     "v": "poi_00381870"
    },
    {
     "n": "自然环境",
     "v": "poi_00004114"
    },
    {
     "n": "动物家族",
     "v": "poi_00004788"
    },
    {
     "n": "人生百态",
     "v": "poi_00004467"
    },
    {
     "n": "历史研究",
     "v": "poi_00004559"
    },
    {
     "n": "社会话题",
     "v": "poi_00003444"
    },
    {
     "n": "野外生存",
     "v": "poi_00004256"
    }
   ]
  }
 ],
 "100109": [
  {
   "key": "sort",
   "name": "排序",
   "value": [
    {
     "n": "最热",
     "v": "75"
    },
    {
     "n": "最近更新",
     "v": "23"
    },
    {
     "n": "高分好评",
     "v": "85"
    }
   ]
  },
  {
   "key": "itype",
   "name": "类型",
   "value": [
    {
     "n": "类型",
     "v": "-1"
    },
    {
     "n": "游戏",
     "v": "10"
    },
    {
     "n": "脱口秀",
     "v": "2"
    },
    {
     "n": "音乐舞台",
     "v": "11"
    },
    {
     "n": "情感",
     "v": "12"
    },
    {
     "n": "生活",
     "v": "22"
    },
    {
     "n": "职场",
     "v": "20"
    },
    {
     "n": "喜剧",
     "v": "14"
    },
    {
     "n": "美食",
     "v": "19"
    },
    {
     "n": "潮流运动",
     "v": "21"
    },
    {
     "n": "竞技",
     "v": "24"
    },
    {
     "n": "影视",
     "v": "16"
    },
    {
     "n": "电竞",
     "v": "15"
    },
    {
     "n": "推理",
     "v": "25"
    },
    {
     "n": "访谈",
     "v": "3"
    },
    {
     "n": "亲子",
     "v": "17"
    },
    {
     "n": "文化",
     "v": "26"
    },
    {
     "n": "互动",
     "v": "23"
    },
    {
     "n": "晚会",
     "v": "6"
    },
    {
     "n": "资讯",
     "v": "7"
    }
   ]
  },
  {
   "key": "ipay",
   "name": "资费",
   "value": [
    {
     "n": "资费",
     "v": "-1"
    },
    {
     "n": "免费",
     "v": "1"
    },
    {
     "n": "会员",
     "v": "6"
    }
   ]
  },
  {
   "key": "exclusive",
   "name": "自制/独播",
   "value": [
    {
     "n": "出品",
     "v": "-1"
    },
    {
     "n": "腾讯自制",
     "v": "1"
    },
    {
     "n": "独播",
     "v": "2"
    }
   ]
  },
  {
   "key": "iarea",
   "name": "地区",
   "value": [
    {
     "n": "地区",
     "v": "-1"
    },
    {
     "n": "国内",
     "v": "1"
    },
    {
     "n": "海外",
     "v": "2"
    }
   ]
  },
  {
   "key": "iyear",
   "name": "年份",
   "value": [
    {
     "n": "年份",
     "v": "-1"
    },
    {
     "n": "2026",
     "v": "2026"
    },
    {
     "n": "2025",
     "v": "2025"
    },
    {
     "n": "2024",
     "v": "2024"
    },
    {
     "n": "2023",
     "v": "2023"
    },
    {
     "n": "2022",
     "v": "2022"
    },
    {
     "n": "2021",
     "v": "2021"
    },
    {
     "n": "2020",
     "v": "50"
    },
    {
     "n": "2019",
     "v": "7"
    },
    {
     "n": "2018",
     "v": "1"
    },
    {
     "n": "2017",
     "v": "2"
    },
    {
     "n": "2016",
     "v": "3"
    },
    {
     "n": "2015",
     "v": "4"
    },
    {
     "n": "2014",
     "v": "5"
    },
    {
     "n": "2013",
     "v": "6"
    },
    {
     "n": "2012",
     "v": "2012"
    },
    {
     "n": "2011",
     "v": "2011"
    },
    {
     "n": "2010",
     "v": "2010"
    },
    {
     "n": "更早",
     "v": "99"
    }
   ]
  },
  {
   "key": "recommend_3",
   "name": "明星推荐",
   "value": [
    {
     "n": "明星",
     "v": "-1"
    },
    {
     "n": "黄渤",
     "v": "poi_00066936"
    },
    {
     "n": "金靖",
     "v": "poi_00284425"
    },
    {
     "n": "周震南",
     "v": "poi_00240344"
    },
    {
     "n": "鹿晗",
     "v": "poi_00240432"
    },
    {
     "n": "李诞",
     "v": "poi_00240354"
    },
    {
     "n": "邓超",
     "v": "poi_00098551"
    },
    {
     "n": "李晨",
     "v": "poi_00053566"
    },
    {
     "n": "刘宇宁",
     "v": "poi_00240161"
    },
    {
     "n": "大张伟",
     "v": "poi_00283791"
    },
    {
     "n": "贾玲",
     "v": "poi_00283684"
    },
    {
     "n": "杨超越",
     "v": "poi_00262429"
    },
    {
     "n": "汪苏泷",
     "v": "poi_00218332"
    },
    {
     "n": "关晓彤",
     "v": "poi_00114918"
    },
    {
     "n": "宋小宝",
     "v": "poi_00262456"
    },
    {
     "n": "周深",
     "v": "poi_00262812"
    },
    {
     "n": "孟子义",
     "v": "poi_00066942"
    },
    {
     "n": "沙溢",
     "v": "poi_00217999"
    },
    {
     "n": "陈赫",
     "v": "poi_00240431"
    },
    {
     "n": "胡夏",
     "v": "poi_00283886"
    },
    {
     "n": "郑恺",
     "v": "poi_00283687"
    },
    {
     "n": "徐志胜",
     "v": "poi_00325852"
    },
    {
     "n": "杨迪",
     "v": "poi_00066715"
    },
    {
     "n": "范丞丞",
     "v": "poi_00304895"
    },
    {
     "n": "魏大勋",
     "v": "poi_00082371"
    },
    {
     "n": "张杰",
     "v": "poi_00304944"
    },
    {
     "n": "张远",
     "v": "poi_00262491"
    },
    {
     "n": "希林娜依·高",
     "v": "poi_00283400"
    },
    {
     "n": "毛不易",
     "v": "poi_00217967"
    },
    {
     "n": "王祖蓝",
     "v": "poi_00240333"
    },
    {
     "n": "李雪琴",
     "v": "poi_00262797"
    },
    {
     "n": "岳云鹏",
     "v": "poi_00283787"
    },
    {
     "n": "柳岩",
     "v": "poi_00218377"
    },
    {
     "n": "张大大",
     "v": "poi_00283944"
    },
    {
     "n": "杨幂",
     "v": "poi_00082402"
    },
    {
     "n": "沈腾",
     "v": "poi_00218057"
    },
    {
     "n": "刘宇",
     "v": "poi_00207343"
    },
    {
     "n": "蔡明",
     "v": "poi_00304848"
    },
    {
     "n": "李宇春",
     "v": "poi_00240221"
    },
    {
     "n": "杜海涛",
     "v": "poi_00283905"
    }
   ]
  }
 ],
 "100113": [
  {
   "key": "sort",
   "name": "排序",
   "value": [
    {
     "n": "最热",
     "v": "75"
    },
    {
     "n": "最新上架",
     "v": "79"
    },
    {
     "n": "高分好评",
     "v": "85"
    }
   ]
  },
  {
   "key": "itype",
   "name": "类型",
   "value": [
    {
     "n": "类型",
     "v": "-1"
    },
    {
     "n": "爱情",
     "v": "1"
    },
    {
     "n": "都市",
     "v": "2"
    },
    {
     "n": "青春",
     "v": "3"
    },
    {
     "n": "奇幻",
     "v": "4"
    },
    {
     "n": "武侠",
     "v": "5"
    },
    {
     "n": "古装",
     "v": "6"
    },
    {
     "n": "科幻",
     "v": "7"
    },
    {
     "n": "猎奇",
     "v": "8"
    },
    {
     "n": "竞技",
     "v": "9"
    },
    {
     "n": "传奇",
     "v": "10"
    },
    {
     "n": "逆袭",
     "v": "19"
    },
    {
     "n": "军旅",
     "v": "11"
    },
    {
     "n": "家庭",
     "v": "12"
    },
    {
     "n": "喜剧",
     "v": "13"
    },
    {
     "n": "悬疑",
     "v": "14"
    },
    {
     "n": "权谋",
     "v": "15"
    },
    {
     "n": "革命",
     "v": "16"
    },
    {
     "n": "现实",
     "v": "17"
    },
    {
     "n": "刑侦",
     "v": "18"
    },
    {
     "n": "民国",
     "v": "20"
    },
    {
     "n": "IP改编",
     "v": "21"
    }
   ]
  },
  {
   "key": "ipay",
   "name": "资费",
   "value": [
    {
     "n": "资费",
     "v": "-1"
    },
    {
     "n": "免费",
     "v": "1"
    },
    {
     "n": "限免",
     "v": "2"
    },
    {
     "n": "会员",
     "v": "3"
    }
   ]
  },
  {
   "key": "iarea",
   "name": "地区",
   "value": [
    {
     "n": "地区",
     "v": "-1"
    },
    {
     "n": "内地",
     "v": "0"
    },
    {
     "n": "中国香港",
     "v": "14"
    },
    {
     "n": "中国台湾",
     "v": "4"
    },
    {
     "n": "美国",
     "v": "8"
    },
    {
     "n": "泰国",
     "v": "9"
    },
    {
     "n": "英国",
     "v": "1"
    },
    {
     "n": "韩国",
     "v": "5"
    },
    {
     "n": "日本",
     "v": "10"
    },
    {
     "n": "其他",
     "v": "9999"
    }
   ]
  },
  {
   "key": "iyear",
   "name": "年份",
   "value": [
    {
     "n": "年份",
     "v": "-1"
    },
    {
     "n": "即将上线",
     "v": "1"
    },
    {
     "n": "2026",
     "v": "2026"
    },
    {
     "n": "2025",
     "v": "2025"
    },
    {
     "n": "2024",
     "v": "2"
    },
    {
     "n": "2023",
     "v": "3"
    },
    {
     "n": "2022",
     "v": "4"
    },
    {
     "n": "2021",
     "v": "5"
    },
    {
     "n": "2020-2016",
     "v": "6"
    },
    {
     "n": "2015-2011",
     "v": "7"
    },
    {
     "n": "2010-2000",
     "v": "8"
    },
    {
     "n": "更早",
     "v": "9"
    }
   ]
  },
  {
   "key": "theater",
   "name": "剧场",
   "value": [
    {
     "n": "剧场",
     "v": "-1"
    },
    {
     "n": "X剧场",
     "v": "1"
    },
    {
     "n": "板凳单元",
     "v": "2"
    },
    {
     "n": "萤火单元",
     "v": "3"
    },
    {
     "n": "十分剧场",
     "v": "4"
    }
   ]
  },
  {
   "key": "award",
   "name": "获奖",
   "value": [
    {
     "n": "奖项",
     "v": "-1"
    },
    {
     "n": "白玉兰奖",
     "v": "1"
    },
    {
     "n": "飞天奖",
     "v": "2"
    },
    {
     "n": "金鹰奖",
     "v": "3"
    }
   ]
  },
  {
   "key": "recommend",
   "name": "推荐",
   "value": [
    {
     "n": "全部",
     "v": "-1"
    },
    {
     "n": "东方玄幻",
     "v": "poi_00003596"
    },
    {
     "n": "亲情",
     "v": "poi_00004482,poi_00004198,poi_00004602"
    },
    {
     "n": "反转",
     "v": "poi_00004844"
    },
    {
     "n": "奇幻爱情",
     "v": "poi_00003396"
    },
    {
     "n": "宅门风云",
     "v": "poi_00003292"
    },
    {
     "n": "乡村题材",
     "v": "poi_00003410"
    },
    {
     "n": "都市奇幻",
     "v": "poi_00003588"
    },
    {
     "n": "战争传奇",
     "v": "poi_00003493"
    },
    {
     "n": "重来人生",
     "v": "poi_00004120"
    },
    {
     "n": "婚姻生活",
     "v": "poi_00003610"
    },
    {
     "n": "超能力",
     "v": "poi_00004921"
    },
    {
     "n": "乡村生活",
     "v": "poi_00004312"
    },
    {
     "n": "逆袭",
     "v": "poi_00004496"
    },
    {
     "n": "末世生存",
     "v": "poi_00004529"
    },
    {
     "n": "乡村爱情",
     "v": "poi_00004313"
    },
    {
     "n": "甜虐爱情",
     "v": "poi_00003431"
    },
    {
     "n": "女性题材",
     "v": "poi_00004517"
    },
    {
     "n": "家长里短",
     "v": "poi_00003540"
    },
    {
     "n": "轻喜剧",
     "v": "poi_00003455"
    },
    {
     "n": "都市爱情",
     "v": "poi_00003641"
    },
    {
     "n": "古装爱情",
     "v": "poi_00003563"
    },
    {
     "n": "探寻真相",
     "v": "poi_00004416"
    },
    {
     "n": "商界风云",
     "v": "poi_00004381"
    },
    {
     "n": "系统流",
     "v": "poi_00004278"
    },
    {
     "n": "创业",
     "v": "poi_00004882"
    },
    {
     "n": "身份顶替",
     "v": "poi_00004375"
    },
    {
     "n": "侦查追踪",
     "v": "poi_00004228"
    },
    {
     "n": "契约恋爱",
     "v": "poi_00004507"
    },
    {
     "n": "末日题材",
     "v": "poi_00003472"
    },
    {
     "n": "跨物种对决",
     "v": "poi_00004568"
    },
    {
     "n": "仙侠",
     "v": "poi_00003348"
    },
    {
     "n": "职场剧",
     "v": "poi_00003312"
    },
    {
     "n": "偶像爱情",
     "v": "poi_00003363"
    },
    {
     "n": "闪婚",
     "v": "poi_00004451"
    },
    {
     "n": "都市生活",
     "v": "poi_00003639"
    },
    {
     "n": "失忆",
     "v": "poi_00004435"
    },
    {
     "n": "美食题材",
     "v": "poi_00003510"
    }
   ]
  }
 ],
 "100119": [
  {
   "key": "sort",
   "name": "排序",
   "value": [
    {
     "n": "最热",
     "v": "75"
    },
    {
     "n": "最近更新",
     "v": "23"
    },
    {
     "n": "高分好评",
     "v": "85"
    }
   ]
  },
  {
   "key": "iarea",
   "name": "地区",
   "value": [
    {
     "n": "地区",
     "v": "-1"
    },
    {
     "n": "内地",
     "v": "1"
    },
    {
     "n": "日本",
     "v": "2"
    },
    {
     "n": "欧美",
     "v": "3"
    },
    {
     "n": "其他",
     "v": "4"
    }
   ]
  },
  {
   "key": "ipay",
   "name": "免费/VIP",
   "value": [
    {
     "n": "资费",
     "v": "-1"
    },
    {
     "n": "免费",
     "v": "867"
    },
    {
     "n": "会员",
     "v": "6"
    }
   ]
  },
  {
   "key": "itype",
   "name": "类型",
   "value": [
    {
     "n": "类型",
     "v": "-1"
    },
    {
     "n": "玄幻",
     "v": "9"
    },
    {
     "n": "科幻",
     "v": "4"
    },
    {
     "n": "奇幻",
     "v": "21"
    },
    {
     "n": "武侠",
     "v": "13"
    },
    {
     "n": "仙侠",
     "v": "23"
    },
    {
     "n": "都市",
     "v": "24"
    },
    {
     "n": "恋爱",
     "v": "7"
    },
    {
     "n": "搞笑",
     "v": "1"
    },
    {
     "n": "冒险",
     "v": "2"
    },
    {
     "n": "悬疑",
     "v": "17"
    },
    {
     "n": "竞技",
     "v": "20"
    },
    {
     "n": "日常",
     "v": "15"
    },
    {
     "n": "真人",
     "v": "18"
    },
    {
     "n": "治愈",
     "v": "25"
    },
    {
     "n": "游戏",
     "v": "26"
    },
    {
     "n": "异能",
     "v": "27"
    },
    {
     "n": "历史",
     "v": "19"
    },
    {
     "n": "古风",
     "v": "28"
    },
    {
     "n": "智斗",
     "v": "29"
    },
    {
     "n": "恐怖",
     "v": "30"
    },
    {
     "n": "美食",
     "v": "31"
    },
    {
     "n": "音乐",
     "v": "32"
    },
    {
     "n": "其他",
     "v": "12"
    }
   ]
  },
  {
   "key": "iyear",
   "name": "年份",
   "value": [
    {
     "n": "年份",
     "v": "-1"
    },
    {
     "n": "2026",
     "v": "2026"
    },
    {
     "n": "2025",
     "v": "2025"
    },
    {
     "n": "2024",
     "v": "2024"
    },
    {
     "n": "2023",
     "v": "2023"
    },
    {
     "n": "2022",
     "v": "2022"
    },
    {
     "n": "2021",
     "v": "2021"
    },
    {
     "n": "2020",
     "v": "50"
    },
    {
     "n": "2019",
     "v": "11"
    },
    {
     "n": "2018",
     "v": "2018"
    },
    {
     "n": "2017",
     "v": "2017"
    },
    {
     "n": "2016",
     "v": "1"
    },
    {
     "n": "2015",
     "v": "2"
    },
    {
     "n": "2014",
     "v": "3"
    },
    {
     "n": "2013",
     "v": "4"
    },
    {
     "n": "2012",
     "v": "5"
    },
    {
     "n": "2011",
     "v": "6"
    },
    {
     "n": "00年代",
     "v": "7"
    },
    {
     "n": "90年代",
     "v": "8"
    },
    {
     "n": "80年代",
     "v": "9"
    },
    {
     "n": "更早",
     "v": "10"
    }
   ]
  },
  {
   "key": "anime_status",
   "name": "连载/完结",
   "value": [
    {
     "n": "状态",
     "v": "-1"
    },
    {
     "n": "即将上线",
     "v": "46"
    },
    {
     "n": "更新中",
     "v": "44"
    },
    {
     "n": "已完结",
     "v": "45"
    }
   ]
  },
  {
   "key": "item",
   "name": "3D/2D",
   "value": [
    {
     "n": "画风",
     "v": "1"
    },
    {
     "n": "3D动画",
     "v": "2"
    },
    {
     "n": "2D动画",
     "v": "3"
    },
    {
     "n": "特摄",
     "v": "4"
    },
    {
     "n": "其他",
     "v": "5"
    }
   ]
  }
 ],
 "100150": [
  {
   "key": "sort",
   "name": "排序",
   "value": [
    {
     "n": "最热",
     "v": "75"
    },
    {
     "n": "最新",
     "v": "76"
    }
   ]
  },
  {
   "key": "iyear",
   "name": "年龄",
   "value": [
    {
     "n": "年龄",
     "v": "-1"
    },
    {
     "n": "0-3岁",
     "v": "1"
    },
    {
     "n": "4-6岁",
     "v": "2"
    },
    {
     "n": "7-9岁",
     "v": "3"
    },
    {
     "n": "10岁以上",
     "v": "4"
    },
    {
     "n": "全年龄",
     "v": "7"
    }
   ]
  },
  {
   "key": "all",
   "name": "全部",
   "value": [
    {
     "n": "全部",
     "v": "-1"
    },
    {
     "n": "叫早·哄睡",
     "v": "1"
    },
    {
     "n": "入园",
     "v": "9"
    },
    {
     "n": "幼小衔接",
     "v": "18"
    },
    {
     "n": "出行工具",
     "v": "16"
    },
    {
     "n": "恐龙",
     "v": "6"
    },
    {
     "n": "玩具节目",
     "v": "10"
    },
    {
     "n": "安全",
     "v": "12"
    },
    {
     "n": "行为习惯",
     "v": "14"
    },
    {
     "n": "情商教育",
     "v": "17"
    },
    {
     "n": "儿歌·童谣",
     "v": "2"
    },
    {
     "n": "绘本·故事",
     "v": "3"
    },
    {
     "n": "颜色",
     "v": "4"
    },
    {
     "n": "汽车",
     "v": "5"
    },
    {
     "n": "百科",
     "v": "13"
    },
    {
     "n": "早教",
     "v": "7"
    },
    {
     "n": "德智体",
     "v": "19"
    },
    {
     "n": "动画",
     "v": "20"
    },
    {
     "n": "真人剧",
     "v": "21"
    },
    {
     "n": "童年记忆",
     "v": "22"
    },
    {
     "n": "科普",
     "v": "23"
    },
    {
     "n": "英语",
     "v": "15"
    },
    {
     "n": "创意玩耍",
     "v": "8"
    },
    {
     "n": "国学",
     "v": "11"
    },
    {
     "n": "搞笑",
     "v": "25"
    },
    {
     "n": "优质佳作",
     "v": "26"
    },
    {
     "n": "学科内容",
     "v": "24"
    }
   ]
  },
  {
   "key": "ipay",
   "name": "免费/VIP",
   "value": [
    {
     "n": "资费",
     "v": "-1"
    },
    {
     "n": "免费",
     "v": "1"
    },
    {
     "n": "会员",
     "v": "2"
    }
   ]
  },
  {
   "key": "itype",
   "name": "类型",
   "value": [
    {
     "n": "类型",
     "v": "-1"
    },
    {
     "n": "磨耳朵",
     "v": "22"
    },
    {
     "n": "涨知识",
     "v": "23"
    },
    {
     "n": "冒险",
     "v": "10"
    },
    {
     "n": "儿歌",
     "v": "1"
    },
    {
     "n": "交通工具",
     "v": "11"
    },
    {
     "n": "益智早教",
     "v": "2"
    },
    {
     "n": "玩具",
     "v": "4"
    },
    {
     "n": "魔幻·科幻",
     "v": "12"
    },
    {
     "n": "动物",
     "v": "13"
    },
    {
     "n": "真人·特摄",
     "v": "14"
    },
    {
     "n": "家长甄选",
     "v": "17"
    },
    {
     "n": "动画电影",
     "v": "20"
    }
   ]
  },
  {
   "key": "gender",
   "name": "性别",
   "value": [
    {
     "n": "性别",
     "v": "-1"
    },
    {
     "n": "女孩",
     "v": "1"
    },
    {
     "n": "男孩",
     "v": "2"
    }
   ]
  },
  {
   "key": "language",
   "name": "语言",
   "value": [
    {
     "n": "语言",
     "v": "-1"
    },
    {
     "n": "普通话版",
     "v": "3"
    },
    {
     "n": "英文版",
     "v": "1"
    }
   ]
  },
  {
   "key": "child_ip",
   "name": "动画明星",
   "value": [
    {
     "n": "动画明星",
     "v": "-1"
    },
    {
     "n": "小猪佩奇",
     "v": "1"
    },
    {
     "n": "汪汪队",
     "v": "2"
    },
    {
     "n": "猪猪侠",
     "v": "3"
    },
    {
     "n": "喜羊羊",
     "v": "4"
    },
    {
     "n": "乐迪",
     "v": "5"
    },
    {
     "n": "米小圈",
     "v": "6"
    },
    {
     "n": "米奇",
     "v": "14"
    },
    {
     "n": "舒克贝塔",
     "v": "7"
    },
    {
     "n": "猫和老鼠",
     "v": "8"
    },
    {
     "n": "海绵宝宝",
     "v": "9"
    },
    {
     "n": "芭比",
     "v": "10"
    },
    {
     "n": "叶罗丽",
     "v": "11"
    },
    {
     "n": "开心超人",
     "v": "12"
    },
    {
     "n": "小马宝莉",
     "v": "13"
    }
   ]
  }
 ],
 "100173": [
  {
   "key": "sort",
   "name": "排序",
   "value": [
    {
     "n": "最热",
     "v": "75"
    },
    {
     "n": "最新",
     "v": "83"
    },
    {
     "n": "高分好评",
     "v": "81"
    }
   ]
  },
  {
   "key": "itype",
   "name": "类型",
   "value": [
    {
     "n": "类型",
     "v": "-1"
    },
    {
     "n": "动作",
     "v": "4"
    },
    {
     "n": "喜剧",
     "v": "3"
    },
    {
     "n": "爱情",
     "v": "5"
    },
    {
     "n": "科幻",
     "v": "12"
    },
    {
     "n": "犯罪",
     "v": "6"
    },
    {
     "n": "冒险",
     "v": "7"
    },
    {
     "n": "恐怖",
     "v": "11"
    },
    {
     "n": "动画",
     "v": "15"
    },
    {
     "n": "战争",
     "v": "8"
    },
    {
     "n": "悬疑",
     "v": "10"
    },
    {
     "n": "灾难",
     "v": "25"
    },
    {
     "n": "青春",
     "v": "26"
    }
   ]
  },
  {
   "key": "ipay",
   "name": "免费/VIP",
   "value": [
    {
     "n": "资费",
     "v": "-1"
    },
    {
     "n": "免费",
     "v": "1"
    },
    {
     "n": "会员",
     "v": "8"
    },
    {
     "n": "付费",
     "v": "4"
    }
   ]
  },
  {
   "key": "iarea",
   "name": "地区",
   "value": [
    {
     "n": "地区",
     "v": "-1"
    },
    {
     "n": "内地",
     "v": "100024"
    },
    {
     "n": "中国香港",
     "v": "100025"
    },
    {
     "n": "中国台湾",
     "v": "100026"
    },
    {
     "n": "美国",
     "v": "100029"
    },
    {
     "n": "日本",
     "v": "100027"
    },
    {
     "n": "韩国",
     "v": "100028"
    },
    {
     "n": "泰国",
     "v": "100031"
    },
    {
     "n": "印度",
     "v": "100030"
    },
    {
     "n": "英国",
     "v": "15"
    },
    {
     "n": "法国",
     "v": "16"
    },
    {
     "n": "德国",
     "v": "17"
    },
    {
     "n": "加拿大",
     "v": "18"
    },
    {
     "n": "西班牙",
     "v": "19"
    },
    {
     "n": "意大利",
     "v": "20"
    },
    {
     "n": "澳大利亚",
     "v": "21"
    },
    {
     "n": "其他",
     "v": "100033"
    }
   ]
  },
  {
   "key": "iyear",
   "name": "年份",
   "value": [
    {
     "n": "年份",
     "v": "-1"
    },
    {
     "n": "即将上线",
     "v": "999"
    },
    {
     "n": "2026",
     "v": "2026"
    },
    {
     "n": "2025",
     "v": "2025"
    },
    {
     "n": "2024",
     "v": "2024"
    },
    {
     "n": "2023",
     "v": "2023"
    },
    {
     "n": "2022",
     "v": "2022"
    },
    {
     "n": "2021",
     "v": "2021"
    },
    {
     "n": "2020",
     "v": "2020"
    },
    {
     "n": "2019",
     "v": "20"
    },
    {
     "n": "2018",
     "v": "2018"
    },
    {
     "n": "2017",
     "v": "1"
    },
    {
     "n": "2016",
     "v": "2"
    },
    {
     "n": "2015",
     "v": "3"
    },
    {
     "n": "2014",
     "v": "4"
    },
    {
     "n": "2013-2011",
     "v": "5"
    },
    {
     "n": "2010-2006",
     "v": "6"
    },
    {
     "n": "2005-2000",
     "v": "7"
    },
    {
     "n": "90年代",
     "v": "8"
    },
    {
     "n": "80年代",
     "v": "9"
    },
    {
     "n": "其他",
     "v": "10"
    }
   ]
  },
  {
   "key": "recommend_2",
   "name": "影人推荐",
   "value": [
    {
     "n": "影人",
     "v": "-1"
    },
    {
     "n": "张学友",
     "v": "poi_00262813"
    },
    {
     "n": "邓超",
     "v": "poi_00098551"
    },
    {
     "n": "张曼玉",
     "v": "poi_00098903"
    },
    {
     "n": "方中信",
     "v": "poi_00066978"
    },
    {
     "n": "梁朝伟",
     "v": "poi_00054039"
    },
    {
     "n": "吴彦祖",
     "v": "poi_00082511"
    },
    {
     "n": "沈腾",
     "v": "poi_00218057"
    },
    {
     "n": "舒淇",
     "v": "poi_00066697"
    },
    {
     "n": "周冬雨",
     "v": "poi_00066713"
    },
    {
     "n": "周润发",
     "v": "poi_00066710"
    },
    {
     "n": "陈小春",
     "v": "poi_00053579"
    },
    {
     "n": "吴孟达",
     "v": "poi_00082366"
    },
    {
     "n": "吴京",
     "v": "poi_00304777"
    },
    {
     "n": "刘青云",
     "v": "poi_00114655"
    },
    {
     "n": "甄子丹",
     "v": "poi_00066646"
    },
    {
     "n": "张家辉",
     "v": "poi_00066654"
    },
    {
     "n": "成龙",
     "v": "poi_00098553"
    },
    {
     "n": "林家栋",
     "v": "poi_00088628"
    },
    {
     "n": "刘德华",
     "v": "poi_00114921"
    },
    {
     "n": "郑则仕",
     "v": "poi_00262056"
    },
    {
     "n": "马特·达蒙",
     "v": "poi_00099113"
    },
    {
     "n": "古天乐",
     "v": "poi_00053652"
    },
    {
     "n": "吴镇宇",
     "v": "poi_00114400"
    },
    {
     "n": "洪金宝",
     "v": "poi_00114866"
    },
    {
     "n": "贾冰",
     "v": "poi_00304923"
    },
    {
     "n": "王晶",
     "v": "poi_00300945"
    },
    {
     "n": "周星驰",
     "v": "poi_00098650"
    },
    {
     "n": "吴君如",
     "v": "poi_00053651"
    },
    {
     "n": "葛优",
     "v": "poi_00115025"
    },
    {
     "n": "梁家辉",
     "v": "poi_00099216"
    },
    {
     "n": "任达华",
     "v": "poi_00114686"
    },
    {
     "n": "黄渤",
     "v": "poi_00066936"
    },
    {
     "n": "郭富城",
     "v": "poi_00053945"
    },
    {
     "n": "马丽",
     "v": "poi_00240297"
    },
    {
     "n": "王宝强",
     "v": "poi_00082363"
    },
    {
     "n": "樊少皇",
     "v": "poi_00098511"
    },
    {
     "n": "李连杰",
     "v": "poi_00066707"
    },
    {
     "n": "惠英红",
     "v": "poi_00066580"
    },
    {
     "n": "王迅",
     "v": "poi_00262452"
    },
    {
     "n": "黄晓明",
     "v": "poi_00218065"
    }
   ]
  },
  {
   "key": "producer",
   "name": "出品方",
   "value": [
    {
     "n": "出品",
     "v": "-1"
    },
    {
     "n": "腾讯出品",
     "v": "1"
    },
    {
     "n": "索尼",
     "v": "2"
    },
    {
     "n": "派拉蒙",
     "v": "3"
    },
    {
     "n": "迪士尼",
     "v": "4"
    },
    {
     "n": "环球",
     "v": "5"
    },
    {
     "n": "华谊",
     "v": "6"
    },
    {
     "n": "华纳",
     "v": "7"
    },
    {
     "n": "光线",
     "v": "8"
    },
    {
     "n": "BBC",
     "v": "10"
    },
    {
     "n": "20世纪影业",
     "v": "11"
    },
    {
     "n": "开心麻花",
     "v": "12"
    }
   ]
  },
  {
   "key": "recommend_1",
   "name": "细分类型",
   "value": [
    {
     "n": "全部",
     "v": "-1"
    },
    {
     "n": "东方玄幻",
     "v": "poi_00003596"
    },
    {
     "n": "武侠江湖",
     "v": "poi_00004285,poi_00003355"
    },
    {
     "n": "奇幻爱情",
     "v": "poi_00003396"
    },
    {
     "n": "视效炸裂",
     "v": "poi_00005034"
    },
    {
     "n": "真实事件改编",
     "v": "poi_00003317"
    },
    {
     "n": "甜虐爱情",
     "v": "poi_00003464"
    },
    {
     "n": "中国台湾",
     "v": "poi_00309106"
    },
    {
     "n": "超能力",
     "v": "poi_00004921"
    },
    {
     "n": "爱情喜剧",
     "v": "poi_00003660"
    },
    {
     "n": "高能推理",
     "v": "poi_00003627"
    },
    {
     "n": "口碑佳作",
     "v": "poi_00004984,poi_00005054,poi_00004993"
    },
    {
     "n": "动画电影",
     "v": "poi_00003595"
    },
    {
     "n": "黑色喜剧",
     "v": "poi_00004731"
    },
    {
     "n": "科幻冒险",
     "v": "poi_00003524"
    },
    {
     "n": "友情",
     "v": "poi_00004242"
    },
    {
     "n": "科幻动作",
     "v": "poi_00003525"
    },
    {
     "n": "正邪对抗",
     "v": "poi_00004141"
    },
    {
     "n": "合家欢",
     "v": "poi_00003555"
    },
    {
     "n": "文艺片",
     "v": "poi_00003418"
    },
    {
     "n": "奇幻冒险",
     "v": "poi_00003395"
    },
    {
     "n": "奇幻喜剧",
     "v": "poi_00003458"
    },
    {
     "n": "亲情",
     "v": "poi_00004482"
    },
    {
     "n": "日本电影",
     "v": "poi_00309103"
    },
    {
     "n": "中国香港",
     "v": "poi_00309009"
    },
    {
     "n": "青春片",
     "v": "poi_00003457"
    },
    {
     "n": "动作喜剧",
     "v": "poi_00003642"
    }
   ]
  },
  {
   "key": "characteristic",
   "name": "院线/网络",
   "value": [
    {
     "n": "其他",
     "v": "-1"
    },
    {
     "n": "院线电影",
     "v": "1"
    },
    {
     "n": "网络电影",
     "v": "2"
    },
    {
     "n": "独播",
     "v": "5"
    },
    {
     "n": "原声",
     "v": "8"
    },
    {
     "n": "粤语",
     "v": "9"
    },
    {
     "n": "获奖佳片",
     "v": "6"
    }
   ]
  }
 ],
 "110755": [
  {
   "key": "sort",
   "name": "排序",
   "value": [
    {
     "n": "最热",
     "v": "75"
    },
    {
     "n": "最新上架",
     "v": "76"
    },
    {
     "n": "限免中",
     "v": "90"
    }
   ]
  },
  {
   "key": "prefer",
   "name": "偏好",
   "value": [
    {
     "n": "偏好",
     "v": "-1"
    },
    {
     "n": "男频",
     "v": "2"
    },
    {
     "n": "女频",
     "v": "1"
    }
   ]
  },
  {
   "key": "story",
   "name": "故事背景",
   "value": [
    {
     "n": "故事背景",
     "v": "-1"
    },
    {
     "n": "古装爱情",
     "v": "1"
    },
    {
     "n": "都市爱情",
     "v": "2"
    },
    {
     "n": "都市奇幻",
     "v": "3"
    },
    {
     "n": "古装权谋",
     "v": "5"
    },
    {
     "n": "年代",
     "v": "6"
    },
    {
     "n": "青春",
     "v": "8"
    },
    {
     "n": "职场",
     "v": "10"
    },
    {
     "n": "民国",
     "v": "11"
    },
    {
     "n": "末日",
     "v": "12"
    },
    {
     "n": "乡村",
     "v": "15"
    },
    {
     "n": "悬疑推理",
     "v": "18"
    },
    {
     "n": "玄幻",
     "v": "19"
    },
    {
     "n": "喜剧",
     "v": "21"
    }
   ]
  },
  {
   "key": "identity",
   "name": "身份人设",
   "value": [
    {
     "n": "身份人设",
     "v": "-1"
    },
    {
     "n": "总裁",
     "v": "1"
    },
    {
     "n": "大女主",
     "v": "2"
    },
    {
     "n": "战神",
     "v": "3"
    },
    {
     "n": "萌娃",
     "v": "4"
    },
    {
     "n": "神医",
     "v": "5"
    },
    {
     "n": "落难千金",
     "v": "6"
    },
    {
     "n": "赘婿",
     "v": "7"
    },
    {
     "n": "神豪",
     "v": "8"
    },
    {
     "n": "大男主",
     "v": "9"
    },
    {
     "n": "女帝",
     "v": "10"
    },
    {
     "n": "皇后王妃",
     "v": "11"
    },
    {
     "n": "青梅竹马",
     "v": "13"
    },
    {
     "n": "欢喜冤家",
     "v": "16"
    },
    {
     "n": "大叔",
     "v": "24"
    },
    {
     "n": "小人物",
     "v": "28"
    },
    {
     "n": "团宠",
     "v": "29"
    }
   ]
  },
  {
   "key": "attraction",
   "name": "主要看点",
   "value": [
    {
     "n": "主要看点",
     "v": "-1"
    },
    {
     "n": "穿越",
     "v": "3"
    },
    {
     "n": "重生",
     "v": "4"
    },
    {
     "n": "逆袭",
     "v": "5"
    },
    {
     "n": "家庭伦理",
     "v": "6"
    },
    {
     "n": "虐心",
     "v": "7"
    },
    {
     "n": "曲折爱情",
     "v": "8"
    },
    {
     "n": "破镜重圆",
     "v": "9"
    },
    {
     "n": "马甲",
     "v": "10"
    },
    {
     "n": "异能",
     "v": "11"
    },
    {
     "n": "甜宠爱情",
     "v": "12"
    },
    {
     "n": "奇幻爱情",
     "v": "13"
    },
    {
     "n": "闪婚",
     "v": "15"
    },
    {
     "n": "系统流",
     "v": "16"
    },
    {
     "n": "传承觉醒",
     "v": "19"
    },
    {
     "n": "亲情",
     "v": "20"
    },
    {
     "n": "宅门风云",
     "v": "21"
    },
    {
     "n": "家族恩怨",
     "v": "22"
    },
    {
     "n": "身份之谜",
     "v": "23"
    },
    {
     "n": "追妻",
     "v": "25"
    },
    {
     "n": "虐渣复仇",
     "v": "29"
    },
    {
     "n": "权力争夺",
     "v": "47"
    },
    {
     "n": "恐怖",
     "v": "49"
    },
    {
     "n": "娱乐圈",
     "v": "88"
    },
    {
     "n": "脑洞",
     "v": "89"
    }
   ]
  }
 ]
},
    searchable: 1,
    quickSearch: 1,
    searchUrl: '**',
    filterable: 1,
    multi: 1,
    play_parse: true,
    timeout: 8000,

    推荐: $js.toString(() => {
        let d = [];
        let r = __qqCategory('100113', 1, 'sort=75');
        d = (r.list || []).slice(0, 24);
        if (!d.length) {
            r = __qqCategory('100119', 1, 'sort=83');
            d = (r.list || []).slice(0, 24);
        }
        setResult(d);
    }),

    一级: $js.toString(() => {
        let d = [];
        let s = String(input || '');
        let tid = '';
        if (typeof MY_CATE !== 'undefined' && MY_CATE) tid = String(MY_CATE);
        if (!tid) {
            let after = s.split('/channel/')[1] || '';
            if (after) tid = after.split('?')[0].split('/')[0];
        }
        let pg = 1;
        if (typeof MY_PAGE !== 'undefined' && MY_PAGE) pg = parseInt(MY_PAGE, 10);
        if (!pg || pg < 1) {
            let qs0 = s.split('?')[1] || '';
            pg = parseInt(__qqQuery(qs0, 'listpage') || '1', 10);
        }
        if (!pg || pg < 1) pg = 1;
        if (tid) {
            let qs = s.split('?')[1] || '';
            let pairs = [];
            for (let i = 0; i < __QQ_KEYS.length; i++) {
                let k = __QQ_KEYS[i];
                let v = __qqQuery(qs, k);
                if (v && v !== '') pairs.push(k + '=' + v);
            }
            let flStr = pairs.join('&');
            if (!flStr) flStr = 'sort=75';
            let r;
            if (__QQ_NEW_IDS.indexOf(tid) > -1) r = __qqNewCategory(tid, pg);
            else r = __qqCategory(tid, pg, flStr);
            let list = r.list || [];
            for (let i = 0; i < list.length; i++) {
                d.push({ url: list[i].url, title: list[i].title, img: list[i].img, desc: list[i].desc });
            }
        }
        setResult(d);
    }),

    二级: $js.toString(() => {
        // drpy 的 detail() 会根据 rule.detailUrl 模板构造 MY_URL。
        // 旧版本没设 detailUrl 时 MY_URL 为空，导致 cid 为空、剧集接口无数据。
        // 这里兼容多种输入：纯 cid / fyclass$cid / cid@@ext / https://v.qq.com/cid / /x/cover/cid.html
        let raw = String(input || '');
        if (!raw && typeof orId !== 'undefined') raw = String(orId);
        if (!raw && typeof detailUrl !== 'undefined') raw = String(detailUrl);
        raw = raw.split('@@')[0].split('$').pop();
        let cid = raw.split('?')[0].split('#')[0].trim();
        if (cid.indexOf('cid=') > -1) {
            let afterC = cid.split('cid=')[1] || '';
            cid = afterC.split('&')[0];
        }
        if (cid.includes('/')) {
            let parts = cid.split('/').filter(function(x) { return !!x; });
            cid = parts[parts.length - 1] || '';
        }
        cid = cid.replace(/\.html?$/i, '').replace(/\.shtml$/i, '');
        __qqLog('二级 cid=' + cid + ', input=' + String(input || ''));
        VOD = {
            vod_id: cid,
            vod_name: '',
            vod_pic: '',
            type_name: '',
            vod_year: '',
            vod_area: '',
            vod_actor: '',
            vod_director: '',
            vod_content: '',
            vod_remarks: '',
            vod_play_from: '',
            vod_play_url: ''
        };

        let epiBody = {
            page_params: { req_from: 'web_vsite', page_id: 'vsite_episode_list', page_type: 'detail_operation', id_type: '1', page_size: '', cid: cid, vid: '', lid: '', page_num: '', page_context: '', detail_page_type: '1' },
            has_cache: 1
        };
        let viBody = {
            page_params: { req_from: 'web', cid: cid, vid: '', lid: '', page_type: 'detail_operation', page_id: 'detail_page_introduction' },
            has_cache: 1
        };
        // 壳在播放页会并发跑其它站点的搜索，QuickJS 单实例串行可能被打断 -> 请求加重试
        let epi = {}, vi = {};
        var reqRetry = function(body, times) {
            let res = {};
            for (let a = 0; a < times; a++) {
                try { res = JSON.parse(__qqReq(__QQ_EPI_URL, body)); } catch (e) { res = {}; }
                if ((res.data || {}).module_list_datas && (res.data || {}).module_list_datas.length) return res;
            }
            return res;
        };
        try { epi = reqRetry(epiBody, 3); } catch (e) { __qqLog('剧集请求失败: ' + e.message); }
        try { vi = reqRetry(viBody, 3); } catch (e) { __qqLog('详情请求失败: ' + e.message); }

        // 全量收集剧集：遍历所有 module/module_datas，去重（不同 cid 剧集所在模块位置可能不同）
        let pdata = [];
        let seenId = {};
        var collectEp = function(mldata) {
            for (let i = 0; i < (mldata || []).length; i++) {
                let mds = (mldata[i].module_datas) || [];
                for (let k = 0; k < mds.length; k++) {
                    let items = ((mds[k].item_data_lists || {}).item_datas) || [];
                    for (let n = 0; n < items.length; n++) {
                        let it = items[n];
                        if (!it) continue;
                        let ip0 = it.item_params || {};
                        // 兼容不同内容形态：优先 item_id，其次 item_params.vid / id
                        let vid = it.item_id || ip0.vid || ip0.id || ip0.play_id || '';
                        if (!vid || seenId[vid]) continue;
                        seenId[vid] = 1;
                        pdata.push({ item_id: vid, item_params: ip0 });
                    }
                }
            }
        };
        try {
            let mld = (epi.data || {}).module_list_datas || [];
            collectEp(mld);
            // 多 tab(分页)剧集合并
            for (let i = 0; i < mld.length; i++) {
                let mds = mld[i].module_datas || [];
                for (let k = 0; k < mds.length; k++) {
                    let tabs = __qqTag((mds[k].module_params || {}).tabs || '[]');
                    if (Object.prototype.toString.call(tabs) === '[object Array]' && tabs.length) {
                        for (let t = 1; t < tabs.length; t++) {
                            let nb = JSON.parse(JSON.stringify(epiBody));
                            nb.page_params.page_context = tabs[t].page_context || '';
                            try {
                                let er = JSON.parse(__qqReq(__QQ_EPI_URL, nb));
                                collectEp((er.data || {}).module_list_datas || []);
                            } catch (e) { }
                        }
                    }
                }
            }
        } catch (e) { __qqLog('剧集处理失败: ' + e.message); }
        __qqLog('剧集数量: ' + pdata.length);

        // 基本信息 + 主演（遍历所有模块找第一个含 title 的项，兼容不同结构）
        let t0 = {};
        try {
            let vmld = (vi.data || {}).module_list_datas || [];
            let v0 = null;
            for (let i = 0; i < vmld.length && !t0.title; i++) {
                let mds = vmld[i].module_datas || [];
                for (let k = 0; k < mds.length && !t0.title; k++) {
                    let items = ((mds[k].item_data_lists || {}).item_datas) || [];
                    for (let n = 0; n < items.length; n++) {
                        let ip = items[n].item_params || {};
                        if (ip.title) { t0 = ip; v0 = items[n]; break; }
                    }
                }
            }
            VOD.vod_name = t0.title || '';
            VOD.vod_year = t0.year || t0.show_year || '';
            VOD.vod_area = t0.area_name || '';
            VOD.type_name = t0.sub_genre || t0.main_genres || '';
            VOD.vod_pic = __qqPic(t0.new_pic_hz || t0.new_pic_vt || '');
            VOD.vod_content = t0.cover_description || t0.short_description || t0.video_description || '';
            VOD.vod_remarks = t0.holly_online_time || t0.hotval || '';
            try {
                let sl = ((v0 || {}).sub_items || {}).star_list || {};
                let sis = (sl.item_datas || []).map(function(x) { return (x.item_params || {}).name; });
                sis = sis.filter(function(x) { return !!x; });
                VOD.vod_actor = sis.join(',');
            } catch (e) { }
        } catch (e) { __qqLog('详情解析失败: ' + e.message); }

        // 播放列表: 标题$cid@vid (预告/花絮分到"预告片"组)
        let plist = [], ylist = [];
        for (let k = 0; k < pdata.length; k++) {
            let it = pdata[k] || {};
            if (!it.item_id) continue;
            let ip = it.item_params || {};
            let t = ip.union_title || ip.title || it.item_id;
            let pid = t + '$' + cid + '@' + it.item_id;
            let isTrailer = (t.indexOf('预告') > -1) || (t.indexOf('花絮') > -1) || (ip.is_trailer == 1);
            if (isTrailer) ylist.push(pid); else plist.push(pid);
        }
        let froms = [], urls = [];
        if (plist.length) { froms.push('蓝光4k-原画60帧'); urls.push(plist.join('#')); }
        if (ylist.length) { froms.push('预告片'); urls.push(ylist.join('#')); }
        if (!froms.length) {
            VOD.vod_name = VOD.vod_name || cid;
            VOD.vod_remarks = '无剧集(ep=' + pdata.length + ')';
            froms = ['暂无剧集']; urls = ['未获取到剧集$http://v.qq.com/blank'];
        }
        VOD.vod_play_from = froms.join('$$$');
        VOD.vod_play_url = urls.join('$$$');
    }),

    搜索: $js.toString(() => {
        let d = [];
        let key = '';
        if (typeof KEY !== 'undefined' && KEY) key = String(KEY);
        else if (typeof MY_KEY !== 'undefined' && MY_KEY) key = String(MY_KEY);
        else {
            try { key = decodeURIComponent(String(input || '')); } catch (e) { key = String(input || ''); }
        }
        if (key) {
            try {
                let html = vod1(key);
                let json = JSON.parse(html);
                let kw = key.replace(/[\s\u3000]/g, '').toLowerCase();
                let rawItems = [];
                let seenIds = {};
                let allItems = [];
                let nl = ((json.data || {}).normalList || {}).itemList || [];
                let ab = (json.data || {}).areaBoxList || [];
                for (let b = 0; b < ab.length; b++) {
                    let list = ab[b].itemList || [];
                    for (let i = 0; i < list.length; i++) allItems.push(list[i]);
                }
                for (let i = 0; i < nl.length; i++) allItems.push(nl[i]);
                for (let i = 0; i < allItems.length; i++) {
                    let it = allItems[i] || {};
                    let docId = ((it.doc || {}).id) || '';
                    if (!docId || !it.videoInfo) continue;
                    if (seenIds[docId]) continue;
                    let vinfo = it.videoInfo;
                    let title = String(vinfo.title || '');
                    // 只保留标题包含关键词的，避免“智能推荐”的不相关内容
                    let nt = title.replace(/[^\u4e00-\u9fa5a-zA-Z0-9]/g, '').toLowerCase();
                    if (nt.indexOf(kw) === -1) continue;
                    // 过滤预告/花絮/剪辑/二创等非正片
                    let nonMain = ['：', '#', '特辑', '剪辑', '片花', '独家', '专访', '纯享', '制作', '幕后', '宣传', 'MV', '主题曲', '插曲', '彩蛋', '精彩', '集锦', '盘点', '回顾', '解说', '评测', '反应', 'reaction', '抢先看', '预告', '先导', '花絮'];
                    let isBad = false;
                    for (let j = 0; j < nonMain.length; j++) {
                        if (title.indexOf(nonMain[j]) > -1) { isBad = true; break; }
                    }
                    if (isBad) continue;
                    // 过滤非腾讯视频平台
                    let playSites = vinfo.playSites || vinfo.episodeSites || [];
                    let isQQ = false;
                    for (let j = 0; j < playSites.length; j++) {
                        let sname = String((playSites[j] || {}).enName || '').toLowerCase();
                        if (sname === 'qq') { isQQ = true; break; }
                    }
                    if (!isQQ) continue;
                    seenIds[docId] = 1;
                    rawItems.push({ it: it, vinfo: vinfo, url: docId, title: title, img: __qqPic(vinfo.imgUrl || '') });
                }
                // 按标题相关度简单排序：完全匹配 -> 包含关键词
                rawItems.sort(function(a, b) {
                    let at = a.title.replace(/[^\u4e00-\u9fa5a-zA-Z0-9]/g, '').toLowerCase();
                    let bt = b.title.replace(/[^\u4e00-\u9fa5a-zA-Z0-9]/g, '').toLowerCase();
                    if (at === kw && bt !== kw) return -1;
                    if (bt === kw && at !== kw) return 1;
                    return 0;
                });
                for (let i = 0; i < rawItems.length; i++) {
                    let r = rawItems[i];
                    let vinfo = r.vinfo;
                    let tag = __qqTag(vinfo.imgTag);
                    var pick = function(n) {
                        let o = tag[n];
                        if (o && o.info) return o.info.text || '';
                        if (o && o.text) return o.text || '';
                        let o2 = tag['tag_' + n];
                        return (o2 && o2.text) || '';
                    };
                    let tag4 = pick('4') || '';
                    let realNum = __qqRealEpisodeCount(vinfo);
                    let desc = tag4;
                    if (realNum > 0 && !new RegExp(realNum).test(desc)) {
                        let isFull = /全/.test(tag4);
                        desc = (isFull ? '全' : '更新至') + realNum + '集';
                    } else if (!/\d/.test(desc)) {
                        let vnum = ((vinfo.subjectDoc || {}).videoNum) || 0;
                        if (vnum > 0) desc = '更新至' + vnum + '集';
                    }
                    if (!desc) desc = pick('2') || '';
                    d.push({ url: r.url, title: r.title, img: r.img, desc: desc });
                }
            } catch (e) { __qqLog('搜索出错: ' + e.message); }
        }
        setResult(d);
    }),

    lazy: $js.toString(() => {
        let s = String(input || '');
        let cid = s, vid = '';
        let at = s.split('@');
        if (at.length >= 2) { cid = at[0]; vid = at[1].split('?')[0]; }
        cid = cid.split('?')[0];
        let page = 'https://v.qq.com/x/cover/' + cid + (vid ? '/' + vid : '') + '.html';
        input = { parse: 0, jx: 1, url: page, danmaku: page };
    })
};